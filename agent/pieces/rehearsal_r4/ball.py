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


def medallion() -> list:
    s = [R.dot((0, 0), 8.6, 1.0)]
    for k in range(8):
        s.append(R.dot(_polar(3.25, 45 * k + 22.5), 2.9, 1.6))
    s += [_ring(2.6, .8, 1.8), _ring(1.6, .7, 2.0), R.dot((0, 0), 1.8, 2.4), _ring(2.1, .35, .35, True)]
    for k in range(36):
        s.append(R.line([_polar(4.4, 10 * k), _polar(6.6, 10 * k)], (.45, .65, .75), (.55, .85, .7)))
    s += [_ring(7.0, .7, 1.05), _ring(7.7, .5, .7)]
    return s


def crown() -> list:
    """Round the medallion: pierced curls over its upper half, leaves below, rows of scallops behind."""
    s = []
    for deg in (25, 55, 90, 125, 155):
        c = _polar(8.7, deg)
        s += [R.line(R.spiral(c, 1.05, 1.05, .8, deg - 230), (.55, .8, .55), 1.1), R.dot(c, .9, .9),
              R.dot(c, .55, .7, sink=True)]
        s.append(R.line([_polar(7.8, deg + 16), _polar(10.0, deg + 16)], (.4, .9), (.5, .9)))
    for deg in (200, 228, 255, 285, 312, 340):
        s.append(R.line([_polar(7.7, deg), _polar(9.3, deg + 6), _polar(10.6, deg - 4)], (.5, 1.6, .5), (.6, 1.1, .5)))
    for ring, radius in enumerate((11.6, 14.0, 16.6, 19.4, 22.4)):
        count = max(int(2 * np.pi * SIZE * np.sin(radius / SIZE) / 2.6), 5)
        for k in range(count):
            deg = 360 * (k + .5 * (ring % 2)) / count
            s += [R.dot(_polar(radius, deg), 2.7, 1.1), R.dot(_polar(radius - .25, deg), 1.0, .5, sink=True)]
    return s


def ball(grow: float = 0.0, widen_mm: float = 0.0) -> m3d.Manifold:
    a, out, up = L.BALL_HALF
    return orb(L.centre(0), AXIS, (0, 0, 1), (a, up, out), medallion() + crown(), 'ball', grow=grow, widen_mm=widen_mm)


def hollow() -> m3d.Manifold:
    """The ball's cavity with a drain towards the wrist; the metal by the clasp stays solid."""
    void = m3d.Manifold.sphere(1.0, 144).scale([5.0, 6.6, 9.0]).translate(L.centre(0).tolist())
    drain = m3d.Manifold.cylinder(12.0, 2.2, 2.2, 96).rotate([-90, 0, 0]).translate(L.centre(0).tolist())
    return void + drain
