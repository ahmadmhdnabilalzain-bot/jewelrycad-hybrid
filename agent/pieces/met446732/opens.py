"""Does the met446732 kada open, and does it stay shut? The long half is turned about the hinge pin with the clasp's pin out, degree
by degree, and the metal that runs into the other half is measured; closed, it is pulled against the clasp's pin every way.

    python agent/pieces/met446732/opens.py            # from the repository's root; about 3 minutes and 4.5 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as kada

TOUCH = 1e-3                    # mm3 of overlap that is a rounding error
STEPS = (*range(1, 10), *range(10, 95, 5))


def turned(solid: m3d.Manifold, degrees: float) -> m3d.Manifold:
    """About the hinge's pin, which stands across the hoop (along Z)."""
    joint = np.asarray(kada.hinge_joint().body('pin').solid.bounding_box())
    x, y = (joint[:3] + joint[3:])[:2] / 2
    return solid.translate((-x, -y, 0)).rotate((0, 0, degrees)).translate((x, y, 0))


def mouth(short: m3d.Manifold, long: m3d.Manifold) -> float:
    """mm between the heads: the way in for the wrist."""
    return float(short.min_gap(long ^ m3d.Manifold.cube((60, 60, 40)).translate((-20, 5, -20)), 80.0)) if not long.is_empty() else 0.0


def report(short: m3d.Manifold, long: m3d.Manifold) -> dict:
    way = 1 if (turned(long, 1) ^ short).volume() <= (turned(long, -1) ^ short).volume() else -1
    free = 0
    for a in STEPS:
        met = (turned(long, way * a) ^ short).volume()
        if met > TOUCH:
            break
        free = a
    head = short ^ m3d.Manifold.cube((80, 60, 40)).translate((-60, 5, -20))
    pin = kada.clasp_pin()
    stopped = {}
    for name, step in {'apart': (1, 0, 0), 'up': (0, 1, 0), 'down': (0, -1, 0)}.items():
        moved = pin.translate(tuple(.4 * np.array(step)))                       # the pin taken along by the long half
        stopped[name] = (moved ^ short).volume() > TOUCH
    return {'opens to degrees': free, 'mouth mm': round(mouth(head, turned(long, way * free)), 1),
            'closed, halves run into each other mm3': round((short ^ long).volume(), 4),
            'clasp pin runs into the halves mm3': round((pin ^ (short + long)).volume(), 4), 'clasp pin holds against': stopped}


if __name__ == '__main__':
    for name, walls in (('standard', kada.STANDARD), ('lightweight', kada.LIGHT))[:1 if '--one' in sys.argv else 2]:
        print(name, report(*kada.bodies(walls)), flush=True)
