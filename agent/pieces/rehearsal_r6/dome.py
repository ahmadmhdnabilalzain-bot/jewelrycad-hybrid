"""The relief of rehearsal_r6: the plume is domed, so the middle stands high and the leaf tips fall back.

One height over the face, added to z: walls keep their thickness along the view, and the photo's outline is unchanged.
"""
from __future__ import annotations

from dataclasses import replace

import manifold3d as m3d
import numpy as np

import trace as read

HIGH_MM = 3.2
MIDDLE_Y = 1.0
REACH = (17.0, 23.0)            # half axes of the domed area, mm
MESH_MM = 0.8                   # edges no longer than this follow the dome


CURL_MM = 1.3                   # a leaf's tip turns up this far
CURL_REACH = 1.7                # over about this much of the leaf


def height(x, y):
    q = (np.asarray(x, float) / REACH[0]) ** 2 + ((np.asarray(y, float) - MIDDLE_Y) / REACH[1]) ** 2
    z = HIGH_MM * np.maximum(0.0, 1.0 - q) ** 1.5
    for tx, ty in np.vstack([read.mm(crop, [(px, py)]) for crop, px, py in read.TIPS]):
        z = z + CURL_MM * np.exp(-((np.asarray(x, float) - tx) ** 2 + (np.asarray(y, float) - ty) ** 2) / CURL_REACH ** 2)
    return z


def solid(body: m3d.Manifold) -> m3d.Manifold:
    def lift(v):
        out = np.array(v, float)
        out[:, 2] += height(out[:, 0], out[:, 1])
        return out
    return body.refine_to_length(MESH_MM).warp_batch(lift)


def stone(s):
    x, y, z = s.position
    e = 0.05
    n = np.array([-(height(x + e, y) - height(x - e, y)) / (2 * e), -(height(x, y + e) - height(x, y - e)) / (2 * e), 1.0])
    n /= np.linalg.norm(n)
    axis = None
    if s.x_axis is not None:
        a = np.array(s.x_axis, float) - n * float(np.dot(s.x_axis, n))
        axis = tuple(a / np.linalg.norm(a))
    return replace(s, position=(x, y, z + float(height(x, y))), direction=tuple(n), x_axis=axis)
