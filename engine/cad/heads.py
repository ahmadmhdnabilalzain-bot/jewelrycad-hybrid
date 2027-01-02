"""Heads and settings library (full-CAD track B, issue #289; analysis/FULL_CAD.md).

Parametric builders for every head a designer takes from a Matrix Gold / Rhino library, built as closed solids (rings
of points, manifold3d: cad.contour) and returned as `cad.types.Part`s with their stones in real seats:

- `claw_head`     prongs / claws for every faceted cut: round, flat-tab, V (points and sharp corners) and double claws;
                  a basket of rails; an optional lower gallery rail.
- `bezel_head`    a full bezel following any cut, a cabochon's too, its wall tapered to the lip, over a tapered collet.
- `halo_head`     a halo of melee around ANY outline (the centre cut offset), one or two rows, shared beads or
                  shared claws, on a halo plate under the centre's basket.
- `cluster_head`  packed stones of any cuts (W2's 10 ovals) held by SHARED claws where two girdles meet and single
                  claws on the outer edge, over one gallery plate.
- `pave_field`    hex-packed melee on a flat plate with real seats (cone + through-hole) and
                  four shared beads per stone.

Every stone sits in a real seat: a cutter of the stone's own girdle outline (grown by the setter's fit), the
pavilion cone, a light hole through the bottom, and a clear path above the crown. Gem proportions are the
renderer's and 3DM export's (export.CUTS: table / crown / girdle / pavilion as fractions of the width, Tolkowsky
round), so the seat matches the stone the customer sees.

Local frame of a head: the seat plane at z = 0 (where the pavilion meets the seat's cone rim), the table up (+z), a
fancy cut's length along x (a pear's, heart's or trillion's point at +x). `place(part, frame)` moves a part into the ring frame (cad.types.FRAME: finger axis Y,
head +Z). Units mm. Gauges come from seats.RULES / CONVENTIONS §3 and engine/karat.py (designer minimums are floors).
"""
from __future__ import annotations

import functools
import math
import warnings
from dataclasses import dataclass

import cadquery as cq
import manifold3d as m3d
import numpy as np

import detail_metrics
import export
import seat_rules
import seats
from cad import contour as K
from cad import quality
from cad.types import ANGLE_DEG, CHORD_MM, Part, PlanGap, StonePlacement

# table, crown height, girdle thickness, pavilion depth (fractions of the width): export.CUTS itself, so the seat is
# cut for exactly the stone the renderer and the 3DM show (the published standard proportions, bar B5)
CUTS = {**export.CUTS, "cabochon": (0.0, export.CABOCHON_DOME, 0.0, 0.0)}
SHAPES = tuple(CUTS)
SQUARE_CORNER = {"princess": 0.02, "radiant": 0.10, "emerald": 0.15, "asscher": 0.20, "baguette": 0.0}  # chamfer / W
SQUARE = ("round", "asscher")  # cuts as long as they are wide
CORNERED_FANCY = ("hexagon", "kite", "trapezoid", "halfmoon")
CORNERED_FANCY_MM = (1.2, 10.0)  # width; proven (cad/test_heads small heads, cad/test_new_cuts)

HEAD_RULES = {
    "fit": 0.03,              # seat = girdle + 0.03 all round (stone_policy cip_fit; setters cut 0.02–0.05)
    "clear_above": 1.5,       # the seat cutter keeps this much room above the girdle (no metal over the crown)
    "hole_ratio": 0.45,       # light hole Ø / width (CONVENTIONS §3: 0.3–0.5)
    "tip_over_crown": 0.25,   # a claw tip leans this far in over the girdle (set position, CONVENTIONS §3)
    "basket_depth": 0.9,      # basket bottom below the culet's seat plane, as × pavilion depth
    "rail_d": (0.17, 0.55, 1.1),  # basket / gallery rail Ø: x the stone's width, least, most (designers' frames 0.8-1.3)
    "rail_gap": 0.25,         # gap between the girdle and the upper rail
    "collet_taper_deg": 9.0,  # a bezel's outside draws in toward its foot by this much (designers' 8-10)
    "culet_clear": 0.3,       # a bezel ends this far below the culet
    "halo_gap": 0.25,         # centre girdle to halo melee girdle
    "melee_gap": 0.08,        # melee girdle to girdle along the halo / in the cluster
    "plate": 0.6,             # cluster / pavé plate under the seats
    "halo_plate": 0.4,        # a halo's plate: the pavé-plate gauge (castability PAVE_PLATE), so the halo hangs less
    "halo_melee_drop": 0.2,   # a halo's melee girdles sit this far under the centre's (designers: level, <= 0.3)
    # the designer seats (analysis/SEATS_RESULTS.md, bar B4): rg180's cups (halo, cluster) and rg154's pavé
    "cup_hole_ratio": 0.411,  # rg180 bore / D
    "pave_hole_ratio": 0.443,  # rg154 hole / D
    "pave_rim_ratio": 0.621,  # rg154 cone Ø 0.05 under the surface / D
    "pave_cone_depth": 0.133,  # rg154 cone depth from the surface / D (a bur cone, steeper than the pavilion on D > 1)
    "rim_below_surface": 0.05,  # where rg154's rim is measured
}


# --- outlines ---------------------------------------------------------------------------------------------------

STONE_LEAST_MM = 0.5  # under this no melee is cut and no wall is a setting (CC-09)


def dims(shape: str, L: float, W: float) -> tuple[float, float]:
    if shape not in CUTS:
        raise PlanGap(f"no head for the cut {shape!r}; known: {', '.join(SHAPES)}")
    if shape in CORNERED_FANCY:
        if not CORNERED_FANCY_MM[0] - 1e-9 <= W <= CORNERED_FANCY_MM[1] + 1e-9:
            raise PlanGap(f"a {shape} is proven {CORNERED_FANCY_MM[0]:g} to {CORNERED_FANCY_MM[1]:g} mm wide, not "
                          f"{W:g}: size the stone inside that")
        if L < W - 1e-9:
            raise PlanGap(f"a {shape}'s length runs along x and is at least its width: give L >= W, not {L:g} x {W:g}")
    L, W = (W, W) if shape in SQUARE else (L, W)
    if not (float(W) >= STONE_LEAST_MM and float(L) >= STONE_LEAST_MM):
        raise PlanGap(f"a {shape} stone of {L:g} x {W:g} mm cannot be set: the smallest is {STONE_LEAST_MM} mm")
    return float(L), float(W)


def _melee(asked: float, what: str) -> tuple[float, dict]:
    """(the calibrated size of a melee asked as `asked`, what to say in the Part's meta when it is another)."""
    if not asked >= STONE_LEAST_MM:
        raise PlanGap(f"{what}: stones of {asked:g} mm cannot be set: the smallest is {STONE_LEAST_MM} mm")
    d = float(seats.snap_stone(asked))
    if abs(d - asked) <= 0.05 + 1e-9:
        return d, {}
    warnings.warn(f"{what}: stones of {asked:g} mm asked, {d:g} mm set (calibrated sizes)", stacklevel=3)
    return d, {"asked_stone_d": asked}


def outline_points(shape: str, L: float, W: float, n: int = 96) -> np.ndarray:
    """Girdle outline (n, 2), counter-clockwise, centred, length along x."""
    L, W = dims(shape, L, W)
    if shape == "cabochon":
        shape = "oval"
    return seats.stone_outline(shape, L, W, n) if shape in seats.FANCY_SHAPES else export._outline(shape, L, W, n)


def outline(shape: str, L: float, W: float, fill: bool = False, sides: int = 72) -> K.Contour:
    """The girdle outline as a Contour. fill: a heart's cleft bridged, for the walls and plates that run round it. sides: a
    round one's."""
    L, W = dims(shape, L, W)
    if shape == "baguette":
        p = np.array([(L, W), (-L, W), (-L, -W), (L, -W)]) / 2
    else:
        p = outline_points(shape, L, W, sides if shape == "round" else 144)
    return K.contour(p, K.CLEFT_FILL_MM if fill and shape == "heart" else 0.0)


# --- gems and seats ---------------------------------------------------------------------------------------------

BEAD_LEAN_W = 0.09  # ... and past the girdle, at least this share of the stone's width
BEAD_MARGIN_W = 0.03   # more lean, so the metal stands inside the 150 deg bare arc (quality.bare_arc_deg)
BEAD_BITE_MM = 0.03  # how far a bead reaches into its stone (inside the gate's contact_mm)


def proportions(shape: str, W: float) -> dict:
    t, c, g, p = CUTS[shape]
    return {"table": t, "crown": c * W, "girdle": g * W, "pavilion": p * W}


def girdle_z(shape: str, W: float) -> float:
    """Girdle bottom above the seat plane: the pavilion rests on the cone rim at 0.74 of the outline."""
    return (1 - seats.RULES["cone_rim_ratio"]) * proportions(shape, W)["pavilion"]


CULET = 0.02  # a pavilion ends in a facet this share of the outline


def seat_sides(W: float) -> int:
    """How many sides a round seat is cut with: none longer than SEAT_SIDE_MM. 72 whatever the size left a 6.5 mm seat in flat
    bands of 5 degrees, seen in every picture without its stone. Small melee keep 72: a pave field has thousands."""
    return 72 * max(1, math.ceil(math.pi * W / SEAT_SIDE_MM / 72))


SEAT_SIDE_MM = 0.1


def gem_solid(shape: str, L: float, W: float, grow: float = 0.0, pav_grow: float | None = None,
              sides: int = 72) -> m3d.Manifold:
    """The stone (girdle bottom at z = 0): pavilion to a culet, girdle band, crown to the table; a cabochon's flat base
    and dome. grow: every face offset outward (a seat's clearance); pav_grow: the pavilion's own (default grow)."""
    c = outline(shape, L, W, sides=sides)
    pr = proportions(shape, W)
    if shape == "cabochon":
        q = np.linspace(0.0, 1.0, 13)[1:-1]
        dome = [(c.at(grow, math.sqrt(1 - t * t)), pr["crown"] * t + grow) for t in q]
        return K.loft([(c.at(grow), 0.0), (c.at(grow), max(grow, 0.01)), *dome, (c.at(0.0, 0.12), pr["crown"] + grow)])
    pg = grow if pav_grow is None else pav_grow
    return K.loft([(c.at(0.0, CULET), -pr["pavilion"] - pg), (c.at(pg), 0.0), *([(c.at(grow), 0.0)] if pg != grow else []),
                   (c.at(grow), pr["girdle"]), (c.at(0.0, pr["table"]), pr["girdle"] + pr["crown"] + grow)])


def _turned_seat(W: float, depth: float, fit: float, hole_ratio: float, bur: tuple) -> m3d.Manifold:
    """A round bur seat as one solid of revolution: the outer profile of the stone, the bur cone and the light hole.
    Unioned as three coaxial solids their facets crossed each other, and the slivers hid the seat's edges from the
    gate (`detail` read them as a curve turning 37 deg)."""
    R, pr, zg = W / 2, proportions("round", W), girdle_z("round", W)
    z_rim, rim_ratio, cdepth = bur
    top = zg + pr["girdle"]
    lines = [((zg - pr["pavilion"], CULET * R), (zg, R)), ((zg, R + fit), (top, R + fit)),  # the stone, ((z, r), (z, r))
             ((top, R + fit), (top + pr["crown"] + fit, pr["table"] * R)),
             ((z_rim - cdepth, hole_ratio * R), (z_rim, rim_ratio * R)),                    # the bur cone
             ((-depth, hole_ratio * R), (0.05, hole_ratio * R))]                            # the light hole

    def at(line, z):
        (a, ra), (b, rb) = line
        return ra + (rb - ra) * (z - a) / (b - a)
    knots = {z for line in lines for z, _ in line}
    for i, p in enumerate(lines):
        for q in lines[i + 1:]:
            lo, hi = max(p[0][0], q[0][0]), min(p[1][0], q[1][0])
            if hi > lo:
                u, v = at(p, lo) - at(q, lo), at(p, hi) - at(q, hi)
                if u * v < 0:
                    knots.add(lo + (hi - lo) * u / (u - v))
    zs = sorted(knots)
    profile = []
    for a, b in zip(zs, zs[1:]):
        if b - a < 1e-7:
            continue
        outer = max((ln for ln in lines if ln[0][0] <= a + 1e-7 and ln[1][0] >= b - 1e-7), key=lambda ln: at(ln, (a + b) / 2))
        for z in (a, b):
            ring = (z, at(outer, z))
            if not profile or abs(profile[-1][0] - z) > 1e-7 or abs(profile[-1][1] - ring[1]) > 1e-6:
                profile.append(ring)
    c = outline("round", W, W, sides=seat_sides(W))
    profile = _soften(profile)
    if W > PAVE_FINE_MM:  # a large seat's walls run 0.3-0.5 mm from edge to edge: over the gate's detail edge bar
        profile = _ringed(profile)
    return K.loft([(c.at(0.0, r / R), z) for z, r in profile])


def _ringed(profile: list) -> list:
    """The profile with a ring SEAT_FACET_MM inside each end of every longer piece, so that the faces at the seat's
    edges are finer than the printer's detail edge."""
    out = [profile[0]]
    for a, b in zip(profile, profile[1:]):
        v = np.subtract(b, a)
        length = np.linalg.norm(v)
        if length > 2 * SEAT_FACET_MM:
            out += [tuple(a + v * SEAT_FACET_MM / length), tuple(b - v * SEAT_FACET_MM / length)]
        out.append(b)
    return out


SEAT_FACET_MM = 0.09


def _soften(profile: list) -> list:
    """The (z, r) profile with every corner that turns more than the printer bar, yet too little to read as an edge,
    split into two turns by a BREAK_MM facet (a 1.5 mm stone's pavilion meets its bur cone at 6.9 deg)."""
    out = [profile[0]]
    for before, here, after in zip(profile, profile[1:], profile[2:]):
        u, v = np.subtract(before, here), np.subtract(after, here)
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        turn = 180.0 - math.degrees(math.acos(np.clip(u @ v / (lu * lv), -1.0, 1.0)))
        if ANGLE_DEG < turn <= detail_metrics.SEAM_DEG:
            e = min(BREAK_MM, lu / 2, lv / 2)
            out += [tuple(np.add(here, u * e / lu)), tuple(np.add(here, v * e / lv))]
        else:
            out.append(here)
    return out + [profile[-1]]


BREAK_MM = 0.03

def seat_cutter(shape: str, L: float, W: float, depth: float, fit: float = HEAD_RULES["fit"],
                hole_ratio: float | None = HEAD_RULES["hole_ratio"], clear_above: float | None = None,
                bur: tuple | None = None) -> m3d.Manifold:
    """The seat of one stone in its local frame (seat plane z = 0): the stone itself, its girdle and crown grown by
    `fit` (claws, beads and bezel walls are modelled in their SET position, so the seat is the stone's negative: their
    tips keep hugging the crown) and its pavilion not grown (it bears on the cone, as a setter cuts it: the rim is the
    stone's 0.74 × D, rg180's cups 0.729), plus a light hole (hole_ratio × the outline) from the seat plane down
    `depth`. clear_above: an extra drop-in column above the girdle (for a seat cut into a plate). bur: (z_rim,
    rim_ratio, cone_depth) a round bur cone from rim_ratio × D at z_rim down cone_depth to the hole (rg154's pavé
    seats are cut steeper than the pavilion)."""
    if bur is not None:
        if shape != "round" or clear_above or not hole_ratio:
            raise ValueError(f"a bur cone is a round stone's seat with a light hole, not {shape!r}")
        return seats.tag_seat(_turned_seat(W, depth, fit, hole_ratio, bur), "head", shape, L, W, bur)
    sides = seat_sides(W)
    c = outline(shape, L, W, sides=sides)
    zg = girdle_z(shape, W)
    out = [gem_solid(shape, L, W, grow=fit, pav_grow=0.0, sides=sides).translate([0, 0, zg])]
    if bur is not None:
        z_rim, rim_ratio, cdepth = bur
    if clear_above:
        z = zg + proportions(shape, W)["girdle"]
        out.append(K.slab(c, z - 0.01, z + clear_above, fit))
    if hole_ratio:
        bore = outline("oval" if shape in ("heart", "halfmoon") else shape, L, W)  # a cleft, or a flat side, left a tongue or wire of band
        out.append(K.loft([(bore.at(0.0, hole_ratio), -float(depth)), (bore.at(0.0, hole_ratio), 0.05)]))
    return seats.tag_seat(K.union(out), "head", shape, L, W)


def stone(shape: str, L: float, W: float, setting: str, material: str = "diamond", part: str | None = None,
          xy=(0.0, 0.0), z_seat: float = 0.0, angle_deg: float = 0.0) -> StonePlacement:
    """The placement of a stone seated at local (xy, z_seat): girdle centre, table +z, length rotated by angle."""
    L, W = dims(shape, L, W)
    zc = z_seat + girdle_z(shape, W) + proportions(shape, W)["girdle"] / 2
    a = math.radians(angle_deg)
    size = (W,) if shape == "round" else (L, W)
    return StonePlacement(shape, size, (xy[0], xy[1], zc), (0.0, 0.0, 1.0), setting,
                          None if shape == "round" else (math.cos(a), math.sin(a), 0.0), material, part)


# --- claws ------------------------------------------------------------------------------------------------------

def retainer_top(W: float, zt: float, d: float) -> float:
    """Height of a claw's or bead's top over the seat plane, modelled closed over the girdle whose top is at `zt`
    (seat_rules.prong_tip_set)."""
    return seat_rules.prong_tip_set(W, zt, d)


def prong_d(W: float, karat: int, shape: str = "round") -> float:
    """Claw Ø for a stone of width W (seat_rules.prong_diameter)."""
    return seat_rules.prong_diameter(W, shape, karat)


@dataclass
class Claw:
    xy: tuple          # where the claw meets the girdle (outline point)
    normal: tuple      # outward direction at that point
    kind: str = "round"  # round | tab (flat, a step cut's corners) | v (points and sharp corners)
    arms: tuple = ()   # a V's two ends along the outline
    foot: tuple = ()   # (xy, normal) its post springs from, when that is not its own (a double claw's shared foot)


# the claw counts each cut is held with (the trade's heads: bench_setting prong_count, CONVENTIONS §3)
CLAW_COUNTS = {"round": tuple(range(3, 13)), "oval": (4, 6, 8), "cushion": (4, 6, 8), "pear": (3, 4, 5, 6, 7),
               "marquise": (4, 6, 8), "heart": (3, 5, 6), "trillion": (3, 6), "princess": (4, 6, 8),
               "emerald": (4, 6, 8), "radiant": (4, 6, 8), "asscher": (4, 8), "baguette": (4, 6),
               "lozenge": (4,), "hexagon": (4, 6), "kite": (4,), "trapezoid": (4,), "halfmoon": (3, 4, 5)}
SIX_FROM_LW = 1.2  # six claws on a cornered stone: its corners and the middles of its long sides, on a long one only
V_ARM = 1.1        # a V claw's arms run this far along the outline each way, x the claw's diameter


def claw_count(shape: str, L: float, W: float, photo: int | None = None) -> int:
    """The claws of a head: what the photo shows (a PlanGap when the cut has no such head), else the bench rule's
    count (seat_rules.prong_count), on a cut without that head the nearest one the trade makes."""
    if shape not in CLAW_COUNTS:
        raise PlanGap(f"no claw head for the cut {shape!r}: a {shape} is held by a bezel")
    known = [k for k in CLAW_COUNTS[shape] if k != 6 or shape not in SQUARE_CORNER or L >= SIX_FROM_LW * W]
    if photo:
        if photo not in known:
            raise PlanGap(f"no {photo}-claw head for a {shape} {L:g} x {W:g} (known: {known})")
        return photo
    asked = 3 if shape == "trillion" else 5 if shape == "heart" else seat_rules.prong_count(W, shape, L)
    return min(known, key=lambda k: abs(k - asked))


def claw_layout(shape: str, L: float, W: float, n: int | None = None, double: bool | str = False, compass: bool = False,
                v_tips: bool = False, d: float | None = None, *, karat: int | None = None) -> list[Claw]:
    """Where the claws hold each cut: evenly round a round; on an oval's and a cushion's diagonals; on the corners of a
    cornered cut (tabs; a V on a princess), two a corner for eight, the long sides' middles for six; a hexagon's four (the bench rule's) on its slanted flats, six on its
    corners; a V on every corner of a six-claw hexagon, a kite and a trapezoid; a V on every point
    of a pear, marquise, heart, trillion and lozenge and round claws between. double: a pair in place of every claw but the Vs ("alternate": of every
    second one, a crown's: single claws on the axes, pairs between).
    compass: four claws at the ends of the axes instead of the diagonals. v_tips: a V on every corner. d: claw Ø."""
    n = claw_count(shape, L, W, n)
    L, W = dims(shape, L, W)
    if not d and karat is None:
        raise TypeError("claw_layout: give the claw Ø or the order's karat")
    d = d or prong_d(W, karat, shape)
    c = outline(shape, L, W)
    size = c.length()
    place = np.linspace(0.0, size, 2880, endpoint=False)
    pts, nrm = c.along(place)
    bearing = np.degrees(np.arctan2(pts[:, 1], pts[:, 0]))

    def at(u, kind="round"):
        (q,), (m,) = c.along(np.array([u]))
        ring = c.along(np.array([u - 0.1, u - 0.05, u + 0.05, u + 0.1]))[0]
        sides = [v / np.linalg.norm(v) for v in (ring[1] - ring[0], ring[3] - ring[2])]
        if sides[0] @ sides[1] < math.cos(math.radians(45)) and (sides[0] - sides[1]) @ m > 0:  # a sharp convex corner: its bisector
            m = sides[0] - sides[1]  # points out of a convex corner
            m = m / np.linalg.norm(m)
        arms = tuple(map(tuple, c.along(np.array([u - V_ARM * d, u + V_ARM * d]))[0])) if kind == "v" else ()
        return u, Claw(tuple(q), tuple(m), kind, arms)

    def facing(deg, kind="round"):
        return at(place[int(np.argmin(np.abs((bearing - deg + 180) % 360 - 180)))], kind)

    a, b = L / 2, W / 2
    diagonal = math.degrees(math.atan2(b, a))
    corners = [diagonal, 180 - diagonal, 180 + diagonal, -diagonal]
    if compass:
        if n != 4:
            raise PlanGap(f"a compass head has 4 claws, not {n}")
        got = [facing(t) for t in (0, 90, 180, 270)]
    elif shape == "round":
        got = [facing((45 if n == 4 else 90) + 360 * i / n) for i in range(n)]
    elif shape in ("oval", "cushion") and n < 8:
        got = [facing(t) for t in (corners if n == 4 else [0, 180] + corners if shape == "oval" else corners + [90, 270])]
    elif shape in ("oval", "cushion"):
        first = facing(0)[0]
        got = [at(first + size * (i + 0.5) / 8) for i in range(8)]
    elif shape in ("pear", "marquise", "heart"):
        sides = {"pear": {3: (120, 240), 4: (100, 180, 260), 5: (100, 160, 200, 260), 6: (75, 125, 180, 235, 285),
                          7: (70, 110, 155, 205, 250, 290)},
                 "marquise": {4: (90, 270), 6: (60, 120, 240, 300), 8: (50, 90, 130, 230, 270, 310)},
                 "heart": {3: (125, 235), 5: (65, 140, 220, 295), 6: (65, 140, 180, 220, 295)}}[shape][n]
        got = [facing(0, "v")] + ([facing(180, "v")] if shape == "marquise" else []) + [facing(t) for t in sides]
    elif shape == "lozenge":
        got = [facing(t, "v") for t in (0, 90, 180, 270)]
    elif shape in ("hexagon", "kite", "trapezoid"):  # a V on every corner; a hexagon's four sit on its slanted flats
        corners_xy, kind = export.cut_corners(shape, L, W), "v"
        if shape == "hexagon" and n == 4:
            mids = (corners_xy + np.roll(corners_xy, -1, axis=0)) / 2
            corners_xy, kind = mids[np.abs(mids[:, 0]) > 1e-6], "tab"
        got = [facing(math.degrees(math.atan2(y, x)), kind) for x, y in corners_xy]
    elif shape == "halfmoon":  # a V on each end of the flat side, round claws on the arc
        ends = math.degrees(math.atan2(-b, a))
        got = [facing(t, "v") for t in (ends, 180 - ends)] + [facing(t) for t in {3: (90,), 4: (60, 120), 5: (45, 90, 135)}[n]]
    elif shape == "trillion":
        got = [facing(t, "v") for t in (0, 120, 240)] + ([facing(t) for t in (60, 180, 300)] if n == 6 else [])
    else:
        kind = "v" if shape == "princess" or v_tips else "tab"
        got = [facing(t, kind) for t in corners]
        if n == 6:
            got += [facing(t, "tab") for t in (90, 270)]
        elif n == 8:
            got = [at(u + s * max(0.18 * W, 0.7 * d), "tab") for u, _ in got for s in (-1, 1)]
    if not double:
        return [claw for _, claw in got]
    pair = 0.5 * double_d(d, double) + DOUBLE_GAP_MM / 2
    out = []
    for i, (u, claw) in enumerate(got):
        if claw.kind == "v" or (double == "alternate" and i % 2 == 0):
            out.append(claw)
            continue
        for s in (-1, 1):
            half = at(u + s * pair)[1]
            half.foot = (claw.xy, claw.normal)
            out.append(half)
    return out


DOUBLE_GAP_MM = 0.24  # daylight between the two tips of a double claw


def double_d(d: float, double: bool | str = True) -> float:
    """Each claw of a head with pairs, against the single claw it replaces (a crown's are all as thick: ring021)."""
    return max(seats.RULES["prong_min_d"], (0.9 if double == "alternate" else 0.75) * d)


WAIST_FLOOR_MM = 0.5  # a claw is never cut thinner than this (bench_setting waist_floor)


def _claw_solid(*args, **kwargs) -> m3d.Manifold:
    on_claw = K.fineness()[0]
    with K.finer(on_claw, on_claw):
        return _claw_body(*args, **kwargs)


TAB_HALF = 0.35  # half the thickness of a step cut's claw tab, x its tip Ø


def _claw_body(line, tip, d_base: float, d_tip: float, kind: str, arms=()) -> m3d.Manifold:
    """One claw: a tube up its post (`line`: points from the foot to the girdle contact), waisted as a designer draws it, to the girdle contact, then bending in
    over the crown along a circular arc tangent to the post, to the tip (a domed bead for round claws, a flattened tab
    for step cuts, two arms along the edges from a point or a sharp corner; a cornered fancy cut's V claw is _v_claw). The tube is the hull of consecutive spheres
    along that path, so it has no knuckle where the post and the bend meet and only the tip's dome is a cap."""
    tip = np.asarray(tip, float)
    strict = True
    pts, _tans, posts = _claw_path(line, tip)
    arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    radii = d_base / 2 + (d_tip / 2 - d_base / 2) * arc / arc[-1]
    s = np.clip(arc / arc[posts], 0.0, 1.0)
    waisted = radii * (1 - (1 - seats.RULES["prong_waist_ratio"]) * np.sin(math.pi * s))
    radii = np.maximum(waisted, np.minimum(radii, WAIST_FLOOR_MM / 2))
    balls = [K.ball(r_, p_, strict) for p_, r_ in zip(pts, radii)]
    # the foot is cut flat across the post (a disc, not a sphere): a post meets the shank or the gallery square
    t1 = (pts[1] - pts[0]) / np.linalg.norm(pts[1] - pts[0])
    u = np.cross(t1, [1.0, 0, 0] if abs(t1[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(t1, u)
    a = np.linspace(0, 2 * math.pi, K.segments(radii[0], strict), endpoint=False)[:, None]
    ring = pts[0] + radii[0] * (np.cos(a) * u + np.sin(a) * w)
    balls[0] = m3d.Manifold.hull_points(np.vstack([ring, ring + 0.01 * t1]).tolist())
    pieces = [m3d.Manifold.batch_hull([balls[i], balls[i + 1]]) for i in range(len(balls) - 1)]
    fine = 3 * K.segments(0.8 * d_tip) // 2  # a sphere's facets turn up to 1.35 x its nominal step (CS-07)
    if kind == "tab":  # a flattened dome over the step cut's corner
        pieces.append(m3d.Manifold.sphere(1.0, fine)
                      .scale([0.8 * d_tip, 0.8 * d_tip, TAB_HALF * d_tip]).translate(tip.tolist()))
    elif kind == "v":
        ball = lambda r, at: m3d.Manifold.sphere(r, fine).translate([float(x) for x in at])  # noqa: E731
        pieces += [m3d.Manifold.batch_hull([ball(0.4 * d_tip, tip), ball(0.3 * d_tip, end)]) for end in arms]
    return K.union(pieces)


# a folded V claw, on the cornered fancy cuts (grade C: the lead's reading of a master's claw, none measured in ours)
V_OUT_MM = 0.45   # the wall past the girdle
V_IN_MM = 0.4     # each lip reaches this far in from the girdle, evenly
V_LIP_MM = 0.22   # ... this thick at its inner edge
V_ROUND_MM = 0.25  # the outer corner's radius
FOLDED_V = False  # off until the lead has seen it (analysis/night/); only its own tests and sheet turn it on


def _v_claw(shape: str, L: float, W: float, c: "Claw", stance: "Stance") -> m3d.Manifold:
    """A V claw as a slim folded wall following the two edges from a corner, from the foot up past the girdle, then two
    thin lips over the crown. Each lip ends in an upright face, so the stone's seat cuts a clean edge."""
    pr = proportions(shape, W)
    zg = girdle_z(shape, W)
    zt = zg + pr["girdle"]
    q = np.asarray(c.xy, float)
    arms = [np.asarray(e, float) - q for e in c.arms]
    normals = []
    for a in arms:  # each face's outward normal
        n = np.array([a[1], -a[0]]) / np.linalg.norm(a)
        normals.append(n if n @ q > 0 else -n)
    bisect = (normals[0] + normals[1]) / max(1.0 + float(normals[0] @ normals[1]), 0.35)  # a needle point's fold capped
    middle = (normals[0] + normals[1]) / np.linalg.norm(normals[0] + normals[1])
    # the crown draws in by each edge's distance from the middle: lips in that ratio cross it at one height, no tooth
    far = np.array([float(n @ q) for n in normals])
    share = np.clip(far / far.mean(), 0.75, 1.25)
    across = np.linalg.inv(np.array(normals)) if abs(np.linalg.det(np.array(normals))) > 0.2 else None

    def level(z, out, inn, scale=1.0, offset=0.0):
        inner = inn * share
        fold = q + across @ -inner if across is not None else q - bisect * inner.mean()
        halves = []
        for a, n, deep in zip(arms, normals, inner):
            centre = q + bisect * (out - V_ROUND_MM)
            arc = [centre + V_ROUND_MM * v / np.linalg.norm(v) for v in (n + (middle - n) * k for k in (0, 1 / 3, 2 / 3, 1))]
            xy = np.array([q + a + n * out, *arc, fold, q + a - n * deep])
            halves.append(np.c_[xy * scale + np.asarray(c.normal, float) * offset, np.full(len(xy), z)])
        return halves

    s0, o0, _ = _post(q, np.asarray(c.normal, float), 0.6, stance, (zg + zt) / 2)(stance.base_z)
    top = zt + pr["crown"] / (far.mean() * (1.0 - pr["table"])) * V_IN_MM + V_LIP_MM
    levels = [level(stance.base_z, 0.35, 0.15, s0, o0), level(zg, V_OUT_MM, 0.12), level(zt, V_OUT_MM, V_IN_MM),
              level((zt + top) / 2, 0.3, V_IN_MM), level(top, 0.02, V_IN_MM)]
    return K.union([m3d.Manifold.hull_points(np.vstack([lo[i], hi[i]]).tolist())
                    for lo, hi in zip(levels, levels[1:]) for i in (0, 1)])


POST_STEPS = 6  # a claw's post is this many straight pieces


def _claw_path(line, tip, n_arc: int = 5):
    """Points and unit tangents of a claw's centre line: up its post (`line`, foot to girdle contact), then a circular
    arc leaving the post tangentially and ending at the tip (in the plane of the post's end and the tip); and the index
    of the girdle contact."""
    line = np.asarray(line, float)
    n_post, mid = len(line) - 1, line[-1]
    steps = np.diff(line, axis=0)
    steps /= np.linalg.norm(steps, axis=1)[:, None]
    t1 = steps[-1]
    v = tip - mid
    c = float(np.linalg.norm(v))
    pts = list(line[:-1])
    tans = list(steps)
    perp = v - (v @ t1) * t1
    if np.linalg.norm(perp) < 1e-6 * c:  # the tip straight ahead: a straight claw
        pts += [mid + v * k / n_arc for k in range(n_arc + 1)]
        tans += [t1] * (n_arc + 1)
        return np.asarray(pts), np.asarray(tans), n_post
    nrm = perp / np.linalg.norm(perp)
    phi = math.atan2(float(np.linalg.norm(perp)), float(v @ t1))  # half the arc's angle
    r = c / (2 * math.sin(phi))
    n_arc = max(n_arc, math.ceil(2 * phi / K.TURN))  # 5 pieces round a 34 deg bend turned 6.7 deg each (CS-07)
    centre = mid + r * nrm
    for k in range(n_arc + 1):
        a = 2 * phi * k / n_arc
        pts.append(centre + r * (-nrm * math.cos(a) + t1 * math.sin(a)))
        tans.append(nrm * math.sin(a) + t1 * math.cos(a))
    pts[-1] = tip
    return np.asarray(pts), np.asarray(tans), n_post


FANCY_FOOT = 0.9  # a cornered fancy cut's uprights run nearly upright
FOOT_SCALE = 0.78  # the basket narrows to 0.78 × the girdle outline at its foot (under the pavilion)


CROWN_FOOT = 0.36  # a crown's claws spring from a ring this much of the girdle outline (pairs/ring021: Ø2.6 under Ø7.2)
CROWN_BEND = 1.4   # and open like a tulip: upright at the foot, flaring toward the stone


@dataclass(frozen=True)
class Stance:
    """How a claw head's posts stand: their foot at `base_z`, on the girdle outline scaled by `foot`; straight up to
    the girdle, or opening out toward it (bend > 1)."""
    base_z: float
    foot: float = FOOT_SCALE
    bend: float = 1.0

    @classmethod
    def crown(cls, depth: float, zg: float, pavilion: float) -> "Stance":
        """A crown's: `depth` under the seat plane, flaring no faster than clears the stone's pavilion."""
        free = 0.85 * (depth + zg) / pavilion / (1 - CROWN_FOOT)
        return cls(-depth, CROWN_FOOT, max(1.0, min(CROWN_BEND, free)))


def _post(q, n, pd, stance: Stance, z_mid):
    """Where a claw post is at height z: the girdle point q (outward normal n) scaled toward the foot."""
    def at(z):
        t = (z - stance.base_z) / (z_mid - stance.base_z)
        s = stance.foot + (1 - stance.foot) * max(t, 0.0) ** stance.bend
        o = 0.2 * pd + (pd / 2 - seats.RULES["prong_girdle_overlap"] * pd - 0.2 * pd) * t
        return s, o, np.r_[q * s + n * o, z]
    return at


def _post_line(c: Claw, d: float, stance: Stance, z_mid: float) -> np.ndarray:
    """The centre line of a claw's post, foot to girdle; one of a pair leans over from the foot it shares."""
    own = _post(np.asarray(c.xy, float), np.asarray(c.normal, float), d, stance, z_mid)
    foot = _post(*(np.asarray(v, float) for v in c.foot), d, stance, z_mid) if c.foot else own
    lean = foot(stance.base_z)[2] - own(stance.base_z)[2]
    t = np.linspace(0, 1, POST_STEPS + 1)
    return np.array([own(stance.base_z + (z_mid - stance.base_z) * k)[2] + lean * (1 - k) for k in t])


def claws(shape: str, L: float, W: float, layout: list[Claw], stance: Stance, d: float) -> m3d.Manifold:
    """The claws (Ø d) of a head from the basket's foot to their tips over the crown."""
    L, W = dims(shape, L, W)
    zg = girdle_z(shape, W)
    pr = proportions(shape, W)
    zt = zg + pr["girdle"]  # girdle top
    z_mid = zg + pr["girdle"] / 2
    out = []
    for c in layout:
        if c.kind == "v" and shape in CORNERED_FANCY:
            if not FOLDED_V:
                raise PlanGap(f"the folded V claw of a {shape} is not passed yet: hold it by a bezel"
                              + (", or by the four claws on a hexagon's flats" if shape == "hexagon" else ""))
            out.append(_v_claw(shape, L, W, c, stance))
            continue
        q, n = np.asarray(c.xy, float), np.asarray(c.normal, float)
        z_tip = retainer_top(W, zt, d) - d / 2
        if c.kind == "tab":  # a tab is flatter than a bead: set at a bead's height it hovered 0.11 mm over a baguette
            z_tip = min(z_tip, zt + TAB_HALF * d * seats.RULES["prong_taper_ratio"])
        tip = np.r_[q - n * HEAD_RULES["tip_over_crown"] + n * d / 2 * 0.5, z_tip]
        arms = [np.r_[np.asarray(e, float) * (1 - 0.1 / np.linalg.norm(e)), z_tip - 0.1 * d] for e in c.arms]
        out.append(_claw_solid(_post_line(c, d, stance, z_mid), tip, d, d * seats.RULES["prong_taper_ratio"], c.kind, arms))
    return K.union(out)


def rail_d(W: float) -> float:
    """A basket or gallery rail's Ø under a stone W wide."""
    k, lo, hi = HEAD_RULES["rail_d"]
    return min(hi, max(lo, k * W))


def _rail(shape: str, L: float, W: float, z: float, scale: float, offset: float, d: float, posts) -> m3d.Manifold:
    """A round rail of Ø d centred at height z on the girdle outline scaled by `scale` and offset by `offset` (where the
    claw posts are at that height, so the rail runs through them), tied to a post it does not meet: round a sharp
    point's inside it turns before the point's own claw. posts: where each stands (xy) at that height."""
    wire, line = K.rail(outline(shape, L, W, fill=True).at(0.0, scale), offset, z, d)
    ties = []
    for q in posts:
        near = line[int(np.argmin(np.linalg.norm(line - q, axis=1)))]
        if np.linalg.norm(near - q) > d / 4:
            ties.append(m3d.Manifold.batch_hull([K.ball(d / 2, (*near, z)), K.ball(d / 2, (*q, z))]))
    return K.union([wire, *ties])


def _bead(xy, bd: float, top_z: float, foot_z: float, round_n: int | None = None) -> m3d.Manifold:
    """A bead with its stem: a sphere of Ø bd whose top is at top_z, on a stem (0.8 bd) down to foot_z in the plate
    (seats.bead_pin: the bead is cast on a post, never floating). The seat cutters of its stones notch it where it
    leans over their girdles, as a designer's boolean does. round_n: segments round it (None: contour.segments')."""
    zc = top_z - bd / 2
    stem = m3d.Manifold.cylinder(zc - foot_z, 0.4 * bd, 0.4 * bd, round_n or K.segments(0.4 * bd))
    ball = m3d.Manifold.sphere(bd / 2, round_n or K.segments(bd / 2))
    return stem.translate([float(xy[0]), float(xy[1]), foot_z]) + ball.translate([float(xy[0]), float(xy[1]), zc])


def _hold_offset(h: float, r_stone: float, r_bead: float, overlap: float) -> float:
    """Offset across the line of two stones (half-distance h) that puts a bead over both girdles by `overlap`."""
    target = r_stone + r_bead - overlap
    return math.sqrt(max(target * target - h * h, 0.0))


# --- heads ------------------------------------------------------------------------------------------------------

def _placements(shape, L, W, setting, material, name, xy=(0.0, 0.0), z=0.0, angle=0.0):
    return [stone(shape, L, W, setting, material, name, xy, z, angle)]


# a claw head that reads faceted once its seat is cut is built again this much finer: (claws, rails and the rest).
# One that passes is left as it was, so its shape and every verdict stored for it stay (CS-07)
FINER = ((2.0, 1.5), (2.0, 2.0))


def _turns_fine(part: Part) -> bool:
    metal = part.shape
    for c in part.cutters:
        metal = metal - c
    ready = detail_metrics.printer_ready(detail_metrics.measure(seats.manifold_to_trimesh(metal)))
    return not any(f.startswith("turn p95") for f in ready["fails"])


def _finer_if_faceted(build):
    @functools.wraps(build)
    def head(*args, **kwargs) -> Part:
        part = build(*args, **kwargs)
        if _turns_fine(part):
            return part
        for on_claws, rest in FINER:
            with K.finer(on_claws, rest):
                again = build(*args, **kwargs)
            if _turns_fine(again):
                return again
        return part  # no finer build passes: the sign-off says what is coarse

    return head


@_finer_if_faceted
def claw_head(shape: str, L: float, W: float, n_claws: int | None = None, double: bool | str = False,
              rails: int = 1, gallery_rail: bool = True, *, karat: int, compass: bool = False, v_tips: bool = False,
              claw_d: float | None = None, material: str = "diamond", name: str = "head",
              crown_depth: float | None = None, base_mm: float | None = None,
              layout: list[Claw] | None = None, band_w: float | None = None, saddle_r: float | None = None) -> Part:
    """A claw (prong) head for any faceted cut: the claws, `rails` basket rails under the girdle, an optional gallery
    rail at the basket's foot, and the seat (cutter) of the stone. The stone sits on the seat plane z = 0; the basket
    foot is at z = -basket_depth × pavilion. n_claws: the photo's count (None: the bench rule's); claw_d: the design's
    claw Ø, a fragile stone's for one (None: the bench rule's). crown_depth: a crown instead of a basket: the claws
    open like a tulip from a small ring this far under the seat plane, with no rail between. base_mm: the basket's
    foot this far under the seat plane, as measured on the piece (None: the bench rule's). layout: the claws where
    they are (cad.free_prongs), instead of the cut's rule; n_claws, double, compass and v_tips are the rule's.
    band_w: the width of the band the head stands on: the light hole is narrowed to leave BAND_WALL_MM each side of it,
    and left out where that leaves no hole. saddle_r: the band's outer radius under the head: the foot bends to it
    (the head's x runs round the finger)."""
    if layout and (n_claws or double or compass or v_tips):
        raise ValueError("a given layout says where every claw is: drop n_claws, double, compass and v_tips")
    n_claws = len(layout) if layout else claw_count(shape, L, W, n_claws)
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    single = claw_d or prong_d(W, karat, shape)
    pd = double_d(single, double) if double else single
    zg = girdle_z(shape, W)
    wire = rail_d(W)
    crown = crown_depth is not None
    if crown:
        stance, rails = Stance.crown(crown_depth, zg, pr["pavilion"]), 0
    else:  # a shallow cut still stands on a basket
        stance = Stance(-(base_mm or max(HEAD_RULES["basket_depth"] * pr["pavilion"], 1.5 * wire)),
                        FANCY_FOOT if shape in CORNERED_FANCY else FOOT_SCALE)
    base_z = stance.base_z
    layout = layout or claw_layout(shape, L, W, n_claws, double, compass, v_tips, single, karat=karat)
    z_mid = zg + pr["girdle"] / 2
    at = _post(np.zeros(2), np.zeros(2), pd, stance, z_mid)
    posts = [_post(*(np.asarray(v, float) for v in c.foot or (c.xy, c.normal)), pd, stance, z_mid) for c in layout]
    pieces = [claws(shape, L, W, layout, stance, pd)]
    levels = [base_z + wire / 2] if gallery_rail or not rails else []
    for i in range(rails):
        z = zg - HEAD_RULES["rail_gap"] - wire / 2 - i * (wire + 0.45)
        if z - wire / 2 > base_z + wire + 0.2 or not levels:
            levels.append(z)
    for z in levels:
        scale, offset, _ = at(z)
        d = wire * (LOWER_RAIL if shape in CORNERED_FANCY and z == levels[0] and len(levels) > 1 else 1.0)
        z = z - (wire - d) / 2  # its underside stays at the foot
        folded = [c.kind == "v" and shape in CORNERED_FANCY for c in layout]
        ties = [p(z)[2][:2] for p, f in zip(posts, folded) if not f]  # a folded V's walls meet the rail themselves
        if shape in CORNERED_FANCY:
            offset = min(offset, RAIL_OUT_MM - d / 2)  # ... and the rail ends inside them
        pieces.append(_rail(shape, L, W, z, scale, offset, d, ties))
    # the light hole opens through the basket foot and stops 0.3 under it: 2 mm under it, it cut a slot right across
    # a 2.2 mm shank top wherever the head stood. The stone's own pavilion in the cutter still clears a culet below
    # (a crown is open between its claws: the hole would only cut away the ring they spring from)
    hole = None if crown else HEAD_RULES["hole_ratio"]
    if hole and band_w is not None:  # metal beside the hole, whichever way the stone is turned on the band
        room = band_w - 2 * BAND_WALL_MM
        hole = min(hole, room / max(L, W)) if room >= LIGHT_HOLE_LEAST_MM else None
    cut = seat_cutter(shape, L, W, depth=abs(base_z) + 0.3, hole_ratio=hole)
    metal = K.union(pieces)
    if saddle_r:  # all of the foot drops with the band, nothing at the girdle moves
        top = zg - HEAD_RULES["rail_gap"]

        def bend(x, y, z):
            share = min(max((top - z) / (top - base_z), 0.0), 1.0)
            return x, y, z - share * (saddle_r - math.sqrt(saddle_r ** 2 - min(abs(x), 0.9 * saddle_r) ** 2))
        metal = metal.refine_to_length(0.4).warp(lambda v: bend(*v))
    return Part(name, "head", metal, _placements(shape, L, W, "claw" if shape != "round" else "prong", material, name),
                cutters=[cut], meta={"kind": "claw", "shape": shape, "size": (L, W), "claws": len(layout),
                                     "feet": [list(f) for f in _feet(layout, pd, stance)],
                                     "prong_d": round(pd, 3), "basket_z": round(base_z, 3), "saddle_r": saddle_r})


def _feet(layout: list[Claw], d: float, stance: Stance) -> list[np.ndarray]:
    """Where a claw head's posts end, one for each claw (a double claw has one foot)."""
    springs = {tuple(np.round(np.r_[c.foot or (c.xy, c.normal)].ravel(), 6)) for c in layout}
    return [np.r_[np.array(s[:2]) * stance.foot + np.array(s[2:]) * 0.2 * d, stance.base_z] for s in sorted(springs)]


BAND_WALL_MM = 0.8  # a shank keeps this much metal each side of a light hole
LOWER_RAIL = 0.8    # a cornered fancy cut's foot rail against its upper one
RAIL_OUT_MM = 0.33  # ... and how far its rails stand past the outline at most
LIGHT_HOLE_LEAST_MM = 0.5  # a narrower bore does not cast open: none is cut
HALO_EDGE_MM = 0.12  # a halo plate's top edges: the intent's surface.edge_radius when it gives one
BEZEL_RIM_STEP = 0.1  # a bezel's open back stays this far inside its seat cone's rim: a flat step under the bearing
BEZEL_LEDGE_MM = 0.5  # metal under the bearing before a bezel's back opens out


def bezel_head(shape: str, L: float, W: float, height: float | None = None, *, karat: int,
               walls: tuple[float, float] | None = None,
               material: str = "diamond", name: str = "bezel") -> Part:
    """A full bezel: the shop rule's wall at the girdle (seat_rules.bezel_walls), tapered to its lip half way up the
    crown for burnishing, over a collet that draws in toward its foot; the seat cutter shapes the bearing, the back is
    open. height: the whole head, from the lip down (default: past the culet, so the stone never touches finger or
    bench; a lower head leaves the culet to the band's own pocket). walls: the design's (wall, lip), a fragile stone's
    for one (None: the bench rule's)."""
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    wall, lip = walls or seat_rules.bezel_walls(W, karat)
    zg = girdle_z(shape, W)
    zt = zg + pr["girdle"]
    rise = seat_rules.bezel_lip_height(pr["crown"])
    whole = rise + pr["girdle"] + max(pr["pavilion"] + HEAD_RULES["culet_clear"], BEZEL_LEDGE_MM + wall)
    height = height or whole
    bottom = zt + rise - height
    fit = HEAD_RULES["fit"]
    out, bare = outline(shape, L, W, fill=True), outline(shape, L, W)
    foot = max(wall / 2, wall - max(0.0, zg - bottom) * math.tan(math.radians(HEAD_RULES["collet_taper_deg"])))
    r = min(0.12, 0.4 * lip)
    top = zt + rise
    body = K.loft([(out.at(fit + foot - r), bottom), (out.at(fit + foot), bottom + r), (out.at(fit + wall), min(zg, top - 0.02)),
                   (out.at(fit + lip), top - r), (out.at(fit + lip - 0.3 * r), top - 0.3 * r), (out.at(fit + lip - r), top)])
    # the open back, inside the seat cone's rim (cone_rim_ratio x the outline, less BEZEL_RIM_STEP): cut at the outline
    # - 0.3 it ran under the rim and left a knife-edge ring of metal round the bearing (H1)
    rim = seats.RULES["cone_rim_ratio"] - 2 * BEZEL_RIM_STEP / W
    under = zg if shape == "cabochon" else 0.0  # what the stone bears on: its flat base, or the cone's rim
    back = K.loft([(bare.at(0.0, rim), min(bottom, under - BEZEL_LEDGE_MM) - 0.1), (bare.at(0.0, rim), under + 0.01)])
    cut = seat_cutter(shape, L, W, depth=height + 1.0, hole_ratio=None, clear_above=rise + 1.0)
    return Part(name, "setting", body - back, _placements(shape, L, W, "bezel", material, name), cutters=[cut],
                meta={"kind": "bezel", "shape": shape, "size": (L, W), "wall": round(wall, 3), "lip": round(lip, 3),
                      "height": round(height, 3), "bottom": round(bottom, 3), "foot": round(foot, 4),
                      "culet_clear_mm": round(zg - pr["pavilion"] - bottom, 3)})


def _closest(pts: np.ndarray) -> float:
    """The least distance between two of the points."""
    return float(np.min(np.linalg.norm(pts[:, None] - pts[None], axis=2) + 1e9 * np.eye(len(pts))))


def halo_head(shape: str, L: float, W: float, melee_d: float | None = None, rows: int = 1,
              retention: str = "beads", *, karat: int, material: str = "diamond", name: str = "halo",
              edge: float | None = None, gap: float | None = None, count: int | None = None) -> Part:
    """A halo of melee around ANY centre outline: the melee girdles on the centre outline grown by
    halo_gap + melee/2 (row 2 further out), evenly spaced at melee + melee_gap along it, each in its own seat on a
    halo plate that follows the outline, held by shared beads between neighbours (retention='beads', 2 per gap:
    inner and outer edge) or shared claws ('claws'). The halo plate's top is the melee seat plane, set so the melee
    girdles sit about level with the centre's (halo_melee_drop under it; seated by their tables under the centre's
    girdle, on a 0.6 plate, W3's halo hung 1.2 under it and read medium, not low). edge: the plate's top edge round;
    gap: the centre's girdle to the melee girdles (a bezel's wall is wider than halo_gap); count: the design's melee
    count in the first row, spread evenly round it (never more than fit at melee + melee_gap: W3's intent asks 26
    where 28 fit)."""
    L, W = dims(shape, L, W)
    melee_d, other = _melee(max(0.9, min(1.5, 0.18 * W)) if melee_d is None else melee_d, name)
    gap, mg = gap or HEAD_RULES["halo_gap"], HEAD_RULES["melee_gap"]
    plate = HEAD_RULES["halo_plate"]
    zg_c = girdle_z(shape, W)
    pr_m = proportions("round", melee_d)
    # melee seat plane: the melee girdles just under the centre's
    z_m = zg_c - girdle_z("round", melee_d) - HEAD_RULES["halo_melee_drop"]
    stones, cutters, beads = [], [], []
    short = None
    rim = outline(shape, L, W, fill=True)
    bd = seats.pave_bead(melee_d, karat)
    grow_in = gap - 0.1
    zt_m = z_m + girdle_z("round", melee_d) + pr_m["girdle"]  # melee girdle top
    top_b = bead_top(melee_d, zt_m - z_m, bd)  # bead top over the melee seat
    for r in range(rows):
        g = gap + melee_d / 2 + r * (melee_d + mg)
        n_fit = max(3, int(rim.length(g) // (melee_d + mg)))
        n = min(count, n_fit) if count and r == 0 else n_fit
        pts, nrm = rim.walk(n=n, d=g)
        while n > 3 and _closest(pts) < melee_d:  # across a heart's cleft they met, evenly spaced along it (CC-09)
            n -= 1
            pts, nrm = rim.walk(n=n, d=g)
        if count and r == 0 and n < count:
            short = f"{count} melee of {melee_d:g} mm asked, {n} fit round this centre; {n} set"
            warnings.warn(short, stacklevel=2)
        for (x, y) in pts:
            stones.append(stone("round", melee_d, melee_d, "halo", material, name, (x, y), z_m))
            cutters.append(seat_cutter("round", melee_d, melee_d, depth=plate + 0.5,
                                       hole_ratio=HEAD_RULES["cup_hole_ratio"]).translate([x, y, z_m]))
        n = len(pts)
        spots = []  # where this row's beads stand
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            mid = (p + q) / 2
            nm = (nrm[i] + nrm[(i + 1) % n])
            nm = nm / np.linalg.norm(nm)
            h = np.linalg.norm(q - p) / 2
            reach = melee_d / 2 + bd / 2 - bead_lean(melee_d, bd)
            if retention == "beads" and h <= reach:  # one bead on the inner and one on the outer edge of every gap
                off = _hold_offset(h, melee_d / 2, bd / 2, bead_lean(melee_d, bd))
                spots += [mid + sgn * nm * off for sgn in (1, -1)]
            elif retention == "beads":  # melee spread wider than a bead spans (H1's 18 where 26 fit): a shared bead
                # stood off both girdles, holding neither; each stone gets its own pair, 45 deg off the gap's line
                t = (q - p) / (2 * h)
                for c0, tt in ((p, t), (q, -t)):
                    spots += [c0 + reach * math.sqrt(0.5) * (tt + sgn * nm) for sgn in (1, -1)]
            else:  # a shared claw in every gap, leaning over both girdles
                cd = max(seats.RULES["prong_min_d"], 0.4 * melee_d)
                beads.append(_bead(mid, cd, z_m + bead_top(melee_d, zt_m - z_m, cd),
                                   z_m - plate / 2))
        if retention == "beads":  # round a heart's cleft and tip one stone's beads stand to one side of it
            more = _close_round(pts, spots, reach, bd, most_deg=quality.STONE["hold_gap_deg"])[len(spots):]
            spots += [q for q in more if all(np.linalg.norm(q - b) > bd / 2 for b in spots)]
        beads += [_bead(c, bd, z_m + top_b, z_m - plate / 2) for c in spots]
        grow_out = g + melee_d / 2 + 0.3
    edge = min(HALO_EDGE_MM if edge is None else edge, 0.4 * plate)
    ring = (K.slab(rim, z_m - plate, z_m, grow_out, round_top=edge)
            - K.slab(rim, z_m - plate - 0.1, z_m + 0.1, max(0.0, grow_in)))
    ring = K.union([ring, *beads])
    return Part(name, "setting", ring, stones, cutters=cutters,
                meta={"kind": "halo", "outline": shape, "melee_d": melee_d, "stones": len(stones), "rows": rows,
                      "retention": retention, "seat_z": round(z_m, 3), "plate_z": round(z_m - plate, 3),
                      "size": (L, W), "rim": round(grow_out - 0.3, 3), **({"said": short} if short else {}), **other})


GALLERY_FRAMES = (0.33, 0.75)  # the two frames under a halo, as a share of the way from its plate down to the band
GALLERY_LEAST_MM = 2.0         # less room than this has no open gallery
GALLERY_STRUT_MM = 5.0         # a strut at least this often round the halo, never fewer than eight
GALLERY_STRUT_D = 0.85         # a strut's Ø, x the frame's


def halo_gallery(halo: Part, room: float, collet: float, frame_d: float, name: str = "under_gallery") -> Part:
    """The open gallery under a halo (in its head frame): two wires that follow its outline, drawing in from the plate
    to the centre's collet, and the struts that carry the plate on them. room: from the plate's underside down to the
    band; collet: the centre setting's outer wall, off the girdle outline. meta feet: where it stands on the band."""
    m = halo.meta
    if room < GALLERY_LEAST_MM:
        raise PlanGap(f"{name}: {room:.2f} mm under the halo, an open gallery needs {GALLERY_LEAST_MM}")
    c = outline(m["outline"], *m["size"], fill=True)
    z0, d0, d1 = m["plate_z"], m["rim"], collet + 0.3 * frame_d
    top = z0 + 0.1  # sunk into the plate, whose underside is all it touches
    levels = [(z0 - f * room, d0 + (d1 - d0) * f / GALLERY_FRAMES[-1]) for f in GALLERY_FRAMES]
    wires = [K.rail(c.at(), d, z, frame_d)[0] for z, d in levels]
    n = max(8, 4 * math.ceil(c.length(d0) / GALLERY_STRUT_MM / 4))
    r = GALLERY_STRUT_D * frame_d / 2
    nodes = [(top, d0), *levels]
    lines = [np.c_[c.walk(n=n, d=d, start=0.5 / n)[0], np.full(n, z)] for z, d in nodes]
    struts = [m3d.Manifold.batch_hull([K.ball(r, a[i]), K.ball(r, b[i])]) for a, b in zip(lines, lines[1:]) for i in range(n)]
    roof = K.slab(c, z0 + 0.3, z0 + 3.0, d0 + 3.0)  # nothing of it stands through the plate into the melee's seats
    corners = c.walk(n=4, d=levels[-1][1], start=0.125)[0]
    return Part(name, "gallery", K.union([*wires, *struts]) - roof,
                meta={"kind": "halo_gallery", "feet": [[*q, levels[-1][0]] for q in corners], "struts": n,
                      "prong_d": frame_d})


def _close_round(centres, beads, reach: float, bead_d: float, within=None, most_deg: float = 180.0) -> list:
    """`beads` and one more for every stone whose beads all stand to one side of it (a gap over `most_deg`) or are
    only two, in the middle of its widest side at `reach` from its centre, or as near as `within` (half-extents of the plate) lets it."""
    out = list(beads)
    for c in np.asarray(centres, float):
        for _ in range(3):  # one bead a pass: an end stone can be bare on both sides after the first
            on = [q - c for q in out if np.linalg.norm(q - c) < reach + bead_d / 4]
            turns = sorted(math.atan2(v[1], v[0]) for v in on)
            gaps = [(b - a, a) for a, b in zip(turns, turns[1:] + [turns[0] + 2 * math.pi])] if turns else []
            if not turns:
                new = [c + reach * np.array([math.cos(t), math.sin(t)]) for t in np.arange(4) * math.pi / 2 + math.pi / 4]
            elif len(turns) < 3 or max(gaps)[0] > math.radians(most_deg) + 1e-6:
                t = max(gaps)[1] + max(gaps)[0] / 2
                new = [c + reach * np.array([math.cos(t), math.sin(t)])]
            else:
                break
            out += new if within is None else [np.clip(q, -np.asarray(within), within) for q in new]
    return out


def _between(sites, pitch: float, stone_d: float, bead_d: float, lean: float) -> list:
    """Two beads between every two neighbouring stones, one each side of the gap, each `lean` over both girdles: for a
    lattice whose triangle centres are too far from its stones for one bead to reach the three (CC-02)."""
    off = _hold_offset(pitch / 2, stone_d / 2, bead_d / 2, lean)
    out = []
    for a in range(len(sites)):
        for b in range(a + 1, len(sites)):
            v = sites[b] - sites[a]
            if np.linalg.norm(v) < pitch * 1.25:
                n = np.array([-v[1], v[0]]) / np.linalg.norm(v)
                out += [(sites[a] + sites[b]) / 2 + k * off * n for k in (1, -1)]
    return out


def gap_beads(centres: np.ndarray, stone_d: float, bead_d: float, bite: float, share_gap: float = 0.45) -> np.ndarray:
    """Where a cluster of equal rounds is held by the fewest beads: one in every gap between three stones and one
    outside every two neighbours on the cluster's edge (pairs/rg173: 6 + 6 pins on its 1 + 6), each leaning `bite` over
    the girdles it holds; a stone still held on one side only gets a bead of its own opposite. (n, 2)."""
    from scipy.spatial import Delaunay
    P = np.asarray(centres, float)
    reach, near = (stone_d + bead_d) / 2 - bite, stone_d + share_gap
    out, edges = [], {}
    if len(P) >= 3 and np.linalg.matrix_rank(P - P.mean(0), tol=1e-6) == 2:
        for tri in Delaunay(P).simplices:
            pairs = [tuple(sorted((int(tri[a]), int(tri[b])))) for a, b in ((0, 1), (1, 2), (0, 2))]
            if max(np.linalg.norm(P[a] - P[b]) for a, b in pairs) > near:
                continue
            out.append(P[tri].mean(0))
            for e in pairs:
                edges.setdefault(e, []).append(P[tri].mean(0))
    for a in range(len(P)):
        for b in range(a + 1, len(P)):
            v, inner = P[b] - P[a], edges.get((a, b), [])
            if np.linalg.norm(v) > near or len(inner) > 1:
                continue
            mid, n = (P[a] + P[b]) / 2, np.array([-v[1], v[0]]) / np.linalg.norm(v)
            off = _hold_offset(np.linalg.norm(v) / 2, stone_d / 2, bead_d / 2, bite)
            out += [mid + k * off * n for k in (1, -1) if all((g - mid) @ (k * n) <= 0 for g in inner)]
    out = _close_round(P, out, reach, bead_d)
    return np.array(out)


def cluster_head(stones_spec: list[dict], *, karat: int, material: str = "diamond", name: str = "cluster",
                 share_gap: float = 0.45) -> Part:
    """Packed stones of any cuts held by SHARED claws: one claw where two girdles come within `share_gap` (it holds
    both), single claws on the outer edge where a stone has no neighbour, and one gallery plate under all seats.
    stones_spec: [{shape, L, W, x, y, angle}] in the head's frame (seat planes at z = 0)."""
    if not stones_spec:
        raise PlanGap(f"{name}: a cluster of no stones")
    for i, a in enumerate(stones_spec):
        for b in stones_spec[i + 1:]:
            if math.hypot(a["x"] - b["x"], a["y"] - b["y"]) < 0.25 * min(a["W"], b["W"]):
                raise PlanGap(f"{name}: two stones stand in one place, at ({a['x']:g}, {a['y']:g})")
    stones, cutters = [], []
    outlines = []
    for s in stones_spec:
        sh, L, W = s["shape"], s.get("L", s["W"]), s["W"]
        L, W = dims(sh, L, W)
        a = math.radians(s.get("angle", 0.0))
        rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        p = outline_points(sh, L, W, 120) @ rot.T + [s["x"], s["y"]]
        outlines.append((sh, L, W, p))
        stones.append(stone(sh, L, W, "cluster", material, name, (s["x"], s["y"]), 0.0, s.get("angle", 0.0)))
        cutters.append(seat_cutter(sh, L, W, depth=2.0, hole_ratio=HEAD_RULES["cup_hole_ratio"])
                       .rotate([0, 0, s.get("angle", 0.0)]).translate([s["x"], s["y"], 0]))
    Wmin = min(o[2] for o in outlines)
    pd = prong_d(Wmin, karat)
    # (girdle top, width) of each stone: a claw is as high as the tallest stone it holds asks. One height from the
    # smallest width was capped under a large centre's girdle (CC-03: 10 mm among 2 mm stones)
    tops = [(girdle_z(o[0], o[2]) + proportions(o[0], o[2])["girdle"], o[2]) for o in outlines]
    centre = np.mean([o[3].mean(0) for o in outlines], axis=0)
    claw_pts = []
    # shared claws: the closest pair of points between two outlines, when the girdles nearly touch
    for i in range(len(outlines)):
        for j in range(i + 1, len(outlines)):
            P, Q = outlines[i][3], outlines[j][3]
            d = np.linalg.norm(P[:, None] - Q[None], axis=2)
            k = np.unravel_index(np.argmin(d), d.shape)
            if d[k] <= share_gap:
                claw_pts.append(((P[k[0]] + Q[k[1]]) / 2, 2, max(tops[i], tops[j])))
    # outer claws: on each stone's outward side, where no shared claw is near
    for (sh, L, W, p), top in zip(outlines, tops):
        c = p.mean(0)
        out_dir = c - centre
        out_dir = out_dir / (np.linalg.norm(out_dir) + 1e-9) if np.linalg.norm(out_dir) > 1e-6 else np.array([1.0, 0])
        for ang in (-50, 50) if len(outlines) > 1 else (45, 135, 225, 315):
            a = math.radians(ang)
            v = np.array([out_dir[0] * math.cos(a) - out_dir[1] * math.sin(a),
                          out_dir[0] * math.sin(a) + out_dir[1] * math.cos(a)])
            q = p[np.argmax((p - c) @ v)]
            if all(np.linalg.norm(q - cp) > 1.2 * pd for cp, *_ in claw_pts):
                claw_pts.append((q, 1, top))
    cs = m3d.CrossSection.batch_hull([m3d.CrossSection([o[3].tolist()]) for o in outlines]).offset(
        -0.02, m3d.JoinType.Round, 2.0, 48).simplify(0.01)
    plate = HEAD_RULES["plate"]
    pieces = [K.slab(K.contour(np.asarray(cs.to_polygons()[0], float)), -plate, 0.0, round_bottom=0.15)]
    # a claw leans over the girdle(s) it holds; the seats notch it to the stones
    for q, k, (zt, W) in claw_pts:
        d = pd * (1.15 if k == 2 else 1.0)
        pieces.append(_bead(q, d, bead_top(W, zt, d), -plate / 2))
    base = K.union(pieces)
    return Part(name, "head", base, stones, cutters=cutters,
                meta={"kind": "cluster", "stones": len(stones), "claws": len(claw_pts),
                      "shared_claws": sum(1 for _, k, _ in claw_pts if k == 2), "prong_d": round(pd, 3)})


def bead_lean(W: float, bd: float) -> float:
    """How far a bead reaches past a girdle: the halo's share of the bead, and on a large stone enough of the stone
    that the metal left over its crown (the seat takes HEAD_RULES['fit'] of it) still holds it (CC-02)."""
    return min(max(seats.RULES["halo_bead_overlap"] * bd, BEAD_LEAN_W * W) + BEAD_MARGIN_W * W, 0.4 * bd)


def bead_top(W: float, zt: float, bd: float) -> float:
    """A bead's top over the seat plane: the prong rule's, and no higher than lets the bead reach the crown it leans
    over (halo_bead_overlap past the girdle, BEAD_BITE_MM into the stone): under 1 mm and over 2 mm the rule's height
    left the bead hovering over the crown (CC-02)."""
    pr = proportions("round", W)
    slope = pr["crown"] / (W * (1 - pr["table"]) / 2)
    r, lean = bd / 2, bead_lean(W, bd)
    centre = zt - slope * (r - lean) + (r - BEAD_BITE_MM) * math.hypot(1.0, slope)
    return min(retainer_top(W, zt, bd), centre + r)


# CC-08: melee up to this size, whose counts run to thousands, takes beads of PAVE_BEAD_N segments round, 7.5 deg a
# facet (over 8, detail_metrics.SEAM_DEG, the gate reads a bead's facets as edges); 72 were half a piece's faces.
# Over it, 48 left facets the gate's detail edge bar refuses: contour.segments'
PAVE_FINE_MM, PAVE_BEAD_N = 1.3, 48


def _pave_bead_n(d: float) -> int | None:
    return PAVE_BEAD_N if d <= PAVE_FINE_MM else None


def pave_seat(d: float) -> tuple[float, dict]:
    """A pavé melee's seat plane under the plate top (z = 0) and its seat_cutter arguments, cut like rg154's
    (analysis/SEATS_RESULTS.md, bar B4): a bur cone of 0.621 × D at 0.05 under the surface going down 0.133 × D to
    a 0.443 × D hole. The stone rests on the cone, so its seat plane is where its pavilion is 0.621 × D wide: the
    stone's own rim (0.74 × D) sits (0.74 − 0.621) × pavilion over it."""
    pav = proportions("round", d)["pavilion"]
    z_rim = -HEAD_RULES["rim_below_surface"]
    u = (seats.RULES["cone_rim_ratio"] - HEAD_RULES["pave_rim_ratio"]) * pav  # stone seat plane over the rim plane
    zs = z_rim + u
    return zs, {"hole_ratio": HEAD_RULES["pave_hole_ratio"],
                "bur": (-u, HEAD_RULES["pave_rim_ratio"],
                        max(0.02, HEAD_RULES["pave_cone_depth"] * d - HEAD_RULES["rim_below_surface"]))}


def _pave_room(name: str, what: str, have: float, d: float, karat: int) -> None:
    """A pavé stone needs half a bead of metal each side of it: less cannot be set."""
    need = d + seats.pave_bead(d, karat)
    if have < need - 1e-6:
        raise PlanGap(f"{name}: {what} {have:.2f} mm, a {d:g} mm stone and its beads need {need:.2f}")


RIM_W = seats.ROW["rail_min"]  # a pave rim wire: the designer floor for a rail


def pave_field(width: float, length: float, stone_d: float, plate: float | None = None,
               *, karat: int, material: str = "diamond", name: str = "pave", rim: bool = False) -> Part:
    """A pavé plate width × length (along x) with hex-packed melee: each stone in a real seat (cone + hole), four
    shared beads per stone at the triangle centres of the lattice, a rim of `edge` along the borders. A curved
    field on a band is `pave_band`. rim: a wire RIM_W wide along each long side, the field inside them (a designer's
    narrow tile). The metal passes the 3M-face budget (detail_metrics.DELIVER_FACES) from about 22 mm square of
    0.8 mm stones, 28 of 1.0, 32 of 1.5 (500 to 1,100 mm²); the beads are not coarsened to fit."""
    d, other = _melee(stone_d, name)
    inner = width - 2 * RIM_W if rim else width  # what the stones and beads have
    _pave_room(name, "width inside the rim" if rim else "width", inner, d, karat)
    _pave_room(name, "length", length, d, karat)
    plate = plate or max(HEAD_RULES["plate"], seats.RULES["pave_plate"] + 0.2)
    pitch = seats.pave_pitch(d)
    bd = seats.pave_bead(d, karat)
    edge = bd * 0.6 + 0.1
    rows = max(1, int((inner - 2 * edge - d) // (pitch * math.sqrt(3) / 2)) + 1)
    per = max(1, int((length - 2 * edge - d) // pitch) + 1)
    zs, seat_kw = pave_seat(d)  # the seat plane: rg154's cone 0.05 under the plate top
    pts = []
    for r in range(rows):
        y = (r - (rows - 1) / 2) * pitch * math.sqrt(3) / 2
        off = 0.5 * pitch if r % 2 else 0.0
        n = per - (1 if r % 2 else 0)
        for i in range(n):
            pts.append(((i - (n - 1) / 2) * pitch + off * 0, y))
    pts = np.asarray(pts, float)
    stones, cutters = [], []
    for x, y in pts:
        stones.append(stone("round", d, d, "pave", material, name, (x, y), zs))
        cutters.append(seat_cutter("round", d, d, depth=plate + 0.3, **seat_kw).translate([x, y, zs]))
    # beads: at the centres of the lattice triangles and along the border between edge stones
    from scipy.spatial import Delaunay
    sites = []
    lean = bead_lean(d, bd)
    reach = d / 2 + bd / 2 - lean
    hx, hy = length / 2 - edge * 0.6, inner / 2 - edge * 0.6
    line = np.linalg.matrix_rank(pts - pts.mean(0), tol=1e-6) < 2  # one row, or one stone to a row: no triangles
    if line or pitch / math.sqrt(3) > reach:  # or large stones: the triangle centres are out of a bead's reach
        sites = [np.clip(q, [-hx, -hy], [hx, hy]) for q in _between(pts, pitch, d, bd, lean)]
    else:
        tri = Delaunay(pts)
        for t in tri.simplices:
            c = pts[t].mean(0)
            if np.max(np.linalg.norm(pts[t] - c, axis=1)) < pitch * 0.75:
                sites.append(c)
    sites = _close_round(pts, sites, reach, bd, (hx, hy))  # the edge stones' outer side
    zt = zs + girdle_z("round", d) + proportions("round", d)["girdle"]  # girdle top
    body = cq.Workplane("XY").box(length, width, plate).translate((0, 0, -plate / 2))
    body = body.edges("|Z").fillet(min(0.3, width / 4)).faces(">Z").edges().fillet(0.1)
    beads = [_bead(st, bd, zs + bead_top(d, zt - zs, bd), -plate / 2, _pave_bead_n(d)) for st in sites]
    if rim:  # half sunk in the plate, flush with its sides
        r = RIM_W / 2
        wire = m3d.Manifold.cylinder(length, r, r, K.segments(r), center=True).rotate([0, 90, 0])
        beads += [wire.translate([0, side * (width / 2 - r), 0]) for side in (-1, 1)]
    body = K.union([_tessellated(body), *beads])
    return Part(name, "setting", body, stones, cutters=cutters,
                meta={"kind": "pave", **other, "stone_d": d, "stones": len(stones), "beads": len(sites),
                      "pitch": round(pitch, 3), "bead_d": round(bd, 3)})


def _frame_on_band(theta: float, r: float, y: float) -> np.ndarray:
    """Frame on a band surface (ring frame: finger axis Y): origin at radius r and angle theta in the XZ plane
    (0 = +Z, the top; +theta toward +X), z = the outward radial normal, x = along the finger axis."""
    n = np.array([math.sin(theta), 0.0, math.cos(theta)])
    return seats.frame_at(n * r + np.array([0.0, y, 0.0]), n, (0.0, 1.0, 0.0))


def _tessellated(w: cq.Workplane) -> m3d.Manifold:
    return seats.cq_to_manifold(w, CHORD_MM, math.radians(ANGLE_DEG))


def pave_band(id_mm: float, thickness: float, width: float, arc_deg: float, stone_d: float, centre_deg: float = 0.0,
              *, karat: int, material: str = "diamond", name: str = "pave_band") -> Part:
    """Pavé on a band, built in the ring frame (finger axis Y, top +Z): the band segment (inner radius id/2,
    `thickness`, `width` along the finger, `arc_deg` of arc centred `centre_deg` from the top), melee hex-packed in
    (arc length, y) on its outer surface, each stone in its own seat on the RADIAL normal with a light hole through to
    the finger side, and beads (on stems) at the lattice's triangle centres and along the two edges. A designer's
    pavé shank or eternity band; arc_deg = 360 gives a full eternity. As pave_field, its faces grow with the stones:
    over about 500 mm² of 0.8 mm paving the metal passes DELIVER_FACES."""
    if not 0 < arc_deg <= 360:
        raise PlanGap(f"{name}: an arc of {arc_deg:g} deg is not part of one band")
    d, other = _melee(stone_d, name)
    r_in, r_out = id_mm / 2, id_mm / 2 + thickness
    pitch = seats.pave_pitch(d)
    bd = seats.pave_bead(d, karat)
    edge = bd * 0.6 + 0.1
    rows = max(1, int((width - 2 * edge - d) // (pitch * math.sqrt(3) / 2)) + 1)
    full = arc_deg >= 359.9
    arc_len = math.radians(arc_deg) * r_out
    _pave_room(name, "width", width, d, karat)
    _pave_room(name, f"an arc of {arc_deg:g} deg is", arc_len, d, karat)
    per = max(1, int(arc_len // pitch) if full else int((arc_len - 2 * edge - d) // pitch) + 1)
    if full:
        pitch_s = arc_len / per  # close the ring evenly
    else:
        pitch_s = pitch
    zs, seat_kw = pave_seat(d)  # rg154's cone 0.05 under the band surface
    sites = []  # (s, y) of stones
    for r in range(rows):
        y = (r - (rows - 1) / 2) * pitch * math.sqrt(3) / 2
        off = pitch_s / 2 if r % 2 else 0.0
        n = per if full else per - (1 if r % 2 else 0)
        for i in range(n):
            sites.append(((i - (n - 1) / 2) * pitch_s + (off if full else 0.0), y))
    sites = np.asarray(sites, float)
    # band segment: an annulus along Y, cut to the arc
    ann = (cq.Workplane("XZ").circle(r_out).circle(r_in).extrude(width / 2, both=True))
    if not full:
        half = math.radians(arc_deg) / 2
        c = math.radians(centre_deg)
        big = 3 * r_out
        pts = [(0.0, 0.0)] + [(big * math.sin(c + a), big * math.cos(c + a)) for a in np.linspace(-half, half, 9)]
        wedge = cq.Workplane("XZ").polyline(pts).close().extrude(width, both=True)
        ann = ann.intersect(wedge)
    body = ann
    stones, cutters = [], []
    zt = zs + girdle_z("round", d) + proportions("round", d)["girdle"]
    for s_, y in sites:
        th = math.radians(centre_deg) + s_ / r_out
        f = _frame_on_band(th, r_out, y)
        cutters.append(seats.place(seat_cutter("round", d, d, depth=thickness + 0.5, **seat_kw).translate([0, 0, zs]), f))
        p = stone("round", d, d, "pave", material, name, (0.0, 0.0), zs)
        R, t = f[:3, :3], f[:3, 3]
        stones.append(StonePlacement(p.shape, p.size_mm, tuple(R @ np.asarray(p.position) + t), tuple(R[:, 2]),
                                     "pave", None, material, name))
    # beads at the lattice triangle centres (in the unrolled (s, y) plane) and along the band edges
    from scipy.spatial import Delaunay
    beads = []
    if rows == 1:  # one row: a bead each side of every gap, at the edge rails
        o = _hold_offset(pitch_s / 2, d / 2, bd / 2, bead_lean(d, bd))
        n_g = len(sites) if full else len(sites) - 1
        for i in range(n_g):
            mid = (sites[i] + sites[(i + 1) % len(sites)]) / 2
            if full and i == len(sites) - 1:
                mid = np.array([sites[i][0] + pitch_s / 2, sites[i][1]])
            beads += [mid + [0, o], mid - [0, o]]
    elif pitch / math.sqrt(3) > d / 2 + bd / 2 - bead_lean(d, bd):
        S = np.r_[sites, sites + [arc_len, 0.0]] if full else sites
        beads = [q for q in _between(S, pitch, d, bd, bead_lean(d, bd))
                 if not full or -arc_len / 2 <= q[0] < arc_len / 2]
    elif len(sites) >= 3:
        S = sites.copy()
        if full:  # wrap: add the first column again past the end so the seam gets its beads
            S = np.r_[S, S + [arc_len, 0.0], S - [arc_len, 0.0]]
        tri = Delaunay(S)
        for t_ in tri.simplices:
            c_ = S[t_].mean(0)
            if np.max(np.linalg.norm(S[t_] - c_, axis=1)) < pitch * 0.75 and (full and -arc_len / 2 <= c_[0] < arc_len / 2
                                                                            or not full):
                beads.append(c_)
    hy = width / 2 - edge * 0.6
    reach = d / 2 + bd / 2 - bead_lean(d, bd)
    turn = [-arc_len, 0.0, arc_len] if full else [0.0]  # a full ring's seam sees the beads across it
    around = [b + [t, 0.0] for b in beads for t in turn]
    for q in _close_round(sites, around, reach, bd, within=(np.inf, hy),
                          most_deg=quality.STONE["hold_gap_deg"])[len(around):]:
        if all(np.linalg.norm(q - b) > bd / 2 for b in beads):
            beads.append(q)
    bead = _bead((0.0, 0.0), bd, zs + bead_top(d, zt - zs, bd), -thickness / 2, _pave_bead_n(d))
    # the band falls away under a bead set between stones: lift it by the sagitta to its nearest stone (3 mm: 0.11)
    along = [min(abs((s_ - t + arc_len / 2) % arc_len - arc_len / 2) if full else abs(s_ - t) for t, _ in sites)
             for s_, _ in beads]
    body = K.union([_tessellated(body), *(seats.place(bead, _frame_on_band(math.radians(centre_deg) + s_ / r_out,
                                                                           r_out + h * h / (2 * r_out), y))
                                          for (s_, y), h in zip(beads, along))])
    return Part(name, "setting", body, stones, cutters=cutters,
                meta={"kind": "pave_band", **other, "stone_d": d, "stones": len(stones), "beads": len(beads), "rows": rows,
                      "pitch_arc": round(pitch_s, 3), "bead_d": round(bd, 3), "id_mm": id_mm, "arc_deg": arc_deg})


# --- placement --------------------------------------------------------------------------------------------------

def place(part: Part, frame: np.ndarray) -> Part:
    """The part moved into the ring frame by a 4 × 4 frame (seats.frame_at: origin = the seat point, z = the table
    normal): its shape, cutters, retainers and stones."""
    from OCP.gp import gp_Trsf
    M = np.asarray(frame, float)
    trsf = gp_Trsf()
    trsf.SetValues(*[float(v) for v in M[:3].ravel()])
    loc = cq.Location(trsf)

    def mv(s):
        import manifold3d as m3d
        if isinstance(s, m3d.Manifold):  # a part unioned in manifold3d (cluster_head): the same 3 × 4 transform
            return s.transform(M[:3].tolist())
        return s.moved(loc) if hasattr(s, "moved") else s

    def mv_wp(w):
        return cq.Workplane("XY").add([mv(v) for v in w.vals()]) if isinstance(w, cq.Workplane) else mv(w)

    R, t = M[:3, :3], M[:3, 3]
    st = [StonePlacement(s.shape, s.size_mm, tuple(R @ np.asarray(s.position) + t), tuple(R @ np.asarray(s.direction)),
                         s.setting, None if s.x_axis is None else tuple(R @ np.asarray(s.x_axis)), s.material, s.part)
          for s in part.stones]
    return Part(part.name, part.role, mv_wp(part.shape), st, [mv_wp(c) for c in part.cutters],
                [mv_wp(r) for r in part.retainers], dict(part.meta, frame=M.tolist()))
