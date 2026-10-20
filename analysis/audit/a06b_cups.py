"""Seat cups in 180/188/193: horizontal (z) sections through each cup-sized shell.
OD = max equivalent outer Ø over heights; bore = min interior-ring Ø; cone rim Ø at top."""
import sys, numpy as np, shapely
from alib import OR, read_tris, tmesh
for name in sys.argv[1:]:
    m = tmesh(read_tris(OR + f"1 ({name}).stl"))
    print("==", name)
    for c in m.split(only_watertight=False):
        e = c.extents
        if not (1.2 < e[0] < 1.9 and 1.2 < e[1] < 1.9 and e[2] < 1.6): continue
        z0, z1 = c.bounds[:, 2]
        od, holes = [], []
        for z in np.linspace(z0, z1, 25)[1:-1]:
            s = c.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
            if s is None: continue
            P, _ = s.to_2D()
            for p in P.polygons_full:
                od.append(2*np.sqrt(shapely.Polygon(p.exterior).area/np.pi))
                holes += [(z - z0, 2*np.sqrt(shapely.Polygon(h).area/np.pi)) for h in p.interiors]
        if not holes: print(f"  cup-size shell {e.round(2)} no bore"); continue
        H = np.array(holes); top = H[H[:,0] > (z1-z0)*0.85]
        print(f"  cup OD {max(od):.3f}  height {z1-z0:.2f}  min bore {H[:,1].min():.3f}  "
              f"ratio {H[:,1].min()/max(od):.2f}  rim-cone Ø {top[:,1].max() if len(top) else float('nan'):.3f} ({(top[:,1].max() if len(top) else 0)/max(od):.2f}xOD)")
