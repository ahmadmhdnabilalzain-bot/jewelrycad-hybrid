"""The box clasp of rehearsal_r5: a ruby box (left) and the bar with its spring tongue (right), both cast.

Delivered as the photo shows it: open. Each half is drawn in its own frame (x along the bar, y towards its chains,
z to the viewer) and placed by the pixels read on the photo. The strand rails are shared with chains.py.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import export
import manifold3d as m3d
import numpy as np
import seats
from bench import closures
from body import cabochon_cut
from bench.solids import joined as _union
from joints.base import Motion

PX_PER_MM, CENTRE_PX = 27.2, (1733.0, 1190.0)
BALL_SEG = 72
RAIL_D = 1.0
COLLAR_D, COLLAR_T = 2.6, 0.4                  # wider than a ring is open: a strand cannot run along its rail
COLLAR_AT = (-6.2, -3.1, 0.0, 3.1, 6.2)       # mm along a rail, between the strands
STRAND_AT = (-4.7, -1.55, 1.55, 4.7)          # mm along a rail, left strand first
POST_AT = 6.3                                 # mm along a rail: the posts that carry it
STONE_L, STONE_W = 3.8, 2.7                   # photo _1: cushions that fill their windows, long axis across the box
WINDOW = (1.6, 2.15)                          # half a cell; between two a bar 0.8 wide
GROOVE_W, GROOVE_DEEP = .4, .15               # along each bar
STONE_AT = (-4.0, 0.0, 4.0)
BOX_HALF = (6.4, 2.8)
FLOOR_Z, FACE_Z, LIP_Z = -2.1, 1.4, 2.5                # the box; where its frame begins; the frame's top
FIELD_Z, SEAT_Z = 2.0, 1.6                             # the sunk gold round a ruby, over its edge; its bed
SLOT_HALF_X, SLOT_Z = 2.4, (-1.5, 0.15)        # the tongue's cavity
DRAIN_Y = (0.6, 1.8)                          # its way out through the floor, past the tongue's end (0.05 when shut)
# The box is a shell, cored from the wrist side: as a block it counted 16 feeders on one reading and 17 on the next.
WALL, GUIDE, ROOF_Z = 1.0, 0.7, 0.4            # its outer walls, the two ribs that guide the tongue, the cores' depth
SHELF = 0.7                                   # of metal left between that core and the spring's room
ROUND, BREAK = 0.5, 0.2                      # the openings' corners; their edge at the wrist is broken
LEAF, LEAF_Z = 0.5, (-1.4, -0.5)              # the folded tongue: two leaves, 0.4 apart
TONGUE_TIP, SHUT_Y = -3.4, -3.35              # the tongue's end; how far off the box's origin the tongue lies when shut
# The catch, hidden under the box: the front strip of its floor is the spring. It is joined at its left end, carries a step
# that stands in a window of the tongue, and ends in a thumb tab beside the box. A leaf inside the tongue itself, 3 mm long,
# would strain four times what gold takes.
SPRING_X, SPRING_Y, SPRING_Z = (-5.9, 7.8), (-2.8, -1.2), (-2.1, -1.65)
PRESS_AT = (7.1, -1.8, SPRING_Z[1])              # a 1.2 mm nail comes down here beside the box's end and the tongue's knob
STEP_X, STEP_Y, STEP_TOP = (1.2, 1.9), (-2.6, -1.4), -1.15       # 0.25 of the step stands behind the window's edge
PRESS = 0.30                                  # what the step must go down: 0.25 and 0.05 of air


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


def _opening(x, y, top: float) -> m3d.Manifold:
    """A core open to the wrist: round corners, and the edge the skin meets broken."""
    half = (x[1] - x[0]) / 2 - ROUND, (y[1] - y[0]) / 2 - ROUND
    plan = lambda grow: m3d.CrossSection.batch_hull([
        m3d.CrossSection.circle(ROUND + grow, 64).translate((sx * half[0], sy * half[1])) for sx in (-1, 1) for sy in (-1, 1)])
    slab = lambda grow, a, b: m3d.Manifold.extrude(plan(grow), b - a).translate((0, 0, a))
    rim = m3d.Manifold.batch_hull([slab(BREAK + .1, FLOOR_Z - .1, FLOOR_Z - .099), slab(0, FLOOR_Z + BREAK, FLOOR_Z + BREAK + .001)])
    return _union([slab(0, FLOOR_Z - .1, top), rim]).translate((sum(x) / 2, sum(y) / 2, 0))


def _stone_frame(x: float) -> np.ndarray:
    return seats.frame_at((x, 0, SEAT_Z), (0, 0, 1), (0, 1, 0))


def _ruby_box() -> m3d.Manifold:
    hx, hy = BOX_HALF
    body = [_box((-hx, hx), (-hy, hy), (FLOOR_Z, FACE_Z))]
    frame = _box((-hx, hx), (-hy, hy), (FACE_Z - 0.01, LIP_Z))
    for x in STONE_AT:
        frame -= _box((x - WINDOW[0], x + WINDOW[0]), (-WINDOW[1], WINDOW[1]), (FIELD_Z, LIP_Z + 0.1))
    r = (GROOVE_W ** 2 / 4 + GROOVE_DEEP ** 2) / (2 * GROOVE_DEEP)
    for x in (-2., 2.):                       # a round groove from rim to rim
        frame -= m3d.Manifold.cylinder(2 * WINDOW[1], r, r, 64, True).rotate((90, 0, 0)).translate((x, 0, LIP_Z - GROOVE_DEEP + r))
    body += [frame, *_rail(BOX.rail_y, hy - 0.4)]
    body += _knob(-7.2, 0.6, 1.0) + _knob(7.2, 0.6, 1.0)
    solid = _union(body)
    cavity = _box((-SLOT_HALF_X, SLOT_HALF_X), (-hy - 1.0, hy - WALL), SLOT_Z)
    # open to the wrist behind the tongue's end: 4.9 deep and blind, the investment would stay in it
    cuts = [cavity, _opening((-SLOT_HALF_X, SLOT_HALF_X), DRAIN_Y, SLOT_Z[0] + .1)]
    for x in STONE_AT:
        cuts.append(cabochon_cut((STONE_L, STONE_W), _stone_frame(x)))
        through = m3d.CrossSection([export._outline('cushion', STONE_L, STONE_W, 160).tolist()]).scale((seats.RULES['hole_ratio'],) * 2)
        deep = SEAT_Z - ROOF_Z + .1                 # its light hole goes through into the core: blind, it left a 0.4 skin there
        cuts.append(seats.place(m3d.Manifold.extrude(through, deep).translate((0, 0, -deep)), _stone_frame(x)))
    x0, x1 = SPRING_X
    cuts.append(_box((x0, hx + .1), (-hy - 1, SPRING_Y[1] + .3), (SPRING_Z[0] - 1, SPRING_Z[1] + .3)))      # the leaf's room
    rib = SLOT_HALF_X + GUIDE
    for left, right in ((rib, hx - WALL), (-hx + WALL, -rib)):
        cuts.append(_opening((left, right), (DRAIN_Y[0] - .7, hy - WALL), ROOF_Z))
        cuts.append(_box((left, right), (-hy + WALL, .5), (SPRING_Z[1] + .3 + SHELF, ROOF_Z)))      # sideways from it, over the spring
    cuts.append(_box((-SLOT_HALF_X + GUIDE, SLOT_HALF_X - GUIDE), (-hy + 1.2, hy - WALL), (SLOT_Z[0] + 1, ROOF_Z)))
    for c in cuts:
        solid -= c
    return solid


def _leaf(pressed: bool) -> m3d.Manifold:
    """The spring with its step and tab, at rest or with the tab pushed towards the wrist until the step lets go."""
    (x0, x1), (y0, y1), (z0, z1) = SPRING_X, SPRING_Y, SPRING_Z
    side = m3d.CrossSection([[(STEP_Y[0], z1 - .1), (STEP_Y[1], z1 - .1), (STEP_Y[1], STEP_TOP), (STEP_Y[1] - .4, STEP_TOP),
                              (STEP_Y[0], z1 + .05)]])                    # a slope lets the tongue in, a square face holds it
    step = m3d.Manifold.extrude(side, STEP_X[1] - STEP_X[0]).transform(
        np.array([[0, 0, 1, STEP_X[0]], [1, 0, 0, 0], [0, 1, 0, 0]], float))
    tab = m3d.Manifold.cylinder(z1 - z0, .8, .8, 48).translate((x1 - .8, (y0 + y1) / 2, z0))
    leaf = _union([_box((x0 - .05, x1 - .8), (y0, y1), (z0, z1)), tab, step])
    if not pressed:
        return leaf

    def bend(p):
        """A cantilever pressed at its end, so far that the step's inner edge has gone down by PRESS."""
        shape = lambda x: (lambda q: (3 * q ** 2 - q ** 3) / 2)(np.clip((x - x0) / (x1 - x0), 0, 1))
        return p - np.outer(PRESS * shape(p[:, 0]) / shape(STEP_X[0]), (0, 0, 1))
    return leaf.refine_to_length(.3).warp_batch(bend)


def box(pressed: bool = False) -> m3d.Manifold:
    return _union([_ruby_box(), _leaf(pressed)])


def shut() -> tuple[list, closures.Closure]:
    """(the two halves closed on each other in the box's frame, how they hold and open). The piece is delivered open, as
    photographed, so its own file cannot show this: test_clasp.py measures it here."""
    x0, x1 = SPRING_X
    y, z = sum(SPRING_Y) / 2, sum(SPRING_Z) / 2
    turned = np.array([[-1, 0, 0, 0], [0, -1, 0, SHUT_Y], [0, 0, 1, 0]], float)
    parts = [('clasp_box', box()), ('clasp_tongue', _tongue_bar().transform(turned))]
    spring = closures.Spring('clasp_box', (x0, y, z), (x1, y, z), (0, 0, -1), 'hardened', ('solder', 'harden', 'polish'))
    return parts, closures.Closure('clasp', ('clasp_tongue',), (Motion('slide', (0, -1, 0), 0, 6),), (('clasp_box', box(True)),),
                                   'undercut', spring, touch=(PRESS_AT, (0, 0, 1)))


def declared() -> closures.Closure:
    """The same in the delivered piece, which lies open: the tongue is put into the box where the box lies, and is drawn out again."""
    _, c = shut()
    frame, tongue = np.asarray(BOX.frame, float), np.asarray(TONGUE.frame, float)
    frame, tongue = (np.vstack([f[:3], (0, 0, 0, 1)]) for f in (frame, tongue))
    turned = np.array([[-1, 0, 0, 0], [0, -1, 0, SHUT_Y], [0, 0, 1, 0], [0, 0, 0, 1]], float)
    at = lambda p: tuple(map(float, frame[:3, :3] @ np.array(p, float) + frame[:3, 3]))
    way = lambda v: tuple(map(float, frame[:3, :3] @ np.array(v, float)))
    spring = replace(c.spring, root=at(c.spring.root), tip=at(c.spring.tip), bend=way(c.spring.bend))
    return replace(c, path=(Motion('slide', way((0, -1, 0)), 0, 6),), pressed=(('clasp_box', box(True).transform(frame[:3])),),
                   spring=spring, touch=(at(c.touch[0]), way(c.touch[1])), pose=(('clasp_tongue', frame @ turned @ np.linalg.inv(tongue)),))


def _tongue_bar() -> m3d.Manifold:
    """The flat bar with its folded V-spring tongue (on the side away from the chains) and its own rail."""
    half_len, half_t = 6.6, 0.45
    body = [_box((-half_len, half_len), (-half_t, half_t), (FLOOR_Z, FACE_Z)), *_rail(TONGUE.rail_y, 0.0)]
    body += _knob(-7.3, 0.0, 0.8) + _knob(7.3, 0.0, 0.8)
    wide, round_r = SLOT_HALF_X - 0.6, 0.9
    tip = TONGUE_TIP
    for z in LEAF_Z:                                             # photo: the tongue's end is rounded
        corners = [m3d.Manifold.cylinder(LEAF, round_r, round_r, 72).translate((x, tip + round_r, z))
                   for x in (-wide + round_r, wide - round_r)]
        root = _box((-wide, wide), (-half_t, -half_t + 0.1), (z, z + LEAF))
        body.append(m3d.Manifold.batch_hull([*corners, root]))
    outline = m3d.Manifold.batch_hull([m3d.Manifold.cylinder(LEAF_Z[1] + LEAF - LEAF_Z[0], round_r, round_r, 72).translate((x, tip + round_r, LEAF_Z[0]))
                                       for x in (-wide + round_r, wide - round_r)]
                                      + [_box((-wide, wide), (-half_t, -half_t + .1), (LEAF_Z[0], LEAF_Z[1] + LEAF))])
    body.append(outline ^ _box((-wide, wide), (tip + .5, tip + 1.2), (LEAF_Z[0], LEAF_Z[1] + LEAF)))      # the fold, 0.7 thick: 0.4 was no castable wall
    # the window the box's step stands in: through the lower leaf, open at the side
    window = _box((-wide - .1, -STEP_X[0] + .15), (SHUT_Y - STEP_Y[1] - .1, SHUT_Y - STEP_Y[0] + .1), (LEAF_Z[0] - 1, LEAF_Z[0] + LEAF))
    return _union(body) - window


def _stones() -> list:
    r = BOX.frame[:3, :3]
    return [export.Stone('cabochon', (STONE_L, STONE_W), tuple(BOX.at(x, 0, SEAT_Z + .01)), tuple(r @ (0.0, 0.0, 1.0)),
                         'bezel', tuple(r @ (0.0, 1.0, 0.0)), material='ruby_cz', extra={'outline': 'cushion'}) for x in STONE_AT]


def build_clasp() -> Clasp:
    parts = [('clasp_box', box().transform(BOX.frame[:3])),
             ('clasp_tongue', _tongue_bar().transform(TONGUE.frame[:3]))]
    links = [(part, f'chain_{side}_{i}') for part, side in (('clasp_box', 'left'), ('clasp_tongue', 'right'))
             for i in range(1, 5)]
    return Clasp(parts, _stones(), [], links)
