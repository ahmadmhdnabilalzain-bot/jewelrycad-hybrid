"""The agent's hands. Each tool is one method; what it may touch is decided here and nowhere else.

Code the agent writes runs as a program of its own without the network, without our keys, and with one writable place, its
job folder; of the machine it sees programs, libraries and the workshop. That needs `bwrap` (bubblewrap); without it
nothing runs, unless a test asks for `sandbox=False`.
"""
from __future__ import annotations

import atexit
import base64
import functools
import hashlib
import io
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw
from scipy import ndimage

from jeweller import misses
from bench import brief, brief_page, coarse_look, know, lessons, live, reading, refs, searches, shape_map

ROOT = know.ROOT
READABLE = ('agent', 'knowledge', 'analysis', 'engine', 'render')
CLOSED = ('BLIND_HOLDOUT', 'holdout')
MAX_TEXT = 24_000                      # characters of one answer
BENCH_TOOL = re.compile(r'bench\.[a-z_]+')
# they read analysis/, which the walls hide from scripts; the agent's own tool gives the same
ASK_FILE = 'ask_before_paying.json'
BEHIND_WALLS = {'bench.know': 'ask', 'bench.brief': 'brief', 'bench.finished': 'ask',
                **dict.fromkeys(('preprocess.py', 'engine/preprocess.py', 'engine/bench/cutout.py', 'bench.cutout'), 'cut')}
LOOK_PX = 1568                         # the longest side the model sees without being scaled down
RUN_MINUTES, MEMORY_GB = 15, 14
COARSE_LOOKS = 4                       # a reader for the shapes, not a judge to be asked until it says yes


class ToolError(Exception):
    """What went wrong, in words the agent can act on."""


def _unsure(key: str) -> str:
    """What the builder does where the pool has no sure answer."""
    return (f'\n\nThe pool has no sure answer here ({key}). Choose: a look from the photo; for what breaks, holds a stone, '
            f'fits or moves, the safer end, measured. Write in applied.yaml `{key}: did: what; measured: with what, or no check '
            'exists`.')


def _spec(name, description, required, **properties):
    return {'name': name, 'description': description, 'eager_input_streaming': True,
            'input_schema': {'type': 'object', 'properties': properties, 'required': required,
                             'additionalProperties': False}}


KNOWLEDGE = 'knowledge.json'                  # beside the job's folders: what was asked, briefed and read
CUT_FINAL = 'cut_final'                     # beside the job's folders: the cut may not change any more
TEXT, WHOLE = {'type': 'string'}, {'type': 'integer'}
TOOLS = [
    _spec('ask', 'Ask the trade knowledge one question in plain words: gauges, stone sizes, settings, casting, findings, '
          'recipes, and which function builds what. Answers come with file and line, our own rules first. A question about the '
          'craft only: nothing of the customer or their words.',
          ['question'], question=TEXT, kind={'type': 'string', 'enum': list(know.KINDS)}),
    _spec('map', "The decisions a designer takes for one kind of piece, in order, one line each with the keys of the rows "
          'that answer it. Take rows from it by name (`rows`) before you ask.', ['of'],
          of={'type': 'string', 'enum': list(know.maps())}),
    _spec('rows', 'Read decided rows whole, by the keys a map or a brief names.', ['keys'],
          keys={'type': 'array', 'items': TEXT}),
    _spec('fits', 'Say whether the last `ask` answer answers your question: yes, beside (about something else) or weak.',
          ['answer'], answer={'type': 'string', 'enum': ['yes', 'beside', 'weak']}),
    _spec('brief', 'The design brief of the piece you read: standards of its kind, for every element the rule, skill page '
          'and tool, the finished pieces most like it, what goes wrong, what is missing. From your `reading.yaml` (format: '
          'engine/bench/reading.py), which you write after looking at the photo.', [], path=TEXT),
    _spec('knows', 'Search the pool for every part of your reading (its element, sizes, technique, stones) and for the '
          'metal, weight, wearing and size. Answers are places (path:line) to open with `read`. Then write `applied.yaml`: '
          'for each search key with answers, `key: path:line, what you apply from it`.', [], path=TEXT),
    _spec('read', 'Read a text file: a page or code of the workshop (path from the repository, as `ask` names it), or a '
          'file of your job folder. Lines count from 1.', ['path'], path=TEXT, first_line=WHOLE, lines=WHOLE),
    _spec('write', 'Write a text file in your job folder, replacing it if it is there.', ['path', 'text'],
          path=TEXT, text=TEXT),
    _spec('edit', 'Replace one passage in a file of your job folder. `old` must stand there exactly once.',
          ['path', 'old', 'new'], path=TEXT, old=TEXT, new=TEXT),
    _spec('run', f'Run a Python script of your job folder with the engine importable, or a tool of the workshop that the '
          f'pages call as `python -m bench.<name>` (script `bench.quick_check`, arguments `build.py photo.png`). At most '
          f'{RUN_MINUTES} minutes; gives back what it printed and which files it made or changed.', ['script'],
          script=TEXT, arguments={'type': 'array', 'items': TEXT}, minutes={'type': 'number'}),
    _spec('look', 'See a picture of your job folder. With `box` (left, top, right, bottom in pixels of the picture) that '
          'part is enlarged.', ['path'], path=TEXT, box={'type': 'array', 'items': {'type': 'number'}}),
    _spec('coarse_look', 'Build `build.py` as it is and show it, beside the photo, to one jeweller who has not seen it: which '
          'shapes, counts, places and depths are wrong. For the rough build, before any casting work, and again after casting '
          f'fixes. At most {COARSE_LOOKS} times a job. Not a verdict: only `hand_over` decides.', []),
    _spec('form', 'Buy a rough 3D form of what one picture of your job folder shows, for sculpted parts only: animal, '
          'figure, petal, drapery. It is clay, not the piece: read agent/skills/sculpting.md first. The picture shows one '
          'piece or part, sharp and whole. Takes minutes and money, a few per job; the same picture again is free.',
          ['picture', 'path'], picture=TEXT, path={'type': 'string', 'description': 'where to put it, ending in .glb'}),
    _spec('hand_over', 'Give `build.py` to the checker: rebuilt from the photo, measured, drawn, judged by someone else. '
          'It takes several minutes of the job: not for the last ones. '
          'Accepted, or the reasons. `notes`: what you decided for hidden sides and for casting, for the factory. '
          'What a judge names stays open as a numbered remark: after changing what it names, give `remarks`, one '
          '{"remark", "box": [left, top, right, bottom] in photo pixels, "before", "after"} for each open one.',
          ['notes'], notes=TEXT, afresh={'type': 'string', 'description': 'only when a piece was accepted before and you '
          'did not start from its build.py: why not'}, changes={'type': 'array', 'items': {'type': 'object', 'properties': {
              'text': TEXT, 'applied': {'type': 'boolean'}, 'note': TEXT}, 'required': ['text', 'applied']}},
          remarks={'type': 'array', 'items': {'type': 'object'}}),
    _spec('cut', 'Cut the piece out of `photo.png` by lines you trace: `outline`, a list of closed polygons [[x, y], ..] '
          'round the metal and stones in photo pixels, `holes`, those round what shows background through them. Gives back '
          'the photo with your cut. Only before there is a build.py.', ['outline'],
          outline={'type': 'array', 'items': {'type': 'array'}}, holes={'type': 'array', 'items': {'type': 'array'}}),
    _spec('stop', 'End the job without a piece. Only for a photo without readable jewelry, or a piece that cannot be made '
          'safely.', ['reason', 'needed'], reason={'type': 'string', 'enum': ['photo', 'unsafe']},
          needed={'type': 'string', 'description': 'what the customer must send or change'}),
    _spec('bench_look', 'Your piece beside the photo, in seconds, as often as you like: only the parts of `build.py` that '
          'changed are built again (page agent/skills/live_bench.md). `view` photo (side by side), over (part outlines on '
          'the photo and the outline error in mm per region), front, top, side, back, under. `light` matt shows depth. '
          '`box` (left, top, right, bottom in photo pixels) shows that part of the photo view at full detail.', [],
          view={'type': 'string', 'enum': list(live.VIEWS)}, light={'type': 'string', 'enum': ['polished', 'matt']},
          box={'type': 'array', 'items': {'type': 'number'}}),
]
SHAPE_TOOL = _spec('shape_map', 'The shape of the visible side read from the photo (surface direction and relative depth), '
                   'checked, into `shape_map/`. A guide while shaping, never proof: read agent/skills/shape_map.md first. '
                   'The same photo again is free.', [])
_TYPES = {'string': str, 'integer': int, 'number': (int, float), 'array': list}


def check_input(name: str, given) -> dict:
    """The input against the tool's own schema: a cut or garbled call must not run."""
    schema = next((t['input_schema'] for t in [*TOOLS, SHAPE_TOOL] if t['name'] == name), None)
    if schema is None:
        raise ToolError(f'there is no tool {name!r}')
    if not isinstance(given, dict):
        raise ToolError('the input was not readable; send it again')
    missing = [k for k in schema['required'] if k not in given]
    extra = [k for k in given if k not in schema['properties']]
    if missing or extra:
        raise ToolError(f'{name}: missing {missing}, unknown {extra}')
    for k, v in given.items():
        rule = schema['properties'][k]
        if not isinstance(v, _TYPES[rule['type']]) or isinstance(v, bool) or v not in rule.get('enum', [v]):
            raise ToolError(f'{name}: {k} must be {rule.get("enum", rule["type"])}')
    return given


def _cut(text: str, limit: int = MAX_TEXT) -> str:
    """The end matters most in what a program printed, the beginning tells what it was."""
    if len(text) <= limit:
        return text
    return f'{text[:limit // 4]}\n... {len(text) - limit} characters left out ...\n{text[-3 * limit // 4:]}'


@dataclass
class Workshop:
    folder: Path                                    # this job's own folder
    hide: tuple[str, ...] = ()                      # in an exam: the design whose own pages stay closed
    sandbox: bool = True
    handover: object = None                         # callable(notes) -> dict, see handover.py
    forms: object = None                            # callable(picture, target) -> words, see form.py
    reader: object = None                           # callable(sheet) -> words, see judge.coarse
    shapes: object = None                           # callable() -> words, see bench/shape_map.py; None: switched off
    looks: int = 0                                  # coarse looks used so far
    outcome: dict | None = field(default=None)      # set when the job is over
    bench: live.Bench | None = None                 # the open Blender of bench_look

    def __post_init__(self):
        self.folder = Path(self.folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)

    def use(self, name: str, given) -> list[dict]:
        """Run one tool; the content blocks of its result. Raises ToolError with words for the agent."""
        given = check_input(name, given)
        if name in ('coarse_look', 'bench_look', 'hand_over') and (self.folder / 'build.py').is_file():
            (self.folder.parent / CUT_FINAL).touch()                # a build has been laid beside the photo
        try:
            return getattr(self, f'_{name}')(**given)
        except (OSError, UnicodeError) as e:                 # a folder where a file was meant, a name too long
            raise ToolError(f'{name}: {e}') from e

    # ---- places ----
    def _mine(self, path: str) -> Path:
        p = (self.folder / path).resolve()
        if not p.is_relative_to(self.folder) or p == self.folder:
            raise ToolError(f'{path} is outside your job folder')
        return p

    def _any(self, path: str) -> Path:
        mine = (self.folder / path).resolve()
        if mine.is_relative_to(self.folder) and mine.is_file():
            return mine
        shop = (ROOT / path).resolve()
        rel = shop.relative_to(ROOT).as_posix() if shop.is_relative_to(ROOT) else ''
        hidden = any(h.lower() in rel.lower() for h in (*CLOSED, *self.hide))
        hidden = hidden or bool(self.hide) and rel.startswith(LESSONS)     # an exam piece may have taught one
        if self.hide:    # the reserved designer files are the blind test: their pages and measured curves stay shut
            hidden = hidden or rel == MEASURED_RINGS or rel.startswith(('analysis/', 'agent/pieces/')) and (
                rel != 'analysis/CONVENTIONS.md')
        if rel.split('/')[0] not in READABLE or hidden:
            raise ToolError(f'{path} is not a file of the workshop or of your job folder')
        if not shop.is_file():
            near = [p.name for p in sorted(shop.parent.glob('*'))][:60] if shop.parent.is_dir() else []
            raise ToolError(f'no file {path}. In that folder: {", ".join(near) or "nothing"}')
        return shop

    # ---- tools ----
    def _ask(self, question, kind=None):
        try:
            found = know.ask(question, kinds=(kind,) if kind else (), hide=self.hide)
        except ValueError as e:
            raise ToolError(str(e)) from None
        if self.hide:
            found = [f for f in found if not f.where.startswith('analysis/') or f.where.startswith('analysis/CONVENTIONS.md')]
        self._record('ask', question=question, places=[f.where for f in found])
        have = know.answers(question, found)                 # what carries the question; the rest is only related
        how = misses.strength(have)
        if have:
            key = misses.asked(self.folder.parent, question, how, self._kind())
        else:
            key = misses.note(self.folder.parent, question, how, self._kind())
        told = '\n'.join(f'{know.covers(f)}\n{f.show()}' for f in have)
        if not have:
            told = ('NOT IN THE POOL: no line carries what is asked. Ask once more in other words; take no number from a '
                    'related line.' + ''.join(f'\n{"related only:" if not i else ""}\n{f.show()}' for i, f in enumerate(found)))
        if have:
            told += f'\n\n{know.CHECK} Say it with `fits`.'
        if not have or how != 'strong':
            names = sorted(set(know.maps_asked(question)) | set(self._maps()))
            guess = know.not_sure(question, names)
            told += (f'\n\n{guess}' if guess else '') + _unsure(key)
        return self._unnamed(told)

    def _maps(self) -> list[str]:
        """The decision maps of the piece in this job, once it is read."""
        said = self.folder / 'reading.yaml'
        if said.is_symlink() or not said.is_file():
            return []
        try:
            return brief.maps_of(reading.load(said))
        except reading.ReadingError:
            return []

    def _map(self, of: str) -> list[dict]:
        try:
            said = know.map_text(of)
        except ValueError as e:
            raise ToolError(str(e)) from None
        self._record('map', of=of)
        return self._unnamed(said)

    def _rows(self, keys: list) -> list[dict]:
        try:
            said = know.rows_text([str(k) for k in keys])
        except ValueError as e:
            raise ToolError(str(e)) from None
        self._record('rows', keys=keys)
        return self._unnamed(said)

    def _fits(self, answer: str) -> list[dict]:
        key = misses.judge(self.folder.parent, answer)
        if key is None:
            raise ToolError('no answer waits for a verdict: `ask` first')
        return _text('noted' + (_unsure(key) if key else ''))

    def _kind(self) -> str:
        said = self.folder / 'reading.yaml'
        if said.is_symlink() or not said.is_file():
            return 'not read yet'
        try:
            return reading.load(said).kind
        except reading.ReadingError:
            return 'not read yet'

    def _unnamed(self, text: str, code: bool = False) -> list[dict]:
        """In an exam run, the text without the names of the reserved designer files, and with a range where one of their
        own sizes stood (not in code, which would then be wrong): every rule stays readable."""
        if not self.hide:
            return _text(text)
        return _text(_reserved_names().sub('a designer file', text) if code else _exam_text(text))

    def _brief(self, path='reading.yaml'):
        p = self._mine(path)
        if not p.is_file():
            raise ToolError(f'no file {path} in your job folder: write your reading first')
        try:
            read = reading.load(p)
            said, pages = brief.brief(read, self.hide), brief.skill_pages(read)   # never cut: a lost section is a lost rule
            decided = brief.reading_page(read, self.hide)
        except (reading.ReadingError, refs.BrokenRef, brief_page.BriefTooLong) as e:
            raise ToolError(str(e)) from None
        for path in re.findall(r'^- \(not quoted, read there\) (.+?): ', said, re.M):     # pushed out of a full brief
            if path.endswith('.py'):
                continue                                     # a tool is run, not read
            try:
                self._any(path)
            except ToolError:
                continue                                     # what the agent cannot open cannot be asked of it
            pages = [*pages, path] if path not in pages else pages
        self._record('brief', reading_sha256=_sha256(p), pages=pages)
        # what the chat before payment must ask, from the reading alone (bench.reading): beside the agent's folder
        (self.folder.parent / ASK_FILE).write_text(json.dumps(reading.ask_before_paying(read), indent=1), encoding='utf-8')
        return self._unnamed(f'{said}\n{decided}' if decided else said)

    def _knows(self, path='reading.yaml'):
        p = self._mine(path)
        if not p.is_file():
            raise ToolError(f'no file {path} in your job folder: write your reading first')
        try:
            asked = searches.questions(reading.load(p))
        except reading.ReadingError as e:
            raise ToolError(str(e)) from None
        rows, said = [], []
        for search in asked:
            found = [f for f in know.ask(search.question, limit=searches.ANSWERS, hide=self.hide) if self._opens(f.where)]
            rows.append({'key': search.key, 'question': search.question, 'places': [f.where for f in found]})
            misses.note(self.folder.parent, search.question, misses.strength(found), self._kind(), search.key)
            said.append(f'{search.key}: {search.question}' if found
                        else f'{search.key}: the pool knows nothing on {search.question}')
            said += [f'  {f.where}  {f.title[:80]}' for f in found]
        self._record('knows', reading_sha256=_sha256(p), searches=rows)
        return _text('\n'.join(said))

    def _opens(self, where: str) -> bool:
        try:
            self._any(where.rsplit(':', 1)[0])
        except ToolError:
            return False
        return True

    def _searched(self) -> list[dict]:
        """The searches of the current reading.yaml with their places; [] when `knows` was not called for it."""
        said = self.folder / 'reading.yaml'
        if said.is_symlink() or not said.is_file():
            return []
        sha = _sha256(said)
        rows = [r for r in self._known() if r['tool'] == 'knows' and r['reading_sha256'] == sha]
        return rows[-1]['searches'] if rows else []

    def _applied(self) -> dict:
        """applied.yaml as written: search key -> `path:line, the rule`."""
        file = self.folder / 'applied.yaml'
        if file.is_symlink() or not file.is_file():
            return {}
        try:
            named = yaml.safe_load(file.read_text(encoding='utf-8')) or {}
        except (yaml.YAMLError, UnicodeDecodeError) as e:
            raise ToolError(f'applied.yaml is not YAML: {e}') from None
        if not isinstance(named, dict):
            raise ToolError('applied.yaml is a mapping: `search key: path:line, what you apply from it`')
        return named

    def named(self) -> list[dict]:
        """Each search, the place applied.yaml names among its answers, and the pool's own line there. The builder's
        words stay out: this goes to the second jeweller, who never hears them."""
        told, out = self._applied(), []
        for search in self._searched():
            said = str(told.get(search['key'], ''))
            for where in search['places']:
                if (m := re.match(rf'{re.escape(where)}(?!\d)', said)) and len(said[m.end():].split()) >= 3:
                    path, line = where.rsplit(':', 1)
                    text = self._any(path).read_text(encoding='utf-8').splitlines()[int(line) - 1]
                    out.append({'search': search['key'], 'question': search['question'], 'place': where,
                                'says': text.strip()[:200]})
                    break
        return out

    def _none_fits(self, key: str) -> bool:
        return bool(re.match(r'none fits:(\s*\S+){3}', self.said(key)))

    def all_said(self) -> dict:
        return self._applied()

    def said(self, key: str) -> str:
        """What applied.yaml says for one search, as written."""
        return str(self._applied().get(key, ''))

    def gaps(self) -> list[str]:
        return [f'{s["key"]}: the pool knows nothing on {s["question"]}' for s in self._searched() if not s['places']]

    def _unapplied(self) -> str | None:
        """Which searches still lack an answer that was read and named in applied.yaml."""
        if not (asked := self._searched()):
            return 'call `knows` for this reading.yaml first: the pool has not been searched for its parts'
        try:
            named = {n['search']: n['place'] for n in self.named()}
        except ToolError as e:
            return str(e)
        read = [r for r in self._known() if r['tool'] == 'read']

        def opened(where):
            path, line = where.rsplit(':', 1)
            return any(r['path'] == path and r['first_line'] <= int(line) < r['first_line'] + r['lines'] for r in read)

        answered = []
        for s in (s for s in asked if s['places']):
            if self._none_fits(s['key']) and any(opened(where) for where in s['places']):    # read, and it did not fit
                misses.note(self.folder.parent, s['question'], 'strong', self._kind(), s['key'], why='beside')
            else:
                answered.append(s)
        if lack := [s['key'] for s in answered if s['key'] not in named or not opened(named[s['key']])]:
            return ('these searches have no answer read and named in applied.yaml (`key: path:line, the rule you apply` '
                    'in a few words, the line one `knows` answered for that search and you opened with `read`): '
                    f'{", ".join(lack)}')
        offered = {where for s in answered for where in s['places']}
        if len(set(named.values())) < min(math.ceil(len(answered) / 2), len(offered)):
            return 'one line cannot answer most searches: name for each the answer that is about that part'
        return None

    # ---- what the job looked up ----
    def _record(self, tool: str, **what) -> None:
        """Beside the job's folder, so that the agent's code cannot write it."""
        rows = self._known() + [{'tool': tool, 'time': round(time.time()), **what}]
        (self.folder.parent / KNOWLEDGE).write_text(json.dumps(rows, indent=1), encoding='utf-8')

    def _known(self) -> list[dict]:
        p = self.folder.parent / KNOWLEDGE
        return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else []

    def _unused(self) -> str | None:
        """What of the knowledge is still to be opened before a hand-over of this reading, in words for the agent."""
        said = self.folder / 'reading.yaml'
        if said.is_symlink() or not said.is_file():
            return None                                      # the checker says that itself
        rows = self._known()
        briefs = [r for r in rows if r['tool'] == 'brief' and r['reading_sha256'] == _sha256(said)]
        if not briefs:
            return 'call `brief` for this reading.yaml first: it is not the one the last brief was made for, or there is none'
        opened = {r['path'] for r in rows if r['tool'] == 'read'}
        if unread := [p for p in briefs[-1]['pages'] if p not in opened]:
            return f'open with `read` the skill pages the brief names, before you hand over: {", ".join(unread)}'
        return self._unapplied()

    def _change_round(self) -> bool:
        p = self.folder.parent / 'order.json'                # the order as taken: not the agent's to write
        return p.is_file() and 'earlier' in json.loads(p.read_text(encoding='utf-8'))

    def _changing(self, p: Path) -> None:
        """In a change round, when build.py was written over: a read after that is not of the accepted piece."""
        if p == self.folder / 'build.py' and self._change_round():
            self._record('write', path='build.py')

    def _unopened(self, afresh: str) -> str | None:
        """A change round starts from the accepted build.py, or the jeweller says why it does not."""
        if not self._change_round():
            return None
        if afresh.strip():
            self._record('afresh', why=afresh.strip())
            return None
        first = next((r['tool'] for r in self._known() if r.get('path') == 'build.py'), None)
        if first == 'read':
            return None
        why = ('it was written over before you read it' if first == 'write' else
               'it was never opened: read it with `read` and keep what the wishes do not ask to change')
        return f'the customer accepted a piece and you did not start from its build.py ({why}), or say in `afresh` why'


    def _lessons_written(self) -> None:
        """Every job ends with its lessons, passed or not (analysis/proof_plan/23, B1); an empty list is an answer."""
        p = self._mine('lessons.yaml')
        if not p.is_file():
            raise ToolError('write lessons.yaml before you end the job: what went wrong, how it was seen, the cause, the '
                            'cure and the measurement that proves it, per element (`[]` if nothing did)')
        try:
            lessons.read(p)
        except lessons.LessonError as e:
            raise ToolError(str(e)) from None

    def _read(self, path, first_line=1, lines=400):
        try:
            found = self._any(path)
            rows = found.read_text(encoding='utf-8').splitlines()
        except UnicodeDecodeError:
            raise ToolError(f'{path} is not a text file; use `look` for a picture') from None
        self._record('read', path=found.relative_to(ROOT if found.is_relative_to(ROOT) else self.folder).as_posix(),
                     first_line=first_line, lines=lines)
        first = max(first_line, 1)
        part = rows[first - 1:first - 1 + max(lines, 1)]
        body = '\n'.join(f'{n}\t{r}' for n, r in enumerate(part, first))
        if self.hide and any(h.lower() in body.lower() for h in self.hide):
            body = '\n'.join(r for r in body.splitlines() if not any(h.lower() in r.lower() for h in self.hide))
        return self._unnamed(_cut(body) + f'\n({len(rows)} lines in all)', code=path.endswith('.py'))

    def _write(self, path, text):
        p = self._mine(path)
        self._changing(p)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
        return _text(f'{path}: {len(text.splitlines())} lines written')

    def _edit(self, path, old, new):
        p = self._mine(path)
        self._changing(p)
        if not p.is_file():
            raise ToolError(f'no file {path} in your job folder')
        text = p.read_text(encoding='utf-8')
        if (n := text.count(old) if old else 0) != 1:
            raise ToolError(f'`old` stands {n} times in {path}; it must stand there exactly once')
        p.write_text(text.replace(old, new), encoding='utf-8')
        return _text(f'{path}: changed')

    def _run(self, script, arguments=(), minutes=RUN_MINUTES):
        if script in BEHIND_WALLS:
            raise ToolError(f'{script} cannot run in the workshop: use the `{BEHIND_WALLS[script]}` tool instead')
        if BENCH_TOOL.fullmatch(script) and (ROOT / 'engine' / f'{script.replace(".", "/")}.py').is_file():
            what = ['-m', script]
        elif self._mine(script).is_file():
            what = [str(self._mine(script))]
        else:
            raise ToolError(f'no script {script} in your job folder')
        before = self._stamps()
        code, said, took = self.program([sys.executable, *what, *map(str, arguments)], min(minutes, RUN_MINUTES))
        made = [f for f, s in self._stamps().items() if before.get(f) != s]
        end = {0: 'finished', None: 'STOPPED: out of time'}.get(code, f'FAILED with code {code}')
        if code and 'bench/know.py' in said:
            said += '\nThe knowledge files are not open to scripts: use the `ask` tool.'
        return _text(f'{end} after {took:.0f} s\n{_cut(said)}\nfiles made or changed: {", ".join(made[:40]) or "none"}')

    def _look(self, path, box=None):
        try:
            with Image.open(self._mine(path)) as im:
                im = im.convert('RGBA')
        except (OSError, Image.DecompressionBombError) as e:
            raise ToolError(f'{path} is not a picture that can be opened: {e}') from None
        if box is not None:
            if len(box) != 4 or box[0] >= box[2] or box[1] >= box[3]:
                raise ToolError('box is left, top, right, bottom')
            cut = (max(0, round(box[0])), max(0, round(box[1])), min(im.width, round(box[2])), min(im.height, round(box[3])))
            if cut[0] >= cut[2] or cut[1] >= cut[3]:
                raise ToolError(f'the box lies outside the picture, which is {im.width} x {im.height}')
            im = im.crop(cut)
        k = LOOK_PX / max(im.size)
        if k < 1 or box is not None:
            im = im.resize((max(1, round(im.width * min(k, 8))), max(1, round(im.height * min(k, 8)))), Image.LANCZOS)
        white = Image.new('RGBA', im.size, 'white')
        white.alpha_composite(im)
        return [picture(white.convert('RGB'))]

    def _coarse_look(self):
        if self.reader is None or self.looks >= COARSE_LOOKS:
            raise ToolError('no more coarse looks in this job; compare with the photo yourself')
        if not self._mine('build.py').is_file():
            raise ToolError('there is no build.py in your job folder yet')
        shutil.rmtree(self._mine('coarse'), ignore_errors=True)        # never a sheet of an earlier build
        code, said, _ = self.program([sys.executable, '-m', 'bench.coarse_look', 'build.py', 'photo.png', 'coarse'], RUN_MINUTES)
        sheet = self._mine(f'coarse/{coarse_look.SHEET}')
        if code != 0 or not sheet.is_file():
            raise ToolError(f'build.py {"ran out of time" if code is None else "gave no picture"}:\n{_cut(said)}')
        shown = picture(Image.open(sheet).convert('RGB'))
        self.looks += 1
        return [shown, *_text(f'{self.reader(shown)}\n({COARSE_LOOKS - self.looks} coarse looks left)')]

    def _bench_look(self, view='photo', light='polished', box=None):
        if not self._mine('build.py').is_file():
            raise ToolError('there is no build.py in your job folder yet')
        code, said, _ = self.program([sys.executable, '-m', 'bench.live', 'build', 'build.py', 'photo.png'], RUN_MINUTES)
        if code != 0:
            raise ToolError(f'build.py {"ran out of time" if code is None else "failed"}:\n{_cut(said)}')
        self._mine('live/manifest.json')                  # a link planted there leads nowhere
        if box is not None and (len(box) != 4 or not all(isinstance(v, (int, float)) for v in box)):
            raise ToolError('box is left, top, right, bottom')
        if self.bench is None:                            # Blender's files lie outside what the job's code can write
            self.bench = live.Bench(self.folder / 'live', self.folder.parent / 'bench_live')
        try:
            shot = self.bench.look(self._mine('photo.png'), view, light == 'matt', box)
        except (live.LiveError, OSError, ValueError, KeyError, TypeError) as e:
            raise ToolError(f'bench_look: {e}') from None
        return [picture(Image.open(shot['path']).convert('RGB')), *_text(shot['words'])]

    def close(self) -> None:
        if self.bench:
            self.bench.close()

    def _cut(self, outline, holes=()):
        """The same cut for agent and checker. The job's own photos lie outside the agent's folder."""
        job, sent = self.folder.parent, self.folder.parent / 'photo_sent.png'
        if not sent.is_file():
            raise ToolError('the customer sent this photo already cut out')
        if (job / CUT_FINAL).exists():
            raise ToolError('the cut is final: a build has been compared with it')
        if (self.folder / 'build.py').exists():
            raise ToolError('the cut is made before build.py, never to suit it')
        photo = Image.open(sent).convert('RGB')
        mask = Image.new('L', photo.size, 0)
        draw = ImageDraw.Draw(mask)
        for polygons, fill in ((outline, 255), (holes, 0)):
            for p in polygons:
                if not (len(p) >= 3 and all(isinstance(q, list) and len(q) == 2 and all(
                        isinstance(v, (int, float)) and math.isfinite(v) for v in q) for q in p)):
                    raise ToolError('a polygon is at least three points [x, y]')
                draw.polygon([tuple(q) for q in p], fill=fill)
        if not mask.getbbox():
            raise ToolError('nothing is left inside the lines')
        cut = photo.convert('RGBA')
        cut.putalpha(mask)
        cut.save(job / 'photo.png')
        shown = self._mine('photo.png')
        shown.unlink(missing_ok=True)                           # never written through a link
        cut.save(self.folder / 'photo.png')
        green = photo.copy()
        edge = np.asarray(mask) > 0
        edge &= ~ndimage.binary_erosion(edge, iterations=max(1, round(max(photo.size) / 900)))
        green.paste((0, 255, 0), mask=Image.fromarray(edge))
        on_magenta = Image.composite(photo, Image.new('RGB', photo.size, (255, 0, 255)), mask)
        both = Image.new('RGB', (photo.width * 2, photo.height))
        both.paste(green, (0, 0))
        both.paste(on_magenta, (photo.width, 0))
        both.save(self.folder / 'photo_cut.png')
        return [picture(both), *_text('Green is your line, magenta is what was cut away. Look closely: is any of the piece lost?')]

    def _form(self, picture, path):
        source, target = self._mine(picture), self._mine(path)
        if not source.is_file() or target.suffix != '.glb':
            raise ToolError('form needs a picture that is there and a path ending in .glb')
        if self.forms is None:
            raise ToolError('no forms can be bought in this job; build the part by hand')
        return _text(f'{path}: {self.forms(source, target)}')

    def _shape_map(self):
        if self.shapes is None:
            raise ToolError('shape maps are switched off in this job; shape from the photo')
        return _text(self.shapes())

    def _hand_over(self, notes, changes=(), afresh='', remarks=()):
        for c in changes:
            if not (isinstance(c, dict) and isinstance(c.get('text'), str) and isinstance(c.get('applied'), bool)
                    and isinstance(c.get('note', ''), str)):
                raise ToolError('a change is {text, applied: true or false, note}, note a text the customer reads')
        if not self._mine('build.py').is_file():
            raise ToolError('there is no build.py in your job folder yet')
        self._lessons_written()
        if why := self._unopened(afresh) or self._unused():
            raise ToolError(why)
        rep = self.handover(notes, *([list(changes)] if changes else []), **({'remarks': list(remarks)} if remarks else {}))
        if rep['accepted']:
            self.outcome = {'status': 'delivered', **rep}
            return _text('Accepted. The piece is handed over.')
        blocks = _text('NOT accepted:\n- ' + '\n- '.join(rep['reasons']))
        if rep.get('sheet'):
            blocks.append(picture(Image.open(rep['sheet']).convert('RGB')))
        return blocks

    def _stop(self, reason, needed):
        self._lessons_written()
        self.outcome = {'status': {'photo': 'needs_better_photo', 'unsafe': 'cannot_be_made'}[reason], 'needed': needed}
        return _text('The job is closed.')

    # ---- programs ----
    def _stamps(self) -> dict:
        return {f.relative_to(self.folder).as_posix(): (f.stat().st_mtime_ns, f.stat().st_size)
                for f in self.folder.rglob('*') if f.is_file() and '__pycache__' not in f.parts}

    def program(self, command, minutes: float, writable: Path | None = None) -> tuple[int | None, str, float]:
        """(code or None when stopped, what it printed, seconds). The whole family of processes ends with it. `writable`:
        one more folder the program may write to, the checker's, which the agent cannot name."""
        env = {k: os.environ[k] for k in (*TOOL_VARS, 'PATH', 'LANG', 'LD_LIBRARY_PATH') if k in os.environ}
        env |= {'PYTHONPATH': str(ROOT / 'engine'), 'PYTHONDONTWRITEBYTECODE': '1', 'HOME': str(self.folder),
                'TMPDIR': '/tmp', 'MPLBACKEND': 'Agg'}                                        # and none of our keys
        start = time.monotonic()
        with subprocess.Popen(self._walls(command, writable), cwd=self.folder, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace',
                              start_new_session=True) as proc:
            try:
                said, _ = proc.communicate(timeout=max(minutes * 60, 1))
                code = proc.returncode
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                said, code = proc.communicate()[0], None
        return code, said or '', time.monotonic() - start

    def _walls(self, command, writable) -> list[str]:
        limited = ['prlimit', f'--as={MEMORY_GB * 2**30}', '--', *command] if shutil.which('prlimit') else list(command)
        if not self.sandbox:
            return limited
        bwrap = shutil.which('bwrap')
        if not bwrap:
            raise RuntimeError('bubblewrap (bwrap) is not installed: code of the agent does not run outside a sandbox')
        walls = [bwrap, '--unshare-all', '--new-session', '--die-with-parent', '--dev', '/dev', '--proc', '/proc',
                 '--tmpfs', '/tmp']
        for p in _programs():
            walls += ['--ro-bind-try', p, p]
        walls += [x for d in (*UNSEEN, *([LESSONS] if self.hide else [])) if (ROOT / d).is_dir() for x in ('--tmpfs', str(ROOT / d))]
        walls += _no_business()
        if self.hide:
            walls += _exam_copies()
        for p in (self.folder, *([writable] if writable else [])):
            walls += ['--bind', str(p), str(p)]
        return [*walls, '--chdir', str(self.folder), '--', *limited]


# what a script needs from outside its folder, and nothing else of the machine: programs, libraries, the workshop
SYSTEM = ('/usr', '/bin', '/sbin', '/lib', '/lib64', '/etc/fonts', '/etc/ld.so.cache', '/etc/alternatives', '/etc/passwd',
          '/etc/localtime')
TOOL_VARS = ('BLENDER', 'JEWELRY_BPY_PYTHON', 'JEWELRY_FONTS')
# parts of the workshop a script has no business in: finished pieces and their measurements (the `read` tool shows what may
# be seen of them), other customers' jobs, history
UNSEEN = ('analysis', 'agent/pieces', 'jobs', '.git')
LESSONS = 'agent/lessons'
ALSO_RUN = ('tools', 'uv.lock', 'pyproject.toml')          # not the agent's to read; the checks hash and import them
RESERVED_NAMES, RESERVED_SIZES = 'analysis/reserved_names.txt', 'analysis/reserved_sizes.txt'
MEASURED_RINGS = 'knowledge/design_grammar/rings.json'     # curves and heads of single designer rings, two reserved


def _patterns(rel: str) -> re.Pattern:
    lines = (ROOT / rel).read_text(encoding='utf-8').splitlines()
    return re.compile('|'.join(x for x in lines if x and not x.startswith('#')), re.IGNORECASE)


def _reserved_names() -> re.Pattern:
    return _patterns(RESERVED_NAMES)


def _sizes() -> list[tuple[re.Pattern, str]]:
    rows = (ROOT / RESERVED_SIZES).read_text(encoding='utf-8').splitlines()
    return [(re.compile(a), b) for a, b in (x.split(' => ') for x in rows if x and not x.startswith('#'))]


def _exam_text(text: str) -> str:
    for pattern, told in _sizes():                    # before the names: a pattern may stand on words beside a name
        text = pattern.sub(told, text)
    return _reserved_names().sub('a designer file', text)


def _no_business() -> list[str]:
    """Walls over everything else in the repository: tools, unpacked training releases (data/), the founder's notes."""
    programs = [Path(p) for p in _programs() if Path(p) != ROOT]
    out = []
    for p in ROOT.iterdir():
        if p.name in (*READABLE, *ALSO_RUN, *UNSEEN) or p.is_symlink() or any(x.is_relative_to(p) for x in programs):
            continue
        out += ['--tmpfs', str(p)] if p.is_dir() else ['--ro-bind', '/dev/null', str(p)]
    return out


def _unnamed_source(path: Path, text: str) -> str:
    """`text` without the reserved names. Python: in its comments and strings only, so that it still runs."""
    names = _reserved_names()
    if path.suffix == '.json' and path == ROOT / MEASURED_RINGS:          # their curves and heads go, not only the name
        return json.dumps({k: v for k, v in json.loads(text).items() if not names.search(k)})
    if path.suffix != '.py':
        return _exam_text(text)
    starts = [0]
    for line in io.StringIO(text):
        starts.append(starts[-1] + len(line))
    out, done = [], 0
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING, getattr(tokenize, 'FSTRING_MIDDLE', -1)):
            a, b = (starts[row - 1] + col for row, col in (tok.start, tok.end))
            out += [text[done:a], names.sub('a designer file', text[a:b])]
            done = b
    return ''.join(out) + text[done:]


@functools.cache
def _exam_copies() -> list[str]:
    """Binds for an exam's scripts: over every file of the workshop that names a reserved piece lies a copy without the
    name, and over compiled Python (it keeps the docstrings) nothing."""
    names, folder, out = _reserved_names(), Path(tempfile.mkdtemp(prefix='exam-shop-')), []
    atexit.register(shutil.rmtree, folder, True)
    for top in (*READABLE, 'tools'):
        for here, dirs, files in os.walk(ROOT / top):
            rel = Path(here).relative_to(ROOT).as_posix()
            if any(rel == u or rel.startswith(u + '/') for u in UNSEEN) or '.venv' in dirs and dirs.remove('.venv'):
                continue
            if '__pycache__' in dirs:
                dirs.remove('__pycache__')
                out += ['--tmpfs', str(Path(here) / '__pycache__')]
            for f in files:
                path = Path(here) / f
                try:
                    text = path.read_text(encoding='utf-8')
                except (UnicodeDecodeError, OSError):
                    continue
                if not names.search(text) and not (path.suffix != '.py' and _exam_text(text) != text):
                    continue
                copy = folder / str(len(out))
                copy.write_text(_unnamed_source(path, text), encoding='utf-8')
                out += ['--ro-bind', str(copy), str(path)]
    return out


PROBE = """import subprocess, sys, manifold3d, numpy, yaml, PIL.Image
import export, seats
from bench import checklist, piece
if sys.argv[1:]:
    from render import find_blender
    command = find_blender()
    assert command, 'no Blender inside the sandbox'
    python = command[0].endswith(('python', 'python3'))
    subprocess.run([command[0], '-c', 'import bpy'] if python else [command[0], '-b', '--version'], check=True)
print('sandbox works')
"""


def preflight(blender: bool = False) -> str:
    """The sandbox and the memory limit, tried with what a build loads (and Blender) before any paid model call (JB-07:
    a runner that cannot run the agent's scripts must say so first, not after the first script of a customer's job)."""
    with tempfile.TemporaryDirectory() as d:
        shop = Workshop(Path(d) / 'bench')
        code, said, _ = shop.program([sys.executable, '-c', PROBE, *(['blender'] if blender else [])], 5)
    if code != 0:
        raise RuntimeError(f"the agent's sandbox does not work here (exit {code}): {said[-2000:]}")
    return said.strip()


def _python_homes(python: Path) -> list[str]:
    """The folder of every link between `python` and the real program, and its real folder: uv puts a linked folder
    (cpython-3.13-...) in front of the installed one (cpython-3.13.18-...), and inside the walls each link must lead on."""
    out = []
    while True:
        if any(python.parents[1].glob('lib/python3*')):                         # a Python's own folder, never a bare bin/
            out += [str(python.parents[1]), str(python.parents[1].resolve())]
        if not python.is_symlink():
            return out
        python = Path(os.path.normpath(python.parent / os.readlink(python)))


def _programs() -> list[str]:
    """The folders every script may read."""
    homes = {sys.prefix, sys.base_prefix, str(ROOT), *_python_homes(Path(sys.executable))}
    for name in TOOL_VARS:
        if given := os.environ.get(name):
            for p in (Path(given).absolute(), Path(given).resolve()):          # a virtual environment and its real python
                homes.add(str(p.parents[1] if p.parent.name == 'bin' else p.parent if p.is_file() else p))
    return [*SYSTEM, *sorted(h for h in homes if h != '/')]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _text(text: str) -> list[dict]:
    return [{'type': 'text', 'text': text}]


def picture(im: Image.Image, longest: int = LOOK_PX) -> dict:
    im = im.copy()
    im.thumbnail((longest, longest), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'PNG')
    if buf.tell() > 3_000_000:
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=92)
    kind = 'png' if buf.getvalue()[:4] == b'\x89PNG' else 'jpeg'
    return {'type': 'image', 'source': {'type': 'base64', 'media_type': f'image/{kind}',
                                        'data': base64.standard_b64encode(buf.getvalue()).decode()}}


if __name__ == '__main__':                  # python -m jeweller.workshop [blender]: engine.yml, before the stage runs
    print(preflight(blender='blender' in sys.argv[1:]))
