"""Tennis and bar-link line bracelets: one stone per link, neighbours joined by a riveted pin hinge.

Each link is a claw basket (seat.py) on solid roots; its +X side carries hinge half "a", its -X side half "b", so a
link threads onto the next and the bought pin holds both (audit SURFACE-01: the old open tab slid out).
    tennis  the hinges sit as close to the stones as the claws and the knuckles allow (GLBR-0031)
    line    a solid bar of BAR_GAP carries the hinge away from the +X side, so it shows (GLBR-0013, SURFACE-26)

Length: as many whole links as fit; what is left over goes, half each, into the plain tabs of the two end links.
Heights are the basket's: girdle plane z = 0, hinge axis low, so the bracelet curls round the wrist."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import manifold3d as m3d
import numpy as np

import export as E
import findings as F
import joints as J
from joints.base import box

from . import ends, seat, sizing
from .model import BraceletError, Design, Piece

MIN_HINGE = 4.5  # shortest three-knuckle rivet hinge at 18k; a heavier karat needs more (_hinge_length)
LEAF = 0.5  # hinge leaf, all of it inside the root or bar it is fused to
ROOT_T = 1.2  # thickness of leaves, bars and tabs (GLBR-0013 block 1.1-1.3, GLBR-0031 frame 1.2), karat-scaled
ROOT_IN = 1.2  # a root reaches this far in from the hinge, under the stone
ROOT_MIN = 0.5  # ... and never less than this
HOOD = 0.5  # metal of a root over the turning knuckles (min.wall.18k.stuller)
FRAME_TOP = -0.05  # top of the basket's girdle frame (seat.basket)
LIGHT = 0.8  # open width left under the culet between the two roots
SLIVER = 5e-4  # where walls cross almost edge to edge: edges shorter than this collapse, or the STL has needle faces
PAVILION_GAP = 0.2  # roots stay this far off the stone: only the basket touches it
BAR_GAP = 1.7  # the visible bar: gives the GLBR-0013 pitch (6.5-7.3 for 4 mm stones)
BAR_W = 1.4  # its width; the designer's 0.70 x 0.65 bar carries an eye, this one carries a hinge leaf
TAB_W = 2.2  # end tab: wider than the eye wire it carries


@dataclass(frozen=True)
class Setting:
    """One stone's basket with where its hinges go."""
    basket: seat.Basket
    reach: float  # stone centre to the nearest possible hinge axis
    axis_z: float


@dataclass(frozen=True)
class Layout:
    settings: tuple  # Setting per link
    centres: tuple  # x of each stone
    axes: tuple  # x of each hinge axis
    run: float


# --- the joint: the one place that knows which joint the links use ------------------------------------------

@lru_cache(maxsize=None)
def _hinge_length(karat: int) -> float:
    """The shortest hinge whose knuckles are each at least half as long as they are thick (findings rule)."""
    d = J.hinge(2 * MIN_HINGE, karat).dims
    return max(MIN_HINGE, math.ceil((d["n"] * d["od"] / 2 + (d["n"] - 1) * d["axial_gap"]) * 20) / 20)


@lru_cache(maxsize=None)
def link_joint(karat: int) -> J.Joint:
    """The joint between two links, axis across the bracelet at the origin: side "a" to -X, side "b" to +X."""
    across = J.rotation_about((0, 0, 0), (0, 0, 1), -90)
    return J.hinge(_hinge_length(karat), karat, leaf_len=LEAF, thick=ROOT_T).placed(across)


def _leaf_start(joint: J.Joint) -> float:
    """Distance from the axis at which a link's own metal may begin."""
    return float(joint.anchors["b"].point[0]) - LEAF


# --- one link ------------------------------------------------------------------------------------------------

def _axis_height(baskets: list, karat: int) -> float:
    """One height for every hinge axis of the bracelet: knuckles level with the lowest basket's underside, and low
    enough to turn under the girdle frame."""
    joint = link_joint(karat)
    under_frame = FRAME_TOP - seat.FRAME_T - _leaf_start(joint)
    return min(min(b.bottom for b in baskets) + joint.dims["od"] / 2, under_frame)


def _setting(b: seat.Basket, axis_z: float, karat: int) -> Setting:
    """The basket with its hinges as close as the claws, the light opening and the knuckles allow."""
    reach = max(b.half_length + J.CLEARANCE / 2, _leaf_start(link_joint(karat)) + ROOT_MIN + LIGHT / 2)
    return Setting(b, reach, axis_z)


def _root(s: Setting, sign: int, karat: int) -> m3d.Manifold:
    """The solid wall between the stone and a hinge at `reach`, as wide as the girdle frame: it carries the leaf and
    rises over the knuckles, so a claw leg the hinge clearance cuts into is backed by metal, never cut off."""
    start = _leaf_start(link_joint(karat))
    inner = max(s.reach - start - ROOT_IN, LIGHT / 2)
    half = s.basket.stone.dims[1] / 2 + 0.15  # seat.basket: the frame is the stone + 0.3
    top = min(s.axis_z + start + HOOD, FRAME_TOP)
    block = box(sorted((sign * inner, sign * (s.reach - J.CLEARANCE / 2))), (-half, half),
                (s.axis_z - F.karat_value(ROOT_T, "flat", karat) / 2, top))
    return block - seat.gem_solid(s.basket.stone, PAVILION_GAP)


def _bar(s: Setting, sign: int, end: float, width: float, karat: int) -> m3d.Manifold:
    """A solid bar from under the stone out to `end` (distance from the stone centre)."""
    t = F.karat_value(ROOT_T, "flat", karat)
    bar = box(sorted((sign * LIGHT / 2, sign * end)), (-width / 2, width / 2),
              (s.axis_z - t / 2, s.axis_z + t / 2))
    return bar - seat.gem_solid(s.basket.stone, PAVILION_GAP)


def _hinged(metal: m3d.Manifold, s: Setting, side: str, distance: float, karat: int) -> m3d.Manifold:
    """The link with hinge half `side` fused at `distance` from the stone centre."""
    sign = 1 if side == "a" else -1
    joint = link_joint(karat)
    if distance > s.reach:
        arm = _bar(s, sign, distance - _leaf_start(joint), BAR_W, karat)
    else:
        arm = _root(s, sign, karat)
    return joint.placed(_shift(sign * distance, s.axis_z)).fuse(metal + arm, side)


def _tabbed(metal: m3d.Manifold, s: Setting, sign: int, distance: float, karat: int) -> tuple:
    """(the link with a plain tab and the cast end eye at `distance`, the end fitting)."""
    fitting = ends.end(sign * distance, s.axis_z, sign, karat)
    return metal + _bar(s, sign, distance, TAB_W, karat) + fitting.eye, fitting


def _shift(x: float, z: float) -> np.ndarray:
    return np.hstack([np.eye(3), [[float(x)], [0.0], [float(z)]]])


# --- the run -------------------------------------------------------------------------------------------------

def _layout(settings: tuple, bar: float, run: float) -> Layout:
    """As many links as fit in `run`, cycling through `settings`; the rest is shared by the two end tabs."""
    def shortest(n: int) -> float:
        chain = [settings[i % len(settings)] for i in range(n)]
        tabs = chain[0].basket.half_length + chain[-1].basket.half_length
        return tabs + sum(a.reach + bar + b.reach for a, b in zip(chain, chain[1:]))

    n = 0
    while shortest(n + 1) <= run:
        n += 1
    if n < 2:
        raise BraceletError(f"line: a run of {run:.1f} mm holds {n} links, needs at least 2 "
                            f"(two links take {shortest(2):.1f} mm)")
    chain = tuple(settings[i % len(settings)] for i in range(n))
    centres, axes = [(run - shortest(n)) / 2 + chain[0].basket.half_length], []
    for a, b in zip(chain, chain[1:]):
        axes.append(centres[-1] + a.reach + bar)
        centres.append(axes[-1] + b.reach)
    return Layout(chain, tuple(centres), tuple(axes), run)


def _links(layout: Layout, bar: float, karat: int) -> tuple:
    """([metal of each link in place], start fitting, finish fitting); equal inner links are built once."""
    last = len(layout.settings) - 1
    halves: dict = {}

    def start_half(s: Setting) -> m3d.Manifold:
        if id(s) not in halves:
            halves[id(s)] = _hinged(s.basket.metal, s, "b", s.reach, karat)
        return halves[id(s)]

    whole: dict = {}
    out, fittings = [], []
    for i, (s, x) in enumerate(zip(layout.settings, layout.centres)):
        if i == 0:
            metal, fitting = _tabbed(s.basket.metal, s, -1, x, karat)
            metal = _hinged(metal, s, "a", s.reach + bar, karat)
        elif i == last:
            metal, fitting = _tabbed(start_half(s), s, 1, layout.run - x, karat)
        else:
            if id(s) not in whole:
                whole[id(s)] = _hinged(start_half(s), s, "a", s.reach + bar, karat)
            metal, fitting = whole[id(s)], None
        if fitting:
            fittings.append((fitting.ring_name, fitting.ring.translate([x, 0, 0])))
        out.append(metal.as_original().simplify(SLIVER).translate([x, 0, 0]))
    return out, *fittings


def build(design: Design) -> Piece:
    if design.kind not in ("tennis", "line"):
        raise BraceletError(f"line: cannot build bracelet kind {design.kind!r}")
    if not design.gems:
        raise BraceletError(f"line: a {design.kind} bracelet needs at least one stone, the design has none")
    karat = design.karat
    target, how = sizing.flexible_length(design)
    bar = BAR_GAP if design.kind == "line" else 0.0
    baskets = [seat.basket(g.shape, g.length, g.width, karat, g.material) for g in design.gems]
    axis_z = _axis_height(baskets, karat)
    settings = tuple(_setting(b, axis_z, karat) for b in baskets)
    layout = _layout(settings, bar, target - ends.closing_length(karat))
    metals, ring_a, ring_b = _links(layout, bar, karat)

    names = [f"link_{i:02d}" for i in range(len(metals))]
    pins = [f"pin_{i:02d}" for i in range(len(layout.axes))]
    joint = link_joint(karat)
    pin = joint.body("pin").solid
    hardware = [(n, pin.translate([x, 0, s.axis_z])) for n, x, s in zip(pins, layout.axes, layout.settings)]
    links = [*zip(names, names[1:]), *zip(names, pins), (names[0], ring_a[0]), (names[-1], ring_b[0])]
    stones = [seat.placed(s.basket, x)[1] for s, x in zip(layout.settings, layout.centres)]
    return Piece(design.kind, list(zip(names, metals)), layout.run + ends.closing_length(karat), target, stones,
                 [*hardware, ring_a, ring_b], links,
                 [*(dict(b, qty=b["qty"] * len(pins)) for b in joint.bought), *ends.bought(karat)],
                 _notes(design, layout, how))


def _notes(design: Design, layout: Layout, how: str) -> list:
    read = sum(g.count for g in design.gems)
    n = len(layout.settings)
    pitch = (layout.centres[-1] - layout.centres[0]) / (n - 1)
    unknown = sorted({g.shape for g in design.gems} - set(E.CUTS))
    square = [f"{', '.join(unknown)}: export.py has no such cut and models it with a square outline"] if unknown else []
    return [f"closed length: {how}",
            f"{n} stones at a mean pitch of {pitch:.2f} mm; the photo reading counted {read}", *square]


__all__ = ["build", "link_joint"]
