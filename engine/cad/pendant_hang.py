"""A bail on a pendant body: where it sits, that it is really attached, that a chain passes, that the piece hangs
straight. The one place for it: cad.pendant_build and the mesh path (engine/pendant.py) both call it (SURFACE-04).

    hung = hang(body, "jump_ring", chain_width=1.5, karat=18)
    hung.metal, hung.bail, hung.dims, hung.bought, hung.report, hung.pivot, hung.tilt_deg

1. `find_seat`: go down the vertical line through the centre of mass to the first metal, at mid-thickness. Metal deep in
   a notch (heart, V, wings, crescent) gets a bar between the two peaks, and the bail sits on the bar.
2. The bail stands on the seat, high enough that no metal beside the seat stands in its opening, with a stem down to
   solid metal when the seat is a thin tip or a sharp edge. 'hidden' and 'back_loop' go on the back, where the front covers them.
3. `fuse` and `check_open` raise a ValueError when the bail is loose or its opening is blocked, `hang` when the
   finished piece hangs more than MAX_TILT_DEG off.

Frame (findings.py): the piece hangs along +Y, its face is the XY plane, its front faces +Z. Units mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np

import findings as F
from cad import pendants as PD

BAILS = ("fixed", "rabbit_ear", "hidden", "back_loop", "jump_ring", "tube")
BACK_BAILS = ("hidden", "back_loop")

NOTCH_MM = 1.5            # SURFACE-04: first metal deeper than this below both peaks is a notch to bridge
BAR_MM = 1.2              # SURFACE-04: the bridge bar is at least this thick; also the width a bail's root needs
MAX_TILT_DEG = 5.0        # SURFACE-04 self-check: the piece hangs within this of vertical
RABBIT_DROP_MM = 2.3      # GPD-0006: the connector block sits this far under the top (2.0 + EMBED) if the void allows
CHAIN_DEFAULT_MM = 1.0    # the chain a bail must pass when none is ordered (pendants.BAIL_ID_MIN: chains <= 1.0)
JUMP_WIRE_MM = PD.BAIL_WIRE_MIN  # the wire pendant_build gives a jump ring
RING_GAP_MM = PD.INTERLOCK_MIN + 0.05  # the jump ring is drawn this far under the loop's top wire
ROOT_MAX_MM = 3.0         # own choice: how far a stem may run down a thin tip in search of BAR_MM of width
BACK_ZONE = 1 / 3         # own choice: a back bail bears in the top third, so the piece does not tip forward
MIN_OVERLAP_MM3 = 0.12    # own choice: less is a touch, not a joint (a 0.8 wire loop sunk EMBED in a flat shares 0.16)
MAX_BLOCK_MM3 = 1e-3      # own choice: mesh noise allowed inside an opening
MAX_SHOWS_MM2 = 0.05      # own choice: a back bail showing less than this from the front counts as hidden
SINK_MAX_MM = 1.5         # own choice: a back bail goes at most this far into a round back
LIFT_MAX_MM = 1.2          # own choice: a bail is raised at most this much more to clear a stone
NO_STONES = m3d.Manifold()
CRUMB_MM3 = 1e-3            # a piece of a boolean under this is a zero-volume crumb of the kernel, not a body or void
STEP_MM = 0.2             # search step of the seat, bridge and root levels


@dataclass
class Hung:
    """The pendant with its bail. `bail`: all cast metal added to the body, a bridge bar too (body + bail = metal).
    `pivot`: where the cast bail bears (the top of its opening), on chain or jump ring."""
    metal: m3d.Manifold
    bail: m3d.Manifold
    dims: dict
    bought: list
    report: list
    pivot: np.ndarray
    tilt_deg: float


@dataclass(frozen=True)
class Seat:
    """Where a bail meets the body: `body` holds the bridge when one was needed, `root_y` is the level at which the
    body is wide enough to carry a bail, `narrow` says that this is not at the anchor itself."""
    body: m3d.Manifold
    added: m3d.Manifold
    anchor: np.ndarray
    root_y: float
    narrow: bool
    report: tuple[str, ...]


@dataclass(frozen=True)
class Bail:
    """A bail solid with its opening (the prism a chain needs free) and its pivot, all in the same frame."""
    solid: m3d.Manifold
    opening: m3d.Manifold
    centre: np.ndarray
    pivot: np.ndarray
    dims: dict

    def moved(self, by) -> Bail:
        by = np.asarray(by, float)
        t = by.tolist()
        return replace(self, solid=self.solid.translate(t), opening=self.opening.translate(t), centre=self.centre + by,
                       pivot=self.pivot + by)


@dataclass(frozen=True)
class TopBail:
    """A bail that stands on the seat, built with the anchor at the origin: `low` is the bottom of its opening,
    `reach` the half width in which body metal may not rise above it, `stem_top` (y, z) where a stem joins it."""
    bail: Bail
    low: float
    reach: float
    stem_top: tuple[float, float]


# ---------------------------------------------------------------------------------------------------------
# Measuring
# ---------------------------------------------------------------------------------------------------------

def _xyz(p) -> list[float]:
    return np.round(p, 3).tolist()


def centre_of_mass(man: m3d.Manifold) -> np.ndarray:
    mesh = man.to_mesh()
    tri = np.asarray(mesh.vert_properties, float)[:, :3][np.asarray(mesh.tri_verts)]
    vol = np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2]))
    return (vol[:, None] * tri.sum(axis=1)).sum(axis=0) / (4 * vol.sum())


def hang_tilt_deg(body_or_metal: m3d.Manifold, pivot) -> float:
    """How far the piece turns in its face plane when it hangs from `pivot`: the angle of its centre of gravity from
    the vertical under the pivot. Over 90: the centre lies above the pivot and the piece turns upside down."""
    c = centre_of_mass(body_or_metal)
    return math.degrees(math.atan2(abs(c[0] - pivot[0]), pivot[1] - c[1]))


def _box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube([float(x1 - x0), float(y1 - y0), float(z1 - z0)]).translate([float(x0), float(y0), float(z0)])


def _sections(body: m3d.Manifold, y: float) -> list[m3d.CrossSection]:
    """The separate pieces of metal at height y, in (x, -z)."""
    return body.rotate([90, 0, 0]).slice(float(y)).decompose()


def _x_gap(section: m3d.CrossSection, x: float) -> float:
    x0, _, x1, _ = section.bounds()
    return max(x0 - x, x - x1, 0.0)


def _width(section: m3d.CrossSection) -> float:
    return section.bounds()[2] - section.bounds()[0]


def _mid_z(section: m3d.CrossSection, x: float, half: float = 0.4) -> float:
    """Mid-thickness of a section at x (half: pendants.top_on_line)."""
    _, lo, _, hi = section.bounds()
    strip = section ^ m3d.CrossSection.square([2 * half, hi - lo + 2]).translate([x - half, lo - 1])
    _, lo, _, hi = max(strip.decompose(), key=lambda s: s.area()).bounds()
    return -(lo + hi) / 2


def _levels(top: float, bottom: float, step: float = STEP_MM) -> np.ndarray:
    return np.linspace(top, bottom, max(2, math.ceil(abs(top - bottom) / step) + 1))


# ---------------------------------------------------------------------------------------------------------
# The seat
# ---------------------------------------------------------------------------------------------------------

def _peaks(body: m3d.Manifold, x: float) -> tuple[float, float]:
    """The highest metal left and right of the line at x."""
    v = np.asarray(body.to_mesh().vert_properties)[:, :3]
    left, right = v[v[:, 0] < x, 1], v[v[:, 0] > x, 1]
    if not len(left) or not len(right):
        raise ValueError(f"pendant seat: no metal on both sides of the balance line x = {x:.2f}")
    return float(left.max()), float(right.max())


def _bar_end(sections: list[m3d.CrossSection], x: float, side: int) -> tuple[float, float, float] | None:
    """(x, z, width) of a bar's end in the piece of metal nearest to x on one side; None without metal there."""
    near = [s for s in sections if side * (sum(s.bounds()[::2]) / 2 - x) > 0]
    if not near:
        return None
    s = min(near, key=lambda q: _x_gap(q, x))
    x0, _, x1, _ = s.bounds()
    inner = x0 if side > 0 else x1
    end = inner + side * min(_width(s) / 2, BAR_MM)
    return end, _mid_z(s, end), _width(s)


def _bridge(body: m3d.Manifold, x: float, karat: int) -> tuple[m3d.Manifold, m3d.Manifold, str]:
    """(the bridged body, the bar, a report line): a bar across the notch at x, between its two peaks: as low as NOTCH_MM allows (the shortest bar)
    among the levels where both ends meet BAR_MM of metal."""
    d = F.karat_value(BAR_MM, "round", karat)
    peak = min(_peaks(body, x))
    spans = []
    for y in _levels(peak - d / 2, peak - NOTCH_MM):
        pieces = _sections(body, y)
        ends = [_bar_end(pieces, x, side) for side in (-1, 1)]
        if None not in ends:
            spans.append((min(BAR_MM, ends[0][2], ends[1][2]), -y, ends))
    if not spans:
        raise ValueError(f"pendant bridge: no metal on both sides of x = {x:.2f} within {NOTCH_MM} mm of the peaks")
    _, neg_y, ends = max(spans, key=lambda s: s[:2])
    bar = PD.rod(*((e[0], -neg_y, e[1]) for e in ends), d)
    note = f"bridge: bar Ø {d:.2f} mm, {ends[1][0] - ends[0][0]:.1f} mm long, across the notch at y {-neg_y:.2f}"
    return *fuse(body, bar, "bridge bar"), note


def _on_line(body: m3d.Manifold, x: float) -> Seat:
    """The first metal down the line at x, at mid-thickness, and the level under it that is BAR_MM wide."""
    y = float(PD.top_on_line(body, x)[1])
    found = []
    for level in _levels(y - PD.EMBED, y - ROOT_MAX_MM):
        pieces = _sections(body, level)
        if pieces:
            s = min(pieces, key=lambda q: (_x_gap(q, x), -q.area()))
            if _x_gap(s, x) <= 0.4:  # the column of pendants.top_on_line
                found.append((min(_width(s), BAR_MM), level, _mid_z(s, x)))
        if found and found[-1][0] >= BAR_MM:
            break
    if not found:
        raise ValueError(f"pendant seat: the metal at x = {x:.2f}, y = {y:.2f} is thinner than {PD.EMBED} mm")
    root = max(found)
    return Seat(body, m3d.Manifold(), np.array([x, y, found[0][2]]), root[1], root[1] < found[0][1], ())


def find_seat(body: m3d.Manifold, bridge: bool = True, karat: int = 18) -> Seat:
    """The seat of a bail on `body`, with a bridge when the first metal lies in a notch (and bridge=True)."""
    x = float(centre_of_mass(body)[0])
    seat = _on_line(body, x)
    depth = min(_peaks(body, x)) - seat.anchor[1]
    if not bridge or depth <= NOTCH_MM:
        return replace(seat, report=(f"seat: x {x:.2f}, y {seat.anchor[1]:.2f}",))
    bridged, bar, note = _bridge(body, x, karat)
    seat = _on_line(bridged, float(centre_of_mass(bridged)[0]))
    return replace(seat, added=bar, report=(f"seat: the first metal lies {depth:.2f} mm down a notch", note))


# ---------------------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------------------

def _shells(man: m3d.Manifold) -> tuple[int, list[m3d.Manifold]]:
    """(number of bodies, the closed voids inside them): decompose lists a void as a piece of negative volume."""
    pieces = [p for p in man.decompose() if abs(p.volume()) >= CRUMB_MM3]
    voids = [p for p in pieces if p.volume() < 0]
    return len(pieces) - len(voids), voids


def _solid(man: m3d.Manifold) -> m3d.Manifold:
    """`man` without its crumbs: they cannot be cast and read as extra shells in the STL."""
    return PD.union([p for p in man.decompose() if abs(p.volume()) >= CRUMB_MM3])


def fuse(body: m3d.Manifold, part: m3d.Manifold, name: str) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(body + part, part), proven to be joined: they share volume and the number of bodies does not rise. Slivers of
    air the join closes in are filled, in the part too: they cannot be cast and read as extra shells in the STL."""
    before, own_voids = _shells(body)
    shared = (body ^ part).volume()
    metal = body + part
    after, voids = _shells(metal)
    if after > before or shared < MIN_OVERLAP_MM3:
        raise ValueError(f"pendant attach: {name} is loose: {after} bodies (was {before}), {shared:.3f} mm³ shared "
                         f"(needs {MIN_OVERLAP_MM3})")
    kept = {round(v.volume(), 4) for v in own_voids}
    fill = [v.hull() for v in voids if round(v.volume(), 4) not in kept]
    return _solid(PD.union([metal, *fill])), PD.union([part, *fill])


def _free(near: m3d.Manifold, bail: Bail, stones: m3d.Manifold) -> bool:
    """No metal and no stone in the bail's opening, and no stone in its metal."""
    return ((near + stones) ^ bail.opening).volume() <= MAX_BLOCK_MM3 and (bail.solid ^ stones).volume() <= MAX_BLOCK_MM3


def check_open(metal: m3d.Manifold, opening: m3d.Manifold, name: str) -> None:
    blocked = (metal ^ opening).volume()
    if blocked > MAX_BLOCK_MM3:
        raise ValueError(f"pendant opening: {blocked:.3f} mm³ of the piece stands in the opening of {name}, "
                         "no chain can pass")


def _sunk(contact: m3d.Manifold, near: m3d.Manifold, bail: Bail, stones: m3d.Manifold) -> Bail | None:
    """The bail (its front at z = 0) moved forward from the back of `contact`, from EMBED on, until it is joined to it;
    None when metal or a stone is in the way first (a round back is met beside the bail's own front line)."""
    if contact.is_empty():
        return None
    for sink in np.arange(PD.EMBED, SINK_MAX_MM + 1e-9, STEP_MM):
        at = bail.moved([0, 0, contact.bounding_box()[2] + sink])
        if not _free(near, at, stones):
            return None
        if (contact ^ at.solid).volume() >= MIN_OVERLAP_MM3:
            return at
    return None


# ---------------------------------------------------------------------------------------------------------
# Bails on the top
# ---------------------------------------------------------------------------------------------------------

def _prism(d: float, axis: str, length: float, centre) -> m3d.Manifold:
    """The room of a chain through a round opening: 1 % under its Ø, to stay off the facets of the opening itself."""
    c = m3d.Manifold.cylinder(float(length), 0.495 * d, 0.495 * d, 48, True)
    return (c.rotate([0, 90, 0]) if axis == "X" else c).translate([float(q) for q in centre])


def _chain_need(chain_width: float | None, inner_d: float | None) -> float | None:
    """The chain a builder that only knows chains must be told, so that its opening is at least inner_d too."""
    needs = [chain_width or 0.0, (inner_d or 0.0) - PD.CHAIN_PASS_MM]
    return max(needs) if max(needs) > 0 else None


def _rise(seat: Seat, reach: float) -> float:
    """How far the body stands above the anchor within `reach` of the line."""
    return max(0.0, float(PD.top_on_line(seat.body, seat.anchor[0], half=reach)[1] - seat.anchor[1]))


def _stem(x: float, top_y: float, bottom_y: float, z: float) -> m3d.Manifold:
    return PD.rod((x, top_y, z), (x, bottom_y, z), BAR_MM)


def _settle(seat: Seat, bail: Bail, stem_top: tuple[float, float], stones: m3d.Manifold) -> Bail:
    """The placed bail joined to the seat with stones clear of it: as it is; else (a thin tip, or it only grazes the
    body) on a stem to the root, or as deep as the stones allow; else raised, on a stem. stem_top: (y, z) in the bail."""
    x, top, _ = seat.anchor
    x0, _, z0, x1, _, z1 = seat.body.bounding_box()
    reach = max(BAR_MM, bail.solid.bounding_box()[3] - x)
    near = seat.body ^ _box(max(x0, x - reach) - 1, min(x1, x + reach) + 1, top - ROOT_MAX_MM - 1,
                            seat.body.bounding_box()[4] + 1, z0 - 1, z1 + 1)
    for lift in np.arange(0.0, LIFT_MAX_MM + 1e-9, STEP_MM):
        at = bail.moved([0, lift, 0])
        options = [] if seat.narrow else [at]
        options += [replace(at, solid=at.solid + _stem(x, stem_top[0] + lift, float(y), stem_top[1] - back),
                            dims={**at.dims, "stem_d": BAR_MM})
                    for back in np.linspace(0.0, BAR_MM / 2, 5)  # behind stones that sit on a thin gallery
                    for y in _levels(seat.root_y - BAR_MM / 2, top - PD.EMBED, STEP_MM / 2)]
        for option in options:
            if (near ^ option.solid).volume() >= MIN_OVERLAP_MM3 and (option.solid ^ stones).volume() <= MAX_BLOCK_MM3:
                return replace(option, dims={**option.dims, "centre": _xyz(option.centre), "raised": round(float(lift), 3)})
        if stones.is_empty():
            break  # raising it only helps against a stone
    raise ValueError(f"pendant bail {bail.dims['kind']}: at x {x:.2f}, y {top:.2f} it cannot be joined "
                     f"({MIN_OVERLAP_MM3} mm³) clear of the stones, raised up to {LIFT_MAX_MM} mm")


def stand(seat: Seat, top: TopBail, stones: m3d.Manifold) -> Bail:
    """A top bail on its seat, raised until the body is out of its opening."""
    lift = float(max(0.0, _rise(seat, top.reach) - top.low))
    placed = top.bail.moved(seat.anchor + [0, lift, 0])
    placed = replace(placed, dims={**placed.dims, "lift": round(lift, 3)})
    return _settle(seat, placed, (seat.anchor[1] + lift + top.stem_top[0], seat.anchor[2] + top.stem_top[1]), stones)


def _loop(seat: Seat, chain_width, karat, post, inner_d, wire, plane: str, stones: m3d.Manifold) -> Bail:
    """The fixed loop (pendants.loop_bail), at least `post` clear of the body. plane 'side': square to the face, the
    chain threads it side to side; 'face': in the face plane, the chain or a jump ring goes through front to back."""
    idd, w = PD.bail_size(chain_width, inner_d, wire)
    w = F.karat_value(w, "round", karat)
    a = seat.anchor
    stand_off = max(-PD.EMBED, _rise(seat, idd / 2 if plane == "face" else idd + w / 2) - w, float(post or 0.0) or -PD.EMBED)
    if post:
        solid, dims = PD.loop_bail(a, idd, w, plane, post=stand_off)
    else:
        solid, dims = PD.loop_bail(a, idd, w, plane, sink=-stand_off)
    bb = seat.body.bounding_box()
    c = np.asarray(dims["centre"])
    opening = (_prism(idd, "Z", 2 * (bb[5] - bb[2]) + 2 * w, c) if plane == "face"
               else _prism(idd, "X", w + 2 * idd, c))
    return _settle(seat, Bail(solid, opening, c, c + [0, idd / 2, 0], dims), (a[1] + stand_off + w / 2, a[2]), stones)


def _tube(seat: Seat, chain_width, karat, inner_d, wire, stones: m3d.Manifold) -> Bail:
    """A tube across the top (pendants.tube_bail); `wire` is its wall."""
    wall = F.karat_value(max(PD.TUBE_WALL_MIN, wire or 0.0), "flat", karat)
    solid, dims = PD.tube_bail((0, 0, 0), _chain_need(chain_width, inner_d), wall)
    bore, c = dims["bore"], np.asarray(dims["centre"])
    room = dims["length"] + 2 * bore  # the chain leaves the ends of the tube before it turns up
    bail = Bail(solid, _prism(bore, "X", room, c), c, c + [0, bore / 2, 0], dims)
    return stand(seat, TopBail(bail, wall - PD.EMBED, room / 2, (wall / 2 - PD.EMBED, 0.0)), stones)


def flat_ring_top(flat: F.Finding) -> TopBail:
    """findings.flat_ring_bail as a top bail, its lugs EMBED deep: the bail of the mesh path (engine/pendant.py)."""
    d, od, thick = flat.dims["id"], flat.dims["od"], flat.dims["thick"]
    c = np.array([0.0, flat.dims["centre_y"], 0.0])
    bail = Bail(flat.manifold(), _prism(d, "Z", 20 * thick, c), c, c + [0, d / 2, 0], {"kind": "flat_ring"})
    return TopBail(bail.moved([0, -PD.EMBED, 0]), c[1] - d / 2 - PD.EMBED, d / 2,
                   (c[1] - (d + od) / 4 - PD.EMBED, 0.0))


def _rabbit_bail(chain_width, karat, inner_d) -> tuple[Bail, tuple]:
    """The V bail of GPD-0006 (findings.rabbit_ear_bail) with the room its chain needs, and its connector block."""
    f = F.rabbit_ear_bail(_chain_need(chain_width, inner_d), karat)
    _, block_h, block_t = block = f.dims["block"]
    d = max(PD.BAIL_ID_MIN, inner_d or 0.0, (chain_width or CHAIN_DEFAULT_MM) + PD.CHAIN_PASS_MM)
    a, b = f.dims["void_height"] / 2, f.dims["void_front_back"] / 2
    if d > 2 * min(a, b):
        raise ValueError(f"pendant bail rabbit_ear: a chain needs Ø {d:.2f} mm, its void is {2 * min(a, b):.2f} mm")
    # the highest circle of Ø d in the elliptic void (semi-axes a up, b front to back)
    up = min(a - d / 2, math.sqrt(max(0.0, (a * a - b * b) * (1 - (d / 2 / b) ** 2))))
    hole = np.array([0.0, block_h / 2 + a + up, -block_t / 2])
    reach = f.dims["splay"][1] + f.dims["wire_eq_d"]
    opening = _prism(d, "X", 2 * reach, hole)
    # the block's top edge stands 0.3 into the void: cut away where a thick chain needs that room
    bail = Bail(f.manifold() - opening, opening, hole, np.array([0.0, block_h / 2 + 2 * a, hole[2]]),
                {**f.dims, "opening": round(d, 3)})
    return bail, block


def _rabbit_ear(seat: Seat, chain_width, karat, inner_d, stones: m3d.Manifold) -> Bail:
    """The V bail with its block on the back of the metal under the seat, its ears over the top: as low as GPD-0006 has
    it, or as much higher as the chain's room, the metal and the stones ask, its block then drawn down to the metal."""
    bail, (block_w, block_h, block_t) = _rabbit_bail(chain_width, karat, inner_d)
    x, top, _ = seat.anchor
    _, y0, _, _, y1, _ = bail.solid.bounding_box()
    room = bail.opening.bounding_box()[3]
    _, _, z0, _, _, z1 = seat.body.bounding_box()
    low, high = top - RABBIT_DROP_MM, top + LIFT_MAX_MM
    near = seat.body ^ _box(x - room, x + room, low + y0, high + y1, z0 - 1, z1 + 1)
    for y in _levels(high, low)[::-1]:
        for foot in sorted({min(float(y), float(f)) for f in _levels(top - block_h, top - PD.EMBED)}):
            at, head = bail.moved([x, y, 0]), y + block_h / 2
            if foot < y:
                at = replace(at, solid=at.solid + _box(x - block_w / 2, x + block_w / 2, foot, head, -block_t, 0))
            contact = near ^ _box(x - block_w / 2, x + block_w / 2, foot, head, z0 - 1, z1 + 1)
            at = _sunk(contact, near, at, stones)
            if at is not None:
                return replace(at, dims={**at.dims, "centre": _xyz(at.centre), "drop": round(float(top - y), 3)})
    raise ValueError(f"pendant bail rabbit_ear: no height from y {low:.2f} to {high:.2f} where its block joins the back "
                     "with the ears clear of metal and stones")


# ---------------------------------------------------------------------------------------------------------
# Bails on the back
# ---------------------------------------------------------------------------------------------------------

def _hidden(chain_width, karat, inner_d) -> Bail:
    """The tube behind the piece (findings.hidden_bail), its front wall at z = 0."""
    f = F.hidden_bail(_chain_need(chain_width, inner_d), karat)
    bore, length = f.dims["bore"], f.dims["length"]
    solid = f.manifold()
    solid = solid.translate([0, 0, -solid.bounding_box()[5]])
    c = np.array([0.0, 0.0, -f.dims["od"] / 2])
    return Bail(solid, _prism(bore, "X", length + 2 * bore, c), c, c + [0, bore / 2, 0], {**f.dims, "kind": "hidden"})


def _back_loop(chain_width, karat, inner_d, wire) -> Bail:
    """A loop standing off the back, square to the face so the chain runs side to side, its front at z = 0."""
    idd, w = PD.bail_size(chain_width, inner_d, wire)
    w = F.karat_value(w, "round", karat)
    od = idd + 2 * w
    c = np.array([0.0, 0.0, -od / 2])
    dims = {"kind": "back_loop", "id": idd, "wire": w, "od": round(od, 3), "plane": "side"}
    return Bail(PD.torus(idd, w, "X", c), _prism(idd, "X", w + 2 * idd, c), c, c + [0, idd / 2, 0], dims)


def _back_spots(seat: Seat, bail: Bail) -> list[tuple[float, float]]:
    """(mm² showing from the front, y) for each height at which the bail bears in the piece's top BACK_ZONE."""
    x, top = seat.anchor[0], seat.anchor[1]
    bb = seat.body.bounding_box()
    front, shape = seat.body.project(), bail.solid.project()
    lowest = max(bb[4] - BACK_ZONE * (bb[4] - bb[1]), centre_of_mass(seat.body)[1]) - bail.pivot[1]
    if top < lowest:
        return []
    spots = []
    for y in _levels(top, lowest):
        shows = (shape.translate([x, float(y)]) - front).area()
        spots.append((round(shows, 3) if shows > MAX_SHOWS_MM2 else 0.0, float(y)))
    return sorted(spots, key=lambda s: (s[0], -s[1]))


def _on_back(seat: Seat, bail: Bail, stones: m3d.Manifold) -> Bail | None:
    """The bail at the best-covered height at which it is joined with its opening free (the highest of equals)."""
    x = seat.anchor[0]
    half, room, wide = bail.solid.bounding_box()[4], bail.opening.bounding_box()[3], bail.solid.bounding_box()[3]
    bb = seat.body.bounding_box()
    for shows, y in _back_spots(seat, bail):
        near = seat.body ^ _box(x - room, x + room, y - half, y + half, bb[2] - 1, bb[5] + 1)
        contact = near ^ _box(x - wide, x + wide, y - half / 2, y + half / 2, bb[2] - 1, bb[5] + 1)
        at = _sunk(contact, near, bail.moved([x, y, 0]), stones)
        if at is not None:
            return replace(at, dims={**at.dims, "centre": _xyz(at.centre), "shows_mm2": shows})
    return None


def _behind(body: m3d.Manifold, bail: Bail, bridge: bool, karat: int, stones: m3d.Manifold) -> tuple[Seat, Bail]:
    """A back bail on the body as it is when the front covers it there, else on the bridged body."""
    seat = find_seat(body, bridge=False)
    placed = _on_back(seat, bail, stones)
    if placed is None or placed.dims["shows_mm2"]:
        seat = find_seat(body, bridge, karat)
        placed = _on_back(seat, bail, stones)
    if placed is None:
        raise ValueError(f"pendant bail {bail.dims['kind']}: no place on the back in the top third above the centre of "
                         "gravity where it joins the metal, its opening free and clear of the stones")
    return seat, placed


# ---------------------------------------------------------------------------------------------------------
# Hanging
# ---------------------------------------------------------------------------------------------------------

def _loop_for_ring(inner_d: float | None, karat: int) -> float | None:
    """The asked inner Ø of a fixed loop, raised to hold a jump ring's wire with room to swing on both sides."""
    need = F.karat_value(JUMP_WIRE_MM, "round", karat) + 2 * RING_GAP_MM
    return max(inner_d, need) if inner_d else None  # pendants.bail_size's own 2.0 holds every karat's ring


def _jump_ring(loop: Bail, metal: m3d.Manifold, chain_width, karat) -> dict:
    """The bought ring through the fixed loop: its hole holds the loop's wire and the chain, 0.5 to spare."""
    wire = F.karat_value(JUMP_WIRE_MM, "round", karat)
    need = loop.dims["wire"] + (chain_width or CHAIN_DEFAULT_MM) + PD.CHAIN_PASS_MM
    solid, dims = PD.jump_ring(loop.dims, need, wire)
    up = dims["id"] / 2 - loop.dims["wire"] / 2 - RING_GAP_MM  # drawn as it hangs: pulled up under the loop's top
    solid = solid.translate([0, up, 0])
    dims["centre"][1] = round(dims["centre"][1] + up, 3)
    gap = float(metal.min_gap(solid, RING_GAP_MM + 0.05))
    if gap < PD.INTERLOCK_MIN:
        raise ValueError(f"pendant jump ring: {gap:.2f} mm to the metal, needs {PD.INTERLOCK_MIN} to swing")
    dims = {**dims, "gap_to_loop": round(gap, 3), "cast": False}
    return {"item": "jump ring", "spec": f"ID {dims['id']} × wire {wire} mm", "karat": karat, "qty": 1,
            "solid": solid, "dims": dims}


def _unused(bail: str, **given) -> list[str]:
    """A line for each asked size that this bail type does not have."""
    has = {"fixed": ("post", "wire"), "jump_ring": ("post", "wire"), "tube": ("wire",), "back_loop": ("wire",)}
    return [f"{bail}: {k} {v} not used, this bail has none" for k, v in given.items()
            if v is not None and k not in has.get(bail, ())]


def hang(body: m3d.Manifold, bail: str, *, chain_width: float | None = None, karat: int = 18, bridge: bool = True,
         post: float | None = None, inner_d: float | None = None, wire: float | None = None,
         plane: str = "side", stones: m3d.Manifold | None = None) -> Hung:
    """Put a bail (BAILS) on the body. bridge=False: a body whose bail belongs in its waist (crossed rods). post: the
    stand-off of a fixed loop. plane: how a 'fixed' loop stands (`_loop`); a jump ring's loop lies in the face plane. inner_d, wire: asked sizes, raised to the chain and the mechanical minimums. stones: the
    solids of the set stones, which neither the bail nor its opening may touch."""
    if bail not in BAILS:
        raise ValueError(f"pendant bail: unknown bail {bail!r}, one of {BAILS}")
    if plane not in ("side", "face"):
        raise ValueError(f"pendant bail {bail}: unknown plane {plane!r}, 'side' or 'face'")
    stones = NO_STONES if stones is None else stones
    if bail in BACK_BAILS:
        shape = (_hidden(chain_width, karat, inner_d) if bail == "hidden"
                 else _back_loop(chain_width, karat, inner_d, wire))
        seat, placed = _behind(body, shape, bridge, karat, stones)
    else:
        inner_d = _loop_for_ring(inner_d, karat) if bail == "jump_ring" else inner_d
        seat = find_seat(body, bridge, karat)
        placed = (_tube(seat, chain_width, karat, inner_d, wire, stones) if bail == "tube"
                  else _rabbit_ear(seat, chain_width, karat, inner_d, stones) if bail == "rabbit_ear"
                  else _loop(seat, chain_width, karat, post, inner_d, wire, plane if bail == "fixed" else "face",
                             stones))
    return finish(seat, placed, bail, chain_width, karat, _unused(bail, post=post, wire=wire), stones)


def finish(seat: Seat, placed: Bail, name: str, chain_width: float | None, karat: int, notes=(),
           stones: m3d.Manifold = NO_STONES) -> Hung:
    """Join a placed bail to its body and prove it: attached, open, hanging straight."""
    metal, cast = fuse(seat.body, placed.solid, f"bail {name}")
    check_open(metal + stones, placed.opening, f"bail {name}")
    hit = (placed.solid ^ stones).volume()
    if hit > MAX_BLOCK_MM3:
        raise ValueError(f"pendant attach: bail {name} stands {hit:.3f} mm³ in a stone")
    tilt = hang_tilt_deg(metal, placed.pivot)
    if tilt > MAX_TILT_DEG:
        raise ValueError(f"pendant hang: with bail {name} the piece hangs {tilt:.1f}° off, limit {MAX_TILT_DEG}")
    dims, bought = {**placed.dims, "kind": name, "anchor": _xyz(seat.anchor)}, []
    if name == "jump_ring":
        ring = _jump_ring(placed, metal, chain_width, karat)
        dims["jump_ring"] = ring.pop("dims")
        bought.append(ring)
    report = [*seat.report, *notes, f"bail {name}: {dims}", f"hangs {tilt:.2f}° off vertical"]
    if dims.get("shows_mm2"):
        report.append(f"bail {name}: {dims['shows_mm2']} mm² of it stands beside the metal in front view (a stone may cover it)")
    return Hung(metal, seat.added + cast, dims, bought, report, placed.pivot, round(tilt, 3))
