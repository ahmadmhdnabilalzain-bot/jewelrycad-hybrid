"""Pin tip height above plate: down-rays at pin centres vs ring of points 0.45 mm away. usage: pin_height.py <stl> <comp>"""
import sys, numpy as np, trimesh
from scipy.spatial import cKDTree
m = trimesh.load(sys.argv[1], force='mesh'); m.merge_vertices()
c = sorted(m.split(only_watertight=False), key=lambda c: -len(c.faces))[int(sys.argv[2])]
pts = []
for z in np.linspace(*c.bounds[:, 2], 60)[1:-1]:
    s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: continue
    pts += [p.centroid.coords[0] for p in s.to_2D(to_2D=np.eye(4))[0].polygons_full if 0.5 < 2*np.sqrt(p.area/np.pi) < 0.65 and not p.interiors]
pts = np.unique(np.round(np.array(pts), 1), axis=0)
rng = np.random.default_rng(0); pins = pts[rng.choice(len(pts), min(80, len(pts)), replace=False)]
top = c.bounds[1, 2] + 1
def hitz(xy):
    o = np.c_[xy, np.full(len(xy), top)]; loc, ri, _ = c.ray.intersects_location(o, np.tile([0, 0, -1], (len(o), 1)), multiple_hits=False)
    z = np.full(len(o), np.nan); z[ri] = loc[:, 2]; return z
tip = hitz(pins)
ang = np.linspace(0, 2*np.pi, 12, endpoint=False)
ring = np.concatenate([pins + 0.45*np.c_[np.cos(a), np.sin(a)][0] for a in ang])
rz = hitz(ring).reshape(len(ang), len(pins))
plate = np.nanmin(rz, 0)
h = tip - plate; h = h[np.isfinite(h)]
print("pins sampled", len(pins), "tip-above-plate p10/50/90", np.percentile(h, [10, 50, 90]).round(3))
