"""Raised and sunk strokes on a sheet of points measured in mm. The one place the ornament's profiles are defined."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from mesh import spline

PROFILE = .8                  # exponent of the half-round: below 1 the flanks stand steeper than a parabola
SAMPLE_MM = .08


@dataclass(frozen=True)
class Stroke:
    """points[k, 2]: (x, y) mm on the sheet; width, height: one value or a run of values along the line.
    sink: cut into what is there instead of raising."""
    points: np.ndarray
    width: tuple
    height: tuple
    sink: bool = False


def line(control, width, height, sink=False) -> Stroke:
    p = np.asarray(control, float)
    if len(p) == 1:
        return Stroke(p, (float(width),), (float(height),), sink)
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    return Stroke(spline(p, max(int(length / SAMPLE_MM) + 2, 8)), tuple(np.atleast_1d(width)),
                  tuple(np.atleast_1d(height)), sink)


def dot(at, width, height, sink=False) -> Stroke:
    return line([at], width, height, sink)


def spiral(centre, r0, r1, turns, start_deg, handed=1, n=60) -> np.ndarray:
    k = np.linspace(0, 1, n)
    r = r0 + (r1 - r0) * k
    a = np.radians(start_deg) + handed * 2 * np.pi * turns * k
    return np.asarray(centre, float) + np.c_[r * np.cos(a), r * np.sin(a)]


def _run(values, n):
    return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(values)), values)


def apply(x: np.ndarray, y: np.ndarray, strokes, base: np.ndarray | None = None) -> np.ndarray:
    """Heights at the sheet points (x, y): raised strokes take the highest, sunk strokes are cut afterwards."""
    h = np.zeros(x.shape) if base is None else np.array(base, float)
    pts = np.c_[x.ravel(), y.ravel()]
    tree = cKDTree(pts)
    flat = h.ravel()
    for stroke in sorted(strokes, key=lambda s: s.sink):
        n = len(stroke.points)
        w, v = _run(stroke.width, n) / 2, _run(stroke.height, n)
        middle = (stroke.points.min(0) + stroke.points.max(0)) / 2
        reach = np.linalg.norm(stroke.points - middle, axis=1).max() + w.max()
        near = np.asarray(tree.query_ball_point(middle, reach), int)
        if not len(near):
            continue
        d, i = cKDTree(stroke.points).query(pts[near], workers=-1)
        r = d / w[i]
        lift = v[i] * np.clip(1 - r * r, 0, None) ** PROFILE
        if stroke.sink:
            flat[near] -= lift
        else:
            flat[near] = np.maximum(flat[near], lift)
    return flat.reshape(x.shape)
