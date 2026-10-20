"""Group components of each STL by shape signature; print counts, dims, placement.
usage: uv run python analysis/C_bracelets_pendants/components.py <file.stl> [...]
"""
import sys
from collections import defaultdict

import numpy as np
import trimesh

for path in sys.argv[1:]:
    m = trimesh.load(path, force='mesh')
    parts = m.split(only_watertight=False)
    groups = defaultdict(list)
    for p in parts:
        vol = abs(p.volume) if p.is_watertight else -1
        ext = np.sort(p.extents)[::-1]
        key = (round(vol, 1), tuple(np.round(ext, 1)))
        groups[key].append(p)
    print(f'\n##### {path}  parts={len(parts)}  groups={len(groups)}')
    for (vol, ext), ps in sorted(groups.items(), key=lambda kv: -kv[0][0]):
        p = ps[0]
        hull = p.convex_hull.volume if len(p.vertices) > 3 else 0
        conv = vol / hull if hull and vol > 0 else None
        genus = (2 - p.euler_number) // 2 if p.is_watertight else None
        cs = np.array([q.centroid for q in ps])
        span = np.round(np.ptp(cs, 0), 2) if len(ps) > 1 else ''
        print(f'n={len(ps):3d} vol={vol:8.3f} ext(sorted)={ext} axis-ext={np.round(p.extents,3)} '
              f'faces={len(p.faces)} wt={p.is_watertight} genus={genus} '
              f'conv={None if conv is None else round(conv,3)} centroid0={np.round(p.centroid,2)} span={span}')
