"""The rigid part of the bangle: the crown arc, two hinged arms, their collars, pins and the outer-face stones.

Frame (mm): X right and Y up in the photo, Z towards the viewer, origin mid-way between the hinges' x and the piece's
height; the photo plane is z = 0. A section is (u, w): u radial, away from the wrist; w along the wrist (= Z).
Everything is built as exact manifold solids: lofts along the centre line, beads and leaf wires on their skin.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
from scipy.interpolate import CubicSpline

import export
import seats

# The centre line of the right half, read on the photo: crown, hinge, arm, arm's end (mm)
PATH = ((0.0, 36.0), (8.0, 35.1), (15.5, 32.9), (21.5, 29.2), (26.0, 24.6), (27.6, 22.2), (29.7, 17.3),
        (30.9, 11.0), (30.8, 5.5), (29.3, 1.3), (27.0, -1.7))
HINGE_POINT = 5                      # index of the hinge in PATH
ARM_END = {'right': (26.5, -1.7), 'left': (-27.6, -1.7)}  # where the chains' end bar passes (photo)

HALF_H, HALF_W = 3.75, 6.5           # section of the plain tube: radial and along the wrist (photo; 20 mm over the pins)
DOME_FROM = 0.7                      # u where the flat side face turns into the domed outer face
CORNER = 1.1                         # radius of the inner corners
RAILS_U = (-2.45, 0.7)               # beaded rails on both side faces (photo: two dotted lines)
BEAD_D, BEAD_PITCH, BEAD_SINK = 0.55, 0.75, 0.08
COLLAR = 7.6                         # length of a collar along the path (photo)
HINGE_GAP = 2.05                     # from the hinge axis to each end face
KNUCKLE_R, PIN_D, PIN_HOLE = 1.75, 1.2, 1.5
KNUCKLE_Z = 6.0                      # the knuckles fill |z| < this
FLOWER_Z = 8.6                       # middle of a pin's flower head: 20 mm over both heads
LUG_R, LUG_Z, LUG_HOLE = 1.75, 3.0, 1.5
END_STOP = 2.2                       # the arm's last collar stops this far short of the end bar
STONE_D = 3.0                        # outer-face cabochons (read as red domes on the outer edge)
BEZEL = 0.55
CRUMB_MM3 = 0.05
MERGE_MM = 0.0003                        # facets that leave the skin by less are merged: a lighter, faster file
SECTION_POINTS = 440                     # round a section: 0.09 mm facets, for the printer's detail bar
PETALS, LEAF_HIGH, LEAF_CURL = 6, 0.95, 0.55     # photo: broad pointed petals in deep relief, tips flaring
CROWN_BEAD_D = 0.7                       # the crown's outer face: a grain line (photo: a fine grainy edge, no stones)


@dataclass(frozen=True)
class Walls:
    side: float
    outer: float


WALLS = {'standard': Walls(0.9, 1.0), 'light': Walls(0.6, 0.7)}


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
    tri = np.concatenate([np.stack([a, b, b + n], -1).reshape(-1, 3), np.stack([a, b + n, a + n], -1).reshape(-1, 3),
                          np.c_[np.full(n, m * n), (j + 1) % n, j],
                          np.c_[np.full(n, m * n + 1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n]]).astype(np.uint32)
    for faces in (tri, tri[:, ::-1]):
        solid = m3d.Manifold(m3d.Mesh(np.asarray(verts, np.float32), np.ascontiguousarray(faces)))
        if solid.status() == m3d.Error.NoError and solid.volume() > 0:
            return solid
    raise ValueError(f'{what}: the rings do not close to a solid')


def union(parts) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean(list(parts), m3d.OpType.Add)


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


# ------------------------------------------------------------------------------------------------ the section

def _arc(cu, cw, r, a0, a1, n):
    a = np.linspace(a0, a1, n)
    return np.c_[cu + r * np.cos(a), cw + r * np.sin(a)]


def section(half_h: float = HALF_H, half_w: float = HALF_W, corner: float = CORNER, dome_from: float = DOME_FROM):
    """Closed outline (n, 2) of (u, w), counter-clockwise: flat inner face, flat side faces, domed outer face."""
    lo = -half_h + corner
    dome = half_h - dome_from
    a = np.linspace(-math.pi / 2, math.pi / 2, 121)
    crown = np.c_[dome_from + dome * np.cos(a) ** .8, half_w * np.sin(a)]
    return _even(np.concatenate([
        _arc(lo, -half_w + corner, corner, math.pi, 1.5 * math.pi, 48),     # inner corner at -w
        crown,
        _arc(lo, half_w - corner, corner, .5 * math.pi, math.pi, 48),       # inner corner at +w
    ]), SECTION_POINTS)


def _even(outline: np.ndarray, count: int) -> np.ndarray:
    """A closed outline as `count` evenly spaced points: flat sides must follow a collar's lobes too."""
    closed = np.r_[outline, outline[:1]]
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    s = np.linspace(0, at[-1], count, endpoint=False)
    return np.c_[np.interp(s, at, closed[:, 0]), np.interp(s, at, closed[:, 1])]


def loft(line: Line, stations, outline_at) -> m3d.Manifold:
    """outline_at(s) -> (n, 2) section (same n everywhere); ends capped flat."""
    rings = []
    for s in stations:
        p, _, out = line.frame(s)
        uw = outline_at(s)
        rings.append(p + uw[:, :1] * out + uw[:, 1:] * np.array([0.0, 0.0, 1.0]))
    return skin(rings, f'loft from s={stations[0]:.1f} to {stations[-1]:.1f}')


def stations(s0: float, s1: float, step: float = .25):
    return np.linspace(s0, s1, max(2, int(math.ceil(abs(s1 - s0) / step)) + 1))


# ------------------------------------------------------------------------------------------------ collars

class Collar:
    """A lotus collar: rope ring against the plain tube (t = 0), a bulb, a waist and a flared, scalloped lip (t = 1)."""

    KNOTS_T = (0.0, .12, .34, .60, .84, .95, 1.0)
    KNOTS_K = (1.03, 1.09, 1.15, 1.09, 1.13, 1.10, 1.02)

    def __init__(self, line: Line, s_ring: float, s_lip: float):
        self.line, self.s_ring, self.s_lip = line, s_ring, s_lip
        self._k = CubicSpline(self.KNOTS_T, self.KNOTS_K, bc_type='natural')
        base = section()
        self.base = base
        steps = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[base, base[:1]], axis=0), axis=1))]
        self._q = steps / steps[-1]

    def swell(self, t: float) -> float:
        """How much wider than the tube the collar is at t."""
        return float(self._k(t))

    def s(self, t: float) -> float:
        return self.s_ring + (self.s_lip - self.s_ring) * t

    def outline(self, t: float, points: np.ndarray | None = None) -> np.ndarray:
        uw = self.base if points is None else points
        phi = np.arctan2(uw[:, 1], uw[:, 0])
        lobes = 1 + .0 * np.clip((t - .55) / .35, 0, 1) * np.cos(8 * phi)
        return uw * (float(self._k(t)) * lobes)[:, None]

    def skin(self, t: float, q: float, lift: float = 0.0) -> np.ndarray:
        """The point on the collar's skin at t and a fraction q round the section."""
        closed = np.r_[self.base, self.base[:1]]
        uw = np.array([np.interp(q % 1, self._q, closed[:, i]) for i in (0, 1)])[None]
        uw = self.outline(t, uw)[0]
        uw = uw * (1 + lift / np.linalg.norm(uw))
        p, _, out = self.line.frame(self.s(t))
        return p + uw[0] * out + uw[1] * np.array([0.0, 0.0, 1.0])

    def q_near(self, u: float, w: float) -> float:
        return float(self._q[np.argmin(np.linalg.norm(self.base - (u, w), axis=1))])

    def body(self) -> m3d.Manifold:
        ss = np.sort(stations(self.s_ring, self.s_lip, .1))
        return loft(self.line, ss, lambda s: self.outline((s - self.s_ring) / (self.s_lip - self.s_ring)))

    def ornament(self) -> list[m3d.Manifold]:
        out = [rope(lambda q: self.skin(.04, q, .1), 58, 1.15), rope(lambda q: self.skin(.14, q, 0), 64, .7)]
        for k in range(PETALS):                     # one row of broad petals, a short sepal in each gap
            for turn, t0, t1, half in ((.0, .08, 1.04, .43), (.5, .50, .98, .17)):
                q = (k + turn) / PETALS
                if self.u_at(q) > -HALF_H + .8:     # none against the wrist
                    out += [self.leaf(q, t0, t1, half / PETALS)]
        return out

    def u_at(self, q: float) -> float:
        closed = np.r_[self.base, self.base[:1]]
        return float(np.interp(q % 1, self._q, closed[:, 0]))

    def leaf(self, q: float, t0: float, t1: float, half: float) -> m3d.Manifold:
        """A thick pointed petal on the skin: midrib and raised rim with a groove between, tip curling out."""
        f = np.linspace(0, 1, 60)                   # stations close enough for the petal's curve to stay smooth
        t = t0 + (t1 - t0) * f
        wide = half * np.maximum(np.sin(math.pi * (.16 + .84 * f)), .05) ** .85
        high = LEAF_HIGH * np.sin(math.pi * (.12 + .6 * f)) ** .7 + LEAF_CURL * f ** 4
        x = np.sin(np.linspace(-math.pi / 2, math.pi / 2, 81))       # close at the edges, where it drops
        profile = (1 - x ** 8) * (.45 + .55 * np.cos(math.pi * x) ** 2)
        rings = []
        for a, w, h in zip(t, wide, high):
            top = [self.skin(a, q + u * w, .05 + h * y) for u, y in zip(x, profile)]
            side = lambda u: [self.skin(a, q + u * w, z) for z in np.linspace(.05, -.35, 8)[1:-1]]   # short edges
            under = [self.skin(a, q + u * w, -.35) for u in x[::-1]]
            rings.append(np.array(top + side(1) + under + side(-1)[::-1]))
        return skin(rings, 'petal')


def _even3(corners: np.ndarray, count: int) -> np.ndarray:
    """A closed polygon in space as `count` points, the same number on each side."""
    f = np.linspace(0, 1, count // len(corners), endpoint=False)[:, None]
    return np.concatenate([a + (b - a) * f for a, b in zip(corners, np.roll(corners, -1, 0))])


def rope(point_at, count: int, diameter: float) -> m3d.Manifold:
    """A rope ring: beads touching along a closed path."""
    return union([ball(point_at(i / count), diameter) for i in range(count)])


def rails(line: Line, s0: float, s1: float) -> list[m3d.Manifold]:
    """Beaded rails on both side faces from s0 to s1."""
    out = []
    for s in np.arange(s0, s1, BEAD_PITCH):
        p, _, n = line.frame(s)
        for u in RAILS_U:
            for w in (-HALF_W, HALF_W):
                at = p + u * n + np.array([0, 0, w - math.copysign(BEAD_SINK, w)])
                out.append(ball(at, BEAD_D))
    return out


def crown_grain(line: Line, s1: float) -> list[m3d.Manifold]:
    out = []
    for s in np.arange(CROWN_BEAD_D / 2, s1, CROWN_BEAD_D * 1.1):
        p, _, n = line.frame(s)
        out.append(ball(p + HALF_H * n, CROWN_BEAD_D))
    return out


# ------------------------------------------------------------------------------------------------ hollow and stones

def cavity(line: Line, s0: float, s1: float, walls: Walls, collars=()) -> m3d.Manifold:
    """The open back: the tube hollowed from the wrist side. Under a collar the hollow swells with it, so that a
    collar is a shell of the tube's own wall and no heavy ring that would shrink and tear the thin wall beside it."""
    inner = section(HALF_H - walls.outer, HALF_W - walls.side, .6, DOME_FROM)
    opening = inner[:, 0] < -HALF_H + walls.outer + .7

    def outline(s: float) -> np.ndarray:
        uw = inner.copy()
        for c in collars:
            t = (s - c.s_ring) / (c.s_lip - c.s_ring)
            if 0 <= t <= 1:
                uw = uw * max(1.0, float(c.swell(t)))
        uw[opening, 0] = -HALF_H - 4.0
        return uw

    return loft(line, stations(s0, s1, .1), outline)


@dataclass(frozen=True)
class Seat:
    boss: m3d.Manifold
    cut: m3d.Manifold
    stone: export.Stone


def seat_at(line: Line, s: float, mirror: bool = False) -> Seat:
    """A bezel boss on the outer face at s with its cabochon seat."""
    p, t, n = line.frame(abs(s))
    if mirror:
        p, t, n = (v * np.array([-1.0, 1, 1]) for v in (p, t, n))
    top = p + n * (HALF_H + BEZEL - .35)
    frame = seats.frame_at(top, n, t)
    boss = m3d.Manifold.cylinder(2.0, STONE_D / 2 + BEZEL + .15, STONE_D / 2 + .5, segments(STONE_D + 2))
    boss = seats.place(boss.translate((0, 0, -1.6)), frame)
    cut = seats.cabochon_seat(STONE_D, STONE_D, frame, .55, 'cz')
    stone = export.Stone('cabochon', (STONE_D, STONE_D), tuple(float(v) for v in top), tuple(float(v) for v in n),
                         'bezel', tuple(float(v) for v in t), material='ruby_cz')
    return Seat(boss, union(cut.cutters), stone)


# ------------------------------------------------------------------------------------------------ the three castings

def hinge_at(line: Line):
    return line.frame(line.hinge)[0]


def knuckle(line: Line, towards: float, z0: float, z1: float) -> m3d.Manifold:
    """A knuckle on the hinge axis with its web into the end that lies `towards` along the line."""
    h = hinge_at(line)
    p, _, n = line.frame(line.hinge + towards * (HINGE_GAP + .8))
    barrel = cylinder_z(h[0], h[1], KNUCKLE_R, z0, z1)
    foot = union([cylinder_z(*(p + u * n)[:2], 1.3, z0, z1) for u in (-1.2, 1.2)])
    return m3d.Manifold.batch_hull([barrel, foot])


def pin_hole(line: Line) -> m3d.Manifold:
    h = hinge_at(line)
    return cylinder_z(h[0], h[1], PIN_HOLE / 2, -12, 12)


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
    s_plain, _, _ = plain_span(line)
    end = line.hinge - HINGE_GAP
    collar = Collar(line, s_plain, end)
    half = [loft(line, stations(0, s_plain + .3), lambda s: section()), collar.body(), *collar.ornament(),
            *rails(line, BEAD_PITCH / 2, s_plain - .3), *crown_grain(line, s_plain - .3)]
    half = union(half)
    hollow = cavity(line, 0, end - 1.0, walls, [collar])
    # the collar's inner face and lip must stay clear of the arm and its knuckle
    half = half - hollow
    knuckles = union([knuckle(line, -1, 2.3, KNUCKLE_Z), knuckle(line, -1, -KNUCKLE_Z, -2.3)])
    half = (half + knuckles) - cylinder_z(*hinge_at(line)[:2], KNUCKLE_R + .35, -2.3, 2.3) - pin_hole(line)
    return filled(union([half, mirrored(half)])), []


def arm_casting(line: Line, walls: Walls, side: str) -> tuple[m3d.Manifold, list]:
    """One arm from its hinge to the lug of the chains: (casting, stones). side: 'right' | 'left'."""
    _, s0, s1 = plain_span(line)
    start, stop = line.hinge + HINGE_GAP, line.length - END_STOP
    top = Collar(line, s0, start)
    bottom = Collar(line, s1, stop)
    metal = union([loft(line, stations(s0 - .3, s1 + .3), lambda s: section()), top.body(), bottom.body(),
                   *top.ornament(), *bottom.ornament(), *rails(line, s0 + .6, s1 - .4)])
    hollow = cavity(line, start + 1.0, stop - 1.2, walls, [top, bottom])
    metal = metal - hollow
    metal = (metal + knuckle(line, 1, -2.0, 2.0)) - pin_hole(line)
    seats_ = [seat_at(line, (s0 + s1) / 2)] if side == 'right' else []     # photo: red on the right edge only
    if seats_:
        metal = union([metal, *(x.boss - hollow for x in seats_)]) - union([x.cut for x in seats_])
    stones = [x.stone for x in seats_]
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


def petals(centre, radius: float, count: int = 6) -> list[m3d.Manifold]:
    """A flower's petals in the plane across Z: narrow at the heart, broad, then pointed."""
    c, f = np.array(centre, float), np.linspace(0, 1, 12)
    d = .45 + .85 * np.sin(math.pi * .9 * f) - .15 * f
    out = []
    for k in range(count):
        a = 2 * math.pi * k / count
        out.append(wire([c + radius * r * np.array([math.cos(a), math.sin(a), 0]) for r in f], d))
    return out


def hinge_pin(line: Line, side: str) -> m3d.Manifold:
    """Bought pin with a six-petal flower head at each end (soldered on after the arm is threaded)."""
    h = hinge_at(line).copy()
    if side == 'left':
        h[0] = -h[0]
    parts = [cylinder_z(h[0], h[1], PIN_D / 2, -FLOWER_Z, FLOWER_Z)]
    for z in (-FLOWER_Z, FLOWER_Z):
        neck = math.copysign(KNUCKLE_Z + .2, z)
        parts.append(cylinder_z(h[0], h[1], 1.0, min(neck, z), max(neck, z)))
        out = math.copysign(.5, z)
        parts.append(ball((h[0], h[1], z + out), 1.3))
        parts += petals((h[0], h[1], z), 2.1)
    return union(parts)
