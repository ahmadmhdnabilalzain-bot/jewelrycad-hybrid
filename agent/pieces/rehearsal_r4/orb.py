"""A chased ball or dome: an ellipsoid with relief drawn on the sheet that unrolls from its front pole."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter

import relief as R
from mesh import capped


SMOOTH_MM = .4


def orb(centre, axis, up, half, strokes, name: str, cell_mm: float = .15, grow: float = 0.0,
        widen_mm: float = 0.0, smooth_mm: float = SMOOTH_MM) -> m3d.Manifold:
    """half = (across, up, along axis) half sizes. strokes: on (x, y) = arc from the pole x (cos, sin of the azimuth)."""
    w = np.asarray(axis, float) / np.linalg.norm(axis)
    v = np.asarray(up, float) - w * np.dot(up, w)
    v /= np.linalg.norm(v)
    u = np.cross(v, w)
    size = float(np.mean(half))
    n, m = int(np.pi * size / cell_mm), int(2 * np.pi * size / cell_mm)
    theta = np.linspace(.004, np.pi - .004, n)
    beta = np.linspace(0, 2 * np.pi, m, endpoint=False)
    t, b = np.meshgrid(theta, beta, indexing='ij')
    h = gaussian_filter(R.apply(size * t * np.cos(b), size * t * np.sin(b), strokes), smooth_mm / cell_mm, mode=('nearest', 'wrap'))
    if widen_mm:                        # an envelope round the relief, for clearances
        h = maximum_filter(h, size=int(2 * widen_mm / cell_mm) + 1, mode=('nearest', 'wrap'))
    local = np.stack([np.sin(t) * np.cos(b), np.sin(t) * np.sin(b), np.cos(t)], -1)
    radius = 1 / np.linalg.norm(local / np.asarray(half, float), axis=-1) + h + grow
    points = np.asarray(centre, float) + (local * radius[..., None]) @ np.stack([u, v, w])
    return capped(points, name)
