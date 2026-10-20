"""Run engine/repair.py on the 7 Phase 0 Tripo GLBs and write the results table.

Usage (cloud session or CI, never a laptop):
    gh release download phase0-tripo -R ahmadmhdnabilalzain-bot/jewelrycad-hybrid -p 'H*.glb' -D phase0/tripo
    uv run python tools/repair_phase0.py phase0/tripo [--out-dir phase0/repaired]

Tripo GLBs are unitless (about 1 unit across). Each is scaled to a NOMINAL max extent in mm (below), so the
volumes are indicative only; real size comes from the ring size later.
"""
import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'engine'))
from repair import load_mesh, repair, scale_to  # noqa: E402

NOMINAL_MM = {  # max extent, from the piece type (PHASE0_RESULTS.md)
    'H1': 22, 'H2': 22, 'H3': 22, 'H6': 22,  # rings: ~US 7 band plus head
    'H4': 65,   # bracelet, whole oval
    'H5': 100,  # butterfly Y-necklace, including Tripo's chain
    'H7': 40,   # flower drop earrings
}


def run_one(args):
    p, out_dir = args
    t = time.time()
    m = scale_to(load_mesh(p, units='none'), NOMINAL_MM[p.stem])
    load_s = time.time() - t
    fixed, r = repair(m)
    r.update(file=p.name, nominal_mm=NOMINAL_MM[p.stem], load_seconds=round(load_s, 1))
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        fixed.export(Path(out_dir) / f'{p.stem}_repaired.stl')
    return r


def row(r):
    trim = r.get('floor_trim', [])
    floor = 'no'
    if r['floor_removed']:
        parts = []
        if any(s['dropped_components'] for s in r['floor_sheets']):
            parts.append('separate shells dropped')
        if any(t['trimmed'] for t in trim):
            parts.append('fused, cut ' + ', '.join(f"{t['removed_volume_frac'] * 100:.1f}%" for t in trim if t['trimmed']))
        floor = 'yes (' + '; '.join(parts) + ')'
    elif r['floor_sheets']:
        floor = 'found, not cut (would remove > 40 %)'
    return (f"| {r['file'][:-4]} | {r['nominal_mm']} | {r['shells_in']} | {r['shells_welded']} | {r['shells_out']} "
            f"| {'yes' if r['watertight'] else '**no**'} | {r['volume_mm3']:.1f} | {r['faces_in']:,} | {r['faces_out']:,} "
            f"| {r['path'].split(' ')[0]} | {r['remesh']['pitch_mm'] if 'remesh' in r else '–'} "
            f"| {r['debris']['dropped_open_scraps']} | {floor} | {r['load_seconds'] + r['seconds']:.0f} |")


HEADER = ('| ID | nominal mm | shells as delivered | shells welded | shells out | watertight | volume mm³ | faces in '
          '| faces out | path | pitch mm | open scraps dropped | floor sheet removed | time s |\n'
          '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('glb_dir')
    ap.add_argument('--out-dir')
    ap.add_argument('--json', default='repair_results.json')
    a = ap.parse_args()
    results = []
    # one fresh process per design: memory freed by numpy/manifold3d is not returned between designs
    with multiprocessing.get_context('spawn').Pool(1, maxtasksperchild=1) as pool:
        for r in pool.imap(run_one, [(p, a.out_dir) for p in sorted(Path(a.glb_dir).glob('H*.glb'))]):
            results.append(r)
            print(json.dumps(r), flush=True)
    Path(a.json).write_text(json.dumps(results, indent=1))
    print(HEADER)
    for r in results:
        print(row(r))
