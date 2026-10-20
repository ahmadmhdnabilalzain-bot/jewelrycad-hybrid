"""Dense r-z profile of the Ø2.0 post/bezel tube top (files 173/190/193/230)."""
import sys, numpy as np, trimesh
N = sys.argv[1]
m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({N}).stl")
for p in m.split(only_watertight=False):
    e = p.extents
    if 1.9 < e[0] < 2.1 and 1.9 < e[1] < 2.1:
        c = p.bounds.mean(0); v = p.vertices - [c[0], c[1], 0]; r = np.hypot(v[:,0], v[:,1])
        zs = np.unique(np.round(v[:,2], 3))
        print(N, "tube z", p.bounds[:,2].round(3), "distinct z levels:", len(zs))
        for zz in zs:
            k = np.abs(v[:,2]-zz) < 0.0015
            rr = np.unique(np.round(r[k], 3))
            print(f"  z={zz:.3f} r={rr.tolist()[:8]}")
        break
