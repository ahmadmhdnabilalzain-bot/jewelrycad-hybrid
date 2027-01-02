"""The rigid part of the bangle: the crown, two hinged arms, their lion heads (lions.py), hinge pins and stones.

Frame (mm): X right and Y up in the photo, Z towards the viewer, origin mid-way between the hinges' x and the piece's
height; the photo plane is z = 0. A section is (u, w): u radial, away from the wrist; w along the wrist (= Z).
Crown and arms are two hollow rails side by side, open towards the wrist, a row of rubies in cells on the outer face of
each, tied by lozenges with a diamond each and by a pair of lion heads at every end (museum views 19.111.2_1, _5, _6).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

import export
import lions
import manifold3d as m3d
import numpy as np
import seats
from bench import checklist, crevices, rods
from scipy.interpolate import CubicSpline
from bench.solids import CRUMB_MM3
from bench.solids import joined as union

# The centre line of the right half, read on the photo: crown, hinge, arm, arm's end (mm)
PATH = ((0.0, 36.0), (8.0, 35.1), (15.5, 32.9), (21.5, 29.2), (26.0, 24.6), (27.6, 22.2), (29.7, 17.3),
        (30.9, 11.0), (30.8, 5.5), (29.3, 1.3), (27.0, -1.7))
HINGE_POINT = 5                      # index of the hinge in PATH
ARM_END = {'right': (26.5, -1.7), 'left': (-27.6, -1.7)}  # where the chains' end bar passes (photo)

ARC_NECK, ARM_NECK, LAST_NECK = 7.7, 8.8, 48.9   # neck rings: from the hinge axis, both ways, and the arm's last (s); photo _1
SET_AT = 1.5                         # where along a head its frame touches the line
HINGE_IN = .8                        # the pin lies this far inside the centre line: photo _1 says .7, the side view _4 about 1.3
KNUCKLE_ROOT = 3.0                   # from the hinge axis into each head
RAIL_IN, RAIL_OUT = 2.9, 7.9         # the two rails, along the wrist: 5 wide, 5.8 apart (photo _1: 170, 210, 170 px)
TOP, FIELD, FLOOR = 3.75, 3.45, 3.35   # a rail's rims; the sunk gold round a ruby, 0.3 lower (photo _5: dark floor, bright bars); what the walls below are counted from
RIDGE = ((3.75, 0.), (1.05, 0.), (.72, .3), (.4, .3), (.05, 0.), (-2.9, -.2), (-3.75, -.75))   # flank: (u, out)
DOT_D, DOT_PITCH, DOT_DEEP = .42, .66, .16               # the punched dots beside the ridge and at the wrist edge
DOTS_U = ((-.12, -.01), (-2.5, -.17))                    # (u, the flank's own out there)
RIM = .5                                                 # rims along the cells and bars between them
FINEST = .175                                            # twice the pixel of the coarsest printer, and a little
RUBY = (4.5, 3.3)                                           # photo _5, six stones: 4.45 x 3.3, cushions; .75 of a cell's pitch, .8 of its width
BAR = .4                                                    # the bars between the cells
CROWN_RUBIES, CROWN_PITCH = 9, 5.98                      # a row; pitch along the outer face
ARM_RUBY = (3.4, 2.7)                       # photos _3 and _6: gold shows all round them, a thin line between the two
ARM_RUBIES, ARM_PITCH = 2, 3.7                           # there the stones lie across the rail
CROWN_LOZENGES, ARM_LOZENGES = (10, 5.34, 2.72, 3.1), (2, 4.3, 2.15, 2.5)     # count, pitch, half length, stone
RUBY_OUTLINE = tuple((round(math.copysign(abs(math.cos(a)) ** .72, math.cos(a)), 5), round(math.copysign(abs(math.sin(a)) ** .72, math.sin(a)), 5))
                     for a in np.linspace(0, 2 * math.pi, 96, endpoint=False))    # photo _5: between a cushion and an oval
DIAMOND_TABLE = .8                                       # a flat top this share of the stone
AIR = .01                                                # under a stone's flat base, as on the bench: face on face a picture draws it grey
BLACK_UP = .7                                            # share of a cell's wall left dark; above it the edge is rubbed bright
LOZENGE_W, LOZENGE_TOP, LOZENGE_LOW = 3.1, 3.7, 2.2
LOZENGE_RIM, LOZENGE_FLOOR = .5, 3.4                        # its frame, drawn on the face, and the gold round the stone, 0.3 lower
LIP_WALL = .25                                              # and is this thin there (settings: 0.45 at the base, 0.25 at the lip)
LIP = .45                                                  # a flat stone's collet rises this far over its bed
PEAR_WALL, PEAR_TOP = .45, 4.3                           # the brow stone's wall and the u of its lip
KNUCKLE_R, PIN_D, PIN_HOLE = 2.0, 2.0, 2.21              # knowledge/decisions/settings#hinge_wall_and_pin
BAR_PIN_D, BAR_PITCH, THREAD_PLAY = 1.2, .25, .04               # M1.2 coarse; room round the thread, a side
SLOT_WEB = .5                                             # the metal beside a slot, between it and the hollow behind a knuckle
KNUCKLE_Z, KNUCKLES, KNUCKLE_GAP = 7.8, 6, .3            # photo _5: six knuckles across the width
FLOWER_Z, FLOWER_REACH = 8.9, 2.7                       # 20 mm over both flower heads; the hollow they stand in
PEENED = (2.8, .5)                                          # the pin's head made at the bench (joints.base: hole + 0.6, 0.5 high)
PIN_TOP, SOLDER_MM = FLOWER_Z - .1, .05                      # where the wire ends in its front flower; room round it for solder
LUG_R, LUG_Z, LUG_HOLE = 1.75, 3.0, 1.5
MERGE_MM = 0.0005                       # facets that leave the skin by less are merged: a lighter file. At .001 the merged ones turned 5 degrees instead of 4


HEAD_WALL = 1.2                         # a head's wall; the light version's thins out only deep inside, not at its openings (lions.cavity)
STEP_MM = .02                           # half the length over which a flank steps from full to thin
FULL_BY = 2.5                           # mm before a head where the light version's flanks are full again


@dataclass(frozen=True)
class Walls:
    side: float                      # a rail's flanks
    under: float                     # below the cells' floor
    head: float                      # a head's flanks and top, under its relief
    lip: float = .9                  # the flanks at the channel's mouth, which is seen from the wrist
    floor: float = .7                # under a head, at the wrist; 1.0 at the slot's rim
    crown: float = .75               # below the cells' floor of the crown: one looks straight onto it between the arms


WALLS = {'standard': Walls(.9, .75, 1.2), 'light': Walls(.65, .6, .95, floor=.55)}        # the light one is thinner only where no view sees it (bench.shown_loss)


def segments(diameter: float) -> int:
    """Round enough for the detail bar: no facet, nor its diagonal, wider than the printer's 0.1 mm."""
    return max(24, 4 * math.ceil(math.pi * diameter / 0.066 / 4))


def ball(p, diameter: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(diameter / 2, segments(diameter)).translate(tuple(float(v) for v in p))


def wire(points, diameters) -> m3d.Manifold:
    """A round wire on a smooth curve through points, tapering, ends round: one swept skin (hulls of balls leave
    steps that the printer's detail bar reads as coarse)."""
    pts = np.asarray(points, float)
    d = np.broadcast_to(diameters, len(pts)).astype(float)
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    fine = np.linspace(0, at[-1], max(3, int(at[-1] / .12) + 1))
    path, width = CubicSpline(at, pts)(fine), np.interp(fine, at, d)
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    side = np.cross(tangent[0], (0.0, 0.0, 1.0) if abs(tangent[0, 2]) < .9 else (1.0, 0.0, 0.0))
    turn = np.linspace(0, 2 * math.pi, segments(d.max()), endpoint=False)
    rings = []
    for p, t, w in zip(path, tangent, width):
        side = side - t * (side @ t)                    # carried along, so the skin does not twist
        side = side / np.linalg.norm(side)
        rings.append(p + w / 2 * (np.cos(turn)[:, None] * side + np.sin(turn)[:, None] * np.cross(t, side)))
    return union([skin(rings, 'wire'), ball(pts[0], d[0]), ball(pts[-1], d[-1])])


def skin(rings, what: str) -> m3d.Manifold:
    """The closed solid through rings of equally many points, ends capped flat."""
    m, n = len(rings), len(rings[0])
    verts = np.concatenate(list(rings) + [rings[0].mean(0)[None], rings[-1].mean(0)[None]])
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n), indexing='ij')
    a, b = i * n + j, i * n + (j + 1) % n
    j = np.arange(n)
    a, b = a.ravel(), b.ravel()
    short = np.linalg.norm(verts[a] - verts[b + n], axis=1) <= np.linalg.norm(verts[b] - verts[a + n], axis=1)
    tri = np.concatenate([np.stack([a, b, np.where(short, b + n, a + n)], -1),        # cut along the shorter diagonal: no saw teeth
                          np.stack([np.where(short, a, b), b + n, a + n], -1),
                          np.c_[np.full(n, m * n), (j + 1) % n, j],
                          np.c_[np.full(n, m * n + 1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n]]).astype(np.uint32)
    for faces in (tri, tri[:, ::-1]):
        solid = m3d.Manifold(m3d.Mesh(np.asarray(verts, np.float32), np.ascontiguousarray(faces)))
        if solid.status() == m3d.Error.NoError and solid.volume() > 0:
            return solid
    raise ValueError(f'{what}: the rings do not close to a solid')


def cylinder_z(x: float, y: float, r: float, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(z1 - z0, r, r, segments(2 * r)).translate((float(x), float(y), float(z0)))


# ------------------------------------------------------------------------------------------------ the centre line

class Line:
    """The centre line by arc length s from the crown; s runs down the right half."""

    def __init__(self):
        pts = np.array(PATH)
        chord = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        spline = CubicSpline(chord, pts, bc_type=((1, (1.0, 0.0)), (2, (0.0, 0.0))))
        t = np.linspace(0, chord[-1], 3000)
        fine = spline(t)
        self._s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
        self._p = fine
        self.length = float(self._s[-1])
        self.hinge = float(np.interp(chord[HINGE_POINT], t, self._s))

    def frame(self, s: float):
        """(point, tangent, outward normal) at s; all 3-vectors."""
        p = np.array([np.interp(s, self._s, self._p[:, i]) for i in (0, 1)])
        a, b = (np.array([np.interp(v, self._s, self._p[:, i]) for i in (0, 1)]) for v in (s - .05, s + .05))
        if s < .05:                                     # past the crown the line goes on mirrored: level there
            t = np.array([1.0, 0.0])
        else:
            t = (b - a) / np.linalg.norm(b - a)
        return np.r_[p, 0.0], np.r_[t, 0.0], np.array([-t[1], t[0], 0.0])


# ------------------------------------------------------------------------------------------------ rails and heads

def loft(line: Line, stations, outline) -> m3d.Manifold:
    """outline: (n, 2) of (u, w), or a function of s giving it; ends capped flat."""
    rings = []
    for s in stations:
        p, _, out = line.frame(s)
        uw = np.asarray(outline(s) if callable(outline) else outline, float)
        rings.append(p + uw[:, :1] * out + uw[:, 1:] * np.array([0.0, 0.0, 1.0]))
    return skin(rings, f'loft from s={stations[0]:.1f} to {stations[-1]:.1f}')


def stations(s0: float, s1: float, step: float = .2):
    return np.linspace(s0, s1, max(2, math.ceil(abs(s1 - s0) / step) + 1))


def outer_s(line: Line, mid: float, along: np.ndarray) -> np.ndarray:
    """s of points `along` mm from `mid`, measured on the outer face, where the stones lie."""
    s = np.linspace(0, line.length, 4000)
    p = np.array([line.frame(v)[0] + TOP * line.frame(v)[2] for v in s])
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    want = np.interp(mid, s, at) + np.asarray(along, float)
    return np.sign(want) * np.interp(np.abs(want), at, s)              # the left half mirrors the right


def rail_section(lift: float = 0.0) -> np.ndarray:
    outer = [(u, RAIL_OUT + d) for u, d in RIDGE]
    inner = [(u, RAIL_IN - (d if u < 0 else 0)) for u, d in RIDGE[::-1]]
    return np.array(outer + inner)


def rail_hollow(walls: Walls, under: float) -> np.ndarray:
    top, lo, hi, lip_lo, lip_hi = FLOOR - under, RAIL_IN + walls.side, RAIL_OUT - walls.side, RAIL_IN + walls.lip, RAIL_OUT - walls.lip
    foot = top - .3 - max(hi - lip_hi, .1)                            # one 45 degree chamfer: in two strokes it had a kink of 5 degrees
    return np.array([(top, lip_lo + .3), (top, lip_hi - .3), (top - .3, lip_hi), (foot, hi), (-1.8, hi), (-2.9, lip_hi - .2), (-3.3, lip_hi - .55),
                     (-8, lip_hi - .55), (-8, lip_lo + .55), (-3.3, lip_lo + .55), (-2.9, lip_lo + .2), (-1.8, lo), (foot, lo), (top - .3, lip_lo)])


def channel(line: Line, s0: float, s1: float, walls: Walls, under: float, full: tuple) -> m3d.Manifold:
    """The hollow under both rails from s0 to s1. Its flanks are as thin as `walls.side` only between the two places of `full`:
    nearer to a head one looks in past the lip."""
    steps = [s for s in full if s0 < s < s1 and walls.side < walls.lip]
    at = np.unique(np.concatenate([stations(s0, s1), *([s - STEP_MM, s + STEP_MM] for s in steps)]))
    thin, thick = (rail_hollow(w, under) for w in (walls, replace(walls, side=walls.lip)))
    # one loft: two laid over each other share a ceiling, and the union leaves slivers all along it
    return both(loft(line, at, lambda s: thin if full[0] <= s <= full[1] else thick))


def both(m: m3d.Manifold) -> m3d.Manifold:
    """With its twin on the other side of the middle."""
    return m + m.mirror((0, 0, 1))


def heads(line: Line, neck: float, way: int, wall: float, floor: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(the pair of lion heads from the neck ring at s = neck, snouts `way` along the line; the hollow in them). A head is one
    stiff piece, set square to the line just behind its ears."""
    p, t, n = line.frame(neck + way * SET_AT)
    out = []
    hollow = lions.cavity(HEAD_WALL, wall, floor)
    for m in (union([lions.head(), lions.web()]), hollow):
        out.append(union([m.transform(np.column_stack([way * t, n, (0, 0, side), p - way * SET_AT * t + (0, 0, side * lions.HALF_W)]))
                          for side in (1, -1)]))
    return tuple(out)


def dots(line: Line, s0: float, s1: float) -> m3d.Manifold:
    """The punched dots along both rails' flanks, to cut away."""
    out = []
    for s in np.arange(s0, s1, DOT_PITCH):
        p, _, n = line.frame(s)
        for u, d in DOTS_U:
            out.append(m3d.Manifold.sphere(DOT_D / 2, 20).translate(tuple(p + u * n + (0, 0, RAIL_OUT + d + DOT_D / 2 - DOT_DEEP))))
    return both(m3d.Manifold.compose(out))


# ------------------------------------------------------------------------------------------------ stones

@dataclass(frozen=True)
class Seat:
    boss: m3d.Manifold
    cut: m3d.Manifold
    stone: export.Stone


def frame_on(line: Line, s: float, u: float, w: float, along: bool = True, mirror: bool = False) -> np.ndarray:
    """The seat's frame at (s, u, w), x along the bangle or across it."""
    p, t, n = line.frame(abs(s))
    if mirror:
        p, t, n = (v * np.array([-1.0, 1, 1]) for v in (p, t, n))
    return seats.frame_at(p + u * n + np.array([0, 0, w]), n, t if along else (0., 0., 1.))


def _stone(shape: str, size: tuple, frame: np.ndarray, level: float, material: str, extra: dict) -> export.Stone:
    at = frame[:3, 3] + frame[:3, 2] * level
    return export.Stone(shape, size, tuple(map(float, at)), tuple(map(float, frame[:3, 2])), 'bezel',
                        tuple(map(float, frame[:3, 0])), material, extra)


def cabochon_cut(size: tuple, frame: np.ndarray) -> m3d.Manifold:
    """The flat seat with room all round it (seats.FLAT_FIT), its bed closed and even as on the original: a clear stone shows
    every step under it."""
    return seats.place(seats.flat_seat_cutter(RUBY_OUTLINE, *size, 3.), frame)


def cabochon(line: Line, s: float, w: float, size: tuple, material: str, top: float, along: bool = True) -> Seat:
    """A cabochon in solid gold whose face, at `top`, lies over the stone's edge: no collet of its own."""
    hold = seats.CABOCHON_IN_BEZEL * export.CABOCHON_DOME * size[1]
    frame = frame_on(line, s, top - hold, w, along, mirror=s < 0)
    return Seat(m3d.Manifold(), cabochon_cut(size, frame), _stone('cabochon', size, frame, AIR, material, {'outline': RUBY_OUTLINE}))


def flat_stone(line: Line, s: float, w: float, outline: str, size: tuple, wall: float, top: float, turn: float = 0.0,
               dome: float = .9, way: int = 1, table: float = .62, closed_bed: bool = False) -> Seat:
    """An old flat diamond (polki: flat top, slanting sides) in a closed-looking collet whose lip lies over its edge; the
    collet is open behind, for light and cleaning, or its bed is closed, where a white plating stands for the old foil."""
    p, t, n = line.frame(abs(s))
    if s < 0:
        p, t, n = (v * np.array([-1.0, 1, 1]) for v in (p, t, n))
    x = way * (math.cos(turn) * t + math.sin(turn) * np.array([0, 0, 1.]))
    frame = seats.frame_at(p + (top - LIP) * n + np.array([0, 0, w]), n, x)
    plan = m3d.CrossSection([export._outline(outline, *size, 160).tolist()])
    # full wall round the stone's edge, then rounded in to a thin lip
    rings = [m3d.Manifold.extrude(plan.offset(w, m3d.JoinType.Round, 2., 64), h).translate((0, 0, z))
             for w, z, h in ((wall, -seats.RIM_BELOW, seats.RIM_BELOW + LIP - .32), (wall - .06, LIP - .2, .05), (LIP_WALL, LIP - .02, .02))]
    boss = seats.place(m3d.Manifold.batch_hull(rings), frame) if wall else m3d.Manifold()       # none: the plate's own gold holds it
    light = m3d.Manifold.extrude(plan.scale((.5, .5)), 3.0).translate((0, 0, -2.9))
    cut = union([seats.place(m, frame) for m in (() if closed_bed else (light,))] + [seats.place(seats.flat_seat_cutter(outline, *size, 3.0), frame)])
    extra = {'dome_mm': dome, 'outline': outline, 'table': table}
    return Seat(boss, cut, export.Stone('cabochon', size, tuple(map(float, frame[:3, 3] + .01 * n)), tuple(map(float, n)),
                                                            'bezel', tuple(map(float, frame[:3, 0])), 'cz', extra))


def ruby_cells(line: Line, mid: float, count: int, pitch: float, size: tuple, along: bool) -> tuple[list, list[Seat]]:
    """(bars between the cells, seats) of both rows. along: the stones' long axis lies along the rail, otherwise across it."""
    at = outer_s(line, mid, (np.arange(count) - (count - 1) / 2) * pitch)
    bars, seats_ = [], []
    ends = (np.arange(count + 1) - count / 2) * pitch
    ends = np.r_[ends[0] - .35, ends, ends[-1] + .35]                  # the end bars run on into the neck rings: no slit there
    for s in outer_s(line, mid, ends):
        bar = m3d.Manifold.cube((BAR, RAIL_OUT - RAIL_IN - .1, 1.0), center=True)
        bars.append(both(seats.place(bar, frame_on(line, s, TOP - .5, (RAIL_IN + RAIL_OUT) / 2, mirror=s < 0))))
    for w in ((RAIL_IN + RAIL_OUT) / 2, -(RAIL_IN + RAIL_OUT) / 2):
        seats_ += [cabochon(line, s, w, size, 'ruby', FIELD, along=along) for s in at]
    return bars, seats_


def lozenge_plan(half: float) -> tuple[m3d.CrossSection, m3d.CrossSection]:
    """(a plate's outline, the sunk gold within its frame)."""
    outline = m3d.CrossSection([[(half, 0), (0, LOZENGE_W), (-half, 0), (0, -LOZENGE_W)]]).offset(.12, m3d.JoinType.Round, 2., 32)
    return outline, outline.offset(-LOZENGE_RIM, m3d.JoinType.Miter, 4.).offset(-.1, m3d.JoinType.Round, 2., 32).offset(.1, m3d.JoinType.Round, 2., 32)


def lozenges(line: Line, mid: float, count: int, pitch: float, half: float, stone: float) -> tuple[list, list[Seat]]:
    """(plates that bridge the rails corner to corner, their seats)."""
    plates, seats_ = [], []
    outline, floor = lozenge_plan(half)
    plate = m3d.Manifold.extrude(outline, LOZENGE_TOP - LOZENGE_LOW) - m3d.Manifold.extrude(floor, 1.).translate((0, 0, LOZENGE_FLOOR - LOZENGE_LOW))
    for s in outer_s(line, mid, (np.arange(count) - (count - 1) / 2) * pitch):
        frame = frame_on(line, s, LOZENGE_LOW, 0., mirror=s < 0)
        plates.append(seats.place(plate, frame))
        seats_.append(flat_stone(line, s, 0., 'cushion', (stone, stone), 0., LOZENGE_FLOOR, math.pi / 4, .75, table=DIAMOND_TABLE, closed_bed=True))
    return plates, seats_


def brow_stones(line: Line, neck: float, way: int, mirror: bool = False) -> list[Seat]:
    """The pear on each of a pair's foreheads, its point towards the rail."""
    s = neck + way * lions.PEAR_A
    return [flat_stone(line, -s if mirror else s, w, 'pear', lions.PEAR, PEAR_WALL, PEAR_TOP, way=-way, table=.72, closed_bed=True)
            for w in (lions.HALF_W, -lions.HALF_W)]


def set_in(metal: m3d.Manifold, hollow: m3d.Manifold, seats_: list[Seat]) -> tuple[m3d.Manifold, list]:
    """The metal with every stone's wall added (none of it in the hollow) and its seat cut."""
    metal = union([metal, union([x.boss for x in seats_]) - hollow])
    return metal - union([x.cut for x in seats_]), [x.stone for x in seats_]


# ------------------------------------------------------------------------------------------------ the three castings

def hinge_at(line: Line):
    p, _, n = line.frame(line.hinge)
    return p - HINGE_IN * n


def knuckle_spans(first: int) -> list[tuple[float, float]]:
    """(z0, z1) of every second knuckle, from the `first`."""
    wide = 2 * KNUCKLE_Z / KNUCKLES
    return [(-KNUCKLE_Z + k * wide + (KNUCKLE_GAP / 2 if k else 0), -KNUCKLE_Z + (k + 1) * wide - (KNUCKLE_GAP / 2 if k < KNUCKLES - 1 else 0))
            for k in range(first, KNUCKLES, 2)]


def hinge_room(line: Line, walls: Walls, first: int) -> m3d.Manifold:
    """Where the heads stay full: a wall behind the slots of the other side's knuckles, and only a skin over its own, which
    are walls themselves (full, each foot was a lump that needs its own feeder)."""
    x, y = hinge_at(line)[:2]
    slots = [cylinder_z(x, y, KNUCKLE_R + .3 + walls.lip, z0 - KNUCKLE_GAP - SLOT_WEB, z1 + KNUCKLE_GAP + SLOT_WEB) for z0, z1 in knuckle_spans(1 - first)]
    return union([cylinder_z(x, y, KNUCKLE_R + .1, -9, 9), *slots])


def hinged(line: Line, metal: m3d.Manifold, towards: float, first: int) -> m3d.Manifold:
    """The end that lies `towards` along the line, with its knuckles, clear of the other side's, bored for the pin."""
    x, y = hinge_at(line)[:2]
    p, _, n = line.frame(line.hinge + towards * KNUCKLE_ROOT)
    metal = metal - union([cylinder_z(x, y, KNUCKLE_R + .3, z0 - KNUCKLE_GAP, z1 + KNUCKLE_GAP) for z0, z1 in knuckle_spans(1 - first)])
    metal = metal - union([cylinder_z(x, y, FLOWER_REACH, KNUCKLE_Z + .02, 14), cylinder_z(x, y, FLOWER_REACH, -14, -KNUCKLE_Z - .02)])
    for z0, z1 in knuckle_spans(first):
        foot = [cylinder_z(*(p + u * n)[:2], .6, z0, z1) for u in (-2.85, -.2)]       # past the inner edge of the head: short of it, a wedge stayed open. The row stays under the jaws; pin and wall stop it from being lower
        metal = metal + m3d.Manifold.batch_hull([cylinder_z(x, y, KNUCKLE_R, z0, z1), *foot])
    return metal - cylinder_z(x, y, PIN_HOLE / 2, -14, 14)


def filled(m: m3d.Manifold) -> m3d.Manifold:
    """Without the pockets a leaf shuts in over the skin, and without crumbs: the casting's outer skins only."""
    mesh = seats.manifold_to_trimesh(m.simplify(MERGE_MM))
    keep = [p for p in mesh.split(only_watertight=False) if p.volume > CRUMB_MM3]
    if len(keep) != 1:
        raise ValueError(f'a casting is {len(keep)} bodies: {[round(float(p.volume), 2) for p in keep]} mm3')
    return seats.trimesh_to_manifold(keep[0])


def closed(metal: m3d.Manifold, stones: list) -> m3d.Manifold:
    """The crevices where two sculpted forms meet, filled as far as no printer, investment or polish gets into them: 0.1 mm3
    a casting. What shows is set apart by drawing (CLEAR); these are the seams between twin heads and corners in the hollow."""
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=1, bangle=True)
    rooms = [crevices._room(s) for s in stones]
    return crevices.close_solid(metal, rooms, order, FINEST)[0]


def mirrored(m: m3d.Manifold) -> m3d.Manifold:
    return m.mirror((1, 0, 0))


def plain_span(line: Line):
    """(end of the arc's plain tube, start and end of the arm's plain tube)."""
    return line.hinge - ARC_NECK, line.hinge + ARM_NECK, LAST_NECK


def arc_casting(line: Line, walls: Walls) -> tuple[m3d.Manifold, list]:
    """The crown between the two hinges: (casting, stones)."""
    neck, _, _ = plain_span(line)
    ss = stations(0, neck + .3)
    rails = both(loft(line, ss, rail_section()) - loft(line, stations(-.0, neck + .5), cell_trough()) - dots(line, DOT_PITCH / 2, neck))
    lions_, caves = heads(line, neck, 1, HEAD_WALL, walls.floor)            # full in both versions: one looks into them past the hinge
    hollow = union([channel(line, 0, neck + .3, walls, walls.crown, (0, neck - FULL_BY)), caves - hinge_room(line, walls, 0)])
    half = hinged(line, union([rails, lions_]), -1, 0) - hollow
    metal, hollow = union([half, mirrored(half)]), hollow + mirrored(hollow)
    bars, rubies = ruby_cells(line, 0., CROWN_RUBIES, CROWN_PITCH, RUBY, True)
    plates, diamonds = lozenges(line, 0., *CROWN_LOZENGES)
    metal = union([metal, union([*bars, *plates]) - hollow])
    brows = [*brow_stones(line, neck, 1), *brow_stones(line, neck, 1, mirror=True)]
    metal, stones = set_in(metal, hollow, [*rubies, *diamonds, *brows])
    return closed(filled(metal), stones), stones


def cell_trough(low: float = FIELD, high: float = TOP + 1, wider: float = 0.) -> np.ndarray:
    """Between the rims along a rail, down to the gold field the rubies lie in."""
    a, b = RAIL_IN + RIM - wider, RAIL_OUT - RIM + wider
    return np.array([(high, a), (high, b), (low, b), (low, a)])


def blackened(part: str) -> m3d.Manifold:
    """Round the sunk gold beside the stones of 'arc', 'arm_left' or 'arm_right': the floors and the lower share of their
    walls. The bars and frames between them are rubbed bright."""
    line, high = Line(), BLACK_UP * (TOP - FIELD)
    _, s0, s1 = plain_span(line)
    crown = part == 'arc'
    mid, (count, pitch), lozenge = (0., (CROWN_RUBIES, CROWN_PITCH), CROWN_LOZENGES) if crown else ((s0 + s1) / 2, (ARM_RUBIES, ARM_PITCH), ARM_LOZENGES)
    start, end = outer_s(line, mid, np.array([-1, 1]) * count * pitch / 2)
    row = both(loft(line, stations(0. if crown else start, end), cell_trough(FIELD - .02, FIELD + high, .01)))
    plate = m3d.Manifold.extrude(lozenge_plan(lozenge[2])[1].offset(.01, m3d.JoinType.Round, 2., 32), .02 + high)
    at = outer_s(line, mid, (np.arange(lozenge[0]) - (lozenge[0] - 1) / 2) * lozenge[1])
    out = union([row, *([mirrored(row)] if crown else []), *(seats.place(plate, frame_on(line, s, LOZENGE_FLOOR - .02, 0., mirror=s < 0)) for s in at)])
    return mirrored(out) if part == 'arm_left' else out


def bright(stones: list) -> m3d.Manifold:
    """Round the beds of the white stones, plated white as the old ones lie on silver foil."""
    out = []
    for s in stones:
        up = np.array(s.direction)
        plan = m3d.CrossSection([export.girdle_outline(s, 160).tolist()]).offset(seats.FLAT_FIT + .02, m3d.JoinType.Round, 2., 96)
        out.append(seats.place(m3d.Manifold.extrude(plan, .06).translate((0, 0, -.03)), seats.frame_at(np.array(s.position) - AIR * up, up, np.array(s.x_axis))))
    return union(out)


def arm_casting(line: Line, walls: Walls, side: str) -> tuple[m3d.Manifold, list]:
    """One arm from its hinge to the lug of the chains: (casting, stones). side: 'right' | 'left'."""
    metal, stones = _arm(walls)
    if side == 'left':
        metal, stones = mirrored(metal), [_mirror_stone(s) for s in stones]
    return closed(filled(metal + lug(line, side)), stones), stones            # the lug's own crevices too


@lru_cache(2)
def _arm(walls: Walls) -> tuple[m3d.Manifold, list]:
    """The right arm without its lug."""
    line = Line()
    _, s0, s1 = plain_span(line)
    rails = both(loft(line, stations(s0 - .3, s1 + .3), rail_section()) - loft(line, stations(s0 - .5, s1 + .5), cell_trough())
                 - dots(line, s0 + .2, s1))
    first, cave = heads(line, s0, -1, walls.head, walls.floor)
    last, cave_2 = heads(line, s1, 1, walls.head, walls.floor)
    hollow = union([channel(line, s0 - .3, s1 + .3, walls, walls.under, (s0 + FULL_BY, s1 - FULL_BY)), cave - hinge_room(line, walls, 1), cave_2])
    metal = hinged(line, union([rails, first, last]), 1, 1) - hollow
    mid = (s0 + s1) / 2
    bars, rubies = ruby_cells(line, mid, ARM_RUBIES, ARM_PITCH, ARM_RUBY, False)
    plates, diamonds = lozenges(line, mid, *ARM_LOZENGES)
    count, pitch, half, _ = ARM_LOZENGES                 # where the outer ones run into the heads a slit was left at each side: filled
    for s, way, wide in zip(outer_s(line, mid, np.array([-1, 1]) * ((count - 1) / 2 * pitch + half)), (-1, 1), (1.05, .6)):
        root = m3d.Manifold.cube((1.5 if way > 0 else 1.1, 2 * wide, LOZENGE_TOP - LOZENGE_LOW - .15)).translate((-.8 if way > 0 else -.3, -wide, 0))
        plates.append(seats.place(root, frame_on(line, s, LOZENGE_LOW, 0.)))
    metal = union([metal, union([*bars, *plates]) - hollow])
    metal, stones = set_in(metal, hollow, [*rubies, *diamonds, *brow_stones(line, s0, -1), *brow_stones(line, s1, 1)])
    return filled(metal), stones


def _mirror_stone(s: export.Stone) -> export.Stone:
    flip = lambda v: (-v[0], v[1], v[2])
    return export.Stone(s.shape, s.size_mm, flip(s.position), flip(s.direction), s.setting, flip(s.x_axis),
                        material=s.material, extra=dict(s.extra))      # its outline too, or a pear is delivered as an oval


def lug(line: Line, side: str) -> m3d.Manifold:
    """The pierced eye at an arm's end for the chains' bar, tied to the capped end of the arm."""
    x, y = ARM_END[side]
    p, _, n = line.frame(line.length - 2.8)
    if side == 'left':
        p, n = (v * np.array([-1.0, 1, 1]) for v in (p, n))
    eye = union([cylinder_z(x, y, LUG_R, -LUG_Z + .4, LUG_Z - .4), cylinder_z(x, y, LUG_R - .4, -LUG_Z, LUG_Z)])
    foot = union([m for u in (-3.4, .75) for m in (cylinder_z(*(p + u * n)[:2], .8, -LUG_Z + .4, LUG_Z - .4), cylinder_z(*(p + u * n)[:2], .4, -LUG_Z, LUG_Z))])          # over the foot of the last head too, and clear of the beads under its chin
    return m3d.Manifold.batch_hull([eye, foot]) - cylinder_z(x, y, LUG_HOLE / 2, -10, 10)


def bud(centre, radius: float, count: int = 8) -> list[m3d.Manifold]:
    """A flower seen from above, a fluted bud from the side (photo _5): ribs that fall from a small bead to the rim."""
    c, out = np.array(centre, float), []
    for k in range(count):
        a = 2 * math.pi * k / count
        rib = [ball(c + (radius * f * math.cos(a), radius * f * math.sin(a), z), w) for f, z, w in ((.22, .85, .9), (.62, .55, 1.05), (.92, .0, 1.1))]
        out += [m3d.Manifold.batch_hull(rib[:2]), m3d.Manifold.batch_hull(rib[1:])]
    core = m3d.Manifold.cylinder(1.3, .8 * radius, .3 * radius, 96).translate(tuple(c + (0, 0, -.4)))          # without it the ribs shut in a hollow
    return [*out, core, ball(c + (0, 0, 1.25), .95)]


def petals(centre, radius: float, count: int = 8) -> list[m3d.Manifold]:
    """A flower's petals in the plane across Z: broad and flat, with a blunt point (photo: eight, 3.3 mm over all)."""
    c = np.array(centre, float)
    out = []
    for k in range(count):
        a = 2 * math.pi * k / count
        d = np.array([math.cos(a), math.sin(a), 0])
        out.append(m3d.Manifold.batch_hull([ball(c + radius * f * d, w) for f, w in ((.35, .8), (.75, 1.2), (1.0, .8))]))
    return out


def screw(x: float, y: float, start: float, end: float, plain: float, d: float, pitch: float) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(pin along Z with a thread at `end`, the threaded hole it turns in): `plain` mm from `start` are smooth."""
    long, deep = math.copysign(.2, end - start), .61 * pitch
    pin = rods.threaded_post(d, start, end, pitch, deep, plain)
    hole = rods.threaded_post(d + 2 * THREAD_PLAY, start, end + long, pitch, deep, plain)
    return tuple(seats.trimesh_to_manifold(m).translate((float(x), float(y), 0)) for m in (pin, hole))


def hinge_pin(line: Line, side: str) -> tuple[m3d.Manifold, m3d.Manifold, m3d.Manifold]:
    """(wire, front flower, back flower). The front flower is cast with a blind hole and soldered on the wire; the two go in from
    the front; the back flower, flat, goes over the wire's end, which is peened on it as the flower's middle. A riveted hinge:
    nothing to work loose, and the pin still turns."""
    x, y = hinge_at(line)[:2] * ((-1 if side == 'left' else 1), 1)
    face = KNUCKLE_Z + .34                                   # cast in one go with nothing touching: 0.3
    wire_ = cylinder_z(x, y, PIN_D / 2, -FLOWER_Z - .1, PIN_TOP)
    front = union([cylinder_z(x, y, 1.56, face, FLOWER_Z - .25), *bud((x, y, FLOWER_Z), 1.6)])
    peened = m3d.Manifold.cylinder(PEENED[1], PEENED[0] / 2, PEENED[0] / 2 - .2, 72).mirror((0, 0, 1)).translate((x, y, -FLOWER_Z - .02))
    round_ = lambda r, k: (x + r * math.cos(k * math.pi / 4), y + r * math.sin(k * math.pi / 4))
    back = union([cylinder_z(x, y, 1.75, -FLOWER_Z, -face), *(cylinder_z(*round_(1.65, k), .6, -FLOWER_Z, -face) for k in range(8))])
    return (union([wire_, peened]), front - cylinder_z(x, y, PIN_D / 2 + SOLDER_MM, face - 1, PIN_TOP + SOLDER_MM),
            back - cylinder_z(x, y, PIN_HOLE / 2, -14, 0))
