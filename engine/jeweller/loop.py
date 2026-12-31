"""One job from the customer's photo to a handed-over piece, or to an honest reason why not.

Every message is on disk before the next one is sent, so a stopped machine goes on where it was (`run` on the same
folder). The conversation only ever grows. When it has grown too long the agent writes down where it stands and starts a
new one at the same bench: its files are its memory, not the talk.

    <job>/photo.png, order.json   what the customer gave
    <job>/bench/          the agent's own folder: photo.png, build.py, notes.md, whatever it makes
    <job>/forms/          rough forms bought for sculpted parts, and what was paid
    <job>/handover/try_N  files, pictures and report of each time it handed over
    <job>/log/talk_N.jsonl   every message, with tokens and dollars so far
    <job>/log/talk_N.pages.json   the system prompt and tools that talk began with
    <job>/log/errors.txt     tracebacks of the workshop's own faults
    <job>/result.json     how it ended
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image

import preprocess
from deadline import LIMIT_SECONDS
from bench import cutout, shape_map

from . import handbook
from .form import Forms
from .handover import Handover
from .judge import coarse, judge
from .model import Model, NoAnswer
from .workshop import SHAPE_TOOL, TOOLS, ToolError, Workshop, picture


@dataclass(frozen=True)
class Limits:
    minutes: float = LIMIT_SECONDS / 60          # the ceiling (tools/gate_rules.py), not a time to fill
    dollars: float = 25
    turns: int = 400
    forms: int = 3                               # rough 3D forms it may buy
    talk_tokens: int = 350_000                   # one conversation's length before the agent starts a new one
    talk_bytes: int = 20_000_000                 # the API takes 32 MB a request; pictures add up
    reminders: int = 3                           # times it may stop without handing over


HURRY = 0.75                                     # of any limit: time to hand over what there is
GO_ON = ('You stopped, but the piece is not handed over and the job is not closed. Go on working and use `hand_over`; '
         'use `stop` only for the reasons it names.')
WRITE_DOWN = ('This conversation is nearly full. Write notes.md now: what you measured on the photo, what is built and '
              'where, what was decided and why with its source, what the last hand-over said, what comes next. After '
              'that you go on in a new conversation with only the photo, the order and your files.')
AGAIN = 'You have been working on this piece. Your files are in the job folder: {files}. Your notes:\n\n{notes}'


class Job:
    def __init__(self, folder, order: dict, model: Model, limits: Limits = Limits(), hide=(), sandbox: bool = True,
                 judging: Model | None = None, clock=time.monotonic):
        self.folder, self.order, self.model, self.limits, self.clock = Path(folder).resolve(), order, model, limits, clock
        self.judging = judging or model
        self.bench, self.log = self.folder / 'bench', self.folder / 'log'
        self.log.mkdir(parents=True, exist_ok=True)
        self.state = self._read('state.json', {'seconds': 0.0, 'dollars': 0.0, 'turns': 0, 'reminders': 0, 'talk': 1,
                                               'talk_tokens': 0, 'tries': 0, 'looks': 0})
        self.model.meter.dollars = self.state['dollars']
        # what every run of this job hid: the result carries it, and a blind build is read only if it is not empty
        kept = self.state.get('hide', [] if self.talk.exists() else hide)
        self.state['hide'] = [h for h in kept if h in hide]
        self.start = clock() - self.state['seconds']
        until = time.monotonic() + limits.minutes * 60 - self.state['seconds']
        self.model.until = self.judging.until = until
        self.shop = Workshop(self.bench, tuple(hide), sandbox, deadline=until)
        self.shop.reader, self.shop.looks = (lambda sheet: coarse(self.judging, sheet)), self.state.get('looks', 0)
        self.shop.forms = Forms(self.folder / 'forms', limits.forms)
        self.tools = TOOLS
        if shape_map.enabled():                                  # decided once, so that the model's cache holds
            self.tools, self.shop.shapes = [*TOOLS, SHAPE_TOOL], self._shapes
        asked = {k: v for k, v in order.items() if k in ORDER_FIELDS}
        self.shop.handover = Handover(self.shop, self.folder / 'photo.png', asked, self.folder / 'handover',
                                      self._judge, tries=self.state['tries'], records=self._records,
                                      wishes=handbook.wishes(order))

    # ---- who answered ----
    def _credit(self, role: str, models: list) -> None:
        self.state[role] = list(dict.fromkeys([*self.state.get(role, []), *filter(None, models)]))

    def _records(self) -> dict:
        """The models that answered, which after a refusal is not the one that was asked."""
        return {role: self.state.get(role, []) for role in ('designed_by', 'judged_by')}

    def _judge(self, photo, pictures: dict, facts: dict) -> dict:
        verdict = judge(self.judging, photo, pictures, facts)
        self._credit('judged_by', verdict['models'])
        return verdict

    # ---- disk ----
    def _read(self, name: str, default):
        f = self.folder / name
        return json.loads(f.read_text(encoding='utf-8')) if f.exists() else default

    def _write(self, name: str, data) -> None:
        tmp = self.folder / f'{name}.tmp'
        tmp.write_text(json.dumps(data, indent=1), encoding='utf-8')
        tmp.replace(self.folder / name)

    @property
    def talk(self) -> Path:
        return self.log / f'talk_{self.state["talk"]}.jsonl'

    def _load(self) -> list[dict]:
        """The conversation so far. A line the machine stopped in is cut off, or the next one would be glued to it."""
        if not self.talk.exists():
            return []
        lines, out = self.talk.read_text(encoding='utf-8').splitlines(keepends=True), []
        for line in lines:
            try:
                out.append(json.loads(line)['message'])
            except (ValueError, KeyError):
                break
        if len(out) < len(lines) or (lines and not lines[-1].endswith('\n')):
            self.talk.write_text(''.join(line.rstrip('\n') + '\n' for line in lines[:len(out)]), encoding='utf-8')
        return out

    def _pages(self) -> tuple[str, list]:
        """The system prompt and tools this talk began with: the API refuses replayed thinking after either changed."""
        name = f'log/talk_{self.state["talk"]}.pages.json'
        pages = self._read(name, None)
        if pages is None:
            pages = {'system': handbook.system_prompt(), 'tools': self.tools}
            self._write(name, pages)
        return pages['system'], pages['tools']

    def _say(self, messages: list, role: str, content: list) -> None:
        messages.append({'role': role, 'content': content})
        self.state |= {'seconds': self.clock() - self.start, 'dollars': self.model.meter.dollars,
                       'tries': self.shop.handover.tries, 'looks': self.shop.looks}
        with self.talk.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'message': messages[-1], 'at_minute': round(self.state['seconds'] / 60, 1),
                                'dollars': round(self.state['dollars'], 3)}) + '\n')
        self._write('state.json', self.state)

    # ---- limits ----
    def _shapes(self) -> str:
        """Bought outside the sandbox, kept where the agent's code cannot write, then laid on the bench."""
        store, mine = self.folder / 'shape', self.shop._mine('shape_map')
        report = shape_map.get(self.folder / 'photo.png', store)
        mine.mkdir(exist_ok=True)
        for name in ('report.json', 'normal.png', 'depth.png', 'unusable.png'):
            if (store / name).is_file():
                shutil.copyfile(store / name, self.shop._mine(f'shape_map/{name}'))
        if report['status'] != 'maps':
            return f'No shape map: {report["why"]}. Go on without it and say so in your notes.'
        return ('shape_map/: normal.png, depth.png, unusable.png (white: do not use the depth there), report.json.\n'
                + json.dumps({k: report[k] for k in ('normals', 'depth', 'regions')}))

    def spent(self) -> float:
        judging = 0 if self.judging is self.model else self.judging.meter.dollars
        shapes = self._read('shape/report.json', {}).get('dollars', 0.0)
        return self.model.meter.dollars + judging + self.shop.forms.dollars + shapes

    def used(self) -> tuple[float, str]:
        """(share of the tightest limit used, all of it in words)."""
        minutes, dollars = (self.clock() - self.start) / 60, self.spent()
        share = max(minutes / self.limits.minutes, dollars / self.limits.dollars, self.state['turns'] / self.limits.turns)
        return share, (f'[{minutes:.0f} of {self.limits.minutes:.0f} minutes and {100 * share:.0f} % of the whole allowance '
                       f'used' + ('; hand over what you have, then improve it]' if share > HURRY else ']'))

    # ---- the work ----
    def _opening(self) -> list[dict]:
        photo = Image.open(self.folder / 'photo.png')
        content = [picture(photo.convert('RGB')),
                   {'type': 'text', 'text': handbook.order_text(self.order, uncut=photo.mode != 'RGBA')}]
        if self.state['talk'] > 1:
            notes = self.bench / 'notes.md'
            files = sorted(self.shop._stamps())[:200]
            content.append({'type': 'text', 'text': AGAIN.format(
                files=', '.join(files), notes=notes.read_text(encoding='utf-8') if notes.is_file() and not notes.is_symlink() else '(none)')})
        return content

    def _answers(self, content: list[dict]) -> list[dict]:
        """Every tool call answered, in one message, as the API wants it."""
        out = []
        for call in (b for b in content if b['type'] == 'tool_use'):
            result = {'type': 'tool_result', 'tool_use_id': call['id']}
            if self.shop.outcome:
                result |= {'content': [{'type': 'text', 'text': 'The job is already closed.'}]}
            else:
                try:
                    result['content'] = self.shop.use(call['name'], call['input'])
                except ToolError as e:
                    result |= {'content': [{'type': 'text', 'text': str(e)}], 'is_error': True}
                except NoAnswer:
                    raise
                except Exception as e:  # noqa: BLE001 - a fault of the workshop must not end the job; it is logged whole
                    with (self.log / 'errors.txt').open('a', encoding='utf-8') as f:
                        f.write(f'{call["name"]} {call["id"]}\n{traceback.format_exc()}\n')
                    said = f'the workshop itself failed in {call["name"]}, not your files: {type(e).__name__}: {e}'
                    result |= {'content': [{'type': 'text', 'text': said}], 'is_error': True}
            out.append(result)
        out[-1]['content'] = [*out[-1]['content'], {'type': 'text', 'text': self.used()[1]}]
        return out

    def _full(self) -> bool:
        return (self.state['talk_tokens'] > self.limits.talk_tokens
                or self.talk.stat().st_size > self.limits.talk_bytes)

    def run(self) -> dict:
        done = self._read('result.json', None)
        if done:
            return done
        try:
            outcome = self._work()
        except NoAnswer as e:
            outcome = {'status': 'not_finished', 'why': str(e)}
        finally:
            self.shop.close()
        return self.close(outcome)

    def close(self, outcome: dict) -> dict:
        """result.json: what the job ends with, whoever played it."""
        if outcome['status'] == 'not_finished' and (kept := self.shop.handover.kept()):
            outcome |= {'status': 'standard_only', 'folder': kept['folder'], **kept['more']}      # one weight of the two
        hid = sorted(self.state['hide'])                    # how many and which list, never the names
        mark = {'names': len(hid), 'sha256': hashlib.sha256('\n'.join(hid).encode()).hexdigest()} if hid else {}
        result = {**outcome, 'hide': mark, 'minutes': round((self.clock() - self.start) / 60, 1),
                  'dollars': round(self.spent(), 2), 'turns': self.state['turns'],
                  'hand_overs': self.shop.handover.tries, 'model': self.model.name, **self._records(),
                  'limits': asdict(self.limits)}
        self._write('result.json', result)
        return result

    def _work(self) -> dict:
        """What comes next follows from the last message alone, so a job that was stopped anywhere goes on the same way."""
        messages = self._load()
        while not self.shop.outcome:
            if not messages:
                self._say(messages, 'user', self._opening())
            elif messages[-1]['role'] == 'assistant':
                said, asked = messages[-1]['content'], messages[-2]['content'][-1]
                if asked.get('text') == WRITE_DOWN:                  # the last answer of a full conversation
                    if any(b['type'] == 'tool_use' for b in said):
                        self._answers(said)
                    self.state |= {'talk': self.state['talk'] + 1, 'talk_tokens': 0}
                    messages = []
                elif not self._reply(messages, said):
                    return {'status': 'not_finished', 'why': 'it stopped working without handing over'}
            else:
                share, words = self.used()
                if share >= 1:
                    return {'status': 'not_finished', 'why': f'the allowance is used up {words}'}
                got = self.model.say(messages, *self._pages())
                if got['stop_reason'] == 'max_tokens':               # its tool call is cut: never run it
                    raise NoAnswer('an answer was longer than the model may give')
                self.state['turns'] += 1
                self._credit('designed_by', [got.get('model')])
                self.state['talk_tokens'] = sum(got['usage'].get(k) or 0 for k in (
                    'input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens', 'output_tokens'))
                self._say(messages, 'assistant', got['content'])
        return self.shop.outcome

    def _reply(self, messages: list, said: list[dict]) -> bool:
        if any(b['type'] == 'tool_use' for b in said):
            answers = self._answers(said)
            if not self.shop.outcome and self._full():
                answers.append({'type': 'text', 'text': WRITE_DOWN})
            self._say(messages, 'user', answers)
            return True
        self.state['reminders'] += 1
        if self.state['reminders'] > self.limits.reminders:
            return False
        self._say(messages, 'user', [{'type': 'text', 'text': GO_ON}])
        return True


ORDER_FIELDS = ('kind', 'karat', 'colour', 'inner_diameter_mm', 'length_mm', 'bangle', 'design', 'stone', 'ordered_text',
                'seal')


def new_job(folder, photo, order: dict) -> Path:
    """Lay the photo on the bench. Upright, as a plain PNG: nothing of the customer's camera or place stays in it. A photo
    with a background is cut out here, once, so agent and checker work on one file. Where the background is too busy for
    that, the job starts with the whole photo and the agent traces the piece (the `cut` tool): a background declines nothing."""
    folder = Path(folder)
    (folder / 'bench').mkdir(parents=True, exist_ok=True)
    was = folder / 'order.json'
    if was.exists() and json.loads(was.read_text(encoding='utf-8')) != json.loads(json.dumps(order)):
        raise ValueError(f'{folder} holds a job for another order: give a new folder (a change round is a new job)')
    target = folder / 'photo.png'
    if not target.exists():
        with preprocess.open_photo(photo) as im:
            clean = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
            clean.info = {}
        if preprocess.load(clean)[1] is None:
            clean.save(folder / 'photo_sent.png')
            try:
                res = cutout.cut(clean.convert('RGB'))
                cutout.overlay(clean, res).save(folder / 'bench' / 'photo_cut.png')
                clean = res.image
            except cutout.NotPlain:
                pass
        clean.save(target)
        shutil.copy(target, folder / 'bench' / 'photo.png')
        for where in (folder, folder / 'bench'):          # the agent's copy is what bench.start reads
            (where / 'order.json').write_text(json.dumps(order, indent=1), encoding='utf-8')
    return folder
