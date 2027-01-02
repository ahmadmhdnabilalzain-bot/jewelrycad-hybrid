"""A face of any gentle height over X and Y to lay wires, grain and patterns on: s = X, v = Y, h = mm out of the face."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from shapely.geometry import Point, Polygon

E = 1e-4        # mm, step of the slope


@dataclass(frozen=True)
class Face:
    """z = height(x, y). Unlike `trace.Lifted`, h stands on the face's own normal, so a gauge stays true on a slope."""
    height: object

    def normal(self, s, v) -> np.ndarray:
        s, v = np.broadcast_arrays(np.asarray(s, float), np.asarray(v, float))
        dx = (self.height(s + E, v) - self.height(s - E, v)) / (2 * E)
        dy = (self.height(s, v + E) - self.height(s, v - E)) / (2 * E)
        n = np.stack([-dx, -dy, np.ones_like(s)], -1)
        return n / np.linalg.norm(n, axis=-1, keepdims=True)

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        return np.stack([s, v, self.height(s, v)], -1) + h[..., None] * self.normal(s, v)

    def read(self, points) -> np.ndarray:
        """(s, v, h) of places near the face."""
        p = np.asarray(points, float)
        s, v = p[..., 0], p[..., 1]
        for _ in range(8):
            n = self.normal(s, v)
            h = ((p - np.stack([s, v, self.height(s, v)], -1)) * n).sum(-1)
            s, v = p[..., 0] - h * n[..., 0], p[..., 1] - h * n[..., 1]
        return np.stack([s, v, h], -1)


def _rolled(line: np.ndarray, radius: float, keep, reach) -> np.ndarray:
    """A closed flat line with a circle of `radius` rolled round inside and outside it: exact, and it cannot drift."""
    shape = Polygon(line)
    box = np.asarray(shape.convex_hull.minimum_rotated_rectangle.exterior.coords)
    if np.linalg.norm(np.diff(box[:3], axis=0), axis=1).min() < 2 * radius:
        raise ValueError(f'too narrow for a bend of {radius:g} mm: a thinner rope, or a wider shape')
    out = shape.buffer(-radius, 256).buffer(radius, 256).buffer(radius, 256).buffer(-radius, 256)
    pointed = out.is_empty or out.geom_type != 'Polygon'   # too sharp to hold the circle: its hull, with round ends
    if pointed:
        out = shape.convex_hull
    for point in reach:                 # an end the circle stops short of: a round end of that radius out to it
        point = np.asarray(point, float)[:2]
        way = point - np.asarray(shape.centroid.coords[0])
        end = Point(point - radius * way / np.linalg.norm(way)).buffer(radius, 256)
        near = out.intersection(Point(point).buffer(4 * radius))
        out = out.union(end.union(near).convex_hull)
    if pointed:
        out = out.buffer(-radius / 2, 256).buffer(radius / 2, 256)
    for point in keep:                  # the traced shape there, as far as the loop begins
        point = Point(np.asarray(point, float)[:2])
        out = out.union(shape.intersection(point.buffer(point.distance(out) + radius)))
    if out.geom_type != 'Polygon' or out.is_empty:
        raise ValueError(f'a bend of {radius:g} mm breaks this shape apart: a thinner rope, or a simpler outline')
    return np.array(out.exterior.coords)[:-1]


def rounded(points, radius: float, *, closed: bool = False, keep=(), reach=(),
            step: float = 0.05) -> np.ndarray:
    """The line, `step` mm between its points, with no bend tighter than `radius`: only the bends move. Places near the
    points of `keep` (where something is joined on) stay;
    a closed flat line still runs out to each point of `reach`, round. A closed line comes back without its first point repeated,
    and a flat one must be 2 * radius wide or more."""
    p = np.asarray(points, float)
    if closed and np.linalg.norm(p[0] - p[-1]) < 1e-9:
        p = p[:-1]

    def even(q):
        q = np.vstack([q, q[:1]]) if closed else q
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        at = np.linspace(0, s[-1], int(np.ceil(s[-1] / step)) + 1)
        out = np.stack([np.interp(at, s, q[:, k]) for k in range(q.shape[1])], 1)
        return out[:-1] if closed else out

    if closed and (p.shape[1] == 2 or np.ptp(p[:, 2]) < 1e-9):
        flat = _rolled(p[:, :2], radius, keep, reach)
        return even(np.hstack([flat, np.broadcast_to(p[0, 2:], (len(flat), p.shape[1] - 2))]))
    p = even(p)
    reach = int(radius / step / 2) + 1
    for _ in range(400):
        held = np.zeros(len(p), bool)
        for point in keep:
            held |= np.linalg.norm(p - np.asarray(point, float), axis=1) < radius
        if not closed:
            held[[0, -1]] = True
        d0, d1 = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
        size = np.maximum(np.linalg.norm(d0, axis=1) * np.linalg.norm(d1, axis=1), 1e-12)
        turn = np.arccos(np.clip((d0 * d1).sum(1) / size, -1, 1))
        bad = (turn > step / radius) & ~held
        if not bad.any():
            return p
        near = bad.copy()
        for k in range(1, reach):
            near |= np.roll(bad, k) | np.roll(bad, -k)
        near &= ~held
        for _ in range(50):
            p[near] = .5 * p[near] + .25 * (np.roll(p, 1, 0) + np.roll(p, -1, 0))[near]
        p = even(p)
    raise ValueError(f'the line cannot be rounded to a radius of {radius:g} mm: it is too small or too crooked for it')
