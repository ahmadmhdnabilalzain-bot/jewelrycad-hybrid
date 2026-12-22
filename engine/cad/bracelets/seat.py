"""One stone in a real seat: an open basket (girdle frame, lower gallery, claws), used by line, station and charm
links. Local frame: the stone's girdle centre at the origin, table +Z, length along +X.

Gauges from GLBR-0020 / GLBR-0031 (analysis/pairs): wall 0.6, claws by bracelet.prong_d, light hole under the culet.
The seat is the stone's own body (export.gem_mesh) grown by the setting fit, cut out of the metal, so the stone sits
in the metal exactly where the 3DM shows it (engine/cad/quality.stone_checks measures it)."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import bracelet as BR
import export as E
import findings as F

from .model import BraceletError

WALL = 0.6  # frame wall at 18k (GLBR-0020), karat-scaled
FRAME_T = 0.8  # frame thickness
FIT = 0.02  # seat fit on the stone (per side)
CLAW_BITE = 0.12  # a claw overlaps the girdle outline by this much
CORNER_BITE = 0.25  # over a sharp corner the same reach covers less of the stone, so the claw goes further in
CLAW_OVER = 0.45  # claw tip over the girdle plane
CORNERED = ("princess", "emerald", "baguette")  # export._outline draws these with corners


@dataclass(frozen=True)
class Basket:
    metal: m3d.Manifold
    stone: E.Stone
    half_length: float  # outer half extents of the metal (X, Y)
    half_width: float
    bottom: float  # lowest z
    top: float  # highest z


def _outline(shape: str, L: float, W: float, n: int = 96) -> np.ndarray:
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


def claw_angles(shape: str) -> tuple:
    # a heart is a square outline to export and an ellipse to cad.quality: only mid-side claws lie on both
    return {"heart": (0, 90, 180, 270), "pear": (0, 125, 235), "marquise": (0, 90, 180, 270), "oval": (40, 140, 220, 320),
            "round": (45, 135, 225, 315)}.get(shape, (45, 135, 225, 315))


def basket(shape: str, L: float, W: float, karat: int = 18, material: str = "diamond") -> Basket:
    """A four-claw (three for a pear) open basket for one stone. The frame is 1 claw wider than the girdle."""
    if min(L, W) < 1.4:
        raise BraceletError(f"seat: a {L} x {W} stone is too small for a claw basket (bead or pave it)")
    stone = E.Stone(shape, (L,) if shape == "round" else (L, W), (0.0, 0.0, 0.0), (0, 0, 1), "prong", (1, 0, 0),
                    material)
    L, W = stone.dims
    wall = F.karat_value(WALL, "flat", karat)
    claw = F.karat_value(BR.prong_d(max(L, W), shape), "round", karat)
    depth = E.CUTS.get(shape, E.CUTS["round"])[3] * W  # pavilion depth
    z_low = -(depth + 0.35)  # the lower gallery sits under the culet
    frame = _ring(shape, L + 0.3, W + 0.3, wall, -FRAME_T - 0.05, -0.05)
    low_l, low_w = 0.72 * L, 0.72 * W
    low = _ring(shape, low_l, low_w, min(wall, 0.3 * low_w), z_low - FRAME_T, z_low)
    parts = [frame, low]
    outline = _outline(shape, L, W, 360)
    bite = CORNER_BITE if shape in CORNERED else CLAW_BITE
    # angles of the unit square the girdle fills, so 45 deg is a princess's corner as well as a round's diagonal
    # (the outline's point index is not its angle on straight-sided cuts)
    polar = np.degrees(np.arctan2(outline[:, 1] / (W / 2), outline[:, 0] / (L / 2)))
    for a in claw_angles(shape):
        p = outline[np.argmin(np.abs((polar - a + 180) % 360 - 180))]
        u = p / np.linalg.norm(p)
        centre = p + u * (claw / 2 - bite)
        foot = p * 0.72 / 1.0
        z0 = z_low - FRAME_T
        leg = m3d.Manifold.hull(m3d.Manifold.sphere(claw / 2, 24).translate([*map(float, foot), z0 + claw / 2])
                                + m3d.Manifold.sphere(claw / 2, 24).translate([*map(float, centre), -0.4]))
        tip = m3d.Manifold.hull(m3d.Manifold.sphere(claw / 2, 24).translate([*map(float, centre), -0.4])
                                + m3d.Manifold.sphere(claw / 2, 24).translate([*map(float, centre), CLAW_OVER]))
        parts += [leg, tip]
    metal = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) - gem_solid(stone, FIT)
    bodies = [b for b in metal.decompose() if b.volume() > 0.05]
    if len(bodies) != 1:
        raise BraceletError(f"seat: the basket for {stone.name} is {len(bodies)} bodies")
    bb = metal.bounding_box()
    return Basket(bodies[0], stone, max(-bb[0], bb[3]), max(-bb[1], bb[4]), bb[2], bb[5])


def placed(b: Basket, x: float, y: float = 0.0, z: float = 0.0, turn_deg: float = 0.0) -> tuple:
    """(metal, stone) of a basket turned about its axis and moved to (x, y, z)."""
    a = np.radians(turn_deg)
    s = b.stone
    stone = E.Stone(s.shape, s.size_mm, (float(x), float(y), float(z)), (0, 0, 1), s.setting,
                    (float(np.cos(a)), float(np.sin(a)), 0.0), s.material)
    return b.metal.rotate([0, 0, turn_deg]).translate([float(x), float(y), float(z)]), stone
