"""One casting of wip/shape.py, its slits closed, through the sign-off's mesh checks (1 to 3 minutes):
check.py top|upper_cage|cup|lower_cage|drop [light]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, *[os.pardir] * 4))
sys.path[:0] = [HERE, os.path.join(ROOT, 'engine'), os.path.dirname(HERE)]

import numpy as np

import final_check as F
import seats
import shape
from bench import crevices

which, light = sys.argv[1], 'light' in sys.argv
wall = shape.WALL['light' if light else 'standard'] / shape.SCALE
m = dict(top=lambda: shape.top(light), upper_cage=shape.upper_cage, cup=lambda: shape.cup(wall, light), lower_cage=shape.lower_cage,
         drop=lambda: shape.drop(light))[which]()
m, closed, left = crevices.close_solid(m.simplify(.0002 if which == 'cup' else .0006), [], None, shape.FINEST / shape.SCALE + .01)
q = seats.manifold_to_trimesh(shape._whole(which, m.scale([shape.SCALE] * 3)))
e = F.Expected('earring', 1, karat='21k', colour='yellow')
s = F._surface(q)
print(which, 'light' if light else 'standard', f'{q.volume * .01706:.3f} g', 'slits filled', len(closed), 'left', len(left))
for x in closed + left:
    a = np.array(x['at'])
    print(f"   z {a[2]:.2f} r {np.hypot(a[0], a[1]):.2f} angle {np.degrees(np.arctan2(a[0], -a[1])):.0f} wide {x['mm']:.3f}")
for r in (F.check_drain(q), F.check_hollow_walls(q, s, e, None), F.check_blind_wells(s, None), F.check_narrow_holes(s), F.check_feather_edges(q, s)):
    print('  ', r.name, r.status, r.reason if r.status != 'pass' else '')
