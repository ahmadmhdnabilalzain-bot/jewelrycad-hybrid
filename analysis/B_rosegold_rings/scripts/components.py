"""Dump every non-debris component of each B-group STL (ring axis = Y in this family)."""
import sys, numpy as np, trimesh
from collections import Counter
SRC = "C:/Users/Opera/jewelrycad-training-data/originals/1 ({}).stl"
for n in sys.argv[1:]:
    m = trimesh.load(SRC.format(n), process=True)
    parts = m.split(only_watertight=False)
    print(f"=== {n}: tris={len(m.faces)} bounds={np.round(m.bounds,3).tolist()} parts={len(parts)}")
    debris = [p for p in parts if p.extents.max() < 0.8]
    if debris:
        ex = Counter(tuple(np.round(p.extents, 2)) for p in debris)
        print("  debris<0.8mm:", len(debris), "common extents:", ex.most_common(3))
    rows = []
    for p in parts:
        if p.extents.max() < 0.8: continue
        wt = p.is_watertight
        vol = abs(p.volume) if wt else None
        cvx = vol / p.convex_hull.volume if wt and p.convex_hull.volume > 0 else None
        rows.append((len(p.faces), wt, vol, cvx, np.round(p.extents, 3).tolist(), np.round(p.bounds.mean(0), 2).tolist(), len(p.vertices)))
    for r in sorted(rows, key=lambda r: -r[0]):
        f, wt, vol, cvx, ext, c, nv = r
        print(f"  f={f:6d} wt={wt!s:5} vol={'%.3f'%vol if vol is not None else '-':>8} cvx={'%.3f'%cvx if cvx else '-':>6} ext={ext} ctr={c}")
