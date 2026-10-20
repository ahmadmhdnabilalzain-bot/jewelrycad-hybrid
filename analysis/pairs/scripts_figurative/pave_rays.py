"""Exact radial ray height map for pave tiles -> seat-hole census. usage: pave_rays.py <stl> <label> s_min s_max [px]"""
import sys, json, math
import numpy as np, trimesh
from pathlib import Path
from scipy import ndimage as ndi
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
OUT = Path(__file__).parent / 'out'
src, label, s0, s1 = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
px = float(sys.argv[5]) if len(sys.argv) > 5 else 0.04
P = json.loads((OUT / f'{label}_probe.json').read_text())
m = trimesh.load(src, force='mesh')
if m.extents.max() < 8: m.apply_scale(10)
ax = P['axis']; others = [i for i in range(3) if i != ax]; c = np.array(P['hole_centre']); ID = P['ID_inscribed']
ha = math.radians(P['head_angle_deg']); hd = np.array([math.cos(ha), math.sin(ha)]); pd = np.array([-hd[1], hd[0]])
wmid = (m.bounds[0, ax] + m.bounds[1, ax]) / 2; wr = (m.bounds[1, ax] - m.bounds[0, ax]) / 2
S = np.arange(s0, s1, px); W = np.arange(-wr, wr, px)
# ponytail: dense chunked surface sampling + z-buffer instead of ray casting (ray casting OOMs on this machine)
H = np.full((len(W), len(S)), -np.inf)
for it in range(12):
    pts, _ = trimesh.sample.sample_surface(m, 500_000, seed=10 + it)
    rel = pts[:, others] - c; uu, vv = rel @ hd, rel @ pd
    ss = np.arctan2(vv, uu) * ID / 2; ww = pts[:, ax] - wmid; hh = np.hypot(uu, vv) - ID / 2
    xi = np.round((ss - s0) / px).astype(int); yi = np.round((ww + wr) / px).astype(int)
    ok = (xi >= 0) & (xi < len(S)) & (yi >= 0) & (yi < len(W))
    np.maximum.at(H, (yi[ok], xi[ok]), hh[ok])
    del pts, rel, uu, vv, ss, ww, hh
H[~np.isfinite(H)] = np.nan

Hn = np.nan_to_num(H, nan=-5)
Hn = np.where(Hn < -4, ndi.maximum_filter(Hn, 3), Hn)  # fill sampling gaps
top = ndi.maximum_filter(Hn, int(1.2 / px))
hole = (Hn < top - 0.9) & (top > 1.5) & (Hn > -4)
lab, n = ndi.label(hole)
objs = ndi.find_objects(lab)
keep = []
for i, sl in enumerate(objs):
    a = (lab[sl] == i + 1).sum() * px * px
    ext = max((sl[0].stop - sl[0].start), (sl[1].stop - sl[1].start)) * px
    if 0.05 <= a <= 0.9 and ext < 1.3:
        cy, cx = ndi.center_of_mass(lab[sl] == i + 1)
        keep.append((round(W[0] + (sl[0].start + cy) * px, 2), round(S[0] + (sl[1].start + cx) * px, 2), round(a, 3), round(ext, 2)))
res = dict(n_holes=len(keep))
if keep:
    A = np.array([k[2] for k in keep]); res['hole_area_p10_p50_p90'] = np.percentile(A, [10, 50, 90]).round(3).tolist()
    res['hole_eqdiam_p10_p50_p90'] = (2 * np.sqrt(np.percentile(A, [10, 50, 90]) / math.pi)).round(2).tolist()
    from scipy.spatial import cKDTree
    X = np.array([[k[1], k[0]] for k in keep]); dd, _ = cKDTree(X).query(X, 2)
    res['hole_nn_pitch_p10_p50_p90'] = np.percentile(dd[:, 1], [10, 50, 90]).round(2).tolist()
res['top_height_pcts'] = np.nanpercentile(H, [50, 90, 99]).round(2).tolist()
fig, a = plt.subplots(figsize=(22, 6))
a.imshow(H, origin='lower', extent=(S[0], S[-1], W[0], W[-1]), cmap='viridis')
for k in keep: a.plot(k[1], k[0], 'r+', ms=5)
fig.tight_layout(); fig.savefig(OUT / f'{label}_pave_rays.png', dpi=80)
np.save(OUT / f'{label}_pave_rays_H.npy', H.astype(np.float32))
res['holes'] = keep
(OUT / f'{label}_pave_rays.json').write_text(json.dumps(res))
print(json.dumps({k: v for k, v in res.items() if k != 'holes'}))
