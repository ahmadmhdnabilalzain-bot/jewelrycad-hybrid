"""A smooth closed form through measured points (from agent/pieces/panther/build.py): the soft masses of a face, which
planes cannot give."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np


def _bend(d: np.ndarray) -> np.ndarray:
    return d ** 3


@dataclass(frozen=True)
class Skin:
    """A smooth closed form through points: its radius round `centre` is the smoothest function of the direction that has the
    given value at each of them (a cubic radial spline)."""
    centre: tuple
    points: object

    @cached_property
    def _spline(self) -> tuple:
        v = np.asarray(self.points, float) - self.centre
        r = np.linalg.norm(v, axis=1)
        u, n = v / r[:, None], len(v)
        a = np.zeros((n + 4, n + 4))
        a[:n, :n] = _bend(np.linalg.norm(u[:, None] - u[None], axis=2))
        a[:n, n:] = np.c_[np.ones(n), u]
        a[n:, :n] = a[:n, n:].T
        return u, np.linalg.solve(a, np.r_[r, np.zeros(4)]), (r.min() * .8, r.max() * 1.05)

    @property
    def box(self) -> np.ndarray:
        r = self._spline[2][1]
        return np.asarray(self.centre, float) + [[-r] * 3, [r] * 3]

    def on(self, points) -> np.ndarray:
        """Points moved along their radius on to the skin."""
        v = np.asarray(points, float) - self.centre
        at, w, _ = self._spline
        u = v / np.linalg.norm(v, axis=1, keepdims=True)
        return self.centre + u * (_bend(np.linalg.norm(u[:, None] - at[None], axis=2)) @ w[:-4] + w[-4] + u @ w[-3:])[:, None]

    def distance(self, p: np.ndarray) -> np.ndarray:
        at, w, (low, high) = self._spline
        v = p - np.asarray(self.centre, float)
        r = np.maximum(np.linalg.norm(v, axis=1), 1e-6)
        u = v / r[:, None]
        gap = u[:, None] - at[None]
        d = np.linalg.norm(gap, axis=2)
        size = np.clip(_bend(d) @ w[:-4] + w[-4] + u @ w[-3:], low, high)
        slope = np.einsum('ij,ijk,j->ik', 3 * d, gap, w[:-4]) + w[-3:]
        slope -= (slope * u).sum(1, keepdims=True) * u
        return (r - size) / np.sqrt(1 + (slope ** 2).sum(1) / size ** 2)
