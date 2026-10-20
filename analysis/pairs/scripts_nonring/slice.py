"""Horizontal (or axis) slice: polygons and their holes, min-rotated-rect sizes.
usage: slice.py <stl> <axis x|y|z> <value> [scale] [lo hi]  (lo/hi filter on first in-plane coord)"""
import sys, numpy as np, trimesh
from shapely.geometry import Polygon
m = trimesh.load(sys.argv[1], force="mesh")
ax = "xyz".index(sys.argv[2]); v = float(sys.argv[3])
s = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
if s != 1: m.apply_scale(s)
n = np.zeros(3); n[ax] = 1; o = np.zeros(3); o[ax] = v
sec = m.section(plane_origin=o, plane_normal=n)
if sec is None: print("empty"); sys.exit()
keep = [i for i in range(3) if i != ax]
def mrr(g):
    r = g.minimum_rotated_rectangle; c = np.array(r.exterior.coords)
    e = sorted([np.linalg.norm(c[1]-c[0]), np.linalg.norm(c[2]-c[1])], reverse=True); return [round(x, 2) for x in e]
lo, hi = (float(sys.argv[5]), float(sys.argv[6])) if len(sys.argv) > 6 else (-1e9, 1e9)
polys = []
for ent in sec.discrete:
    p = ent[:, keep]
    if len(p) >= 3: polys.append(Polygon(p).buffer(0))
polys = [p for p in polys if not p.is_empty and lo <= p.centroid.x <= hi]
polys.sort(key=lambda p: p.centroid.x)
# loops: report each closed loop; nested ones are holes of the enclosing one
for i, p in enumerate(polys):
    inside = [j for j, q in enumerate(polys) if j != i and q.area > p.area and q.contains(p.representative_point())]
    tag = "HOLE" if len(inside) % 2 else "solid"
    print(f"{tag:5s} c=({p.centroid.x:7.2f},{p.centroid.y:6.2f}) area={p.area:7.3f} mrr={mrr(p)} eqD={2*np.sqrt(p.area/np.pi):.2f}")
