"""Ring sizing/shank for TAKIM 6 R (tool's ring_analysis returned null). Finger axis = Y."""
import glob, numpy as np, trimesh
from shapely.geometry import Polygon, Point
m = trimesh.load(glob.glob("C:/Users/Opera/Downloads/Designer STL/TAKIM 6 R.stl")[0], force='mesh')
print("bounds", m.bounds.round(2).tolist())
lo, hi = m.bounds
for y in np.linspace(lo[1], hi[1], 13)[1:-1]:
    s = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
    if s is None: continue
    p2, T = s.to_2D(to_2D=trimesh.transformations.rotation_matrix(np.pi/2, [1,0,0]))
    best = None
    for p in p2.polygons_full:
        for h in p.interiors:
            hp = Polygon(h); d = 2*np.sqrt(hp.area/np.pi)
            if 12 < d < 27 and (best is None or hp.area > best[1].area): best = (p, hp)
    # union of all polygons -> check ring closure by looking at a ray-free approach: report polygon count & bbox
    msg = f"y={y:6.2f} npoly={len(p2.polygons_full)}"
    if best:
        p, hp = best; c = hp.centroid
        # max inscribed circle approx: min distance from centroid to hole boundary
        r_in = hp.exterior.distance(c)
        msg += f" HOLE eqD={2*np.sqrt(hp.area/np.pi):.2f} inscribedD={2*r_in:.2f} centre={np.round(c.coords[0],2)}"
    print(msg)
