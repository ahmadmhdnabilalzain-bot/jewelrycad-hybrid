"""Pave prong pins on 50/51 stations: horizontal sections -> pin diam, spacing, plate holes.
usage: pave.py <stl> <component index by size>"""
import sys, numpy as np, trimesh
from shapely.geometry import Polygon
from scipy.spatial import cKDTree
m = trimesh.load(sys.argv[1], force='mesh'); m.merge_vertices()
comps = sorted(m.split(only_watertight=False), key=lambda c: -len(c.faces)); c = comps[int(sys.argv[2])]
z0, z1 = c.bounds[:, 2]; print("comp z", round(z0, 2), round(z1, 2), "extents", c.extents.round(2))
zs = np.linspace(z0, z1, 41)[1:-1]
for z in zs:
    s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: continue
    p2, _ = s.to_2D(to_2D=np.eye(4))
    P = p2.polygons_full
    small = [p for p in P if p.area < 1.0]
    d = np.array([2*np.sqrt(p.area/np.pi) for p in small])
    holes = [Polygon(h) for p in P for h in p.interiors]
    hd = np.array([2*np.sqrt(h.area/np.pi) for h in holes])
    print(f"z={z:5.2f} npoly={len(P):4d} small(<1mm2)={len(small):4d} eqD med={np.median(d) if len(d) else 0:.3f} | holes={len(holes)} holeD med={np.median(hd) if len(hd) else 0:.3f}")
# pin layer: choose z with most small polys
best = max(zs, key=lambda z: len([p for p in (c.section(plane_origin=[0,0,z], plane_normal=[0,0,1]).to_2D(to_2D=np.eye(4))[0].polygons_full) if p.area < 1.0]) if c.section(plane_origin=[0,0,z], plane_normal=[0,0,1]) is not None else 0)
p2, _ = c.section(plane_origin=[0, 0, best], plane_normal=[0, 0, 1]).to_2D(to_2D=np.eye(4))
cs = np.array([p.centroid.coords[0] for p in p2.polygons_full if p.area < 1.0])
dd, _ = cKDTree(cs).query(cs, k=2); nn = dd[:, 1]
pd = np.array([2*np.sqrt(p.area/np.pi) for p in p2.polygons_full if p.area < 1.0])
print(f"PIN LAYER z={best:.2f}: pins={len(cs)} diam p10/50/90={np.percentile(pd,[10,50,90]).round(3)} centre NN spacing p10/50/90={np.percentile(nn,[10,50,90]).round(3)}")
