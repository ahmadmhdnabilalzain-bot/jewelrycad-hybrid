"""Render components whose centroid lies in an xy box, each shell its own colour.
usage: zoom.py <stl> <xmin> <xmax> <ymin> <ymax> <out.png>
"""
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

path, x0, x1, y0, y1, out = sys.argv[1], *map(float, sys.argv[2:6]), sys.argv[6]
parts = [p for p in trimesh.load(path, force='mesh').split(only_watertight=False)
         if x0 <= p.centroid[0] <= x1 and y0 <= p.centroid[1] <= y1]
allv = np.vstack([p.vertices for p in parts])
c, r = allv.mean(0), np.ptp(allv, 0).max() / 2
cmap = plt.get_cmap('tab20')
fig = plt.figure(figsize=(16, 8))
for i, (el, az, t) in enumerate([(90, -90, 'top'), (0, -90, 'front'), (0, 0, 'side'), (30, -60, 'iso')]):
    ax = fig.add_subplot(1, 4, i + 1, projection='3d')
    for k, p in enumerate(parts):
        ax.add_collection3d(Poly3DCollection(p.vertices[p.faces], facecolor=cmap(k % 20), edgecolor='none', alpha=0.85))
    for f in (ax.set_xlim, ax.set_ylim, ax.set_zlim):
        pass
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(el, az); ax.set_title(t)
plt.suptitle(f'{path.split("/")[-1]} box x[{x0},{x1}] y[{y0},{y1}]  {len(parts)} shells')
plt.tight_layout(); plt.savefig(out, dpi=90)
for p in parts:
    print(np.round(p.bounds, 2).tolist(), 'vol', round(abs(p.volume), 2) if p.is_watertight else None)
