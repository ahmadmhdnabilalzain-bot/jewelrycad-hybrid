"""The rigid part of the bangle: the crown, two hinged arms, their lion heads (lions.py), hinge pins and stones.

Frame (mm): X right and Y up in the photo, Z towards the viewer, origin mid-way between the hinges' x and the piece's
height; the photo plane is z = 0. A section is (u, w): u radial, away from the wrist; w along the wrist (= Z).
Crown and arms are two hollow rails side by side, open towards the wrist, a row of rubies in cells on the outer face of
each, tied by lozenges with a diamond each and by a pair of lion heads at every end (museum views 19.111.2_1, _5, _6).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import export
import lions
import manifold3d as m3d
import numpy as np
import seats
from bench import rods
from scipy.interpolate import CubicSpline
from bench.solids import CRUMB_MM3
from bench.solids import joined as union

# The centre line of the right half, read on the photo: crown, hinge, arm, arm's end (mm)
PATH = ((0.0, 36.0), (8.0, 35.1), (15.5, 32.9), (21.5, 29.2), (26.0, 24.6), (27.6, 22.2), (29.7, 17.3),
        (30.9, 11.0), (30.8, 5.5), (29.3, 1.3), (27.0, -1.7))
HINGE_POINT = 5                      # index of the hinge in PATH
ARM_END = {'right': (26.5, -1.7), 'left': (-27.6, -1.7)}  # where the chains' end bar passes (photo)

COLLAR = lions.LENGTH                # length of a head along the path (photo)
HINGE_GAP = 2.05                     # from the hinge axis to each end face
RAIL_IN, RAIL_OUT = 2.9, 7.9         # the two rails, along the wrist: 5 wide, 5.8 apart (photo _1: 170, 210, 170 px)
TOP, FLOOR, BOTTOM = 3.75, 3.45, -3.75   # u of the cells' rims, of their floor, and of the edge at the wrist
RIDGE = ((3.75, 0.), (1.05, 0.), (.72, .3), (.4, .3), (.05, 0.), (-2.9, -.2), (-3.75, -.75))   # flank: (u, out)
DOT_D, DOT_PITCH, DOT_DEEP = .42, .66, .16               # the punched dots beside the ridge and at the wrist edge
DOTS_U = ((-.12, -.01), (-2.5, -.17))                    # (u, the flank's own out there)
RIM = .42                                                # rims along the cells and bars between them
RUBY = (4.0, 3.0)
CROWN_RUBIES, CROWN_PITCH = 9, 5.36                      # a row; pitch along the outer face
ARM_RUBIES, ARM_PITCH = 2, 3.4                           # there the stones lie across the rail
COLLET = .36                                             # a ruby's wall, inside its cell
CROWN_LOZENGES, ARM_LOZENGES = (10, 5.1, 2.65, 2.8), (2, 4.0, 2.15, 2.4)     # count, pitch, half length, stone
LOZENGE_W, LOZENGE_TOP, LOZENGE_LOW = 3.1, 3.7, 2.2
PEAR_WALL, PEAR_TOP = .45, 4.5                           # the brow stone's wall and the u of its lip
KNUCKLE_R, PIN_D, PIN_HOLE = 2.0, 2.0, 2.21              # knowledge/decisions/settings#hinge_wall_and_pin
PITCH, BAR_PIN_D, BAR_PITCH, THREAD_PLAY = .4, 1.2, .25, .04     # M2 and M1.2 coarse; room round the thread, a side
KNUCKLE_Z, KNUCKLES, KNUCKLE_GAP = 7.8, 6, .3            # photo _5: six knuckles across the width
FLOWER_Z, FLOWER_REACH = 8.75, 2.3                       # 20 mm over both flower heads; the hollow they stand in
LUG_R, LUG_Z, LUG_HOLE = 1.75, 3.0, 1.5
END_STOP = 2.2                       # the arm's last head stops this far short of the end bar
MERGE_MM = 0.001                        # facets that leave the skin by less are merged: a lighter, faster file


@dataclass(frozen=True)
class Walls:
    side: float                      # a rail's flanks
    under: float                     # below the cells' floor
    head: float                      # a head's flanks and top, under its relief


WALLS = {'standard': Walls(.9, .75, 1.2), 'light': Walls(.65, .6, 1.0)}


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


def rail_hollow(walls: Walls) -> np.ndarray:
    top, lo, hi = FLOOR - walls.under, RAIL_IN + walls.side, RAIL_OUT - walls.side
    return np.array([(top, lo + .3), (top, hi - .3), (top - .3, hi), (0, hi), (-2.9, hi - .2), (-3.75, hi - .55), (-8, hi - .55),
                     (-8, lo + .55), (-3.75, lo + .55), (-2.9, lo + .2), (0, lo), (top - .3, lo)])


def head_hollow(walls: Walls) -> np.ndarray:
    top, lo, hi = TOP - walls.head, .5, 2 * lions.HALF_W - .08 - walls.head
    return np.array([(top, lo + .8), (top, hi - .8), (top - .8, hi), (-3.0, hi), (-8, hi), (-8, lo), (-3.0, lo), (top - .8, lo)])


def both(m: m3d.Manifold) -> m3d.Manifold:
    """With its twin on the other side of the middle."""
    return m + m.mirror((0, 0, 1))


def heads(line: Line, neck: float, nose: float) -> m3d.Manifold:
    """The pair of lion heads from the neck ring at s = neck to the end face at s = nose."""
    way = math.copysign(1.0, nose - neck)

    def place(a, uw):
        out = np.empty((len(uw), 3))
        a = np.broadcast_to(a, len(uw))
        for v in np.unique(a) if len(np.unique(a)) < 3 else [None]:
            pick = slice(None) if v is None else a == v
            s = neck + way * a[pick]
            if v is None:
                grid = np.linspace(s.min(), s.max(), 24)
                frames = [line.frame(g) for g in grid]
                p, n = (np.stack([np.interp(s, grid, [f[k][i] for f in frames]) for i in range(3)], -1) for k in (0, 2))
            else:
                p, _, n = line.frame(float(s[0]))
            out[pick] = p + uw[pick, :1] * n + uw[pick, 1:] * np.array([0., 0., 1.])
        return out

    return union([skin(lions.rings(place, side), 'lion') for side in (1, -1)])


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


def _stone(shape: str, size: tuple, frame: np.ndarray, level: float, material: str) -> export.Stone:
    at = frame[:3, 3] + frame[:3, 2] * level
    return export.Stone(shape, size, tuple(map(float, at)), tuple(map(float, frame[:3, 2])), 'bezel',
                        tuple(map(float, frame[:3, 0])), material=material)


def cabochon(line: Line, s: float, w: float, size: tuple, wall: float, material: str, top: float = TOP, along: bool = True) -> Seat:
    hold = seats.CABOCHON_IN_BEZEL * export.CABOCHON_DOME * size[1]
    frame = frame_on(line, s, top - hold, w, along, mirror=s < 0)
    rim = seats.stone_rim('cabochon', *size, frame, (wall, wall))
    return Seat(union(rim.bases), union(seats.cabochon_seat(*size, frame, stone_type='cz').cutters),
                _stone('cabochon', size, frame, 0., material))


def ruby_cells(line: Line, mid: float, count: int, pitch: float, along: bool) -> tuple[list, list[Seat]]:
    """(bars between the cells, seats) of both rows."""
    at = outer_s(line, mid, (np.arange(count) - (count - 1) / 2) * pitch)
    bars, seats_ = [], []
    for s in outer_s(line, mid, (np.arange(count + 1) - count / 2) * pitch):
        bar = m3d.Manifold.cube((RIM, RAIL_OUT - RAIL_IN - .1, 1.0), center=True)
        bars.append(both(seats.place(bar, frame_on(line, s, TOP - .5, (RAIL_IN + RAIL_OUT) / 2, mirror=s < 0))))
    for w in ((RAIL_IN + RAIL_OUT) / 2, -(RAIL_IN + RAIL_OUT) / 2):
        seats_ += [cabochon(line, s, w, RUBY, COLLET, 'ruby_cz', along=along) for s in at]
    return bars, seats_


def lozenges(line: Line, mid: float, count: int, pitch: float, half: float, stone: float) -> tuple[list, list[Seat]]:
    """(plates that bridge the rails corner to corner, their seats)."""
    plates, seats_ = [], []
    outline = m3d.CrossSection([[(half, 0), (0, LOZENGE_W), (-half, 0), (0, -LOZENGE_W)]]).offset(.12, m3d.JoinType.Round, 2., 32)
    for s in outer_s(line, mid, (np.arange(count) - (count - 1) / 2) * pitch):
        frame = frame_on(line, s, LOZENGE_LOW, 0., mirror=s < 0)
        plates.append(seats.place(m3d.Manifold.extrude(outline, LOZENGE_TOP - LOZENGE_LOW), frame))
        seats_.append(cabochon(line, s, 0., (stone, stone), .4, 'cz', top=LOZENGE_TOP + .12))
    return plates, seats_


def brow_stones(line: Line, neck: float, nose: float, mirror: bool = False) -> list[Seat]:
    """The pear on each of a pair's brows, its point towards the rail."""
    way = math.copysign(1.0, nose - neck)
    out = []
    for w in (lions.HALF_W - .08, -lions.HALF_W + .08):
        rim_top = seats.stone_rim('pear', *lions.PEAR, np.eye(4), (PEAR_WALL, .25)).meta['top']
        p, t, n = line.frame(neck + way * lions.PEAR_A)
        if mirror:
            p, t, n = (v * np.array([-1.0, 1, 1]) for v in (p, t, n))
        frame = seats.frame_at(p + (PEAR_TOP - rim_top) * n + np.array([0, 0, w]), n, -way * t)
        rim = seats.stone_rim('pear', *lions.PEAR, frame, (PEAR_WALL, .25))
        cut = seats.fancy_seat('pear', *lions.PEAR, frame, 1.6, stone_type='cz')
        out.append(Seat(union(rim.bases), union(cut.cutters),
                        _stone('pear', lions.PEAR, frame, seats.girdle_level('pear', lions.PEAR[1]), 'cz')))
    return out


def set_in(metal: m3d.Manifold, hollow: m3d.Manifold, seats_: list[Seat]) -> tuple[m3d.Manifold, list]:
    """The metal with every stone's wall added (none of it in the hollow) and its seat cut."""
    metal = union([metal, union([x.boss for x in seats_]) - hollow])
    return metal - union([x.cut for x in seats_]), [x.stone for x in seats_]


# ------------------------------------------------------------------------------------------------ the three castings

def hinge_at(line: Line):
    return line.frame(line.hinge)[0]


def knuckle_spans(first: int) -> list[tuple[float, float]]:
    """(z0, z1) of every second knuckle, from the `first`."""
    wide = 2 * KNUCKLE_Z / KNUCKLES
    return [(-KNUCKLE_Z + k * wide + (KNUCKLE_GAP / 2 if k else 0), -KNUCKLE_Z + (k + 1) * wide - (KNUCKLE_GAP / 2 if k < KNUCKLES - 1 else 0))
            for k in range(first, KNUCKLES, 2)]


def hinged(line: Line, metal: m3d.Manifold, towards: float, first: int) -> m3d.Manifold:
    """The end that lies `towards` along the line, with its knuckles, clear of the other side's, bored for the pin."""
    x, y = hinge_at(line)[:2]
    p, _, n = line.frame(line.hinge + towards * (HINGE_GAP + .5))
    metal = metal - union([cylinder_z(x, y, KNUCKLE_R + .3, z0 - .2, z1 + .2) for z0, z1 in knuckle_spans(1 - first)])
    metal = metal - union([cylinder_z(x, y, FLOWER_REACH, KNUCKLE_Z + .02, 14), cylinder_z(x, y, FLOWER_REACH, -14, -KNUCKLE_Z - .02)])
    for z0, z1 in knuckle_spans(first):
        foot = [cylinder_z(*(p + u * n)[:2], .6, z0, z1) for u in (-1.6, 1.6)]
        metal = metal + m3d.Manifold.batch_hull([cylinder_z(x, y, KNUCKLE_R, z0, z1), *foot])
    return metal - cylinder_z(x, y, PIN_HOLE / 2, -14, 14)


def filled(m: m3d.Manifold) -> m3d.Manifold:
    """Without the pockets a leaf shuts in over the skin, and without crumbs: the casting's outer skins only."""
    mesh = seats.manifold_to_trimesh(m.simplify(MERGE_MM))
    keep = [p for p in mesh.split(only_watertight=False) if p.volume > CRUMB_MM3]
    if len(keep) != 1:
        raise ValueError(f'a casting is {len(keep)} bodies: {[round(float(p.volume), 2) for p in keep]} mm3')
    return seats.trimesh_to_manifold(keep[0])


def mirrored(m: m3d.Manifold) -> m3d.Manifold:
    return m.mirror((1, 0, 0))


def plain_span(line: Line):
    """(end of the arc's plain tube, start and end of the arm's plain tube)."""
    return (line.hinge - HINGE_GAP - COLLAR,
            line.hinge + HINGE_GAP + COLLAR,
            line.length - END_STOP - COLLAR)


def arc_casting(line: Line, walls: Walls) -> tuple[m3d.Manifold, list]:
    """The crown between the two hinges: (casting, stones)."""
    neck, _, _ = plain_span(line)
    end = line.hinge - HINGE_GAP
    ss = stations(0, neck + .3)
    rails = both(loft(line, ss, rail_section()) - loft(line, stations(-.0, neck + .5), cell_trough()) - dots(line, DOT_PITCH / 2, neck))
    hollow = both(union([loft(line, stations(0, neck + .6), rail_hollow(walls)),
                         loft(line, stations(neck + .35, end - 1.0), head_hollow(walls))]))
    half = hinged(line, union([rails, heads(line, neck, end)]), -1, 0) - hollow
    metal, hollow = union([half, mirrored(half)]), hollow + mirrored(hollow)
    bars, rubies = ruby_cells(line, 0., CROWN_RUBIES, CROWN_PITCH, True)
    plates, diamonds = lozenges(line, 0., *CROWN_LOZENGES)
    metal = union([metal, union([*bars, *plates]) - hollow])
    brows = [*brow_stones(line, neck, end), *brow_stones(line, neck, end, mirror=True)]
    metal, stones = set_in(metal, hollow, [*rubies, *diamonds, *brows])
    return filled(metal), stones


def cell_trough() -> np.ndarray:
    """Between the rims along a rail, down to the cells' floor."""
    return np.array([(TOP + 1, RAIL_IN + RIM), (TOP + 1, RAIL_OUT - RIM), (FLOOR, RAIL_OUT - RIM), (FLOOR, RAIL_IN + RIM)])


def arm_casting(line: Line, walls: Walls, side: str) -> tuple[m3d.Manifold, list]:
    """One arm from its hinge to the lug of the chains: (casting, stones). side: 'right' | 'left'."""
    _, s0, s1 = plain_span(line)
    start, stop = line.hinge + HINGE_GAP, line.length - END_STOP
    rails = both(loft(line, stations(s0 - .3, s1 + .3), rail_section()) - loft(line, stations(s0 - .5, s1 + .5), cell_trough())
                 - dots(line, s0 + .2, s1))
    hollow = both(union([loft(line, stations(s0 - .6, s1 + .6), rail_hollow(walls)),
                         loft(line, stations(start + 1.0, s0 - .35), head_hollow(walls)),
                         loft(line, stations(s1 + .35, stop - 1.0), head_hollow(walls))]))
    metal = hinged(line, union([rails, heads(line, s0, start), heads(line, s1, stop)]), 1, 1) - hollow
    mid = float(np.mean(outer_s(line, s0, [0, 6.95])))
    bars, rubies = ruby_cells(line, mid, ARM_RUBIES, ARM_PITCH, False)
    plates, diamonds = lozenges(line, mid, *ARM_LOZENGES)
    metal = union([metal, union([*bars, *plates]) - hollow])
    metal, stones = set_in(metal, hollow, [*rubies, *diamonds, *brow_stones(line, s0, start), *brow_stones(line, s1, stop)])
    if side == 'left':
        metal = mirrored(metal)
        stones = [_mirror_stone(s) for s in stones]
    return filled(metal + lug(line, side)), stones


def _mirror_stone(s: export.Stone) -> export.Stone:
    flip = lambda v: (-v[0], v[1], v[2])
    return export.Stone(s.shape, s.size_mm, flip(s.position), flip(s.direction), s.setting, flip(s.x_axis),
                        material=s.material)


def lug(line: Line, side: str) -> m3d.Manifold:
    """The pierced eye at an arm's end for the chains' bar, tied to the capped end of the arm."""
    x, y = ARM_END[side]
    p, _, n = line.frame(line.length - END_STOP - .6)
    if side == 'left':
        p, n = (v * np.array([-1.0, 1, 1]) for v in (p, n))
    eye = cylinder_z(x, y, LUG_R, -LUG_Z, LUG_Z)
    foot = union([cylinder_z(*(p + u * n)[:2], .8, -LUG_Z, LUG_Z) for u in (-1.2, 1.2)])
    return m3d.Manifold.batch_hull([eye, foot]) - cylinder_z(x, y, LUG_HOLE / 2, -10, 10)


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
    """(pin with a thread at both ends, front flower, back flower): the flowers are the nuts that keep it in."""
    x, y = hinge_at(line)[:2] * ((-1 if side == 'left' else 1), 1)
    ends = [screw(x, y, 0., way * (FLOWER_Z + .3), KNUCKLE_Z + .1, PIN_D, PITCH) for way in (1, -1)]
    pin = union([ends[0][0], ends[1][0], cylinder_z(x, y, PIN_D / 2, -1, 1)])
    heads_ = []
    for way, (_, hole) in zip((1, -1), ends):
        z = way * FLOWER_Z
        inner, outer = sorted((way * (KNUCKLE_Z + .12), z))
        heads_.append(union([cylinder_z(x, y, 1.45, inner, outer), ball((x, y, z + way * .35), 2.1), *petals((x, y, z), 1.55)]) - hole)
    return pin, heads_[0], heads_[1]
