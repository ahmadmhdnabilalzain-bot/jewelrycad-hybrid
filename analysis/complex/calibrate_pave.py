"""Regenerate the designers' pavé from rules on their own surfaces, then compare with theirs.

usage: uv run python analysis/complex/calibrate_pave.py <stl dir> <out dir> [pavedome|mermaid|panther ...]

<stl dir> holds the training STLs from release training-data-v1: pavedome.stl (a1.stl), mermaid.stl
(goddess-of-the-sea STL), panther.stl (03.stl). Each host goes through engine/repair.py first
(watertight, needed for the booleans), then is melted (analysis/complex/melt.py: holes and cones
closed, beads opened away), which is what image-to-3D returns for pavé (PHASE0_RESULTS). The region
is picked in the ring frame of the pair decode, and engine/surface_pave.py lays the pavé on it with
seat_depth 0 (S of the melted surface is close to the old plate). MELT=0 uses the designer mesh as is. The
designer and ours go through the same hole census (tile_census.hole_census) and ours also reports
its exact numbers. Writes <out>/<label>_ours.stl, <label>.json and <label>_compare.png.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(Path(__file__).resolve().parent)]

import repair  # noqa: E402
import seats  # noqa: E402
import surface_pave as sp  # noqa: E402
from ringframe import RingFrame  # noqa: E402
from tile_census import hole_census  # noqa: E402
from pave_census import census  # noqa: E402
from melt import melt  # noqa: E402

# Designer numbers from the pair decodes (analysis/pairs/<label>.md) and this run's visual recount.
DESIGNER = {
    'pavedome': {'source': 'analysis/pairs/pavedome.md', 'stone_d': '0.8–1.0 (recipe 0.9)', 'holes': '55–60 visible',
                 'hole_d_p10_p50_p90': [0.34, 0.40, 0.53], 'pitch_nn_p50': 0.85, 'bead_d': '0.35–0.45',
                 'skin': 0.6},
    'mermaid': {'source': 'analysis/pairs/mermaid.md', 'stone_d': '1.0–1.3 ribbons', 'holes': '38 resolved (100+ total)',
                'hole_d_p10_p50_p90': [0.36, 0.53, 0.71], 'pitch_nn_p50': 1.15, 'bead_d': '0.35–0.45', 'skin': 0.9},
    'panther': {'source': 'analysis/pairs/panther.md', 'stone_d': 1.8, 'holes': '5 stones, open to the channel',
                'pitch_nn_p50': 1.85, 'bead_d': 1.33, 'beads': 12},
}


import os  # noqa: E402

CONFORM = os.environ.get('CONFORM', '1') == '1'
MELT = os.environ.get('MELT', '1') == '1'
STONE = float(os.environ.get('STONE', 1.0))
EDGE_ADD = float(os.environ.get('EDGE_ADD', sp.SURFACE_RULES['edge_margin_add']))


def tile_regions(mesh, frame, px=0.03, min_area=3.0, top_drop=0.5, erode=0.25):
    """Pavedome: the 12 tile tops as positional predicates. Footprint = one connected tile of the
    radial height map standing ≥ 1.0 above the liner, eroded by `erode` (the steep side walls project
    onto that band); a point belongs to the tile if it falls in the footprint and lies within `top_drop`
    of the tile's top (its 10th percentile), so side walls and the liner stay out. Positional, so the designer's own seat pits and beads do not punch holes in it."""
    from scipy import ndimage as ndi
    from pave_census_map import height_map
    S, W, H = height_map(mesh, frame, -20, 20, -6, 6, px, n=4_000_000)
    Hn = np.nan_to_num(H, nan=-5.0)
    liner = np.nanpercentile(H, 20)
    tall = ndi.binary_fill_holes(ndi.binary_opening(Hn > liner + 1.0, iterations=2))
    lab, n = ndi.label(tall)
    regions = []
    for t in range(1, n + 1):
        foot = lab == t
        if foot.sum() * px * px < min_area:
            continue
        floor = np.percentile(Hn[foot], 10) - top_drop
        foot = ndi.binary_erosion(foot, iterations=int(round(erode / px)))  # the side walls project here

        def pred(p, foot=foot, floor=floor):
            s, w, h = frame.swh(p)
            xi = np.clip(np.round((s - S[0]) / px).astype(int), 0, len(S) - 1)
            yi = np.clip(np.round((w - W[0]) / px).astype(int), 0, len(W) - 1)
            ins = (s >= S[0]) & (s <= S[-1]) & (w >= W[0]) & (w <= W[-1])
            return ins & foot[yi, xi] & (h > floor)
        regions.append(pred)
    return regions


def mermaid_fin(frame, p):
    """The pavé leaf on the +Y (axial) face of the head, beside the centre stone: X −6.5…−0.2,
    Z 9.3…14.6, Y > 3.5 in the STL's own frame (located on a +Y-facing sample plot). It faces along
    the finger axis, so the region keeps the +Y-facing side only (outward = +Y)."""
    p = np.atleast_2d(p)
    return (p[:, 0] > -6.5) & (p[:, 0] < -0.2) & (p[:, 2] > 9.3) & (p[:, 2] < 14.6) & (p[:, 1] > 3.5)


MELT_BOX = {'mermaid': mermaid_fin}


def run(label, stl_dir, out):
    t0 = time.time()
    raw = trimesh.load(stl_dir / f'{label}.stl', force='mesh')
    frame = RingFrame(label, raw)
    host, rep = repair.repair(repair.load_mesh(stl_dir / f'{label}.stl'), floor=False)
    if MELT:  # the production case: the designer's form with its pavé melted, as image-to-3D gives it
        cached = out / f'{label}_melted.stl'
        if cached.exists():
            host = trimesh.load(cached, force='mesh')
        else:
            box = None
            if label in MELT_BOX:  # melt only around the region (memory)
                pts = trimesh.sample.sample_surface(raw, 400_000, seed=0)[0]
                pts = pts[MELT_BOX[label](frame, pts)]
                box = (pts.min(0) - 0.5, pts.max(0) + 0.5)
            man, _ = repair.decimate_clean(repair.to_manifold(melt(host, box=box)), 600_000)
            host = repair.from_manifold(man)
            host.export(cached)
    res = {'label': label, 'melted_host': MELT, 'conform': CONFORM, 'edge_add': EDGE_ADD, 'stone': STONE, 'repair': {k: rep[k] for k in ('path', 'watertight', 'volume_mm3', 'faces_out')}}
    settings = []
    if label == 'pavedome':
        regs = tile_regions(raw, frame)
        res['regions'] = len(regs)
        for m in regs:
            r = sp.SurfaceRegion(host, m, spacing=0.05, smooth=0.6, outward=frame.radial)
            settings.append(sp.surface_pave(r, STONE, skin=0.6, seat_depth=0.0, back='keep',
                                            margin=STONE / 2 + EDGE_ADD, conform=CONFORM))
        win = (-16, 13, -4, 4)
    elif label == 'mermaid':
        r = sp.SurfaceRegion(host, lambda p: mermaid_fin(frame, p), spacing=0.05, smooth=0.9, outward=[0, 1.0, 0])
        settings.append(sp.surface_pave(r, 1.1, skin=0.9, seat_depth=0.0, back='open', margin=0.55 + EDGE_ADD))
        win = None  # the leaf faces the finger axis, so the radial hole map does not see it
    else:
        raise SystemExit(f'unknown label {label}')
    reports = [s.meta['report'] for s in settings]
    exact = {
        'stones': sum(x['stones'] for x in reports),
        'sizes': {k: sum(x['sizes'].get(k, 0) for x in reports) for k in sorted({k for x in reports for k in x['sizes']})},
        'beads': sum(x['beads'] for x in reports),
        'bead_d': reports[0]['bead_d'], 'hole_d': reports[0]['hole_d'], 'hole_ratio': reports[0]['hole_ratio'],
        'skin': reports[0]['skin'],
        'pitch_nn_p50': float(np.median([x['pitch_nn_p10_p50_p90'][1] for x in reports if x['stones'] > 1] or [np.nan])),
        'beads_per_stone': {k: sum(x['beads_per_stone'].get(k, 0) for x in reports)
                            for k in sorted({k for x in reports for k in x['beads_per_stone']})},
        'per_region_stones': [x['stones'] for x in reports],
    }
    t1 = time.time()
    ours, chips = sp.apply(host, settings)
    man = seats.trimesh_to_manifold(ours)
    skins = np.concatenate([sp.skin_under(ours, s) for s in settings if s.meta['seat_frames']] or [[np.nan]])
    exact['skin_fraction_ge_0.55'] = round(float(np.mean(skins[np.isfinite(skins)] >= 0.55)), 3)
    exact.update({'watertight_bodies': len(man.decompose()), 'chips_dropped': chips, 'genus': int(man.genus()),
                  'skin_measured_p10_p50_p90': np.nanpercentile(skins, [10, 50, 90]).round(3).tolist(),
                  'boolean_seconds': round(time.time() - t1, 1)})
    ours.export(out / f'{label}_ours.stl')
    if win is not None:
        cd, co = hole_census(raw, frame, *win), hole_census(ours, frame, *win)
    else:  # 3D census over the same region (pave_census.py, checked on a dome of known pavé)
        cd, co = (census(sp.SurfaceRegion(m, lambda p: mermaid_fin(frame, p), spacing=0.03, smooth=1.0,
                                          outward=[0, 1.0, 0]), outward=lambda p: np.tile([0, 1.0, 0], (len(p), 1)),
                         bead_max=0.9) for m in (raw, ours))
    res.update({'designer_decode': DESIGNER[label], 'ours_exact': exact,
                'census_designer': {k: v for k, v in cd.items() if not k.startswith('_')},
                'census_ours': {k: v for k, v in co.items() if not k.startswith('_')},
                'seconds': round(time.time() - t0, 1)})
    if win is not None:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 1, figsize=(20, 10))
        for a, c, name in ((ax[0], cd, 'designer'), (ax[1], co, 'ours (rules)')):
            S, W, H = c['_map']
            a.imshow(H, origin='lower', extent=(S[0], S[-1], W[0], W[-1]))
            for h in c['_holes']:
                a.plot(h[0], h[1], 'r+', ms=6)
            a.set_title(f'{label} {name}: {c["holes"]} holes (census)')
        fig.tight_layout()
        fig.savefig(out / f'{label}_compare.png', dpi=55)
    (out / f'{label}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items()}, indent=None))
    return res


if __name__ == '__main__':
    stl_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for label in sys.argv[3:] or ['pavedome', 'mermaid']:
        run(label, stl_dir, out)
