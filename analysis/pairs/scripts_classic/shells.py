"""List the connected shells of an STL with volume and centroid angle around the finger.
usage: uv run python shells.py <stl> [scale]
Angle 0 = head direction (taken from the pair frame: the max-radius direction of the whole mesh).
"""
import math
import sys

import numpy as np
import trimesh

m = trimesh.load(sys.argv[1], force='mesh')
if len(sys.argv) > 2:
    m.apply_scale(float(sys.argv[2]))
parts = m.split(only_watertight=False)
print(len(parts), 'shells')
big = max(parts, key=lambda p: len(p.faces))
ext = big.extents
ax = int(np.argmin(ext))  # finger axis: thinnest extent of the main shank shell
oth = [i for i in range(3) if i != ax]
c = big.bounds.mean(0)
for p in sorted(parts, key=lambda p: -abs(p.volume)):
    q = p.centroid - c
    ang = math.degrees(math.atan2(q[oth[1]], q[oth[0]]))
    print(f'faces {len(p.faces):6d} vol {abs(p.volume):8.2f} ang {ang:7.1f} r {math.hypot(q[oth[0]], q[oth[1]]):6.2f} extents {np.round(p.extents, 2)}')
