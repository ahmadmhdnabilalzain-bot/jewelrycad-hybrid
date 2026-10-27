"""Issue #73: every lattice / filigree / repeated-segment piece made castable at the designers' gauges,
on cached meshes only (no Tripo spend; the blind holdout targets are never opened).

usage: uv run python analysis/lattice_castable/run.py <data dir> <out dir> [piece ...]

<data dir> holds:
- eval/CB02_repaired.stl … (tools/bench_complex.py evaluate on the bench-complex-v1 GLBs, current engine)
- photos/CB02.png … (the bench-complex-v1 Tripo inputs, i.e. the preprocessed photos)
- H7_cast.stl (release phase4-nonring: the engine's cast parts of H7 built from release phase0-tripo H7.glb)
- train/TAKIM 6 R.stl, TAKIM 6.stl, 011.stl, 5 (7).stl (release training-data-v1)

Per piece: castability before → engine/lattice.py fixes → castability after, plus the gauge census of
analysis/complex/gauges.py, genus and bodies, metal volume, and (bench pieces) the calibrated judge sheet
of the result next to the photo. Results: <out>/<piece>.json, <out>/<piece>_fixed.stl, <out>/<piece>_sheet.jpg.

Fix chain (engine/lattice.py):
1. enforce_gauges: the skeleton of the AI's own lattice, every bar raised to its class (infill 0.28,
   outline 0.62); the pattern, the cells and the silhouette are the AI's.
2. pad_thin: fins, tips and rims still under the floor on castability's own thickness field get a
   floor-gauge ball on their medial centre.
3. bridge_bodies: parts of one design cut apart (H7's inner flower) re-joined by infill wire.
4. widen_necks, only when castability's flow check fails: repeated masses on thin necks (CB02's tiles)
   get a continuous inner spine along the skeleton.

Training references (designer files, production-proven):
- idempotence: the designer file through enforce_gauges must stay as it is (its bars are already on gauge);
- thinned proxy: the designer's lattice is eroded by 0.08 mm a side (0.28 strips → 0.12, the H7 failure),
  then enforce_gauges must bring the wire peaks back onto the designer's own classes and castability back
  to PASS/WARN.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools'), str(ROOT / 'analysis' / 'complex')]

import castability as CA  # noqa: E402
import lattice as L  # noqa: E402
import seats  # noqa: E402

BENCH = {
    # id: castability kind, gauge-enforcement pitch (≤ 1/5 of the thinnest bar), class cap
    'CB11': {'kind': 'ring', 'pitch': 0.04, 'max_class': 'outline'},   # openwork lattice bombé
    'CB02': {'kind': 'ring', 'pitch': 0.05, 'max_class': 'outline'},   # Serpenti scale tiles on necks
    'CB18': {'kind': 'earring', 'pitch': 0.04, 'max_class': 'outline'},  # interlocking circles
    'CB03': {'kind': 'ring', 'pitch': 0.05, 'max_class': 'outline'},   # pyramid array on a dome
    'CB09': {'kind': 'ring', 'pitch': 0.05, 'max_class': 'outline'},   # layered lotus petals
}
H7 = {'kind': 'earring', 'pitch': 0.03, 'max_class': 'outline'}
TRAIN = {'takim6r': 'TAKIM 6 R.stl', 'takim6': 'TAKIM 6.stl', '011': '011.stl', '5_7': '5 (7).stl'}
THIN_R = 0.08  # mm per side: 0.28 designer strips → 0.12, inside H7's 0.06–0.25


def cast(path, kind, solid=None):
    # solid: the manifold the STL came from. A dense, high-genus result (CB09's pavé lotus, genus > 100) can be
    # broken by castability's 10 µm weld into a false 'no closed solid' FAIL; with the manifold it falls back (#185)
    rep, _ = CA.analyse(str(path), kind=kind, max_points=2_000_000, solid=solid)
    c = rep['checks']
    th, fl = c.get('thickness', {}), c.get('flow', {})
    return {'verdict': rep['verdict'], 'checks': {k: v.get('verdict') for k, v in c.items()},
            'reasons': {k: v.get('reasons', [])[:3] for k, v in c.items() if v.get('verdict') != 'pass'},
            'thickness_mm': th.get('thickness_mm'), 'thin_area_mm2': th.get('thin_area_mm2'),
            'hot_feeders': fl.get('extremes', {}).get('hot_feeders'), 'hot_feeder_limit': fl.get('hot_feeder_limit'),
            'porosity_risks': fl.get('n_porosity_risk'),
            'grams_18k': c.get('weight', {}).get('grams', {}).get('gold_18k_yellow'),
            'thin_locations': [l for l in th.get('locations', []) if l.get('below') == 'engine floor'][:10]}


CA_ORDER = {'pass': 0, 'warn': 1, 'fail': 2}


def census(man):
    from gauges import gauge_profile
    g = gauge_profile([b for b in man.decompose() if b.volume() > 1e-3], max_points=1_500_000)
    return {k: v for k, v in g.items() if k != 'hist'}


def shape(man):
    bodies = [b for b in man.decompose() if b.volume() > 1e-3]
    return {'bodies': len(bodies), 'genus': int(man.genus()), 'volume_mm3': round(man.volume(), 2)}


def fix(man, cfg, out_dir, name, kind, keep_out=None):
    """The engine fix chain; castability decides whether the neck widening is needed. keep_out (k, 4: xyz, radius):
    the seat cups no gauge wire or pad may reach (lattice.kept_out; regen's pavé seats, #279)."""
    steps = {}
    t = time.time()
    region = None if keep_out is None else (lambda p: ~L.kept_out(p, keep_out))
    man, steps['enforce_gauges'] = L.enforce_gauges(man, pitch=cfg['pitch'], max_class=cfg['max_class'], region=region)
    steps['enforce_gauges']['seconds'] = round(time.time() - t, 1)
    man, steps['pad_thin'] = L.pad_thin(man, keep_out=keep_out)
    if len(man.decompose()) > 1 and cfg.get('bridge', True):
        man, steps['bridge_bodies'] = L.bridge_bodies(man, max_gap=cfg.get('max_gap', 1.0))
    path = out_dir / f'{name}_fixed.stl'
    seats.manifold_to_trimesh(man).export(path)
    after = cast(path, kind, solid=man)
    # pad_thin pads below the filigree floor only; a patch castability still reads under its class's engine
    # floor (CB09 #223: a 0.45 bead read as a 0.50-floor prong on one run, pass on the next, same code) is
    # padded to that floor where castability located it, at most twice, kept only when the thin area shrinks
    for i in range(2):
        if not after['thin_locations']:
            break
        man2, rep = L.pad_locations(man, after['thin_locations'], keep_out=keep_out)
        if not rep['balls']:
            break
        seats.manifold_to_trimesh(man2).export(path)
        after2 = cast(path, kind, solid=man2)
        rep['below_warn_mm2'] = [after['thin_area_mm2']['below_warn'], after2['thin_area_mm2']['below_warn']]
        steps[f'pad_locations_{i + 1}'] = rep
        if after2['thin_area_mm2']['below_warn'] >= after['thin_area_mm2']['below_warn'] or \
                CA_ORDER[after2['verdict']] > CA_ORDER[after['verdict']]:
            seats.manifold_to_trimesh(man).export(path)
            break
        man, after = man2, after2
    if after['checks'].get('flow') == 'fail' or (after['hot_feeders'] or 0) > CA.MAX_FEEDERS:
        t = time.time()
        man, steps['widen_necks'] = L.widen_necks(man, pitch=cfg.get('neck_pitch', 0.08))
        steps['widen_necks']['seconds'] = round(time.time() - t, 1)
        seats.manifold_to_trimesh(man).export(path)
        after = cast(path, kind, solid=man)
    return man, steps, after


def compare_sheet(before, after, path, label, views=((0, 0, 0), (35, 25, 0), (0, 80, 0)), px=420):
    """Before (top row) and after (bottom row) point-splat renders, same frame and views (judge.py)."""
    from PIL import Image, ImageDraw
    import judge as J
    imgs = []
    pts0, _ = J.sample_surface(before, int(6 * px * px), 0)
    c = pts0.mean(0)
    for mesh in (before, after):
        pts, nrm = J.sample_surface(mesh, int(6 * px * px), 0)
        imgs.append([Image.fromarray(J.render_points(pts - c, nrm, J.view_rotation(*v), px)[0]) for v in views])
    canvas = Image.new('RGB', (px * len(views), 2 * px + 24), 'white')
    for r, row in enumerate(imgs):
        for i, im in enumerate(row):
            canvas.paste(im, (i * px, 24 + r * px))
    ImageDraw.Draw(canvas).text((6, 6), f'{label}: top = before, bottom = after (front, 3/4, top)', fill='black')
    canvas.save(path, quality=90)


def run_bench(cid, data, out):
    import bench_complex as B
    cfg = BENCH[cid]
    src = data / 'eval' / f'{cid}_repaired.stl'
    man0 = seats.trimesh_to_manifold(trimesh.load(src, force='mesh'))
    res = {'piece': cid, 'source': f'bench-complex-v1 {cid}.glb → engine/repair.py', 'before': cast(src, cfg['kind'])}
    res['before'].update(shape(man0))
    res['census_before'] = census(man0)
    man, res['steps'], res['after'] = fix(man0, cfg, out, cid, cfg['kind'])
    res['after'].update(shape(man))
    res['census_after'] = census(man)
    tm = seats.manifold_to_trimesh(man)
    compare_sheet(seats.manifold_to_trimesh(man0), tm, out / f'{cid}_compare.jpg', cid)
    info = B.judge_sheet(tm, B.photo_of(data, cid), out / f'{cid}_sheet.jpg', f'{cid} (gauges enforced)')
    res['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
    return res


def run_h7(data, out):
    src = data / 'H7_cast.stl'
    man_all = seats.trimesh_to_manifold(trimesh.load(src, force='mesh'))
    # the mirrored pair: fix one drop (outer lattice + inner flower), mirror it for the other
    bb = np.array(man_all.bounding_box())
    left = [b for b in man_all.decompose() if b.bounding_box()[3] < (bb[0] + bb[3]) / 2]
    one = sum(left[1:], left[0])
    p0 = out / 'H7_one_before.stl'
    seats.manifold_to_trimesh(one).export(p0)
    res = {'piece': 'H7', 'source': 'release phase4-nonring H7_cast.stl (from phase0-tripo H7.glb), one drop of the pair',
           'before': cast(p0, H7['kind'])}
    res['before'].update(shape(one))
    res['census_before'] = census(one)
    man, res['steps'], res['after'] = fix(one, H7, out, 'H7', H7['kind'])
    res['after'].update(shape(man))
    res['census_after'] = census(man)
    compare_sheet(seats.manifold_to_trimesh(one), seats.manifold_to_trimesh(man), out / 'H7_compare.jpg', 'H7 drop')
    return res


def thin(man, r, pitch=0.03):
    """Erode a solid by r a side (voxels + marching cubes): an AI-thin proxy of a designer lattice."""
    from melt import voxels
    from scipy import ndimage as ndi
    from skimage.measure import marching_cubes
    g, lo = voxels(man, pitch)
    g = ndi.distance_transform_edt(g, sampling=pitch) > r
    # a smoothed field, not Taubin on the mesh: marching cubes on a thin eroded grid has non-manifold
    # vertices that Taubin smoothing throws out as spikes
    field = ndi.gaussian_filter(np.pad(g, 2).astype(np.float32), 0.7)
    v, f, _, _ = marching_cubes(field, 0.5)
    tm = trimesh.Trimesh((v - 2) * pitch + lo, f[:, ::-1], process=True)
    if tm.volume < 0:
        tm.invert()
    m = seats.trimesh_to_manifold(tm)
    if m.status() != m.status().NoError or m.is_empty():
        import repair
        m, _ = repair.voxel_or_manifold_remesh(tm, pitch)
    return max(m.decompose(), key=lambda b: b.volume()) if len(m.decompose()) > 1 else m


CROP = 12.0  # mm: the training pieces are cut to a cube around their finest filigree (memory, issue #73)


def filigree_crop(man):
    """A CROP-mm cube around the designer's finest filigree: the median of the castability samples whose
    thickness is on the infill class (0.22–0.32)."""
    import manifold3d as m3d
    F = CA.thickness_field([b for b in man.decompose() if b.volume() > 1e-3], max_points=600_000)
    fine = (F['T'] > 0.22) & (F['T'] < 0.32)
    pts = F['P'][fine] if fine.sum() > 100 else F['P']
    m = np.median(pts, axis=0)
    c = pts[np.argmin(np.linalg.norm(pts - m, axis=1))]  # on the metal (a ring's median is in its hole)
    box = m3d.Manifold.cube([CROP] * 3, True).translate(list(c))
    parts = sorted((man ^ box).decompose(), key=lambda b: -b.volume())
    return parts[0], [round(float(x), 2) for x in c]


def run_train(name, data, out):
    import repair
    src = data / 'train' / TRAIN[name]
    host, _ = repair.repair(repair.load_mesh(src), floor=False)
    man0, centre = filigree_crop(seats.trimesh_to_manifold(host))
    del host
    cfg = {'pitch': 0.03, 'max_class': 'infill', 'bridge': False}
    p = out / f'{name}_designer.stl'
    seats.manifold_to_trimesh(man0).export(p)
    res = {'piece': name, 'source': f'training-data-v1 {TRAIN[name]} (designer, production-proven)',
           'crop': {'centre': centre, 'size_mm': CROP}, 'designer': cast(p, None)}
    res['designer'].update(shape(man0))
    res['census_designer'] = census(man0)
    # 1. idempotence: the designer's own bars are on gauge, so little or nothing is added
    man1, st1 = L.enforce_gauges(man0, pitch=cfg['pitch'], max_class='infill')
    res['idempotence'] = {'steps': st1, 'volume_added_pct': round(100 * (man1.volume() / man0.volume() - 1), 2)}
    # 2. the thinned proxy and its restoration
    thin_m = thin(man0, THIN_R)
    pt = out / f'{name}_thinned.stl'
    seats.manifold_to_trimesh(thin_m).export(pt)
    res['thinned'] = cast(pt, None)
    res['thinned'].update(shape(thin_m))
    res['census_thinned'] = census(thin_m)
    man, res['steps'], res['restored'] = fix(thin_m, cfg, out, name, None)
    res['restored'].update(shape(man))
    res['census_restored'] = census(man)
    compare_sheet(seats.manifold_to_trimesh(man0), seats.manifold_to_trimesh(man), out / f'{name}_compare.jpg',
                  f'{name}: designer crop vs thinned-then-restored')
    return res


def main(argv):
    data, out = Path(argv[1]), Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    names = argv[3:] or list(BENCH) + ['H7'] + list(TRAIN)
    for n in names:
        if (out / f'{n}.json').exists():  # resumable: a finished piece is not redone
            continue
        t = time.time()
        if n in BENCH:
            res = run_bench(n, data, out)
        elif n == 'H7':
            res = run_h7(data, out)
        else:
            res = run_train(n, data, out)
        res['seconds'] = round(time.time() - t, 1)
        (out / f'{n}.json').write_text(json.dumps(res, indent=1, default=CA._json_default))
        print(json.dumps({k: res.get(k) for k in ('piece', 'before', 'after', 'designer', 'thinned', 'restored', 'seconds')},
                         default=CA._json_default), flush=True)


if __name__ == '__main__':
    main(sys.argv)

