"""A face of any gentle height over X and Y to lay wires, grain and patterns on: s = X, v = Y, h = mm out of the face."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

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
