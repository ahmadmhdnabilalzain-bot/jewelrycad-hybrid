"""Equivalent round-wire diameter of closed wire-like head shells: d = 4V/A (exact for a long cylinder)."""
import sys, numpy as np, trimesh
for N in sys.argv[1:]:
    m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({N}).stl")
    for p in m.split(only_watertight=False):
        if p.is_watertight and p.extents.max() > 2.5 and p.bounds[1,2] > 9.7 and p.extents[0] < 12:
            print(N, "ext", np.round(p.extents,2).tolist(), f"V={p.volume:.2f} A={p.area:.2f} d_eq={4*p.volume/p.area:.3f}")
