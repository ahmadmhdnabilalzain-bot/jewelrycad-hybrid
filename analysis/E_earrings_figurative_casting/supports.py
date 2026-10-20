"""Characterise support/sprue shells in a 'with supports' STL whose supports are separate shells.
usage: supports.py <supported.stl> <out_prefix> [n_model_parts]
Model parts = the N largest-by-face-count genus>0 shells (auto: genus>=5).
"""
import json
import sys

import numpy as np
import trimesh
from scipy.spatial import cKDTree

m = trimesh.load(sys.argv[1], force='mesh')
if m.extents.max() < 5:
    m.apply_scale(10 if m.extents.max() > 0.5 else 1000)
out = sys.argv[2]
parts = m.split(only_watertight=False)
print('shells', len(parts), 'extents', m.extents.round(2), 'bounds', m.bounds.round(2).tolist())


def genus(c):
    return int((2 - c.euler_number) // 2) if c.is_watertight else -1


model = [c for c in parts if genus(c) >= 5]
other = [c for c in parts if genus(c) < 5]
mv = np.vstack([c.vertices for c in model])
mtree = cKDTree(mv)
mpq = [trimesh.proximity.ProximityQuery(c) for c in model]
print('model shells', len(model), [len(c.faces) for c in model], 'model bounds', np.r_[mv.min(0), mv.max(0)].round(2))

rows = []
for c in other:
    v = c.vertices
    ctr = v.mean(0)
    _, s, vt = np.linalg.svd(v - ctr, full_matrices=False)
    ax = vt[0]
    t = (v - ctr) @ ax
    L = float(t.max() - t.min())
    rad = np.linalg.norm((v - ctr) - np.outer(t, ax), axis=1)
    # radius profile along length (10 bins)
    bins = np.linspace(t.min(), t.max(), 11)
    prof = [round(2 * float(rad[(t >= a) & (t <= b)].max()), 3) if ((t >= a) & (t <= b)).any() else None for a, b in zip(bins[:-1], bins[1:])]
    e = [ctr + ax * t.min(), ctr + ax * t.max()]
    # contact with model: vertices inside the model or within 0.05 mm
    inside = np.zeros(len(v), bool)
    for c2 in model:
        try:
            inside |= c2.contains(v)
        except Exception:
            pass
    dm, _ = mtree.query(v)
    touch = inside | (dm < 0.05)
    tilt = float(np.degrees(np.arccos(min(1, abs(ax[2])))))
    rows.append(dict(faces=len(c.faces), wt=bool(c.is_watertight), vol=round(float(abs(c.volume)), 3) if c.is_watertight else None,
                     ext=c.extents.round(3).tolist(), sv=(s / max(s[0], 1e-9)).round(3).tolist(), length=round(L, 3),
                     d_profile=prof, end_lo=np.round(e[0], 2).tolist(), end_hi=np.round(e[1], 2).tolist(),
                     tilt_from_z=round(tilt, 1), n_touch=int(touch.sum()), frac_inside=round(float(inside.mean()), 3),
                     touch_pts=np.round(v[touch].mean(0), 2).tolist() if touch.any() else None,
                     min_dist_model=round(float(dm.min()), 3), zmin=round(float(v[:, 2].min()), 2), zmax=round(float(v[:, 2].max()), 2)))
rows.sort(key=lambda r: -(r['vol'] or 0))
json.dump(dict(file=sys.argv[1], bounds=m.bounds.round(3).tolist(), model_faces=[len(c.faces) for c in model],
               model_vol=[round(float(abs(c.volume)), 3) for c in model], supports=rows), open(out + '_supports.json', 'w'), indent=1)
for r in rows:
    print({k: r[k] for k in ('faces', 'vol', 'ext', 'length', 'd_profile', 'tilt_from_z', 'frac_inside', 'min_dist_model', 'zmin', 'zmax')})
