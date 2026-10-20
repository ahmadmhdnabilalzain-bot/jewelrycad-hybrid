"""For every genus>=1 shell (unique shapes only), slice through its centroid normal to
each axis and report the inner holes' bounding size -> eye / jump-ring / bail IDs.
usage: holes.py <stl> [max_vol]
"""
import sys

import numpy as np
import trimesh

path = sys.argv[1]
max_vol = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
seen = set()
for p in trimesh.load(path, force='mesh').split(only_watertight=False):
    if not p.is_watertight or (2 - p.euler_number) // 2 < 1 or abs(p.volume) > max_vol:
        continue
    key = (round(abs(p.volume), 1), tuple(np.round(np.sort(p.extents), 1)))
    if key in seen:
        continue
    seen.add(key)
    res = []
    for ax in range(3):
        best = None  # largest hole over 7 slices along this axis
        for t in np.linspace(0.15, 0.85, 7):
            o = p.centroid.copy(); o[ax] = p.bounds[0][ax] + t * p.extents[ax]
            sec = p.section(plane_origin=o, plane_normal=np.eye(3)[ax])
            if sec is None:
                continue
            p2, _ = sec.to_2D()
            for poly in p2.polygons_full:
                for h in poly.interiors:
                    b = np.array(h.bounds)
                    if best is None or h.area > best[0]:
                        best = (h.area, f'n={"xyz"[ax]} hole {b[2]-b[0]:.2f}x{b[3]-b[1]:.2f} (outer {poly.bounds[2]-poly.bounds[0]:.2f}x{poly.bounds[3]-poly.bounds[1]:.2f})')
        if best:
            res.append(best[1])
    print(f'vol={abs(p.volume):.2f} ext={np.round(p.extents,2)} c={np.round(p.centroid,2)}', '; '.join(res) or 'no planar hole at centroid')
