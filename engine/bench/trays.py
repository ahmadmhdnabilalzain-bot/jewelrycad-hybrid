"""Petals and leaves as exact trays: a traced outline with a polished rim, a sunk field that carries pavé, an open back.

    tray = Tray(side_a, side_b, frame, rim=.36, proud=.36, wall=1.35, bend=(cup, curl))
    metal = tray.solid()                       # one closed manifold3d solid, crisp edges, no grid
    top, normal = tray.field(along, across)    # places on the clean field, for whoever sets stones on it

side_a and side_b are the rim's crest from the base to the tip, (u, v) in mm in the petal's own plane: u runs from the base
to the tip, side_a lies at larger v. `frame` (4x4) puts the plane in the piece, its third axis out of the face. Heights are
measured from the crest: 0 on the rim, -proud on the field, -wall at the lower edge. Both sides are resampled in step, so
a section across the petal is one row of points and the loft cannot fold; an offset that leaves no field raises.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import manifold3d as m3
import numpy as np
from scipy.interpolate import splev, splprep
from scipy.ndimage import map_coordinates

ALONG = 100                  # sections from base to tip
ACROSS = 24                  # points across the field
SAMPLES = 600                # points of a side while it is offset
NOSE = 0.12                  # mm across the blunt tip and base: a true point does not fill
MITRE = 1.6                  # how far past the tip an outline moved outwards runs, x the move: two sides meet at a point there
MEET = 0.03                  # mm across the pointed end of an inner outline
ROUND = 0.10                 # mm radius on the rim's edges and the lower edge
ARC = 16                     # points round such an edge
DRAFT = 0.05                 # mm that the inner wall leans over its height: a vertical one holds investment


def _resampled(p: np.ndarray, n: int) -> np.ndarray:
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, q) for q in p.T], 1)


def smooth_side(points, leave: float = 0.03) -> np.ndarray:
    """A side as one clean curve that leaves the traced points by about `leave` mm."""
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 4:
        raise ValueError(f'a side needs four (u, v) points or more, got {p.shape}')
    tck, _ = splprep(p.T, s=len(p) * leave ** 2)
    return _resampled(np.stack(splev(np.linspace(0, 1, SAMPLES), tck), 1), SAMPLES)


def _offset(side: np.ndarray, by: float, inwards: float) -> np.ndarray:
    """The side moved in by `by`; moved outwards it runs straight on past both ends, so that it still meets the other."""
    if by < 0:
        first, last = side[0] - side[1], side[-1] - side[-2]
        run = np.linspace(0, -2 * MITRE * by, 20)[1:, None]
        side = np.vstack([side[0] + run[::-1] * first / np.linalg.norm(first), side,
                          side[-1] + run * last / np.linalg.norm(last)])
    t = np.gradient(side, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    return side + by * inwards * np.stack([-t[:, 1], t[:, 0]], 1)


@dataclass(frozen=True)
class Tray:
    side_a: np.ndarray
    side_b: np.ndarray
    frame: np.ndarray
    rim: float = 0.36
    proud: float = 0.36
    wall: float = 1.35
    back_rim: float = 0.55           # border left round the hollowed back
    back: float = 0.25               # depth of that hollow
    flare: float = 0.0               # mm the lower edge stands out past the crest: the wall is seen from above
    bend: tuple = (0.0, 0.0)         # (cup, curl) in 1/mm: height added = cup v^2 + curl u^2, from the frame's origin
    dome: float = 0.0                # mm the field's middle stands over its border; below 0 the field is dished
    belly: float = 0.0               # mm the underside's middle hangs under its border: a bowl with low walls, not a slab

    def __post_init__(self):
        if self.rim <= 2 * ROUND:
            raise ValueError(f'a rim of {self.rim:.2f} mm has no top left between two edges of {ROUND} mm')
        if min(self.skin, self.middle) < 0.5:
            raise ValueError(f'the field is {min(self.skin, self.middle):.2f} mm thick: at least 0.5 is needed under stones')

    @property
    def skin(self) -> float:
        """Thickness of the field at its border."""
        return self.wall - self.proud - self.back

    @property
    def middle(self) -> float:
        """Thickness of the field at its widest middle."""
        return self.skin + self.belly + self.dome

    @cached_property
    def _sides(self) -> tuple[np.ndarray, np.ndarray]:
        return smooth_side(self.side_a), smooth_side(self.side_b)

    def ring(self, by: float, height, n: int = ALONG) -> np.ndarray:
        """The outline moved in by `by`, trimmed where its two sides meet: (2, n, 3), side a then side b."""
        a, b = (_offset(s, by, w) for s, w in zip(self._sides, (-1, 1)))
        span = np.linspace(max(a[:, 0].min(), b[:, 0].min()), min(a[:, 0].max(), b[:, 0].max()), SAMPLES)
        gap = _height_at(a, span) - _height_at(b, span)
        room = np.flatnonzero(gap > max(NOSE - max(by, 0), MEET))
        if len(room) < 10:
            raise ValueError(f'an outline moved in by {by:.2f} mm leaves nothing: the petal is at most {gap.max() + 2 * by:.2f} wide')
        ends = [f(q[:, 0]) for f in (np.min, np.max) for q in self._sides]
        reach = by if by > 0 else by * MITRE
        u0, u1 = max(span[room[0]], max(ends[:2]) + reach), min(span[room[-1]], min(ends[2:]) - reach)
        t = np.linspace(0, 1, n)
        # half in even steps, half gathered at the ends, where the outline turns
        u = u0 + (u1 - u0) * (t + (1 - np.cos(np.pi * t)) / 2) / 2
        return np.stack([np.c_[u, _height_at(s, u), np.full(n, float(height))] for s in (a, b)])

    def _lift(self, p: np.ndarray) -> np.ndarray:
        p = p.copy()
        p[..., 2] += self.bend[0] * p[..., 1] ** 2 + self.bend[1] * p[..., 0] ** 2
        return p

    def _across(self, ring: np.ndarray, dome: float) -> np.ndarray:
        """Rows of points from side a to side b of a ring, the middle raised by `dome`."""
        s = np.linspace(0, 1, ACROSS)[:, None, None]
        p = ring[0] * (1 - s) + ring[1] * s
        wide = (ring[0, :, 1] - ring[1, :, 1]) / np.ptp(ring[..., 1])
        p[..., 2] += dome * 4 * (s * (1 - s))[..., 0] * np.clip(wide, 0, 1)
        return p

    def rings(self) -> list[np.ndarray]:
        """The outlines the skin runs through, from the back's hollow round the wall to the field."""
        r, w = ROUND, self.wall
        corner = [(r * (1 - np.sin(t)), r * (1 - np.cos(t))) for t in np.linspace(0, np.pi / 2, ARC)]
        steps = [(self.back_rim + DRAFT, self.back - w), (self.back_rim, -w)]
        steps += [(o - self.flare, d - w) for o, d in corner]
        steps += [(o, -d) for o, d in reversed(corner)]
        steps += [(self.rim - o, -d) for o, d in corner]
        steps += [(self.rim + DRAFT, -self.proud)]
        return [self.ring(o, h) for o, h in steps]

    def solid(self) -> m3.Manifold:
        """The tray in the piece's frame."""
        rings = self.rings()
        rim = _border(np.arange(ACROSS * ALONG).reshape(ACROSS, ALONG))
        n, m = len(rim), len(rings)
        points = [self._across(q, 0.0).reshape(-1, 3)[rim] for q in rings]
        faces = [_quads(np.arange(m * n).reshape(m, n), wrap=True)]
        start = m * n
        for k, dome in ((0, -self.belly), (m - 1, self.dome)):  # the underside and the field close the skin
            index = np.arange(start, start + ACROSS * ALONG)
            index[rim] = k * n + np.arange(n)
            sheet = _quads(index.reshape(ACROSS, ALONG))
            points.append(self._across(rings[k], dome).reshape(-1, 3))
            faces.append(sheet if k else sheet[:, ::-1])
            start += ACROSS * ALONG
        return _closed(self._placed(np.vstack(points)), np.vstack(faces))

    def above(self, height: float, over: float = 0.0) -> m3.Manifold:
        """The space over the clean field up to `height`: cut it out of whatever is joined under the tray, so that nothing
        comes up through the field. over: mm it reaches across the rim, or a sliver stays along the rim's inner wall."""
        return self._column(self.rim + DRAFT - over, -self.proud, height, self.dome)

    def room(self, gap: float, height: float) -> m3.Manifold:
        """The tray's own space with `gap` mm of air beside and under it, open for `height` above the crest: cut it out of
        whatever passes behind the tray, so that the two never fuse."""
        return self._column(-gap - self.flare, -self.wall - gap, self.wall + gap + height, -self.belly)

    def _column(self, by: float, low: float, height: float, dome: float) -> m3.Manifold:
        floor = self._across(self.ring(by, low), dome)
        points = np.vstack([floor.reshape(-1, 3), (floor + [0, 0, height]).reshape(-1, 3)])
        sheet = np.arange(ACROSS * ALONG).reshape(ACROSS, ALONG)
        rim = _border(sheet)
        top = sheet + sheet.size
        faces = np.vstack([_quads(sheet)[:, ::-1], _quads(top), _quads(np.stack([rim, rim + sheet.size]), wrap=True)])
        return _closed(self._placed(points), faces)

    def _placed(self, p: np.ndarray) -> np.ndarray:
        return self._lift(p) @ self.frame[:3, :3].T + self.frame[:3, 3]

    def field(self, along: float, across: float) -> tuple[np.ndarray, np.ndarray]:
        """(place, outward normal) on the clean field: along 0 (base) to 1 (tip), across 0 (side a) to 1 (side b)."""
        sheet = self._placed(self._across(self.ring(self.rim + DRAFT, -self.proud), self.dome))
        i, j = across * (ACROSS - 1), along * (ALONG - 1)
        a, b = int(np.clip(i, 1, ACROSS - 2)), int(np.clip(j, 1, ALONG - 2))
        normal = np.cross(sheet[a, b + 1] - sheet[a, b - 1], sheet[a - 1, b] - sheet[a + 1, b])
        place = np.array([map_coordinates(sheet[..., k], [[i], [j]], order=1)[0] for k in range(3)])
        return place, normal / np.linalg.norm(normal)


def _height_at(side: np.ndarray, u: np.ndarray) -> np.ndarray:
    order = np.argsort(side[:, 0])
    return np.interp(u, side[order, 0], side[order, 1])


def _quads(index: np.ndarray, wrap: bool = False) -> np.ndarray:
    if wrap:
        index = np.c_[index, index[:, 0]]
    a, b, c, d = index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]
    return np.vstack([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])


def _border(index: np.ndarray) -> np.ndarray:
    """The outer places of a grid, once round."""
    return np.r_[index[0, :-1], index[:-1, -1], index[-1, :0:-1], index[:0:-1, 0]]


def _closed(points: np.ndarray, faces: np.ndarray) -> m3.Manifold:
    out = m3.Manifold(m3.Mesh(vert_properties=points.astype(np.float32), tri_verts=faces.astype(np.uint32)))
    if out.status() != m3.Error.NoError or out.is_empty():
        raise ValueError(f'the tray is not a closed solid: {out.status()}')
    if out.volume() <= 0:
        raise ValueError('the tray is inside out: side_a must lie at larger v than side_b')
    return out
