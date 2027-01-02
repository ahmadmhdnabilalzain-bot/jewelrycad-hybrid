"""Writes a finished piece's record, agent/pieces/<id>/sign_off.json, from today's sign-off and a card reading.

    uv run python tools/sign_record.py sign H5 N5 ...                      # sign both weights and record them
    uv run python tools/sign_record.py sign rehearsal_r1=ring.jpg          # a piece with no photo row: give its photo
    uv run python tools/sign_record.py card <readings.json> k01=H5 .. --finish "as delivered"  # record what the card readers answered

`sign` builds the piece from its own build.py and its photo (analysis/proof_plan/sets/known.yaml, or ID=PHOTO) and signs
the two weights in two processes, so a large mesh does not hold both in memory. A build.py that takes `light=True` builds
its own lightweight; else bench.versions lightens the standard one. Its files stay under data/proof/signed/<id>/,
with <weight>.log: what that weight's sign-off printed, the seconds of each of its steps among it.
A record that was "withdrawn" stays withdrawn until a new sign-off passes. A passing record is never written over by a
run that fails (the standard is not castable, or a lightweight that passed now fails): that run goes to
sign_off.failed.json beside it. `sign --trial` writes sign_off.trial.json and leaves the record alone. A card verdict is tied to the signed metal and
stones ("shape", judged.build) and is dropped when they change; one never tied to a shape is kept and counts as
"judged, shape unknown" (bench.finished). Each record carries a "stamp": round and minutes (see stamp()).
`card` reads {name, answers} rows, as the reading workflow returns.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import yaml  # noqa: E402

import bench_exam  # noqa: E402
import proof_run  # noqa: E402
from bench import judging, versions  # noqa: E402
from bench.piece import own_lighter, shape_of  # noqa: E402

PIECES = ROOT / 'agent/pieces'
KNOWN = ROOT / 'analysis/proof_plan/sets/known.yaml'
OUT = proof_run.DATA / 'signed'
KEPT = ('hand_verdict', 'judged_before')        # history of a record that no sign-off reproduces
STEPS = ('standard', 'lightweight')


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, default=str) + '\n', encoding='utf-8')


def _photo(piece_id: str, given: Path | None) -> Path:
    if given is not None:
        return given.resolve(strict=True)
    rows = {r['id']: r for r in yaml.safe_load(KNOWN.read_text(encoding='utf-8'))['designs']}
    row = bench_exam.photo_row(PIECES / piece_id, rows)
    if row is None:
        raise KeyError(f'{piece_id}: no photo row in {KNOWN} and no photo.yaml; give it as {piece_id}=PHOTO')
    return Path(proof_run.fetch_file(row['photo'], proof_run.DATA / 'in' / piece_id)).resolve()


def step(piece_id: str, name: str, given: Path | None = None) -> None:
    """One weight, in this process: writes OUT/<id>/<name>.json."""
    out, photo = OUT / piece_id, _photo(piece_id, given)
    build = bench_exam.load_build(PIECES / piece_id)
    piece = build(photo)
    elements, unread = bench_exam.reading_of(PIECES / piece_id)
    if name == 'standard':
        report = versions.standard(piece, out, photo, elements=elements)
        report['notes'] += unread
        result = {'shape': shape_of(piece), 'report': report}
    else:
        signed = json.loads((out / 'standard.json').read_text(encoding='utf-8'))['report']
        given = [piece]
        del piece                           # handed over, not held: `lightweight` lets it go once the two are compared
        report, reason = versions.lightweight(given.pop(), signed, out, own_lighter(build, photo), photo, elements=elements)
        if report:
            report['notes'] += unread
        result = {'report': report, 'reason': reason}
    _write(out / f'{name}.json', result)


def _names_only(report: dict) -> dict:
    """The report with its files by name: the folders they were written in are this machine's."""
    return report | {'files': {k: Path(v).name for k, v in report.get('files', {}).items()}}


def merged(old: dict, standard: dict, light: dict | None, reason: str | None, shape: str) -> dict:
    """The new record: today's sign-off, and of the old record only what still holds. A verdict is dropped when the
    signed shape changed. A record from before shapes keeps its verdict, untied: nobody can say what the readers saw."""
    record = _names_only(standard) | {'shape': shape}
    if light:
        record['lightweight'] = _names_only(light)
    else:
        record['lightweight_reason'] = reason
    record |= {k: old[k] for k in KEPT if k in old}
    judged = old.get('judged')
    moved = judged and judged.get('build') == old.get('shape') != shape       # it was tied, and the shape changed
    if judged and not moved:
        record['judged'] = judged
    elif judged and judged.get('remarks'):       # never a yes; what a judge holds against it is looked at again
        now = judged | {'build': shape}
        record['judged'] = now | {'same_piece': judging.passes(now)}
    if 'withdrawn' in old and not record['castable']:
        record['withdrawn'] = old['withdrawn']
    return record


def stamp(old: dict, shape: str, sign_minutes: float, now: dt.datetime) -> dict:
    """What makes a piece fast or slow, counted from its first stamped sign-off: the round (a new one each time the signed
    shape changes), the minutes since that first one, and the minutes this sign-off took."""
    before = old.get('stamp')
    first = before['first_signed'] if before else now.isoformat(timespec='seconds')
    return {'round': before['round'] + (old.get('shape') != shape) if before else 1,
            'first_signed': first, 'signed': now.isoformat(timespec='seconds'),
            'minutes': round((now - dt.datetime.fromisoformat(first)).total_seconds() / 60, 1),
            'sign_minutes': round(sign_minutes, 1)}


def light_refused(record: dict) -> bool:
    """Whether a lighter version was made and refused, by the sign-off or for what it shows or saves: not the same as a piece
    that has no room for one."""
    why = str(record.get('lightweight_reason') or '')
    return 'fails the sign-off' in why or why.startswith("the builder's lighter piece")


def kept_back(old: dict, record: dict) -> bool:
    """Whether writing `record` would put a failing run in the place of a passing record."""
    if not old.get('castable') or 'withdrawn' in old:
        return False
    # a real lighter version replaced by the standard's own files is lost too
    said = [(r.get('lightweight') or {}).get('lightening', {}).get('strategy') for r in (old, record)]
    lost = isinstance(old.get('lightweight'), dict) and (light_refused(record) or (
        said[1] == versions.NOTHING and said[0] != versions.NOTHING))
    return not record['castable'] or lost


def sign(piece_id: str, photo: Path | None = None, trial: bool = False) -> dict:
    """The record, with 'written' naming the file it went to when that is not sign_off.json.""" 
    started = time.monotonic()
    out = OUT / piece_id
    out.mkdir(parents=True, exist_ok=True)
    for name in STEPS:
        (out / f'{name}.json').unlink(missing_ok=True)
        # written as the step runs, not after it: what a killed step had done, and how long each part took, is there
        log, began = out / f'{name}.log', time.monotonic()
        with log.open('w', encoding='utf-8') as told:
            run = subprocess.run([sys.executable, __file__, '_step', piece_id, name,
                                  *([str(photo.resolve())] if photo else [])],
                                 cwd=ROOT, check=False, stdout=told, stderr=subprocess.STDOUT,
                                 env=os.environ | {'PYTHONUNBUFFERED': '1'})
        with log.open('a', encoding='utf-8') as told:
            told.write(f'sign_record: {name} {time.monotonic() - began:.0f} s, exit {run.returncode}\n')
        if run.returncode:
            raise RuntimeError(f'{piece_id}: the {name} sign-off stopped with exit {run.returncode}; see {log}')
        print(f'{piece_id}: {name} done after {(time.monotonic() - started) / 60:.0f} min', file=sys.stderr, flush=True)
    signed = json.loads((out / 'standard.json').read_text(encoding='utf-8'))
    light = json.loads((out / 'lightweight.json').read_text(encoding='utf-8'))
    path = PIECES / piece_id / 'sign_off.json'
    old = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    record = merged(old, signed['report'], light['report'], light['reason'], signed['shape'])
    record['stamp'] = stamp(old, signed['shape'], (time.monotonic() - started) / 60,
                            dt.datetime.now(dt.timezone.utc).replace(microsecond=0))
    beside = 'trial' if trial else 'failed' if kept_back(old, record) else None
    if beside:
        path = path.with_name(f'sign_off.{beside}.json')
    else:
        path.with_name('sign_off.failed.json').unlink(missing_ok=True)       # an older failure says nothing now
    _write(path, record)
    return record | ({'written': path.name} if beside else {})


def card(readings: Path, names: dict[str, str], finish: str | None = None) -> None:
    raw = json.loads(readings.read_text(encoding='utf-8'))
    rows = {r['name']: r['answers'] for r in (raw.get('result', raw) if isinstance(raw, dict) else raw)}
    missing = sorted(set(names) - set(rows))
    if missing:
        raise KeyError(f'{readings}: no answers for {missing}')
    for name, piece_id in names.items():
        path = PIECES / piece_id / 'sign_off.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        shape = data.get('shape')
        if not shape:
            raise ValueError(f'{path}: no signed shape to tie the verdict to; run `sign_record.py sign {piece_id}` first')
        if not data.get('stamp', {}).get('round'):
            raise ValueError(f'{path}: no round to record; run `sign_record.py sign {piece_id}` first')
        if not finish:
            raise ValueError(f'{path}: say what the pictures showed on top of the files (finish), or "as delivered"')
        judged = judging.record(path, judging.tally(rows[name]), date=dt.date.today().isoformat(), build=shape,
                                round=data['stamp']['round'], finish=finish)
        print(f"{piece_id}: {judged['yes']}/{judged['of']} same piece")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    signing = sub.add_parser('sign')
    signing.add_argument('ids', nargs='+')
    signing.add_argument('--trial', action='store_true', help='write sign_off.trial.json; the record stays as it is')
    cards = sub.add_parser('card')
    cards.add_argument('readings', type=Path)
    cards.add_argument('names', nargs='+', metavar='NAME=ID')
    cards.add_argument('--finish', required=True, help='what the pictures showed on top of the files, or "as delivered"')
    one = sub.add_parser('_step')
    one.add_argument('id')
    one.add_argument('name', choices=STEPS)
    one.add_argument('photo', type=Path, nargs='?')
    args = parser.parse_args(argv)
    if args.command == '_step':
        step(args.id, args.name, args.photo)
    elif args.command == 'card':
        card(args.readings, dict(pair.split('=', 1) for pair in args.names), args.finish)
    else:
        failed = []
        for given in args.ids:
            piece_id, _, photo = given.partition('=')
            try:
                record = sign(piece_id, Path(photo) if photo else None, trial=args.trial)
            except RuntimeError as error:                       # one piece stopping does not stop the others
                print(error, flush=True)
                failed.append(piece_id)
                continue
            light = record.get('lightweight')
            if not record['castable'] or light_refused(record):
                failed.append(piece_id)                         # refused is not success, whatever was written
            print(f"{piece_id}: castable {record['castable']}, {record['grams']} g, lightweight "
                  f"{light['grams'] if light else record['lightweight_reason'][:120]}", flush=True)
            if 'written' in record:
                print(f"{piece_id}: written to {record['written']}; sign_off.json is as it was", flush=True)
        return 1 if failed else 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
