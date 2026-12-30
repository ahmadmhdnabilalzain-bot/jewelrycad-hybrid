"""The shapes a hand build needs again and again, in one place. Look here before writing one.

    loft(rings)                       a closed solid through rings of corresponding points (bench.coil)
    sweep(points, d, closed=False)    a smooth round wire along a path (cad.pendants)
    spline(points, step, closed)      a smooth line through points, to sweep along (below)
    ring_solid(inner_d, wire, axis)   a round-wire ring, a jump ring (joints.rings)
    bar / ball / ring                 round bars through points, balls and rings of bars (below)
    only_body(solid, name)            keep the one casting, raise on loose metal (below)
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline

from bench.coil import loft
# under the smallest thing anyone sets (a 0.3 mm bead holds 0.014 mm3): a boolean's sliver, not metal somebody drew
from cad.pendants import sweep
from cad.plan import LEAST_BEAD_MM3 as CRUMB_MM3
from joints.rings import ring_solid

SEG = 72                # round parts: facets at most 5 degrees apart (the quality gate's bar)
FACET_MM = 0.06         # facets narrower than this may turn more: the bar reads only wider ones


def segments(radius: float) -> int:
    """Sides of a round part of this radius: no more faces than the gate asks, so that the sign-off fits in memory."""
    return int(min(SEG, max(48, 4 * np.ceil(2 * np.pi * radius / FACET_MM / 4))))


def ball(centre, radius: float, seg: int = 0) -> m3d.Manifold:
    return m3d.Manifold.sphere(radius, seg or segments(radius)).translate([float(v) for v in centre])


def bar(points, radius: float, seg: int = 0) -> list[m3d.Manifold]:
    """A round bar through the points, sharp at each: one hull of two balls a span (join them with `joined`)."""
    return [m3d.Manifold.batch_hull([ball(a, radius, seg), ball(b, radius, seg)])
            for a, b in zip(points[:-1], points[1:])]


def ring(centre, radius: float, wire: float, normal: str, seg: int = SEG) -> list[m3d.Manifold]:
    """A closed ring of round wire whose axis is 'X' or 'Z', as bars."""
    t = np.linspace(0, 2 * np.pi, seg + 1)
    c, s, o = radius * np.cos(t), radius * np.sin(t), np.zeros_like(t)
    local = np.c_[o, c, s] if normal == 'X' else np.c_[c, s, o]
    return bar(local + np.asarray(centre, float), wire / 2)


def spline(points: np.ndarray, step: float, closed: bool = False) -> np.ndarray:
    """A smooth line through the points, resampled every `step` mm."""
    p = np.vstack([points, points[:1]]) if closed else np.asarray(points, float)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]
    fine = CubicSpline(u, p, bc_type='periodic' if closed else 'natural')(np.linspace(0, u[-1], 40 * len(p)))
    return resampled(fine, step)[:-1 if closed else None]


def resampled(line: np.ndarray, step: float) -> np.ndarray:
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.linspace(0, s[-1], max(4, int(np.ceil(s[-1] / step)) + 1))
    return np.stack([np.interp(at, s, line[:, k]) for k in range(line.shape[1])], 1)


def joined(parts) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(parts), m3d.OpType.Add)


def only_body(solid: m3d.Manifold, name: str) -> m3d.Manifold:
    """The one casting of `solid`, without the slivers a boolean leaves. Anything bigger beside it, or a sealed hollow,
    is raised and never thrown away: a wire or claw that misses its joint must not vanish from the delivered file."""
    parts = sorted(solid.decompose(), key=lambda m: -m.volume())
    if not parts or parts[0].volume() <= CRUMB_MM3:
        raise ValueError(f'{name}: no metal')
    real = [p for p in parts[1:] if abs(p.volume()) >= CRUMB_MM3]
    if real:
        say = '; '.join(f'{"sealed hollow" if p.volume() < 0 else "loose part"} of {abs(p.volume()):.3f} mm3 at '
                        f'{[round(v, 1) for v in p.bounding_box()[:3]]}' for p in real[:5])
        raise ValueError(f'{name}: {say}')
    return parts[0]
