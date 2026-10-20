"""Diff a model vs the same model with supports; characterise added geometry.
usage: sprue_diff.py <base.stl> <supported.stl> <out_prefix>
"""
import json
import sys

import numpy as np
import trimesh
from scipy.spatial import cKDTree


def load(p):
    m = trimesh.load(p, force='mesh')
    if m.extents.max() < 5:      # metres/cm guard (same as measure_stl)
        m.apply_scale(10 if m.extents.max() > 0.5 else 1000)
    return m


base, sup = load(sys.argv[1]), load(sys.argv[2])
out = sys.argv[3]
print('base extents', base.extents, 'sup extents', sup.extents)
print('base bounds', base.bounds.tolist(), 'sup bounds', sup.bounds.tolist())

# align by matching: try identity first; if centroid offset large, do ICP on base->sup
tree_sup = cKDTree(sup.vertices)
d0, _ = tree_sup.query(base.vertices[::max(1, len(base.vertices) // 20000)])
print('identity: median base->sup vertex dist %.4f' % np.median(d0))
T = np.eye(4)
if np.median(d0) > 0.01:
    T, _, cost = trimesh.registration.icp(base.vertices[::max(1, len(base.vertices) // 5000)], sup.vertices[::max(1, len(sup.vertices) // 50000)], max_iterations=60)
    base.apply_transform(T)
    d0, _ = tree_sup.query(base.vertices[::max(1, len(base.vertices) // 20000)])
    print('after ICP median dist %.4f' % np.median(d0))

# faces of sup whose 3 verts are far from base surface = added geometry
pq = trimesh.proximity.ProximityQuery(base)
tb = cKDTree(base.vertices)
dv, _ = tb.query(sup.vertices)
cand = dv > 0.02
if cand.any():  # refine with true surface distance for candidates
    idx = np.where(cand)[0]
    _, ds, _ = pq.on_surface(sup.vertices[idx])
    dv[idx] = ds
far_v = dv > 0.03
added_f = far_v[sup.faces].any(axis=1)
add = sup.submesh([np.where(added_f)[0]], append=True)
add.export(out + '_added.stl')
print('added faces', added_f.sum(), 'of', len(sup.faces))

up = np.array([0, 0, 1.0])
comps = add.split(only_watertight=False)
rows = []
for c in comps:
    v = c.vertices
    if len(v) < 6:
        continue
    ctr = v.mean(0)
    u, s, vt = np.linalg.svd(v - ctr, full_matrices=False)
    ax = vt[0]
    t = (v - ctr) @ ax
    L = t.max() - t.min()
    radial = np.linalg.norm((v - ctr) - np.outer(t, ax), axis=1)
    # diameter: median radial in middle 60% of length
    mid = (t > t.min() + 0.2 * L) & (t < t.max() - 0.2 * L)
    dmid = 2 * np.median(radial[mid]) if mid.sum() > 3 else 2 * np.median(radial)
    dmax = 2 * radial.max()
    # ends: which end touches base (attachment)
    e1, e2 = ctr + ax * t.min(), ctr + ax * t.max()
    d1, d2 = tb.query([e1, e2])[0]
    ang = np.degrees(np.arccos(abs(ax @ up)))   # 0 = vertical
    rows.append(dict(faces=len(c.faces), length=round(float(L), 3), d_mid=round(float(dmid), 3),
                     d_max=round(float(dmax), 3), ext=[round(float(x), 2) for x in c.extents],
                     tilt_from_z_deg=round(float(ang), 1), end1=np.round(e1, 2).tolist(), end2=np.round(e2, 2).tolist(),
                     end_to_base=[round(float(d1), 2), round(float(d2), 2)],
                     vol=round(float(abs(c.volume)), 3) if c.is_watertight else None,
                     watertight=bool(c.is_watertight)))
rows.sort(key=lambda r: -r['d_mid'])
json.dump(dict(n=len(rows), base_extents=base.extents.round(3).tolist(), sup_extents=sup.extents.round(3).tolist(),
               base_bounds=base.bounds.round(3).tolist(), sup_bounds=sup.bounds.round(3).tolist(),
               added_bounds=add.bounds.round(3).tolist(), comps=rows), open(out + '_diff.json', 'w'), indent=1)
dm = np.array([r['d_mid'] for r in rows])
print('components', len(rows))
print('d_mid hist', np.histogram(dm, bins=[0, .3, .5, .7, 1, 1.5, 2, 3, 5, 50]))
for r in rows[:15]:
    print(r)
