"""Phase 1 exit test (PLAN.md Phase 1, issue #27): designer STLs stand in for the AI mesh.

For every STL under DATA_DIR:
  - the pipeline (engine/pipeline.py, target size kept) must give a watertight mesh that passes castability
    (PASS, or WARN with a documented reason)
  - rings (finger hole 13–24 mm, and not a decoded non-ring pair in analysis/pairs) are resized to US 5, 7, 9 and 12: ID error ≤ 0.05 mm and the head unchanged
    outside the blend zone (max deviation from a rigid translation ≤ 0.01 mm)

usage:
  uv run python tools/phase1_exit.py DATA_DIR [--out DIR] [--only NAME] [--jobs N] [--shard K/N]
  uv run python tools/phase1_exit.py --merge DIR [DIR ...] --out DIR      # rows from shards → one table
Each file runs in its own process (a crash or OOM costs that file only) and writes OUT/rows/<n>.json as soon as it
is done. Writes OUT/results.json and OUT/PHASE1_EXIT_TABLE.md; exit code 1 when any check fails.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'engine'))
import pipeline  # noqa: E402

SIZES_US = (5, 7, 9, 12)
ID_TOL_MM = 0.05
HEAD_TOL_MM = 0.01
RING_ID_MM = (13.0, 24.0)
PAIRS = Path(__file__).resolve().parent.parent / 'analysis' / 'pairs'
NON_RING = re.compile(r'\b(pendant|earring|bracelet|necklace|bangle|brooch|chain)s?\b', re.I)


def known_non_rings():
    """STL name -> category for decoded pairs (analysis/pairs) that are not rings. In the product the
    category comes from photo understanding; a hole of finger size alone is not a ring (122: an earring's
    14 mm hoop)."""
    out = {}
    for f in PAIRS.glob('*.json'):
        d = json.loads(f.read_text(encoding='utf-8'))
        cat, stl = d.get('category'), d.get('stl_file')
        if isinstance(cat, str) and isinstance(stl, str) and NON_RING.search(cat):
            out[Path(stl.replace('\\', '/')).name] = cat
    return out


def _step(report, name):
    return next((s for s in report['steps'] if s['step'] == name), None)


def check_file(path, job_root, cast_points=3_000_000):
    row = {'file': path.name}
    t = time.time()
    try:
        out = pipeline.build_ring(path, None, job_dir=job_root / path.stem / 'as_is', design=path.stem,
                                  cast_points=cast_points)
        rep = out['report']
        row['watertight'] = rep['output']['watertight']
        cast = _step(rep, 'castability')
        row['castability'] = cast['report'].get('verdict') if cast['status'] == 'ok' else cast['status']
        row['cast_reason'] = cast['report'].get('reason', '') if cast['status'] == 'ok' else cast['report']
        canon = _step(rep, 'canonicalise')['report']
        row['id_mm'] = canon['id_mm']
        category = known_non_rings().get(path.name)
        if category:
            row['category'] = category
        row['ring'] = (canon['source'] == 'shank' and RING_ID_MM[0] <= canon['id_mm'] <= RING_ID_MM[1]
                       and not category)
        row['resize'] = {}
        if row['ring']:  # the repaired, canonical mesh of this run; only the resize step repeats per size
            for us in SIZES_US:
                try:
                    row['resize'][us] = pipeline.resize(out['mesh'], pipeline.target_id_mm(us))[1]
                except Exception as e:
                    row['resize'][us] = {'status': 'failed', 'why': f'{type(e).__name__}: {e}'}
    except Exception as e:
        row['error'] = f'{type(e).__name__}: {e}'
        row['traceback'] = traceback.format_exc(limit=6)
    row['seconds'] = round(time.time() - t, 1)
    row['pass'] = verdict(row)
    return row


def verdict(row):
    if 'error' in row or not row.get('watertight'):
        return False
    if row.get('castability') not in ('PASS', 'WARN') or (row['castability'] == 'WARN' and not row['cast_reason']):
        return False
    for r in row.get('resize', {}).values():
        if 'id_error_mm' not in r or abs(r['id_error_mm']) > ID_TOL_MM or r['head_max_dev_mm'] > HEAD_TOL_MM:
            return False
    return True


def table(rows):
    head = '| File | Watertight | Castability | Ring ID (mm) | ' + ' | '.join(f'US {s} ID err / head dev' for s in SIZES_US) \
        + ' | Pass |'
    lines = [head, '|' + '---|' * (5 + len(SIZES_US))]
    for r in rows:
        cells = [r['file'], str(r.get('watertight', '—')),
                 f"{r.get('castability', '—')}{(': ' + str(r['cast_reason'])[:60]) if r.get('cast_reason') else ''}",
                 f"{r['id_mm']:.2f}" if r.get('ring') else 'not a ring']
        for s in SIZES_US:
            z = r.get('resize', {}).get(s, r.get('resize', {}).get(str(s)))  # str keys after a JSON round trip
            cells.append('—' if z is None else f"{z['id_error_mm']:+.3f} / {z['head_max_dev_mm']:.1e}"
                         if 'id_error_mm' in z else z['status'])
        cells.append('✅' if r['pass'] else '❌ ' + r.get('error', '')[:60])
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines) + '\n'


def unique_stls(data_dir):
    """Every .stl under data_dir, byte-identical duplicates dropped (the release ships 2)."""
    seen, out = set(), []
    for p in sorted(p for p in Path(data_dir).rglob('*') if p.suffix.lower() == '.stl'):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if h not in seen:
            seen.add(h)
            out.append(p)
    return out


def run_isolated(path, row_file, job_root, timeout_s):
    """check_file in a child process; a kill (OOM), crash or timeout becomes that file's error row."""
    cmd = [sys.executable, __file__, '--one', str(path), '--row', str(row_file), '--jobs-dir', str(job_root)]
    try:
        r = subprocess.run(cmd, timeout=timeout_s, capture_output=True, text=True)
        why = None if r.returncode == 0 else f'child exited {r.returncode}' + (
            ' (killed: out of memory?)' if r.returncode in (-9, 137) else '') + f': {r.stderr[-400:]}'
    except subprocess.TimeoutExpired:
        why = f'timeout after {timeout_s} s'
    if why or not row_file.exists():
        row = {'file': path.name, 'error': why or 'no row written'}
        row['pass'] = False
        row_file.write_text(json.dumps(row, default=str))
    return json.loads(row_file.read_text())


def finish(rows, out):
    rows = sorted(rows, key=lambda r: r['file'].lower())
    (out / 'results.json').write_text(json.dumps(rows, indent=1, default=str))
    (out / 'PHASE1_EXIT_TABLE.md').write_text(table(rows))
    n = sum(r['pass'] for r in rows)
    print(f'{n}/{len(rows)} files pass')
    return 0 if rows and n == len(rows) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('data_dir', nargs='?')
    ap.add_argument('--out', default='analysis/phase1')
    ap.add_argument('--only')
    ap.add_argument('--jobs', type=int, default=1, help='files in parallel (castability peaks at a few GB each)')
    ap.add_argument('--shard', default='0/1', help='K/N: this run takes every N-th file starting at K')
    ap.add_argument('--timeout', type=int, default=5400, help='seconds per file')
    ap.add_argument('--merge', nargs='+', help='folders holding rows/*.json from shards')
    ap.add_argument('--one', help=argparse.SUPPRESS)
    ap.add_argument('--row', help=argparse.SUPPRESS)
    ap.add_argument('--jobs-dir', help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.one:  # child process: one file
        Path(a.row).write_text(json.dumps(check_file(Path(a.one), Path(a.jobs_dir)), default=str))
        return 0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.merge:
        return finish([json.loads(f.read_text()) for d in a.merge for f in sorted(Path(d).rglob('rows/*.json'))], out)
    paths = unique_stls(a.data_dir)
    if a.only:
        paths = [p for p in paths if a.only in p.name]
    k, n = map(int, a.shard.split('/'))
    work = [(i, p) for i, p in enumerate(paths) if i % n == k]
    (out / 'rows').mkdir(exist_ok=True)

    def one(item):
        i, p = item
        row = run_isolated(p, out / 'rows' / f'{i:02d}.json', out / 'jobs' / f'{i:02d}', a.timeout)
        print(json.dumps({k_: v for k_, v in row.items() if k_ != 'traceback'}, default=str), flush=True)
        return row

    with ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(one, work))
    return finish(rows, out)


if __name__ == '__main__':
    sys.exit(main())
