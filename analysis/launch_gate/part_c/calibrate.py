"""Calibration of the house-level finish bar (engine/finish_metrics.HOUSE; analysis/launch_gate/PART_C.md §2).

The bar must pass every designer file (production-proven, ledger #23) and fail every raw Tripo mesh. This measures
both sets with engine/finish_metrics.measure and writes one JSON row per file:

    designer   every decoded training pair STL (tools/symmetry_calibration.PAIR_OF + crossrod) and the 11 files of
               training_designer_stl.zip, in mm (engine/units)
    tripo      the raw Tripo GLB of every training pair with a cached mesh (release gate-meshes, mermaid-single from
               complex-multiview), scaled to its designer file's largest extent (a GLB has no units)

Holdout designer files are never read here (blind protocol). 0 Tripo credits: cached meshes only.

usage:
    uv run python analysis/launch_gate/part_c/calibrate.py measure --designer DIR [--extra DIR] [--tripo DIR] --out rows.jsonl
    uv run python analysis/launch_gate/part_c/calibrate.py table rows.jsonl [--tripo-castability tc.json] > table.md
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))


def pair_files(designer_dir: Path) -> dict:
    """{pair_id: designer STL} from a folder made by tools/launch_gate_c.designer_stls (<pair>.stl)."""
    import launch_gate_c as C
    ids = {r['id'] for r in C.plan()['pairs'] if r['kind'] == 'training'}
    return {p.stem: p for p in sorted(designer_dir.glob('*.stl')) if p.stem in ids}


def one(args):
    kind, name, path, scale_to = args
    import finish_metrics as F
    try:
        m = F.measure(F.load(path, scale_to))
        return {'kind': kind, 'name': name, 'file': Path(path).name, 'scale_to': scale_to} | m | \
            {'house': F.house_level(m)}
    except Exception as e:
        return {'kind': kind, 'name': name, 'file': Path(path).name, 'error': f'{type(e).__name__}: {e}'[:300]}


def measure(designer_dir: Path, tripo_dir: Path | None, out: Path, jobs: int = 3, only=None, extra: Path | None = None):
    import finish_metrics as F
    pairs = pair_files(designer_dir)
    todo = [('designer', pid, str(p), None) for pid, p in pairs.items()]
    for p in sorted(extra.glob('*.stl')) if extra else []:  # training_designer_stl.zip: designer files without a photo
        todo.append(('designer', f'zip:{p.stem}', str(p), None))
    if tripo_dir:
        for pid, p in pairs.items():
            g = next((tripo_dir / n for n in (f'{pid}.glb', f'{pid}-single.glb') if (tripo_dir / n).exists()), None)
            if g:
                ext = float(max(F.load(p).extents))
                todo.append(('tripo', pid, str(g), round(ext, 3)))
    if only:
        todo = [t for t in todo if t[1] in only]
    done = set()
    if out.exists():
        done = {(r['kind'], r['name']) for r in map(json.loads, out.read_text().splitlines()) if 'error' not in r}
    todo = [t for t in todo if (t[0], t[1]) not in done]
    print(f'{len(todo)} files to measure', flush=True)
    with ProcessPoolExecutor(jobs) as ex, out.open('a') as f:
        for r in ex.map(one, todo):
            f.write(json.dumps(r, default=str) + '\n')
            f.flush()
            print(r['kind'], r['name'], r.get('error') or r['house']['failing'], flush=True)


def cast_verdict(kind, name, tripo_cast: dict):
    """Designer files: analysis/CASTABILITY_CALIBRATION.md (0 of 47 FAIL, every designer file here included);
    raw Tripo meshes: measured by `castability` below (tripo_castability.json)."""
    if kind == 'designer':
        return 'not fail'
    return (tripo_cast.get(name) or {}).get('verdict')


def table(paths, tripo_cast: dict | None = None) -> str:
    import finish_metrics as F
    tripo_cast = tripo_cast or {}
    rows = {}
    for p in paths:
        for r in map(json.loads, Path(p).read_text().splitlines()):
            rows[(r['kind'], r['name'])] = r
    cols = list(F.HOUSE) + ['edge_crispness', 'crisp_edge_share', 'sharp_edge_share']
    L = ['| Kind | File | ' + ' | '.join(cols) + ' | castability | House level |',
         '|---|---|' + '---|' * (len(cols) + 2)]
    for (kind, name), r in sorted(rows.items()):
        if 'error' in r:
            L.append(f'| {kind} | {name} | ' + ' | '.join('—' for _ in cols) + f" | error: {r['error'][:80]} |")
            continue
        cv = cast_verdict(kind, name, tripo_cast)
        h = F.house_level(r, castability=None if cv in (None, 'not fail') else cv)
        cells = []
        for c in cols:
            v = r.get(c)
            cells.append('—' if v is None else (f'**{v}**' if c in h['failing'] else f'{v}'))
        cells.append(f'**{cv}**' if 'castability' in h['failing'] else str(cv or '—'))
        L.append(f'| {kind} | {name} | ' + ' | '.join(cells) + f" | {'PASS' if h['passed'] else 'FAIL'} |")
    by = {}
    for (kind, name), r in rows.items():
        if 'error' not in r:
            cv = cast_verdict(kind, name, tripo_cast)
            by.setdefault(kind, []).append(F.house_level(r, castability=None if cv in (None, 'not fail') else cv)['passed'])
    L += ['', ' · '.join(f'{k}: {sum(v)}/{len(v)} house level' for k, v in sorted(by.items()))]
    return '\n'.join(L) + '\n'


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('measure')
    m.add_argument('--designer', required=True)
    m.add_argument('--tripo')
    m.add_argument('--extra', help='training_designer_stl.zip extracted (designer files without a photo)')
    m.add_argument('--out', required=True)
    m.add_argument('--jobs', type=int, default=3)
    m.add_argument('--only', nargs='*')
    t = sub.add_parser('table')
    t.add_argument('rows', nargs='+')
    t.add_argument('--tripo-castability', help='JSON {pair: {verdict}} of the raw Tripo meshes')
    a = ap.parse_args(argv)
    if a.cmd == 'measure':
        measure(Path(a.designer), Path(a.tripo) if a.tripo else None, Path(a.out), a.jobs, a.only,
                Path(a.extra) if a.extra else None)
    else:
        tc = json.loads(Path(a.tripo_castability).read_text()) if a.tripo_castability else {}
        print(table(a.rows, tc), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
