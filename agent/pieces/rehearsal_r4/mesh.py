"""Closed solids from grids of points. Every solid of this piece is made here."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np


def _manifold(v: np.ndarray, f: np.ndarray, name: str) -> m3d.Manifold:
    solid = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f, np.uint32)))
    if solid.status() != m3d.Error.NoError or solid.is_empty():
        raise ValueError(f'{name}: not a closed solid ({solid.status()})')
    return solid if solid.volume() > 0 else _manifold(v, f[:, ::-1], name)


def _quads(n: int, m: int, wrap_u: bool) -> np.ndarray:
    i = np.arange(n if wrap_u else n - 1)[:, None]
    j = np.arange(m)[None, :]
    a, b = (i % n) * m + j, ((i + 1) % n) * m + j
    c, d = ((i + 1) % n) * m + (j + 1) % m, (i % n) * m + (j + 1) % m
    return np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])


def torus(points: np.ndarray, name: str) -> m3d.Manifold:
    """points[n, m, 3], closed both ways."""
    n, m, _ = points.shape
    return _manifold(points.reshape(-1, 3), _quads(n, m, True), name)


def capped(points: np.ndarray, name: str) -> m3d.Manifold:
    """points[n, m, 3], closed round m, open along n: each end is fanned to its middle."""
    n, m, _ = points.shape
    v = np.concatenate([points.reshape(-1, 3), points[0].mean(0)[None], points[-1].mean(0)[None]])
    j, k = np.arange(m), (np.arange(m) + 1) % m
    first = np.stack([np.full(m, n * m), j, k], -1)
    last = np.stack([np.full(m, n * m + 1), (n - 1) * m + k, (n - 1) * m + j], -1)
    return _manifold(v, np.concatenate([_quads(n, m, False), first, last]), name)


def spline(control, count: int) -> np.ndarray:
    """Catmull-Rom through the control points (any dimension), `count` samples evenly in parameter."""
    p = np.asarray(control, float)
    p = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    t = np.linspace(0, len(p) - 3, count)
    i = np.minimum(t.astype(int), len(p) - 4)
    s = (t - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3)


FACET_MM = .08                     # round a tube and along it: under the printer's 0.1 mm edge, ridges included


def tube(control, radii, name: str, ridges: int = 0, ridge_mm: float = 0.0) -> m3d.Manifold:
    """A tapering round bar along a spline with domed ends; `ridges` low ribs run along it (chased hair)."""
    length = float(np.linalg.norm(np.diff(np.asarray(control, float), axis=0), axis=1).sum())
    steps = int(length / FACET_MM) + 2
    around = int(2 * np.pi * (max(radii) + ridge_mm) * 1.1 / FACET_MM)      # 1.1: the ridges' slopes are longer
    path = spline(control, steps)
    r = np.interp(np.linspace(0, 1, steps), np.linspace(0, 1, len(radii)), radii)
    tan = np.gradient(path, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    side = np.cross(tan[0], [0, 0, 1.0])
    if np.linalg.norm(side) < .2:
        side = np.cross(tan[0], [0, 1.0, 0])
    sides = []
    for t in tan:
        side = side - t * (side @ t)
        side = side / np.linalg.norm(side)
        sides.append(side)
    sides = np.array(sides)
    other = np.cross(tan, sides)
    domes = int(np.radians(82) * max(r[0], r[-1]) / FACET_MM) + 2
    cap = np.radians(np.linspace(8, 90, domes))[::-1]
    centres = np.concatenate([path[0] - tan[0] * r[0] * np.sin(cap)[:, None], path,
                              path[-1] + tan[-1] * r[-1] * np.sin(cap[::-1])[:, None]])
    rad = np.concatenate([r[0] * np.cos(cap), r, r[-1] * np.cos(cap[::-1])])
    s = np.concatenate([np.repeat(sides[:1], domes, 0), sides, np.repeat(sides[-1:], domes, 0)])
    o = np.concatenate([np.repeat(other[:1], domes, 0), other, np.repeat(other[-1:], domes, 0)])
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)
    rr = rad[:, None] * np.ones(around)
    if ridges:
        rr = rr + ridge_mm * np.cos(ridges * a) * (rad / rad.max())[:, None]
    pts = centres[:, None] + rr[..., None] * (np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * o[:, None])
    return capped(pts, name)


def union(solids) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(solids), m3d.OpType.Add)
