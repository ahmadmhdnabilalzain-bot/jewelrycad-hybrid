"""Min surface gap between shell groups. usage: gap.py <stl> <axis> <min> <max>
Lists shells whose centre lies in [min,max] on axis, then the pairwise min gap (sampled, 20k pts)."""
import sys, numpy as np, trimesh
m = trimesh.load(sys.argv[1], force="mesh"); ax = "xyz".index(sys.argv[2]); lo, hi = float(sys.argv[3]), float(sys.argv[4])
sh = [s for s in m.split(only_watertight=False) if lo <= s.bounds.mean(0)[ax] <= hi]
for i, s in enumerate(sh): print(i, "bounds", np.round(s.bounds, 2).tolist(), "ext", np.round(s.extents, 2).tolist(), "vol", round(abs(s.volume), 3))
for i in range(len(sh)):
    for j in range(i + 1, len(sh)):
        p = sh[i].sample(20000)
        _, d, _ = trimesh.proximity.closest_point(sh[j], p)
        inside = sh[j].contains(p[:2000]).any() if sh[j].is_watertight else None
        print(f"gap {i}-{j}: {d.min():.3f}  (some pts inside: {inside})")
