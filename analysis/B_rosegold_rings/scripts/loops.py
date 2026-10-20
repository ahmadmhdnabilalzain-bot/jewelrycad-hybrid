"""List closed loops of a horizontal (z) or YZ (x) section: equivalent diameter, centre, hole/solid.
usage: loops.py N axis value   (axis z or x)"""
import sys, numpy as np, trimesh
from shapely.geometry import Polygon
n, ax, val = sys.argv[1], sys.argv[2], float(sys.argv[3])
m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl")
normal = {"z": [0,0,1], "x": [1,0,0], "y": [0,1,0]}[ax]
s = m.section(normal, np.array(normal) * val)
idx = {"z": (0,1), "x": (1,2), "y": (0,2)}[ax]
polys = []
for e in s.discrete:
    if len(e) < 4 or np.linalg.norm(e[0]-e[-1]) > 1e-3: continue
    p = Polygon(e[:, idx])
    if p.is_valid and p.area > 1e-4: polys.append(p)
out = []
for i, p in enumerate(polys):
    depth = sum(1 for j, q in enumerate(polys) if j != i and q.area > p.area and q.contains(p.representative_point()))
    c = p.centroid
    out.append((round(c.x,2), round(c.y,2), round(2*np.sqrt(p.area/np.pi),3), "hole" if depth % 2 else "solid", round(p.bounds[2]-p.bounds[0],3), round(p.bounds[3]-p.bounds[1],3)))
for o in sorted(out): print(n, ax, val, "ctr=(%s,%s) eqD=%s %s bbox=%sx%s" % o)
