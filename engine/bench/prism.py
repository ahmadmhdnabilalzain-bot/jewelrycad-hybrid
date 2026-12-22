"""A flat sheet as a form for bench.forms: any closed outline, any openings, between two heights, edges rounded.

    plate = Prism(hexagon, 10.6, 12.6, holes=(opening,), round=.15)
    metal = forms.solid([Stroke(plate), ...])

Outlines are (x, y) mm, closed (the last point is not repeated) and may be hollow-sided. The distance in the plane is
worked out once on a fine grid and read off it, so a traced outline of hundreds of points costs no more than a square.
For wires use bench.forms.Limb or bench.wires; for a honeycomb sheet bench.pierced.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from matplotlib.path import Path as Outline
from scipy.ndimage import distance_transform_edt, map_coordinates

GRID_MM = 0.04
PAD_MM = 2.0          # past the outline, so that a fillet round the sheet still reads a true distance


@dataclass(frozen=True)
class Prism:
    """outline: the outer edge; holes: openings cut through; z0, z1: under and top face; round: radius of their edges."""
    outline: object
    z0: float
    z1: float
    holes: tuple = ()
    round: float = 0.15

    def __post_init__(self):
        if len(np.asarray(self.outline)) < 3:
            raise ValueError(f'a prism needs an outline of 3 points or more, got {len(np.asarray(self.outline))}')
        if self.z1 - self.z0 < 2 * self.round:
            raise ValueError(f'a sheet {self.z1 - self.z0:.2f} mm thick cannot have edges of {self.round} mm radius')

    @cached_property
    def _plan(self) -> tuple[np.ndarray, np.ndarray]:
        o = np.asarray(self.outline, float)
        lo, hi = o.min(0) - PAD_MM, o.max(0) + PAD_MM
        n = np.ceil((hi - lo) / GRID_MM).astype(int) + 1
        x, y = (lo[k] + np.arange(n[k]) * GRID_MM for k in (0, 1))
        p = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
        inside = Outline(o).contains_points(p)
        for hole in self.holes:
            inside &= ~Outline(np.asarray(hole, float)).contains_points(p)
        inside = inside.reshape(n)
        if not inside.any():
            raise ValueError('the holes leave nothing of the sheet')
        half = 0.5
        d = np.where(inside, -(distance_transform_edt(inside) - half), distance_transform_edt(~inside) - half) * GRID_MM
        return lo, d.astype(np.float32)

    @cached_property
    def box(self) -> np.ndarray:
        o = np.asarray(self.outline, float)
        return np.array([[*o.min(0), self.z0], [*o.max(0), self.z1]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        lo, d = self._plan
        flat = map_coordinates(d, ((p[:, :2] - lo) / GRID_MM).T, order=1, mode='nearest')
        r = self.round
        a = flat + r
        b = np.abs(p[:, 2] - (self.z0 + self.z1) / 2) - (self.z1 - self.z0) / 2 + r
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r
