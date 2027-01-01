"""One stone in a real seat: an open basket (girdle frame, lower gallery, claws), used by line, station and charm
links. Local frame: the stone's girdle centre at the origin, table +Z, length along +X.

Gauges from GLBR-0020 / GLBR-0031 (analysis/pairs): wall 0.6, claws by bracelet.prong_d, light hole under the culet.
The seat is the stone's own body (export.gem_mesh) grown by the setting fit, cut out of the metal, so the stone sits
in the metal exactly where the 3DM shows it (engine/cad/quality.stone_checks measures it)."""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import bracelet as BR
import detail_metrics as DM
import export as E
import findings as F
import joints as J
from cad import heads as H

from .model import BraceletError

WALL = 0.6  # frame wall at 18k (GLBR-0020), karat-scaled
FRAME_T = 0.8  # frame thickness
FIT = 0.02  # seat fit on the stone (per side)
# a basket's seat. Not FIT: that is also the clearance of the drop path the claws are opened along (bench.claws.FIT_MM),
# the seat's wall and the path's cut then lay on each other, and the written file had edges where the metal only touched
BASKET_FIT = 0.023
CLAW_BITE = 0.12  # a claw overlaps the girdle outline by this much
CORNER_BITE = 0.25  # over a sharp corner the same reach covers less of the stone, so the claw goes further in
CLAW_OVER = 0.45  # claw tip over the girdle plane
WITHIN_LIPS = 0.6  # frame over the stone's width in a line's basket: 0.3 mm of lip on each side
WITHIN_BITE = 0.2  # a claw moved in from the stone's end bites less: deeper, the corners of its cast section turn too sharply
LOW_SHARE = 0.72  # the lower gallery ring's size, as a share of the stone
# of each claw this much stands outside the girdle: what bench.claws needs to stand it up again for a setter
CLAW_BESIDE = 0.57
HEART_BESIDE = 0.69  # its claws sit where the outline falls away, so they need more
# facets round a claw: the CAD standard's full angle even on a thin one. Relaxed to 0.05 mm facets (DM.segments) a
# thin claw turns over 8 deg a facet, which detail_metrics reads as rows of designed edges
CLAW_N = 4 * math.ceil(360 / DM.CAD_ANG_DEG / 4)
CORNERED = ("princess", "emerald", "baguette")  # export._outline draws these with corners


@dataclass(frozen=True)
class Basket:
    metal: m3d.Manifold
    stone: E.Stone
    half_length: float  # outer half extents of the metal (X, Y)
    half_width: float
    bottom: float  # lowest z
    top: float  # highest z


def _outline(shape: str, L: float, W: float, n: int = 197) -> np.ndarray:
    """197 points: a count coprime with the gem cutter's 64, so no wall edge lands on a seat edge (needle faces)."""
    return np.asarray(E._outline(shape, L, W, n), float)


def _ring(shape, L, W, wall, z0, z1) -> m3d.Manifold:
    outer = m3d.CrossSection([_outline(shape, L, W)])
    inner = m3d.CrossSection([_outline(shape, L - 2 * wall, W - 2 * wall)])
    return m3d.Manifold.extrude(outer - inner, z1 - z0).translate([0, 0, z0])


def gem_solid(stone: E.Stone, grow: float = 0.0) -> m3d.Manifold:
    """The stone's faceted body as a Manifold, grown `grow` per side (the seat cutter)."""
    L, W = stone.dims
    s = E.Stone(stone.shape, (L + 2 * grow, W + 2 * grow), stone.position, stone.direction, stone.setting,
                stone.x_axis, stone.material)
    t = E.gem_mesh(s)
    out = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                tri_verts=np.asarray(t.faces, np.uint32)))
    if out.status() != m3d.Error.NoError:
        raise BraceletError(f"seat: the {stone.name} body is not a solid ({out.status()})")
    return out


def opening(stone: E.Stone, karat: int = 18) -> m3d.Manifold:
    """The open middle of the girdle frame, over the frame's height and up."""
    L, W = stone.dims
    wall = F.karat_value(WALL, "flat", karat)
    inside = m3d.CrossSection([_outline(stone.shape, L + 0.3 - 2 * wall, W + 0.3 - 2 * wall)])
    return m3d.Manifold.extrude(inside, FRAME_T + 1.0).translate([0, 0, -FRAME_T - 0.05])


def _path(foot: np.ndarray, knee: np.ndarray, top: np.ndarray, radius: float) -> tuple:
    """(points, unit tangents) of a claw's centre line foot -> knee -> top, the knee rounded to `radius` in steps of
    under CAD_ANG_DEG: a bare corner would leave a short sharp fold on its inner side."""
    u, v = knee - foot, top - knee
    u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
    bend = float(np.arccos(np.clip(u @ v, -1.0, 1.0)))
    axis = np.cross(u, v)
    axis = axis / max(float(np.linalg.norm(axis)), 1e-12)
    start = knee - u * radius * np.tan(bend / 2)
    centre = start + np.cross(axis, u) * radius
    steps = DM.segments(radius, bend) if bend > 1e-6 else 1
    points, tangents = [foot], [u]
    for a in np.linspace(0.0, bend, steps + 1):
        turn = J.rotation_about((0, 0, 0), axis, np.degrees(a))[:, :3] if a else np.eye(3)
        points.append(centre + turn @ (start - centre))
        tangents.append(turn @ u)
    return np.array([*points, top]), np.array([*tangents, v])


def _claw(foot: tuple, knee: tuple, top: tuple, r: float) -> m3d.Manifold:
    """One claw: a round wire of radius r along its bent centre line with rounded ends, built as one skin (unions of
    balls and hulls leave folds and slivers) at the CAD tessellation standard."""
    n = CLAW_N
    points, tangents = _path(*(np.asarray(p, float) for p in (foot, knee, top)), 2 * r)
    across = np.cross(tangents[0], tangents[-1])  # the path's plane: one ring frame for the whole claw, no twist
    across = across / np.linalg.norm(across)
    cap = np.linspace(0.0, np.pi / 2, n // 4 + 1)[:-1]  # polar angle from the tip of an end cap
    rings = [(points[0] - tangents[0] * r * np.cos(a), tangents[0], r * np.sin(a)) for a in cap[1:]]
    rings += [(p, t, r) for p, t in zip(points, tangents)]
    rings += [(points[-1] + tangents[-1] * r * np.cos(a), tangents[-1], r * np.sin(a)) for a in cap[:0:-1]]
    phi = np.linspace(0.0, 2 * np.pi, n, endpoint=False)[:, None]
    verts = [c + rr * (np.cos(phi) * across + np.sin(phi) * np.cross(t, across)) for c, t, rr in rings]
    first, last = n * len(rings), n * len(rings) + 1
    verts = np.vstack([*verts, points[0] - tangents[0] * r, points[-1] + tangents[-1] * r])
    i = np.arange(n)
    j = (i + 1) % n
    faces = [np.c_[np.full(n, first), j, i], np.c_[np.full(n, last), (len(rings) - 1) * n + i,
                                                   (len(rings) - 1) * n + j]]
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        faces += [np.c_[a + i, a + j, b + j], np.c_[a + i, b + j, b + i]]
    claw = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(verts, np.float32),
                                 tri_verts=np.asarray(np.vstack(faces), np.uint32)))
    if claw.status() != m3d.Error.NoError or claw.volume() <= 0:
        raise BraceletError(f"seat: the claw from {foot} to {top} is not a solid ({claw.status()})")
    return claw


def claw_angles(shape: str) -> tuple:
    # a heart is a square outline to export and an ellipse to cad.quality: only mid-side claws lie on both
    return {"heart": (0, 90, 180, 270), "pear": (0, 125, 235), "marquise": (0, 90, 180, 270), "oval": (40, 140, 220, 320),
            "round": (45, 135, 225, 315)}.get(shape, (45, 135, 225, 315))


def _edge_at(outline: np.ndarray, x: float, side: float) -> float:
    """How far from the x axis the outline runs at `x`, on the side of the sign of `side`."""
    a, b = outline, np.roll(outline, -1, axis=0)
    cross = (a[:, 0] - x) * (b[:, 0] - x) <= 0
    span = np.where(b[:, 0] == a[:, 0], 1.0, b[:, 0] - a[:, 0])
    y = a[:, 1] + (x - a[:, 0]) / span * (b[:, 1] - a[:, 1])
    return float(np.max(np.sign(side) * y[cross]))


def basket(shape: str, L: float, W: float, karat: int = 18, material: str = "diamond", room: bool = True,
           within: bool = False) -> Basket:
    """A four-claw (three for a pear) open basket for one stone. The frame is 1 claw wider than the girdle.
    room: claws thick enough to be opened for a setter (bench.claws); a chain's links leave no space for that.
    within: nothing stands past the stone's ends along x (a claw on a tip excepted: it holds there), so a line's
    stones can nearly touch (GLBR-0031)."""
    if min(L, W) < 1.4:
        raise BraceletError(f"seat: a {L} x {W} stone is too small for a claw basket (bead or pave it)")
    stone = E.Stone(shape, (L,) if shape == "round" else (L, W), (0.0, 0.0, 0.0), (0, 0, 1), "prong", (1, 0, 0),
                    material)
    L, W = stone.dims
    wall = F.karat_value(WALL, "flat", karat)
    claw = F.karat_value(BR.prong_d(max(L, W), shape), "round", karat)
    depth = E.CUTS.get(shape, E.CUTS["round"])[3] * W  # pavilion depth
    z_low = -(depth + 0.35)  # the lower gallery sits under the culet
    # within: the side walls are the stone's only lip once nothing stands past its ends; 0.15 mm of it left a 0.13 mm
    # skin beside a 5 mm stone's girdle
    frame = _ring(shape, L if within else L + 0.3, W + (WITHIN_LIPS if within else 0.3), wall, -FRAME_T - 0.05, -0.05)
    low_l, low_w = LOW_SHARE * L, LOW_SHARE * W
    low = _ring(shape, low_l, low_w, min(wall, 0.3 * low_w), z_low - FRAME_T, z_low)
    parts = [frame, low]
    outline = _outline(shape, L, W, 360)
    beside = HEART_BESIDE if shape == "heart" else CLAW_BESIDE
    bite = CORNER_BITE if shape in CORNERED else CLAW_BITE
    if room:
        claw = max(claw, beside + CLAW_BITE)
        bite = min(bite, claw - beside)
    # angles of the unit square the girdle fills, so 45 deg is a princess's corner as well as a round's diagonal
    # (the outline's point index is not its angle on straight-sided cuts)
    polar = np.degrees(np.arctan2(outline[:, 1] / (W / 2), outline[:, 0] / (L / 2)))
    for a in claw_angles(shape):
        p = outline[np.argmin(np.abs((polar - a + 180) % 360 - 180))]
        u = p / np.linalg.norm(p)
        centre = p + u * (claw / 2 - bite)
        inner = L / 2 - claw / 2
        if within and abs(u[1]) > 0.2 and abs(centre[0]) > inner:  # (a claw on a tip holds there, past nothing)
            # in along x, and out in y so that it keeps its bite and the setter's metal beside the girdle
            x = float(np.copysign(inner, centre[0]))
            centre = np.array([x, np.copysign(_edge_at(outline, x, p[1]) + claw / 2 - min(bite, WITHIN_BITE), p[1])])
        foot = p * 0.72 / 1.0
        foot, knee, top = ((*foot, z_low - FRAME_T + claw / 2), (*centre, -0.4), (*centre, CLAW_OVER))
        parts.append(_claw(foot, knee, top, claw / 2))
    # the library's seat, not a copy of the gem: it leaves the seat record bench.gem_fit holds the stone against
    metal = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) - cutter(stone)
    bodies = [b for b in metal.decompose() if b.volume() > 0.05]
    if len(bodies) != 1:
        raise BraceletError(f"seat: the basket for {stone.name} is {len(bodies)} bodies")
    bb = metal.bounding_box()
    return Basket(bodies[0], stone, max(-bb[0], bb[3]), max(-bb[1], bb[4]), bb[2], bb[5])


def cutter(stone: E.Stone) -> m3d.Manifold:
    """The seat a basket cuts for `stone`, at the origin."""
    L, W = stone.dims
    girdle = H.girdle_z(stone.shape, W) + H.proportions(stone.shape, W)["girdle"] / 2
    depth = E.CUTS.get(stone.shape, E.CUTS["round"])[3] * W
    cut = H.seat_cutter(stone.shape, L, W, depth + 1.0, fit=BASKET_FIT, hole_ratio=None)
    return cut.translate([0, 0, -girdle])


def placed(b: Basket, x: float, y: float = 0.0, z: float = 0.0, turn_deg: float = 0.0) -> tuple:
    """(metal, stone) of a basket turned about its axis and moved to (x, y, z)."""
    a = np.radians(turn_deg)
    s = b.stone
    stone = E.Stone(s.shape, s.size_mm, (float(x), float(y), float(z)), (0, 0, 1), s.setting,
                    (float(np.cos(a)), float(np.sin(a)), 0.0), s.material)
    return b.metal.rotate([0, 0, turn_deg]).translate([float(x), float(y), float(z)]), stone
