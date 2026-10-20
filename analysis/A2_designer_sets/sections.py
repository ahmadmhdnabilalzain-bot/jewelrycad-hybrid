"""Slice a mesh and report cross-section polygons (wire/strip sizes).
usage: sections.py <stl-glob> <axis 0|1|2> <n-slices> [render.png]"""
import sys, glob, collections, numpy as np, trimesh
f = glob.glob(sys.argv[1])[0]; ax = int(sys.argv[2]); n = int(sys.argv[3])
m = trimesh.load(f, force='mesh')
lo, hi = m.bounds[0, ax], m.bounds[1, ax]
allw = []
for t in np.linspace(lo, hi, n + 2)[1:-1]:
    o = m.bounds.mean(0); o[ax] = t
    s = m.section(plane_origin=o, plane_normal=np.eye(3)[ax])
    if s is None: continue
    p2, _ = s.to_2D()
    rows = []
    for p in p2.polygons_full:
        r = p.minimum_rotated_rectangle
        xy = np.array(r.exterior.coords)
        e = sorted([np.linalg.norm(xy[1]-xy[0]), np.linalg.norm(xy[2]-xy[1])])
        rows.append((round(e[0], 2), round(e[1], 2), round(p.area, 3), len(p.interiors)))
    rows.sort(key=lambda r: r[2])
    allw += [r[0] for r in rows]
    print(f"{ax}={t:7.2f} npoly={len(rows):3d} (minor,major,area,holes) smallest:", rows[:6], " largest:", rows[-3:])
w = np.array(allw)
print("ALL polygon minor dims pct p5/25/50/75/95:", np.percentile(w, [5, 25, 50, 75, 95]).round(3), "count", len(w))
print("histogram of minor dims (0.1mm bins):", collections.Counter(np.round(w, 1)).most_common(12))
