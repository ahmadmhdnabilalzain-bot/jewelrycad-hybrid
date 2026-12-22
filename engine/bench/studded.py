"""A ring band covered in rows of pyramids that shrink towards the back until they sink into a plain shank.

    band = StuddedBand(16.55, rows=[Row(51, tip=12.85, height=.95, pitch=3.3), Row(58, 12.15, .80, 2.75), ...],
                       half_width=[(50, 3.5), (90, 2.33), (140, 1.9)], inside=[(50, 10.9), (90, 8.8), (130, 8.26)], middle=-.35)
    clay = band.onto(clay, start=(46, 53.5), end=(110, 152))

For shoulders whose spikes a rough form has melted, or for a whole studded band (hedgehog, crocodile, clou de Paris).
Read the rows off the photo: click every tip (`clay.pick`), turn the places into degrees from the top and mm along the
finger; neighbouring rows stand half a pitch apart by themselves. Free shapes on a free skin: `bench.units`.

Frame: the finger runs along Y, the top is +Z; both sides (+X and -X) are the same.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from scipy.ndimage import map_coordinates

from . import clay as C

ROUND = 2.3              # the section between crest and finger edge: 2 is an ellipse, 3 nearly a box
UNDER_BORE = 0.15        # the section starts this far under the finger hole, mm, so the hole always cuts clean metal
FLARE_MM = 1.6           # a band narrower at the finger is at its full width this far over the hole
RIM_MM = 0.42            # solid rim beside the scooped inside
SHARP = 0.92             # the field is this share of the true distance on the steep faces
LEAST_WALL_MM = 0.7      # crest over the scooped inside: a cast shank's floor
SLAB = 24                # voxel layers worked at a time


def _larger(a, b, k):
    """The larger of two fields, the edge between them rounded over about k mm."""
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b * (1 - h) + a * h + k * h * (1 - h)


@dataclass(frozen=True)
class Row:
    """One row of pyramids across the band. deg: from the top; tip: radius of the tips from the finger's axis; height:
    tip over valley; pitch: tip to tip along the band's surface, all mm. height 0: plain metal from here on."""
    deg: float
    tip: float
    height: float
    pitch: float


@dataclass(frozen=True)
class StuddedBand:
    """rows: from the top down, one after the other without a gap. half_width, inside: (degrees, mm) pairs; inside is the
    radius the underside is scooped to at the middle (the finger hole's: not scooped). middle: the band's middle on Y.
    tip_on_middle: whether a pyramid of the first row stands on the middle line; every next row alternates.
    at_finger: (degrees, share) pairs: the width at the finger hole as a share of the outer one; under 1 the flanks lean in
    under the pyramids, as on most heavy rings that must sit well between the fingers (seen from the side: a plain slope
    between the last pyramids and the inner rim). edge_mm: from the foot of the section along its skin, no pyramid before
    the first, a whole one after the second."""
    bore_mm: float
    rows: tuple
    half_width: tuple
    inside: tuple = ()
    middle: float = 0.0
    tip_on_middle: bool = True
    at_finger: tuple = ((0, 1.0),)
    edge_mm: tuple = (0.35, 1.35)

    def __post_init__(self):
        deg = [r.deg for r in self.rows]
        if len(deg) < 2 or any(b <= a for a, b in zip(deg, deg[1:])):
            raise ValueError(f'rows must go down from the top, one after the other: {deg}')
        thin = [(r.deg, round(self._crest(r.deg) - self._inside(r.deg), 2)) for r in self.rows
                if self._crest(r.deg) - self._inside(r.deg) < LEAST_WALL_MM]
        if thin:
            raise ValueError(f'metal under {LEAST_WALL_MM} mm between the valleys and the inside at (degrees, mm) {thin}')

    def _row(self, name, deg):
        return np.interp(deg, [r.deg for r in self.rows], [getattr(r, name) for r in self.rows])

    def _crest(self, deg):
        return self._row('tip', deg) - self._row('height', deg)

    def _inside(self, deg):
        r = self.bore_mm / 2
        return np.maximum(np.interp(deg, *zip(*self.inside)), r) if self.inside else np.full_like(np.asarray(deg, float), r)

    @cached_property
    def _arcs(self) -> np.ndarray:
        """Length along the section from the crest, for sections 0.5 to 2.5 times as high as half their width."""
        a = np.linspace(0, np.pi / 2, 60)
        s, k = np.sin(a) ** (2 / ROUND), np.cos(a) ** (2 / ROUND)
        return np.array([np.r_[0, np.cumsum(np.hypot(np.diff(s), q * np.diff(k)))] for q in np.linspace(.5, 2.5, 21)])

    def _arc(self, angle, width, high):
        return width * map_coordinates(self._arcs, [np.clip((high / width - .5) / .1, 0, 20), angle / (np.pi / 2) * 59], order=1)

    def _pyramid(self, deg, along) -> np.ndarray:
        """1 on a tip, 0 in the valleys: diamonds whose rows follow `rows`."""
        v = np.interp(deg, [r.deg for r in self.rows], np.arange(len(self.rows)) + (0 if self.tip_on_middle else 1))
        u = along / self._row('pitch', deg)
        s, t = u + v / 2, u - v / 2
        far = np.maximum(np.abs(s - np.round(s)), np.abs(t - np.round(t)))
        return np.clip((.5 - far) / .5 - .03, 0, 1) / .97

    def distance(self, p) -> np.ndarray:
        """mm outside (+) or inside (-) the band, at (..., 3) places; good near the skin, a lower bound far off."""
        p = np.asarray(p, float)
        r, d = np.hypot(p[..., 0], p[..., 2]), p[..., 1] - self.middle
        deg = np.degrees(np.arctan2(np.abs(p[..., 0]), p[..., 2]))
        foot = self.bore_mm / 2 - UNDER_BORE
        w, high = np.interp(deg, *zip(*self.half_width)), self._crest(deg) - foot
        ey, er = np.abs(d) / w, np.maximum(r - foot, 0) / high
        rho = (ey ** ROUND + er ** ROUND) ** (1 / ROUND)
        angle = np.arctan2(ey ** (ROUND / 2), er ** (ROUND / 2))
        along, full = self._arc(angle, w, high), self._arc(np.full_like(angle, np.pi / 2), w, high)
        edge = np.clip((full - along - self.edge_mm[0]) / (self.edge_mm[1] - self.edge_mm[0]), 0, 1)
        rise = self._row('height', deg) * edge * edge * (3 - 2 * edge) * self._pyramid(deg, np.sign(d) * along)
        slope = np.hypot(ey ** (ROUND - 1) / w, er ** (ROUND - 1) / high) / np.maximum(rho, 1e-3) ** (ROUND - 1)
        out = np.maximum(((rho - 1) / np.maximum(slope, .2) - rise) * SHARP, foot - .35 - r)
        bore = self.bore_mm / 2
        foot_w = w * np.interp(deg, *zip(*self.at_finger))
        lean = (w - foot_w) / FLARE_MM
        out = np.where(lean > 1e-3, _larger(out, (np.abs(d) - foot_w - lean * np.maximum(r - bore, 0)) / np.hypot(1, lean), .15), out)
        if not self.inside:
            return out
        half = np.maximum(foot_w - RIM_MM, .05)
        roof = bore + (self._inside(deg) - bore) * (1 - np.clip(np.abs(d) / half, 0, 1) ** 2)
        scoop = np.where(np.abs(d) < half, (roof - r) * .85, -np.hypot(np.abs(d) - half, np.maximum(0, r - bore)))
        return _larger(out, scoop, .10)

    def onto(self, clay: C.Clay, start: tuple[float, float], end: tuple[float, float]) -> C.Clay:
        """The clay with this band in place of its own metal. start: degrees over which the clay runs over into the band
        (best along a row both have); end: over which the band runs back into the clay's shank. Afterwards:
        `clay.smooth(..., .075 to .10)` against the grid's steps, `clay.polish` for worn tips."""
        field = clay.field.copy()
        for i in range(0, field.shape[0], SLAB):
            win = (slice(i, min(i + SLAB, field.shape[0])), slice(0, field.shape[1]), slice(0, field.shape[2]))
            p = C._places(clay, win)
            deg = np.degrees(np.arctan2(np.abs(p[..., 0]), p[..., 2]))
            a = np.clip((deg - start[0]) / (start[1] - start[0]), 0, 1) * np.clip((end[1] - deg) / (end[1] - end[0]), 0, 1)
            a = a * a * (3 - 2 * a)
            on = (a > 0) & (np.hypot(p[..., 0], p[..., 2]) > self.bore_mm / 2 - 1.3)
            if on.any():
                part = field[win]
                part[on] += (a[on] * (self.distance(p[on]) - part[on])).astype(np.float32)
                field[win] = part
        return C.replace(clay, field=field)
