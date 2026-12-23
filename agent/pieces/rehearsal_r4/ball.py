"""The clasp ball between the two beaks: fan medallion with an eight petalled flower, curls above, scallops behind."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import layout as L
import relief as R
from orb import orb

AXIS = (0.0, -1.0, -0.06)          # the medallion looks out of the ring, a little down
SIZE = float(np.mean((L.BALL_HALF[0], L.BALL_HALF[2], L.BALL_HALF[1])))


def _ring(r, width, height, sink=False) -> R.Stroke:
    return R.line(R.spiral((0, 0), r, r, 1.0, 0, n=40), width, height, sink)


def _polar(r, deg):
    a = np.radians(deg)
    return np.array([r * np.cos(a), r * np.sin(a)])


def _shift(stroke: R.Stroke, by) -> R.Stroke:
    return R.Stroke(stroke.points + by, stroke.width, stroke.height, stroke.sink)


def medallion() -> list:
    s = [R.dot((0, 0), 8.6, 1.0)]
    for k in range(8):
        s.append(R.dot(_polar(3.0, 45 * k + 22.5), 2.7, 2.2))
    s += [R.dot((0, 0), 4.6, 1.9), _ring(1.55, .9, 2.2), R.dot((0, 0), 2.0, 2.3)]        # the stepped button
    for k in range(28):
        s.append(R.line([_polar(4.4, 360 / 28 * k), _polar(6.6, 360 / 28 * k)], (.5, .8, .95), (.8, 1.2, 1.0)))
    s += [_ring(7.0, .7, 1.05), _ring(7.7, .5, .7)]
    return s


def crown() -> list:
    """Round the medallion: pierced curls over its upper half, leaves below, rows of scallops behind."""
    s = []
    for deg in (15, 45, 75, 105, 135, 165):
        c = _polar(9.1, deg)
        s += [_shift(_ring(1.15, .9, 1.0), c), R.dot(c, .8, .6)]
    for deg in (200, 228, 255, 285, 312, 340):
        s.append(R.line([_polar(7.7, deg), _polar(9.3, deg + 6), _polar(10.6, deg - 4)], (.5, 1.6, .5), (.6, 1.1, .5)))
    for ring, radius in enumerate((11.6, 14.0, 16.6, 19.4, 22.4)):
        count = max(int(2 * np.pi * SIZE * np.sin(radius / SIZE) / 2.6), 5)
        for k in range(count):
            deg = 360 * (k + .5 * (ring % 2)) / count
            s += [R.dot(_polar(radius, deg), 2.7, 1.1), R.dot(_polar(radius - .25, deg), 1.0, .5, sink=True)]
    return s


CELL_MM = .085                     # under the sign-off's 0.1 mm facet bar
SMOOTH_MM = .66                    # at 0.4 the rosette and the ringed cells fail the turn bar


def ball(grow: float = 0.0, widen_mm: float = 0.0) -> m3d.Manifold:
    a, out, up = L.BALL_HALF
    return orb(L.centre(0), AXIS, (0, 0, 1), (a, up, out), medallion() + crown(), 'ball', cell_mm=CELL_MM, grow=grow, widen_mm=widen_mm,
               smooth_mm=SMOOTH_MM)


def drain() -> m3d.Manifold:
    """The ball's window towards the wrist."""
    return m3d.Manifold.cylinder(12.0, 2.2, 2.2, 96).rotate([-90, 0, 0]).translate(L.centre(0).tolist())
