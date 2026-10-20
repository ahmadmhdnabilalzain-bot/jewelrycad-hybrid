"""Ortho depth renders (top=+Z, front=-Y, side=+X) via face-centroid splat.
usage: render.py <stl> <out_png> [scale] [xmin xmax ymin ymax]  (optional crop in mm, top view)"""
import sys, numpy as np, trimesh, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
m = trimesh.load(sys.argv[1], force="mesh")
s = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
if s != 1: m.apply_scale(s)
c = m.triangles_center
if len(sys.argv) > 7:
    x0, x1, y0, y1 = map(float, sys.argv[4:8]); k = (c[:,0]>x0)&(c[:,0]<x1)&(c[:,1]>y0)&(c[:,1]<y1); c = c[k]
views = [("top XY (colour=z)", 0, 1, 2), ("front XZ (colour=-y)", 0, 2, 1), ("side YZ (colour=x)", 1, 2, 0)]
fig, ax = plt.subplots(1, 3, figsize=(24, 8))
for a, (t, i, j, d) in zip(ax, views):
    o = np.argsort(c[:, d] if d != 1 else -c[:, d])
    a.scatter(c[o, i], c[o, j], c=c[o, d], s=0.3, cmap="viridis", linewidths=0)
    a.set_aspect("equal"); a.set_title(t); a.grid(True, lw=0.3)
plt.tight_layout(); plt.savefig(sys.argv[2], dpi=80)
