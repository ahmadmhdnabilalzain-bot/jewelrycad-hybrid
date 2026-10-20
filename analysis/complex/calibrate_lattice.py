"""Regenerate a designer's openwork from rules on the designer's own (melted) form, then compare.

usage: uv run python analysis/complex/calibrate_lattice.py <stl dir> <out dir> [takim6r ...]

takim6r (TAKIM 6 R.stl, release training-data-v1): the flower-of-life face of the cocktail ring, an
flat plate between the centre flower and the rim. The host is engine/repair.py's watertight mesh, melted
inside a box around the region (analysis/complex/melt.py, closing 0.6 and no real opening, since the plate is 0.3 thick: the
cells close up, the worst image-to-3D case), and engine/lattice.py rebuilds the annulus as openwork flower of life at the rule
gauges (infill 0.28, frame 1.4) and at the designer's cell (read off the designer's height map by
autocorrelation, repeats over 1.5 mm). The lines are flat strips (0.28 thick × 0.4 wide), as in the
designer's section. Designer and ours go through the same measurements over the same annulus:
- gauge census (gauges.py: castability thickness field, wire-class peaks)
- open-area fraction seen along +Z, and metal volume per mm² of face
- cell spacing by autocorrelation
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(Path(__file__).resolve().parent)]

import lattice as L  # noqa: E402
import repair  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402
from gauges import gauge_profile  # noqa: E402
from melt import melt  # noqa: E402

CASES = {
    # the flat flower-of-life plate (z ≈ 11, section at y = 0) outside the centre flower's petals
    # (they reach r ≈ 9) and inside the rim (r ≈ 12): r_xy 9.2–11.3, z 10.5–11.4, facing +Z
    'takim6r': {'file': 'takim6r.stl', 'centre': (0.0, 0.0), 'r': (9.2, 11.3), 'zmin': 10.5, 'zmax': 11.4,
                'up': (0, 0, 1.0)},
}


def zmap(mesh, case, px=0.04):
    """Max-Z height map over the case's annulus (NaN = open)."""
    c, (r0, r1) = np.array(case['centre']), case['r']
    xs = np.arange(c[0] - r1, c[0] + r1, px)
    ys = np.arange(c[1] - r1, c[1] + r1, px)
    H = np.full((len(ys), len(xs)), -np.inf)
    pts = trimesh.sample.sample_surface(mesh, 3_000_000, seed=0)[0]
    pts = pts[(pts[:, 2] > case['zmin']) & (pts[:, 2] < case.get('zmax', np.inf))]
    xi = np.round((pts[:, 0] - xs[0]) / px).astype(int)
    yi = np.round((pts[:, 1] - ys[0]) / px).astype(int)
    ok = (xi >= 0) & (xi < len(xs)) & (yi >= 0) & (yi < len(ys))
    np.maximum.at(H, (yi[ok], xi[ok]), pts[ok, 2])
    X, Y = np.meshgrid(xs, ys)
    rr = np.hypot(X - c[0], Y - c[1])
    ann = (rr > r0 + 0.3) & (rr < r1 - 0.3)
    H[~np.isfinite(H)] = np.nan
    return H, ann, px


def open_fraction(H, ann):
    from scipy import ndimage as ndi
    filled = ndi.binary_closing(np.isfinite(H), iterations=1)  # sampling gaps are not openings
    return float((~filled & ann).sum() / ann.sum())


def cell_spacing(H, ann, px):
    """Nearest autocorrelation peak of the metal mask (the lattice repeat)."""
    from scipy import ndimage as ndi
    m = (np.isfinite(H) & ann).astype(float)
    m -= m[ann].mean()
    m[~ann] = 0
    f = np.fft.rfft2(m, s=(2 * m.shape[0], 2 * m.shape[1]))
    ac = np.fft.irfft2(f * np.conj(f))[: m.shape[0], : m.shape[1]]
    ac /= ac[0, 0]
    yy, xx = np.mgrid[: ac.shape[0], : ac.shape[1]]
    rr = np.hypot(xx, yy) * px
    # repeats under 1.5 mm are the wire pitch inside a cell, not the cell
    peaks = (ac == ndi.maximum_filter(ac, 9)) & (rr > 1.5) & (rr < 6) & (ac > 0.02)
    if not peaks.any():
        return None
    return round(float(rr[peaks][np.argmin(rr[peaks])]), 3)


def region_of(case):
    c, (r0, r1) = np.array(case['centre']), case['r']

    def pred(p):
        p = np.atleast_2d(p)
        rr = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1])
        return (rr > r0) & (rr < r1) & (p[:, 2] > case['zmin']) & (p[:, 2] < case.get('zmax', np.inf))
    return pred


def measure(mesh, case, label):
    H, ann, px = zmap(mesh, case)
    pred = region_of(case)
    man = seats.trimesh_to_manifold(mesh)
    g = gauge_profile([b for b in man.decompose() if b.volume() > 1e-3], region=pred, max_points=1_200_000)
    # metal volume per face area: clip to a thick slab over the annulus
    import manifold3d as m3d
    c, (r0, r1) = np.array(case['centre']), case['r']
    ring = (m3d.Manifold.cylinder(30, r1, r1, 256) - m3d.Manifold.cylinder(30, r0, r0, 256)).translate(
        [c[0], c[1], case['zmin']])
    vol = (man ^ ring).volume()
    area = np.pi * (r1 ** 2 - r0 ** 2)
    return {'label': label, 'open_fraction': round(open_fraction(H, ann), 3),
            'cell_spacing': cell_spacing(H, ann, px), 'volume_per_mm2': round(vol / area, 4),
            'gauges': {k: v for k, v in g.items() if k != 'hist'}}


def run(name, stl_dir, out):
    case = CASES[name]
    t0 = time.time()
    raw = trimesh.load(stl_dir / case['file'], force='mesh')
    host, _ = repair.repair(repair.load_mesh(stl_dir / case['file']), floor=False)
    designer = measure(host, case, 'designer')
    print(json.dumps(designer), flush=True)
    cached = out / f'{name}_melted.stl'
    if cached.exists():
        melted = trimesh.load(cached, force='mesh')
    else:
        c, (r0, r1) = np.array(case['centre']), case['r']
        box = (np.array([c[0] - r1, c[1] - r1, case['zmin'] - 1.0]), np.array([c[0] + r1, c[1] + r1, raw.bounds[1, 2]]))
        # closing only (the plate is 0.3 thick: any opening ≥ 0.15 would erase it)
        man, _ = repair.decimate_clean(repair.to_manifold(melt(host, close_r=0.6, open_r=0.1, box=box)), 600_000)
        melted = repair.from_manifold(man)
        melted.export(cached)
    region = sp.SurfaceRegion(melted, region_of(case), spacing=0.05, smooth=0.8, outward=case['up'])
    cell = designer['cell_spacing'] or 1.6
    # TAKIM 6 R's lines are flat strips 0.25–0.3 thick (section at y = 0), 0.3–0.5 wide
    st = L.lattice(region, 'flower_of_life', cell=cell, mode='openwork', profile='strip', strip_width=0.4)
    ours_mesh, chips = sp.apply(melted, [st])
    ours_mesh.export(out / f'{name}_ours.stl')
    ours = measure(ours_mesh, case, 'ours')
    man = seats.trimesh_to_manifold(ours_mesh)
    ours.update({'lattice_report': st.meta['report'], 'bodies': len(man.decompose()), 'chips_dropped': chips})
    melted_m = measure(melted, case, 'melted (image-to-3D proxy)')
    res = {'case': name, 'designer': designer, 'melted': melted_m, 'ours': ours, 'seconds': round(time.time() - t0, 1)}
    (out / f'{name}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({'melted': melted_m, 'ours': ours}), flush=True)
    return res


def run_mermaid_tail(stl_dir, out):
    """The mermaid's tail (s 10–19.5 mm on the right shank, outer face): relief fish scales with a stone
    and two beads in each, regenerated on the melted tail at the designer's scale period (hole census
    pitch along the band) and compared by the same hole census and gauge census."""
    from ringframe import RingFrame
    from tile_census import hole_census
    t0 = time.time()
    raw = trimesh.load(stl_dir / 'mermaid.stl', force='mesh')
    frame = RingFrame('mermaid', raw)
    win = (9.8, 19.8, -2.3, 2.3)

    def tail(p):
        s, w, h = frame.swh(p)
        return (s > 10.0) & (s < 19.5) & (np.abs(w) < 2.0) & (h > 0.9)
    host, _ = repair.repair(repair.load_mesh(stl_dir / 'mermaid.stl'), floor=False)
    man = seats.trimesh_to_manifold(host)
    bodies = [b for b in man.decompose() if b.volume() > 1e-3]
    cd = hole_census(raw, frame, *win)
    gd = gauge_profile(bodies, region=tail, max_points=1_200_000)
    cached = out / 'mermaid_tail_melted.stl'
    if cached.exists():
        melted = trimesh.load(cached, force='mesh')
    else:
        pts = trimesh.sample.sample_surface(raw, 400_000, seed=0)[0]
        pts = pts[tail(pts)]
        box = (pts.min(0) - 0.5, pts.max(0) + 0.5)
        mm, _ = repair.decimate_clean(repair.to_manifold(melt(host, box=box)), 600_000)
        melted = repair.from_manifold(mm)
        melted.export(cached)
    region = sp.SurfaceRegion(melted, tail, spacing=0.05, smooth=0.9, outward=frame.radial)
    # scale period along the band = the designer's centre-row hole pitch (2.25, census); stones 1.0
    st = L.lattice(region, 'scales', cell=2.25, mode='relief', outline=0.62, stone_d=1.0, skin=0.9,
                   border='none', angle_deg=0.0)
    ours, chips = sp.apply(melted, [st])
    ours.export(out / 'mermaid_tail_ours.stl')
    co = hole_census(ours, frame, *win)
    go = gauge_profile([b for b in seats.trimesh_to_manifold(ours).decompose() if b.volume() > 1e-3],
                       region=tail, max_points=1_200_000)
    strip_ = lambda c: {k: v for k, v in c.items() if not k.startswith('_')}  # noqa: E731
    strip_g = lambda g: {k: v for k, v in g.items() if k != 'hist'}  # noqa: E731
    res = {'case': 'mermaid_tail', 'designer': {'holes': strip_(cd), 'gauges': strip_g(gd)},
           'ours': {'holes': strip_(co), 'gauges': strip_g(go), 'lattice_report': st.meta['report'],
                    'bodies': len(seats.trimesh_to_manifold(ours).decompose()), 'chips_dropped': chips},
           'seconds': round(time.time() - t0, 1)}
    (out / 'mermaid_tail.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res), flush=True)
    return res


if __name__ == '__main__':
    stl_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[3:] or list(CASES) + ['mermaid_tail']:
        run_mermaid_tail(stl_dir, out) if name == 'mermaid_tail' else run(name, stl_dir, out)
