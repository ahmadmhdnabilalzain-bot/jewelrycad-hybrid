"""Coiled bands (serpent, spiral and bypass rings): a chart that runs round the finger and drifts along it, and solids
lofted on it.

    coil = Coil(bore_mm=18.0, pitch=8.0, slant=0.5)
    tile = coil.loft(thetas, lambda a: [(-w(a)/2, 0.6), (w(a)/2, 0.6), (w(a)/2, top(a)), (-w(a)/2, top(a))])

A point of the chart is (theta, t, h): theta in degrees round the finger (0 = +Z, + towards +X), t mm along the finger
from the coil's middle line, h mm above the finger hole. The middle line falls `pitch` mm along -Y per turn, so theta
keeps counting past 360. Every part of a coiled piece (tiles, slots, rails, seats, beads) is placed on this one chart,
so they meet by construction and no joint is left to a boolean to find. `slant` (degrees per mm of t) leans the lines
of constant theta, as the ends of overlapping scales do.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import seats


@dataclass(frozen=True)
class Coil:
    bore_mm: float
    pitch: float
    y0: float = 0.0
    slant: float = 0.0

    def place(self, theta, t, h) -> np.ndarray:
        theta, t, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (theta, t, h)))
        a = np.radians(theta + self.slant * t)
        r = self.bore_mm / 2 + h
        return np.stack([r * np.sin(a), self.y0 - self.pitch * theta / 360 + t, r * np.cos(a)], -1)

    def arc(self, theta_a: float, theta_b: float, h: float) -> float:
        """Length in mm along the middle line at height h."""
        r = self.bore_mm / 2 + h
        return float(np.hypot(r * np.radians(theta_b - theta_a), self.pitch * (theta_b - theta_a) / 360))

    def frame(self, theta: float, t: float, height) -> np.ndarray:
        """4x4 frame on the surface h = height(theta): z out of the surface, x along the coil."""
        d, e = 0.5, 0.05
        p = self.place(theta, t, height(theta))
        u = self.place(theta + d, t, height(theta + d)) - self.place(theta - d, t, height(theta - d))
        v = self.place(theta, t + e, height(theta)) - self.place(theta, t - e, height(theta))
        n = np.cross(u, v)
        if n @ (p - [0, p[1], 0]) < 0:
            n = -n
        return seats.frame_at(p, n, u)

    def loft(self, thetas, section) -> m3d.Manifold:
        """The solid swept by a convex section along the coil. section(theta): (t, h) corners, the same number at every
        theta."""
        rings = []
        for a in thetas:
            s = np.asarray(section(a), float)
            rings.append(self.place(a, s[:, 0], s[:, 1]))
        return loft(rings)


    def window(self, theta_a: float, theta_b: float, reach: float, floor: float, ceiling, step: float = 1.0) -> m3d.Manifold:
        """The cutter of an opening through both side walls: from `floor` up to ceiling(theta), t within +-reach. Swept
        along the coil, so the floor stays `floor` mm thick from end to end (a straight cutter's floor is a chord and
        dips into the band under it). The corners at the two ends are rounded by half the height there."""
        run = self.arc(0, 1, floor)

        def section(a):
            top = ceiling(a)
            r = (top - floor) / 2
            d = min(a - theta_a, theta_b - a) * run                     # mm from the nearer end
            cut = r - np.sqrt(max(r * r - (r - min(d, r)) ** 2, 0.0))   # how much each corner is rounded away
            cut = min(cut, 0.9 * r)
            return [(-reach, floor + cut), (reach, floor + cut), (reach, top - cut), (-reach, top - cut)]

        n = max(4, int((theta_b - theta_a) / step) + 1)
        u = (1 - np.cos(np.linspace(0, np.pi, n))) / 2                   # closer at the ends, where the corners turn
        return self.loft(theta_a + (theta_b - theta_a) * u, section)


def loft(rings) -> m3d.Manifold:
    """A closed solid through rings of corresponding points (each ring convex, so that its ends close with a fan)."""
    rings = np.asarray(rings, float)
    n, m = rings.shape[:2]
    if n < 2 or m < 3:
        raise ValueError(f'loft: {n} rings of {m} points; at least 2 rings of 3 points')
    i = (np.arange(n - 1)[:, None] * m + np.arange(m)).ravel()
    j = (np.arange(n - 1)[:, None] * m + (np.arange(m) + 1) % m).ravel()
    faces = [np.stack([i, j, j + m], 1), np.stack([i, j + m, i + m], 1)]
    k = np.arange(1, m - 1)
    faces.append(np.stack([np.zeros_like(k), k + 1, k], 1))
    faces.append((n - 1) * m + np.stack([np.zeros_like(k), k, k + 1], 1))
    v, f = rings.reshape(-1, 3), np.vstack(faces)
    t = v[f]
    if np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() < 0:
        f = f[:, ::-1]
    man = m3d.Manifold(m3d.Mesh64(v, f.astype(np.uint64)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f'loft: not a solid ({man.status()})')
    return man

