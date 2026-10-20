"""Radial profile (about vertical Z axis through bbox centre) of components matching an extent filter.
usage: profile.py N exmin exmax  -> components whose max extent in [exmin, exmax]"""
import sys, numpy as np, trimesh
n, lo, hi = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
m = trimesh.load(f"C:/Users/Opera/jewelrycad-training-data/originals/1 ({n}).stl")
seen = set()
for p in m.split(only_watertight=False):
    e = p.extents.max()
    key = tuple(np.round(p.extents, 2))
    if not (lo <= e <= hi) or key in seen: continue
    seen.add(key)
    c = p.bounds.mean(0); v = p.vertices - c
    r = np.hypot(v[:,0], v[:,1]); z = v[:,2]
    zb = np.linspace(z.min(), z.max(), 9)
    prof = [f"{(a-z.min()):.2f}:{r[(z>=a-1e-3)&(z<=b+1e-3)].max():.3f}/{r[(z>=a-1e-3)&(z<=b+1e-3)].min():.3f}" for a, b in zip(zb[:-1], zb[1:])]
    print(f"{n} faces={len(p.faces)} wt={p.is_watertight} ext={np.round(p.extents,3).tolist()} ctr={np.round(c,2).tolist()} euler={p.euler_number}")
    print("   z:rmax/rmin ", " ".join(prof))
