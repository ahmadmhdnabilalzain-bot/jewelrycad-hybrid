"""Writes a finished piece's record, agent/pieces/<id>/sign_off.json, from today's sign-off and a card reading.

    uv run python tools/sign_record.py sign H5 N5 ...                      # sign both weights and record them
    uv run python tools/sign_record.py card <readings.json> k01=H5 ...     # record what the card readers answered

`sign` builds the piece from its own build.py and its photo (analysis/proof_plan/sets/known.yaml) and signs the two
weights in two processes, so a large mesh does not hold both in memory. Its files stay under data/proof/signed/<id>/.
A record that was "withdrawn" stays withdrawn until a new sign-off passes. A card verdict is kept only while the piece's
scripts are those the readers saw (judged.build). `card` reads {name, answers} rows, as the reading workflow returns.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import yaml  # noqa: E402

import bench_exam  # noqa: E402
import proof_run  # noqa: E402
from bench import judging, versions  # noqa: E402

PIECES = ROOT / 'agent/pieces'
KNOWN = ROOT / 'analysis/proof_plan/sets/known.yaml'
OUT = proof_run.DATA / 'signed'
KEPT = ('hand_verdict', 'judged_before')        # history of a record that no sign-off reproduces
STEPS = ('standard', 'lightweight')


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, default=str) + '\n', encoding='utf-8')


def _build(piece_id: str):
    folder = PIECES / piece_id
    rows = {r['id']: r for r in yaml.safe_load(KNOWN.read_text(encoding='utf-8'))['designs']}
    if piece_id not in rows:
        raise KeyError(f'{piece_id}: no photo row in {KNOWN}')
    photo = Path(proof_run.fetch_file(rows[piece_id]['photo'], proof_run.DATA / 'in' / piece_id)).resolve()
    sys.path.insert(0, str(folder))
    return bench_exam.load_build(folder).build(photo)


def step(piece_id: str, name: str) -> None:
    """One weight, in this process: writes OUT/<id>/<name>.json."""
    out = OUT / piece_id
    piece = _build(piece_id)
    if name == 'standard':
        result = {'report': versions.standard(piece, out)}
    else:
        signed = json.loads((out / 'standard.json').read_text(encoding='utf-8'))['report']
        report, reason = versions.lightweight(piece, signed, out)
        result = {'report': report, 'reason': reason}
    _write(out / f'{name}.json', result)


def _names_only(report: dict) -> dict:
    """The report with its files by name: the folders they were written in are this machine's."""
    return report | {'files': {k: Path(v).name for k, v in report.get('files', {}).items()}}


def merged(old: dict, standard: dict, light: dict | None, reason: str | None, digest: str) -> dict:
    """The new record: today's sign-off, and of the old record only what still holds."""
    record = _names_only(standard)
    if light:
        record['lightweight'] = _names_only(light)
    else:
        record['lightweight_reason'] = reason
    record |= {k: old[k] for k in KEPT if k in old}
    judged = old.get('judged')
    if judged and judged.get('build') == digest:
        record['judged'] = judged
    if 'withdrawn' in old and not record['castable']:
        record['withdrawn'] = old['withdrawn']
    return record


def sign(piece_id: str) -> dict:
    out = OUT / piece_id
    out.mkdir(parents=True, exist_ok=True)
    for name in STEPS:
        (out / f'{name}.json').unlink(missing_ok=True)
        run = subprocess.run([sys.executable, __file__, '_step', piece_id, name], cwd=ROOT, check=False,
                             capture_output=True, text=True)
        if run.returncode:
            (out / f'{name}.log').write_text(run.stdout + run.stderr, encoding='utf-8')
            raise RuntimeError(f'{piece_id}: the {name} sign-off stopped with exit {run.returncode}; '
                               f'see {out / f"{name}.log"}')
    standard = json.loads((out / 'standard.json').read_text(encoding='utf-8'))['report']
    light = json.loads((out / 'lightweight.json').read_text(encoding='utf-8'))
    path = PIECES / piece_id / 'sign_off.json'
    old = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    record = merged(old, standard, light['report'], light['reason'], bench_exam.build_digest(PIECES / piece_id))
    _write(path, record)
    return record


def card(readings: Path, names: dict[str, str]) -> None:
    raw = json.loads(readings.read_text(encoding='utf-8'))
    rows = {r['name']: r['answers'] for r in (raw.get('result', raw) if isinstance(raw, dict) else raw)}
    missing = sorted(set(names) - set(rows))
    if missing:
        raise KeyError(f'{readings}: no answers for {missing}')
    for name, piece_id in names.items():
        judged = judging.record(PIECES / piece_id / 'sign_off.json', judging.tally(rows[name]),
                                date=dt.date.today().isoformat(), build=bench_exam.build_digest(PIECES / piece_id))
        print(f"{piece_id}: {judged['yes']}/{judged['of']} same piece")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('sign').add_argument('ids', nargs='+')
    cards = sub.add_parser('card')
    cards.add_argument('readings', type=Path)
    cards.add_argument('names', nargs='+', metavar='NAME=ID')
    one = sub.add_parser('_step')
    one.add_argument('id')
    one.add_argument('name', choices=STEPS)
    args = parser.parse_args(argv)
    if args.command == '_step':
        step(args.id, args.name)
    elif args.command == 'card':
        card(args.readings, dict(pair.split('=', 1) for pair in args.names))
    else:
        failed = []
        for piece_id in args.ids:
            try:
                record = sign(piece_id)
            except RuntimeError as error:                       # one piece stopping does not stop the others
                print(error, flush=True)
                failed.append(piece_id)
                continue
            light = record.get('lightweight')
            print(f"{piece_id}: castable {record['castable']}, {record['grams']} g, lightweight "
                  f"{light['grams'] if light else record['lightweight_reason'][:120]}", flush=True)
        return 1 if failed else 0
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
