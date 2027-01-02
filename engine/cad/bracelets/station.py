"""Station and charm bracelets: cast stone settings on a bought cable chain, closed with ends.py.

Three layouts, by how the reading arranges its stones:
    row      a bar of baskets in rigid groups of 3 with pin hinges between the groups (GLBR-0020: 5 segments, 4
             pivots), a chain each side
    halo     one body per centre stone with its melee halo; neighbours joined by one chain link, a chain each side
    cluster  links of two staggered columns of stones, long stones leaning outwards like leaves (CB23), hinged; the
             links fill the ordered length, or a chain each side takes the rest
A charm bracelet is one chain with a charm per centre stone (a plain disc when none was read) on closed rings.

The chain is bought and modelled link by link as closed oval rings in Piece.hardware: a jeweller cuts it from stock, so
it must not reach the STL, but the links prove in the finished solids that nothing comes apart. The cast eyes and end
tags are closed, so the bought link next to each of them is soldered shut at the bench.

Frame (package docstring): links along +X. z = 0 is the chain's plane and the middle of every setting's base.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from functools import lru_cache, partial

import manifold3d as m3d
import numpy as np

import bracelet as BR
import detail_metrics as DM
import export as E
import findings as F
import joints as J
import seats as S

from . import ends, seat, sizing, taut
from .model import BraceletError, Design, Gem, Piece

GROUP = BR.STATION["group"]  # stones per rigid segment (GLBR-0020)
TILT_DEG = BR.STATION["tilt_deg"]  # long stones of a row lean alternately (GLBR-0020: 30-45)
BRIDGE_W = BR.STATION["bridge_d"]  # bar between neighbouring baskets
BASE_T = seat.FRAME_T  # height of every basket's lower gallery, which carries the bars
BAR_T = 0.7  # bars stand on the base with the claws' feet and end under the gallery's top, not flush with it
RELIEF = 0.03  # added metal stays this far behind a seat or light hole that is already cut
LEAN_DEG = 25.0  # long stones of a cluster lean this far from straight across (CB23 photo)
PITCH_SPREAD = 1.1  # the first pair of cluster links may be spaced this much wider than the average pair
ROWS = range(2, 13)  # stones across a cluster link; wider is no bracelet
LONG_STONE = 1.1  # length / width from which a stone has a direction
STONE_GAP = 0.05  # a claw stays this clear of a neighbouring stone, seen from above
BODY_GAP = F.MIN_CLEARANCE  # between separate cast bodies
PACK_STEP = 0.05
HINGE_SHARE = 0.6  # hinge length / segment width
HINGE_MAX = 11.5  # longer hinges take the bangle pin (joints.hinge)
LEAF_MIN = 1.0  # hinge leaf under a setting
LEAF_WALL = 0.5  # solid leaf left between the knuckles and a light hole
CRESCENT = 0.45  # less of a light hole than this left beside a riser does not cast open (hole.narrow): the riser shuts it

GEM_FACETS = 64  # around a round stone's body (export.gem_mesh)
HALO_DROP = 0.3  # the melee girdle lies this share of the centre stone's width under its girdle
HALO_FLOOR = 0.35  # plate metal under a melee culet
HALO_SOFT = 0.1  # the plate falls away by this much from the melee to its rims
HALO_RIM = 0.1  # plate past the outer beads
BEAD_RISE = 0.45  # bead top over the melee girdle

SLIVER = 2e-4  # corners closer than this are one: cuts that chance to cross at almost the same point
TURN_DEG = 4.0  # between facets of a wide round: the printer's bar is 5, and a plate at 5 would sit right on it

LINK_WIRE, LINK_INNER_W, LINK_INNER_L = 0.6, 1.3, 2.6  # oval cable link; an end eye's 1.0 wire passes inside
LINK_PLAY = 0.1  # slack of a worn link along the chain
LINK_MIN_L = 2.2  # inner length: the two neighbours' wires (0.6 + 1.0) and their play
CHARM_RING_ID, CHARM_RING_WIRE = 2.2, 0.8
CHARM_DISC_R, CHARM_DISC_T = 5.0, 1.2  # plain disc charm

_ALONG_X = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # joint frame (pull on Y) -> run along X


@dataclass(frozen=True)
class Unit:
    """Cast metal with its stones. light: prisms RELIEF wider than the light holes, cut from whatever is added below."""
    metal: m3d.Manifold
    stones: tuple = ()
    light: m3d.Manifold = field(default_factory=m3d.Manifold)

    def moved(self, x: float = 0.0, y: float = 0.0, turn: float = 0.0) -> "Unit":
        def solid(m):
            return m.rotate([0, 0, turn]).translate([float(x), float(y), 0.0])

        m = J.base.rotation_about((0, 0, 0), (0, 0, 1), turn)[:, :3]
        stones = tuple(replace(s, position=tuple(m @ np.asarray(s.position, float) + (x, y, 0.0)),
                               x_axis=tuple(m @ np.asarray(s.x_axis, float))) for s in self.stones)
        return Unit(solid(self.metal), stones, solid(self.light))

    def with_metal(self, *solids) -> "Unit":
        """Metal added at the base: it never closes a light hole or a seat, and never cuts along their walls again
        (two cuts on one surface leave faces of no area)."""
        open_ = J.base.union([self.light, *(seat.gem_solid(s, seat.FIT + RELIEF) for s in self.stones)])
        return replace(self, metal=J.base.union([self.metal, J.base.union(solids) - open_]))

    def span(self, axis: int = 0) -> tuple[float, float]:
        bb = self.metal.bounding_box()
        return bb[axis], bb[axis + 3]


@dataclass
class Core:
    """The cast middle of the bracelet, laid out along +X, with whatever joins its bodies."""
    units: list
    hardware: list = field(default_factory=list)
    links: list = field(default_factory=list)
    bought: list = field(default_factory=list)

    def ends(self) -> tuple[float, float]:
        return self.units[0].span()[0], self.units[-1].span()[1]

    def moved(self, x: float) -> "Core":
        return replace(self, units=[u.moved(x) for u in self.units],
                       hardware=[(n, m.translate([float(x), 0, 0])) for n, m in self.hardware])


def _merged(units) -> Unit:
    units = list(units)
    return Unit(J.base.union(u.metal for u in units), tuple(s for u in units for s in u.stones),
                J.base.union(u.light for u in units))


def _round(height: float, r: float) -> m3d.Manifold:
    """A cylinder up from z = 0 at the CAD tessellation standard."""
    return m3d.Manifold.cylinder(float(height), float(r), float(r), DM.segments(r, ang_deg=TURN_DEG, multiple=4))


# --- one setting ---------------------------------------------------------------------------------------------------

def _light_hole(basket: seat.Basket, z: float) -> m3d.Manifold:
    """The opening of the lower gallery at height z, RELIEF wider, as a prism from there down."""
    holes = [p[::-1] for p in basket.metal.slice(z).to_polygons() if _signed_area(p) < 0]
    if not holes:
        raise BraceletError(f"station: the basket for {basket.stone.name} has no light hole at z {z:.2f}")
    hole = max(holes, key=_signed_area)
    wider = m3d.CrossSection([hole]).offset(RELIEF, m3d.JoinType.Miter)
    return m3d.Manifold.extrude(wider, 20.0).translate([0, 0, z - 20.0 + BASE_T])


def _signed_area(p: np.ndarray) -> float:
    q = np.roll(p, -1, axis=0)
    return 0.5 * float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))


def _raised(metal: m3d.Manifold, stones, light: m3d.Manifold, z: float) -> Unit:
    up = [0.0, 0.0, float(z)]
    moved = tuple(replace(s, position=tuple(np.asarray(s.position, float) + up)) for s in stones)
    return Unit(metal.translate(up), moved, light.translate(up))


@lru_cache(maxsize=64)
def _solitaire(gem: Gem, karat: int) -> Unit:
    """One stone in its basket, standing on the base plane."""
    b = seat.basket(gem.shape, gem.length, gem.width, karat, gem.material)
    base = b.bottom + BASE_T / 2
    return _raised(b.metal, [b.stone], _light_hole(b, base), -base)


def _claw_reach(metal: m3d.Manifold, z0: float, z1: float) -> float:
    """Largest radius of the metal between two heights."""
    v = np.asarray(metal.trim_by_plane([0, 0, 1], z0).trim_by_plane([0, 0, -1], -z1).to_mesh().vert_properties)
    return float(np.hypot(v[:, 0], v[:, 1]).max())


def _bead(d: float, x: float, y: float, z: float) -> m3d.Manifold:
    """A domed pin rooted in the plate under z, its top BEAD_RISE over z."""
    ball = m3d.Manifold.sphere(d / 2, DM.segments(d / 2, multiple=4))
    return m3d.Manifold.hull(ball.translate([x, y, z - d / 2]) + ball.translate([x, y, z + BEAD_RISE - d / 2]))


def _plate(inner: float, ridge: float, outer: float, floor: float, top: float) -> m3d.Manifold:
    """A ring full height at the ridge radius and HALO_SOFT lower at its rims, above and below. Flat, its faces would be
    cut into 3 mm needles between the seats, which collapse to faces of no area in the STL."""
    low, high = floor + HALO_SOFT, top - HALO_SOFT
    profile = [(inner, low), (ridge, floor), (outer, low), (outer, high), (ridge, top), (inner, high)]
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), DM.segments(outer, ang_deg=TURN_DEG, multiple=4))


def _drills(stones, r: float, floor: float) -> m3d.Manifold:
    """Holes of radius r from under the plate's floor to each stone's girdle. As many facets as the stone's body,
    turned half a facet: a drill corner on a pavilion edge leaves faces of no area."""
    def drill(x, y, z):
        return (m3d.Manifold.cylinder(z - floor + 0.5, r, r, GEM_FACETS).rotate([0, 0, 180 / GEM_FACETS])
                .translate([x, y, floor - 0.5]))

    return J.base.union(drill(*map(float, s.position)) for s in stones)


@lru_cache(maxsize=16)
def _halo(centre: Gem, melee: Gem, n: int, karat: int) -> Unit:
    """A centre basket through a plate of n bead-set melee. The plate lies under the centre's girdle, and the ring of
    melee is wide enough to clear the claws at that height."""
    if melee.shape != "round" or n < 3:
        raise BraceletError(f"halo: {n} x {melee.shape} melee; the bead halo takes 3 or more round stones")
    b = seat.basket(centre.shape, centre.length, centre.width, karat, centre.material)
    m = melee.width
    z = -HALO_DROP * centre.width
    crown, pavilion = E.CUTS["round"][1] * m, (E.CUTS["round"][2] / 2 + E.CUTS["round"][3]) * m
    claws = _claw_reach(b.metal, z - pavilion, z + crown)
    radius = max(S.pave_pitch(m) / (2 * math.sin(math.pi / n)), claws + STONE_GAP + m / 2)
    bead_d = S.pave_bead(m, karat)
    bead_r = S._ring_beads(radius, n, m, bead_d)
    outer, inner = bead_r[1] + bead_d / 2 + HALO_RIM, claws - ends.EYE_WIRE
    floor = z - pavilion - HALO_FLOOR
    plate = _plate(inner, radius, outer, floor, z)
    turn = [2 * math.pi * i / n for i in range(n)]
    stones = [E.Stone("round", (m,), (radius * math.cos(a), radius * math.sin(a), z), (0, 0, 1), "pave", (1, 0, 0),
                      melee.material) for a in turn]
    beads = [_bead(bead_d, r * math.cos(a + math.pi / n), r * math.sin(a + math.pi / n), z)
             for a in turn for r in bead_r]
    hole_r = S.RULES["hole_ratio"] * m / 2
    seats = J.base.union(seat.gem_solid(s, seat.FIT) for s in stones)
    metal = J.base.union([b.metal, plate, *beads]) - seats - _drills(stones, hole_r, floor)
    light = _light_hole(b, b.bottom + BASE_T / 2) + _drills(stones, hole_r + RELIEF, floor)
    return _raised(metal, [b.stone, *stones], light, -(z + floor) / 2)


# --- packing -------------------------------------------------------------------------------------------------------

def _gems_plan(u: Unit) -> m3d.CrossSection:
    return m3d.CrossSection.batch_boolean([seat.gem_solid(s).project() for s in u.stones], m3d.OpType.Add)


def _clear_shift(a: m3d.CrossSection, b: m3d.CrossSection, axis: int, gap: float) -> float:
    """How far b must move along the axis to stay `gap` clear of a, seen from above: pushed in from the far side."""
    step = np.eye(2)[axis]
    grown = a.offset(gap, m3d.JoinType.Round)
    shift = grown.bounds()[axis + 2] - b.bounds()[axis]
    while (grown ^ b.translate(tuple(step * (shift - PACK_STEP)))).area() < 1e-6:
        shift -= PACK_STEP
    return float(shift)


def _fused_shift(a: Unit, b: Unit, axis: int) -> float:
    """Spacing of two settings of one body: their claws may merge but never reach into the other's stones."""
    return max(_clear_shift(a.metal.project(), _gems_plan(b), axis, STONE_GAP),
               _clear_shift(_gems_plan(a), b.metal.project(), axis, STONE_GAP))


def _bar(p, q, width: float = BRIDGE_W) -> m3d.Manifold:
    post = _round(BAR_T, width / 2).translate([0, 0, -BASE_T / 2])
    return m3d.Manifold.hull(J.base.union(post.translate([float(x), float(y), 0]) for x, y in (p[:2], q[:2])))


def _stacked(units, axis: int) -> list[Unit]:
    """Settings moved side by side along an axis, as close as one body allows."""
    out = [units[0]]
    for u in units[1:]:
        shift = _fused_shift(out[-1], u, axis)
        out.append(u.moved(**{"xy"[axis]: shift}))
    return out


def _joined(units, pairs) -> Unit:
    """One body: the units with a bar between the centres of every pair."""
    def at(i):
        return units[i].stones[0].position

    one = _merged(units)
    return one.with_metal(*(_bar(at(i), at(j)) for i, j in pairs)) if pairs else one


def _is_long(g: Gem) -> bool:
    return g.length / g.width > LONG_STONE


def _dealt(gems) -> list[Gem]:
    """The groups' stones dealt in turn: the reading's repeating sequence of cuts."""
    left, out = [g.count for g in gems], []
    while any(left):
        for i, g in enumerate(gems):
            if left[i]:
                left[i] -= 1
                out.append(g)
    return out


# --- segments ------------------------------------------------------------------------------------------------------

def _row_segments(stones: list[Gem], karat: int) -> list[Unit]:
    units = [_solitaire(g, karat).moved(turn=(TILT_DEG if i % 2 else -TILT_DEG) if _is_long(g) else 0.0)
             for i, g in enumerate(stones)]
    groups = [_stacked(units[i:i + GROUP], 0) for i in range(0, len(units), GROUP)]
    return [_joined(g, [(i, i + 1) for i in range(len(g) - 1)]) for g in groups]


def _leaf(gem: Gem, up: bool, karat: int) -> Unit:
    turn = (90.0 - LEAN_DEG) * (1 if up else -1) if _is_long(gem) else 0.0
    return _solitaire(gem, karat).moved(turn=turn)


def _cluster_link(stones: tuple[Gem, ...], karat: int) -> Unit:
    """Two staggered columns: the roundest stones in the middle, the longest at the edges pointing outwards."""
    rows = (len(stones) + 1) // 2
    slots = sorted(((c, r) for c in range(2) for r in range(rows)),
                   key=lambda s: (abs(s[1] - (rows - 1) / 2 + 0.5 * s[0] - 0.25), s))[:len(stones)]
    placed = dict(zip(slots, sorted(stones, key=lambda g: g.length / g.width)))
    columns = []
    for c in sorted({c for c, _ in placed}):
        col = _stacked([_leaf(placed[s], s[1] > (rows - 1) / 2, karat) for s in sorted(placed) if s[0] == c], 1)
        lo, hi = col[0].span(1)[0], col[-1].span(1)[1]
        stagger = (hi - lo) / len(col) / 4 * (1 if c else -1)
        columns.append([u.moved(y=stagger - (lo + hi) / 2) for u in col])
    if len(columns) == 1:
        return _joined(columns[0], [])
    dx = _fused_shift(_merged(columns[0]), _merged(columns[1]), 0)
    units = columns[0] + [u.moved(x=dx) for u in columns[1]]
    n = len(columns[0])
    pairs = [(i, i + 1) for i in range(len(units) - 1) if i != n - 1]
    return _joined(units, pairs + [(i, n + i) for i in range(min(n, len(units) - n))])


def _cluster_segments(stones: list[Gem], rows: int, run: float, link: Callable) -> list[Unit] | None:
    """The stones shared out over links `rows` wide, or None when the first two links show that the run is too short."""
    count = math.ceil(len(stones) / (2 * rows))
    cuts = [round(i * len(stones) / count) for i in range(count + 1)]
    shares = [tuple(stones[a:b]) for a, b in zip(cuts, cuts[1:])]
    links = [link(share) for share in shares[:2]]
    if count > 2 and count * _spread(links, 0.0)[1].span()[0] > PITCH_SPREAD * run:
        return None
    return links + [link(share) for share in shares[2:]]


# --- joints --------------------------------------------------------------------------------------------------------

def _edge_stone(u: Unit, side: int) -> tuple:
    """Centre of the setting nearest the middle line in the outermost column on that side (-1 left, +1 right)."""
    edge = max(side * s.position[0] for s in u.stones)
    near = [s.position for s in u.stones if side * s.position[0] > edge - 1.0]
    return min(near, key=lambda p: abs(p[1]))


def _spread(segments, extra: float) -> list[Unit]:
    """Segments along +X at their closest free spacing plus `extra`."""
    out = [segments[0]]
    for seg in segments[1:]:
        out.append(seg.moved(x=_clear_shift(out[-1].metal.project(), seg.metal.project(), 0, BODY_GAP) + extra))
    return out


def _hinged(spread: list[Unit], karat: int) -> Core:
    """The spread segments (_spread) with a pin hinge under each gap: the row of stones above stays unbroken."""
    core = Core(list(spread))
    for i in range(len(spread) - 1):
        a, b = core.units[i], core.units[i + 1]
        xa, xb = _edge_stone(a, 1)[0], _edge_stone(b, -1)[0]
        lo, hi = a.span(1)
        joint, start = _hinge_at((xa + xb) / 2, (xb - xa) / 2, HINGE_SHARE * (hi - lo), karat)
        core.units[i] = _with_leaf(a, joint, "a", start)
        core.units[i + 1] = _with_leaf(b, joint, "b", start)
        name, pin = f"pin_{i + 1}", joint.body("pin")
        core.hardware.append((name, pin.solid))
        core.links += [(_name(i), _name(i + 1)), (_name(i), name)]
        core.bought = [dict(pin.bought, qty=i + 1)]
    return core


def _hinge_at(x: float, reach: float, length: float, karat: int) -> tuple[J.Joint, float]:
    """A hinge across the run at x, its knuckles wholly under the bases, its leaves reaching the settings' centres.
    Returns the placed joint and the distance from the axis at which the leaves start."""
    probe = J.hinge(HINGE_MAX, karat, scale="rivet", leaf_len=LEAF_MIN).dims
    start = probe["reach_y"] - LEAF_MIN
    shortest = 1.5 * probe["od"] + 2 * probe["axial_gap"] + 0.1  # 3 knuckles half as long as thick (hinge_knuckles)
    joint = J.hinge(min(HINGE_MAX, max(shortest, length)), karat, scale="rivet", leaf_len=max(LEAF_MIN, reach - start))
    return joint.placed(np.hstack([_ALONG_X, [[x], [0.0], [-(BASE_T / 2 + start)]]])), start


def _with_leaf(u: Unit, joint: J.Joint, side: str, start: float) -> Unit:
    """The segment with its half of the hinge, a riser joining the leaf to the base."""
    anchor = joint.anchors[side]
    x, _, z = anchor.point
    axis = joint.motion.origin[0]
    near = axis + math.copysign(start, x - axis)
    far = x + math.copysign(RELIEF, axis - x)  # just short of the leaf's end, not flush with it
    out = math.copysign(1, x - axis)
    foot = near
    for hole in u.light.decompose():
        x0, y0, _, x1, y1, _ = hole.bounding_box()
        edge = x0 if out > 0 else x1
        if 0.0 < (near - edge) * out < CRESCENT and (x1 - near if out > 0 else near - x0) > 0 and y0 < anchor.width / 2 \
                and y1 > -anchor.width / 2:
            foot = min(foot, edge - 0.05, key=lambda v: v * out)      # past the hole's edge, into the gallery
    riser = J.base.box(sorted((foot, far)), (-anchor.width / 2, anchor.width / 2), (z, BAR_T - BASE_T / 2))
    opening = _leaf_opening(u.light, near, out)
    host = replace(u, metal=u.metal - joint.keepout[side], light=opening)
    return replace(host.with_metal(joint.fuse(riser, side)), light=u.light)


def _leaf_opening(light: m3d.Manifold, near: float, out: float) -> m3d.Manifold:
    """The light holes as a hinge leaf carries them: straight slots open to the leaf's end (out: +1 or -1 along the
    run), stopping LEAF_WALL short of its knuckle edge. A round hole across either edge leaves feathers of metal."""
    slots = J.base.union((hole + hole.translate([out * 5.0, 0, 0])).hull() for hole in light.decompose())
    wall = near + out * LEAF_WALL
    return slots - J.base.box(sorted((wall, wall - out * 50.0)), (-20.0, 20.0), (-30.0, 10.0))


def _name(i: int) -> str:
    return f"station_{i + 1}"


# --- chain ---------------------------------------------------------------------------------------------------------

def _eye_wire(karat: int) -> float:
    return F.karat_value(ends.EYE_WIRE, "round", karat)


def _pull(karat: int) -> float:
    """From an eye's fuse point to the inside of its far wire, where the next link pulls."""
    return ends.eye_reach(karat) - _eye_wire(karat)


def _oval(inner_l: float, inner_w: float, wire: float) -> m3d.Manifold:
    """A closed oval ring in the XY plane, straight sides along X."""
    half = (inner_l - inner_w) / 2
    turn = ends.torus(inner_w, wire)
    right = turn.trim_by_plane([1, 0, 0], 0).translate([half, 0, 0])
    side = J.base.cylinder_x(-half - 0.01, half + 0.01, wire / 2, 32)
    y = (inner_w + wire) / 2
    return J.base.union([right, right.rotate([0, 0, 180]), side.translate([0, y, 0]), side.translate([0, -y, 0])])


def cable(x0: float, x1: float) -> list[m3d.Manifold]:
    """The oval links between two flat eyes that pull at x0 and x1: every other link stands on edge, the first and
    the last standing, so their number is odd. The inner length takes up the remainder of the span."""
    span = x1 - x0
    n = 2 * max(0, round((span / (LINK_INNER_L - LINK_PLAY) - 1) / 2)) + 1
    inner = LINK_PLAY + (span + LINK_PLAY) / n
    if inner < LINK_MIN_L:
        raise BraceletError(f"chain: {span:.1f} mm between two eyes leaves no room for a link")
    flat = _oval(inner, LINK_INNER_W, LINK_WIRE)
    first = x0 - LINK_PLAY + inner / 2
    return [(flat if i % 2 else flat.rotate([90, 0, 0])).translate([float(first + i * (inner - LINK_PLAY)), 0, 0])
            for i in range(n)]


def _hang(core: Core, x0: float, x1: float, name: str, left: str, right: str) -> None:
    """A chain between two named bodies, its links declared from each to the next."""
    links = cable(x0, x1)
    names = [f"{name}_{i + 1}" for i in range(len(links))]
    core.hardware += zip(names, links)
    core.links += zip([left, *names], [*names, right])


def _chain_bought(solids: list, karat: int, qty: int, length: float) -> dict:
    bb = solids[0].bounding_box()
    return {"item": "cable chain", "spec": f"oval links {bb[3] - bb[0]:.2f} x {LINK_INNER_W + 2 * LINK_WIRE:.1f} mm, "
            f"wire {LINK_WIRE} mm, {length:.1f} mm each; solder the end links shut", "karat": karat, "qty": qty,
            "length_mm": round(length, 1)}


def _with_eye(u: Unit, side: int, karat: int) -> Unit:
    """A closed eye on the unit's left (-1) or right (+1) end, tied by a bar to the nearest setting."""
    x = u.span()[0 if side < 0 else 1]
    return u.with_metal(_bar(_edge_stone(u, side), (x - side * BRIDGE_W / 4, 0.0)), ends.end(x, 0.0, side, karat).eye)


def _one_link(karat: int) -> float:
    """Span between two eyes joined by a single link: the stock link, longer where thick eyes would touch."""
    return max(LINK_INNER_L - 2 * LINK_PLAY, 2 * _eye_wire(karat) + BODY_GAP)


def _strung(stations, karat: int) -> Core:
    """Stations joined by one chain link each, held in a cast eye on either side."""
    core = Core([stations[0]])
    span, pull = _one_link(karat), _pull(karat)
    for i, station in enumerate(stations[1:]):
        left = core.units[-1]
        x0 = left.span()[1] + pull
        core.units[-1] = _with_eye(left, 1, karat)
        core.units.append(_with_eye(station.moved(x=x0 + span + pull - station.span()[0]), -1, karat))
        _hang(core, x0, x0 + span, f"link_{i + 1}", _name(i), _name(i + 1))
        core.bought = [{"item": "cable chain link", "spec": f"wire {LINK_WIRE} mm, between two stations; solder shut",
                        "karat": karat, "qty": i + 1}]
    return core


# --- the closed bracelet -------------------------------------------------------------------------------------------

def _tag(x: float, side: int, karat: int) -> m3d.Manifold:
    """The cast end tag at the run's end x: a closed ring for the chain fused to the end eye."""
    outer = ends.EYE_ID / 2 + _eye_wire(karat)
    return ends.end(x, 0.0, side, karat).eye + ends.torus(ends.EYE_ID, _eye_wire(karat)).translate(
        [float(x - side * outer), 0, 0])


def _tag_pull(karat: int) -> float:
    return ends.EYE_ID + _eye_wire(karat)


def _least_side(karat: int) -> float:
    """The shortest chain side: a tag, one link and the core's eye."""
    return _tag_pull(karat) + _one_link(karat) + _pull(karat)


def _with_chains(core: Core, run: float, karat: int) -> tuple[Core, list]:
    """The core centred between two chain sides; also the two cast end tags."""
    x0, x1 = core.ends()
    side = (run - (x1 - x0)) / 2
    if side < _least_side(karat):
        raise BraceletError(f"station: the stones take {x1 - x0:.1f} mm, the ordered length leaves {run:.1f} mm "
                            f"for them and two chain sides of at least {_least_side(karat):.1f} mm")
    core = core.moved(side - x0)
    core.units[0] = _with_eye(core.units[0], -1, karat)
    core.units[-1] = _with_eye(core.units[-1], 1, karat)
    before = len(core.hardware)
    _hang(core, _tag_pull(karat), side - _pull(karat), "chain_a", "tag_a", _name(0))
    chain = [m for _, m in core.hardware[before:]]
    _hang(core, run - side + _pull(karat), run - _tag_pull(karat), "chain_b", _name(len(core.units) - 1), "tag_b")
    core.bought.append(_chain_bought(chain, karat, 2, side - _pull(karat) - _tag_pull(karat)))
    return core, [("tag_a", _tag(0.0, -1, karat)), ("tag_b", _tag(run, 1, karat))]


def _closed(design: Design, core: Core, tags: list, run: float, target: float, notes: list) -> Piece:
    """The piece with both end rings, measured on its solids."""
    karat = design.karat
    parts = [(_name(i), u.metal) for i, u in enumerate(core.units)]
    parts = [(name, metal.simplify(SLIVER)) for name, metal in (*tags[:1], *parts, *tags[1:])]
    fits = ends.end(0.0, 0.0, -1, karat), ends.end(run, 0.0, 1, karat)
    metal = m3d.Manifold.compose([m for _, m in parts]).bounding_box()
    size = metal[3] - metal[0] - 2 * ends.eye_reach(karat) + ends.closing_length(karat)
    return Piece(design.kind, parts, size, target, [s for u in core.units for s in u.stones],
                 [*core.hardware, *((e.ring_name, e.ring) for e in fits)],
                 [*core.links, (parts[0][0], fits[0].ring_name), (parts[-1][0], fits[1].ring_name)],
                 [*core.bought, *ends.bought(karat, design.findings)], notes=notes)


# --- layouts -------------------------------------------------------------------------------------------------------

def _settings(design: Design) -> list[Unit]:
    """One unit per centre stone, the read halo melee shared out between them."""
    halos = [g for g in design.gems if g.arrangement == "halo"]
    centres = _dealt([g for g in design.gems if g.arrangement != "halo"])
    if not halos:
        return [_solitaire(g, design.karat) for g in centres]
    if len(halos) > 1 or not centres:
        raise BraceletError(f"halo: {len(halos)} halo groups round {len(centres)} centre stones; one group round at "
                            "least one centre can be built")
    share, rest = divmod(halos[0].count, len(centres))
    return [_halo(c, halos[0], share + (i < rest), design.karat) for i, c in enumerate(centres)]


@lru_cache(maxsize=4)
def _linker(make: Callable, karat: int) -> Callable:
    """One cache of built links, kept while a bracelet is laid out again at another length (taut.ordered)."""
    return lru_cache(maxsize=None)(partial(make, karat=karat))


def _cluster_core(design: Design, run: float) -> tuple[Core, bool]:
    """The narrowest cluster links that fit the run, and whether they fill it (else a chain takes the rest)."""
    stones = _dealt(design.gems)
    # a bracelet repeats a few links many times (CB23: 50 links, 3 different): each is built once per bracelet
    link = _linker(_cluster_link, design.karat)
    for rows in ROWS:
        segments = _cluster_segments(stones, rows, run, link)
        if segments is None:
            continue
        tight = _spread(segments, 0.0)
        x0, x1 = Core(tight).ends()
        left = run - (x1 - x0)
        if left >= 2 * _least_side(design.karat):
            return _hinged(tight, design.karat), False
        if left >= 0 and len(segments) > 1:
            return _hinged(_spread(segments, left / (len(segments) - 1)), design.karat), True
    raise BraceletError(f"cluster: {len(stones)} stones do not fit {run:.1f} mm in {ROWS[-1]} rows")


def _station(design: Design, run: float) -> tuple[Core, list]:
    if not design.gems:
        raise BraceletError("station: the reading has no stones to set")
    arranged = {g.arrangement for g in design.gems}
    if "cluster" in arranged:
        core, full = _cluster_core(design, run)
        if full:
            core = core.moved(-core.ends()[0])
            core.units[0] = _with_eye(core.units[0], -1, design.karat)
            core.units[-1] = _with_eye(core.units[-1], 1, design.karat)
            return core, []
    elif "halo" in arranged:
        core = _strung(_settings(design), design.karat)
    else:
        core = _hinged(_spread(_row_segments(_dealt(design.gems), design.karat), 0.0), design.karat)
    return _with_chains(core, run, design.karat)


def _charm(unit: Unit, x: float, ring: m3d.Manifold, karat: int) -> Unit:
    """The charm hanging from its ring: a closed eye at its top, the ring's low side inside it."""
    wire = _eye_wire(karat)
    reach = ends.eye_reach(karat) - ends.EYE_ID / 2 - wire  # fuse point to the eye's centre
    top = unit.span(1)[1]
    tie = _bar((0, 0), (0, top - BRIDGE_W / 4))
    eye = ends.torus(ends.EYE_ID, wire).translate([0, float(top + reach), 0])
    ring_low = ring.bounding_box()[1] + F.jump_ring(CHARM_RING_ID, CHARM_RING_WIRE, karat).dims["wire"]
    eye_y = ring_low + LINK_PLAY - ends.EYE_ID / 2
    return unit.with_metal(tie, eye).moved(x=x, y=eye_y - top - reach)


def _charm_ring(link: m3d.Manifold, karat: int) -> m3d.Manifold:
    """A closed ring standing across the run round the lower side of a flat chain link."""
    dims = F.jump_ring(CHARM_RING_ID, CHARM_RING_WIRE, karat).dims
    bb = link.bounding_box()
    top = bb[1] + LINK_WIRE + LINK_PLAY + dims["wire"]
    return ends.torus(dims["id"], dims["wire"]).rotate([0, 90, 0]).translate(
        [(bb[0] + bb[3]) / 2, float(top - dims["od"] / 2), 0])


def _charms(design: Design, run: float) -> tuple[Core, list]:
    """One chain from tag to tag, the charms spread evenly over its flat links."""
    karat = design.karat
    units = _settings(design) or [Unit(_round(CHARM_DISC_T, CHARM_DISC_R).translate([0, 0, -CHARM_DISC_T / 2]))]
    core = Core([])
    _hang(core, _tag_pull(karat), run - _tag_pull(karat), "chain", "tag_a", "tag_b")
    chain = [m for _, m in core.hardware]
    core.bought = [_chain_bought(chain, karat, 1, run - 2 * _tag_pull(karat)),
                   dict(F.jump_ring(CHARM_RING_ID, CHARM_RING_WIRE, karat).bought, qty=len(units))]
    flat = range(1, len(chain), 2)
    if len(units) > len(flat):
        raise BraceletError(f"charm: {len(units)} charms, the chain has {len(flat)} links to hang them on")
    for i, unit in enumerate(units):
        k = flat[int((i + 0.5) * len(flat) / len(units))]
        ring = _charm_ring(chain[k], karat)
        bb = ring.bounding_box()
        charm = _charm(unit, (bb[0] + bb[3]) / 2, ring, karat)
        if core.units and charm.span()[0] - core.units[-1].span()[1] < BODY_GAP:
            raise BraceletError(f"charm: {len(units)} charms do not hang free on {run:.1f} mm of chain")
        core.units.append(charm)
        core.hardware.append((f"charm_ring_{i + 1}", ring))
        core.links += [(f"chain_{k + 1}", f"charm_ring_{i + 1}"), (f"charm_ring_{i + 1}", _name(i))]
    return core, [("tag_a", _tag(0.0, -1, karat)), ("tag_b", _tag(run, 1, karat))]


def _notes(design: Design, core: Core, how: str) -> list[str]:
    """What was assumed (reading.py lists what is not built in Design.unbuilt)."""
    lo, hi = (f([u.span(1)[i] for u in core.units]) for i, f in enumerate((min, max)))
    out = [f"closed length: {how}", f"{len(core.units)} cast stations, {hi - lo:.1f} mm wide"]
    return out


def build(design: Design) -> Piece:
    """The closed bracelet of a station, charm or cluster design, as long as ordered pulled straight (taut.ordered)."""
    return taut.ordered(lambda closed: _build(design, closed), sizing.flexible_length(design)[0])


def _build(design: Design, closed: float) -> Piece:
    target, how = closed, sizing.flexible_length(design)[1]
    run = target - ends.closing_length(design.karat)
    core, tags = (_charms if design.kind == "charm" else _station)(design, run)
    return _closed(design, core, tags, run, target, _notes(design, core, how))


__all__ = ["build", "cable"]
