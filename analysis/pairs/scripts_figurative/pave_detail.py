"""Pave dome / pave figure: dense outer height map, tile segmentation along arc, seat-hole and bead census.
usage: pave_detail.py <stl> <label> [s_min s_max]  (uses <label>_probe.json frame)"""
import sys, json, math
import numpy as np, trimesh
from pathlib import Path
from scipy import ndimage as ndi
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT = Path(__file__).parent / 'out'
src, label = sys.argv[1], sys.argv[2]
P = json.loads((OUT / f'{label}_probe.json').read_text())
m = trimesh.load(src, force='mesh')
if m.extents.max() < 8: m.apply_scale(10)
ax = P['axis']; others = [i for i in range(3) if i != ax]; c = np.array(P['hole_centre']); ID = P['ID_inscribed']
ha = math.radians(P['head_angle_deg']); hd = np.array([math.cos(ha), math.sin(ha)]); pd = np.array([-hd[1], hd[0]])
pts, fi = trimesh.sample.sample_surface(m, 2_500_000, seed=3)
del m
rel = pts[:, others] - c; u, v = rel @ hd, rel @ pd; w = pts[:, ax] - pts[:, ax].mean()
r = np.hypot(u, v); s = np.arctan2(v, u) * ID / 2
del pts, rel
px = 0.05
xi = ((s - s.min()) / px).astype(int); yi = ((w - w.min()) / px).astype(int)
H = np.full((yi.max() + 1, xi.max() + 1), -np.inf); np.maximum.at(H, (yi, xi), r - ID / 2)
H[~np.isfinite(H)] = np.nan
# fill isolated empty pixels (sampling gaps) by 3x3 max of neighbours
Hf = np.where(np.isnan(H), ndi.maximum_filter(np.nan_to_num(H, nan=-9), 3), H)
Hf[Hf < -5] = np.nan
# local smooth top: 1.2 mm max filter -> holes are pixels > 0.5 below local top and inside the footprint
top = ndi.maximum_filter(np.nan_to_num(Hf, nan=-9), int(0.9 / px))
foot = ndi.binary_closing(np.isfinite(Hf), iterations=3)
hole = foot & ((np.nan_to_num(Hf, nan=-9) < top - 0.35)) & (top > 1.5)
lab, n = ndi.label(hole)
areas = ndi.sum(hole, lab, range(1, n + 1)) * px * px
cent = ndi.center_of_mass(hole, lab, range(1, n + 1))
keep = [(round(cy * px + w.min(), 2), round(cx * px + s.min(), 2), round(a, 3)) for (cy, cx), a in zip(cent, areas) if 0.15 <= a <= 1.3]
res = dict(n_hole_candidates=len(keep), hole_area_p10_p50_p90=np.percentile([k[2] for k in keep], [10, 50, 90]).round(3).tolist() if keep else None,
           hole_eqdiam_p50=round(2 * math.sqrt(np.median([k[2] for k in keep]) / math.pi), 2) if keep else None)
# nearest neighbour spacing of holes = stone pitch
if len(keep) > 3:
    from scipy.spatial import cKDTree
    X = np.array([[k[1], k[0]] for k in keep]); dd, _ = cKDTree(X).query(X, 2)
    res['hole_nn_spacing_p10_p50_p90'] = np.percentile(dd[:, 1], [10, 50, 90]).round(2).tolist()
# tiles: along s, column-wise max height; slits = columns where max height drops
colmax = np.nanmax(np.where(np.isfinite(Hf), Hf, -9), axis=0)
res['colmax_every_0.5mm'] = [round(float(x), 2) for x in colmax[::10]]
fig, a = plt.subplots(1, 1, figsize=(22, 5))
a.imshow(Hf, origin='lower', extent=(s.min(), s.max(), w.min(), w.max()), cmap='viridis')
for k in keep: a.plot(k[1], k[0], 'r.', ms=3)
fig.tight_layout(); fig.savefig(OUT / f'{label}_pave.png', dpi=80)
res['holes'] = keep
(OUT / f'{label}_pave.json').write_text(json.dumps(res))
print(json.dumps({k: v for k, v in res.items() if k != 'holes'}))
