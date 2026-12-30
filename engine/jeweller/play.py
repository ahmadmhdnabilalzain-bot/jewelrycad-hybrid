"""A session plays the agent: the same job, pages, tools, checker and handed-over folder, with no key and no paid call.
Each tool is one command; a reader the workshop needs is a folder that a separate session answers.

    python -m jeweller.play start <job> --photo ring.png --kind ring --diameter 17.35       (from engine/)
    python -m jeweller.play <job> <tool> '<json>'                                          (or - to read it from stdin)
    python -m jeweller.play ask-pack <job>/readers/ask_001 <new folder>                    (for a reader elsewhere)
    python -m jeweller.play answer <job>/readers/ask_001 <file or ->

Exit 0: done. 1: the tool refused (its words are printed). 3: the job is closed or its time is over.
`tools/proof_jobs.py` scores the job folders.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

from PIL import Image

from bench import judging, live

from . import handbook
from .__main__ import order_arguments, order_of
from .loop import Job, Limits, new_job
from .model import Meter, NoAnswer
from .workshop import TOOLS, ToolError

POLL_S = 2


def _picture(block: dict, stem: Path) -> Path:
    path = stem.with_suffix('.' + block['source']['media_type'].split('/')[1])
    path.write_bytes(base64.b64decode(block['source']['data']))
    return path


class Readers:
    """Stands where the model stands for the workshop's readers. `say` lays the card and the pictures in a folder and
    waits, until the job's time is over, for the answer a separate session writes there."""
    name = 'session'

    def __init__(self, folder: Path):
        self.folder, self.until, self.meter = folder, None, Meter((0, 0, 0))

    def say(self, messages: list, system: str, tools=(), schema: dict | None = None, max_tokens: int = 0,
            keep: dict | None = None, began=None) -> dict:
        ask = self.folder / f'ask_{len(list(self.folder.glob("ask_*"))) + 1:03d}'
        ask.mkdir(parents=True)
        parts = [system, '']
        for i, block in enumerate(messages[-1]['content']):
            parts.append(block['text'] if block['type'] == 'text' else f'[look at {_picture(block, ask / f"picture_{i:02d}").name}]')
        parts.append('Answer with JSON of this schema and nothing else:\n' + json.dumps(schema) if schema else
                     'Answer in plain words.')
        (ask / 'schema.json').write_text(json.dumps(schema), encoding='utf-8')
        (ask / 'prompt.md').write_text('\n'.join(parts) + '\n', encoding='utf-8')     # last: its presence says ready
        if began:
            began()                                                       # asked: the next reader may be asked too
        print(f'READER NEEDED: give a new session {ask / "prompt.md"} and nothing else', file=sys.stderr, flush=True)
        answer = ask / 'answer.json'
        while not answer.is_file():
            if self.until is not None and time.monotonic() >= self.until:
                raise NoAnswer(f"the job's time ran out while {ask.name} waited for a reader")
            time.sleep(POLL_S / 20 if self.until is None else min(POLL_S, max(self.until - time.monotonic(), 0)))
        text = json.loads(answer.read_text(encoding='utf-8'))['text']
        return {'content': [{'type': 'text', 'text': text}], 'stop_reason': 'end_turn', 'usage': {}}


def answer(ask: Path, text: str) -> None:
    """Record one reader's answer; a judge's is checked against the card's form before the workshop sees it."""
    schema = json.loads((ask / 'schema.json').read_text(encoding='utf-8'))
    if (ask / 'answer.json').exists():
        raise ValueError(f'{ask.name} is answered already')
    if schema:
        said = json.loads(text)
        lost = [k for k in schema['required'] if k not in said]
        if lost:
            raise ValueError(f'the answer lacks {", ".join(lost)}')
        for k, rule in schema['properties'].items():
            if 'enum' in rule and said[k] not in rule['enum']:
                raise ValueError(f'{k} is one of {", ".join(rule["enum"])}')
        keys = set(schema['properties'].get('elements', {}).get('items', {}).get('required', ()))
        for e in said.get('elements', ()):
            if set(e) != keys or e['grade'] not in judging.GRADES or not isinstance(e['main'], bool):
                raise ValueError(f'an element needs {", ".join(sorted(keys))}; grade one of {", ".join(judging.GRADES)}: {e}')
    elif not text.strip():
        raise ValueError('the answer is empty')
    part = ask / 'answer.part'
    part.write_text(json.dumps({'text': text}), encoding='utf-8')
    part.replace(ask / 'answer.json')


def pack(ask: Path, out: Path) -> None:
    """One question as a plain folder, to take to a reader on another machine. It holds the job's pictures: a customer's
    never go into a repository."""
    out.mkdir(parents=True)
    for f in ask.iterdir():
        if f.name in ('prompt.md', 'schema.json') or f.name.startswith('picture_'):
            shutil.copy(f, out / f.name)


def start(argv) -> int:
    ap = argparse.ArgumentParser(prog='jeweller.play start')
    ap.add_argument('job')
    ap.add_argument('--photo', required=True)
    order_arguments(ap)
    ap.add_argument('--minutes', type=float, default=Limits.minutes)
    a = ap.parse_args(argv)
    folder, order = Path(a.job).resolve(), order_of(a)
    if (folder / 'play.json').exists():
        print(f'{folder} already holds a job; its clock does not restart')
        return 1
    photo = hashlib.sha256(Path(a.photo).read_bytes()).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'play.json').write_text(json.dumps({'order': order, 'started': time.time(), 'minutes': a.minutes,
                                                  'hide': a.hide, 'photo_sha256': photo}), encoding='utf-8')
    new_job(folder, a.photo, order)                        # a start that dies here is still a job the score counts
    tools = '\n'.join(f'- `{t["name"]}`: {t["description"]}\n  `{json.dumps(t["input_schema"])}`' for t in TOOLS)
    (folder / 'pages.md').write_text(f'{handbook.system_prompt()}\n\n# The tools\n{tools}\n\n# This job\n'
                                     f'{handbook.order_text(order, Image.open(folder / "photo.png").mode != "RGBA")}\n', encoding='utf-8')
    print(f'Read {folder / "pages.md"}, then look at {folder / "bench" / "photo.png"}.')
    return 0


def _closed(job: Job, outcome: dict) -> None:
    """End the job, and the Blender that bench_look keeps open from one command to the next."""
    live.Bench(job.shop.folder / 'live', job.folder / 'bench_live').close()
    job.close(outcome)


def use(folder: Path, name: str, given: str) -> int:
    if (folder / 'result.json').exists():
        print('the job is closed:', (folder / 'result.json').read_text(encoding='utf-8'))
        return 3
    info = json.loads((folder / 'play.json').read_text(encoding='utf-8'))
    state = folder / 'state.json'
    if state.exists():                                     # the clock of a session runs from its start, thinking included
        saved = json.loads(state.read_text(encoding='utf-8'))
    else:
        saved = {'dollars': 0.0, 'turns': 0, 'reminders': 0, 'talk': 1, 'talk_tokens': 0, 'tries': 0, 'looks': 0}
    saved['seconds'] = time.time() - info['started']
    state.write_text(json.dumps(saved), encoding='utf-8')
    readers = Readers(folder / 'readers')
    job = Job(folder, info['order'], readers, Limits(minutes=info['minutes'], forms=0), hide=tuple(info['hide']))
    share, _ = job.used()
    if share >= 1:
        print("the job's time is over")
        _closed(job, {'status': 'not_finished', 'why': "the job's time is over"})
        return 3
    code, blocks = 0, []
    try:
        blocks = job.shop.use(name, json.loads(given))
    except (ToolError, json.JSONDecodeError) as e:
        code, blocks = 1, [{'type': 'text', 'text': str(e)}]
    except NoAnswer as e:
        _closed(job, {'status': 'not_finished', 'why': str(e)})
        print(e)
        return 3
    seen = folder / 'seen'
    seen.mkdir(exist_ok=True)
    for block in blocks:
        if block['type'] == 'text':
            print(block['text'])
        else:
            print(f'[picture: {_picture(block, seen / f"{len(list(seen.iterdir())) + 1:03d}")}]')
    saved |= {'tries': job.shop.handover.tries, 'looks': job.shop.looks, 'turns': saved['turns'] + 1,
              'seconds': time.time() - info['started']}
    state.write_text(json.dumps(saved), encoding='utf-8')
    job.state.update(saved)
    if job.shop.outcome:
        _closed(job, job.shop.outcome)
    else:
        print(job.used()[1])
    return code


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['start']:
        return start(argv[1:])
    if len(argv) == 3 and argv[0] == 'ask-pack':
        try:
            pack(Path(argv[1]).resolve(), Path(argv[2]).resolve())
        except OSError as e:
            print(f'not packed: {e}')
            return 1
        return 0
    if len(argv) == 3 and argv[0] == 'answer':
        try:
            text = sys.stdin.read() if argv[2] == '-' else Path(argv[2]).read_text(encoding='utf-8')
            answer(Path(argv[1]).resolve(), text)
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f'not recorded: {e}')
            return 1
        return 0
    if len(argv) not in (2, 3):
        print(__doc__)
        return 1
    folder, name, given = Path(argv[0]).resolve(), argv[1], argv[2] if len(argv) == 3 else '{}'
    return use(folder, name, sys.stdin.read() if given == '-' else given)


if __name__ == '__main__':
    sys.exit(main())
