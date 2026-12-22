"""Flat bands and ribbons from their two EDGES: the outline traced on the chart, given an even thickness outwards.

    head = Plates(Finger(9.66), [Plate('arm', outline, inner=-1.0, thickness=1.0, sharp=(7,))])
    metal = wires.solid(chart, curves, base=head, ...)

A wire is traced by its middle line and has rounded ends; a split, pointed or swelling band is not: its outline is what
the photo shows. The outline is a closed loop of (s, v) points, smooth between its `sharp` corners. On a `Finger` chart
it may run past the back of the ring (s beyond half a turn): it is read round.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import numpy as np

SAMPLE_MM = 0.01            # spacing of the outline's samples: the distance error is half of this at most
FAR = 9.0                   # "no metal here", mm


@dataclass(frozen=True)
class Plate:
    """outline: (s, v) round the plate, not repeating the first; inner: height of the inner face above the chart;
    edge: radius of the rounding of both faces' edges; sharp: indices of outline points that stay corners."""
    name: str
    outline: object
    inner: float
    thickness: float
    edge: float = 0.2
    sharp: tuple = ()

    def polygon(self) -> np.ndarray:
        """The outline as a dense closed polyline: a smooth curve through the points of each run between corners."""
        from scipy.interpolate import CubicSpline
        p = np.asarray(self.outline, float)
        if len(p) < 3 or p.shape[1] != 2:
            raise ValueError(f'plate {self.name}: at least three (s, v) points')
        if not 0 <= 2 * self.edge <= self.thickness:
            raise ValueError(f'plate {self.name}: edge radius {self.edge} does not fit a {self.thickness} mm plate')
        corners = sorted(self.sharp)
        start = corners[0] if corners else 0
        p = np.roll(p, -start, 0)
        cuts = [c - start for c in corners] + [len(p)] if corners else [0, len(p)]
        closed = np.vstack([p, p[:1]])
        out = []
        for a, b in pairwise(cuts):
            run = closed[a:b + 1]
            u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))]
            t = np.linspace(0, u[-1], max(int(u[-1] / SAMPLE_MM), 2), endpoint=False)
            if len(run) < 3:
                out.append(np.stack([np.interp(t, u, run[:, k]) for k in range(2)], 1))
            else:
                out.append(CubicSpline(u, run, bc_type='natural' if corners else 'periodic')(t))
        return np.vstack(out)


@dataclass(frozen=True)
class Plates:
    """Plates on one chart, joined with fillets; usable as the `base` of wires.solid."""
    chart: object
    plates: list
    fillet: float = 0.12

    @property
    def bounds(self) -> np.ndarray:
        pts = []
        for q in self.plates:
            poly = q.polygon()
            pts += [self.chart.place(poly[:, 0], poly[:, 1], h) for h in (q.inner, q.inner + q.thickness)]
        pts = np.vstack(pts)
        return np.stack([pts.min(0) - 0.1, pts.max(0) + 0.1])

    def distance(self, p: np.ndarray) -> np.ndarray:
        from scipy.spatial import cKDTree
        from skimage.measure import points_in_poly

        from .wires import blend
        q = self.chart.read(p).reshape(-1, 3)
        period = 2 * np.pi * self.chart.r if hasattr(self.chart, 'r') else None
        total = np.full(len(q), FAR)
        for plate in self.plates:
            poly = plate.polygon()
            half = plate.thickness / 2
            dh = np.abs(q[:, 2] - plate.inner - half)
            lo, hi = poly.min(0) - 1.0, poly.max(0) + 1.0
            tree = cKDTree(poly)
            flat = np.full(len(q), FAR)
            for turn in (-1, 0, 1) if period else (0,):
                uv = q[:, :2] + [turn * period if period else 0, 0]
                near = (dh < half + 1.0) & ((uv >= lo) & (uv <= hi)).all(1)
                if not near.any():
                    continue
                d = tree.query(uv[near])[0]
                d[points_in_poly(uv[near], poly)] *= -1
                flat[near] = np.minimum(flat[near], d)
            a, b = flat + plate.edge, dh - (half - plate.edge)
            one = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - plate.edge
            total = blend(total, one, self.fillet)
        return total.reshape(p.shape[:-1])
