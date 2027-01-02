"""Tennis and bar-link line bracelets: one stone per link, neighbours joined by a riveted pin hinge.

Each link is a claw basket (seat.py) on solid roots; its +X side carries hinge half "a", its -X side half "b", so a
link threads onto the next and the bought pin holds both (audit SURFACE-01: the old open tab slid out).
A box clasp read in the photo is cast on the two end links (joints.box_clasp, with its safety catch when that was
read too); otherwise the ends carry eyes, jump rings and a bought lobster (ends.py).
    tennis  the hinges sit as close to the stones as the claws and the knuckles allow (GLBR-0031)
    line    a solid bar of BAR_GAP carries the hinge away from the +X side, so it shows (GLBR-0013, SURFACE-26)

Length: as many whole links as fit; what is left over goes, half each, into the plain tabs of the two end links.
Heights are the basket's: girdle plane z = 0, hinge axis low, so the bracelet curls round the wrist."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

import manifold3d as m3d
import numpy as np

import export as E
import findings as F
import joints as J
import seats
import weight
from joints.base import box
from joints.box_clasp import EMBED as CLASP_EMBED, delivered, measured_apart

from . import ends, seat, sizing, taut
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
TIP = 0.3  # least depth of a link's end under a hinge's clearance: less is a sharp corner, thinner than prints
PAVILION_GAP = 0.2  # roots stay this far off the stone: only the basket touches it
WEB = 0.43  # metal between a hinge's clearance and a stone's seat: over the 0.4 a wax-pattern casting fills
BAR_GAP = 1.7  # the visible bar: gives the GLBR-0013 pitch (6.5-7.3 for 4 mm stones)
BAR_W = 1.4  # its width; the designer's 0.70 x 0.65 bar carries an eye, this one carries a hinge leaf
TAB_W = 2.2  # end tab: wider than the eye wire it carries
SAFETY_FINDINGS = {"safety_catch", "finding.safety_catch"}
# on a line bracelet the light version leaves these links whole: with their ring ends open bench.shown_loss sees the
# metal gone, through the marquise from above and beside the princess from the line's end (GLBR-0013)
SHOWS_ON_LINE = {"marquise", "princess"}


@dataclass(frozen=True)
class Setting:
    """One stone's basket with where its hinges go."""
    basket: seat.Basket
    reach: float  # stone centre to the nearest possible hinge axis
    axis_z: float
    light: bool = False  # the lighter version's link: no backing under the ring's ends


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
    """One height for every hinge axis of the bracelet: knuckles level with the lowest basket's underside, low enough to
    turn under the girdle frame, and low enough that a WEB of metal stays between their clearance and every stone's
    seat (close links put a hinge under its stone's end)."""
    joint = link_joint(karat)
    under_frame = FRAME_TOP - seat.FRAME_T - _leaf_start(joint)
    z = min(min(b.bottom for b in baskets) + joint.dims["od"] / 2, under_frame)
    clear = joint.dims["od"] / 2 + J.CLEARANCE + WEB
    for b in baskets:
        z = min(z, _under_seat(b, _setting(b, z, karat).reach, z, clear))
    return z


def _under_seat(b: seat.Basket, reach: float, z: float, clear: float) -> float:
    """The highest z, not over `z`, at which an axis `reach` from the stone centre is `clear` from its seat."""
    along_z = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0]], float)  # x-z drawn as x-y, at y = 0
    polys = seat.gem_solid(b.stone, PAVILION_GAP).transform(along_z).slice(0.0).to_polygons()
    a = np.vstack(polys)
    ab = np.vstack([np.roll(q, -1, 0) - q for q in polys])
    def gap(at: np.ndarray) -> float:
        t = np.clip(((at - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0.0, 1.0)
        return float(np.linalg.norm(a + ab * t[:, None] - at, axis=1).min())
    while min(gap(np.array([reach, z])), gap(np.array([-reach, z]))) < clear:
        z -= 0.01
    return z


def _setting(b: seat.Basket, axis_z: float, karat: int) -> Setting:
    """The basket with its hinges as close as the claws, the light opening and the knuckles allow."""
    reach = max(b.half_length + J.CLEARANCE / 2, _leaf_start(link_joint(karat)) + ROOT_MIN + LIGHT / 2)
    return Setting(b, reach, axis_z)


def _ring_end(s: Setting, sign: int) -> m3d.Manifold:
    """The middle of the lower ring's end wall and of the backing behind it, on the side `sign`, as wide as the ring's
    own hole. The light version takes it out where a root holds that side: it lies under the stone on the wrist side and
    the sides of the root hide it, so no view as worn sees it go. A side held by a bar keeps its wall, for the bar joins
    the basket through it."""
    L, W = s.basket.stone.dims
    low_w = seat.LOW_SHARE * W
    half = low_w / 2 - min(F.karat_value(seat.WALL, "flat", 18), 0.3 * low_w) + 0.01
    ring_top = -(E.CUTS.get(s.basket.stone.shape, E.CUTS["round"])[3] * W + 0.35)
    return box(sorted((0.0, sign * L)), (-half, half), (s.basket.bottom - 1.0, ring_top + 0.01))


def _blunt(s: Setting, sign: int, karat: int) -> m3d.Manifold:
    """What the hinge's clearance would leave as a sharp corner at the basket's bottom on the side `sign`: everything
    under TIP high between the clearance and a face TIP deep. Empty where the clearance does not cross the bottom."""
    r = link_joint(karat).dims["od"] / 2 + J.CLEARANCE
    down = s.axis_z - s.basket.bottom
    if abs(down) >= r:
        return m3d.Manifold()
    up = down - TIP
    back = math.sqrt(r * r - up * up) if abs(up) < r else r
    return box(sorted((sign * (s.reach - back), sign * (s.reach + r))), (-s.basket.half_width - 1, s.basket.half_width + 1),
               (s.basket.bottom - 1.0, s.basket.bottom + TIP))


def _root(s: Setting, sign: int, karat: int) -> m3d.Manifold:
    """The solid wall between the stone and a hinge at `reach`, as wide as the girdle frame: it carries the leaf and
    rises over the knuckles, so a claw leg the hinge clearance cuts into is backed by metal, never cut off."""
    start = _leaf_start(link_joint(karat))
    inner = max(s.reach - start - ROOT_IN, LIGHT / 2)
    half = s.basket.stone.dims[1] / 2 + 0.15  # seat.basket: the frame is the stone + 0.3
    top = min(s.axis_z + start + HOOD, FRAME_TOP)
    low = s.axis_z - F.karat_value(ROOT_T, "flat", karat) / 2
    # close links: the hinge's clearance cuts into the end of the basket's lower ring and would leave a skin of it over
    # the light hole, so the root reaches down behind it to the basket's bottom
    if s.reach - link_joint(karat).dims["od"] / 2 - J.CLEARANCE < seat.LOW_SHARE * s.basket.stone.dims[0] / 2:
        low = min(low, s.basket.bottom)
    block = box(sorted((sign * inner, sign * (s.reach - J.CLEARANCE / 2))), (-half, half), (low, top))
    # out of the basket's light opening over the frame's height: a root standing in it reads as this stone's seat being
    # unlike its twins' (bench.gem_fit). It is joined to the frame all round and reaches in below it
    return block - seat.gem_solid(s.basket.stone, PAVILION_GAP) - seat.opening(s.basket.stone, karat)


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
        blunt = _blunt(s, sign, karat)
        metal, arm = metal - blunt, arm - blunt
        if s.light:  # the middle only: at the sides the root and the ring stay, or one sees through from beside the line
            end = _ring_end(s, sign)
            metal, arm = metal - end, arm - end
    return joint.placed(_shift(sign * distance, s.axis_z)).fuse(metal + arm, side)


def _tabbed(metal: m3d.Manifold, s: Setting, sign: int, distance: float, karat: int) -> tuple:
    """(the link with a plain tab and the cast end eye at `distance`, the end fitting)."""
    fitting = ends.end(sign * distance, s.axis_z, sign, karat)
    return metal + _bar(s, sign, distance, TAB_W, karat) + fitting.eye, fitting


def _clasp(design: Design, baskets: list, axis_z: float, length: float | None = None, deck: float | None = None,
           top: float | None = None):
    """The box clasp as read, along the bracelet: box (side "a") to -X, tongue to +X, origin at the mouth, wrist face
    level with the links' underside. None when no box clasp was read."""
    if "clasp.box" not in design.findings:
        return None
    width = max(b.stone.dims[1] for b in baskets) + 0.3  # as wide as the girdle frame; the spring may raise it
    # the cast tongue holds at 18k only: below it the spring is made of cold worked sheet
    clasp = J.box_clasp(width, design.karat, safety=bool(design.findings & SAFETY_FINDINGS),
                        made=delivered(design.karat) == "cold worked", length=length, deck=deck)
    clasp.dims["asked_width"] = width
    height = clasp.anchors["a"].thick
    z = axis_z - F.karat_value(ROOT_T, "flat", design.karat) / 2 + height / 2
    if top is not None:  # a box with stones on it: its deck is level with the row, and it is deeper than the links
        z = top - height / 2
    return clasp.placed(J.rotation_about((0, 0, 0), (0, 0, 1), -90)).placed(_shift(0.0, z))


@lru_cache(maxsize=8)
def _order_count(design: Design) -> int:
    """The stones the order has: as many as its 18k bracelet, whose box carries none, sets."""
    return len(build(replace(design, karat=18, light=False)).stones)


CLIP_SHARE = 0.005  # of a stone inside metal that a cast-in-place seat may not have (bench.stone_plan.CLIP_SHARE)
CULET_RELIEF = 0.4  # blind drill under a culet set in the box's deck (the links are open there)
CULET_DRILL = 0.3   # its radius: a setter's bur, wide enough that the culet's tip touches nothing


def _deck(baskets: list, karat: int) -> tuple:
    """(the deck's thickness, its top): a casting wall of floor under the deepest culet's relief, up to just under the
    girdles."""
    culet = min(seat.cutter(b.stone).bounding_box()[2] for b in baskets)
    top = -0.05
    return top - (culet - CULET_RELIEF - F.karat_value(F.RULES["box_wall"], "flat", karat)) + 0.05, top


def _stones_on_box(design: Design, baskets: list, settings: tuple, bar: float, target: float, axis_z: float) -> tuple:
    """(clasp, stones on its box, layout of the links): the box carries as many stones of the row as its length holds
    at the links' pitch, longer where the links cannot take the rest of the order's count. Where the links stand too
    far apart for that count at this length (heavy karats' knuckles), the most stones that fit, on the shortest box."""
    total = _order_count(design)
    deck, top = _deck(baskets, design.karat)
    shortest_box = _clasp(design, baskets, axis_z, deck=deck, top=top).dims["box"][0]
    pitch = 2 * sum(s.reach for s in settings) / len(settings) + bar
    ends_ = _box_ends(baskets, design.karat)
    fill = max(int((shortest_box - ends_) // pitch) + 1, 1)
    best = None  # (stones, stones on the box, clasp, layout)
    for k in range(fill, fill + 5):
        clasp = _clasp(design, baskets, axis_z, length=max(shortest_box, (k - 1) * pitch + ends_), deck=deck, top=top)
        run = target - _clasp_length(clasp)
        room = _clasp_room(clasp, baskets, run)
        links = len(_layout(settings, bar, run, room).settings)
        if min(links + k, total) > (best[0] if best else 0):
            layout = _layout(settings, bar, run, room, count=min(links, total - k))
            best = (min(links + k, total), k, clasp, layout)
        if best[0] == total:
            break
    return best[2], best[1], best[3]


def _box_ends(baskets: list, karat: int) -> float:
    """The box's length that is not pitch: half a stone at each end of its row and a casting wall past it (with less,
    the seat left a 0.08 mm skin as the box's end wall on the 22k tennis bracelet)."""
    wall = F.karat_value(F.RULES["box_wall"], "flat", karat)
    return 2 * max(max(b.half_length, b.stone.dims[0] / 2 + wall) for b in baskets)  # a claw's tip lies in that wall


def _on_box(link: m3d.Manifold, clasp, box_at: float, baskets: list, layout: Layout, k: int, karat: int) -> tuple:
    """(the end link with its box's settings, their stones): the row's next k baskets on the box's deck, at its pitch."""
    bb = clasp.body("box").solid.translate([float(box_at), 0, 0]).bounding_box()
    middle, n = (bb[0] + bb[3]) / 2, len(layout.settings)
    pitch = min((layout.centres[-1] - layout.centres[0]) / (n - 1),
                (bb[3] - bb[0] - _box_ends(baskets, karat)) / max(k - 1, 1))
    metal, seats_, stones = link, [], []
    for i in range(k):
        basket = baskets[(n + i) % len(baskets)]
        x = middle + (i - (k - 1) / 2) * pitch
        setting, stone = seat.placed(basket, x)
        # the basket's gallery may not reach under the deck's floor, where the tongue runs
        metal += setting.trim_by_plane((0, 0, 1), float(seat.cutter(basket.stone).bounding_box()[2]) - 0.3)
        cut = seat.cutter(basket.stone)
        drill = m3d.Manifold.cylinder(CULET_RELIEF + 0.1, CULET_DRILL, CULET_DRILL, 32)
        seats_.append((cut + drill.translate([0, 0, float(cut.bounding_box()[2]) - CULET_RELIEF])).translate(
            [float(x), 0, 0]))
        stones.append(stone)
    metal -= J.base.union(seats_)
    return seats.as_one(metal).simplify(SLIVER), stones


def _end_seat(link: m3d.Manifold, basket, x: float, inward: int) -> m3d.Manifold:
    """An end link whose stone at x reaches into the clasp: on the clasp's side the stone had a flat face where every
    other stone has its seat's metal. The basket's inner half (towards `inward`) is mirrored to that side and the seat
    cut, so the stone is set, and read, like the rest."""
    cut = seat.cutter(basket.stone)
    # down to the culet: deeper shut a hollow under the stone, higher left a 0.2 mm ledge; up to the girdle: the
    # basket has its own claws, mirrored ones nicked the clasp
    half = box(sorted((x, x + inward * basket.half_length)), (-basket.half_width, basket.half_width),
               (float(cut.bounding_box()[2]), -0.05))
    mirrored = (link ^ half).translate([-x, 0, 0]).mirror([1, 0, 0]).translate([x, 0, 0])
    return seats.as_one(link + mirrored - cut.translate([x, 0, 0])).simplify(SLIVER)


def _clasp_length(clasp) -> float:
    """Closed length the clasp adds between the two end links it is fused to."""
    return float(clasp.anchors["b"].point[0] - clasp.anchors["a"].point[0]) - 2 * CLASP_EMBED


def _shift(x: float, z: float) -> np.ndarray:
    return np.hstack([np.eye(3), [[float(x)], [0.0], [float(z)]]])


# --- the run -------------------------------------------------------------------------------------------------

def _clasp_room(clasp, baskets: list, run: float) -> tuple:
    """(lead, tail): how far the clasp's keep-clear room (its safety catch swings in it) reaches into each end of the
    run where claws stand, beside the stones. A claw inside it would be cut away."""
    a, b = (clasp.anchors[side].point[0] for side in "ab")
    # the first link is the first basket's; any of them may be the last
    ends_ = (("b", CLASP_EMBED - b, baskets[:1], -50.0, run / 2), ("a", run - CLASP_EMBED - a, baskets, run / 2, run + 50.0))
    reach = []
    for side, mouth, links, x0, x1 in ends_:
        deepest = 0.0
        for basket in links if side in clasp.keepout else ():
            near, far = basket.stone.dims[1] / 2, basket.half_width  # the strip its claws stand in, beside the stone
            beside = sum((box((x0, x1), sorted((sg * near, sg * far)), (basket.bottom, basket.top)) for sg in (-1, 1)),
                         m3d.Manifold())
            cut = clasp.keepout[side].translate([float(mouth), 0, 0]) ^ beside
            if cut.volume() > 1e-4:
                bb = cut.bounding_box()
                deepest = max(deepest, bb[3] if side == "b" else run - bb[0])
        reach.append(deepest)
    return tuple(reach)


def _layout(settings: tuple, bar: float, run: float, room: tuple = (0.0, 0.0), count: int | None = None) -> Layout:
    """As many links as fit in `run`, cycling through `settings`; the rest is shared by the two end tabs.
    room: (lead, tail) kept clear of claws at the two ends."""
    def margins(chain) -> tuple:
        return tuple(r + c.basket.half_length if r else c.basket.half_length
                     for r, c in zip(room, (chain[0], chain[-1])))

    def shortest(n: int) -> float:
        chain = [settings[i % len(settings)] for i in range(n)]
        return sum(margins(chain)) + sum(a.reach + bar + b.reach for a, b in zip(chain, chain[1:]))

    n = 0
    while shortest(n + 1) <= run and n != count:
        n += 1
    if count is not None and n < count:
        raise BraceletError(f"line: a run of {run:.1f} mm holds {n} links, not {count}")
    if n < 2:
        raise BraceletError(f"line: a run of {run:.1f} mm holds {n} links, needs at least 2 "
                            f"(two links take {shortest(2):.1f} mm)")
    chain = tuple(settings[i % len(settings)] for i in range(n))
    centres, axes = [(run - shortest(n)) / 2 + margins(chain)[0]], []
    for a, b in zip(chain, chain[1:]):
        axes.append(centres[-1] + a.reach + bar)
        centres.append(axes[-1] + b.reach)
    return Layout(chain, tuple(centres), tuple(axes), run)


def _links(layout: Layout, bar: float, karat: int, clasp=None) -> tuple:
    """([metal of each link in place], start fitting, finish fitting); equal inner links are built once. With a box
    clasp the end links are plain-tabbed, the clasp halves are fused on afterwards and there are no fittings."""
    last = len(layout.settings) - 1
    halves: dict = {}

    def start_half(s: Setting) -> m3d.Manifold:
        if id(s) not in halves:
            halves[id(s)] = _hinged(s.basket.metal, s, "b", s.reach, karat)
        return halves[id(s)]

    whole: dict = {}
    out, fittings = [], []
    def tab(metal, s, sign, distance):
        if clasp:
            return metal + _bar(s, sign, distance, TAB_W, karat), None
        return _tabbed(metal, s, sign, distance, karat)

    for i, (s, x) in enumerate(zip(layout.settings, layout.centres)):
        if i == 0:
            metal, fitting = tab(s.basket.metal, s, -1, x)
            metal = _hinged(metal, s, "a", s.reach + bar, karat)
        elif i == last:
            metal, fitting = tab(start_half(s), s, 1, layout.run - x)
        else:
            if id(s) not in whole:
                whole[id(s)] = _hinged(start_half(s), s, "a", s.reach + bar, karat)
            metal, fitting = whole[id(s)], None
        if fitting:
            fittings.append((fitting.ring_name, fitting.ring.translate([x, 0, 0])))
        # the hinge halves too keep off the stone: close links bring their knuckles up beside the pavilion
        metal -= seat.gem_solid(s.basket.stone, PAVILION_GAP) - s.basket.metal
        metal = seats.as_one(metal).simplify(SLIVER)
        out.append(metal.translate([x, 0, 0]))
    return out, *fittings


def build(design: Design) -> Piece:
    """As long as ordered pulled straight (taut.ordered)."""
    return taut.ordered(lambda closed: _build(design, closed), sizing.flexible_length(design)[0])


def _build(design: Design, closed: float) -> Piece:
    if design.kind not in ("tennis", "line"):
        raise BraceletError(f"line: cannot build bracelet kind {design.kind!r}")
    if not design.gems:
        raise BraceletError(f"line: a {design.kind} bracelet needs at least one stone, the design has none")
    karat = design.karat
    target, how = closed, sizing.flexible_length(design)[1]
    bar = BAR_GAP if design.kind == "line" else 0.0
    baskets = [seat.basket(g.shape, g.length, g.width, karat, g.material, within=True)
               for g in design.gems]
    axis_z = _axis_height(baskets, karat)
    settings = tuple(_setting(b, axis_z, karat) for b in baskets)
    if design.light:
        settings = tuple(replace(s, light=not (design.kind == "line" and s.basket.stone.shape in SHOWS_ON_LINE))
                         for s in settings)
    clasp = _clasp(design, baskets, axis_z)
    on_box, layout = 0, None
    if clasp and clasp.dims.get("made"):  # the sheet tongue's longer box takes links: it carries their stones
        clasp, on_box, layout = _stones_on_box(design, baskets, settings, bar, target, axis_z)
    closing = _clasp_length(clasp) if clasp else ends.closing_length(karat)
    run = target - closing
    if layout is None:
        layout = _layout(settings, bar, run, _clasp_room(clasp, baskets, run) if clasp else (0.0, 0.0))
    metals, *fittings = _links(layout, bar, karat, clasp)
    if clasp:  # the box closes the finish end, the tongue starts the run: one closed length apart
        a, b = (clasp.anchors[side].point[0] for side in "ab")
        for i, side, mouth in ((-1, "a", layout.run - CLASP_EMBED - a), (0, "b", CLASP_EMBED - b)):
            metals[i] = seats.as_one(clasp.placed(_shift(mouth, 0.0)).fuse(metals[i], side)).simplify(SLIVER)
        box_at = layout.run - CLASP_EMBED - a
    crown = []
    if on_box:
        metals[-1], crown = _on_box(metals[-1], clasp, box_at, baskets, layout, on_box,
                                   design.karat)

    names = [f"link_{i:02d}" for i in range(len(metals))]
    pins = [f"pin_{i:02d}" for i in range(len(layout.axes))]
    joint = link_joint(karat)
    pin = joint.body("pin").solid
    hardware = [(n, pin.translate([x, 0, s.axis_z])) for n, x, s in zip(pins, layout.axes, layout.settings)]
    links = [*zip(names, names[1:]), *zip(names, pins)]
    if clasp:
        # each loose body rides on its own side: the box's (a) at the finish end, the tongue's (b) at the start
        at = {"a": float(box_at), "b": float(CLASP_EMBED - clasp.anchors["b"].point[0])}
        loose = {s: [(b.name, b.solid.translate([at[s], 0, 0])) for b in clasp.bodies if not b.cast and b.side == s]
                 for s in "ab"}
        links += [(names[-1], n) for n, _ in loose["a"]] + [(names[0], n) for n, _ in loose["b"]]
        soldered = [(names[0], n) for n, _ in loose["b"]]
        _latches(metals, loose, layout.run + closing)
        fitted, bought = [*loose["b"], *loose["a"]], clasp.bought
    else:
        (ring_a, ring_b) = fittings
        links += [(names[0], ring_a[0]), (names[-1], ring_b[0])]
        fitted, bought = [ring_a, ring_b], ends.bought(karat, design.findings)
    stones = [seat.placed(s.basket, x)[1] for s, x in zip(layout.settings, layout.centres)] + crown
    if clasp:  # the row's end stones reach over the clasp's end faces: each one's own seat is cut into that metal too
        for end, inward in ((0, 1), (-1, -1)):  # only where one does reach in: every other length stays as it was
            basket, x = layout.settings[end].basket, float(layout.centres[end])
            body = seat.gem_solid(basket.stone).translate([x, 0, 0])
            if (metals[end] ^ body).volume() > CLIP_SHARE * body.volume():
                metals[end] = _end_seat(metals[end], basket, x, inward)
    said = _clasp_notes(clasp, karat) if clasp else []
    if on_box:
        below = layout.settings[0].basket.bottom - metals[-1].bounding_box()[2]
        if len(stones) < _order_count(design):
            said.append(f"the order's 18k count is {_order_count(design)} stones: at {design.karat}k the links stand "
                        f"too far apart for it at this length, {len(stones)} fit")
        said.append(f"the box carries {on_box} stones of the row on a solid deck over the tongue's room, {below:.1f} mm "
                    "deeper than the links on the wrist side; set them with the tongue out, its laser soldering done "
                    "first at the other end link")
    return Piece(design.kind, list(zip(names, metals)), layout.run + closing, target, stones, [*hardware, *fitted],
                 links, [*(dict(b, qty=b["qty"] * len(pins)) for b in joint.bought), *bought],
                 _notes(design, layout, how, len(stones), on_box) + said, soldered=soldered if clasp else [])


@lru_cache(maxsize=8)
def _measured(width: float, karat: int, made: bool) -> str:
    """The sheet's line on the clasp shut on the joint itself: this bracelet is written with it apart."""
    return measured_apart(width, karat, made)[1]


def _clasp_notes(clasp, karat: int) -> list:
    """What the sheet says of the box clasp: its own notes, whether it holds, and for a made tongue its own line and its
    place in the order of work."""
    made = bool(clasp.dims.get("made"))
    out = [*clasp.notes, _measured(clasp.dims["asked_width"], karat, made)]
    if made:
        grams = clasp.body("tongue").solid.volume() * weight.density(f"{karat}k") / 1000
        out += [f"made by hand, not cast: 1 x {clasp.body('tongue').bought['item']}, about {grams:.2f} g: "
                f"{clasp.body('tongue').bought['spec']}",
                "bench order, box tongue: pre-polish the slot, seat the sheet spring in its plate on the end link and "
                "solder it there with the laser (no torch: heat softens the sheet), then polish; never bend it to fit"]
    return out


def _latches(metals: list, loose: dict, length: float) -> None:
    """The two end links are one closed length apart as built; brought together, the clasp must hold."""
    box_side = J.base.union([metals[-1], *(m for _, m in loose["a"])])
    tongue_side = J.base.union([metals[0], *(m for _, m in loose["b"])]).translate([float(length), 0, 0])
    free = J.escape_offset(box_side, tongue_side, tilts=False)
    if free is not None or J.check.overlap(metals[-1], tongue_side) > 1e-4:
        raise BraceletError(f"line: the box clasp does not latch (tongue free at offset {free})")


def _notes(design: Design, layout: Layout, how: str, set_stones: int, on_box: int = 0) -> list:
    read = sum(g.count for g in design.gems)
    n = len(layout.settings)
    pitch = (layout.centres[-1] - layout.centres[0]) / (n - 1)
    unknown = sorted({g.shape for g in design.gems} - set(E.CUTS))
    square = [f"{', '.join(unknown)}: export.py has no such cut and models it with a square outline"] if unknown else []
    return [f"closed length: {how}",
            f"{set_stones} stones at a mean pitch of {pitch:.2f} mm; the photo reading counted {read}",
            *(["the clasp carries no stone"] if "clasp.box" in design.findings and not on_box else []), *square]


__all__ = ["build", "link_joint"]
