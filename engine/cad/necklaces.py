"""Necklaces built from an order: the cast parts laid out ready to cast, the bought parts as a list, joints that hold.

    n = make(Order("pendant", 450, gems=(gem,)))              # a Necklace, checked; NecklaceError names what is wrong
    n.parts, n.stones                                         # the cast solids on the casting tray, stones in place
    n.findings, n.stringing                                   # what is bought; the bead strand's threading order
    n.assembled                                               # every body in its place on a straight run, front +Z
    worn(n)                                                   # the same closed round a neck: for the render only

Kinds (KINDS), and what each takes:
    pendant   a body (Casting) or one gem; hung with cad.pendant_hang; the chain runs through its bail
    y         a junction and a drop (Casting or gem each) on a second chain `drop_mm` long
    station   castings or gems spread evenly along the chain
    riviere   one gem per link, the centre size graded to `end_mm` (tennis: end_mm None, all equal); cast interlocked
    bib       rigid sections from left to right, joined by jump rings; a sculpted centre is one of them
    name      a lettered plate (engine/lettering.py) from `text`, or any Casting, held at both ends
    beads     a strand on knotted thread: cast end caps and spacers, and the stringing list

Length. The order's length is the whole closed necklace, clasp included, pulled taut along the axis of its joints (a
section counts straight from joint to joint). `length_mm` is measured on the finished solids; over LENGTH_TOL off is
an error. A bought chain is cut to whole links, so a chained necklace lands within a link; the others are exact.

Joints. A run is a row of members along +X, each pulling on the next by a closed ring: the *hook* is the inside of its
outermost wire on the axis (y = z = 0), read off the solid. Every joint is proven by chains.escapes on the solids.
The clasp, its ring and the two end loops are joints.clasp_loops'. Bought chain ends in closed rings soldered on.

Frame: the run along +X, hanging along -Y, front +Z (cad.pendant_hang). Units mm."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache

import manifold3d as m3d
import numpy as np

import detail_metrics as DM
import export as E
import findings as F
import joints as J
from cad import chains as K
from cad import coverage
from cad import heads as H
from cad import pendant_hang as PH
from cad import pendants as PD
from cad import quality as Q
from cad.bracelets import chain as BC
from cad.bracelets import check as BK
from cad.bracelets import seat as BS
from cad.bracelets.model import Gem
from cad.types import Assembly, Part, PlanGap, StonePlacement
from joints import rings as JR
from joints import tennis as JT

KINDS = ("pendant", "y", "station", "riviere", "bib", "name", "beads")
LENGTH_TOL = 2.0  # mm, built against ordered: a chain is cut to whole links on both sides of the piece
DEFAULT_LENGTH = 457.2  # 18 in, the most common length (other_sizes.csv necklace_women_common)
CLASP = "lobster 10.25"  # joints.rings.CLASPS; the designer default (cad.bracelets.ends)
CHAIN_WIDTH = 1.1  # a fine pendant chain (other_sizes.csv chain_cable_fine: 1.15)
SLACK = 0.05  # joints are drawn this far from taut, so nothing touches
SOLDER = 0.02  # drawn gap of a soldered end ring; joints.check allows 0.05
EYE_DROP = 0.5  # an eye sits this far under a stone's girdle: on the basket's girdle frame, on a bezel's collet
AXIS_UP = 0.3  # riviere: the hinge axis over the basket's lowest point: bars clear the culet by 0.2
BEND_SPARE = 1.5  # every riviere joint turns this much more than the round of the neck asks
GRADE_STEP = 0.25  # graded stones and beads come in these steps of size
THREAD, KNOT = 0.4, 1.0  # bead thread and the knot between two beads (own choice: no source in the knowledge base)
BEAD_HOLE = 0.8  # drilled hole of a bead; also of a cap or spacer: the knot must not pass
CAP_T, SPACER_T = 1.0, 1.2  # metal of an end cap on the thread's axis; thickness of a spacer
TRAY_W, TRAY_GAP = 120.0, 1.0  # the casting layout: width of a row, room between two parts
RIGID_MM = 10.0  # worn(): a cast part longer than this stays straight, the rest follows the curve
FAR = 1e4


class NecklaceError(ValueError):
    """A necklace that cannot be built or fails its checks; the message names the kind, the part and the number."""


@dataclass(frozen=True, eq=False)
class Casting:
    """One rigid cast solid of any shape, front +Z, hanging along -Y. `left`, `right`, `bottom`: where the next member
    pulls. eyes: those points are the centres of holes the solid already has; else each lies on its surface and a
    cast eye is added there. pivot: the solid has its own bail, bearing here; `ring`: the bought ring in that bail."""
    solid: m3d.Manifold
    stones: tuple = ()  # export.Stone
    left: tuple | None = None
    right: tuple | None = None
    bottom: tuple | None = None
    eyes: bool = False
    pivot: tuple | None = None
    ring: m3d.Manifold | None = None
    bought: tuple = ()  # spec lines of what comes with it


@dataclass(frozen=True)
class ChainSpec:
    """The chain of the order. cast: loose cast links (chains.build), else bought machine chain (chains.drape). wire
    None: the style's own proportion to `width`; a cast chain takes its default wire."""
    style: str = "cable"
    width: float | None = None
    wire: float | None = None
    cast: bool = False


@dataclass(frozen=True)
class Beads:
    item: str  # what the stringing list calls them
    size_mm: float  # at the centre
    end_mm: float | None = None  # at the clasp; None: all equal
    spacers: int = 0  # cast metal spacers spread along the strand


@dataclass(frozen=True)
class Order:
    kind: str
    length_mm: float = DEFAULT_LENGTH
    karat: int = 18
    chain: ChainSpec = ChainSpec()
    clasp: str = CLASP
    parts: tuple = ()  # Casting, left to right (y: the junction, then the drop)
    gems: tuple = ()  # cad.bracelets.model.Gem, each built `count` times; used where `parts` gives none
    end_mm: float | None = None  # riviere: the smallest stone, at the clasp
    drop_mm: float | None = None  # y: from the neckline's axis to the lowest point
    text: str = ""  # name
    beads: Beads | None = None
    bail: str = "fixed"  # pendant: pendant_hang.BAILS


@dataclass(frozen=True, eq=False)
class Body:
    """One solid of the necklace. follows: x of the run whose frame it hangs from (a pendant, a drop); None: its own.
    chain: the name of the chain it is part of (its links are checked by cad.chains)."""
    name: str
    solid: m3d.Manifold
    cast: bool
    stones: tuple = ()
    follows: float | None = None
    chain: str = ""

    def moved(self, matrix: np.ndarray) -> "Body":
        return replace(self, solid=self.solid.transform(matrix), stones=tuple(_moved(s, matrix) for s in self.stones))


@dataclass(frozen=True)
class Joint:
    """Two bodies that must hold each other. wire: the thinner wire of the two (chains.escapes)."""
    a: str
    b: str
    wire: float


@dataclass(frozen=True)
class Turn:
    """b must turn about each (axis, degrees) through the point without meeting a: what the round of the neck asks."""
    a: str
    b: str
    point: tuple
    ways: tuple


@dataclass(frozen=True, eq=False)
class Member:
    """A stretch of the run along +X. first, last: the bodies that hook to its neighbours. play: how much longer it
    pulls out than it is drawn."""
    bodies: tuple
    first: str
    last: str
    wire: float
    play: float = 0.0
    joints: tuple = ()
    solders: tuple = ()  # (name, name) soldered at the bench
    bought: tuple = ()

    def body(self, name: str) -> Body:
        return next(b for b in self.bodies if b.name == name)

    @property
    def hooks(self) -> tuple[float, float]:
        return _hook(self.body(self.first).solid, -1), _hook(self.body(self.last).solid, 1)

    @property
    def taut(self) -> float:
        left, right = self.hooks
        return right - left + self.play

    def moved(self, matrix: np.ndarray) -> "Member":
        return replace(self, bodies=tuple(b.moved(matrix) for b in self.bodies))


@dataclass
class Necklace:
    """parts and stones: the casting tray. assembled: every body, cast and bought, on the straight run."""
    kind: str
    karat: int
    ordered_mm: float
    length_mm: float
    drop_mm: float | None
    parts: list  # (name, Manifold), each one closed solid
    stones: list  # export.Stone, extra["part"] the part that holds it
    findings: list  # spec lines, as findings.Finding.bought
    stringing: list
    assembled: list  # Body
    joints: list
    solders: list
    encloses: list  # (name of a closed bail or ring, half width of the chain through it)
    notes: list = field(default_factory=list)
    turns: list = field(default_factory=list)  # Turn

    def body(self, name: str) -> Body:
        found = next((b for b in self.assembled if b.name == name), None)
        if found is None:
            raise NecklaceError(f"{self.kind}: no body {name!r}")
        return found


# --- placing --------------------------------------------------------------------------------------------------------

def _shift(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> np.ndarray:
    return np.c_[np.eye(3), [float(x), float(y), float(z)]]


def _turn(axis: tuple, deg: float) -> np.ndarray:
    return J.rotation_about((0, 0, 0), axis, deg)


def _moved(s: E.Stone, m: np.ndarray) -> E.Stone:
    turn = m[:, :3]
    return replace(s, position=tuple(turn @ np.asarray(s.position, float) + m[:, 3]),
                   direction=tuple(turn @ np.asarray(s.direction, float)),
                   x_axis=None if s.x_axis is None else tuple(turn @ np.asarray(s.x_axis, float)))


def _after(first: np.ndarray, then: np.ndarray) -> np.ndarray:
    return np.c_[then[:, :3] @ first[:, :3], then[:, :3] @ first[:, 3] + then[:, 3]]


def _wires(solid: m3d.Manifold, axis: int = 0, through=(0.0, 0.0, 0.0)) -> list[tuple[float, float]]:
    """Where a line along an axis runs in metal: (start, end) of each stretch."""
    size = [0.02] * 3
    size[axis] = FAR
    met = (solid ^ m3d.Manifold.cube(size, True).translate([float(v) for v in through])).decompose()
    return sorted((b.bounding_box()[axis], b.bounding_box()[axis + 3]) for b in met)


def _centre(solid: m3d.Manifold) -> np.ndarray:
    bb = np.array(solid.bounding_box())
    return (bb[:3] + bb[3:]) / 2


def _hook(solid: m3d.Manifold, side: int) -> float:
    """The inside of the outermost wire on the run's axis: where the neighbour on that side (-1, +1) pulls."""
    wires = _wires(solid)
    if not wires:
        raise NecklaceError("hook: the run's axis meets no wire of a member: its eye is not on the axis")
    return wires[0][1] if side < 0 else wires[-1][0]


def _near(solid: m3d.Manifold, other: m3d.Manifold, pad: float = 5.0) -> m3d.Manifold:
    """The part of a solid round another one, `pad` leaving a whole ring uncut. What holds in it holds in the whole."""
    lo, hi = np.split(np.array(other.bounding_box()), 2)
    return solid ^ J.base.box(*zip(lo - pad, hi + pad))


# --- castings and their eyes ----------------------------------------------------------------------------------------

def _eyed(c: Casting, sides: tuple, karat: int, what: str) -> tuple[Casting, dict]:
    """(the casting with a closed eye at each side, the eyes' centres)."""
    outward = {"left": (-1.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0), "bottom": (0.0, -1.0, 0.0)}
    centres, solid = {}, c.solid
    if len(solid.decompose()) != 1 or solid.volume() <= 0:
        raise NecklaceError(f"{what}: the solid is {len(solid.decompose())} bodies, expected 1")
    for side in sides:
        point = getattr(c, side)
        if point is None:
            raise NecklaceError(f"{what}: no {side} attachment point given")
        centres[side] = np.asarray(point, float)
        if c.eyes:
            continue
        z = JR.joint_sizes(karat)
        centres[side] = centres[side] + np.asarray(outward[side]) * (z["eye_od"] / 2 - JR.EMBED)
        eye = JR.eye(centres[side], karat)
        solid = solid + eye
        if len(solid.decompose()) != 1:
            raise NecklaceError(f"{what}: the {side} eye at {np.round(point, 2).tolist()} does not reach the metal")
        cut = max([BK.J.check.overlap(eye, BS.gem_solid(s)) for s in c.stones], default=0.0)
        if cut > BK.OVERLAP_MM3:
            raise NecklaceError(f"{what}: the {side} eye stands {cut:.3f} mm3 in a stone")
    return replace(c, solid=solid), centres


def _on_axis(c: Casting, centres: dict) -> np.ndarray:
    """The move that brings the left eye to the origin and the right one onto +X."""
    along = centres["right"] - centres["left"]
    length = float(np.linalg.norm(along))
    if length < 1e-6 or along[0] <= 0:
        raise NecklaceError(f"casting: its right eye is not to the right of its left one "
                            f"({np.round(along, 2).tolist()})")
    axis = np.cross(along, [1.0, 0.0, 0.0])
    turn = _turn(tuple(axis), math.degrees(math.acos(along[0] / length))) if np.linalg.norm(axis) > 1e-9 else _shift()
    return _after(_shift(*-centres["left"]), turn)


def _held(c: Casting, name: str, karat: int, bottom: bool = False) -> tuple[Member, np.ndarray | None]:
    """A casting as a member held at both ends; and where its bottom eye is."""
    c, centres = _eyed(c, ("left", "right", "bottom") if bottom else ("left", "right"), karat, name)
    move = _on_axis(c, centres)
    body = Body(name, c.solid, True, tuple(c.stones)).moved(move)
    low = move[:, :3] @ centres["bottom"] + move[:, 3] if bottom else None
    return Member((body,), name, name, _eye_wire(karat), bought=c.bought), low


def _eye_wire(karat: int) -> float:
    return JR.joint_sizes(karat)["eye_wire"]


@lru_cache(maxsize=64)
def _set_stone(gem: Gem, karat: int) -> Casting:
    """One stone in its head, with attachment points left, right and below, just under the girdle."""
    if gem.setting == "prong":
        b = BS.basket(gem.shape, gem.length, gem.width, karat, gem.material)
        metal, stone = b.metal, b.stone
    elif gem.setting == "bezel":
        asm = Assembly([H.bezel_head(gem.shape, gem.length, gem.width, karat=karat, material=gem.material)])
        metal, stone = asm.union(), asm.export_stones()[0]
    else:
        raise NecklaceError(f"stone: a {gem.shape} in {gem.setting}: only prong and bezel heads are built; give the "
                            "setting as a Casting")
    x, y, z = stone.position
    z -= EYE_DROP
    across, up = _wires(metal, 0, (0.0, y, z)), _wires(metal, 1, (x, 0.0, z))
    if not across or not up:
        raise NecklaceError(f"stone: the {gem.shape} {gem.length} x {gem.width} head has no metal at z {z:.2f}")
    return Casting(metal, (replace(stone, extra={"group": gem.group}),), (across[0][0], y, z), (across[-1][1], y, z),
                   (x, up[0][0], z))


def _castings(order: Order, count: int | None = None) -> list[Casting]:
    """The order's castings, else its gems in heads, the groups dealt in turn."""
    if order.parts and order.gems:
        raise NecklaceError(f"{order.kind}: {len(order.parts)} parts and {len(order.gems)} gems given: set the stones "
                            "in the parts, or give only one of them")
    out = list(order.parts)
    left = [g.count for g in order.gems]
    while any(left):
        for i, g in enumerate(order.gems):
            if left[i]:
                left[i] -= 1
                out.append(_set_stone(g, order.karat))
    if not out or (count and len(out) != count):
        raise NecklaceError(f"{order.kind}: {len(out)} parts or stones given, needs {count or 'at least 1'}")
    return out


# --- clasp, rings and chain -----------------------------------------------------------------------------------------

@lru_cache(maxsize=8)
def _clasp(name: str, karat: int) -> J.Joint:
    """The bought clasp with its ring and the loops at its two sides, pulling along X: side a at -X."""
    return J.clasp_loops(name, karat).placed(_turn((0, 0, 1), -90))


def _end_loop(order: Order, side: str) -> tuple[m3d.Manifold, dict]:
    """The closed loop at the clasp's side a (its ring's) or b (its gate's), centred; and its spec line."""
    solid = _clasp(order.clasp, order.karat).body(f"loop_{side}").solid
    bb = solid.bounding_box()
    return solid.translate([-(bb[0] + bb[3]) / 2, 0, 0]), _ring_line(solid, order.karat)


def _link_ring(karat: int) -> tuple[m3d.Manifold, dict]:
    """The ring that joins two cast eyes, or a chain's end to one: it stands across them."""
    z = JR.joint_sizes(karat)
    solid = JR.ring_solid(z["ring_id"], z["ring_wire"], "Y")
    return solid, _ring_line(solid, karat)


def _ring_line(ring: m3d.Manifold, karat: int) -> dict:
    (a, b), (c, _) = _wires(ring)
    return {"item": "jump ring", "spec": f"closed, ID {c - b:.2f} x wire {b - a:.2f} mm, soldered shut",
            "karat": karat, "qty": 1}


def _ring_member(name: str, solid: m3d.Manifold, line: dict) -> Member:
    (a, b), _ = _wires(solid)
    return Member((Body(name, solid, False),), name, name, b - a, bought=(line,))


@lru_cache(maxsize=16)
def _style_ratio(style: str) -> float:
    """Width over wire of a machine chain in its own proportions."""
    return K.drape(style, [[0, 0, 0], [60, 0, 0]], 1.0).width


def chain_size(spec: ChainSpec) -> tuple[float | None, float | None]:
    """(wire, width) as cad.chains takes them."""
    if spec.cast:
        return spec.wire, spec.width
    if spec.wire is not None:
        return spec.wire, spec.width
    width = CHAIN_WIDTH if spec.width is None else spec.width
    return width / _style_ratio(spec.style), width


@lru_cache(maxsize=16)
def _links(spec: ChainSpec, run_mm: float, karat: int) -> K.Chain:
    wire, width = chain_size(spec)
    if spec.cast:
        return K.build(spec.style, run_mm, wire, width, karat=karat)
    return K.drape(spec.style, [[0, 0, 0], [run_mm, 0, 0]], wire, width, karat=karat)


def _soldered(ring: m3d.Manifold, chain: m3d.Manifold, side: int, name: str) -> m3d.Manifold:
    """The ring moved against the end of the chain, SOLDER off its metal."""
    bb, half = chain.bounding_box(), (ring.bounding_box()[3] - ring.bounding_box()[0]) / 2
    x = (bb[0] - half - SOLDER) if side < 0 else (bb[3] + half + SOLDER)
    end = _near(chain, ring.translate([float(x), 0, 0]), 2 * half)
    for _ in range(20):
        gap = float(ring.translate([float(x), 0, 0]).min_gap(end, 2 * half))
        if gap <= J.check.SOLDER_GAP:
            return ring.translate([float(x), 0, 0])
        x -= side * (gap - SOLDER)
    raise NecklaceError(f"{name}: the end ring stays {gap:.3f} mm off the last link, solder bridges "
                        f"{J.check.SOLDER_GAP}")


def _strand(order: Order, name: str, run_mm: float, left: tuple, right: tuple) -> Member:
    """A chain `run_mm` long between its hooks, a closed ring soldered to each end. left, right: (solid, line)."""
    inside = [_wires(r)[1][0] - _wires(r)[0][0] for r, _ in (left, right)]  # from a hook to the chain's tip
    links_mm = run_mm - sum(inside)
    if not links_mm > 0:
        raise NecklaceError(f"{order.kind}: {name}: {run_mm:.1f} mm left for the chain, its two end rings take "
                            f"{sum(inside):.1f}; the ordered length is too short")
    chain = _links(order.chain, round(links_mm, 3), order.karat)
    metal = chain.metal()
    rings = [Body(f"{name}_end_{s}", _soldered(r, metal, side, name), False)
             for (r, _), side, s in ((left, -1, "a"), (right, 1, "b"))]
    if chain.cast:
        links = [Body(f"{name}_{n}", m, True, chain=name) for n, m in chain.named()]
        lines, play = [], sum(chain.joint_play)
    else:
        links, play = [Body(name, metal, False, chain=name)], 0.0
        lines = [dict(chain.bought[0], length_mm=round(chain.achieved_mm, 1), note="solder a closed ring to each end")]
    return Member((rings[0], *links, rings[1]), rings[0].name, rings[1].name, _eye_wire(order.karat), play,
                  solders=((links[0].name, rings[0].name), (links[-1].name, rings[1].name)),
                  bought=(*lines, left[1], right[1]))


# --- the run --------------------------------------------------------------------------------------------------------

@dataclass
class Run:
    """Members in a row, each hooked to the last."""
    members: list
    joints: list
    taut: float


def _row(members: list[Member]) -> Run:
    placed, joints = [members[0].moved(_shift(-members[0].hooks[0]))], list(members[0].joints)
    short = 0.0
    for m in members[1:]:
        last = placed[-1]
        m = m.moved(_shift(last.hooks[1] - SLACK - m.hooks[0]))
        back = _bears(last.body(last.last).solid, m.body(m.first).solid)
        m, short = m.moved(_shift(-back)), short + back
        joints += [Joint(last.last, m.first, min(last.wire, m.wire)), *m.joints]
        placed.append(m)
    return Run(placed, joints, sum(m.taut for m in members) - short)


def _bears(a: m3d.Manifold, b: m3d.Manifold) -> float:
    """How far b must go back into a to stand free: a ring bears on the corners of a thick eye, not on the axis."""
    a, b = _near(a, b), _near(b, a)
    for back in np.arange(0.0, 1.0, SLACK):
        if J.check.overlap(a, b.translate([-float(back), 0, 0])) <= 0:
            return float(back)
    raise NecklaceError("joint: a ring does not pass round the eye it joins, 1 mm of slack is not enough")


def _closing(order: Order) -> list[Member]:
    joint = _clasp(order.clasp, order.karat)
    return [Member((Body(f"clasp{end}", joint.body(name).solid, False),), f"clasp{end}", f"clasp{end}",
                   joint.dims["loop_wire"], bought=(joint.body(name).bought,))
            for name, end in (("ring", "_ring"), ("clasp", ""))]


def _closing_mm(order: Order) -> float:
    return sum(m.taut for m in _closing(order))


def _finished(order: Order, members: list[Member], stringing=(), notes=(), hung=()) -> Necklace:
    """The closed necklace. hung: what hangs from the run: (bodies, joints, solders, bought, encloses, drop_mm)."""
    run = _row([*members, *_closing(order)])
    bodies = [b for m in run.members for b in m.bodies]
    joints, solders = list(run.joints), [s for m in run.members for s in m.solders]
    bought, encloses, drop = [x for m in run.members for x in m.bought], [], None
    for more, held, joined, lines, rings, reach in hung:
        bodies += more
        joints += held
        solders += joined
        bought += lines
        encloses += rings
        drop = reach
    parts, stones = _tray(bodies)
    return Necklace(order.kind, order.karat, order.length_mm, run.taut, drop, parts, stones, _gathered(bought),
                    list(stringing), bodies, joints, solders, encloses, list(notes))


def _gathered(lines: list[dict]) -> list[dict]:
    """Equal spec lines as one with their quantities added."""
    out: list[dict] = []
    for line in lines:
        same = next((x for x in out if {**x, "qty": 0} == {**line, "qty": 0}), None)
        if same is None:
            out.append(dict(line))
        else:
            same["qty"] += line["qty"]
    return out


def _tray(bodies: list[Body]) -> tuple[list, list]:
    """The cast parts in rows on z = 0, apart from each other; links cast through each other stay together."""
    groups: dict[str, list[Body]] = {}
    for b in bodies:
        if b.cast:
            groups.setdefault(b.chain or b.name, []).append(b)
    parts, stones = [], []
    x = y = deep = 0.0
    for group in groups.values():
        boxes = np.array([b.solid.bounding_box() for b in group])
        lo, hi = boxes[:, :3].min(0), boxes[:, 3:].max(0)
        if x and x + hi[0] - lo[0] > TRAY_W:
            x, y, deep = 0.0, y - deep - TRAY_GAP, 0.0
        move = _shift(x - lo[0], y - hi[1], -lo[2])
        for b in (b.moved(move) for b in group):
            parts.append((b.name, b.solid))
            stones += [replace(s, extra={**s.extra, "part": b.name}) for s in b.stones]
        x, deep = x + hi[0] - lo[0] + TRAY_GAP, max(deep, hi[1] - lo[1])
    return parts, stones


# --- the kinds ------------------------------------------------------------------------------------------------------

def _with_chain(order: Order, middle: list[Member], hung=None) -> Necklace:
    """The members with a chain at each side, both equally long, up to the clasp."""
    rest = order.length_mm - _closing_mm(order) - sum(m.taut for m in middle)
    ring = _link_ring(order.karat)
    first = _strand(order, "chain_left", rest / 2, _end_loop(order, "b"), ring)
    last = _strand(order, "chain_right", rest / 2, ring, _end_loop(order, "a"))
    return _finished(order, [first, *middle, last], hung=[hung(first.taut)] if hung else [])


def _pendant(order: Order) -> Necklace:
    (c,) = _castings(order, 1)
    run = order.length_mm - _closing_mm(order)
    chain = _strand(order, "chain", run, _end_loop(order, "b"), _end_loop(order, "a"))
    links = chain.bodies[1].solid.bounding_box() if order.chain.cast else chain.body("chain").solid.bounding_box()
    width = 2 * max(abs(v) for v in (links[1], links[2], links[4], links[5]))
    if c.pivot is None:
        gems = PD.union([BS.gem_solid(s) for s in c.stones]) if c.stones else None
        hung = PH.hang(c.solid, order.bail, chain_width=width, karat=order.karat, stones=gems)
        ring = next((b["solid"] for b in hung.bought), None)
        c = replace(c, solid=hung.metal, pivot=tuple(hung.pivot), ring=ring, bought=(*c.bought, *(
            {k: v for k, v in b.items() if k != "solid"} for b in hung.bought)))
    x = chain.taut / 2
    return _finished(order, [chain], hung=[_on_chain(c, x, width, order.karat)])


def _on_chain(c: Casting, x: float, width: float, karat: int) -> tuple:
    """A pendant hanging on the chain at x: its bail, or the ring in it, bears on the chain's upper side."""
    pivot = np.asarray(c.pivot, float)
    if c.ring is not None:
        centre = _centre(c.ring)
        pivot = np.array([centre[0], _wires(c.ring, 1, centre)[-1][0], centre[2]])
    move = _shift(*(np.array([x, width / 2 + SLACK, 0.0]) - pivot))
    bodies = [Body("pendant", c.solid, True, tuple(c.stones), x).moved(move)]
    joints, holder = [], "pendant"
    if c.ring is not None:
        holder = "pendant_ring"
        bodies.append(Body(holder, c.ring, False, follows=x).moved(move))
        joints.append(Joint("pendant", holder, F.karat_value(PH.JUMP_WIRE_MM, "round", karat)))
    drop = -float(bodies[0].solid.bounding_box()[1])
    return bodies, joints, [], list(c.bought), [(holder, width / 2)], drop


def _y(order: Order) -> Necklace:
    if order.drop_mm is None:
        raise NecklaceError("y: drop_mm is not given: how far the drop hangs under the neckline")
    junction, drop = _castings(order, 2)
    middle, low = _held(junction, "junction", order.karat, bottom=True)
    start = _shift(-middle.hooks[0])
    middle, low = middle.moved(start), low + start[:, 3]
    return _with_chain(order, [middle], lambda x: _dropped(order, middle, low, drop, x))


def _dropped(order: Order, junction: Member, low: np.ndarray, drop: Casting, x: float) -> tuple:
    """The second chain from the junction's bottom eye, and the drop at its end: built along +X, then turned down."""
    ring = _link_ring(order.karat)
    hung = PH.hang(drop.solid, "fixed", plane="face", chain_width=JR.joint_sizes(order.karat)["ring_wire"],
                   karat=order.karat, stones=PD.union([BS.gem_solid(s) for s in drop.stones]) if drop.stones else None)
    sideways = _turn((0, 0, 1), 90)  # -Y to +X
    end = Body("drop", hung.metal, True, tuple(drop.stones)).moved(_after(_shift(*-hung.pivot), sideways))
    eye = _hook(junction.bodies[0].moved(_after(_shift(*-low), sideways)).solid, 1)  # from the bottom eye's centre
    top = _wires(end.solid)[0][1]
    below = float(end.solid.bounding_box()[3]) - top
    chain = _strand(order, "drop_chain", order.drop_mm + float(low[1]) - eye - below, ring, ring)
    chain = chain.moved(_shift(eye - SLACK - chain.hooks[0]))
    end = end.moved(_shift(chain.hooks[1] - SLACK - top))
    down = _after(_turn((0, 0, 1), -90), _shift(x - SLACK + low[0], low[1], low[2]))
    centre = float(x + low[0])
    bodies = [replace(b.moved(down), follows=centre) for b in (*chain.bodies, end)]
    joints = [Joint("junction", chain.first, chain.wire), Joint(chain.last, "drop", chain.wire)]
    return (bodies, joints, list(chain.solders), [*chain.bought, *drop.bought], [],
            -float(bodies[-1].solid.bounding_box()[1]) + 2 * SLACK + chain.play)


def _station(order: Order) -> Necklace:
    """Stations on equal lengths of chain; the two next to the clasp take up what whole links leave over."""
    stations = [_held(c, f"station_{i + 1}", order.karat)[0] for i, c in enumerate(_castings(order))]
    rest = order.length_mm - _closing_mm(order) - sum(m.taut for m in stations)
    ring, members = _link_ring(order.karat), stations[:1]
    for i, station in enumerate(stations[1:]):
        members += [_strand(order, f"chain_{i + 1}", rest / (len(stations) + 1), ring, ring), station]
    return _with_chain(order, members)


def _bib(order: Order) -> Necklace:
    sections = _castings(order)
    if len(sections) < 2:
        raise NecklaceError(f"bib: {len(sections)} section given, needs at least 2 (one rigid part is kind 'name')")
    members = [_held(sections[0], "section_1", order.karat)[0]]
    for i, c in enumerate(sections[1:]):
        members += [_ring_member(f"section_ring_{i + 1}", *_link_ring(order.karat)),
                    _held(c, f"section_{i + 2}", order.karat)[0]]
    n = _with_chain(order, members)
    for i in range(1, len(sections)):
        a, b, ring = (n.body(name) for name in (f"section_{i}", f"section_{i + 1}", f"section_ring_{i}"))
        (ax, *_), (bx, *_), at = (_centre(x.solid) for x in (a, b, ring))
        n.turns.append(Turn(a.name, b.name, tuple(at), (((0, 0, 1), 360 * (bx - ax) / order.length_mm),)))
    return n


def _name(order: Order) -> Necklace:
    if bool(order.text) == bool(order.parts):
        raise NecklaceError(f"name: give the text or one lettered part, not {'both' if order.text else 'neither'}")
    c = lettered(order.text) if order.text else _castings(order, 1)[0]
    return _with_chain(order, [_held(c, "name", order.karat)[0]])


def lettered(text: str) -> Casting:
    """The name cut out of sheet with an eye at each end (engine/lettering.py), stood up to face +Z."""
    import lettering as LT
    plate = LT.name_plate(text)
    up = _turn((1, 0, 0), -90)
    bb = plate.solid.transform(up).bounding_box()
    (ax, ay), (bx, by) = plate.strokes.bails
    z = (bb[2] + bb[5]) / 2
    return Casting(plate.solid.transform(up), left=(ax, ay, z), right=(bx, by, z), eyes=True)


# --- riviere --------------------------------------------------------------------------------------------------------

def _graded(count: int, centre: float, end: float) -> list[float]:
    """Sizes from the end up to the centre and down again, in GRADE_STEPs."""
    t = 1 - np.abs(np.linspace(-1, 1, count)) if count > 1 else np.ones(1)
    sizes = end + np.round((centre - end) * t / GRADE_STEP) * GRADE_STEP
    return [float(round(min(s, centre), 3)) for s in sizes]


def _most(kind: str, room: float, centre: float, end: float, length) -> list[float]:
    """The graded sizes of the longest row that `length(sizes)` lets into `room`."""
    count = 2
    if length(_graded(count, centre, end)) > room:
        raise NecklaceError(f"{kind}: two of {end:g} mm need {length(_graded(2, centre, end)):.1f} mm, the ordered "
                            f"length leaves {room:.1f}")
    while length(_graded(count + 1, centre, end)) <= room:
        count += 1
    return _graded(count, centre, end)


@dataclass(frozen=True, eq=False)
class _Head:
    """A stone of the riviere, its hinge axis at z = 0. pitch: the least length of its link. bend: what
    each of its joints must turn, sideways and round the neck."""
    host: m3d.Manifold
    stone: E.Stone
    pitch: float
    bend: float


@lru_cache(maxsize=64)
def _head(gem: Gem, size: float, bend_deg: float, karat: int) -> _Head:
    if gem.setting != "prong":
        raise NecklaceError(f"riviere: a link in {gem.setting}: only prong heads are built")
    b = BS.basket(gem.shape, round(gem.length * size / gem.width, 3), size, karat, gem.material)
    up = _shift(0, 0, -(b.bottom + AXIS_UP))
    shut = b.half_width * math.tan(math.radians(bend_deg))  # what the inside of the neckline's bend closes
    return _Head(b.metal.transform(up), _moved(replace(b.stone, extra={"group": 0}), up),
                 max(JT.min_pitch(karat), 2 * b.half_length + J.CLEARANCE + shut), bend_deg)


@lru_cache(maxsize=128)
def _link(head: _Head, pitch: float, karat: int, prev: bool, next_: bool) -> m3d.Manifold:
    """The head on its cast hinge halves (joints.tennis_link runs along Y; this one along X)."""
    return J.tennis_link(pitch, karat, head.host.rotate([0, 0, 90]), prev, next_).rotate([0, 0, -90])


def _looped(link: m3d.Manifold, loop: m3d.Manifold, side: int, name: str) -> m3d.Manifold:
    """An end link with the clasp's loop on its free end, at the hinge's height."""
    out, bb = side * _wires(link)[0 if side < 0 else -1][0 if side < 0 else 1], loop.bounding_box()
    solid = link + loop.translate([side * (out + bb[3] - JR.EMBED), 0, 0])
    if len(solid.decompose()) != 1:
        raise NecklaceError(f"riviere: the clasp's loop does not reach {name}")
    return solid


def _riviere(order: Order) -> Necklace:
    if len(order.gems) != 1 or order.parts:
        raise NecklaceError(f"riviere: {len(order.gems)} gems and {len(order.parts)} parts given, needs the centre "
                            "stone alone (its count follows the length)")
    gem, karat = order.gems[0], order.karat
    end = gem.width if order.end_mm is None else order.end_mm
    if not 0 < end <= gem.width:
        raise NecklaceError(f"riviere: the end stone {end} mm is not between 0 and the centre's {gem.width}")

    def head(size: float) -> _Head:
        share = 360 * (gem.length * size / gem.width + 1.0) / order.length_mm  # one link's part of the round
        return _head(gem, size, BEND_SPARE * share, karat)

    small = head(end)
    first = _looped(_link(small, small.pitch, karat, False, True), _end_loop(order, "b")[0], -1, "the first link")
    last = _looped(_link(small, small.pitch, karat, True, False), _end_loop(order, "a")[0], 1, "the last link")
    pair = [_link(small, small.pitch, karat, True, True).translate([x, 0, 0]) for x in (0.0, small.pitch)]
    play = BC.joint_play(*pair, 2 * JT.RUN)
    ends = _hook(last, 1) - _hook(first, -1)

    def drawn(sizes: list[float]) -> float:
        pitches = [head(s).pitch for s in sizes]
        return ends + sum(pitches) - (pitches[0] + pitches[-1]) / 2 + (len(sizes) - 1) * play

    room = order.length_mm - _closing_mm(order)
    sizes = _most("riviere", room, gem.width, end, drawn)
    spare = (room - drawn(sizes)) / (len(sizes) - 1)  # shared by all links
    heads = [head(s) for s in sizes]
    pitches = [h.pitch + spare for h in heads]
    centres = np.r_[0.0, np.cumsum([(a + b) / 2 for a, b in zip(pitches, pitches[1:])])]
    final = len(heads) - 1
    bodies = []
    for i, (h, p, x) in enumerate(zip(heads, pitches, centres)):
        link = _link(h, round(p, 6), karat, i > 0, i < final)
        if i in (0, final):
            link = _looped(link, _end_loop(order, "a" if i else "b")[0], 1 if i else -1, f"link_{i + 1:03d}")
        bodies.append(Body(f"link_{i + 1:03d}", link, True, (h.stone,), chain="line").moved(_shift(x)))
    joints = tuple(Joint(a.name, b.name, 1.0) for a, b in zip(bodies, bodies[1:]))
    line = Member(tuple(bodies), bodies[0].name, bodies[-1].name, _eye_wire(karat), play * final, joints)
    n = _finished(order, [line], notes=[
        f"{len(sizes)} stones, {gem.width:g} mm at the centre to {end:g} mm at the clasp, "
        f"mean pitch {np.mean(pitches):.2f} mm",
        f"cast interlocked in one straight run, {play * final:.1f} mm shorter than it pulls out"])
    start = line.hooks[0]
    for a, b, x, p, h, k in zip(bodies, bodies[1:], centres, pitches, heads, heads[1:]):
        deg = (h.bend + k.bend) / 2
        n.turns.append(Turn(a.name, b.name, (x + p / 2 - start, 0.0, 0.0), tuple(
            (axis, sign * deg) for axis in ((0, 0, 1), (0, 1, 0)) for sign in (-1, 1))))
    return n


# --- beads ----------------------------------------------------------------------------------------------------------

def _rod(x0: float, x1: float, d: float) -> m3d.Manifold:
    return J.base.cylinder_x(x0, x1, d / 2, DM.segments(d / 2, multiple=4))


def _ball(x: float, d: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(d / 2, DM.segments(d / 2, multiple=4)).translate([float(x), 0, 0])


def _cap(bead_mm: float, window: float, order: Order) -> m3d.Manifold:
    """An end cap for the clasp at -X: a closed frame `window` long inside, x = -window..0, that takes the clasp and
    shows the end knot; on it a cup for the first bead, drilled for the thread. The bead touches it at x = CAP_T."""
    dims = _clasp(order.clasp, order.karat).dims
    wire, across = dims["loop_wire"], dims["loop_id"]
    r, a = (across + wire) / 2, np.linspace(np.pi / 2, 3 * np.pi / 2, 48)
    left = np.c_[r * np.cos(a) - window + across / 2, r * np.sin(a)]
    right = np.c_[-r * np.cos(a) - across / 2, -r * np.sin(a)]
    frame = PD.sweep(np.vstack([left, right]), wire, closed=True, smooth=False)
    wide = float(np.clip(bead_mm / 2, across, 5.0))
    rim = bead_mm / 2 - math.sqrt(bead_mm ** 2 - wide ** 2) / 2
    cup = _rod(0.0, CAP_T + rim, wide) - _ball(CAP_T + bead_mm / 2, bead_mm)
    solid = frame + cup - _rod(-wire, CAP_T + rim + 1.0, BEAD_HOLE)
    if len(solid.decompose()) != 1:
        raise NecklaceError(f"beads: the end cap for a {bead_mm} mm bead is {len(solid.decompose())} bodies")
    return solid


def _beads(order: Order) -> Necklace:
    b = order.beads
    if b is None or order.parts or order.gems:
        raise NecklaceError("beads: give the beads (item, size), and no parts or gems")
    end = b.size_mm if b.end_mm is None else b.end_mm
    if not 2.0 <= end <= b.size_mm:
        raise NecklaceError(f"beads: the end bead {end} mm is not between 2 and the centre's {b.size_mm}")
    dims = _clasp(order.clasp, order.karat).dims
    least = max(dims["loop_id"], KNOT + JR.CLASPS[order.clasp].wire + 2 * J.CLEARANCE)

    def length(sizes: list[float]) -> float:  # between the caps' hooks
        return sum(sizes) + (len(sizes) - 1) * KNOT + b.spacers * (SPACER_T + KNOT) + 2 * (CAP_T + least)

    room = order.length_mm - _closing_mm(order)
    sizes = _most("beads", room, b.size_mm, end, length)
    if b.spacers >= len(sizes):
        raise NecklaceError(f"beads: {b.spacers} spacers between {len(sizes)} beads")
    window = least + (room - length(sizes)) / 2  # what whole beads leave over goes into the two caps
    after = {round((k + 1) * len(sizes) / (b.spacers + 1)) for k in range(b.spacers)}
    bodies, knots, row, x = [], [], [], CAP_T
    for i, d in enumerate(sizes):
        if i:
            knots.append(x + KNOT / 2)
            x += KNOT
        if i in after:
            name = f"spacer_{sum(r['item'] == 'cast spacer' for r in row) + 1}"
            wide = max(0.6 * d, BEAD_HOLE + 1.2)
            bodies.append(Body(name, (_rod(x, x + SPACER_T, wide) - _rod(x - 1, x + SPACER_T + 1, BEAD_HOLE)), True))
            row.append({"item": "cast spacer", "size_mm": round(wide, 2), "part": name})
            knots.append(x + SPACER_T + KNOT / 2)
            x += SPACER_T + KNOT
        bodies.append(Body(f"bead_{i + 1:03d}", _ball(x + d / 2, d) - _rod(x - 1, x + d + 1, BEAD_HOLE), False))
        row.append({"item": b.item, "size_mm": d, "part": f"bead_{i + 1:03d}"})
        x += d
    far = x + CAP_T
    ends = [-KNOT / 2, far + KNOT / 2]
    string = J.base.union([_rod(ends[0], ends[1], THREAD), *(_ball(k, KNOT) for k in (ends[0], *knots, ends[1]))])
    caps = [Body("cap_a", _cap(sizes[0], window, order), True),
            Body("cap_b", _cap(sizes[-1], window, order).rotate([0, 0, 180]).translate([float(far), 0, 0]), True)]
    strung = [caps[0], *bodies, caps[1]]
    joints = tuple(Joint(p.name, "thread", THREAD) for p in strung)
    line = Member((*strung, Body("thread", string, False)), "cap_a", "cap_b", dims["loop_wire"], joints=joints,
                  bought=tuple(_bead_lines(b, sizes, order)))
    row = [{"item": "cast end cap", "part": "cap_a"}, *row, {"item": "cast end cap", "part": "cap_b"}]
    return _finished(order, [line], stringing=[{"no": i + 1, **r, "then": "knot"} for i, r in enumerate(row)],
                     notes=[f"{len(sizes)} beads, a {KNOT} mm knot between each two and inside each end cap"])


def _bead_lines(b: Beads, sizes: list[float], order: Order) -> list[dict]:
    lines = [{"item": b.item, "spec": f"{d:.2f} mm, drilled through {BEAD_HOLE} mm", "karat": None,
              "qty": sizes.count(d)}
             for d in sorted(set(sizes), reverse=True)]
    return [*lines, {"item": "bead thread", "spec": f"{THREAD} mm, {2 * order.length_mm:.0f} mm long (twice the "
                     "necklace, for the knots)", "karat": None, "qty": 1}]


# --- the checks -----------------------------------------------------------------------------------------------------

def _joint_fault(n: Necklace, joint: Joint, seen: dict) -> str | None:
    a, b = n.body(joint.a).solid, n.body(joint.b).solid
    if a.num_tri() < b.num_tri():
        a, b = b, a
    a = _near(a, b)
    key = BK.shape_key(a, b)
    if key not in seen:
        seen[key] = K.escapes(a, b, joint.wire)
    out = seen[key]
    return out and (f"holds: {joint.a} and {joint.b} come apart, free at offset "
                    f"{np.round(np.asarray(out) * joint.wire, 2).tolist()} mm")


def _turn_fault(n: Necklace, turn: Turn) -> str | None:
    a, b = n.body(turn.a).solid, n.body(turn.b).solid
    for axis, deg in turn.ways:
        shared = J.check.overlap(a, b.transform(J.rotation_about(turn.point, axis, deg)))
        if shared > J.check.OVERLAP_MM3:
            return f"turn: {turn.a} and {turn.b} jam {deg:.1f} deg about {axis}, sharing {shared:.4f} mm3"
    return None


def _clash_faults(n: Necklace) -> list[str]:
    boxes = np.array([b.solid.bounding_box() for b in n.assembled])
    pad = J.CLEARANCE
    reaches = np.all(boxes[:, None, :3] - pad <= boxes[None, :, 3:], -1)
    meet = reaches & reaches.T
    out = []
    for i, j in np.argwhere(np.triu(meet, 1)):
        a, b = n.assembled[i], n.assembled[j]
        if a.chain and a.chain == b.chain and not a.stones:
            continue  # two links of one chain: cad.chains checks them
        shared = J.check.overlap(a.solid, b.solid)
        if shared > BK.OVERLAP_MM3:
            out.append(f"clash: {a.name} and {b.name} share {shared:.4f} mm3")
        elif a.cast and b.cast and a.follows is None and b.follows is None:  # what hangs may rest on the chain
            gap = float(a.solid.min_gap(b.solid, 1.0))
            if gap < J.CLEARANCE - J.check.GAP_TOL:
                out.append(f"clash: {a.name} and {b.name} are {gap:.3f} mm apart, {J.CLEARANCE} needed")
    return out


def _encloses(ring: m3d.Manifold, half_width: float) -> bool:
    """A chain along the X axis passes through a closed hole of the solid: in some plane across it, metal goes all
    round the chain. The chain is closed by its clasp, so the two are linked."""
    bb = ring.bounding_box()
    sideways = ring.rotate([0, -90, 0])  # X to Z
    chain = m3d.CrossSection.circle(half_width, 48)
    for x in np.linspace(bb[0], bb[3], 42)[1:-1]:
        cut = sideways.slice(float(x))
        frame = m3d.CrossSection.square([FAR, FAR], True)
        for hole in (frame - cut).decompose():
            if hole.bounds()[2] < FAR / 4 and (chain - hole).area() < 1e-6:
                return True
    return False


def _set_key(m: m3d.Manifold, stones: list) -> tuple:
    """The metal and where each stone sits in it, to 0.01 mm, wherever the part lies."""
    lo, hi = np.split(np.array(m.bounding_box()), 2)
    where = [v for s in stones for v in (*(np.asarray(s.position) - lo), *s.direction, *s.dims)]
    return (round(m.volume(), 2), *np.round([*(hi - lo), *where], 2).tolist(), *(s.shape for s in stones))


def _part_faults(n: Necklace) -> list[str]:
    out, seen = [], {}
    if len({name for name, _ in n.parts}) != len(n.parts):
        out.append("part: two cast parts share a name")
    for name, m in n.parts:
        if m.status() != m3d.Error.NoError or m.volume() <= 0 or len(m.decompose()) != 1:
            out.append(f"part: {name} is not one closed solid ({m.status()}, {len(m.decompose())} bodies)")
        stones = [s for s in n.stones if s.extra["part"] == name]
        if stones:
            key = _set_key(m, stones)
            if key not in seen:  # equal stones in equal metal are checked once
                seen[key] = Q.stone_checks(m, stones)["problems"]
            out += [f"stone: {name}: {p}" for p in seen[key]]
    return out


def failures(n: Necklace) -> list[str]:
    """Everything wrong with the finished solids; [] when it works."""
    out = _part_faults(n)
    if abs(n.length_mm - n.ordered_mm) > LENGTH_TOL:
        out.append(f"length: {n.length_mm:.2f} mm, ordered {n.ordered_mm:.2f} (tolerance {LENGTH_TOL})")
    out += _clash_faults(n)
    seen: dict = {}
    out += [f for f in (_joint_fault(n, j, seen) for j in n.joints) if f]
    out += [f for f in (_turn_fault(n, t) for t in n.turns) if f]
    out += [f for f in [_clasp_fault(n)] if f]
    for a, b in n.solders:
        gap = float(n.body(a).solid.min_gap(n.body(b).solid, 1.0))
        if gap > J.check.SOLDER_GAP:
            out.append(f"solder: {a} and {b} are {gap:.3f} mm apart, {J.check.SOLDER_GAP} at most")
    return out + [f"holds: {name} is not closed round the chain" for name, half in n.encloses
                  if not _encloses(n.body(name).solid, half)]


def _clasp_fault(n: Necklace) -> str | None:
    """The closed clasp holds the first member's loop: the clasp brought round to the start of the run."""
    first, clasp = n.assembled[0], n.body("clasp").solid
    here = clasp.translate([_hook(first.solid, -1) - SLACK - _hook(clasp, 1) + 2 * SLACK, 0, 0])
    loop = _near(first.solid, here)
    out = K.escapes(here, loop, _eye_wire(n.karat)) if J.check.overlap(here, loop) <= BK.OVERLAP_MM3 else "a clash"
    return None if out is None else f"holds: the clasp and {first.name}: {out}"


# --- making one -----------------------------------------------------------------------------------------------------

_MAKERS = {"pendant": _pendant, "y": _y, "station": _station, "riviere": _riviere, "bib": _bib, "name": _name,
           "beads": _beads}


def assemble(order: Order) -> Necklace:
    """The necklace without the proof of its joints (`failures`)."""
    if order.kind not in KINDS:
        raise NecklaceError(f"necklace: kind {order.kind!r} is not one of {KINDS}")
    if not (np.isfinite(order.length_mm) and order.length_mm > 0):
        raise NecklaceError(f"{order.kind}: length {order.length_mm} mm is not a length")
    try:
        return _MAKERS[order.kind](order)
    except NecklaceError:
        raise
    except ValueError as e:  # the errors of chains, joints, seats, bails and lettering, with the kind in front
        raise NecklaceError(f"{order.kind}: {e}") from e


def make(order: Order) -> Necklace:
    """The checked necklace; NecklaceError names every fault."""
    n = assemble(order)
    bad = failures(n)
    if bad:
        raise NecklaceError(f"{order.kind}: {len(bad)} faults: " + "; ".join(bad[:8]))
    return n


def _round(n: Necklace) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(s, angle, points): the closed line the run lies on, every 0.1 mm, its middle (without the clasp) lowest. The
    run follows a circle; a cast part over RIGID_MM long is a chord of it. The radius is the one that closes it."""
    boxes = [(b, b.solid.bounding_box()) for b in n.assembled if b.follows is None]
    rigid = [(bb[0], bb[3]) for b, bb in boxes if b.cast and bb[3] - bb[0] > RIGID_MM]
    end = max(bb[3] for _, bb in boxes)
    chords = np.array([hi - lo for lo, hi in rigid])
    small, large = max([end / 20, *chords / 2]), end
    for _ in range(60):
        r = (small + large) / 2
        turned = (end - chords.sum()) / r + 2 * np.arcsin(chords / (2 * r)).sum()
        small, large = (r, large) if turned > 2 * np.pi else (small, r)
    s = np.arange(0.0, end + 0.1, 0.1)
    step = np.full(len(s), 0.1 / r)
    for lo, hi in rigid:
        here = (s >= lo) & (s <= hi)
        step[here] = 2 * math.asin((hi - lo) / (2 * r)) / here.sum()
    turn = np.cumsum(step)
    middle = n.body("clasp_ring").solid.bounding_box()[0] / 2
    turn -= np.interp(middle, s, turn)
    points = r * np.c_[np.sin(turn), -np.cos(turn)]
    for lo, hi in rigid:  # straight from one end to the other
        k = np.flatnonzero((s >= lo) & (s <= hi))
        t = np.linspace(0, 1, len(k))
        points[k] = (1 - t)[:, None] * points[k[0]] + t[:, None] * points[k[-1]]
        turn[k] = (turn[k[0]] + turn[k[-1]]) / 2
    return s, turn, points


def worn(n: Necklace) -> list[Body]:
    """The bodies closed into a round, the middle of the run lowest: for the render only, never cast or checked."""
    s, turn, points = _round(n)

    def at(x) -> tuple:
        return tuple(np.interp(x, s, v) for v in (turn, points[:, 0], points[:, 1]))

    def bent(xyz: np.ndarray) -> np.ndarray:
        a, x, y = at(xyz[:, 0])
        return np.c_[x - xyz[:, 1] * np.sin(a), y + xyz[:, 1] * np.cos(a), xyz[:, 2]]

    out = []
    for b in n.assembled:
        for piece in b.solid.decompose() if b.chain and not b.cast and b.follows is None else [b.solid]:
            bb = piece.bounding_box()
            if b.name == "thread":
                out.append(replace(b, solid=piece.warp_batch(bent)))
                continue
            middle = (bb[0] + bb[3]) / 2 if b.follows is None else b.follows
            a, x, y = at(middle)
            out.append(replace(b, solid=piece).moved(
                _after(_after(_shift(-middle), _turn((0, 0, 1), math.degrees(a))), _shift(x, y))))
    return out


# --- the necklace row of cad.categories -----------------------------------------------------------------------------

ELEMENT = "necklace"
# words of the reading's type, subtypes, techniques, findings and notes that name a kind; the first hit wins
KIND_WORDS = (("beads", ("pearl strand", "bead strand", "strand of pearls", "strand of beads", "pearl necklace",
                         "bead necklace", "beaded necklace")),
              ("riviere", ("riviere", "rivière", "tennis")),
              ("bib", ("bib", "collar necklace")),
              ("name", ("name necklace", "nameplate", "name plate")),
              ("station", ("station", "stations", "by the yard")),
              ("y", ("y-necklace", "y necklace", "lariat")))
STYLE_OF = {"rolo": "belcher"}  # taxonomy chain names that cad.chains calls otherwise
BEAD_DEFAULT = 7.0  # a bead the reading gives no size for: flagged in the notes
DROP_DEFAULT = 50.0  # a Y's drop the reading gives no length for: flagged in the notes
GRADE_END = 0.6  # end stone of a graduated row over its centre stone when only one size is read: flagged


def _words(spec) -> str:
    bits = [spec.piece.type, *spec.piece.subtypes, *spec.techniques, *spec.motifs, spec.notes or ""]
    return " ".join([*map(str, bits), *(f"{f.type} {f.detail}" for f in spec.findings)]).lower().replace("_", " ")


def kind_of(spec) -> str:
    text = _words(spec)
    return next((kind for kind, words in KIND_WORDS if any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)),
                "pendant")


def read(spec, length_mm: float | None = None, karat: int = 18) -> tuple[Order, list[str]]:
    """(the order a reading asks for, what was assumed). A pendant's body comes from cad.pendant_build; a bib's
    sections are solids that no reading holds: PlanGap."""
    import recommend as R
    from cad import pendant_intent as PI
    kind, notes = kind_of(spec), []
    if length_mm is None:
        length_mm = DEFAULT_LENGTH
        notes.append(f"no length ordered: {DEFAULT_LENGTH} mm (18 in, the most common), confirm with the customer")
    order = Order(kind, float(length_mm), int(karat), _chain_read(spec, PI.chain_width(spec)))
    if kind == "bib":
        raise PlanGap("bib: a reading gives no sections; order it with its rigid sections as Castings")
    if kind == "name":
        text = PI.text_of(spec)
        if not text:
            raise PlanGap("name: the reading quotes no text to set")
        return replace(order, text=text), notes
    if kind == "beads":
        notes.append(f"beads: no size in a reading, {BEAD_DEFAULT} mm assumed, confirm with the customer")
        return replace(order, beads=Beads("pearl" if "pearl" in _words(spec) else "bead", BEAD_DEFAULT)), notes
    if kind == "pendant":
        return order, notes
    if not spec.stones:
        raise PlanGap(f"{kind}: the reading has no stones to build it from")
    sizes = [s["size"] for s in R.recommend(spec, karat=karat).stones]
    gems = tuple(Gem(g.role, g.shape, float(s["length"]), float(s["width"]), int(g.count), g.setting, g.arrangement,
                     "diamond" if g.colour in ("colourless", "white") else g.colour, i)
                 for i, (g, s) in enumerate(zip(spec.stones, sizes)))
    if kind == "y":
        notes.append(f"y: no drop length in a reading, {DROP_DEFAULT} mm assumed, confirm with the customer")
        gems = tuple(sorted(gems, key=lambda g: (g.width, -g.group)))  # the big one, or else the main one, drops
        return replace(order, gems=gems, drop_mm=DROP_DEFAULT), notes
    if kind == "station":
        return replace(order, gems=gems), notes
    if len({g.shape for g in gems}) > 1:
        raise PlanGap(f"riviere: mixed cuts {sorted({g.shape for g in gems})}: one cut is built")
    big, end = max(gems, key=lambda g: g.width), min(g.width for g in gems)
    if len(gems) == 1 and big.arrangement == "graduated_row":
        end = round(GRADE_END * big.width / GRADE_STEP) * GRADE_STEP
        notes.append(f"riviere: one size read for a graduated row, {end:g} mm at the clasp assumed")
    return replace(order, gems=(big,), end_mm=end), notes


def _chain_read(spec, width: float) -> ChainSpec:
    read_ = next((f.type.split(".", 1)[1] for f in spec.findings if f.type.startswith("chain.")), "cable")
    style = STYLE_OF.get(read_, read_)
    if style not in K.STYLES:
        raise PlanGap(f"chain.{read_}: no such chain is drawn; known: {', '.join(sorted(K.STYLES))}")
    return ChainSpec(style, width)


def _as_order(params: dict) -> Order:
    p = dict(params)
    return Order(**p | {"chain": ChainSpec(**p["chain"]), "gems": tuple(Gem(**g) for g in p["gems"]), "parts": (),
                        "beads": Beads(**p["beads"]) if p["beads"] else None})


def design(spec, fit, *, id_mm, us_size, karat, overrides, stone_type, order: dict | None = None):
    """cad.categories: the reading and the ordered length as a DesignIntent. No finger: fit, id_mm, us_size are not
    used."""
    from cad import pendant_intent as PI
    from cad.intent import DesignIntent, Element, StoneIntent
    want, notes = read(spec, (order or {}).get("length_mm"), int(karat or 18))
    element = Element(ELEMENT, "finding", f"necklace.{want.kind}", "cad.necklaces", params=asdict(want))
    if want.kind == "pendant":  # its body, bail and stones are the pendant builder's
        it = PI.design(spec, karat=want.karat, overrides=overrides, stone_type=stone_type)
        it.category, it.id_mm = "necklace", None
        it.elements.append(element)
        it.notes += notes
        return it
    try:
        n = assemble(want)
    except NecklaceError as e:
        raise PlanGap(str(e)) from e
    chained = want.kind not in ("riviere", "beads")
    element.covers = [f"finding:{f.type}" for f in spec.findings
                      if f.type in ("clasp.lobster", "jump_ring") or chained and f.type.startswith("chain")]
    if spec.head is not None and n.stones and spec.head.style in ("head.prong_4", "head.basket", "head.bezel"):
        element.covers.append("head.style")
    it = DesignIntent(spec.piece.type, None, want.karat, spec.metal.colour or "yellow", spec.symmetry, [element],
                      category="necklace", cast_bodies=len(n.parts), notes=[*notes, *n.notes])
    for s in n.stones:
        it.stones.append(StoneIntent(s.shape, s.size_mm, s.position, s.direction, s.setting,
                                     f"{ELEMENT}_{s.extra['part']}", s.extra["group"], s.x_axis))
    it.counts = coverage.counts(spec, it.stones, {0: len(n.stones)} if want.kind == "riviere" else None)
    it.missing = coverage.gaps(spec, it.elements, it.counts)
    return it


def build(d: dict, ref, karat: int) -> Assembly:
    """cad.categories: the intent's necklace, checked, as an Assembly of its cast parts on the casting tray."""
    from cad import pendant_build as PB
    element = next((e for e in d["elements"] if e["name"] == ELEMENT), None)
    if element is None:
        raise PlanGap(f"necklace: the intent has no {ELEMENT!r} element")
    order = replace(_as_order(element["params"]), karat=int(karat))
    asm = Assembly(meta={"report": []})
    if order.kind == "pendant":
        asm = PB.build({**d, "elements": [e for e in d["elements"] if e["name"] != ELEMENT]}, ref, karat)
        bought = asm.meta.get("bought", [])
        order = replace(order, parts=(Casting(
            asm.union(), tuple(asm.export_stones()), pivot=tuple(asm.meta["pivot"]),
            ring=next((b["solid"] for b in bought), None),
            bought=tuple({k: v for k, v in b.items() if k != "solid"} for b in bought)),))
    try:
        n = make(order)
    except NecklaceError as e:
        raise PlanGap(str(e)) from e
    if order.kind != "pendant":
        for name, solid in n.parts:
            asm.add(Part(f"{ELEMENT}_{name}", "connector", solid,
                         [StonePlacement.from_export(s, f"{ELEMENT}_{name}") for s in n.stones
                          if s.extra["part"] == name]))
    asm.meta["bought"], asm.meta["stringing"] = n.findings, n.stringing
    asm.meta["report"].append({"element": ELEMENT, "built": element["template"], "length_mm": round(n.length_mm, 2),
                               "ordered_mm": n.ordered_mm, "joints_checked": len(n.joints), "notes": n.notes})
    return asm


__all__ = ["Beads", "Body", "Casting", "ChainSpec", "KINDS", "LENGTH_TOL", "Necklace", "NecklaceError", "Order",
           "assemble", "build", "design", "failures", "kind_of", "lettered", "make", "read", "worn"]
