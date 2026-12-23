"""An openwork ring shank: two rails round the finger, a lattice between them flush with the outside, and a solid plate
at the back where the ring is sized.

    metal = lattice(bore=17.3, width=7.0, cell=2.0, pattern='diamond')     # width, cell and pattern read off the photo

It goes once round the finger; a head is fused on top of it.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import repair
import trimesh

from .. import patterns, wires
from ..trace import Finger

BORE = (14.0, 23.0)       # mm
WIDTH = (4.0, 14.0)       # mm over both rails
THICKNESS = (1.0, 2.2)    # mm, radial: the rails and the plate
RAIL = (0.8, 1.6)         # mm, along the finger
WINDOW_FROM = 1.5         # mm between the rails, or there is nothing to look through
PLATE_FROM = 6.0          # mm of arc: one ring size up or down is about 1 mm
SHOULDER = 2.5            # mm the plate runs out along the rails, to nothing in the middle


@dataclass(frozen=True)
class _SizingPlate:
    """A base of `wires.solid`: the solid arc at the back, `arc` mm long in the middle of the width and SHOULDER mm
    further at each side, where it runs into the rails. corner: its rounded edges, the rails' own round."""
    r: float
    width: float
    thickness: float
    arc: float
    corner: float

    @property
    def bounds(self) -> np.ndarray:
        out = self.r + self.thickness / 2 + 0.2
        return np.array([[-out, -self.width / 2 - 0.2, -out], [out, self.width / 2 + 0.2, 0.2]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        side = np.clip(2 * np.abs(p[..., 1]) / self.width, 0, 1)
        beyond = [np.abs(np.arctan2(p[..., 0], -p[..., 2])) * self.r - self.arc / 2 - SHOULDER * side ** 2,
                  np.abs(p[..., 1]) - self.width / 2,
                  np.abs(np.hypot(p[..., 0], p[..., 2]) - self.r) - self.thickness / 2]
        q = np.stack(beyond, -1) + self.corner
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - self.corner


def lattice(bore: float, width: float, *, thickness: float = 1.3, rail: float = 0.9, cell: float = 2.0,
            pattern: str = 'diamond', wire: float = 0.3, plate: float = 10.0, step: float = 0.05) -> trimesh.Trimesh:
    """bore: finger diameter; width: along the finger; cell, pattern, wire: the fill; plate: mm of arc left solid."""
    for name, value, (low, high) in (('bore', bore, BORE), ('width', width, WIDTH),
                                     ('thickness', thickness, THICKNESS), ('rail', rail, RAIL)):
        if not low <= value <= high:
            raise ValueError(f'a {name} of {value:g} mm: {low:g} to {high:g} mm are built')
    if width - 2 * rail < WINDOW_FROM:
        raise ValueError(f'{width - 2 * rail:.1f} mm between the rails: at least {WINDOW_FROM:g} mm, or widen the shank')
    chart = Finger(bore / 2 + thickness / 2)
    half = np.pi * chart.r                                      # the arc from the head to the back
    if not PLATE_FROM <= plate <= half:
        raise ValueError(f'a sizing plate of {plate:g} mm: {PLATE_FROM:g} mm up to half the ring ({half:.0f} mm)')
    v = np.linspace(-width / 2, width / 2, 33)
    end = half - plate / 2 - SHOULDER * (2 * v / width) ** 2 + rail / 4    # a rail of its own along the plate's edge
    panel = patterns.Panel('shank', chart, [*zip(end, v), *zip(-end[::-1], v[::-1])], frame=rail)
    fill = [replace(w, lift=(thickness - wire) / 2) for w in patterns.lattice(panel, cell, pattern, wire, height=wire)]
    metal = wires.solid(chart, [*panel.frame_wires(thickness), *fill],
                        base=_SizingPlate(chart.r, width, thickness, plate, 0.45 * min(rail, thickness)), step=step)
    metal = repair.from_manifold(repair.to_manifold(metal) - wires.finger_hole(bore))     # where wires blend, they swell
    patterns.check_openings(metal, chart)
    return wires.one_body(metal)
