"""The metal shapes of rehearsal_r6: flat plates with a raised edge, round bars, rings."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import seats

SEG = 72                # round parts: facets at most 5 degrees apart (the quality gate's bar)
FACET_MM = 0.06         # facets narrower than this may turn more: the bar reads only wider ones


def segments(radius: float) -> int:
    """Sides of a round part of this radius: no more faces than the bar asks, so that the sign-off fits in memory."""
    return int(min(SEG, max(48, 4 * np.ceil(2 * np.pi * radius / FACET_MM / 4))))
EDGE_MM = 0.45          # width of a plate's raised edge
EDGE_UP = 0.35          # and its height over the field


def section(points) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(points, float).tolist()], m3d.FillRule.Positive) \
        if _area(points) > 0 else m3d.CrossSection([np.asarray(points, float)[::-1].tolist()], m3d.FillRule.Positive)


def _area(points) -> float:
    x, y = np.asarray(points, float).T
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def slab(shape: m3d.CrossSection, low: float, high: float) -> m3d.Manifold:
    return m3d.Manifold.extrude(shape, high - low).translate([0, 0, low])


def edge(shape: m3d.CrossSection, width: float = EDGE_MM) -> m3d.CrossSection:
    return shape - shape.offset(-width, m3d.JoinType.Round, 2.0, SEG)


def ball(centre, radius: float, seg: int = 0) -> m3d.Manifold:
    return m3d.Manifold.sphere(radius, seg or segments(radius)).translate([float(v) for v in centre])


def bar(points, radius: float, seg: int = 0) -> list[m3d.Manifold]:
    """A round bar along a line of points."""
    return [m3d.Manifold.batch_hull([ball(a, radius, seg), ball(b, radius, seg)])
            for a, b in zip(points[:-1], points[1:])]


def ribbon(points, width: float, low: float, high: float) -> list[m3d.Manifold]:
    """A wall of `width` along a line on the face."""
    disc = m3d.CrossSection.circle(width / 2, segments(width / 2))
    return [slab(m3d.CrossSection.batch_hull([disc.translate([float(v) for v in a]),
                                              disc.translate([float(v) for v in b])]), low, high)
            for a, b in zip(points[:-1], points[1:])]


def smooth(points, per: int = 6) -> np.ndarray:
    """Catmull-Rom through the clicked points."""
    p = np.asarray(points, float)
    p = np.r_[p[:1], p, p[-1:]]
    t = np.linspace(0, 1, per, endpoint=False)[:, None]
    runs = [0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
            for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    return np.r_[np.vstack(runs), p[-2:-1]]


def smooth_closed(points, per: int = 5) -> np.ndarray:
    """A clicked outline as one curved line: soft flanks, the corners at the tips kept tight."""
    p = np.asarray(points, float)
    corner = 0.55                               # of a full Catmull-Rom: less bulge beside a sharp tip
    t = np.linspace(0, 1, per, endpoint=False)[:, None]
    runs = []
    for i in range(len(p)):
        a, b, c, d = (p[(i + k - 1) % len(p)] for k in range(4))
        m, n = corner * (c - a) / 2, corner * (d - b) / 2
        runs.append((2 * t ** 3 - 3 * t * t + 1) * b + (t ** 3 - 2 * t * t + t) * m
                    + (-2 * t ** 3 + 3 * t * t) * c + (t ** 3 - t * t) * n)
    return np.vstack(runs)


def ring(centre, radius: float, wire: float, normal: str, seg: int = SEG) -> list[m3d.Manifold]:
    """A closed ring of round wire whose axis is 'X' or 'Z'."""
    t = np.linspace(0, 2 * np.pi, seg + 1)
    c, s, o = radius * np.cos(t), radius * np.sin(t), np.zeros_like(t)
    local = np.c_[o, c, s] if normal == 'X' else np.c_[c, s, o]
    return bar(local + np.asarray(centre, float), wire / 2)


def joined(parts) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(parts), m3d.OpType.Add)


def trimesh_of(parts):
    return seats.manifold_to_trimesh(joined(parts))
