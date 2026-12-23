"""Pendant bodies without a bail: heart, cross, coin, medallion, locket, key, letter, name, bar, geometric.

`build_form` returns one closed solid; the bail is added on top by another module. Frame: face XY, hanging along +Y,
front +Z, centred on the bounding box in x and y, the body's mid-plane at z = 0. Units mm. `size` is the largest
dimension of the body in the face plane.

Flat bodies are designed as 2D outlines (manifold3d CrossSection) and extruded or given a round edge
(cad.pendants.plate / rim); heart and locket are domed shells; the key follows the designer's neck10010
(analysis/pairs/neck10010.md). Every gauge below names its source.
"""
from __future__ import annotations

import inspect
import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from matplotlib.font_manager import findfont
from matplotlib.ft2font import FT2Font
from matplotlib.textpath import TextPath
from shapely.geometry import LineString

import surface_detail as SD
from cad import pendants as PD

FORMS = ("heart", "cross", "coin", "medallion", "locket", "key", "letter", "name", "bar", "geometric")
OUTLINES = ("round", "oval", "heart")

# Casting floors (mm)
WALL_MIN = 0.8        # structural wall: casting_rules.csv cast.wall.cook_struct / cast.wall.shapeways_au
BAR_MIN = 0.7         # pierced-pattern web: karat_min_dimensions.csv min.wall.22k.derived (0.68), rounded up
DETAIL_MIN = 0.6      # small raised or lattice detail: above min.wall.18k.stuller 0.5 (neck10010 struts are 0.5)
HOLE_MIN = 0.6        # a pierced hole or letter counter narrower than this fills in: our own figure, not a source (CD-030 gives no 0.6)
NECK_MIN = 0.9        # a letter's neck to its dot, and the name's bar: above cast.wire.shapeways supported wire 0.8
LATTICE_DEPTH_MIN = 1.0  # neck10010 front openwork plate 1.02 thick
GROOVE_W = 0.5        # locket parting groove, 0.25 deep: CD-040 recessed detail no deeper than 0.5

LOCKET_T_MIN = 2.4    # a 1.2 side band for the groove plus the two domes
SIZE_MIN, SIZE_MAX = 8.0, 80.0
SIZE_TOL = 0.1
OVAL_RATIO = 0.76     # oval width / length
PIERCED_T_MAX = 2.0   # default thickness of a pierced body: its rim is a wire of this Ø, not a domed case's depth
DUST_MM3 = 1e-6
RIM_SEAT = 0.56       # a plate inside a Ø t rim wire ends this × t in from the outline, just past its centreline
LOST_AREA_MAX = 0.015  # share of a letter's area (serif corners) allowed to be thinner than WALL_MIN


@dataclass
class Form:
    body: m3d.Manifold
    info: dict


# ---------------------------------------------------------------------------------------------------------
# 2D helpers
# ---------------------------------------------------------------------------------------------------------

def _clip(x: float, lo: float, hi: float) -> float:
    return min(max(x, lo), hi)


def _cs(P: np.ndarray) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(P, float).tolist()], m3d.FillRule.EvenOdd)


def _offset(cs: m3d.CrossSection, by: float, n: int | None = None) -> m3d.CrossSection:
    return cs.offset(by, m3d.JoinType.Round, 2.0, n or PD.segments(abs(by)))


def _open(cs: m3d.CrossSection, r: float, n: int | None = None) -> m3d.CrossSection:
    """Round convex corners to radius r and drop what is narrower than 2 r."""
    return _offset(_offset(cs, -r, n), r, n)


def _close(cs: m3d.CrossSection, r: float) -> m3d.CrossSection:
    """Round concave corners to radius r."""
    return _offset(_offset(cs, r), -r)


def _loop(cs: m3d.CrossSection, what: str) -> np.ndarray:
    loops = cs.to_polygons()
    if len(loops) != 1:
        raise ValueError(f"{what}: the outline broke into {len(loops)} loops")
    return np.asarray(loops[0], float)


def _extrude(cs: m3d.CrossSection, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])


def _stroke(lines: list, width: float) -> m3d.CrossSection:
    """Bars of `width` along 2D polylines, round ended."""
    merged = shapely.union_all([LineString(p).buffer(width / 2, quad_segs=12) for p in lines])
    rings = []
    for poly in getattr(merged, "geoms", [merged]):
        rings += [np.asarray(r.coords)[:-1].tolist() for r in (poly.exterior, *poly.interiors)]
    return m3d.CrossSection(rings, m3d.FillRule.EvenOdd)


def _turned_segments(r: float) -> int:
    """Facets round a turned part of radius r, each under the printer's detail edge: beside its long narrow facets
    the gate reads the radius small (fine detail), so the chord and angle bounds alone leave them too wide."""
    n = max(PD.segments(r), math.ceil(2 * math.pi * r / PD.DETAIL_EDGE_MM))
    return n + (-n) % 4


def _circle(r: float, c=(0.0, 0.0), n: int = 180) -> np.ndarray:
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[r * np.cos(t), r * np.sin(t)] + np.asarray(c, float)


def _closed_line(P: np.ndarray) -> np.ndarray:
    return np.vstack([P, P[:1]])


def _heart(size: float, soften: float) -> np.ndarray:
    """A heart whose largest extent is about `size`, cleft and tip rounded so a wire of radius `soften` follows it."""
    t = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    P = np.c_[16 * np.sin(t) ** 3, 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)]
    P *= size / np.ptp(P, axis=0).max()
    P = P[::-1] if PD._signed_area(P) < 0 else P
    return _loop(_open(_close(_cs(P), soften), soften * 0.7), "heart")


def _shape(outline: str, size: float, soften: float) -> np.ndarray:
    if outline == "round":
        return PD.outline("circle", size, size)
    if outline == "oval":
        return PD.outline("oval", size, size * OVAL_RATIO)
    if outline == "heart":
        return _heart(size, soften)
    raise ValueError(f"outline {outline!r}: one of {OUTLINES}")


def _regular(sides: int, r: float) -> np.ndarray:
    a = math.pi / 2 + 2 * math.pi * np.arange(sides) / sides  # a corner at the top, for the bail
    return np.c_[r * np.cos(a), r * np.sin(a)]


# ---------------------------------------------------------------------------------------------------------
# Shared bodies
# ---------------------------------------------------------------------------------------------------------

def _round_plate(P: np.ndarray, t: float) -> m3d.Manifold:
    """cad.pendants.plate (a slab with a Ø t tube round its edge) with the slab 0.005 under the tube's crown on each
    face: flush faces leave pinched edges along straight sides, which the STL clean-up would have to seal."""
    loops = PD.inset(P, t / 2, t / 2 * 1.1)
    if not loops:
        raise ValueError(f"plate: the outline is narrower than its thickness {t} mm")
    slab = _extrude(m3d.CrossSection([q.tolist() for q in loops]), -t / 2 + 0.005, t / 2 - 0.005)
    return PD.union([slab, PD.rim(P, t)])


def _pillow(P: np.ndarray, t: float, edge: float, n: int = 300, k: int = 28) -> m3d.Manifold:
    """A domed case on a star-shaped outline: a side band `edge` high on the outline, front and back swelling to a
    total thickness t at the area centroid, tangent to the band."""
    P = PD._resample_line(P, PD._perimeter(P) / n, closed=True)
    x, y = P[:, 0], P[:, 1]
    cross = x * np.roll(y, -1) - np.roll(x, -1) * y
    c = np.array([((x + np.roll(x, -1)) * cross).sum(), ((y + np.roll(y, -1)) * cross).sum()]) / (3 * cross.sum())
    D = P - c
    turn = D[:, 0] * np.roll(D[:, 1], -1) - D[:, 1] * np.roll(D[:, 0], -1)
    if (turn <= 0).any():
        raise ValueError(f"domed body: {int((turn <= 0).sum())} outline edges are not seen from its centre")
    m = len(P)
    phi = np.linspace(0, math.pi / 2, k + 1)[:-1]
    rings = [np.c_[c + math.cos(p) * D, np.full(m, edge / 2 + (t - edge) / 2 * math.sin(p))] for p in phi]
    front = np.vstack(rings + [[c[0], c[1], t / 2]])
    V = np.vstack([front, front * [1, 1, -1]])
    j = np.arange(m)
    j1 = (j + 1) % m
    faces = []
    for i in range(k - 1):
        o, o1, a, a1 = i * m + j, i * m + j1, (i + 1) * m + j, (i + 1) * m + j1
        faces += [np.c_[o, o1, a1], np.c_[o, a1, a]]
    faces.append(np.c_[(k - 1) * m + j, (k - 1) * m + j1, np.full(m, k * m)])
    back = len(front)
    faces = faces + [f[:, ::-1] + back for f in faces]
    faces += [np.c_[back + j, back + j1, j1], np.c_[back + j, j1, j]]
    return PD._mesh(V, np.vstack(faces))


def _pierced(P: np.ndarray, t: float, border: float, bars: m3d.CrossSection) -> tuple[m3d.Manifold, float]:
    """A rim wire of Ø t on the outline and a pierced plate inside it: holes are what `bars` leaves of the outline
    inset by `border`, those narrower than HOLE_MIN filled. → (solid, the plate's front z)."""
    outer = _cs(P)
    holes = _open(_offset(outer, -border) - bars, HOLE_MIN / 2)
    if holes.area() <= 0:
        raise ValueError(f"pierced pattern: no hole of {HOLE_MIN} mm fits at this size")
    depth = max(LATTICE_DEPTH_MIN, 0.65 * t)
    plate = _extrude(_offset(outer, -RIM_SEAT * t) - holes, -depth / 2, depth / 2)
    return PD.union([plate, PD.rim(P, t)]), depth / 2


def _without_dust(man: m3d.Manifold) -> m3d.Manifold:
    """Drop the zero-volume tetrahedra a union leaves where a flat face crosses a rim tube at a corner."""
    return m3d.Manifold.compose([p for p in man.decompose() if abs(p.volume()) > DUST_MM3])


def _petals(P: np.ndarray, size: float) -> m3d.CrossSection:
    """Six circles of half the radius round the centre (a six-petal rosette), stretched to the outline's box."""
    half = np.ptp(P, axis=0) / 2
    lines = []
    for a in np.arange(6) * math.pi / 3 + math.pi / 2:
        c = 0.5 * np.array([math.cos(a), math.sin(a)])
        lines.append(_closed_line(_circle(0.5, c)) * half)
    lines.append(_closed_line(_circle(1.0)) * half * 0.62)
    return _stroke(lines, max(BAR_MIN, 0.04 * size))


def _trellis(P: np.ndarray, size: float) -> m3d.CrossSection:
    """Diagonal bars both ways across the outline's box."""
    pitch = max(2.6, 0.17 * size)
    span = float(np.abs(P).max()) * 1.5
    lines = []
    for o in np.arange(-span, span + pitch, pitch) * math.sqrt(2):
        lines += [[(-span, -span + o), (span, span + o)], [(-span, span + o), (span, -span + o)]]
    return _stroke(lines, max(BAR_MIN, 0.04 * size))


# ---------------------------------------------------------------------------------------------------------
# Builders: (nominal size, thickness) -> (solid, info)
# ---------------------------------------------------------------------------------------------------------

def _build_heart(size: float, t: float, *, pierced: bool = False):
    P = _heart(size, max(0.9, 0.55 * t))
    if pierced:
        man, face = _pierced(P, t, 0.9 * t, _trellis(P, size))
        return man, {"face_z": face, "stone_xy": None, "pierced": True}
    return _pillow(P, t, max(WALL_MIN, 0.3 * t)), {"face_z": t / 2, "stone_xy": (0.0, 0.0), "pierced": False}


def _build_coin(size: float, t: float, *, pierced: bool = False, outline: str = "round"):
    P = _shape(outline, size, max(0.9, 0.55 * t))
    note = "disc with a raised rim; the face is flat (a picture or relief is not part of this body)"
    if pierced:
        man, face = _pierced(P, t, 0.9 * t, _petals(P, size))
        return man, {"face_z": face, "stone_xy": None, "pierced": True, "note": "raised rim, pierced pattern"}
    face = max(WALL_MIN, 0.6 * t) / 2
    man = PD.union([_extrude(_offset(_cs(P), -RIM_SEAT * t), -face, face), PD.rim(P, t)])
    return man, {"face_z": face, "stone_xy": (0.0, 0.0), "pierced": False, "rim_wire": t, "note": note}


def _build_medallion(size: float, t: float, *, pierced: bool = False, outline: str = "round"):
    P = _shape(outline, size, max(0.9, 0.55 * t))
    bead = _clip(0.055 * size, DETAIL_MIN + 0.3, 1.6)
    ring_in = t + bead / 2 - 0.15  # the beads touch the frame wire
    border = ring_in + bead / 2 + 0.25
    if pierced:
        man, face = _pierced(P, t, border, _petals(P, size))
    else:
        face = max(WALL_MIN, 0.55 * t) / 2
        man = PD.union([_extrude(_offset(_cs(P), -RIM_SEAT * t), -face, face), PD.rim(P, t)])
    path = _loop(_offset(_cs(P), -ring_in), "medallion bead ring")
    count = int(PD._perimeter(path) / (0.92 * bead))
    pts = PD._resample_line(path, PD._perimeter(path) / count, closed=True)
    man = PD.union([man] + [PD.ball((x, y, face), bead) for x, y in pts])
    return man, {"face_z": face, "stone_xy": None if pierced else (0.0, 0.0), "pierced": pierced,
                 "beads": len(pts), "bead_d": round(bead, 3),
                 "note": "raised frame with a bead ring; the face is left flat (relief is not part of this body)"}


def _build_locket(size: float, t: float, *, outline: str = "oval"):
    if t < LOCKET_T_MIN:
        raise ValueError(f"locket: depth {t} mm is under {LOCKET_T_MIN} mm (two domed halves and a parting groove)")
    P = _shape(outline, size, max(1.2, 0.2 * t))
    case = _pillow(P, t, max(1.2, 0.36 * t))
    case -= PD.sweep(np.c_[P, np.zeros(len(P))], GROOVE_W, closed=True, smooth=False)
    barrel = _clip(0.45 * t, 2.0, 3.0)
    length = 0.36 * size
    left = P[int(np.argmin(P[:, 0]))]
    x, y = left[0] + 0.1 * barrel, left[1]
    hinge = PD.rod((x, y - length / 2, 0), (x, y + length / 2, 0), barrel)
    gap = 0.35
    for dy in (-length / 6, length / 6):  # three knuckles: a shallow cut between them, the core left whole
        n = PD.segments(barrel)
        cut = (m3d.Manifold.cylinder(gap, barrel, barrel, n, True)
               - m3d.Manifold.cylinder(gap + 1, barrel / 2 - 0.3, barrel / 2 - 0.3, n, True))
        hinge -= cut.rotate([90, 0, 0]).translate([float(x), float(y + dy), 0])
    return PD.union([case, hinge]), {"face_z": t / 2, "stone_xy": (0.0, 0.0), "knuckles": 3,
                                     "note": "outside shape only, one solid; the locket that opens is cad.locket"}


def _build_cross(size: float, t: float):
    arm = max(3 * WALL_MIN, 0.17 * size)
    if 2.3 * t > arm:
        raise ValueError(f"cross arms: {arm:.2f} mm wide carry a round edge up to {arm / 2.3:.2f} mm thick, not {t}")
    H, W = size, 0.68 * size
    top, bar = H / 2, H / 2 - 0.33 * H
    a, f = arm / 2, arm * 0.66  # half width of an arm, and of its flared end
    flare = 0.9 * arm
    stem = [(-f, -top), (f, -top), (a, -top + flare), (a, top - flare), (f, top), (-f, top), (-a, top - flare),
            (-a, -top + flare)]
    cross = [(-W / 2, bar - f), (-W / 2 + flare, bar - a), (W / 2 - flare, bar - a), (W / 2, bar - f),
             (W / 2, bar + f), (W / 2 - flare, bar + a), (-W / 2 + flare, bar + a), (-W / 2, bar + f)]
    cs = _close(_cs(np.array(stem)) + _cs(np.array(cross)), t)
    return _round_plate(_loop(cs, "cross"), t), {"face_z": t / 2, "stone_xy": (0.0, bar), "arm_w": round(arm, 3)}


def _build_bar(size: float, t: float):
    width = max(2.6, 0.17 * size)
    if 2.3 * t > width:
        raise ValueError(f"bar: {width:.2f} mm wide cannot carry a round edge at thickness {t} (max {width / 2.3:.2f})")
    w, h = width / 2, size / 2
    P = _loop(_open(_cs(np.array([(-w, -h), (w, -h), (w, h), (-w, h)])), 0.3 * width), "bar")
    return _round_plate(P, t), {"face_z": t / 2, "stone_xy": (0.0, 0.0), "width_mm": round(width, 3),
                            "orientation": "vertical"}


def _build_geometric(size: float, t: float, *, sides: int = 6, pierced: bool = False):
    if not 3 <= sides <= 12:
        raise ValueError(f"geometric: sides {sides} is outside 3 to 12")
    r = size / 2
    P = _regular(sides, r)
    info = {"sides": sides, "pierced": pierced}
    if pierced:
        corners = [[(0, 0), tuple(p)] for p in P]
        bars = _stroke(corners + [_closed_line(P * 0.5)], max(BAR_MIN, 0.045 * size))
        man, face = _pierced(P, t, 0.9 * t, bars)
        return man, info | {"face_z": face, "stone_xy": None}
    body = _round_plate(_loop(_close(_cs(P), t), "geometric"), t)
    face = t / 2 + 0.45
    step = _extrude(_cs(P * 0.52), 0.0, face)
    return PD.union([body, step]), info | {"face_z": face, "stone_xy": (0.0, 0.0)}


def _build_key(size: float, t: float, *, rosette: int = 8):
    """neck10010: round bow with a star rosette lattice (open back), turned shaft with collars, C-shaped bit."""
    if not 5 <= rosette <= 12:
        raise ValueError(f"key bow: rosette {rosette} points is outside 5 to 12")
    if t < LATTICE_DEPTH_MIN + 0.4:
        raise ValueError(f"key bow: depth {t} mm is under {LATTICE_DEPTH_MIN + 0.4} mm (lattice plus rim)")
    head = max(7.0, 0.362 * size)          # neck10010: head 9.12 on a 25.2 key; under 7 the rosette closes up
    rim = max(WALL_MIN, 0.04 * size)
    front = t / 2 - 0.1                    # lattice front, just behind the rim's
    R, ri = head / 2, head / 2 - rim
    # the key's roundings at the 5 deg bound: coarser arcs end on wide flats, which then turn over it
    fine = int(360 / PD.ANGLE_DEG)
    profile = _open(_cs(np.array([(ri, -t / 2), (R, -t / 2), (R, t / 2), (ri, t / 2)])), 0.3, fine)
    bow = m3d.Manifold.revolve(profile, PD.segments(R))

    a = math.pi / 2 + np.arange(2 * rosette) * math.pi / rosette
    reach = np.where(np.arange(2 * rosette) % 2, 0.6 * ri, ri + rim / 2)
    star = np.c_[reach * np.cos(a), reach * np.sin(a)]
    boss = max(0.9, 0.3 * ri)
    spokes = [[(0, 0), tuple(p)] for p in star[1::2]]
    bars = _stroke(spokes + [_closed_line(star)], DETAIL_MIN) + _cs(_circle(boss))
    holes = _open(_cs(_circle(ri)) - bars, 0.25, fine)
    lattice = _extrude(_cs(_circle(ri + rim / 2)) - holes, front - LATTICE_DEPTH_MIN, front)
    face = front + 0.35
    parts = [bow, lattice, _extrude(_cs(_circle(boss - 0.06)), front - 0.2, face)]
    parts += [PD.ball((x, y, front), 0.75) for x, y in star[1::2]]
    y0 = -R                                 # the head's centre, the key's top at y = 0
    parts = [p.translate([0, y0, 0]) for p in parts]

    shaft = max(1.5, 0.077 * size) / 2      # neck10010 shaft Ø 1.93, collars Ø 2.2
    collar = shaft * 1.3
    ridge = max(DETAIL_MIN, 0.035 * size)
    end = size - 1.73 * shaft               # where the neck meets the ball finial (radius 1.05 shaft)
    turned = [(0.0, head - rim * 0.6), (collar * 1.15, head - rim * 0.6), (collar * 1.15, head + ridge),
              (shaft, head + ridge + 0.3), (shaft, head + 2 * ridge), (collar, head + 2 * ridge + 0.2),
              (collar, head + 3 * ridge + 0.2), (shaft, head + 3 * ridge + 0.4), (shaft, end - ridge - 0.6),
              (collar, end - ridge - 0.4), (collar, end - 0.4), (shaft * 0.8, end)]
    start = -math.acos(0.8 / 1.05)
    ball = 1.05 * shaft
    steps = math.ceil((0.5 * math.pi - start) / (2 * math.pi / _turned_segments(ball)))  # the finial's arc
    turned += [(ball * math.cos(q), end + 0.68 * shaft + ball * math.sin(q))
               for q in np.linspace(start, 0.5 * math.pi, steps + 1)[1:]]
    turned[-1] = (0.0, turned[-1][1])
    stem = m3d.Manifold.revolve(_cs(np.array(turned)), _turned_segments(collar)).rotate([90, 0, 0])

    bw, bh = max(3.0, 0.17 * size), max(3.0, 0.17 * size)
    bt = max(1.0, 0.045 * size)
    low = -(end - ridge - 0.9)              # the bit ends just above the lower collar
    x0, x1 = shaft * 0.3, shaft + bw
    notch = _cs(np.array([(x1 - 0.42 * bw, low + 0.34 * bh), (x1 + 1, low + 0.34 * bh), (x1 + 1, low + 0.66 * bh),
                          (x1 - 0.42 * bw, low + 0.66 * bh)]))
    plate = _open(_cs(np.array([(x0, low), (x1, low), (x1, low + bh), (x0, low + bh)])) - notch, 0.25, fine)
    bit = _extrude(plate, -bt / 2, bt / 2)
    cx = shaft + 0.22 * bw
    chevron = _stroke([[(cx, low + 0.2 * bh), (cx + 0.2 * bw, low + 0.5 * bh), (cx, low + 0.8 * bh)]], 0.45)
    bit -= _extrude(chevron, bt / 2 - 0.25, bt)
    man = PD.union(parts + [stem, bit])
    return man, {"face_z": face, "stone_xy": (0.0, y0), "rosette": rosette, "head_d": round(head, 3),
                 "shaft_d": round(2 * shaft, 3), "bit_mm": [round(bw, 2), round(bh, 2), round(bt, 2)]}


# ---------------------------------------------------------------------------------------------------------
# Lettering
# ---------------------------------------------------------------------------------------------------------

def _glyph(ch: str, cap: float) -> m3d.CrossSection:
    if not FT2Font(findfont(SD._font())).get_char_index(ord(ch)):
        raise ValueError(f"lettering: the font has no glyph for {ch!r} (U+{ord(ch):04X})")
    # surface_detail.glyph's outline, flattened at 1000 x cap height: matplotlib flattens curves to a fixed step of
    # path units, which at cap height 1 leaves an "O" with a dozen corners
    size = 1000.0 / TextPath((0, 0), "H", size=1.0, prop=SD._font()).get_extents().height
    rings = [r for r in TextPath((0, 0), ch, size=size, prop=SD._font()).to_polygons() if len(r) >= 3]
    if not rings:
        raise ValueError(f"lettering: {ch!r} (U+{ord(ch):04X}) draws nothing")
    return SD.cross_section(rings).scale([cap / 1000.0, cap / 1000.0]).simplify(0.002)


def _join_pieces(cs: m3d.CrossSection) -> m3d.CrossSection:
    """Tie every separate piece (the dot of i and j, an accent) to the largest by a neck across the nearest gap."""
    while len(pieces := cs.decompose()) > 1:
        pieces.sort(key=lambda p: -p.area())
        main = np.vstack([PD._resample_line(np.asarray(q), 0.1, closed=True) for q in pieces[0].to_polygons()])
        other = np.vstack([PD._resample_line(np.asarray(q), 0.1, closed=True) for q in pieces[1].to_polygons()])
        d = np.linalg.norm(main[:, None] - other[None], axis=2)
        i, j = np.unravel_index(int(np.argmin(d)), d.shape)
        p, q = main[i], other[j]
        u = PD._unit(q - p) * NECK_MIN
        before = len(pieces)
        cs = cs + _stroke([[p - u, q + u]], NECK_MIN)
        if len(cs.decompose()) >= before:
            raise ValueError(f"lettering: a {d[i, j]:.2f} mm gap could not be bridged")
    return cs


def _holes(cs: m3d.CrossSection) -> list[m3d.CrossSection]:
    """The holes of a flat shape, each as a filled region."""
    return [_cs(q[::-1]) for q in map(np.asarray, cs.to_polygons()) if PD._signed_area(q) < 0]


def _narrow(hole: m3d.CrossSection) -> bool:
    return _offset(hole, -HOLE_MIN / 2).area() <= 0


def _fill_gaps(cs: m3d.CrossSection, counters: m3d.CrossSection) -> m3d.CrossSection:
    """Fill the holes too narrow to cast that are no letter's counter (left where two letters cross)."""
    for h in _holes(cs):
        if _narrow(h) and (h ^ counters).area() < 0.5 * h.area():
            cs = cs + h
    return cs


def _castable_letters(cs: m3d.CrossSection, counters: m3d.CrossSection, cap: float) -> m3d.CrossSection:
    """Strokes grown until WALL_MIN wide (serif corners apart), with every counter still HOLE_MIN open."""
    def own(shape):
        return [h for h in _holes(shape) if (h ^ counters).area() >= 0.5 * h.area()]
    count = len(own(cs))
    for grow in np.arange(0.0, 0.51, 0.05):
        out = _fill_gaps(cs if grow == 0 else _offset(cs, float(grow)), counters)
        if out.area() - (out ^ _open(out, WALL_MIN / 2)).area() > LOST_AREA_MAX * out.area():
            continue
        if len(own(out)) < count or any(map(_narrow, own(out))):
            break
        return out
    raise ValueError(f"lettering: cap height {cap:.2f} mm is too small for {WALL_MIN} mm strokes and {HOLE_MIN} mm "
                     "counters: ask for a larger size")


def _word(text: str, cap: float) -> tuple[m3d.CrossSection, m3d.CrossSection]:
    """The word at cap height `cap`, typed case kept: letters set close on one baseline, all standing on a bar that
    joins them (overlapping neighbours into each other instead makes "li" unreadable). → (the word, its letters' own
    counters)."""
    word, counters, right = m3d.CrossSection(), m3d.CrossSection(), 0.0
    for ch in text:
        if ch == " ":
            right += 0.35 * cap
            continue
        g = _glyph(ch, cap)
        placed = g.translate([right + 0.03 * cap - g.bounds()[0], 0])
        word += placed
        for hole in _holes(placed):
            counters += hole
        right = placed.bounds()[2]
    bar = max(NECK_MIN, 0.11 * cap)
    y = -0.1 * bar   # the bar's top is 0.4 bar above the baseline: it bites into every foot that stands on it
    word += _stroke([[(bar, y), (right - bar / 2, y)]], bar)
    return _fill_gaps(word, counters), counters


def _lettered(cs: m3d.CrossSection, counters: m3d.CrossSection, cap: float, t: float):
    cs = _join_pieces(_castable_letters(_join_pieces(cs), counters, cap))
    return _extrude(cs, -t / 2, t / 2), {"face_z": t / 2, "stone_xy": None, "cap_mm": round(cap, 3),
                                         "font": f"{SD.DEFAULT_FONT['family']} {SD.DEFAULT_FONT['weight']}"}


def _build_letter(size: float, t: float, *, text: str):
    if len(text) != 1 or text.isspace():
        raise ValueError(f"letter: text must be one character, got {text!r}")
    x0, y0, x1, y1 = _glyph(text, 1.0).bounds()
    cap = size / max(x1 - x0, y1 - y0)
    glyph = _glyph(text, cap)
    counters = m3d.CrossSection()
    for hole in _holes(glyph):
        counters += hole
    man, info = _lettered(glyph, counters, cap, t)
    return man, info | {"text": text}


def _build_name(size: float, t: float, *, text: str):
    word = text.strip()
    if len(word) < 2:
        raise ValueError(f"name: text must be a word of two or more characters, got {text!r}")
    x0, _, x1, _ = _word(word, 10.0)[0].bounds()
    cap = size * 10.0 / (x1 - x0)
    man, info = _lettered(*_word(word, cap), cap, t)
    return man, info | {"text": word}


# ---------------------------------------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------------------------------------

_BUILDERS = {  # kind -> (builder, default thickness as (share of size, least, most))
    "heart": (_build_heart, (0.2, 1.6, 5.0)),
    "cross": (_build_cross, (0.07, 1.0, 2.2)),
    "coin": (_build_coin, (0.08, 1.4, 2.2)),
    "medallion": (_build_medallion, (0.07, 1.4, 2.2)),
    "locket": (_build_locket, (0.28, 3.6, 7.0)),
    "key": (_build_key, (0.1, 1.8, 3.2)),
    "letter": (_build_letter, (0.1, 1.2, 2.0)),
    "name": (_build_name, (0.05, 1.2, 1.8)),
    "bar": (_build_bar, (0.065, 1.1, 2.0)),
    "geometric": (_build_geometric, (0.07, 1.3, 2.2)),
}


def build_form(kind: str, *, size: float, thickness: float | None = None, **params) -> Form:
    """One pendant body (no bail). Params: pierced (heart, coin, medallion, geometric), text (letter, name), sides
    (geometric), outline (coin, medallion, locket), rosette (key). A None param is not passed on."""
    if kind not in _BUILDERS:
        raise ValueError(f"build_form: kind {kind!r}: one of {FORMS}")
    if not SIZE_MIN <= size <= SIZE_MAX:
        raise ValueError(f"build_form {kind}: size {size} mm is outside {SIZE_MIN} to {SIZE_MAX}")
    builder, (share, least, most) = _BUILDERS[kind]
    params = {k: v for k, v in params.items() if v is not None}
    accepted = list(inspect.signature(builder).parameters)[2:]
    if unknown := sorted(set(params) - set(accepted)):
        raise ValueError(f"build_form {kind}: unknown params {unknown}; it takes {accepted}")
    if "text" in accepted and "text" not in params:
        raise ValueError(f"build_form {kind}: text is required")
    if params.get("pierced"):
        most = min(most, PIERCED_T_MAX)
    t = float(thickness) if thickness is not None else round(_clip(share * size, least, most), 2)
    if t < WALL_MIN:
        raise ValueError(f"build_form {kind}: thickness {t} mm is under the casting wall {WALL_MIN}")

    nominal = float(size)
    for _ in range(6):  # walls are fixed, so the outline is re-drawn until the finished body has the asked size
        body, info = builder(nominal, t, **params)
        body = _without_dust(body)
        bb = np.asarray(body.bounding_box())
        got = float(max(bb[3] - bb[0], bb[4] - bb[1]))
        if abs(got - size) <= SIZE_TOL:
            break
        nominal *= size / got
    else:
        raise ValueError(f"build_form {kind}: the body came out {got:.2f} mm for size {size}")
    if (bodies := len(body.decompose())) != 1:
        raise ValueError(f"build_form {kind}: {bodies} bodies instead of one")

    shift = -(bb[:2] + bb[3:5]) / 2
    body = body.translate([float(shift[0]), float(shift[1]), 0])
    mesh = body.to_mesh()
    com = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts)).center_mass
    stone = info.pop("stone_xy")
    if stone is not None:
        stone = tuple(round(float(v), 3) for v in np.add(stone, shift))
    bb = np.asarray(body.bounding_box())
    info = {"kind": kind, "size": size, "thickness": t, "extent_mm": np.round(bb[3:] - bb[:3], 3).tolist(),
            "face_z": round(float(info.pop("face_z")), 3), "stone_xy": stone,
            "com_xy": [round(float(com[0]), 3), round(float(com[1]), 3)], **info}
    return Form(body, info)
