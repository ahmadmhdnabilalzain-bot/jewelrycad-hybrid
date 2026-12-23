"""Necklace chains as exact solids: every link is one closed solid, equal links are copies of one solid.

    build("cable", 450, clasp_mm=14)                          # CAST: laid out straight, links >= 0.3 mm apart
    drape("cable", path_points_mm, 0.25, 1.1)                 # BOUGHT: drawn along a path, for the render only

Cast or bought. cable, curb, figaro, belcher, box and paperclip can be cast as loose links, or bought as machine
chain. snake, rope and ball are BOUGHT ONLY (BOUGHT_ONLY says why); asking for them as cast raises BoughtOnlyError.

How the links hold. Every style but two is a run of closed rings: the wires do not touch and the ring axes have
linking number +-1, so no motion at all takes them apart. Ball (a bar whose heads are wider than the holes of the hollow
balls) and snake (a flange behind each segment's lip) are caught, not linked: measured with joints.escape_offset.

What is modelled. Ball: hollow balls and dumbbell bars, as made. Rope: closed round rings, each through the last,
winding in three strands; a machine rope passes each ring through more than one other and is denser. Snake: turned
segments with wavy edges, hooked into each other; the real one is a folded strip, this has its look and its movement.

Sizes, mm: `wire` is the round wire (box: strip thickness, belcher: band thickness, snake: plate, ball: bar);
`width` is the outside of a link across the run and `length` along it (box and belcher: equal; rope: the width of
the whole rope; figaro: a short link; ball: ball diameter and ball pitch; snake: outside diameter and segment pitch).
The proportions were laid out for wires of the thickness wire + gap, which keeps the gap at every size."""
from __future__ import annotations

import itertools
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache

import manifold3d as m3d
import numpy as np

import detail_metrics as DM
import findings as F
import joints as J

from .bracelets import chain as C
from .bracelets import check
from .bracelets.model import BraceletError

CAST_GAP = C.GAP  # the castability rule's 0.3 mm plus the facets
BOUGHT_GAP = 0.06  # of the wire: machine links hang on each other; drawn just clear of contact
BOUGHT_ONLY = {
    "snake": "its segments are hooked inside each other with no room for investment",
    "rope": "its rings lie against each other; 0.3 mm apart they no longer make a rope",
    "ball": "its bars are caught inside hollow balls, whose cores cannot be cleaned out",
}
CAST_WIRE = 1.2  # default cast wire at 18k: between the designers' ring wire (0.6-1.0) and the 1.4 bracelet cable
MIN_CAST_WIRE = F.RULES["jump_ring_wire_range"][0]  # a chain link is a load-bearing ring
SOFTEN = 4.0  # drape: the path is averaged over this many chain widths, so a polyline corner bends several joints
OVERLAP = 1e-3  # of wire^3: boolean noise of touching facets
AXIS_HALF = 6.0  # mm, half length at which a wire axis is drawn before it is brought to size
AXIS_POINTS = 96  # points of a ring axis kept for the linking number

LENGTH_AIM = 0.3  # mm, a cast chain pulled taut against the order
# (half length, half width) of the wire axis, in units of wire + gap
CABLE, PAPERCLIP = (1.6, 1.15), (3.9, 1.2)
CURB = (C.curb_link(C.CURB_WIRE).half_length / (C.CURB_WIRE + C.GAP),) * 2
PAPERCLIP_CAP = 1.0  # the round end of a paperclip link, in half widths; the rest of it is straight
FIGARO_SHORT, FIGARO_LONG = 3, 1.1  # short links per long one; extra length of the long one, in short link lengths
BOX_HALF = 1.75  # outer half side of a box link, in units of wire + gap, beyond half a wire
BOX_FILL = 0.8  # the strip takes at most this much of the next link's hole; the rest lets the joint bend
BELCHER_HALF, BELCHER_BAND = 1.85, 1.3  # mean radius in wire + gap; band width in wires
BEND_ROOM = 0.25  # of the wire: room between the flat faces of box links, or they jam in a bend
# rope: ring radius, pitch, ring centre off the axis; the ring's normal: lean from the run, bearing round it (rad);
# turn per ring (deg). Searched for the shortest pitch at which all rings stay one unit clear and each links the next;
# of the results this one looks most like a rope: three strands of rings winding round the run
ROPE_RING, ROPE_PITCH, ROPE_OFFSET, ROPE_LEAN, ROPE_BEARING, ROPE_TURN = 2.1, 0.785, 1.3386, 0.7936, 3.9379, 126.343
ROPE_ROOM = 0.15  # of the wire, between rings: with less the inside of a bend jams
SNAKE_WIRE, SNAKE_PITCH, SNAKE_WAVES = 0.09, 0.42, 4  # of the outside diameter; waves round the edge
SNAKE_ROOM = 0.4  # of the plate, between segments: their wavy edges lean together in a bend
BALL_WIRE, BALL_PITCH, BALL_WALL = 0.18, 1.22, 0.10  # of the ball diameter


class ChainError(ValueError):
    """A chain that cannot be built or fails its checks; the message names the step, the part and the number."""


class BoughtOnlyError(ChainError):
    """A style that only exists as machine chain was asked for as cast links."""


@dataclass(frozen=True, eq=False)
class Unit:
    """One kind of link, centred on the origin, the run along +X, lying flat in XY."""
    name: str
    solid: m3d.Manifold
    axis: np.ndarray | None  # the closed wire axis; None for a part that is caught, not linked
    half: float  # centre to the joint with either neighbour, along the run
    reach: float  # centre to its outer tip, along the run


@dataclass(frozen=True, eq=False)
class Pattern:
    """A style at one size: the units repeat along the run, each turned `turn` degrees more than the last."""
    style: str
    units: tuple[Unit, ...]
    turn: float
    wire: float
    width: float
    length: float
    ends: tuple[int, ...]  # units a chain may end on

    def unit(self, i: int) -> Unit:
        return self.units[i % len(self.units)]


@dataclass
class Chain:
    """A finished chain. links: one closed solid each, in order; axes: their wire axes, None where caught.
    joint_play: how far each joint pulls out from where the links are placed. achieved_mm: pulled taut, outer tip
    to outer tip, clasp included. A drape's length is the length it is drawn at, its joint_play the drawing's own."""
    style: str
    cast: bool
    karat: int
    wire: float
    width: float
    length: float
    links: list[m3d.Manifold]
    axes: list[np.ndarray | None]
    pitch: float  # mean centre to centre, as placed
    joint_play: list[float]
    ordered_mm: float
    achieved_mm: float
    clasp_mm: float
    bought: list[dict] = field(default_factory=list)  # spec sheet lines, as findings.Finding.bought
    notes: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.links)

    def named(self) -> list[tuple[str, m3d.Manifold]]:
        return [(f"link_{i:03d}", m) for i, m in enumerate(self.links)]

    def metal(self) -> m3d.Manifold:
        return m3d.Manifold.compose(self.links)


# --- One link of each style -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Size:
    """What a style is drawn from, mm; width or length None = the style's own proportion."""
    wire: float
    width: float | None
    length: float | None
    gap: float
    fine: bool  # the print-detail tessellation of a cast part

    @property
    def unit(self) -> float:
        return self.wire + self.gap

    def halves(self, along: float, across: float) -> tuple[float, float]:
        """Half length and half width of the wire axis: as asked, a missing one in the style's proportion."""
        a = None if self.length is None else (self.length - self.wire) / 2
        b = None if self.width is None else (self.width - self.wire) / 2
        if a is None and b is None:
            return along * self.unit, across * self.unit
        return (b * along / across if a is None else a), (a * across / along if b is None else b)

    def side(self, style: str, default: float) -> float:
        """The one size of a link that is as long as it is wide."""
        if self.width is not None and self.length is not None and abs(self.width - self.length) > 1e-6:
            raise ChainError(f"{style}: size: a link is as long as wide, asked {self.length} long x {self.width} wide")
        return self.width if self.width is not None else self.length if self.length is not None else default


def _wire_solid(path: np.ndarray, size: Size) -> m3d.Manifold:
    if size.fine:
        return C.tube(C.evenly(path), size.wire)
    return C.tube(C.evenly(path, size.wire / 4), size.wire, DM.segments(size.wire / 2))


def _thin(path: np.ndarray) -> np.ndarray:
    return path[np.linspace(0, len(path), AXIS_POINTS, endpoint=False).astype(int)]


def _turned(points: np.ndarray, degrees: float) -> np.ndarray:
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return points @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])


def _axis_gap(a: np.ndarray, b: np.ndarray, wire: float) -> Callable[[float], float]:
    """Clearance of two round wires when b is moved along the run."""
    def gap(x: float) -> float:
        d = a[:, None] - (b + [x, 0, 0])[None]
        return float(np.sqrt((d * d).sum(-1)).min()) - wire
    return gap


def _solid_gap(a: m3d.Manifold, b: m3d.Manifold, wire: float) -> Callable[[float], float]:
    return lambda x: float(a.min_gap(b.translate([x, 0, 0]), wire))


def taut_pitch(style: str, near: Callable[[float], float], far: Callable[[float], float], gap: float,
               longest: float) -> float:
    """The longest pitch that keeps `gap` between neighbours (`near`) and between links two apart (`far`)."""
    tries = np.linspace(longest, longest / 4, 61)
    clear = [near(float(p)) for p in tries]
    hit = next((i for i, g in enumerate(clear) if g >= gap), None)
    if hit is None:
        raise ChainError(f"{style}: pitch: the wire does not pass through the next link: {max(clear):.3f} mm clear at "
                         f"best, {gap:.3f} needed (a wider link or a thinner wire)")
    low, high = float(tries[hit]), float(tries[max(hit - 1, 0)])
    for _ in range(12):
        mid = (low + high) / 2
        low, high = (mid, high) if near(mid) >= gap else (low, mid)
    if far(2 * low) < gap:
        raise ChainError(f"{style}: pitch: links two apart come within {far(2 * low):.3f} mm, {gap:.3f} needed "
                         "(a longer link or a thinner wire)")
    return low


def _wire_axis(size: Size, a: float, b: float, cap: float, twist: float) -> np.ndarray:
    """The axis of an oval link, centred. The ends are `cap` long and the rest straight; twist > 0 is a curb."""
    cap = min(a, cap)
    big = AXIS_HALF / cap  # chain.centreline steps at the spacing of a cast link: drawn large, a fine one is as smooth
    curb = C.curb_link(C.CURB_WIRE)
    nominal = curb.pitch / curb.half_length * AXIS_HALF
    link = C.Link(size.wire * big, AXIS_HALF, b * big, 2.0 if twist else 2.5, nominal, twist,
                  curb.flatten if twist else 1.0, bool(twist), not twist)
    stretch = 2 * (a - cap)
    axis = C.centreline(link, stretch * big) / big - [stretch / 2, 0, 0]
    return _eased(axis, stretch / 2, cap, size.wire) if twist and stretch else axis


def _eased(axis: np.ndarray, straight: float, cap: float, wire: float) -> np.ndarray:
    """A long curb link with the corner rounded where its twist starts (|x| = straight); its ends, which hold the
    neighbours, stay as they are."""
    around = int(1.2 * wire / np.linalg.norm(axis[1] - axis[0]))
    total = np.cumsum(np.vstack([np.zeros(3), axis[-around:], axis, axis[:around]]), axis=0)
    mean = (total[2 * around + 1:] - total[:-2 * around - 1]) / (2 * around + 1)
    share = np.clip((straight + 0.55 * cap - np.abs(axis[:, :1])) / (0.3 * cap), 0, 1)
    share = share * share * (3 - 2 * share)
    return axis * (1 - share) + mean * share


def _oval_pattern(style: str, size: Size, along: float, across: float, cap: float, turn: float,
                  twist: float = 0.0) -> Pattern:
    a, b = size.halves(along, across)
    if min(a, b) <= size.wire / 2:
        raise ChainError(f"{style}: size: a {2 * a + size.wire:.2f} x {2 * b + size.wire:.2f} mm link of "
                         f"{size.wire} mm wire has no hole")
    axis = _wire_axis(size, a, b, cap * b, twist)
    ring = C.evenly(axis, max(size.unit / 20, 4 * b / 400))
    pitch = taut_pitch(style, _axis_gap(ring, _turned(ring, turn), size.wire),
                       _axis_gap(ring, _turned(ring, 2 * turn), size.wire), size.gap, 2 * a)
    solid = _wire_solid(axis, size)
    if twist:
        solid = _cut_flat(solid, axis, size.wire)
    unit = Unit("link", solid, _thin(axis), pitch / 2, a + size.wire / 2)
    return Pattern(style, (unit,), turn, size.wire, 2 * b + size.wire, 2 * a + size.wire, (0,))


def _cut_flat(solid: m3d.Manifold, axis: np.ndarray, wire: float) -> m3d.Manifold:
    """The diamond cut of a curb link: top and bottom flat (chain.CUT_DEPTH)."""
    half = float(np.abs(axis[:, 2]).max()) + C.CUT_DEPTH * wire / 2
    reach = 4 * float(np.abs(axis).max() + wire)
    return solid ^ m3d.Manifold.cube([reach, reach, 2 * half], True)


def cable(size: Size) -> Pattern:
    return _oval_pattern("cable", size, *CABLE, np.inf, 90.0)


def paperclip(size: Size) -> Pattern:
    return _oval_pattern("paperclip", size, *PAPERCLIP, PAPERCLIP_CAP, 90.0)


def curb(size: Size) -> Pattern:
    return _oval_pattern("curb", size, *CURB, np.inf, 0.0, C.curb_link(C.CURB_WIRE).twist_deg)


def figaro(size: Size) -> Pattern:
    """Curb links, every fourth one long: the same ends with a straight piece between, so every joint is a curb's."""
    base = curb(size)
    short = base.units[0]
    extra = FIGARO_LONG * base.length / 2
    a, b = (base.length - size.wire) / 2, (base.width - size.wire) / 2
    axis = _wire_axis(size, a + extra, b, a, C.curb_link(C.CURB_WIRE).twist_deg)
    long = Unit("long link", _cut_flat(_wire_solid(axis, size), axis, size.wire), _thin(axis),
                short.half + extra, short.reach + extra)
    return Pattern("figaro", (short,) * FIGARO_SHORT + (long,), 0.0, size.wire, base.width, base.length,
                   tuple(range(FIGARO_SHORT + 1)))


def _quarter_turned(style: str, solid: m3d.Manifold, axis: np.ndarray, side: float, size: Size,
                    room: float = 0.0) -> Pattern:
    """Equal links as long as wide, each upright to the last, at the pitch measured on the solid: neighbours clear
    by the gap, or by `room` when that is more."""
    extra = max(room - size.gap, 0.0)
    clear = _solid_gap(solid, solid.rotate([90, 0, 0]), size.wire + size.gap)
    pitch = taut_pitch(style, lambda x: clear(x) - extra,
                       _solid_gap(solid, solid, size.wire + size.gap), size.gap, side - size.wire)
    return Pattern(style, (Unit("link", solid, _thin(axis), pitch / 2, side / 2),), 90.0, size.wire, side, side, (0,))


def belcher(size: Size) -> Pattern:
    """Round links of a wide band, flat inside and round outside (D section)."""
    side = size.side("belcher", 2 * BELCHER_HALF * size.unit + size.wire)
    inner, band = side / 2 - size.wire, BELCHER_BAND * size.wire
    if inner <= band / 2:
        raise ChainError(f"belcher: size: a {side:.2f} mm link of {size.wire} mm band has a {2 * inner:.2f} mm hole, "
                         f"the {band:.2f} mm wide band does not pass")
    t = np.linspace(-np.pi / 2, np.pi / 2, DM.segments(band / 2, np.pi) + 1)
    flat = 0.35 * size.wire  # straight side of the D before its dome
    dome = np.c_[inner + flat + (size.wire - flat) * np.cos(t), band / 2 * np.sin(t)]
    section = m3d.CrossSection([np.vstack([[inner, -band / 2], dome, [inner, band / 2]])])
    solid = m3d.Manifold.revolve(section, max(DM.segments(side / 2), 48))
    return _quarter_turned("belcher", solid, _circle(side / 2 - size.wire / 2), side, size)


def _circle(radius: float) -> np.ndarray:
    t = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    return radius * np.c_[np.cos(t), np.sin(t), np.zeros_like(t)]


def _slab(side: float, corner: float, height: float) -> m3d.Manifold:
    square = m3d.CrossSection.square([side - 2 * corner] * 2, True)
    return m3d.Manifold.extrude(square.offset(corner, m3d.JoinType.Round, 2.0, 4 * DM.segments(corner, np.pi / 2)),
                                height).translate([0, 0, -height / 2])


def box(size: Size) -> Pattern:
    """Square links of flat strip, each upright to the last; the strip nearly fills the hole."""
    t, bevel = size.wire, 0.15 * size.wire
    side = size.side("box", 2 * BOX_HALF * size.unit + t)
    hole = side - 2 * t
    strip = min(hole - 2 * size.gap - 0.02 * t, BOX_FILL * hole)
    if strip < t:
        raise ChainError(f"box: size: a {side:.2f} mm link of {t} mm strip leaves a {hole:.2f} mm hole for a strip "
                         f"{strip:.2f} mm wide, at least {t} needed")
    outer = m3d.Manifold.batch_hull([_slab(side, 0.5 * t, strip - 2 * bevel),
                                     _slab(side - 2 * bevel, 0.5 * t - bevel, strip)])
    solid = outer - _slab(hole, 0.1 * t, 2 * strip)
    return _quarter_turned("box", solid, _square_axis(side / 2 - t / 2), side, size, BEND_ROOM * t)


def _square_axis(half: float) -> np.ndarray:
    return C.evenly(half * np.array([[1, -1, 0], [1, 1, 0], [-1, 1, 0], [-1, -1, 0]], float), half / 60)


def rope(size: Size) -> Pattern:
    """Round rings winding round the run, each through the last."""
    if size.length is not None:
        raise ChainError(f"rope: size: the ring follows from the rope's width, no link length is taken "
                         f"(asked {size.length})")
    side = np.array([0.0, -np.sin(ROPE_BEARING), np.cos(ROPE_BEARING)])  # square to the run and to the ring's normal
    normal = np.array([np.cos(ROPE_LEAN), *np.sin(ROPE_LEAN) * np.array([np.cos(ROPE_BEARING), np.sin(ROPE_BEARING)])])
    flat = _circle(ROPE_RING)
    ring = flat[:, :1] * np.cross(side, normal) + flat[:, 1:2] * side + [0, ROPE_OFFSET, 0]
    widest = 2 * float(np.hypot(ring[:, 1], ring[:, 2]).max())
    least = size.wire * (1 + ROPE_ROOM)
    scale = least if size.width is None else (size.width - size.wire) / widest
    if scale < least - 1e-9:
        raise ChainError(f"rope: size: {size.wire} mm wire is too thick for a {size.width} mm rope, which takes at "
                         f"most {size.width / (widest * (1 + ROPE_ROOM) + 1):.3f}")
    axis = scale * ring
    unit = Unit("ring", _wire_solid(axis, size), _thin(axis), scale * ROPE_PITCH / 2,
                float(axis[:, 0].max()) + size.wire / 2)
    return Pattern("rope", (unit,), ROPE_TURN, size.wire, scale * widest + size.wire, 2 * scale * ROPE_RING + size.wire,
                   (0,))


def _turned_part(profile: list[tuple[float, float]], radius: float, count: int | None = None) -> m3d.Manifold:
    """A profile of (x along the run, radius) points turned about the run."""
    section = m3d.CrossSection([np.array([(r, x) for x, r in profile])], m3d.FillRule.NonZero)
    return m3d.Manifold.revolve(section, count or DM.segments(radius, multiple=4)).rotate([0, 90, 0])


def snake(size: Size) -> Pattern:
    """Segments turned from a hook profile: a band with a lip at its front, and behind it a neck whose flange sits
    behind the lip of the next segment back. The whole segment is bent into waves round its edge."""
    outside = size.width if size.width is not None else size.wire / SNAKE_WIRE
    pitch = size.length if size.length is not None else SNAKE_PITCH * outside
    t, g, ro = size.wire, SNAKE_ROOM * size.wire, outside / 2
    flange, lip = ro - t - g, ro - t - g - 0.8 * t
    neck = lip - g
    need = 3 * t + 3 * g
    if neck - t <= 0 or pitch < need:
        raise ChainError(f"snake: size: {t} mm plate in a {outside:.2f} mm chain of {pitch:.2f} mm segments leaves a "
                         f"neck of {2 * neck:.2f} mm (over {2 * t:.2f} needed) and needs segments of {need:.2f} mm")
    front, b = pitch - g, 0.45 * t
    back = -2 * g - 2 * t  # pulled taut: the flange up to the next lip, the rest of the segment is room to bend
    profile = [(back, neck - t), (t, neck - t), (t, ro - t), (front - t, ro - t), (front - t, lip), (front, lip),
               (front, ro - b), (front - b, ro), (b, ro), (0, ro - b), (0, neck), (back + t, neck),
               (back + t, flange), (back, flange)]
    waves = 0.055 * outside

    def bend(v: np.ndarray) -> np.ndarray:
        return v + np.c_[waves * np.cos(SNAKE_WAVES * np.arctan2(v[:, 2], v[:, 1])) - pitch / 2, 0 * v[:, 1:]]
    solid = _turned_part(profile, ro, 16 * SNAKE_WAVES).warp_batch(bend)
    unit = Unit("segment", solid, None, pitch / 2, float(solid.bounding_box()[3]))
    return Pattern("snake", (unit,), 0.0, t, outside, pitch, (0,))


def ball(size: Size) -> Pattern:
    """Hollow balls on bars; a bar's round heads are wider than the holes it comes in by."""
    across = size.width if size.width is not None else size.wire / BALL_WIRE
    pitch = size.length if size.length is not None else BALL_PITCH * across
    w, wall = size.wire, BALL_WALL * across
    outer, inner, hole, head = across / 2, across / 2 - wall, 0.7 * w, 0.95 * w
    rest = np.sqrt(max(inner ** 2 - hole ** 2, 0)) - np.sqrt(head ** 2 - hole ** 2) - size.gap  # head behind its hole
    if rest < head + size.gap / 2:
        raise ChainError(f"ball: size: two {2 * head:.2f} mm heads do not fit in a {across:.2f} mm ball with a "
                         f"{2 * inner:.2f} mm hollow ({w} mm bar is too thick)")
    if pitch < across + size.gap:
        raise ChainError(f"ball: size: {across:.2f} mm balls at a {pitch:.2f} mm pitch touch, over "
                         f"{across + size.gap:.2f} needed")
    shell = _shell(outer, inner, hole)
    half = pitch / 2 - rest
    knob = m3d.Manifold.sphere(head, DM.segments(head, multiple=4))
    bar = m3d.Manifold.cylinder(2 * half, w / 2, w / 2, DM.segments(w / 2), True).rotate([0, 90, 0])
    bar = bar + knob.translate([half, 0, 0]) + knob.translate([-half, 0, 0])
    return Pattern("ball", (Unit("ball", shell, None, rest, outer), Unit("bar", bar, None, half, half + head)),
                   0.0, w, across, pitch, (0,))


def _shell(outer: float, inner: float, hole: float) -> m3d.Manifold:
    def arc(radius: float, sign: int) -> list[tuple[float, float]]:
        end = np.arcsin(hole / radius)
        t = np.linspace(end, np.pi - end, DM.segments(radius, np.pi) + 1)[::sign]
        return [(float(radius * np.cos(a)), float(radius * np.sin(a))) for a in t]
    return _turned_part(arc(outer, 1) + arc(inner, -1), outer)


STYLES: dict[str, Callable[[Size], Pattern]] = {
    "cable": cable, "curb": curb, "figaro": figaro, "belcher": belcher, "box": box, "rope": rope, "snake": snake,
    "paperclip": paperclip, "ball": ball}


@lru_cache(maxsize=32)
def _pattern(style: str, size: Size) -> Pattern:
    """The style at one size, checked: whole links, free of each other, that cannot come apart."""
    pattern = STYLES[style](size)
    _check_units(pattern)
    _check_joints(pattern, size.gap)
    return pattern


def _checked_pattern(style: str, wire: float, width: float | None, length: float | None, cast: bool) -> Pattern:
    if style not in STYLES:
        raise ChainError(f"chain: style {style!r} is not one of {sorted(STYLES)}")
    for name, value in (("wire", wire), ("width", width), ("length", length)):
        if value is not None and not (np.isfinite(value) and value > 0):
            raise ChainError(f"{style}: size: {name} {value} mm is not a size")
    gap = CAST_GAP if cast else BOUGHT_GAP * wire
    return _pattern(style, Size(float(wire), width, length, gap, cast))


# --- Checks on the finished solids ------------------------------------------------------------------------

def linking_number(a: np.ndarray, b: np.ndarray) -> int:
    """Gauss linking integral of two closed axes: +-1 when one ring goes through the other, 0 when apart."""
    da, db = np.roll(a, -1, 0) - a, np.roll(b, -1, 0) - b
    r = (a + da / 2)[:, None] - (b + db / 2)[None]
    dist = np.sqrt((r * r).sum(-1))
    return int(round(float(((r * np.cross(da[:, None], db[None])).sum(-1) / dist ** 3).sum() / (4 * np.pi))))


def escapes(a: m3d.Manifold, b: m3d.Manifold, wire: float) -> tuple | None:
    """Where b comes free of a, or None when a alone holds it: joints.escape_offset, with both enlarged to a 1 mm
    wire, because its search step is made for walls over 0.5 mm."""
    a, b = (m.scale([1 / wire] * 3) for m in (a, b))
    box_a, box_b = np.array(a.bounding_box()), np.array(b.bounding_box())
    return J.escape_offset(a, b, reach=float((box_a[3:] - box_a[:3] + box_b[3:] - box_b[:3]).max()), tilts=False)


def _pose(pattern: Pattern, i: int, x: float) -> np.ndarray:
    """Unit i with its centre at x on a straight run."""
    out = np.zeros((3, 4))
    out[:, :3] = _turned(np.eye(3), i * pattern.turn).T
    out[0, 3] = x
    return out


def _joint(pattern: Pattern, i: int) -> tuple[m3d.Manifold, m3d.Manifold]:
    """Units i and i + 1 as they stand in a straight run."""
    a, b = pattern.unit(i), pattern.unit(i + 1)
    return a.solid.transform(_pose(pattern, i, 0.0)), b.solid.transform(_pose(pattern, i + 1, a.half + b.half))


def _check_units(pattern: Pattern) -> None:
    for u in pattern.units:
        if u.solid.status() != m3d.Error.NoError or u.solid.volume() <= 0:
            raise ChainError(f"{pattern.style}: body: the {u.name} is not a closed solid ({u.solid.status()})")
        bodies = len(u.solid.decompose())
        if bodies != 1:
            raise ChainError(f"{pattern.style}: body: the {u.name} is {bodies} pieces, expected 1")


def _check_joints(pattern: Pattern, gap: float) -> None:
    """Every kind of joint: clear by the gap (facets allowed for), and held for good."""
    need = F.MIN_CLEARANCE if gap == CAST_GAP else 0.5 * gap
    for i in range(len(pattern.units)):
        a, b = _joint(pattern, i)
        names = f"{pattern.unit(i).name} and {pattern.unit(i + 1).name}"
        clear = float(a.min_gap(b, 2 * gap))
        if clear < need:
            raise ChainError(f"{pattern.style}: clearance: {names} are {clear:.3f} mm apart, {need:.3f} needed")
        if not _held(pattern, i, a, b):
            raise ChainError(f"{pattern.style}: holds: {names} come apart")


def _held(pattern: Pattern, i: int, a: m3d.Manifold, b: m3d.Manifold) -> bool:
    ua, ub = pattern.unit(i), pattern.unit(i + 1)
    if ua.axis is None or ub.axis is None:
        return escapes(a, b, pattern.wire) is None
    return abs(linking_number(ua.axis, _turned(ub.axis, pattern.turn) + [ua.half + ub.half, 0, 0])) == 1


@lru_cache(maxsize=32)
def _plays(pattern: Pattern) -> tuple[float, ...]:
    """How far each kind of joint (unit i to i + 1) pulls out from where it is placed, measured on the solids."""
    out = []
    for i in range(len(pattern.units)):
        a, b = (m.scale([1 / pattern.wire] * 3) for m in _joint(pattern, i))  # joint_play's limits suit a 1 mm wire
        touch = next((float(x) for x in np.arange(0.25, 2 * pattern.length / pattern.wire, 0.25)
                      if J.check.overlap(a, b.translate([x, 0, 0])) > check.OVERLAP_MM3), 0.0)
        try:
            out.append(C.joint_play(a, b, touch) * pattern.wire)
        except BraceletError as e:
            raise ChainError(f"{pattern.style}: play: joint {i}: {e}") from e
    return tuple(out)


def failures(chain: Chain) -> list[str]:
    """Everything wrong with the links as placed: bodies, overlaps between any two links, joints that do not hold."""
    out = [f"body: link {i} is not one closed solid" for i, m in enumerate(chain.links)
           if m.status() != m3d.Error.NoError or m.volume() <= 0]
    noise = OVERLAP * chain.wire ** 3
    for i, j in _close_pairs(chain.links):
        shared = abs((chain.links[i] ^ chain.links[j]).volume())
        if shared > noise:
            out.append(f"overlap: links {i} and {j} share {shared:.2g} mm3 (the path bends too sharply there or "
                       "crosses itself)")
    for i, (a, b) in enumerate(zip(chain.axes, chain.axes[1:])):
        if a is not None and b is not None and abs(linking_number(a, b)) != 1:
            out.append(f"holds: links {i} and {i + 1} are not through each other")
    return out


def _close_pairs(links: list[m3d.Manifold]) -> list[tuple[int, int]]:
    boxes = np.array([m.bounding_box() for m in links])
    meet = np.all((boxes[:, None, :3] <= boxes[None, :, 3:]) & (boxes[None, :, :3] <= boxes[:, None, 3:]), axis=-1)
    return [(int(i), int(j)) for i, j in np.argwhere(np.triu(meet, 1))]


def _verified(chain: Chain) -> Chain:
    bad = failures(chain)
    if bad:
        raise ChainError(f"{chain.style}: {len(bad)} faults: " + "; ".join(bad[:5]))
    return chain


# --- A chain laid out straight, to cast -------------------------------------------------------------------

def _count(pattern: Pattern, run: float, plays: tuple[float, ...]) -> tuple[int, float]:
    """(links, taut length) nearest to `run`, outer tip to outer tip, among the units a chain may end on."""
    best, along, i = None, pattern.unit(0).reach, 0
    while best is None or along <= run + 2 * pattern.length:
        taut = along + pattern.unit(i).reach
        if i and i % len(pattern.units) in pattern.ends and (best is None or abs(taut - run) < abs(best[1] - run)):
            best = (i + 1, taut)
        along += pattern.unit(i).half + pattern.unit(i + 1).half + plays[i % len(plays)]
        i += 1
    if best[0] < 3:
        raise ChainError(f"{pattern.style}: length: a {run:.1f} mm run holds {best[0]} links, at least 3 are needed")
    return best


def _cut_to(style: str, run: float, wire: float, width: float | None, length: float | None) -> tuple:
    """(pattern, plays, links, taut) for a cast run: the nearest whole number of links, then the link's own length takes
    what is left, so the pitch follows from the order and is never typed. A link size the caller asked for is kept:
    then only the count changes (a box or belcher link is as long as wide, so its asked width holds it too)."""
    pattern = _checked_pattern(style, wire, width, length, True)
    plays = _plays(pattern)
    count, taut = _count(pattern, run, plays)
    square = style in ("box", "belcher")                        # as long as wide: the two move together
    held = None if square else pattern.width
    size, last = pattern.length, None
    asked = length is not None or (square and width is not None)
    for _ in range(6):
        if asked or abs(taut - run) <= LENGTH_AIM:
            return pattern, plays, count, taut
        slope = count - 1 if last is None else (taut - last[1]) / (size - last[0])
        last, size = (size, taut), size + (run - taut) / slope
        pattern = _checked_pattern(style, wire, held, size, True)
        plays = _plays(pattern)
        taut = _taut(pattern, count, plays)
    raise ChainError(f"{style}: length: {count} links come to {taut:.2f} mm, {run:.2f} wanted within {LENGTH_AIM}: "
                     "ask for another length or wire")


def _taut(pattern: Pattern, count: int, plays: tuple[float, ...]) -> float:
    """Outer tip to outer tip of `count` links pulled taut, as `_count` adds them up."""
    steps = sum(pattern.unit(i).half + pattern.unit(i + 1).half + plays[i % len(plays)] for i in range(count - 1))
    return pattern.unit(0).reach + steps + pattern.unit(count - 1).reach


def _run_length(style: str, length_mm: float, clasp_mm: float) -> float:
    run = length_mm - clasp_mm
    if not (np.isfinite(run) and clasp_mm >= 0 and run > 0):
        raise ChainError(f"{style}: length: {length_mm} mm ordered less {clasp_mm} mm of clasp leaves no chain")
    return float(run)


def _centres(pattern: Pattern, count: int) -> np.ndarray:
    steps = [pattern.unit(i).half + pattern.unit(i + 1).half for i in range(count - 1)]
    return pattern.unit(0).reach + np.r_[0.0, np.cumsum(steps)]


def build(style: str, length_mm: float, wire: float | None = None, width: float | None = None,
          length: float | None = None, clasp_mm: float = 0.0, karat: int = 18) -> Chain:
    """A CAST chain laid out straight from x = 0. length_mm: ordered, measured taut, with clasp_mm of it taken by the
    clasp and its rings. The links are cast apart, so the run as cast is shorter by the play of its joints."""
    if style in BOUGHT_ONLY:
        raise BoughtOnlyError(f"{style}: cast: this chain is bought only: {BOUGHT_ONLY[style]}")
    wire = F.karat_value(CAST_WIRE, "round", karat) if wire is None else wire
    floor = F.karat_value(MIN_CAST_WIRE, "round", karat)
    if wire < floor:
        raise ChainError(f"{style}: cast: {wire} mm wire is under the {floor} mm a cast {karat}k link needs")
    run = _run_length(style, length_mm, clasp_mm)
    pattern, plays, count, taut = _cut_to(style, run, wire, width, length)
    poses = [_pose(pattern, i, x) for i, x in enumerate(_centres(pattern, count))]
    chain = _placed(pattern, poses, True, karat, length_mm, taut + clasp_mm, clasp_mm)
    chain.joint_play = [plays[i % len(plays)] for i in range(count - 1)]
    slack = sum(chain.joint_play)
    chain.notes = [f"cast chain: {count} links of {pattern.wire:.2f} mm wire, {pattern.width:.2f} mm wide",
                   f"{chain.achieved_mm:.1f} mm pulled taut (ordered {length_mm:.1f}); cast {slack:.1f} mm "
                   "shorter, the play of its joints"]
    return _verified(chain)


def _placed(pattern: Pattern, poses: list[np.ndarray], cast: bool, karat: int, ordered: float, achieved: float,
            clasp: float) -> Chain:
    units = [pattern.unit(i) for i in range(len(poses))]
    links = [u.solid.transform(p) for u, p in zip(units, poses)]
    axes = [None if u.axis is None else u.axis @ p[:, :3].T + p[:, 3] for u, p in zip(units, poses)]
    centres = np.array([p[:, 3] for p in poses])
    pitch = float(np.linalg.norm(np.diff(centres, axis=0), axis=1).mean())
    return Chain(pattern.style, cast, karat, pattern.wire, pattern.width, pattern.length, links, axes, pitch, [],
                 float(ordered), float(achieved), float(clasp))


# --- A bought chain along a path, for the render ----------------------------------------------------------

def spec_line(style: str, wire: float, width: float, length_mm: float, karat: int = 18) -> dict:
    """The spec-sheet line of a bought chain, in the form of findings.Finding.bought."""
    return {"item": f"{style} chain", "spec": f"{wire:.2f} mm wire, {width:.1f} mm wide, {length_mm:.0f} mm long",
            "karat": karat, "qty": 1}


def _sampled(points: np.ndarray, step: float) -> tuple[np.ndarray, np.ndarray]:
    """(the open polyline at an even spacing, the arc length of each input point)."""
    along = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    at = np.linspace(0.0, along[-1], int(np.ceil(along[-1] / step)) + 1)
    return np.column_stack([np.interp(at, along, axis) for axis in points.T]), along


def _softened(path: np.ndarray, window: int) -> np.ndarray:
    """The path averaged over 2 * window + 1 samples; the two ends stay where they are."""
    window = min(window, len(path) - 1)
    if window < 1:
        return path
    padded = np.vstack([2 * path[0] - path[window:0:-1], path, 2 * path[-1] - path[-2:-window - 2:-1]])
    total = np.vstack([np.zeros(3), np.cumsum(padded, axis=0)])
    return (total[2 * window + 1:] - total[:-2 * window - 1]) / (2 * window + 1)


def _path_points(style: str, path_points_mm) -> np.ndarray:
    points = np.asarray(path_points_mm, float)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all():
        raise ChainError(f"{style}: path: needs at least 2 finite points of 3 coordinates, got shape {points.shape}")
    if (np.linalg.norm(np.diff(points, axis=0), axis=1) < 1e-9).any():
        raise ChainError(f"{style}: path: two points in a row are the same")
    return points


def _steps_along(path: np.ndarray, spans: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Joints walked along the path, each exactly spans[i] (straight) from the last; and their sample index. The path
    runs on straight past its end by the last link."""
    ahead = (path[-1] - path[-2]) / np.linalg.norm(path[-1] - path[-2])
    path = np.vstack([path, path[-1] + ahead * float(spans.sum())])
    at, joint, joints, places = 0, path[0], [path[0]], [0.0]
    for span in spans:
        while np.linalg.norm(path[at + 1] - joint) < span:
            at += 1
        start, edge = path[at] - joint, path[at + 1] - path[at]
        a, b, c = edge @ edge, start @ edge, start @ start - span ** 2
        t = (-b + np.sqrt(b * b - a * c)) / a
        joint = path[at] + t * edge
        joints.append(joint)
        places.append(at + t)
    return np.array(joints), np.array(places)


def _plane_normal(points: np.ndarray) -> np.ndarray:
    """The normal of the plane the path lies nearest to; for a straight path, one square to it."""
    _, size, axes = np.linalg.svd(points - points.mean(0), full_matrices=True)
    if len(size) < 2 or size[1] < 1e-6 * size[0]:
        across = np.cross(axes[0], np.eye(3)[np.abs(axes[0]).argmin()])
        return across / np.linalg.norm(across)
    return axes[2]


def _carried(style: str, tangents: np.ndarray, start: np.ndarray) -> np.ndarray:
    """`start` carried along the path without twisting about it."""
    out = [start]
    for i, (a, b) in enumerate(itertools.pairwise(tangents)):
        axis, c = np.cross(a, b), float(a @ b)
        if c < -0.999:
            raise ChainError(f"{style}: path: it turns back on itself at link {i}")
        n = out[-1]
        out.append(n * c + np.cross(axis, n) + axis * (axis @ n) / (1 + c))
    return np.array(out)


def _ups(style: str, up, points: np.ndarray, along: np.ndarray, at: np.ndarray, tangents: np.ndarray) -> np.ndarray:
    """The way each link faces, square to the run. `at`: the arc length of each link."""
    if up is None:
        first = _plane_normal(points)
        first = first - tangents[0] * (first @ tangents[0])
        if np.linalg.norm(first) < 0.1:
            first = _plane_normal(points[:2])
        return _carried(style, tangents, first / np.linalg.norm(first))
    given = np.asarray(up, float)
    if given.shape not in ((3,), points.shape):
        raise ChainError(f"{style}: up: needs one direction or one per path point {points.shape}, got {given.shape}")
    ups = np.tile(given, (len(at), 1)) if given.ndim == 1 else np.column_stack(
        [np.interp(at, along, axis) for axis in given.T])
    ups = ups - tangents * (ups * tangents).sum(1)[:, None]
    size = np.linalg.norm(ups, axis=1)
    if size.min() < 1e-3:
        raise ChainError(f"{style}: up: at link {int(size.argmin())} it points along the chain")
    return ups / size[:, None]


def drape(style: str, path_points_mm, wire: float, width: float | None = None, length: float | None = None,
          karat: int = 18, up=None, clasp_mm: float = 0.0) -> Chain:
    """A BOUGHT chain drawn along a 3D polyline, for the render only: .links are the placed links, evenly pitched.
    The path is the middle of the chain, its length the taut length of the chain without its clasp. up: which way flat
    links face, one direction or one per path point (the skin's normal); None: square to the path's own plane."""
    points = _path_points(style, path_points_mm)
    pattern = _checked_pattern(style, wire, width, length, False)
    step = min(u.half for u in pattern.units) / 2
    path, along = _sampled(points, step)
    path = _softened(path, int(round(SOFTEN * pattern.width / step / 2)))
    path, _ = _sampled(path, step)
    run = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
    count, taut = _count(pattern, run, (0.0,))
    tip = pattern.unit(0).reach - pattern.unit(0).half  # the first link's joint stands this far in from its tip
    spans = np.array([2 * pattern.unit(i).half for i in range(count)])
    joints, places = _steps_along(path, np.r_[tip, spans] if tip > 1e-9 else spans)
    joints, places = joints[-count - 1:], places[-count - 1:]
    tangents = np.diff(joints, axis=0) / spans[:, None]
    at = np.clip((places[1:] + places[:-1]) / 2 / (len(path) - 1), 0, 1) * along[-1]
    ups = _ups(style, up, points, along, at, tangents)
    middles = (joints[1:] + joints[:-1]) / 2
    poses = [np.c_[np.c_[t, np.cross(u, t), u] @ _turned(np.eye(3), i * pattern.turn).T, m]
             for i, (t, u, m) in enumerate(zip(tangents, ups, middles))]
    chain = _placed(pattern, poses, False, karat, float(along[-1]) + clasp_mm, taut + clasp_mm, clasp_mm)
    plays = _plays(pattern)
    chain.joint_play = [plays[i % len(plays)] for i in range(count - 1)]
    chain.bought = [spec_line(style, pattern.wire, pattern.width, chain.achieved_mm, karat)]
    chain.notes = [f"bought {style} chain: {count} links drawn for the render, never cast"]
    return _verified(chain)


__all__ = ["BOUGHT_ONLY", "BoughtOnlyError", "Chain", "ChainError", "STYLES", "build", "drape", "escapes", "failures",
           "linking_number", "spec_line"]
