"""Scores the proof (analysis/proof_plan/README.md, stage 5: 60 never-seen photos, zero failures, one hour each).

    uv run python tools/proof_score.py new RUN --split sealed           # the photos, through photo_bank.py scorable
    uv run python tools/proof_score.py start RUN p01                    # hands out the photo and starts its clock
    uv run python tools/proof_score.py deliver RUN p01 FOLDER           # stops the clock and freezes the files
    uv run python tools/proof_score.py check RUN [p01 ..]               # checks the files, draws the readers' pack
    uv run python tools/proof_score.py answers RUN p01 a1.txt a2.txt a3.txt
    uv run python tools/proof_score.py report RUN                       # the table and PASS / FAIL

FOLDER is what the agent delivers: its build.py (and the modules it imports) with the output of
bench.versions.two_versions beside it (standard/, lightweight/ when there is one, versions.json). A photo that shows no
jewelry is answered with `deliver RUN p01 --refused "why"`.

A photo passes when it was delivered within the hour and not changed since, its STL is castable as read from disk (and
the lightweight one, or there is a reason for none), a printer and a casting machine say yes, its record agrees with the
STL, and at least two of three readings say "the same piece" (agent/JUDGE.md). Anything missing is a failure; no photo is
skipped. build.py runs in a process of its own away from the run (proof_score_build.py); this is not an OS sandbox. Photos are known here by a code (p01 ..) and a hash only: no link, id or name is written or printed, and RUN
must lie outside the repository. No paid call: the readers are asked outside, from the packs.

`new --rows FILE` (rows of id, kind, photo path) rehearses on public pieces; such a run can never PASS.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import yaml  # noqa: E402

import photo_bank  # noqa: E402
import proof_run  # noqa: E402
import shank  # noqa: E402
from bench import judging  # noqa: E402

PHOTO_BANK = ROOT / 'tools' / 'photo_bank.py'
BUILDER = ROOT / 'tools' / 'proof_score_build.py'
CHECKER = ROOT / 'tools' / 'proof_score_check.py'
PROOF_SPLIT = 'sealed'
PER_KIND = 10
MIN_HARD = 40                # of the 60: sculptural or luxury work (agent/EXAM.md, part 4)
HOUR_S = 3600
CHECK_LIMIT_S = 2 * 3600     # the checker's own limit; not part of the photo's hour
READINGS = 3
ORDER = {'karat': '18k'}             # an order names no colour: it is read on the photo


def fail(message: str):
    raise SystemExit(f'proof_score: {message}')


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix('.part')
    part.write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')
    part.replace(path)


def digest(path: Path) -> str:
    """A file's SHA-256, as the photo bank names it; a folder's: every file with its name (not Python's caches)."""
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    h = hashlib.sha256()
    for f in sorted(f for f in path.rglob('*') if f.is_file() and '__pycache__' not in f.parts):
        h.update(f.relative_to(path).as_posix().encode() + b'\0' + digest(f).encode() + b'\0')
    return h.hexdigest()


def engine_state() -> str:
    """The last commit that touched the engine, marked when the tree has changes: the proof runs on a frozen engine.
    Committing the record of spent photos in the middle of a run does not move it."""
    def git(*args: str) -> str:
        return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    paths = ('engine', 'tools', 'agent', 'knowledge', 'render')
    changed = git('status', '--porcelain', '--', *paths)
    present = [p for p in paths if (ROOT / p).exists()]
    return git('log', '-1', '--format=%H', '--', *present) + ('+changes' if changed else '')


def order_of(kind: str, size: dict | None) -> dict:
    size = proof_run.order_size({'kind': kind, 'size': size})
    out = {'kind': kind, **ORDER}
    if kind == 'ring':
        out['inner_diameter_mm'] = round(shank.ring_size_to_id(**size), 2)
    elif 'length_mm' in size:
        out['length_mm'] = size['length_mm']
    return out


# ---------------------------------------------------------------------------------------------------- the run

def bank_rows(split: str) -> list[dict]:
    """The split's photos through `photo_bank.py scorable`; of each only what scoring needs, never its link or id."""
    got = subprocess.run([sys.executable, str(PHOTO_BANK), 'scorable', split], cwd=ROOT, capture_output=True, text=True)
    if got.returncode:
        fail(f'photo_bank.py scorable {split} stopped with exit {got.returncode}')     # its words may name a photo
    rows = []
    for line in got.stdout.splitlines():
        row = json.loads(line)
        rows.append({'sha256': row['sha256'], 'source': None, 'kind': row.get('kind'),
                     'difficulty': row.get('difficulty'), 'refusal': bool(row.get('refusal')), 'size': None})
    return rows


def public_rows(path: Path) -> list[dict]:
    rows = []
    for row in yaml.safe_load(path.read_text(encoding='utf-8')):
        photo = (path.parent / row['photo']).resolve()
        rows.append({'sha256': digest(photo), 'source': str(photo), 'kind': row['kind'], 'difficulty': None,
                     'refusal': bool(row.get('refusal')), 'size': row.get('size')})
    return rows


def new(run: Path, split: str | None, rows_file: Path | None) -> dict:
    run = run.resolve()
    if run == ROOT or ROOT in run.parents:
        fail('RUN is inside the repository; a run holds photos and is never committed')
    if (run / 'run.json').exists():
        fail('this folder already holds a run; a run is never restarted')
    rows = bank_rows(split) if split else public_rows(rows_file)
    if not rows:
        fail('no photos')
    rows.sort(key=lambda r: r['sha256'])                     # the code says nothing about kind or source
    photos = {f'p{i:02d}': row for i, row in enumerate(rows, 1)}
    data = {'split': split, 'rehearsal': split is None, 'engine': engine_state(), 'photos': photos}
    _write(run / 'run.json', data)
    return data


def load(run: Path, code: str | None = None) -> dict:
    if not (run / 'run.json').is_file():
        fail('no run here (start with `new`)')
    data = _read(run / 'run.json')
    if code is not None and code not in data['photos']:
        fail(f'no photo {code} in this run')
    return data


def bank_photo(split: str, sha256: str) -> Path | None:
    """The bank's file of this hash: its name holds the photo's id, so no run keeps it."""
    return next((f for f in (photo_bank.bank_dir() / 'photos' / split).glob('*.jpg') if digest(f) == sha256), None)


def start(run: Path, code: str, now=time.time) -> Path:
    data = load(run, code)
    row, split = data['photos'][code], data['split']
    stamp = run / 'clock' / f'{code}.json'
    if stamp.exists():
        fail(f'{code} was already handed out; its clock does not restart')
    source = bank_photo(split, row['sha256']) if split else Path(row['source'])
    if source is None or not source.is_file() or digest(source) != row['sha256']:
        fail(f'{code}: the photo is not on this machine as the bank names it (photo_bank.py restore)')
    photo = run / 'photos' / f'{code}{source.suffix}'
    photo.parent.mkdir(exist_ok=True)
    shutil.copyfile(source, photo)
    _write(stamp, {'started': now(), 'photo': photo.name, 'engine': engine_state()})
    if split == PROOF_SPLIT:                        # a sealed photo that was shown never counts in a proof again
        photo_bank.spend(source.stem.replace('_', ':'), row['sha256'], now())
    return photo


def deliver(run: Path, code: str, folder: Path | None, refused: str | None = None, now=time.time) -> float:
    load(run, code)
    stamp = run / 'clock' / f'{code}.json'
    if not stamp.exists():
        fail(f'{code} was never handed out (`start`), so it has no time')
    clock = _read(stamp)
    if 'delivered' in clock:
        fail(f'{code} was already delivered; a delivery is not replaced')
    clock['delivered'] = now()
    if refused is not None:
        clock['refused'] = refused.strip()
    else:
        if folder is None or not folder.is_dir():
            fail(f'{code}: the delivery is not a folder')
        kept = run / 'delivered' / code
        shutil.copytree(folder, kept, ignore=shutil.ignore_patterns('__pycache__'))
        clock['digest'] = digest(kept)
    _write(stamp, clock)
    return (clock['delivered'] - clock['started']) / 60


def _process(argv: list[str], log, limit_s: float, env: dict, cwd: Path) -> str | None:
    """None when it ended well, else what stopped it."""
    try:
        code = subprocess.run(argv, cwd=cwd, env=env, stdout=log, stderr=log, timeout=limit_s).returncode
    except subprocess.TimeoutExpired:
        return f'did not finish in {limit_s / 60:.0f} minutes'
    return f'stopped with exit {code}' if code else None


def check_one(run: Path, code: str, row: dict, clock: dict, command, limit_s: float) -> dict:
    """build.py in a scratch folder outside the run, then the judge of its files. A step that does not end well is the
    result, whatever either of them wrote."""
    out = run / 'checks' / code
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    photo = run / 'photos' / clock['photo']
    if digest(photo) != row['sha256']:
        return {'problems': ['the handed-out photo was changed']}
    env = proof_run.child_env(False)
    env.pop('PHOTO_BANK_DIR', None)
    with tempfile.TemporaryDirectory(prefix='proof_') as scratch, open(out / 'check.log', 'w', encoding='utf-8') as log:
        work = Path(scratch).resolve()
        shutil.copytree(run / 'delivered' / code, work / 'delivery')
        shutil.copyfile(photo, work / f'photo{photo.suffix}')
        spec = work / 'spec.json'
        _write(spec, {'delivery': str(work / 'delivery'), 'photo': str(work / f'photo{photo.suffix}'), 'out': str(work)})
        argv = command(spec) if command else [sys.executable, str(BUILDER), str(spec)]
        if stopped := _process(argv, log, limit_s, env | {'HOME': str(work)}, work):
            return {'problems': [f'build.py {stopped} (see check.log)']}
        shutil.rmtree(work / 'delivery')                       # the judge reads the frozen files, not what a build left
        judge_spec = out / 'spec.json'
        _write(judge_spec, {'delivery': str(run / 'delivered' / code), 'work': str(work), 'photo': str(photo),
                            'out': str(out), 'order': order_of(row['kind'], row['size'])})
        if stopped := _process([sys.executable, str(CHECKER), str(judge_spec)], log, limit_s, env, ROOT):
            return {'problems': [f'the check {stopped} (see check.log)']}
    if not (out / 'result.json').exists():
        return {'problems': ['the check left no result (see check.log)']}
    return _read(out / 'result.json')


def check(run: Path, codes: list[str], command=None, limit_s: float = CHECK_LIMIT_S) -> None:
    data = load(run)
    for code in codes or sorted(data['photos']):
        stamp, result = run / 'clock' / f'{code}.json', run / 'checks' / code / 'result.json'
        clock = _read(stamp) if stamp.exists() else {}
        if 'digest' not in clock or result.exists():
            continue                                           # nothing to check, or checked: `report` says which
        got = check_one(run, code, data['photos'][code], clock, command, limit_s)
        _write(result, got | {'engine': engine_state()})
        print(f'{code}: checked', flush=True)


def answers(run: Path, code: str, files: list[Path]) -> dict:
    load(run, code)
    if not (run / 'checks' / code / 'card.txt').is_file():
        fail(f'{code}: no pack was drawn (`check`), so there is nothing the readers can have read')
    out = run / 'readings' / f'{code}.json'
    if out.exists():
        fail(f'{code} already has its readings; readers are not asked again until one says yes')
    if len(files) != READINGS:
        fail(f'{code}: {len(files)} answers, the card needs {READINGS}')
    texts = [f.read_text(encoding='utf-8') for f in files]
    if len({' '.join(t.split()) for t in texts}) != READINGS:
        fail(f'{code}: the same answer twice is one reading')
    counted = judging.tally(texts)
    _write(out, counted)
    return counted


# ---------------------------------------------------------------------------------------------------- the report

def score(run: Path, code: str, row: dict, now=time.time) -> dict:
    """One photo's line. Every way of not having something is a problem; an empty problem list is the only pass."""
    stamp, result = run / 'clock' / f'{code}.json', run / 'checks' / code / 'result.json'
    reading = run / 'readings' / f'{code}.json'
    line = {'code': code, 'kind': row['kind'] or 'no jewelry', 'minutes': None, 'problems': []}
    problems = line['problems']
    if not stamp.exists():
        problems.append('never handed out')
        return line
    clock = _read(stamp)
    end = clock.get('delivered', now())
    line['engines'] = [clock['engine']]
    line['minutes'] = round((end - clock['started']) / 60, 1)
    if end - clock['started'] > HOUR_S:
        problems.append('over one hour')
    if 'delivered' not in clock:
        problems.append('not delivered')
        return line
    if row['refusal'] or 'refused' in clock:
        if not row['refusal']:
            problems.append('a jewelry photo was refused')
        elif not clock.get('refused'):
            problems.append('a photo without jewelry was not answered with a request for a better one')
        return line
    if digest(run / 'delivered' / code) != clock['digest']:
        problems.append('the delivery was changed after its time was taken')
    if not result.exists():
        problems.append('not checked')
        return line
    got = _read(result)
    line['engines'].append(got.get('engine'))
    problems += got.get('problems', [])
    line |= {k: got[k] for k in ('standard', 'lightweight', 'lightweight_reason') if k in got}
    if 'standard' not in got and not got.get('problems'):
        problems.append('the check measured nothing')
    if not reading.exists():
        problems.append('no card readings')
    else:
        counted = _read(reading)
        line['card'] = f"{counted['yes']}/{counted['of']}"
        if counted['of'] != READINGS or not counted['same_piece']:
            problems.append(f"card: {line['card']} same piece")
    return line


def bar(data: dict, lines: list[dict], engine: str) -> list[str]:
    """Why this run is not the proof; empty only for a PASS."""
    why = []
    jewelry = [(code, r) for code, r in data['photos'].items() if not r['refusal']]
    if data['rehearsal'] or data['split'] != PROOF_SPLIT:
        why.append(f'not a run on the {PROOF_SPLIT} photos')
    kinds = Counter(r['kind'] for _, r in jewelry)
    short = {k: kinds[k] for k in proof_run.KINDS if kinds[k] != PER_KIND}
    if short:
        why.append(f'the proof is {PER_KIND} photos of each kind; this run has {short}')
    hard = sum(r['difficulty'] in ('very_complex', 'complex') for _, r in jewelry)
    if hard < MIN_HARD:
        why.append(f'{hard} photos of sculptural or luxury work, {MIN_HARD} are needed')
    seen = {engine, *(e for x in lines for e in x.get('engines', []))}
    if '+' in data['engine'] or seen != {data['engine']}:
        why.append('the engine was not frozen: it changed during the run or had uncommitted changes')
    failed = sum(bool(x['problems']) for x in lines)
    if failed:
        why.append(f'{failed} of {len(lines)} photos failed')
    return why


def _weight(line: dict, name: str) -> str:
    if name in line:
        return f"{line[name]['grams']:.2f}"
    return 'none: ' + line['lightweight_reason'] if name == 'lightweight' and line.get('lightweight_reason') else '-'


def _cell(text) -> str:
    return str(text).replace('|', '/').replace('\n', ' ')


def table(lines: list[dict], why: list[str]) -> str:
    head = ('photo', 'kind', 'minutes', 'castable', 'printers yes', 'casters yes', 'standard g', 'lightweight g', 'card',
            'result')
    rows = []
    for x in lines:
        std = x.get('standard')
        rows.append((x['code'], x['kind'], x['minutes'] if x['minutes'] is not None else '-',
                     ('yes' if std['castable'] else 'no') if std else '-',
                     ', '.join(std['printers']) or 'none' if std else '-',
                     len(std['casters']) if std else '-', _weight(x, 'standard'), _weight(x, 'lightweight'),
                     x.get('card', '-'), '; '.join(x['problems']) or 'pass'))
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(_cell(c) for c in row) + ' |' for row in rows]
    passed = sum(not x['problems'] for x in lines)
    out += ['', f'**{"FAIL" if why else "PASS"}**: {passed} of {len(lines)} photos pass; the bar is 60 of 60.']
    return '\n'.join(out + [f'- {w}' for w in why]) + '\n'


def report(run: Path, now=time.time) -> tuple[str, bool]:
    data = load(run)
    lines = [score(run, code, row, now) for code, row in sorted(data['photos'].items())]
    why = bar(data, lines, engine_state())
    text = table(lines, why)
    (run / 'report.md').write_text(text, encoding='utf-8')
    return text, not why


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    cmd = {name: sub.add_parser(name) for name in ('new', 'start', 'deliver', 'check', 'answers', 'report')}
    for p in cmd.values():
        p.add_argument('run', type=Path)
    source = cmd['new'].add_mutually_exclusive_group(required=True)
    source.add_argument('--split')
    source.add_argument('--rows', type=Path)
    for name in ('start', 'deliver', 'answers'):
        cmd[name].add_argument('code')
    cmd['deliver'].add_argument('folder', type=Path, nargs='?')
    cmd['deliver'].add_argument('--refused', help='the request for a better photo, for one that shows no jewelry')
    cmd['check'].add_argument('codes', nargs='*')
    cmd['answers'].add_argument('files', type=Path, nargs='+')
    a = parser.parse_args(argv)
    a.run = a.run.resolve()
    if a.command == 'new':
        data = new(a.run, a.split, a.rows)
        print(f"{len(data['photos'])} photos: p01 .. p{len(data['photos']):02d}; engine {data['engine'][:12]}")
    elif a.command == 'start':
        data = load(a.run, a.code)
        photo = start(a.run, a.code)
        row = data['photos'][a.code]
        order = order_of(row['kind'] or 'ring', row['size'])       # a neutral order: it must not say "no jewelry here"
        print(f'{a.code}: {photo}\norder: {json.dumps(order)}')
    elif a.command == 'deliver':
        print(f'{a.code}: delivered after {deliver(a.run, a.code, a.folder, a.refused):.1f} minutes')
    elif a.command == 'check':
        check(a.run, a.codes)
    elif a.command == 'answers':
        counted = answers(a.run, a.code, a.files)
        print(f"{a.code}: {counted['yes']}/{counted['of']} same piece")
    else:
        text, passed = report(a.run)
        print(text)
        return 0 if passed else 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
