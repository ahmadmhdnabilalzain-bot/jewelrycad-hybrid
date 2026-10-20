"""Issue #73 items 3–4: a head whose FORM the AI got wrong is rebuilt: an openwork dome on a fitted envelope with
the photo's cell pattern (engine/envelope.py, CB11), stacked petal layers as parametric blades with a castable gap
(engine/petals.py, CB09). Cached meshes only (no Tripo spend; the blind holdout targets are
never opened).

usage: uv run python analysis/lattice_castable/regen.py <data dir> <out dir> [piece ...]

<data dir> holds eval/<id>_repaired.stl and photos/<id>.png, as for run.py (tools/bench_complex.py evaluate on
release bench-complex-v1). Per piece: the ring's canonical frame (envelope.bore_frame), the AI
footprint on the base plane, a sweep (CB11 cap heights, CB09 the upper ring's rise) scored by the photo
silhouette (judge.silhouette_match), the head rebuilt at the best value and fused onto the AI shank, then castability (engine/castability.py), the gauge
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

import math  # noqa: E402

import envelope as E  # noqa: E402
import petals as P  # noqa: E402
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
    # CB09 (item 4): a lotus of two stacked rings of eight pavé petals, the upper ring turned half a petal
    # (22.5°); Tripo merged the layers into flat plates and lost a leaf. The lower ring lies nearly flat on the
    # band, the upper one rises; its rise is swept against the photo (upper_tilts), like CB11's cap height.
    # The shank runs on under the flower (band_under). Sizes come from the AI footprint (its petal tips span the
    # flower, which survived); the hub (the centre's seat post) is a fifth of the flower's radius.
    'CB09': {'kind': 'ring', 'build': 'petals', 'band_under': True, 'hub_frac': 0.2,
             'rings': [{'count': 8, 'tilt_deg': 12.0, 'phase_deg': 0.0},
                       {'count': 8, 'tilt_deg': 30.0, 'phase_deg': 22.5, 'scale': 0.8}],
             'upper_tilts': [20.0, 30.0, 40.0]},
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


def lotus(R, rd, upper_tilt):
    """The flower for a footprint radius R (engine/petals.py), axis +z, base plane z = 0."""
    hub_r = max(1.5, rd['hub_frac'] * R)
    r0 = 0.6 * hub_r
    rings = []
    L1 = None
    for i, spec in enumerate(rd['rings']):
        tilt = spec['tilt_deg'] if i == 0 else upper_tilt
        L = (R - r0) / math.cos(math.radians(tilt)) if L1 is None else L1 * spec.get('scale', 1.0)
        L1 = L1 or L
        # neighbouring blades just touch at mid-length (a lotus ring has no gaps seen from above)
        W = max(2 * P.RIM['width'] + 0.8, 2 * math.pi * (r0 + 0.5 * L * math.cos(math.radians(tilt))) / spec['count'])
        rings.append(P.Ring(spec['count'], L, W, tilt_deg=tilt, phase_deg=spec['phase_deg'], r0=r0))
    return P.flower(rings, hub_r=hub_r)


def head_cap(ai, frame, rd):
    """CB11: the cap envelope, its height swept against the photo (returns the env and a builder)."""
    env = E.fit_footprint(ai, rd['y0'], centred=True)
    env.clip_r = frame['band_outer_mm'] + 0.05

    def build(h):
        e = E.CapEnvelope(env.a, env.c, h, env.y0, env.x0, env.z0, env.clip_r)
        dome, rep = E.lattice_dome(e, rd['holes_along'], rd['holes_across'], pattern=rd['pattern'],
                                   skew_deg=rd['skew_deg'], profile=rd['profile'])
        ring, frep = E.replace_head(ai, dome, e, band_under=rd['band_under'])
        return ring, rep, frep
    return env, build, rd['heights']


def head_petals(ai, frame, rd):
    """CB09: the flower stands on the band's top (sunk 0.2 so its lower petals fuse there); everything the AI
    put outside the band within the footprint goes, down to a third of the band's radius (its flattened
    petal plates droop over the band's sides)."""
    r_out = frame['band_outer_mm']
    fp = E.fit_footprint(ai, r_out + 0.3, centred=True)
    R = 0.5 * (fp.a + fp.c)
    y0 = 0.35 * r_out
    env = E.CapEnvelope(R, R, fp.h, y0=y0, clip_r=r_out + 0.05)

    def build(t):
        man, rep = lotus(R, rd, t)
        man = man.rotate([-90, 0, 0]).translate([0, r_out - 0.2 - y0, 0])  # +z → +y, onto the band
        ring, frep = E.replace_head(ai, seats.manifold_to_trimesh(man), env, band_under=rd['band_under'])
        return ring, rep, frep
    return env, build, rd['upper_tilts']


def run(cid, data, out):
    import bench_complex as B
    rd = READINGS[cid]
    t0 = time.time()
    src = data / 'eval' / f'{cid}_repaired.stl'
    ai, frame = canonical(trimesh.load(src, force='mesh'))
    photo = B.photo_of(data, cid)
    env, build, sweep = (head_petals if rd.get('build') == 'petals' else head_cap)(ai, frame, rd)
    res = {'piece': cid, 'reading': rd, 'frame': frame, 'ai_envelope': env.to_json(), 'before': cast(src, rd['kind'])}
    res['before'].update(shape(seats.trimesh_to_manifold(ai)))
    builds = {}

    def score(v):
        builds[v] = build(v)
        info = B.judge_sheet(builds[v][0], photo, out / f'{cid}_s{v:g}_sheet.jpg', f'{cid} regenerated, sweep {v:g}')
        return info['silhouette']['iou']

    v, rows = E.choose_height(score, sweep)
    res['sweep'] = [{'value': r[0], 'silhouette_iou': round(r[1], 4)} for r in rows]
    ring, res['head'], res['fuse'] = builds[v]
    res['chosen'] = v
    seats.manifold_to_trimesh(seats.trimesh_to_manifold(ring)).export(out / f'{cid}_regen_raw.stl')
    res['regen_raw'] = cast(out / f'{cid}_regen_raw.stl', rd['kind'])
    # then #115's gauge chain, as on every lattice piece: the AI shank's thin spots and any sliver where a bar
    # or blade meets the rim at a shallow angle are raised to their class
    man, res['steps'], res['after'] = fix(seats.trimesh_to_manifold(ring), BENCH[cid], out, f'{cid}_regen', rd['kind'])
    ring = seats.manifold_to_trimesh(man)
    path = out / f'{cid}_regen.stl'
    ring.export(path)
    res['after'].update(shape(man))
    res['census_after'] = census(man)
    if 'envelope' in res['head']:  # a cap head: how much AI head is left outside it
        res['overhang'] = overhang(ring, E.CapEnvelope(**res['head']['envelope']), res['fuse']['band_half_width_mm'])
    compare_sheet(ai, ring, out / f'{cid}_regen_compare.jpg', cid)
    info = B.judge_sheet(ring, photo, out / f'{cid}_regen_sheet.jpg', f'{cid} (head regenerated)')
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
        print(json.dumps({k: res.get(k) for k in ('piece', 'chosen', 'sweep', 'silhouette_iou', 'overhang',
                                              'silhouette_iou_ai', 'fuse', 'before', 'after', 'seconds')},
                         default=str))


if __name__ == '__main__':
    main()
