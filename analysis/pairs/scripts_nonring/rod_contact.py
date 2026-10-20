"""Crossed-rod pendant: rod axes, waist radius, tilt, and gap between angular neighbours.
usage: rod_contact.py <stl> <scale>"""
import sys, numpy as np, trimesh
from scipy.spatial import cKDTree
m = trimesh.load(sys.argv[1], force="mesh"); m.apply_scale(float(sys.argv[2]))
rods = [s for s in m.split(only_watertight=False) if s.extents.max() > 20]
info = []
for s in rods:
    v = s.vertices - s.vertices.mean(0); w, V = np.linalg.eigh(v.T @ v); ax = V[:, -1]
    if ax[1] < 0: ax = -ax
    info.append((s, s.vertices.mean(0), ax))
cen = np.mean([c for _, c, _ in info], 0)
ang = [np.degrees(np.arctan2(c[2] - cen[2], c[0] - cen[0])) for _, c, _ in info]
order = np.argsort(ang)
print("bundle centre", np.round(cen, 2), "rods", len(rods))
for k in order:
    s, c, ax = info[k]
    r = np.hypot(c[0] - cen[0], c[2] - cen[2])
    print(f"ang {ang[k]:7.1f}  waist r {r:.2f}  tilt from y {np.degrees(np.arccos(abs(ax[1]))):.1f}")
gaps = []
for a, b in zip(order, np.roll(order, -1)):
    d, _ = cKDTree(info[b][0].sample(60000)).query(info[a][0].sample(60000)); gaps.append(d.min())
print("neighbour min gaps:", np.round(gaps, 3))
