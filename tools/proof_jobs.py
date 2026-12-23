"""The score of the agent's jobs: one photo in, both weights out, castable, the same piece by readers who built nothing,
within one hour (HANDOVER.md §1).

    uv run python tools/proof_jobs.py <set.yaml | RUN/run.json> <job folder or folder of jobs>...

The photos that count are those of the set, never the folders shown: a set file of tools/proof_run.py (id, kind,
photo.sha256, size, expect) or the run.json of `tools/proof_score.py new`. A job of `python -m jeweller.play` is matched
to its photo by the SHA-256 it recorded at `start`. A photo fails with no job, with more than one, with a job that has no
result (out of time, stopped), or with anything short of a delivery. Its hour runs from the time it was handed out in the
committed record (analysis/proof_plan/photos/spent.txt), so a second try in a fresh folder gets no new hour; a photo not
in the record is timed by its job alone, and the score says it is practice.

This reads what the jobs recorded. The files are judged again from disk by `proof_score.py deliver` and `check`.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]

import yaml  # noqa: E402

import photo_bank  # noqa: E402
import proof_run  # noqa: E402
import proof_score  # noqa: E402
from bench import judging  # noqa: E402
from bench.finished import REASON_UP_TO_G  # noqa: E402

HOUR_MIN = 60
SAME_MM = 0.02


def set_rows(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    if 'photos' in data:                                                  # proof_score's run.json
        rows = [{'id': code, 'kind': r['kind'], 'sha256': r['sha256'], 'size': r['size'], 'refusal': r['refusal']}
                for code, r in sorted(data['photos'].items())]
    else:
        rows = [{'id': r['id'], 'kind': r['kind'], 'sha256': r['photo']['sha256'], 'size': r.get('size'),
                 'refusal': r.get('expect') == 'refusal'} for r in proof_run.load_set(path)]
    if len({r['sha256'] for r in rows}) != len(rows):
        raise SystemExit(f'proof_jobs: {path} lists one photo twice')
    return rows


def jobs_of(folders: list[Path]) -> dict[str, list[tuple[Path, dict]]]:
    """{photo sha256: its jobs, first started first}. A job that names no photo stops the score: it could be anyone's."""
    out: dict = {}
    for given in folders:
        if not given.is_dir():
            raise SystemExit(f'proof_jobs: {given} is not a folder')
        found = [given] if (given / 'play.json').is_file() else sorted(f.parent for f in given.glob('*/play.json'))
        for folder in found:
            try:
                info = proof_score._read(folder / 'play.json')
                out.setdefault(info['photo_sha256'], []).append((folder, info))
            except (OSError, ValueError, KeyError) as e:
                raise SystemExit(f'proof_jobs: {folder}/play.json does not say which photo it was: {e!r}') from e
    return {sha: sorted(jobs, key=lambda j: j[1]['started']) for sha, jobs in out.items()}


def order_problems(row: dict, order: dict) -> list[str]:
    bangle = row['kind'] == 'bangle'
    want = proof_score.order_of(row['kind'], row['size'])
    want |= {'kind': 'bracelet' if bangle else row['kind'], 'bangle': bangle}
    wrong = [f'{k} {order.get(k)!r}, the set orders {v!r}' for k, v in want.items()
             if (abs((order.get(k) or 0) - v) > SAME_MM if isinstance(v, float) else order.get(k) != v)]
    return [f'the order: {"; ".join(wrong)}'] if wrong else []


def _weight(block: dict) -> float:
    return (block.get('weight') or {}).get('total_g', block.get('grams'))


def delivery(folder: Path, result: dict, line: dict) -> list[str]:
    """What a delivered job does not show. Raises OSError, ValueError, KeyError or TypeError for a damaged record."""
    out = folder / 'handover' / Path(result['folder']).name             # the folder may have been copied since
    rep = proof_score._read(out / 'handover.json')
    wrong = []
    measured = rep['measured']
    if not (rep['accepted'] and measured['castable']):
        wrong.append('not accepted as castable')
    line['standard'] = _weight(measured)
    versions = {'standard': rep}
    if rep.get('lightweight'):
        versions['lightweight'] = rep['lightweight']
        line['lightweight'] = _weight(rep['lightweight'])
    elif not (rep.get('lightweight_reason') and measured['grams'] <= REASON_UP_TO_G):
        wrong.append(f'no lightweight version (only up to {REASON_UP_TO_G} g does a reason count)')
    for name, block in versions.items():
        stl = out / name / Path(block['files']['stl']).name
        if not (stl.is_file() and stl.stat().st_size):
            wrong.append(f'the {name} STL is not there')
    verdict = rep['verdict']
    line['card'] = f"{verdict['yes']}/{verdict['of']}"
    if not (verdict['same_piece'] and verdict['yes'] >= judging.NEEDED):
        wrong.append(f'not the same piece: {line["card"]}')
    asked = [a for a in folder.glob('readers/ask_*') if (a / 'answer.json').is_file()
             and (a / 'schema.json').read_text(encoding='utf-8') != 'null']          # a judge's, not a coarse look
    if len(asked) < verdict['of']:
        wrong.append(f'{len(asked)} answers of readers on disk for a verdict of {verdict["of"]}')
    return wrong


def looked_up(folder: Path) -> str:
    """What the job asked the workshop, was briefed on and read (knowledge.json, written by jeweller.workshop).
    Raises OSError, ValueError, KeyError or TypeError for a damaged record."""
    record = folder / 'knowledge.json'
    if not record.is_file():
        return 'no knowledge.json'
    rows = proof_score._read(record)
    asked = [f'"{" ".join(r["question"].split())}"' for r in rows if r['tool'] == 'ask']
    briefed = [p for r in rows if r['tool'] == 'brief' for p in r['pages']]
    read = [r['path'] for r in rows if r['tool'] == 'read']
    return '; '.join(f'{word} {", ".join(dict.fromkeys(of)) or "nothing"}'
                     for word, of in (('asked', asked), ('briefed', briefed), ('read', read)))


def score(row: dict, jobs: list, spent: int | None, now: float) -> dict:
    """One photo's line. An empty list of problems is the only pass."""
    line = {'id': row['id'], 'kind': row['kind'], 'problems': []}
    problems = line['problems']
    if not jobs:
        problems.append('never run')
        return line
    if len(jobs) > 1:
        problems.append(f'started {len(jobs)} times: {", ".join(f.name for f, _ in jobs)}')
    folder, info = jobs[0]
    started = info['started']
    since = started if spent is None else spent
    try:
        line['looked_up'] = looked_up(folder)
    except (OSError, ValueError, KeyError, TypeError) as e:
        problems.append(f'knowledge.json cannot be read: {type(e).__name__}: {e}')
    if started < since - 1:
        problems.append('built before the photo was handed out')
    try:
        if not (folder / 'result.json').is_file():
            line['minutes'] = round((now - since) / 60, 1)
            problems.append('not finished: no result')
            return line
        result = proof_score._read(folder / 'result.json')
        line['minutes'] = round((started - since) / 60 + result['minutes'], 1)
        if line['minutes'] > HOUR_MIN:
            problems.append('over one hour')
        status = result['status']
        if row['refusal']:
            if status != 'needs_better_photo':
                problems.append(f'a photo to refuse was not refused: {status}')
            return line
        problems += order_problems(row, info['order'])
        if status != 'delivered':
            said = result.get('why') or result.get('needed')
            problems.append(f'{status}: {said}' if said else status)
            return line
        problems += delivery(folder, result, line)
    except (OSError, ValueError, KeyError, TypeError) as e:
        problems.append(f'its record cannot be read: {type(e).__name__}: {e}')
    return line


def table(rows: list[dict], lines: list[dict], spent: dict, strangers: list[str]) -> tuple[str, bool]:
    head = ('photo', 'kind', 'minutes', 'standard g', 'lightweight g', 'card', 'result')
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    for x in lines:
        cells = [x['id'], x['kind'], x.get('minutes', '-'),
                 *(f'{x[k]:.2f}' if k in x else '-' for k in ('standard', 'lightweight')), x.get('card', '-'),
                 '; '.join(x['problems']) or 'pass']
        out.append('| ' + ' | '.join(proof_run._cell(c) for c in cells) + ' |')
    passed = sum(not x['problems'] for x in lines)
    practice = sum(r['sha256'] not in spent for r in rows)
    ok = passed == len(rows)
    word = 'FAIL' if not ok else 'PASS (practice, not the proof)' if practice else 'PASS'
    out += ['', f'**{word}**: {passed} of {len(rows)} photos pass.']
    if practice:
        out.append(f'- practice: {practice} photos have no record of being handed out; their clock is the job\'s own')
    if strangers:
        out.append(f'- jobs whose photo is not in the set: {", ".join(strangers)}')
    out += ['', '### What each job looked up', '',
            *(f'- {x["id"]}: {x["looked_up"]}' for x in lines if 'looked_up' in x)]
    return '\n'.join(out) + '\n', ok


def report(set_path: Path, folders: list[Path], now: float | None = None) -> tuple[str, bool]:
    rows, jobs, spent = set_rows(set_path), jobs_of(folders), photo_bank.read_spent()
    now = time.time() if now is None else now
    lines = [score(r, jobs.get(r['sha256'], []), spent.get(r['sha256']), now) for r in rows]
    listed = {r['sha256'] for r in rows}
    return table(rows, lines, spent, sorted(f.name for sha, of in jobs.items() if sha not in listed for f, _ in of))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('set', type=Path)
    ap.add_argument('jobs', type=Path, nargs='+')
    a = ap.parse_args(argv)
    text, ok = report(a.set, a.jobs)
    print(text)
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
