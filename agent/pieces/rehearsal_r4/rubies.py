"""The short collared tubes with the rubies, one on each horn of the two front heads: read on views 0, 2 and 3."""
from __future__ import annotations

import numpy as np

import tube

STONE = (3.3, 2.8)                     # an oval cabochon, mm
PHI, PSI = 34.2, 27.                   # where the tube stands on the horn's knob
# along its axis from the horn: height, outer radius of the turned collar: a short tall tube, about as high as it is wide
COLLAR = ((-1.8, 1.5), (-.1, 1.45), (1.75, 1.4), (1.95, 1.7), (2.3, 1.92), (2.9, 1.9), (3.2, 1.78), (3.4, 1.7))


def frame(side: int, up: int):
    """(foot, axis) of one tube; side +1: the half towards +X; up +1: the upper horn."""
    foot = tube.skin(np.array([[PHI]]), np.array([[PSI]]), np.array([[1.5]]))[0, 0]
    t = np.radians(18.)                                      # it leans from the radius towards the ball, and half outwards
    axis = np.array([np.sin(t), -np.cos(t), .12])
    return foot * (side, 1, up), axis / np.linalg.norm(axis) * (side, 1, up)
