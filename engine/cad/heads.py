"""Heads and settings library (full-CAD track B, issue #289; analysis/FULL_CAD.md).

Parametric builders for every head a designer takes from a Matrix Gold / Rhino library, built as exact CadQuery
solids and returned as `cad.types.Part`s with their stones in real seats:

- `claw_head`     prongs / claws for every cut (round, oval, cushion, pear, marquise, emerald, princess, radiant,
                  asscher): round, flat-tab, V (pear and marquise points) and double claws; a basket of rails;
                  an optional lower gallery rail; `cathedral` arches to the shank.
- `bezel_head`    a full bezel following the cut, with the seat ledge and an open back.
- `halo_head`     a halo of melee around ANY outline (the centre cut offset), one or two rows, shared beads or
                  shared claws, on a halo plate under the centre's basket.
- `cluster_head`  packed stones of any cuts (W2's 10 ovals) held by SHARED claws where two girdles meet and single
                  claws on the outer edge, over one gallery plate.
- `pave_field`    hex-packed melee on a flat or cylindrical plate with real seats (cone + through-hole) and
                  four shared beads per stone.

Every stone sits in a real seat: a cutter of the stone's own girdle outline (grown by the setter's fit), the
pavilion cone, a light hole through the bottom, and a clear path above the crown. Gem proportions are the
renderer's and 3DM export's (export.CUTS: table / crown / girdle / pavilion as fractions of the width, Tolkowsky
round), so the seat matches the stone the customer sees.

Local frame of a head: the seat plane at z = 0 (where the pavilion meets the seat's cone rim), the table up (+z), a
fancy cut's length along x. `place(part, frame)` moves a part into the ring frame (cad.types.FRAME: finger axis Y,
head +Z). Units mm. Gauges come from seats.RULES / CONVENTIONS §3 and engine/karat.py (designer minimums are floors).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cadquery as cq
import numpy as np

import export
import seats
from cad.types import Part, StonePlacement

try:  # karat-scaled minimums (soft 21k/22k need thicker prongs and bezels)
    import karat as _karat
except ImportError:  # pragma: no cover
    _karat = None

# table, crown height, girdle thickness, pavilion depth (fractions of the width): export.CUTS itself, so the seat is
# cut for exactly the stone the renderer and the 3DM show (the published standard proportions, bar B5)
CUTS = {k: export.CUTS[k] for k in ("round", "oval", "pear", "marquise", "cushion", "princess", "emerald",
                                     "radiant", "asscher")}
SHAPES = tuple(CUTS)
SQUARE_CORNER = {"princess": 0.02, "radiant": 0.10, "emerald": 0.15, "asscher": 0.20}  # seats.CORNER_CUT

HEAD_RULES = {
    "fit": 0.03,              # seat = girdle + 0.03 all round (stone_policy cip_fit; setters cut 0.02–0.05)
    "clear_above": 1.5,       # the seat cutter keeps this much room above the girdle (no metal over the crown)
    "hole_ratio": 0.45,       # light hole Ø / width (CONVENTIONS §3: 0.3–0.5)
    "tip_over_crown": 0.25,   # a claw tip leans this far in over the girdle (set position, CONVENTIONS §3)
    "tip_above_girdle": 0.35,  # claw tip centre above the girdle top
    "basket_depth": 0.9,      # basket bottom below the culet's seat plane, as × pavilion depth
    "rail_d": 0.55,           # basket / gallery rail Ø (≥ the 0.53 prong floor)
    "rail_gap": 0.25,         # gap between the girdle and the upper rail
    "bezel_wall": 0.55,       # bezel wall at the girdle (CONVENTIONS: 0.5–0.6; karat floor)
    "bezel_lip": 0.25,        # bezel wall above the girdle (burnished over the crown)
    "bezel_ledge": 0.3,       # seat ledge width under the girdle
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

def dims(shape: str, L: float, W: float) -> tuple[float, float]:
    if shape not in CUTS:
        raise ValueError(f"unknown cut {shape!r}; known: {SHAPES}")
    return (W, W) if shape in ("round", "asscher") else (float(L), float(W))


def outline_points(shape: str, L: float, W: float, n: int = 96) -> np.ndarray:
    """Girdle outline (n, 2), counter-clockwise, centred, length along x (seats.stone_outline)."""
    L, W = dims(shape, L, W)
    return seats.stone_outline(shape, L, W, n)


def outline_wire(shape: str, L: float, W: float, z: float = 0.0, grow: float = 0.0) -> cq.Wire:
    """The girdle outline as an EXACT closed wire at height z: circle, ellipse, two arcs (marquise), an arc and two
    splines (pear), straight sides with chamfered corners (step cuts), a periodic spline (cushion); grown by
    `grow` (offset2D, round corners) when given."""
    L, W = dims(shape, L, W)
    a, b = L / 2, W / 2
    wp = cq.Workplane("XY")
    if shape == "round":
        w = wp.circle(b).val()
    elif shape == "oval":
        w = wp.ellipse(a, b).val()
    elif shape == "marquise":
        w = wp.moveTo(-a, 0).threePointArc((0, -b), (a, 0)).threePointArc((0, b), (-a, 0)).close().val()
    elif shape == "pear":
        x0 = -a + b
        tip = np.array([a - x0, 2 * b])
        tip = tuple(tip / np.linalg.norm(tip))
        xs = np.linspace(x0, a, 7)[1:-1]
        u = (xs - x0) / (a - x0)
        lo = [(float(x), float(-b * (1 - t * t))) for x, t in zip(xs, u)]
        w = (wp.moveTo(x0, b).threePointArc((-a, 0), (x0, -b))
             .spline(lo + [(a, 0.0)], tangents=[(1, 0), tip], includeCurrent=True)
             .spline([(x, -y) for x, y in lo[::-1]] + [(x0, b)], tangents=[(-tip[0], tip[1]), (-1, 0)],
                     includeCurrent=True)
             .close().val())
    elif shape == "cushion":
        p = seats.stone_outline("cushion", L, W, 40)
        w = cq.Workplane("XY").spline([tuple(q) for q in p], periodic=True).close().val()
    else:  # princess, radiant, emerald, asscher: straight sides, chamfered corners
        k = SQUARE_CORNER[shape] * W
        pts = [(a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k), (-a + k, -b), (a - k, -b)]
        if k <= 1e-9:
            pts = pts[::2]
        w = wp.polyline(pts).close().val()
    if not isinstance(w, cq.Wire):
        w = cq.Wire.assembleEdges([w]) if isinstance(w, cq.Edge) else w
    if grow:  # offset in the XY plane, then lift: OCC's offset of a lifted circle lands at 2z
        w = w.offset2D(grow, "arc")[0]
    return w.translate(cq.Vector(0, 0, z)) if z else w


def _scaled(w: cq.Wire, s: float, z: float) -> cq.Wire:
    return w.scale(s).translate(cq.Vector(0, 0, z - w.Center().z * s))


def perimeter(shape: str, L: float, W: float, grow: float = 0.0) -> float:
    return outline_wire(shape, L, W, grow=grow).Length()


def points_along(shape: str, L: float, W: float, grow: float, spacing: float, n: int | None = None,
                 start: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Evenly spaced points (and outward normals, xy) on the outline grown by `grow`: n points, or as many as fit at
    `spacing` (arc length). start: fraction of the length where the first point sits."""
    w = outline_wire(shape, L, W, grow=grow)
    length = w.Length()
    n = n or max(3, int(length // spacing))
    pts, nrm = [], []
    for i in range(n):
        t = (start + i / n) % 1.0
        p = w.positionAt(t)
        tg = w.tangentAt(t)
        pts.append((p.x, p.y))
        nrm.append((tg.y, -tg.x))  # outward for a counter-clockwise wire
    nrm = np.asarray(nrm)
    pts = np.asarray(pts)
    c = pts.mean(0)
    flip = np.sum((pts - c) * nrm, axis=1) < 0
    nrm[flip] *= -1
    return pts, nrm / np.linalg.norm(nrm, axis=1, keepdims=True)


# --- gems and seats ---------------------------------------------------------------------------------------------

def proportions(shape: str, W: float) -> dict:
    t, c, g, p = CUTS[shape]
    return {"table": t, "crown": c * W, "girdle": g * W, "pavilion": p * W}


def girdle_z(shape: str, W: float) -> float:
    """Girdle bottom above the seat plane: the pavilion rests on the cone rim at 0.74 of the outline."""
    return (1 - seats.RULES["cone_rim_ratio"]) * proportions(shape, W)["pavilion"]


def gem_solid(shape: str, L: float, W: float, grow: float = 0.0, pav_grow: float | None = None) -> cq.Workplane:
    """The stone (girdle bottom at z = 0): pavilion lofted to a culet, girdle band, crown lofted to the table.
    grow: every face offset outward (a seat's clearance); pav_grow: the pavilion's own (default grow)."""
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    pg = grow if pav_grow is None else pav_grow
    gw = outline_wire(shape, L, W, 0.0, grow)
    gt = outline_wire(shape, L, W, pr["girdle"], grow)
    culet = _scaled(outline_wire(shape, L, W), 0.02, -pr["pavilion"] - pg)
    table = _scaled(outline_wire(shape, L, W), pr["table"], pr["girdle"] + pr["crown"] + grow)
    pav = cq.Solid.makeLoft([culet, outline_wire(shape, L, W, 0.0, pg) if pg != grow else gw], True)
    band = cq.Solid.extrudeLinear(cq.Face.makeFromWires(gw), cq.Vector(0, 0, pr["girdle"]))
    crown = cq.Solid.makeLoft([gt, table], True)
    return cq.Workplane("XY").add(pav).union(cq.Workplane("XY").add(band)).union(cq.Workplane("XY").add(crown))


def seat_cutter(shape: str, L: float, W: float, depth: float, fit: float = HEAD_RULES["fit"],
                hole_ratio: float | None = HEAD_RULES["hole_ratio"], clear_above: float | None = None,
                bur: tuple | None = None) -> cq.Workplane:
    """The seat of one stone in its local frame (seat plane z = 0): the stone itself, its girdle and crown grown by
    `fit` (claws, beads and bezel walls are modelled in their SET position, so the seat is the stone's negative: their
    tips keep hugging the crown) and its pavilion not grown (it bears on the cone, as a setter cuts it: the rim is the
    stone's 0.74 × D, rg180's cups 0.729), plus a light hole (hole_ratio × the outline) from the seat plane down
    `depth`. clear_above: an extra drop-in column above the girdle (for a seat cut into a plate). bur: (z_rim,
    rim_ratio, cone_depth) a round bur cone from rim_ratio × D at z_rim down cone_depth to the hole (rg154's pavé
    seats are cut steeper than the pavilion)."""
    L, W = dims(shape, L, W)
    zg = girdle_z(shape, W)
    out = gem_solid(shape, L, W, grow=fit, pav_grow=0.0).translate((0, 0, zg))
    if bur is not None:
        z_rim, rim_ratio, cdepth = bur
        r0, r1 = rim_ratio * W / 2, (hole_ratio or 0.3) * W / 2
        cone = cq.Solid.makeCone(r1, r0, cdepth, cq.Vector(0, 0, z_rim - cdepth))
        out = out.union(cq.Workplane("XY").add(cone))
    if clear_above:
        top = outline_wire(shape, L, W, zg + proportions(shape, W)["girdle"], fit)
        out = out.union(cq.Workplane("XY").add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(top),
                                                                      cq.Vector(0, 0, clear_above))))
    if hole_ratio:
        hole = _scaled(outline_wire(shape, L, W), hole_ratio, 0.05)
        out = out.union(cq.Workplane("XY").add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(hole),
                                                                      cq.Vector(0, 0, -depth - 0.05))))
    return out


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

SMALL_STONE = 3.0  # mm: below it a retainer is gauged above the seat (CONVENTIONS §3, measured on 1.5–1.75 cups)


def retainer_top(W: float, zt: float, d: float, rule: float) -> float:
    """Height of a claw's or bead's top over the seat plane. A small stone's retainer (< 3 mm) stands `rule` over
    the seat (CONVENTIONS §3 prong height 0.6–1.0: seats.RULES prong_height 0.8, bead_height 0.75), and at least its
    own radius + 0.1 over the girdle top `zt`, so it closes over the girdle; a larger stone's claw climbs the pavilion
    first and tops out tip_above_girdle + its radius over the girdle top (0.6–1.0 above it)."""
    if W < SMALL_STONE:
        lo, hi = seats.RULES["prong_height_range"]
        return min(hi, max(rule, zt + 0.1 + d / 2, lo))
    return zt + HEAD_RULES["tip_above_girdle"] + d / 2


def prong_d(W: float, karat: int = 18) -> float:
    """Claw Ø for a stone of width W (seats.prong_diameter, CONVENTIONS §3), never below the karat's floor."""
    d = seats.prong_diameter(W)
    if _karat is not None:
        try:
            d = max(d, float(_karat.part_minimum("prong", karat)))
        except Exception:  # noqa: BLE001  (an unknown karat keeps the designer value)
            pass
    return d


@dataclass
class Claw:
    xy: tuple          # where the claw meets the girdle (outline point)
    normal: tuple      # outward direction at that point
    kind: str = "round"  # round | tab (flat, emerald corners) | v (pear/marquise points) | double


def claw_layout(shape: str, L: float, W: float, n: int | None = None, double: bool = False) -> list[Claw]:
    """Where the claws hold each cut (CONVENTIONS §3 and the trade's standard heads):
    round 4 (or 6), oval 4 on the diagonals (or 6), cushion 4 on the corners, pear 5 (a V on the point and four on the
    round end), marquise 6 (two Vs on the points and two pairs on the sides) or 4 (the two Vs and one each side),
    emerald / radiant / asscher / princess 4 corner tabs (V on a princess). double=True doubles every claw except
    the Vs (eight-claw double heads)."""
    L, W = dims(shape, L, W)
    a, b = L / 2, W / 2
    out: list[Claw] = []

    def on_outline(angle_deg):
        # ray from the centre at the angle → the outline point and its outward normal
        p = outline_points(shape, L, W, 360)
        ang = np.degrees(np.arctan2(p[:, 1], p[:, 0]))
        i = int(np.argmin(np.abs((ang - angle_deg + 180) % 360 - 180)))
        q, q0, q1 = p[i], p[i - 1], p[(i + 1) % len(p)]
        t = q1 - q0
        nrm = np.array([t[1], -t[0]])
        nrm = nrm if nrm @ q >= 0 else -nrm
        return tuple(q), tuple(nrm / np.linalg.norm(nrm))

    if shape == "round":
        k = n or 4
        angs = [45 + 360 * i / k for i in range(k)] if k == 4 else [90 + 360 * i / k for i in range(k)]
        out = [Claw(*on_outline(t)) for t in angs]
    elif shape == "oval":
        k = n or 4
        if k == 4:
            ang = math.degrees(math.atan2(b, a))
            angs = [ang, 180 - ang, 180 + ang, -ang]
        else:
            angs = [0, 60, 120, 180, 240, 300]
        out = [Claw(*on_outline(t)) for t in angs]
    elif shape == "cushion":
        ang = math.degrees(math.atan2(b, a))
        out = [Claw(*on_outline(t)) for t in (ang, 180 - ang, 180 + ang, -ang)]
    elif shape == "pear":
        out = [Claw((a, 0.0), (1.0, 0.0), "v")]
        out += [Claw(*on_outline(t)) for t in (100, 160, 200, 260)]
    elif shape == "marquise":
        out = [Claw((a, 0.0), (1.0, 0.0), "v"), Claw((-a, 0.0), (-1.0, 0.0), "v")]
        if (n or 6) >= 6:
            out += [Claw(*on_outline(t)) for t in (60, 120, 240, 300)]
        else:
            out += [Claw(*on_outline(t)) for t in (90, 270)]
    else:  # step and princess cuts: the corners
        kind = "v" if shape == "princess" else "tab"
        k = SQUARE_CORNER[shape] * W
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            c = (sx * (a - k / 2), sy * (b - k / 2))
            nrm = np.array([sx, sy], float) / math.sqrt(2)
            out.append(Claw(c, tuple(nrm), kind))
    if double:
        split = []
        for c in out:
            if c.kind == "v":
                split.append(c)
                continue
            q = np.asarray(c.xy)
            t = np.array([-c.normal[1], c.normal[0]]) * 0.32 * prong_d(W)
            split += [Claw(tuple(q + t), c.normal, "round"), Claw(tuple(q - t), c.normal, "round")]
        out = split
    return out


def _claw_solid(base, girdle_pt, tip, d_base: float, d_tip: float, kind: str, normal):
    """One claw: a tapered tube from `base` up the post to the girdle contact, then bending in over the crown along a
    circular arc tangent to the post, to the tip (a domed bead for round claws, a flattened tab for step cuts, a
    pointed V for pear / marquise points). The tube is the hull of consecutive spheres along that path, so it has no
    knuckle where a post and a bend meet (its sphere read as a second population of caps beside the tips, failing
    the house bar's size CV, track B B6) and only the tip's dome is a cap. Fused in manifold3d: OCC's unions of the
    lofts, the bead and the tip lost part of one claw of four (H6's princess: 4.71 mm3 against 4.88)."""
    import manifold3d as m3d
    from cad.types import ANGLE_DEG, CHORD_MM
    base, mid, tip = (np.asarray(v, float) for v in (base, girdle_pt, tip))
    strict = kind != "tab"  # see _segments
    tm = lambda w: seats.cq_to_manifold(w, CHORD_MM, math.radians(ANGLE_DEG))  # noqa: E731
    pts, _tans = _claw_path(base, mid, tip)
    arc = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    radii = d_base / 2 + (d_tip / 2 - d_base / 2) * arc / arc[-1]
    balls = [m3d.Manifold.sphere(float(r_), _segments(r_, strict)).translate(p_.tolist()) for p_, r_ in zip(pts, radii)]
    # the foot is cut flat across the post (a disc, not a sphere): a post meets the shank or the gallery square, and
    # a domed foot read as a second, larger population of caps under the basket (radiant 3 mm: size CV 0.36, B6)
    t1 = (pts[1] - pts[0]) / np.linalg.norm(pts[1] - pts[0])
    u = np.cross(t1, [1.0, 0, 0] if abs(t1[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(t1, u)
    a = np.linspace(0, 2 * math.pi, _segments(radii[0], strict), endpoint=False)[:, None]
    ring = pts[0] + radii[0] * (np.cos(a) * u + np.sin(a) * w)
    balls[0] = m3d.Manifold.hull_points(np.vstack([ring, ring + 0.01 * t1]).tolist())
    pieces = [m3d.Manifold.batch_hull([balls[i], balls[i + 1]]) for i in range(len(balls) - 1)]
    if kind == "tab":  # a flattened dome over the step cut's corner: the same 1.6 d footprint and 0.35 d rise as the
        # filleted box it replaces, whose eight rounded corners read as small caps beside a halo's beads (B6 size CV)
        pieces.append(m3d.Manifold.sphere(1.0, _segments(0.8 * d_tip, strict)).scale([0.8 * d_tip, 0.8 * d_tip, 0.35 * d_tip])
                      .translate(tip.tolist()))
    elif kind == "v":
        n = np.r_[np.asarray(normal, float), 0.0]
        side = np.cross(n, [0, 0, 1.0])
        w = d_tip * 0.9
        pts = [tip - n * 0.15 + side * w, tip + n * 0.45 * d_tip, tip - n * 0.15 - side * w]
        v = (cq.Workplane("XY").polyline([tuple(p[:2]) for p in pts]).close()
             .extrude(d_tip * 0.7).translate((0, 0, tip[2] - d_tip * 0.35)))
        pieces.append(tm(v.edges("|Z").fillet(min(0.08, d_tip * 0.15))))
    return m3d.Manifold.batch_boolean(pieces, m3d.OpType.Add)


def _segments(r: float, strict: bool = True) -> int:
    """Circle segments of a claw sphere of radius r: within cad.types.CHORD_MM of the surface and turning at most
    ANGLE_DEG between facets (the gate's printer bar), narrow facets included. 24 segments on a Ø1.08 claw left
    0.14 mm facets turning 15 deg (graded). strict=False lets facets narrower than 0.095 mm turn more, for a step cut's
    tab claws: at 5 deg the smoother notch beside each seat read as a second cap population on 9 mm emerald and
    asscher cuts (track B, B6 size CV)."""
    from cad.types import ANGLE_DEG, CHORD_MM
    by_chord = math.ceil(math.pi / math.acos(max(-1.0, 1 - CHORD_MM / max(r, 1e-3))))
    if not strict:
        return int(min(256, max(24, by_chord, min(math.ceil(360.0 / ANGLE_DEG), math.ceil(2 * math.pi * r / 0.095)))))
    return int(min(256, max(24, by_chord, math.ceil(360.0 / ANGLE_DEG))))


def _claw_path(base, mid, tip, n_post: int = 3, n_arc: int = 5):
    """Points and unit tangents of a claw's centre line: straight from the basket foot to the girdle contact, then
    a circular arc leaving the post tangentially and ending at the tip (in the plane of the post and the tip)."""
    t1 = (mid - base) / np.linalg.norm(mid - base)
    v = tip - mid
    c = float(np.linalg.norm(v))
    pts = [base + (mid - base) * k / n_post for k in range(n_post)]
    tans = [t1] * n_post
    perp = v - (v @ t1) * t1
    if np.linalg.norm(perp) < 1e-6 * c:  # the tip straight ahead: a straight claw
        pts += [mid + v * k / n_arc for k in range(n_arc + 1)]
        tans += [t1] * (n_arc + 1)
        return np.asarray(pts), np.asarray(tans)
    nrm = perp / np.linalg.norm(perp)
    phi = math.atan2(float(np.linalg.norm(perp)), float(v @ t1))  # half the arc's angle
    r = c / (2 * math.sin(phi))
    centre = mid + r * nrm
    for k in range(n_arc + 1):
        a = 2 * phi * k / n_arc
        pts.append(centre + r * (-nrm * math.cos(a) + t1 * math.sin(a)))
        tans.append(nrm * math.sin(a) + t1 * math.cos(a))
    pts[-1] = tip
    return np.asarray(pts), np.asarray(tans)


FOOT_SCALE = 0.78  # the basket narrows to 0.78 × the girdle outline at its foot (under the pavilion)


def _post(q, n, pd, base_z, z_mid):
    """Where a claw post is at height z: the girdle point q (outward normal n) scaled toward the foot."""
    def at(z):
        t = (z - base_z) / (z_mid - base_z)
        s = FOOT_SCALE + (1 - FOOT_SCALE) * t
        o = 0.2 * pd + (pd / 2 - seats.RULES["prong_girdle_overlap"] * pd - 0.2 * pd) * t
        return s, o, np.r_[q * s + n * o, z]
    return at


def claws(shape: str, L: float, W: float, layout: list[Claw], base_z: float, karat: int = 18,
          tip_style: str | None = None) -> cq.Workplane:
    """The claws of a head from the basket foot (base_z) to their tips over the crown."""
    L, W = dims(shape, L, W)
    pd = prong_d(W, karat)
    zg = girdle_z(shape, W)
    pr = proportions(shape, W)
    zt = zg + pr["girdle"]  # girdle top
    z_mid = zg + pr["girdle"] / 2
    out = []
    for c in layout:
        q, n = np.asarray(c.xy, float), np.asarray(c.normal, float)
        at = _post(q, n, pd, base_z, z_mid)
        base, mid = at(base_z)[2], at(z_mid)[2]
        tip = np.r_[q - n * HEAD_RULES["tip_over_crown"] + n * pd / 2 * 0.5, zt + HEAD_RULES["tip_above_girdle"]]
        out.append(_claw_solid(base, mid, tip, pd, pd * seats.RULES["prong_taper_ratio"], tip_style or c.kind, n))
    import manifold3d as m3d
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)  # every claw whole (an OCC union lost one's tip)


def _rail(shape: str, L: float, W: float, z: float, scale: float, offset: float, d: float) -> cq.Workplane:
    """A rail d wide and d tall centred at height z on the girdle outline scaled by `scale` and offset by
    `offset` (exactly where the claw posts are at that height, so the rail runs through them): the band between
    that path offset by ± d/2, edges rounded. (A sweep breaks on a pear's or a marquise's point; the band follows
    every cut.)"""
    z0 = z - d / 2
    lift = cq.Vector(0, 0, z0)  # offset in the XY plane, then lift (a lifted circle offsets to 2z)
    path = _scaled(outline_wire(shape, L, W), scale, 0.0)
    outer = path.offset2D(offset + d / 2, "arc")[0].translate(lift)
    inner = (path.offset2D(offset - d / 2, "arc")[0].translate(lift) if offset - d / 2 > -0.4 * W * scale
             else None)
    band = cq.Workplane("XY").add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(outer), cq.Vector(0, 0, d)))
    if inner is not None:
        band = band.cut(cq.Workplane("XY").add(cq.Solid.extrudeLinear(
            cq.Face.makeFromWires(inner.translate(cq.Vector(0, 0, -0.01))), cq.Vector(0, 0, d + 0.02))))
    for r in (0.45 * d, 0.3 * d, 0.15 * d):
        try:
            return band.edges("not |Z").fillet(r)
        except Exception:  # noqa: BLE001  (a tight corner: a smaller round)
            continue
    return band


def _bead(xy, bd: float, top_z: float, foot_z: float) -> cq.Workplane:
    """A bead with its stem: a sphere of Ø bd whose top is at top_z, on a stem (0.8 bd) down to foot_z in the plate
    (seats.bead_pin: the bead is cast on a post, never floating). The seat cutters of its stones notch it where it
    leans over their girdles, as a designer's boolean does."""
    zc = top_z - bd / 2
    stem = cq.Workplane("XY").circle(0.4 * bd).extrude(zc - foot_z).translate((xy[0], xy[1], foot_z))
    return stem.union(cq.Workplane("XY").sphere(bd / 2).translate((xy[0], xy[1], zc)))


def _hold_offset(h: float, r_stone: float, r_bead: float, overlap: float) -> float:
    """Offset across the line of two stones (half-distance h) that puts a bead over both girdles by `overlap`."""
    target = r_stone + r_bead - overlap
    return math.sqrt(max(target * target - h * h, 0.0))


# --- heads ------------------------------------------------------------------------------------------------------

def _placements(shape, L, W, setting, material, name, xy=(0.0, 0.0), z=0.0, angle=0.0):
    return [stone(shape, L, W, setting, material, name, xy, z, angle)]


def _union(a, b):
    """a ∪ b; OCC's face-merging clean() sometimes throws on a rail meeting a claw ("Courbes non jointives", W3's
    cushion): the same union without the clean, which the mesh union downstream does not need."""
    try:
        return a.union(b)
    except Exception:
        return a.union(b, clean=False)


def claw_head(shape: str, L: float, W: float, n_claws: int | None = None, double: bool = False,
              basket: str = "rails", rails: int = 1, gallery_rail: bool = True, karat: int = 18,
              tip_style: str | None = None, material: str = "diamond", name: str = "head") -> Part:
    """A claw (prong) head for any cut: the claws, a basket of `rails` rails under the girdle (basket='rails'), an
    optional gallery rail at the basket's foot, and the seat (cutter) of the stone. The stone sits on the seat
    plane z = 0; the basket foot is at z = -basket_depth × pavilion. tip_style overrides the claw tips (round, tab)."""
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    pd = prong_d(W, karat)
    base_z = -HEAD_RULES["basket_depth"] * pr["pavilion"]
    layout = claw_layout(shape, L, W, n_claws, double)
    metal = claws(shape, L, W, layout, base_z, karat, tip_style)
    rail_d = max(HEAD_RULES["rail_d"], seats.RULES["prong_min_d"])
    zg = girdle_z(shape, W)
    z_mid = zg + pr["girdle"] / 2
    at = _post(np.zeros(2), np.zeros(2), pd, base_z, z_mid)
    import manifold3d as m3d
    pieces = [metal]
    if basket == "rails":
        for i in range(rails):
            z = zg - HEAD_RULES["rail_gap"] - rail_d / 2 - i * (rail_d + 0.45)
            if z - rail_d / 2 <= base_z + rail_d + 0.2:
                break
            s_, o_, _ = at(z)
            pieces.append(_rail(shape, L, W, z, s_, o_, rail_d))
    if gallery_rail:
        s_, o_, _ = at(base_z + rail_d / 2)
        pieces.append(_rail(shape, L, W, base_z + rail_d / 2, s_, o_, rail_d))
    # the rails meet the claws in manifold3d: OCC's union of a rail into the claws does not always close (W3's
    # cushion, depending on what the process built before), the mesh union always does
    from cad.types import ANGLE_DEG, CHORD_MM
    metal = m3d.Manifold.batch_boolean([x if isinstance(x, m3d.Manifold) else
                                        seats.cq_to_manifold(x, CHORD_MM, math.radians(ANGLE_DEG)) for x in pieces],
                                       m3d.OpType.Add) if len(pieces) > 1 else pieces[0]
    # the light hole opens through the basket foot and stops 0.3 under it: 2 mm under it, it cut a slot right across
    # a 2.2 mm shank top wherever the head stood (the band held only by the posts; plan.py re-adds its posts after
    # the cuts for the same reason). The stone's own pavilion in the cutter still clears a culet below the foot.
    cut = seat_cutter(shape, L, W, depth=abs(base_z) + 0.3)
    return Part(name, "head", metal, _placements(shape, L, W, "claw" if shape != "round" else "prong", material, name),
                cutters=[cut], meta={"kind": "claw", "shape": shape, "size": (L, W), "claws": len(layout),
                                     "prong_d": round(pd, 3), "basket_z": round(base_z, 3)})


HALO_EDGE_MM = 0.12  # a halo plate's top edges: the intent's surface.edge_radius when it gives one
def bezel_wall(karat: int = 18, wall: float | None = None) -> float:
    """A bezel's wall at the girdle: `wall` or the head rules', never under the karat floor."""
    wall = wall or HEAD_RULES["bezel_wall"]
    if _karat is not None:
        try:
            wall = max(wall, float(_karat.part_minimum("bezel_wall", karat)))
        except Exception:  # noqa: BLE001
            pass
    return wall


BEZEL_RIM_STEP = 0.1  # a bezel's open back stays this far inside its seat cone's rim: a flat step under the bearing


def bezel_head(shape: str, L: float, W: float, wall: float | None = None, height: float | None = None,
               karat: int = 18, material: str = "diamond", name: str = "bezel") -> Part:
    """A full bezel: a wall of `wall` mm around the girdle (karat floor), rising `bezel_lip` above the girdle top
    (burnished over the crown), down to the seat ledge and an open back; the seat cutter shapes the bearing."""
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    wall = bezel_wall(karat, wall)
    zg = girdle_z(shape, W)
    top = zg + pr["girdle"] + HEAD_RULES["bezel_lip"]
    height = height or (top + 0.6 * pr["pavilion"])
    bottom = top - height
    outer = outline_wire(shape, L, W, bottom, HEAD_RULES["fit"] + wall)
    body = cq.Solid.extrudeLinear(cq.Face.makeFromWires(outer), cq.Vector(0, 0, height))
    # the open back to z = 0, inside the seat cone's rim (cone_rim_ratio x the outline, less BEZEL_RIM_STEP): cut at the
    # ledge (outline - 0.3) it ran under the rim and left a 41 deg knife-edge ring of metal round the bearing (H1:
    # castability 'wire' patches of 0.04-0.08 mm at r 3.0 on an 8.1 mm round, a gauges FAIL at some sample seeds)
    inner = _scaled(outline_wire(shape, L, W), seats.RULES["cone_rim_ratio"] - 2 * BEZEL_RIM_STEP / W, bottom - 0.1)
    back = cq.Solid.extrudeLinear(cq.Face.makeFromWires(inner), cq.Vector(0, 0, -bottom + 0.1))
    metal = cq.Workplane("XY").add(body).cut(cq.Workplane("XY").add(back))
    metal = metal.faces(">Z").edges().fillet(min(0.12, wall * 0.25))
    cut = seat_cutter(shape, L, W, depth=height + 1.0, hole_ratio=None, clear_above=HEAD_RULES["bezel_lip"] + 1.0)
    return Part(name, "setting", metal, _placements(shape, L, W, "bezel", material, name), cutters=[cut],
                meta={"kind": "bezel", "shape": shape, "size": (L, W), "wall": round(wall, 3),
                      "height": round(height, 3)})


def halo_head(shape: str, L: float, W: float, melee_d: float | None = None, rows: int = 1,
              retention: str = "beads", karat: int = 18, material: str = "diamond", name: str = "halo",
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
    melee_d = float(seats.snap_stone(melee_d or max(0.9, min(1.5, 0.18 * W))))
    gap, mg = gap or HEAD_RULES["halo_gap"], HEAD_RULES["melee_gap"]
    plate = HEAD_RULES["halo_plate"]
    zg_c = girdle_z(shape, W)
    pr_m = proportions("round", melee_d)
    # melee seat plane: the melee girdles just under the centre's
    z_m = zg_c - girdle_z("round", melee_d) - HEAD_RULES["halo_melee_drop"]
    stones, cutters, beads = [], [], []
    bd = seats.bead_diameter(melee_d)
    grow_in = gap - 0.1
    zt_m = z_m + girdle_z("round", melee_d) + pr_m["girdle"]  # melee girdle top
    top_b = retainer_top(melee_d, zt_m - z_m, bd, seats.RULES["bead_height"])  # bead top over the melee seat
    for r in range(rows):
        g = gap + melee_d / 2 + r * (melee_d + mg)
        n_fit = max(3, int(outline_wire(shape, L, W, grow=g).Length() // (melee_d + mg)))
        pts, nrm = points_along(shape, L, W, g, melee_d + mg, n=min(count, n_fit) if count and r == 0 else None)
        for (x, y) in pts:
            stones.append(stone("round", melee_d, melee_d, "halo", material, name, (x, y), z_m))
            cutters.append(seat_cutter("round", melee_d, melee_d, depth=plate + 0.5,
                                       hole_ratio=HEAD_RULES["cup_hole_ratio"]).translate((x, y, z_m)))
        n = len(pts)
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            mid = (p + q) / 2
            nm = (nrm[i] + nrm[(i + 1) % n])
            nm = nm / np.linalg.norm(nm)
            h = np.linalg.norm(q - p) / 2
            reach = melee_d / 2 + bd / 2 - seats.RULES["halo_bead_overlap"] * bd
            if retention == "beads" and h <= reach:  # one bead on the inner and one on the outer edge of every gap
                off = _hold_offset(h, melee_d / 2, bd / 2, seats.RULES["halo_bead_overlap"] * bd)
                for sgn in (1, -1):
                    c = mid + sgn * nm * off
                    beads.append(_bead(c, bd, z_m + top_b, z_m - plate / 2))
            elif retention == "beads":  # melee spread wider than a bead spans (H1's 18 where 26 fit): a shared bead
                # stood off both girdles, holding neither; each stone gets its own pair, 45 deg off the gap's line
                t = (q - p) / (2 * h)
                for c0, tt in ((p, t), (q, -t)):
                    for sgn in (1, -1):
                        c = c0 + reach * math.sqrt(0.5) * (tt + sgn * nm)
                        beads.append(_bead(c, bd, z_m + top_b, z_m - plate / 2))
            else:  # a shared claw in every gap, leaning over both girdles
                cd = max(seats.RULES["prong_min_d"], 0.4 * melee_d)
                beads.append(_bead(mid, cd, z_m + retainer_top(melee_d, zt_m - z_m, cd, seats.RULES["prong_height"]),
                                   z_m - plate / 2))
        grow_out = g + melee_d / 2 + 0.3
    outer = outline_wire(shape, L, W, z_m - plate, grow_out)
    inner = outline_wire(shape, L, W, z_m - plate - 0.1, grow_in)
    ring = (cq.Workplane("XY").add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(outer), cq.Vector(0, 0, plate)))
            .cut(cq.Workplane("XY").add(cq.Solid.extrudeLinear(cq.Face.makeFromWires(inner),
                                                             cq.Vector(0, 0, plate + 0.2)))))
    ring = ring.faces(">Z").edges().fillet(min(HALO_EDGE_MM if edge is None else edge, 0.4 * plate))
    for bdz in beads:
        ring = ring.union(bdz)
    return Part(name, "setting", ring, stones, cutters=cutters,
                meta={"kind": "halo", "outline": shape, "melee_d": melee_d, "stones": len(stones), "rows": rows,
                      "retention": retention, "seat_z": round(z_m, 3)})


def cluster_head(stones_spec: list[dict], karat: int = 18, material: str = "diamond", name: str = "cluster",
                 share_gap: float = 0.45) -> Part:
    """Packed stones of any cuts held by SHARED claws: one claw where two girdles come within `share_gap` (it holds
    both), single claws on the outer edge where a stone has no neighbour, and one gallery plate under all seats.
    stones_spec: [{shape, L, W, x, y, angle}] in the head's frame (seat planes at z = 0)."""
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
                       .rotate((0, 0, 0), (0, 0, 1), s.get("angle", 0.0))
                       .translate((s["x"], s["y"], 0)))
    Wmin = min(o[2] for o in outlines)
    pd = prong_d(Wmin, karat)
    zt = max(girdle_z(o[0], o[2]) + proportions(o[0], o[2])["girdle"] for o in outlines)
    centre = np.mean([o[3].mean(0) for o in outlines], axis=0)
    claw_pts = []
    # shared claws: the closest pair of points between two outlines, when the girdles nearly touch
    for i in range(len(outlines)):
        for j in range(i + 1, len(outlines)):
            P, Q = outlines[i][3], outlines[j][3]
            d = np.linalg.norm(P[:, None] - Q[None], axis=2)
            k = np.unravel_index(np.argmin(d), d.shape)
            if d[k] <= share_gap:
                claw_pts.append(((P[k[0]] + Q[k[1]]) / 2, 2))
    # outer claws: on each stone's outward side, where no shared claw is near
    for sh, L, W, p in outlines:
        c = p.mean(0)
        out_dir = c - centre
        out_dir = out_dir / (np.linalg.norm(out_dir) + 1e-9) if np.linalg.norm(out_dir) > 1e-6 else np.array([1.0, 0])
        for ang in (-50, 50) if len(outlines) > 1 else (45, 135, 225, 315):
            a = math.radians(ang)
            v = np.array([out_dir[0] * math.cos(a) - out_dir[1] * math.sin(a),
                          out_dir[0] * math.sin(a) + out_dir[1] * math.cos(a)])
            q = p[np.argmax((p - c) @ v)]
            if all(np.linalg.norm(q - cp) > 1.2 * pd for cp, _ in claw_pts):
                claw_pts.append((q, 1))
    import manifold3d as m3d
    cs = m3d.CrossSection.batch_hull([m3d.CrossSection([o[3].tolist()]) for o in outlines]).offset(
        -0.1, m3d.JoinType.Round, 2.0, 48).simplify(0.01)
    poly = [tuple(p) for p in cs.to_polygons()[0]]
    plate = HEAD_RULES["plate"]
    base = (cq.Workplane("XY").polyline(poly).close().extrude(plate).translate((0, 0, -plate))
            .edges(">Z").fillet(min(0.15, plate * 0.3)))
    # a claw leans over the girdle(s) it holds; the seats notch it to the stones. The claws are unioned in
    # manifold3d: OCC's union of a dozen overlapping beads with the plate left open seams in the B-rep (W2's intent
    # layout tessellated with 4 400 open edges at every tolerance)
    pieces = [seats.cq_to_manifold(base)]
    for q, k in claw_pts:
        d = pd * (1.15 if k == 2 else 1.0)
        pieces.append(seats.cq_to_manifold(_bead(q, d, retainer_top(Wmin, zt, d, seats.RULES["prong_height"]),
                                                 -plate / 2)))
    base = m3d.Manifold.batch_boolean(pieces, m3d.OpType.Add)
    return Part(name, "head", base, stones, cutters=cutters,
                meta={"kind": "cluster", "stones": len(stones), "claws": len(claw_pts),
                      "shared_claws": sum(1 for _, k in claw_pts if k == 2), "prong_d": round(pd, 3)})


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


def pave_field(width: float, length: float, stone_d: float, radius: float | None = None, plate: float | None = None,
               karat: int = 18, material: str = "diamond", name: str = "pave") -> Part:
    """A pavé plate width × length (along x) with hex-packed melee: each stone in a real seat (cone + hole), four
    shared beads per stone at the triangle centres of the lattice, a rim of `edge` along the borders. radius: a
    cylindrical plate bent around the finger axis (Y of the ring frame → here x is the arc length); None = flat."""
    d = float(seats.snap_stone(stone_d))
    plate = plate or max(HEAD_RULES["plate"], seats.RULES["pave_plate"] + 0.2)
    pitch = seats.pave_pitch(d)
    bd = seats.bead_diameter(d)
    edge = bd * 0.6 + 0.1
    rows = max(1, int((width - 2 * edge - d) // (pitch * math.sqrt(3) / 2)) + 1)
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
    stones, cutters, beads = [], [], []
    for x, y in pts:
        stones.append(stone("round", d, d, "pave", material, name, (x, y), zs))
        cutters.append(seat_cutter("round", d, d, depth=plate + 0.3, **seat_kw).translate((x, y, zs)))
    # beads: at the centres of the lattice triangles and along the border between edge stones
    from scipy.spatial import Delaunay
    sites = []
    if len(pts) >= 3:
        tri = Delaunay(pts)
        for t in tri.simplices:
            c = pts[t].mean(0)
            if np.max(np.linalg.norm(pts[t] - c, axis=1)) < pitch * 0.75:
                sites.append(c)
    hx, hy = length / 2 - edge * 0.6, width / 2 - edge * 0.6
    for x, y in pts:
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            q = np.array([x + dx * (d / 2 + bd * 0.3), y + dy * (d / 2 + bd * 0.3)])
            if abs(q[0]) > hx or abs(q[1]) > hy:
                q = np.clip(q, [-hx, -hy], [hx, hy])
                if all(np.linalg.norm(q - s) > bd for s in sites):
                    sites.append(q)
    zt = zs + girdle_z("round", d) + proportions("round", d)["girdle"]  # girdle top
    body = cq.Workplane("XY").box(length, width, plate).translate((0, 0, -plate / 2))
    body = body.edges("|Z").fillet(min(0.3, width / 4)).faces(">Z").edges().fillet(0.1)
    for st in sites:
        beads.append(st)
        body = body.union(_bead(st, bd, zs + retainer_top(d, zt - zs, bd, seats.RULES["bead_height"]), -plate / 2))
    part = Part(name, "setting", body, stones, cutters=cutters,
                meta={"kind": "pave", "stone_d": d, "stones": len(stones), "beads": len(beads),
                      "pitch": round(pitch, 3), "bead_d": round(bd, 3)})
    if radius:
        part.meta["bend_radius"] = radius  # bending onto the band is done by cad.assembly / shanks (track C)
    return part


def _frame_on_band(theta: float, r: float, y: float) -> np.ndarray:
    """Frame on a band surface (ring frame: finger axis Y): origin at radius r and angle theta in the XZ plane
    (0 = +Z, the top; +theta toward +X), z = the outward radial normal, x = along the finger axis."""
    n = np.array([math.sin(theta), 0.0, math.cos(theta)])
    return seats.frame_at(n * r + np.array([0.0, y, 0.0]), n, (0.0, 1.0, 0.0))


def _moved(w: cq.Workplane, frame: np.ndarray) -> cq.Workplane:
    from OCP.gp import gp_Trsf
    t = gp_Trsf()
    t.SetValues(*[float(v) for v in np.asarray(frame, float)[:3].ravel()])
    loc = cq.Location(t)
    return cq.Workplane("XY").add([v.moved(loc) for v in w.vals()])


def pave_band(id_mm: float, thickness: float, width: float, arc_deg: float, stone_d: float, centre_deg: float = 0.0,
              karat: int = 18, material: str = "diamond", name: str = "pave_band") -> Part:
    """Pavé on a band, built in the ring frame (finger axis Y, top +Z): the band segment (inner radius id/2,
    `thickness`, `width` along the finger, `arc_deg` of arc centred `centre_deg` from the top), melee hex-packed in
    (arc length, y) on its outer surface, each stone in its own seat on the RADIAL normal with a light hole through to
    the finger side, and beads (on stems) at the lattice's triangle centres and along the two edges. A designer's
    pavé shank or eternity band; arc_deg = 360 gives a full eternity."""
    d = float(seats.snap_stone(stone_d))
    r_in, r_out = id_mm / 2, id_mm / 2 + thickness
    pitch = seats.pave_pitch(d)
    bd = seats.bead_diameter(d)
    edge = bd * 0.6 + 0.1
    rows = max(1, int((width - 2 * edge - d) // (pitch * math.sqrt(3) / 2)) + 1)
    full = arc_deg >= 359.9
    arc_len = math.radians(arc_deg) * r_out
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
        cutters.append(_moved(seat_cutter("round", d, d, depth=thickness + 0.5, **seat_kw).translate((0, 0, zs)), f))
        p = stone("round", d, d, "pave", material, name, (0.0, 0.0), zs)
        R, t = f[:3, :3], f[:3, 3]
        stones.append(StonePlacement(p.shape, p.size_mm, tuple(R @ np.asarray(p.position) + t), tuple(R[:, 2]),
                                     "pave", None, material, name))
    # beads at the lattice triangle centres (in the unrolled (s, y) plane) and along the band edges
    from scipy.spatial import Delaunay
    beads = []
    if rows == 1:  # one row: a bead each side of every gap, at the edge rails
        o = _hold_offset(pitch_s / 2, d / 2, bd / 2, seats.RULES["halo_bead_overlap"] * bd)
        n_g = len(sites) if full else len(sites) - 1
        for i in range(n_g):
            mid = (sites[i] + sites[(i + 1) % len(sites)]) / 2
            if full and i == len(sites) - 1:
                mid = np.array([sites[i][0] + pitch_s / 2, sites[i][1]])
            beads += [mid + [0, o], mid - [0, o]]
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
    for s_, y in (sites if rows > 1 else []):
        for dy in (1, -1):
            q = np.array([s_, y + dy * (d / 2 + bd * 0.3)])
            if abs(q[1]) > hy:
                q[1] = np.sign(q[1]) * hy
                if all(np.linalg.norm(q - b) > bd for b in beads):
                    beads.append(q)
    for s_, y in beads:
        th = math.radians(centre_deg) + s_ / r_out
        body = body.union(_moved(_bead((0.0, 0.0), bd, zs + retainer_top(d, zt - zs, bd, seats.RULES["bead_height"]), -thickness / 2), _frame_on_band(th, r_out, y)))
    return Part(name, "setting", body, stones, cutters=cutters,
                meta={"kind": "pave_band", "stone_d": d, "stones": len(stones), "beads": len(beads), "rows": rows,
                      "pitch_arc": round(pitch_s, 3), "bead_d": round(bd, 3), "id_mm": id_mm, "arc_deg": arc_deg})


def cathedral(shape: str, L: float, W: float, shank_w: float, shank_top_z: float, span: float | None = None,
              thickness: float | None = None, name: str = "cathedral") -> Part:
    """Cathedral arches: two arched shoulders (in the ring's XZ plane, finger axis Y) rising from the shank top at
    ±span to the basket foot under the stone, each `shank_w` wide and `thickness` thick (rounded profile)."""
    L, W = dims(shape, L, W)
    pr = proportions(shape, W)
    base_z = -HEAD_RULES["basket_depth"] * pr["pavilion"]
    span = span or (L / 2 + 2.5)
    t = thickness or max(1.0, 0.9 * HEAD_RULES["rail_d"] * 2)
    out = None
    for sx in (1, -1):
        p0 = (sx * span, shank_top_z)
        p2 = (sx * (L / 2 * 0.55), base_z + 0.2)
        p1 = (sx * (0.5 * (span + L / 2 * 0.55)) * 1.05, 0.5 * (shank_top_z + base_z) + 0.25 * (base_z - shank_top_z))
        path = cq.Workplane("XZ").moveTo(*p0).threePointArc(p1, p2).val()
        path = cq.Wire.assembleEdges([path])
        start = path.startPoint()
        tg = path.tangentAt(0)
        prof = cq.Workplane("XY").rect(t, shank_w).val()
        z = cq.Vector(*tg).normalized()
        plane = cq.Plane(origin=start, xDir=cq.Vector(0, 1, 0).cross(z).normalized(), normal=z)
        prof = cq.Workplane(plane).rect(t, shank_w).val()
        arm = cq.Workplane("XY").add(cq.Solid.sweep(prof, [], path, isFrenet=True, transitionMode="round"))
        out = arm if out is None else out.union(arm)
    return Part(name, "gallery", out, meta={"kind": "cathedral", "span": span, "shank_w": shank_w})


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
