"""The short collared tubes with the rubies, one on each horn of the two front heads: read on views 0, 2 and 3."""
from __future__ import annotations

from typing import NamedTuple

import manifold3d as m3d
import numpy as np
import seats

import tube

STONE = (3.3, 2.8)                     # an oval cabochon, mm
PHI, PSI = 34.2, 27.                   # where the tube stands on the horn's knob
SEAT, WALL = 2.1, .5                   # the stone's bed above the horn; the bezel's wall
# along its axis from the horn: height, outer radius of the turned tube under the bezel: about as high as it is wide
STALK = ((-2.0, 1.55), (-.1, 1.5), (1.2, 1.42), (1.5, 1.65), (1.75, 1.95), (2.0, 2.05), (2.2, 1.95))
LEAVE = 1.0                            # mm of metal kept under and round the tube's foot


class Cup(NamedTuple):
    metal: m3d.Manifold
    cut: m3d.Manifold
    keep: m3d.Manifold
    frame: np.ndarray


def frame(side: int, up: int):
    """(foot, axis) of one tube; side +1: the half towards +X; up +1: the upper horn."""
    foot = tube.skin(np.array([[PHI]]), np.array([[PSI]]), np.array([[1.5]]))[0, 0]
    t = np.radians(18.)                                      # it leans from the radius towards the ball, and half outwards
    axis = np.array([np.sin(t), -np.cos(t), .12])
    return foot * (side, 1, up), axis / np.linalg.norm(axis) * (side, 1, up)


def setting(up: int) -> Cup:
    """One tube with its bezel on the half towards +X: metal to add, the seat to cut, what the hollow must leave."""
    foot, axis = frame(1, up)
    at = seats.frame_at(foot + axis * SEAT, axis, (0, 0, 1))
    z, r = np.array(STALK).T
    k = np.linspace(0, len(z) - 1, 60)
    z, r = (np.interp(k, range(len(z)), v) for v in (z, r))
    outline = [[0, z[0]], *np.c_[r, z].tolist(), [0, z[-1]]]
    tube_ = m3d.Manifold.revolve(m3d.CrossSection([outline]), 120).scale([1.07, .95, 1]).translate([0, 0, -SEAT])
    rim = seats.stone_rim('cabochon', *STONE, at, (WALL, WALL))
    seat = seats.cabochon_seat(*STONE, at, hole_ratio=None, stone_type='ruby')
    keep = m3d.Manifold.sphere(1.5 + LEAVE, 64).translate((foot - axis * .6).tolist())
    join = lambda parts: m3d.Manifold.batch_boolean(list(parts), m3d.OpType.Add)
    return Cup(join([seats.place(tube_, at), *rim.bases]), join(seat.cutters), keep, at)
