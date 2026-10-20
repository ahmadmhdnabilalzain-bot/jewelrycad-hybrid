"""Issue #73 item 3: an openwork head whose FORM the AI got wrong is rebuilt on a fitted envelope with the
photo's cell pattern (engine/envelope.py), on cached meshes only (no Tripo spend; the blind holdout targets are
never opened).

usage: uv run python analysis/lattice_castable/regen.py <data dir> <out dir> [piece ...]

<data dir> holds eval/<id>_repaired.stl and photos/<id>.png, as for run.py (tools/bench_complex.py evaluate on
release bench-complex-v1). Per piece: the ring's canonical frame (judge.find_bore / canonical_frame), the AI
footprint on the base plane, a sweep of cap heights scored by the photo silhouette (judge.silhouette_match), the
dome rebuilt at the best height and fused onto the AI shank, then castability (engine/castability.py), the gauge
census and the calibrated judge sheet. Results: <out>/<id>_regen.json, <id>_regen.stl, <id>_regen_sheet.jpg,
<id>_regen_compare.jpg.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools'), str(ROOT / 'analysis' / 'complex'),
                str(ROOT / 'analysis' / 'lattice_castable')]

import envelope as E  # noqa: E402
import seats  # noqa: E402
from run import BENCH, cast, census, compare_sheet, fix, shape  # noqa: E402

# Recorded readings (vision by the building session from the bench-complex-v1 input photo, zoomed on the dome's
# centre; see LATTICE_CASTABLE.md §Regeneration):
# - the net and its holes counted rim to rim along the dome's length and across its width. CB11's holes sit in
#   aligned rows and columns (bars along and across the dome; the "diamond" look of the first reading is the
#   bright-cut twist of each bar), ~13 per row, ~11 rows;
# - band_under: whether the shank runs on under the head (CB11's split shank ends on the dome's rim: no);
# - y0: the dome's widest section on the AI mesh in the bore frame (envelope.bore_frame, mm, at the bench's nominal
#   23 mm scale). The cap is cut by the band's outer cylinder, so its ends ride over the finger.
READINGS = {
    'CB11': {'kind': 'ring', 'pattern': 'grid', 'holes_along': 11, 'holes_across': 13, 'skew_deg': 0.0,
             'profile': 'brightcut', 'rim': 'plain round rim', 'band_under': False, 'y0': 8.0,
             'heights': [5.0, 6.0, 7.0, 8.0]},
}


def canonical(mesh):
    T, info = E.bore_frame(mesh)
    out = mesh.copy()
    out.apply_transform(T)
    return out, info


def overhang(ring, env, band_half, grow=0.5, below=2.5, n=400_000):
    """Leftover AI head (spurs, skirt corners): surface samples more than `grow` mm outside the new cap,
    above y0 − `below`, outside the shank bands (|z| > band half-width). 0 means the head is all rebuilt."""
    v = np.asarray(ring.sample(n))
    ell = (v[:, 0] / (env.a + grow)) ** 2 + ((v[:, 1] - env.y0) / (env.h + grow)) ** 2 + (v[:, 2] / (env.c + grow)) ** 2
    hit = (v[:, 1] > env.y0 - below) & (ell > 1.0) & (np.abs(v[:, 2] - env.z0) > band_half)
    return {'samples': int(hit.sum()), 'area_mm2': round(float(hit.mean() * ring.area), 2)}


def run(cid, data, out):
    import bench_complex as B
    rd = READINGS[cid]
    t0 = time.time()
    src = data / 'eval' / f'{cid}_repaired.stl'
    ai, frame = canonical(trimesh.load(src, force='mesh'))
    photo = B.photo_of(data, cid)
    env = E.fit_footprint(ai, rd['y0'], centred=True)
    env.clip_r = frame['band_outer_mm'] + 0.05
    res = {'piece': cid, 'reading': rd, 'frame': frame, 'ai_envelope': env.to_json(), 'before': cast(src, rd['kind'])}
    res['before'].update(shape(seats.trimesh_to_manifold(ai)))
    builds = {}

    def score(h):
        e = E.CapEnvelope(env.a, env.c, h, env.y0, env.x0, env.z0, env.clip_r)
        dome, rep = E.lattice_dome(e, rd['holes_along'], rd['holes_across'], pattern=rd['pattern'],
                                   skew_deg=rd['skew_deg'], profile=rd['profile'])
        ring, frep = E.replace_head(ai, dome, e, band_under=rd['band_under'])
        info = B.judge_sheet(ring, photo, out / f'{cid}_h{h:g}_sheet.jpg', f'{cid} regenerated, cap {h:g} mm')
        builds[h] = (ring, rep, frep)
        return info['silhouette']['iou']

    h, rows = E.choose_height(score, rd['heights'])
    res['height_sweep'] = [{'h_mm': r[0], 'silhouette_iou': round(r[1], 4)} for r in rows]
    ring, res['dome'], res['fuse'] = builds[h]
    res['chosen_h_mm'] = h
    seats.manifold_to_trimesh(seats.trimesh_to_manifold(ring)).export(out / f'{cid}_regen_raw.stl')
    res['regen_raw'] = cast(out / f'{cid}_regen_raw.stl', rd['kind'])
    # then #115's gauge chain, as on every lattice piece: the AI shank's thin spots and any sliver where a bar
    # meets the rim at a shallow angle are raised to their class
    man, res['steps'], res['after'] = fix(seats.trimesh_to_manifold(ring), BENCH[cid], out, f'{cid}_regen', rd['kind'])
    ring = seats.manifold_to_trimesh(man)
    path = out / f'{cid}_regen.stl'
    ring.export(path)
    res['after'].update(shape(man))
    res['census_after'] = census(man)
    res['overhang'] = overhang(ring, E.CapEnvelope(**res['dome']['envelope']), res['fuse']['band_half_width_mm'])
    compare_sheet(ai, ring, out / f'{cid}_regen_compare.jpg', cid)
    info = B.judge_sheet(ring, photo, out / f'{cid}_regen_sheet.jpg', f'{cid} (dome regenerated)')
    res['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
    res['silhouette_iou_ai'] = round(float(B.judge_sheet(ai, photo, out / f'{cid}_ai_sheet.jpg', f'{cid} (AI)')
                                           ['silhouette']['iou']), 3)
    res['seconds'] = round(time.time() - t0, 1)
    return res


def main():
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for cid in sys.argv[3:] or list(READINGS):
        res = run(cid, data, out)
        (out / f'{cid}_regen.json').write_text(json.dumps(res, indent=1, default=str))
        print(json.dumps({k: res[k] for k in ('piece', 'chosen_h_mm', 'height_sweep', 'silhouette_iou', 'overhang',
                                              'silhouette_iou_ai', 'fuse', 'before', 'after', 'seconds')},
                         default=str))


if __name__ == '__main__':
    main()
