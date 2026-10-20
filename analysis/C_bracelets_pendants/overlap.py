"""Pairwise relation of shells with overlapping bboxes: intersection volume (manifold3d)
or, if disjoint, min gap (closest-point). Tells whether parts are meant to be unioned
(overlapping primitives) or are separate interlocked/loose pieces.
usage: overlap.py <stl> [xmin xmax ymin ymax]
"""
import sys

import manifold3d as mf
import numpy as np
import trimesh

m = trimesh.load(sys.argv[1], force='mesh')
parts = [p for p in m.split(only_watertight=False) if p.is_watertight]
if len(sys.argv) > 2:
    x0, x1, y0, y1 = map(float, sys.argv[2:6])
    parts = [p for p in parts if x0 <= p.centroid[0] <= x1 and y0 <= p.centroid[1] <= y1]


def man(p):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(p.vertices, np.float32),
                               tri_verts=np.asarray(p.faces, np.uint32)))


ms = [man(p) for p in parts]
isolated = 0
for i, a in enumerate(parts):
    touches = []
    for j, b in enumerate(parts):
        if j <= i:
            continue
        if np.any(a.bounds[1] < b.bounds[0] - 0.3) or np.any(b.bounds[1] < a.bounds[0] - 0.3):
            continue
        iv = (ms[i] ^ ms[j]).volume()
        if iv > 1e-4:
            touches.append(f'{j}:overlap {iv:.3f}mm3')
        else:
            d = trimesh.proximity.closest_point(b, a.vertices[::max(1, len(a.vertices) // 3000)])[1].min()
            touches.append(f'{j}:gap {d:.3f}mm')
    print(i, f'vol={abs(a.volume):.2f} ext={np.round(a.extents, 2)} c={np.round(a.centroid, 2)}', touches)
