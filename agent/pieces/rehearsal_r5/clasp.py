"""The box clasp of rehearsal_r5: a ruby box (left) and the bar with its spring tongue (right), both cast.

Delivered as the photo shows it: open. Each half is drawn in its own frame (x along the bar, y towards its chains,
z to the viewer) and placed by the pixels read on the photo. The strand rails are shared with chains.py.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import export
import seats

PX_PER_MM, CENTRE_PX = 27.2, (1733.0, 1190.0)
BALL_SEG = 72
RAIL_D = 1.0
COLLAR_D, COLLAR_T = 2.6, 0.3                  # wider than a ring is open: a strand cannot run along its rail
COLLAR_AT = (-6.2, -3.1, 0.0, 3.1, 6.2)       # mm along a rail, between the strands
STRAND_AT = (-4.7, -1.55, 1.55, 4.7)          # mm along a rail, left strand first
POST_AT = 6.3                                 # mm along a rail: the posts that carry it
STONE_L, STONE_W = 4.1, 3.3                   # photo: the three cabochons, long axis across the box
STONE_AT = (-4.0, 0.0, 4.0)
BOX_HALF = (6.4, 2.8)
FLOOR_Z, FACE_Z, LIP_Z, SEAT_Z = -2.1, 1.4, 2.4, 1.7      # a deep frame: rim and dividers 1 mm over the face
SLOT_HALF_X, SLOT_Z = 2.4, (-1.5, 0.2)        # the tongue's cavity
LEAF, LEAF_Z = 0.5, (-1.35, -0.45)            # the folded tongue spring: two leaves, 0.4 apart


def px_to_mm(px: float, py: float, z: float = 0.0) -> np.ndarray:
    return np.array([(px - CENTRE_PX[0]) / PX_PER_MM, (CENTRE_PX[1] - py) / PX_PER_MM, z])


@dataclass(frozen=True)
class Seat:
    """Where one half of the clasp lies: origin, x along the bar (left to right in the photo), y to its chains."""
    origin: np.ndarray
    x: np.ndarray
    y: np.ndarray
    rail_y: float                             # mm from the origin to the strand rail

    @property
    def frame(self) -> np.ndarray:
        f = np.eye(4)
        f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = self.x, self.y, np.cross(self.x, self.y), self.origin
        return f

    def at(self, x: float, y: float, z: float = 0.0) -> np.ndarray:
        return (self.frame @ (x, y, z, 1.0))[:3]

    def rail(self, strand: int) -> np.ndarray:
        return self.at(STRAND_AT[strand], self.rail_y)


def _seat(centre_px, along_px, rail_y: float) -> Seat:
    """along_px: a direction along the bar in photo pixels, pointing to the photo's right."""
    x = np.array([along_px[0], -along_px[1], 0.0], float)
    x /= np.linalg.norm(x)
    return Seat(px_to_mm(*centre_px), x, np.array([-x[1], x[0], 0.0]), rail_y)


BOX = _seat((1062, 2140), (313, -126), rail_y=4.6)
TONGUE = _seat((2120, 1983), (226, 280), rail_y=2.2)


@dataclass(frozen=True)
class Clasp:
    parts: list                               # (name, Manifold) cast, one closed body each
    stones: list                              # export.Stone, set after casting
    hardware: list
    links: list                               # (host, held) as cad.bracelets.check.link_failures reads them


def _box(x, y, z) -> m3d.Manifold:
    return m3d.Manifold.cube((x[1] - x[0], y[1] - y[0], z[1] - z[0])).translate((x[0], y[0], z[0]))


def _ball(p, r: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(r, BALL_SEG).translate(tuple(p))


def _bar(a, b, d: float) -> m3d.Manifold:
    """A round bar with round ends."""
    return m3d.Manifold.batch_hull([_ball(a, d / 2), _ball(b, d / 2)])


def _union(solids) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(solids), m3d.OpType.Add)


def collars(middle, axis) -> list[m3d.Manifold]:
    """The collars of a rail through `middle` along the unit `axis`."""
    disc = m3d.Manifold.cylinder(COLLAR_T, COLLAR_D / 2, COLLAR_D / 2, BALL_SEG, center=True)
    x = np.cross(axis, (0.0, 1.0, 0.0) if abs(axis[1]) < 0.9 else (1.0, 0.0, 0.0))
    x = x / np.linalg.norm(x)
    frame = np.column_stack([x, np.cross(axis, x), axis])
    return [disc.transform(np.column_stack([frame, middle + t * np.asarray(axis)])) for t in COLLAR_AT]


def _rail(seat_y: float, edge_y: float) -> list[m3d.Manifold]:
    """The strand rail on a post at each end."""
    out = [_bar((-POST_AT, seat_y, 0), (POST_AT, seat_y, 0), RAIL_D)]
    out += [_bar((s * POST_AT, edge_y, 0), (s * POST_AT, seat_y, 0), 1.1) for s in (-1, 1)]
    out += [_ball((s * POST_AT, seat_y, 0), 0.8) for s in (-1, 1)]                        # no bare rod end
    out += collars(np.array([0.0, seat_y, 0.0]), np.array([1.0, 0.0, 0.0]))
    return out


def _knob(x: float, y: float, r: float) -> list[m3d.Manifold]:
    """A beaded ball knob on a short neck at a bar's end."""
    s = np.sign(x)
    ring = [_ball((x, y + 0.75 * r * np.cos(a), 0.75 * r * np.sin(a)), 0.42 * r)
            for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    return [_ball((x + s * 0.35 * r, y, 0), r * 0.85), _bar((x - s * r, y, 0), (x, y, 0), 1.0), *ring]


def _stone_frame(x: float) -> np.ndarray:
    return seats.frame_at((x, 0, SEAT_Z), (0, 0, 1), (0, 1, 0))


def _ruby_box() -> m3d.Manifold:
    hx, hy = BOX_HALF
    body = [_box((-hx, hx), (-hy, hy), (FLOOR_Z, FACE_Z))]
    frame = _box((-hx, hx), (-hy, hy), (FACE_Z - 0.01, LIP_Z))
    for x in STONE_AT:
        frame -= _box((x - 1.7, x + 1.7), (-2.1, 2.1), (FACE_Z - 0.1, LIP_Z + 0.1))
    body += [frame, *_rail(BOX.rail_y, hy - 0.4)]
    body += _knob(-7.2, 0.6, 1.0) + _knob(7.2, 0.6, 1.0)
    solid = _union(body)
    cavity = _box((-SLOT_HALF_X, SLOT_HALF_X), (-hy - 1.0, hy - 0.7), SLOT_Z)
    cuts = [cavity]
    for x in STONE_AT:
        cuts += seats.cabochon_seat(STONE_L, STONE_W, _stone_frame(x), stone_type="cz").cutters
    for c in cuts:
        solid -= c
    return solid


def _tongue_bar() -> m3d.Manifold:
    """The flat bar with its folded V-spring tongue (on the side away from the chains) and its own rail."""
    half_len, half_t = 6.6, 0.45
    body = [_box((-half_len, half_len), (-half_t, half_t), (FLOOR_Z, FACE_Z)), *_rail(TONGUE.rail_y, 0.0)]
    body += _knob(-7.3, 0.0, 0.8) + _knob(7.3, 0.0, 0.8)
    wide, round_r = SLOT_HALF_X - 0.6, 0.9
    tip = -3.4
    for z in LEAF_Z:                                             # photo: the tongue's end is rounded
        corners = [m3d.Manifold.cylinder(LEAF, round_r, round_r, 72).translate((x, tip + round_r, z))
                   for x in (-wide + round_r, wide - round_r)]
        root = _box((-wide, wide), (-half_t, -half_t + 0.1), (z, z + LEAF))
        body.append(m3d.Manifold.batch_hull([*corners, root]))
    body.append(_box((-wide, wide), (tip + round_r - .1, tip + round_r + .3), (LEAF_Z[0], LEAF_Z[1] + LEAF)))     # the fold
    return _union(body)


def _stones() -> list:
    r = BOX.frame[:3, :3]
    return [export.Stone('cabochon', (STONE_L, STONE_W), tuple(BOX.at(x, 0, SEAT_Z)), tuple(r @ (0.0, 0.0, 1.0)),
                         'bezel', tuple(r @ (0.0, 1.0, 0.0)), material='ruby_cz') for x in STONE_AT]


def build_clasp() -> Clasp:
    parts = [('clasp_box', _ruby_box().transform(BOX.frame[:3])),
             ('clasp_tongue', _tongue_bar().transform(TONGUE.frame[:3]))]
    links = [(part, f'chain_{side}_{i}') for part, side in (('clasp_box', 'left'), ('clasp_tongue', 'right'))
             for i in range(1, 5)]
    return Clasp(parts, _stones(), [], links)
