"""Does the met446732 kada open, and does it stay shut? The long half is turned about the hinge pin with the clasp's pin out, degree
by degree, and the metal that runs into the other half is measured; closed, it is pulled against the clasp's pin every way.

    python agent/pieces/met446732/opens.py            # from the repository's root; about 3 minutes and 4.5 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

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


def head_of(half: m3d.Manifold) -> m3d.Manifold:
    """The half's end at the clasp, as it lies closed."""
    return half ^ m3d.Manifold.cube((80, 60, 40)).translate((-40, 18, -20))


def unscrewed(ball: m3d.Manifold, turns: float) -> m3d.Manifold:
    """The ball turned off its right-handed thread, down by one pitch a turn."""
    x, y = kada.on_plane(kada.CLASP_AT)
    return ball.translate((-x, -y, 0)).rotate((0, 0, -360 * turns)).translate((x, y, -kada.PITCH_POST * turns))


def turned_in_seat(pin: m3d.Manifold, near: m3d.Manifold) -> int:
    """Degrees the worn pin can be turned about itself before its square meets the seat: 90 is a pin that turns with its ball."""
    x, y = kada.on_plane(kada.CLASP_AT)
    for a in range(1, 91):
        if min((pin.translate((-x, -y, 0)).rotate((0, 0, w * a)).translate((x, y, 0)) ^ near).volume() for w in (1, -1)) > TOUCH:
            return a - 1
    return 90


def drawn(halves: m3d.Manifold) -> dict:
    """The clasp opened as the wearer does it; what meets on the way, mm3 at the worst place."""
    pin, ball = kada.clasp_pin(), kada.clasp_ball()
    near = halves ^ m3d.Manifold.cube((12, 12, 40), True).translate((*kada.on_plane(kada.CLASP_AT), 0))
    off = [(unscrewed(ball, t / 8) ^ (pin + near)).volume() for t in range(0, 75)]
    pulled = [(pin.translate((0, 0, .1 * k)) ^ near).volume() for k in range(0, 160)]
    held = [(ball.translate(tuple(.2 * np.array(d))) ^ pin).volume() for d in ((0, 0, -1), (0, 0, 1))]
    return {'clasp pin turns in its seat, degrees': turned_in_seat(pin, near), 'ball unscrewed, meets mm3': round(max(off), 5), 'pin drawn out 16 mm, meets mm3': round(max(pulled), 5),
            'ball pulled straight, the thread stops it': [v > TOUCH for v in held]}


def report(short: m3d.Manifold, long: m3d.Manifold) -> dict:
    way = kada.OPENS_WAY                                                         # at 1 degree both ways are free
    free = 0
    for a in STEPS:
        met = (turned(long, way * a) ^ short).volume()
        if met > TOUCH:
            break
        free = a
    ends = [np.asarray(m.to_mesh().vert_properties)[:, :3] for m in (head_of(short), turned(head_of(long), way * free))]
    mouth = float(cKDTree(ends[0]).query(ends[1][::5])[0].min())                    # the way in for the wrist, from point to point
    pin, ball = kada.clasp_pin(), kada.clasp_ball()
    stopped = {}
    for name, step in {'apart': (1, 0, 0), 'up': (0, 1, 0), 'down': (0, -1, 0)}.items():
        moved = pin.translate(tuple(.4 * np.array(step)))                       # the pin taken along by the long half
        stopped[name] = (moved ^ short).volume() > TOUCH
    return {'opens to degrees': free, 'mouth mm': round(mouth, 1),
            'closed, halves run into each other mm3': round((short ^ long).volume(), 4),
            'clasp pin runs into the halves mm3': round((pin ^ (short + long)).volume(), 4), 'clasp pin holds against': stopped, **drawn(short + long),
            'ball and pin run into each other mm3': round((pin ^ ball).volume(), 5)}


if __name__ == '__main__':
    for name, walls in (('standard', kada.STANDARD), ('lightweight', kada.LIGHT))[:1 if '--one' in sys.argv else 2]:
        print(name, report(*kada.bodies(walls)), flush=True)
