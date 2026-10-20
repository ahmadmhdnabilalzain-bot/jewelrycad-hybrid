"""Bracelets and bangles: line bracelets, station bracelets, bangles and cuffs.

Designer rules (`analysis/CONVENTIONS.md` §5, `analysis/pairs/GROUP_nonring.md` §3–§5, pairs glbr0013 / glbr0020 /
glbr0031, A1 notes for EE1/EE2, A2 notes for 91 and TAKIM 6):

- **Line bracelet:** the ordered length is reached by repeating ONE identical link, never by scaling it:
  N = round((L − clasp) / pitch). Links hinge with a tab through the next link's eye. Designers ship the eye
  line-to-line and fit it at the bench; the engine opens the eye so the tab clears it by ≥ 0.3 on every side.
  For casting the links are laid out flat in a grid (GLBR-0031: 3 columns), joints unassembled; an assembled
  preview is built to check every clearance.
- **Station bracelet:** the cast bar is fixed (GLBR-0020: 15 stones at a 3.99 pitch in rigid groups of 3 joined by
  rivet pivots, 60.2 mm); the wrist length only changes the bought chain: per side = (L − bar − clasp) / 2.
- **Bangle / cuff:** sized by the inner oval (EE1/EE2 medium 60.3 × 50.8; cuff gap 27.8, TAKIM 6). Hinged bangles
  split at the major axis: knuckles (findings.hinge_knuckles) at one end, a box-clasp seat at the other.

Frames: links run along +X, the stone table faces +Z, the bracelet's width is Y. Bangles: the oval lies in the
XZ plane, the band width runs along Y (the arm axis).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np

import findings as F
import seats as S
from export import Stone, _outline

CL = F.MIN_CLEARANCE

# GLBR-0031 (heavy princess tennis) and GLBR-0013 (light bar link), as ratios of the stone size s where they scale.
STYLES = {
    "box_tab": {  # glbr0031 §3–§4, 5.0 princess
        "source": "GLBR-0031",
        "frame_along": 5.07 / 5.0, "frame_across": 5.85 / 5.0, "frame_t": 1.2,
        "seat_open": 3.9 / 5.0,           # tapered opening 3.69–3.91 at the top
        "post": (1.07, 0.92), "post_at": (2.06 / 5.0, 2.56 / 5.0), "post_rise": 2.8 / 5.0, "post_base_z": -3.0,
        "bottom_frame_z": (-3.4, -2.6), "bottom_bar": 0.9,
        "block": (0.96, 2.13, 2.03), "block_at": 2.03 / 5.0, "hinge_z": -1.71,
        "tab": (1.00, 0.80), "tab_designer_len": 6.93, "overhang": 0.5,
        "pitch_designer": 5.3, "pitch_ratio": 5.3 / 5.0, "pitch_add": 0.0, "grid_cols": 3,  # pitch ≈ stone + 0.3
    },
    "bar": {  # glbr0013 §3–§4, 4.0 round
        "source": "GLBR-0013",
        "frame_along": 3.68 / 4.0, "frame_across": 3.68 / 4.0, "frame_t": 0.8,
        "seat_open": 2.09 / 4.0,
        "prong_ratio": 0.21, "prong_top_z": 4.2, "prongs": 4,
        "bottom_frame_z": (0.0, 0.8), "top_frame_z": (1.9, 2.7),
        "block": (1.2, 2.3, 2.6), "block_at": 1.70 / 4.0, "hinge_z": 1.55,
        "tab": (0.70, 0.65), "tab_designer_len": 8.13, "overhang": 0.0,  # past the eye the tab would enter the next basket
        "pitch_designer": 6.9, "pitch_ratio": 0.0, "pitch_add": 6.9, "grid_cols": 5,  # blocks at ±1.70 for every shape → one pitch  # pitch 6.5–7.3 (photo); 5 × 5 grid by shape family
    },
}


def _box(sx, sy, sz, c=(0, 0, 0)) -> m3d.Manifold:
    return m3d.Manifold.cube([sx, sy, sz], center=True).translate(list(map(float, c)))


def _prism(poly, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.extrude(m3d.CrossSection([np.asarray(poly, float)]), z1 - z0).translate([0, 0, z0])


def _ring2d(outline_outer, outline_inner, z0, z1) -> m3d.Manifold:
    cs = m3d.CrossSection([np.asarray(outline_outer, float)]) - m3d.CrossSection([np.asarray(outline_inner, float)])
    return m3d.Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])


def _union(parts) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean([p for p in parts if not p.is_empty()], m3d.OpType.Add)


@dataclass
class Link:
    """One line-bracelet link (metal) with its hinge parts and the measured key dimensions."""
    manifold: m3d.Manifold
    stone: Stone
    style: str
    pitch: float
    dims: dict
    notes: list = field(default_factory=list)


def prong_d(stone: float, shape: str = "round") -> float:
    """GROUP_nonring §3 / glbr0020 §7: round and square stones ≈ 0.21 × stone (0.84 at 4 round, 1.07 at 5
    princess); long fancies by their length: 0.50 at 3, 0.60 at 4, 0.70 at 5–6 (never more)."""
    if shape in ("round", "princess", "cushion", "asscher"):
        return float(np.clip(0.21 * stone, 0.5, 1.08))
    return float(np.clip(0.1 * stone + 0.2, 0.5, 0.7))


def line_link(stone_mm: float = 5.0, shape: str = "princess", style: str = "box_tab", karat: int = 18,
              stone_w: float | None = None) -> Link:
    """Build one link. The eye is opened to tab + 2 × 0.3 and its walls kept at ≥ the karat minimum wall; the tab
    is cut to reach 0.5 past the next link's eye (designers ship stock length and trim at the bench)."""
    st = STYLES[style]
    s, sw = stone_mm, stone_w or stone_mm
    wall = F.karat_value(0.5, "flat", karat)  # min.wall.18k.stuller 0.5 → 0.68 at 22k
    tw, tt = (F.karat_value(v, "round", karat) for v in st["tab"])
    eye_w, eye_h = tw + 2 * CL, tt + 2 * CL
    fa, fc = st["frame_along"] * s, st["frame_across"] * sw
    if style == "bar" and shape != "round":  # glbr0013 §6: fancy frame = stone − 0.3
        fa, fc = s - 0.3, sw - 0.3
    parts, notes = [], []
    outer = _outline(shape, fa, fc, 96)
    inner = _outline(shape, st["seat_open"] * s, st["seat_open"] * sw, 96)
    if style == "bar" and shape != "round":  # glbr0013 §3: fancy frames are 0.40–0.45 wide (oval 4.69 → 3.88)
        inner = _outline(shape, fa - 2 * 0.42, fc - 2 * 0.42, 96)
    # the frame gap is opened (bottom frame lowered) so the tab passes between the frames with ≥ 0.3 everywhere
    gap_extra = 0.0
    if style == "box_tab":
        ft = F.karat_value(st["frame_t"], "flat", karat)
        z0, z1 = st["bottom_frame_z"]
        gap_extra = max(0.0, eye_h - (-ft - z1))
        z0, z1 = z0 - gap_extra, z1 - gap_extra
        parts.append(_ring2d(outer, inner, -ft, 0.0))
        pw, pd = (F.karat_value(v, "round", karat) for v in st["post"])
        px, py = st["post_at"][0] * s, st["post_at"][1] * sw
        rise = st["post_rise"] * s
        base = st["post_base_z"] - gap_extra
        for sx in (-1, 1):
            for sy in (-1, 1):
                parts.append(_box(pd, pw, rise - base, (sx * px, sy * py, (rise + base) / 2)))
        bo = np.array([[-px - pd / 2, -py - pw / 2], [px + pd / 2, -py - pw / 2], [px + pd / 2, py + pw / 2],
                       [-px - pd / 2, py + pw / 2]])
        b = st["bottom_bar"]
        bi = bo * np.array([(px + pd / 2 - b) / (px + pd / 2), (py + pw / 2 - b) / (py + pw / 2)])
        parts.append(_ring2d(bo, bi, z0, z1))
        top_z, bot_z = -ft, z1
    else:
        z0, z1 = st["bottom_frame_z"]
        t0, t1 = st["top_frame_z"]
        ft = F.karat_value(st["frame_t"], "flat", karat)
        gap_extra = max(0.0, eye_h - (t0 - (z0 + ft)))
        t0 += gap_extra  # raise the top frame and the prongs
        parts.append(_ring2d(outer, inner, t0, t0 + ft))
        parts.append(_ring2d(outline_scale(outer, 0.85), outline_scale(inner, 0.85), z0, z0 + ft))
        pdia = F.karat_value(prong_d(s, shape), "round", karat)
        n = st["prongs"]
        for a in np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n:
            x, y = s / 2 * math.cos(a), sw / 2 * math.sin(a)  # on the girdle: 0013 round 4.0 → (±1.41, ±1.41)
            p = F.to_manifold(S.prong(pdia, st["prong_top_z"] + gap_extra - (t0 + ft), (t0 + ft) - z0, "straight"))
            parts.append(p.translate([x, y, t0 + ft]))
        top_z, bot_z = t0, z0 + ft
    if gap_extra > 0:
        notes.append(f"frame gap opened by {gap_extra:.2f} so the tab clears both frames by ≥ {CL}")
    # hinge: the axis halfway between the frames, eye on −X, tab block and tab on +X
    hz = (top_z + bot_z) / 2
    bx = st["block"][0]
    by = max(st["block"][1], eye_w + 2 * wall)
    bz = max(st["block"][2], eye_h + 2 * wall)
    at = st["block_at"] * s
    if style == "bar":  # glbr0013 census: blocks are rounded plates (4.1 mm³ in a 1.19 × 2.3 × 2.6 box)
        eye_block, tab_block = (_stadium_x(bx, by, bz).translate([sx * at, 0, hz]) for sx in (-1, 1))
    else:
        eye_block = _box(bx, by, bz, (-at, 0, hz))
        tab_block = _box(bx, by, bz, (at, 0, hz))
    body = _union(parts + [eye_block, tab_block])
    eye_hole = _box(bx + 0.2, eye_w, eye_h, (-at, 0, hz))
    body = body - eye_hole
    # pitch: designer pitch, but never so short that neighbouring links come within 0.3 of each other
    # pitch: the designer's, grown only if neighbouring links would come within 0.3 (they must flex, never fuse).
    # The tab runs from the +X block to `overhang` past the far face of the next link's eye (designers ship
    # stock length and trim at the bench; the overhang is what is left to bend or peen).
    pitch = max(st["pitch_ratio"] * s + st["pitch_add"], fa + CL)
    x_from = at + bx / 2
    for _ in range(40):
        x_to = pitch - at + bx / 2 + st["overhang"]
        tab = _box(x_to - x_from + 0.2, tw, tt, ((x_from - 0.2 + x_to) / 2, 0, hz))
        link = body + tab
        g = F.min_gap(link, link.translate([pitch, 0, 0]), 2.0)
        if g >= CL - 1e-4:
            break
        pitch = round(pitch + max(0.02, CL - g), 3)
    else:
        notes.append(f"link-to-link gap {g:.3f} < {CL}")
    dims = {"stone": (s, sw), "shape": shape, "frame": (round(fa, 3), round(fc, 3)), "pitch": round(pitch, 3),
            "tab": (tw, tt), "eye": (round(eye_w, 3), round(eye_h, 3)), "block": (bx, round(by, 3), round(bz, 3)),
            "block_at": round(at, 3), "hinge_z": round(hz, 3), "tab_len": round(x_to - x_from, 3), "frame_gap_extra": round(gap_extra, 3),
            "volume_mm3": round(link.volume(), 3)}
    return Link(link, Stone(shape, (s, sw) if shape != "round" else (s,), (0, 0, 0.3)), style, pitch, dims, notes)


def _stadium_x(lx, wy, hz) -> m3d.Manifold:
    """Plate of thickness lx along X whose YZ outline is a stadium wy × hz (round ends top and bottom)."""
    r = wy / 2
    body = m3d.CrossSection.square([wy, max(hz - 2 * r, 0.01)], center=True)
    ends = [m3d.CrossSection.circle(r, 48).translate([0, sz * (hz / 2 - r)]) for sz in (-1, 1)]
    cs = m3d.CrossSection.batch_boolean([body] + ends, m3d.OpType.Add)
    return m3d.Manifold.extrude(cs, lx).translate([0, 0, -lx / 2]).rotate([0, 90, 0]).rotate([90, 0, 0]) \
        .rotate([0, 0, 0])


def outline_scale(o, f):
    return np.asarray(o) * f


def link_clearances(link: Link) -> dict:
    """Assembled two-link check: the tab of link i in the eye of link i+1. Returns the smallest gap between the two
    links (must be ≥ 0.3 so they flex and never fuse) and the tab-to-eye gap."""
    a = link.manifold
    b = a.translate([link.pitch, 0, 0])
    return {"link_to_link": round(F.min_gap(a, b, 3.0), 3)}


@dataclass
class LineBracelet:
    link: Link
    n_links: int
    clasp: dict
    length_mm: float
    ordered_mm: float
    layout: list  # list of (name, manifold) laid out flat for casting
    notes: list = field(default_factory=list)

    @property
    def cast_parts(self):
        return self.layout

    def metal(self) -> m3d.Manifold:
        return _union([m for _, m in self.layout])


def line_bracelet(length_mm: float, stone_mm: float = 5.0, shape: str = "princess", style: str = "box_tab",
                  karat: int = 18, cols: int | None = None, stone_w: float | None = None,
                  cycle: list[tuple] | None = None) -> LineBracelet:
    """Line bracelet of the ordered length: N links + a stone-set box clasp, laid out flat in a grid.
    cycle: optional [(shape, L, W), ...] repeating stone sequence (GLBR-0013: oval, pear, emerald, heart, round);
    every family is one fixed link, the bracelet uses the largest family pitch for all of them."""
    fams = [line_link(L, sh, style, karat, W) for sh, L, W in cycle] if cycle else [line_link(stone_mm, shape, style, karat, stone_w)]
    pitch = max(f.pitch for f in fams)
    if any(f.pitch != pitch for f in fams):  # rebuild the shorter-pitch families so their tabs reach the next eye
        fams = [_with_pitch(f, pitch, style, karat) for f in fams]
    link = fams[0]
    bbs = [f.manifold.bounding_box() for f in fams]
    width = max(b[4] - b[1] for b in bbs)
    height = max(b[5] - b[2] for b in bbs)
    clasp = F.box_clasp(width - F.RULES["box_width_add"], karat, height=max(2.9, height - 2.0))
    # assembled clasp length along the bracelet: box + tongue cover + clearance
    L_box = clasp["dims"]["box"][0]
    clasp_len = L_box + clasp["dims"]["wall"] + 0.6 + CL
    n = max(1, round((length_mm - clasp_len) / pitch))
    length = n * pitch + clasp_len
    # flat layout: grid of the links (GLBR-0031 3 columns, 0013 5 × 5), gaps ≥ 1.0 in X and ≥ 0.3 in Y
    cols = cols or STYLES[style]["grid_cols"]
    dx = max(b[3] - b[0] for b in bbs) + 1.0
    dy = width + CL
    layout = []
    for i in range(n):
        r, c = divmod(i, cols)
        layout.append((f"link_{i + 1:02d}", fams[i % len(fams)].manifold.translate([c * dx, r * dy, 0])))
    rows = math.ceil(n / cols)
    layout.append(("clasp_box", clasp["box"].manifold().translate([0, rows * dy + 2.0, 0])))
    layout.append(("clasp_tongue", clasp["tongue"].manifold().translate([L_box + 3.0, rows * dy + 2.0, 0])))
    notes = sorted({x for f in fams for x in f.notes}) + clasp["notes"]
    lb = LineBracelet(link, n, clasp, round(length, 2), length_mm, layout, notes)
    lb.families = fams
    return lb


def _with_pitch(link: Link, pitch: float, style: str, karat: int) -> Link:
    """Same link at a longer pitch (only the tab grows)."""
    st = dict(STYLES[style])
    st["pitch_ratio"], st["pitch_add"] = 0.0, pitch
    saved = STYLES[style]
    STYLES[style] = st
    try:
        s = link.stone.dims
        return line_link(s[0], link.stone.shape, style, karat, s[1])
    finally:
        STYLES[style] = saved


def assembled_preview(lb: LineBracelet, n: int = 3) -> list:
    """n links in their worn (straight) positions, for clearance checks and renders."""
    return [lb.link.manifold.translate([i * lb.link.pitch, 0, 0]) for i in range(n)]


# --- Station bracelet -------------------------------------------------------------------------------------

STATION = {  # glbr0020 §3–§4
    "pitch": 3.99, "group": 3, "tilt_deg": 35.0,
    "bottom_frame": (0.0, 0.8), "top_frame": (1.8, 2.6), "prong_top": 4.1, "frame_wall": 0.6,
    "bridge_d": 1.25, "bridge_z": 1.2, "bridge_len": 1.6,  # short bridges between neighbouring frames
    "eye_od": 2.5, "eye_t": 0.9, "eye_waist": 0.9, "eye_mouth": 1.13, "pin_d": 0.8, "pin_len": 1.0, "y_offset": 5.0,
    "end_overhang": 2.15,  # (60.2 − 15 × 3.99) / 2 of end prongs and terminal pins
}


def basket(shape: str, L: float, W: float, karat: int = 18) -> m3d.Manifold:
    """GLBR-0020 basket: bottom frame z 0–0.8 (light hole ≈ 0.5 × stone) + top frame z 1.8–2.6 (outer = stone,
    opening ≈ 0.6 × stone) + 3 (pear) or 4 prongs with ball tips to z 4.1."""
    st = STATION
    wall = F.karat_value(st["frame_wall"], "flat", karat)
    t0, t1 = st["top_frame"]
    b0, b1 = st["bottom_frame"]
    top = _ring2d(_outline(shape, L, W), _outline(shape, max(L - 2 * wall, 0.6 * L), max(W - 2 * wall, 0.55 * W)), t0, t1)
    bot = _ring2d(_outline(shape, 0.8 * L, 0.8 * W), _outline(shape, 0.5 * L, 0.4 * W), b0, b1)
    pdia = F.karat_value(prong_d(max(L, W), shape), "round", karat)
    n = 3 if shape == "pear" else 4
    o = _outline(shape, L, W, 360)
    angs = [0, 120, 240] if n == 3 else [45, 135, 225, 315]
    if shape in ("marquise", "pear"):
        angs = [0, 180, 90, 270] if shape == "marquise" else angs
    parts = [top, bot]
    for a in angs:
        x, y = o[int(a) % 360]
        k = 0.92
        p = F.to_manifold(S.prong(pdia, st["prong_top"] - b0, 0.0, "straight"))
        parts.append(p.translate([k * x, k * y, b0]))
    return _union(parts)


@dataclass
class StationBar:
    segments: list  # (name, manifold) in exploded casting layout
    bar_len: float
    chain_per_side: float
    dims: dict
    notes: list = field(default_factory=list)


def station_bar(stones: list[tuple], length_mm: float = 177.8, clasp_mm: float = 10.25, karat: int = 18) -> StationBar:
    """GLBR-0020: stones [(shape, L, W), ...] on a straight line at the 3.99 pitch, alternately tilted ±35°, fused
    by Ø1.25 bridges into rigid groups of 3. Neighbouring groups pivot on a rivet: an eye disc (OD 2.5, 0.9 thick,
    hourglass hole 0.90 waist / 1.13 mouths) on group i, a Ø0.80 pin hanging from an arm of group i+1 (bench-
    peened; the designer's 0.05 radial fit is kept because the segments are cast apart). Every other gap between
    segments is opened to ≥ 0.3 by spacing the groups apart. A terminal pin at each bar end takes the bought
    chain. Exploded layout: true X, alternate segments +5.00 in Y. The ordered length only changes the chain:
    per side (L − bar − clasp) / 2 (clasp default: Stuller lobster 10.25)."""
    st = STATION
    n = len(stones)
    pin_d = F.karat_value(st["pin_d"], "flat", karat)
    disc_t, disc_r = st["eye_t"], st["eye_od"] / 2
    groups = [list(range(i, min(i + st["group"], n))) for i in range(0, n, st["group"])]
    baskets = [basket(shape, L, W, karat).rotate([0, 0, (1 if i % 2 else -1) * st["tilt_deg"]])
               for i, (shape, L, W) in enumerate(stones)]

    def group_body(g, x0):
        xs = [x0 + k * st["pitch"] for k in range(len(g))]
        parts = [baskets[i].translate([xs[k], 0, 0]) for k, i in enumerate(g)]
        for xa, xb in zip(xs[:-1], xs[1:]):
            parts.append(_box(st["bridge_len"], st["bridge_d"], st["bridge_d"], ((xa + xb) / 2, 0, st["bridge_z"])))
        return _union(parts), xs

    # Groups left to right. Each rivet sits UNDER the bar at the boundary between two groups, so the baskets
    # keep their designer spacing: the eye disc (group i, z −1.2..−0.3) hangs from its last basket on a stem,
    # the pin rises through it from an arm of group i+1 (z −2.1..−1.5, 0.3 below the disc).
    dz = -(disc_t + CL)  # disc top 0.3 below the basket bottoms (z = 0)
    bodies, xs_all, joints, pins, nopin = [], [], [], [], []
    for gi, g in enumerate(groups):
        if gi == 0:
            body, xs = group_body(g, 0.0)
        else:
            prev, pxs = bodies[-1], xs_all[-1]
            sep = st["pitch"]
            for _ in range(80):
                body, xs = group_body(g, pxs[-1] + sep)
                xj = (pxs[-1] + xs[0]) / 2
                disc = m3d.Manifold.cylinder(disc_t, disc_r, disc_r, 64).translate([xj, 0, dz])
                # stem from the last basket to the disc rim, never over the rivet hole (the pin is peened there)
                x_a, x_b = sorted((pxs[-1], xj - math.copysign(st["eye_mouth"] / 2 + 0.35, xj - pxs[-1])))
                stem_i = _box(x_b - x_a, 1.0, -dz + 0.3, ((x_a + x_b) / 2, 0, dz / 2 + 0.15))
                arm_z = dz - CL - 0.6
                arm_j = _box(abs(xs[0] - xj) + disc_r, 1.0, 0.6, ((xj - disc_r / 2 + xs[0]) / 2 + disc_r / 4, 0, arm_z + 0.3))
                stem_j = _box(1.0, 1.0, -arm_z + 0.3, (xs[0], 0, arm_z / 2 + 0.15))
                a_side = prev + disc + stem_i
                b_side = body + arm_j + stem_j
                if F.min_gap(a_side, b_side, 2.0) >= CL - 1e-4:
                    break
                sep = round(sep + 0.1, 3)
            hole = _hourglass(st["eye_waist"], st["eye_mouth"], disc_t).translate([xj, 0, dz])
            bodies[-1] = prev + disc + stem_i - hole
            pin_z0 = arm_z + 0.5  # embedded 0.1 in the arm, flush with the top of the eye disc
            pin = m3d.Manifold.cylinder(dz + disc_t - pin_z0, pin_d / 2, pin_d / 2, 48).translate([xj, 0, pin_z0])
            pins.append(pin)
            body = body + arm_j + stem_j
            nopin.append(body)
            body = body + pin
            joints.append(xj)
        bodies.append(body)
        xs_all.append(xs)
    # terminal pins for the chain, 2.15 beyond the end stones (60.2 = 15 × 3.99 + 2 × 2.15)
    for gi, xe, xa in ((0, xs_all[0][0] - st["end_overhang"], xs_all[0][0]),
                       (len(bodies) - 1, xs_all[-1][-1] + st["end_overhang"], xs_all[-1][-1])):
        bodies[gi] = _union([bodies[gi], m3d.Manifold.cylinder(1.8, pin_d / 2, pin_d / 2, 48).translate([xe, 0, 0]),
                             _box(abs(xe - xa), 1.0, 0.8, ((xe + xa) / 2, 0, 0.4))])
    whole = _union(bodies)
    bb = whole.bounding_box()
    shift = -(bb[0] + bb[3]) / 2
    segs = [m.translate([shift, 0, 0]) for m in bodies]
    bar_len = bb[3] - bb[0]
    layout = [(f"segment_{i + 1}", s_.translate([0, st["y_offset"] * (i % 2), 0])) for i, s_ in enumerate(segs)]
    chain = (length_mm - bar_len - clasp_mm) / 2
    stone_pitches = np.diff(np.concatenate(xs_all))
    dims = {"stones": n, "groups": len(groups), "pitch": st["pitch"], "bar_len": round(bar_len, 2),
            "group_gap_pitch": [round(float(p), 2) for p in stone_pitches if abs(p - st["pitch"]) > 1e-6],
            "joints_x": [round(float(x + shift), 2) for x in joints], "pin_d": pin_d, "eye_waist": st["eye_waist"],
            "pin_radial_clearance": round((st["eye_waist"] - pin_d) / 2, 3),
            "assembled_segment_gaps": [round(F.min_gap(a, b.translate([shift, 0, 0]), 1.0), 3)
                                       for a, b in zip(segs[:-1], nopin)],
            "pin_in_eye_gaps": [round(F.min_gap(a, p.translate([shift, 0, 0]), 1.0), 3) for a, p in zip(segs[:-1], pins)]}
    notes = ["rivet pins are peened at the bench after casting (GLBR-0020); segments are cast apart, the pin "
             "fits its eye with the designer's 0.05 radial play; all other gaps ≥ 0.3"]
    return StationBar(layout, round(bar_len, 2), round(chain, 2), dims, notes)


def _hourglass(waist, mouth, t, n=48) -> m3d.Manifold:
    """Hourglass hole (countersunk both faces) on the z axis from z = −0.01 to t + 0.01."""
    pts = [(0, -0.01), (mouth / 2, -0.01), (waist / 2, t / 2), (mouth / 2, t + 0.01), (0, t + 0.01)]
    return m3d.Manifold.revolve(m3d.CrossSection([np.array(pts, float)]), n)


def station_chain(bar_len: float, length_mm: float, clasp_mm: float = 10.25) -> dict:
    """Chain metadata for a fixed cast bar or station part (chains are bought, never cast)."""
    per = (length_mm - bar_len - clasp_mm) / 2
    return {"item": "chain (bought)", "spec": f"2 × {per:.1f} mm (bar {bar_len:.1f} + lobster {clasp_mm} for "
            f"{length_mm:.1f} mm)", "per_side_mm": round(per, 1), "qty": 2, "ordered_length_mm": length_mm}


# --- Bangles and cuffs ------------------------------------------------------------------------------------

OVAL_M = (60.3, 50.8)  # EE1/EE2 medium oval inner (vs_bangle_oval_medium), TAKIM 6 59.8 × 51
ROUND_IDS = {"S": 60.3, "M": 66.7, "L": 69.9}  # Rio Grande round bangle IDs (vs_bangle_round)
CUFF_GAP = 27.8  # TAKIM 6 (vs_cuff_gap; allowed 25–35)


def ellipse_perimeter(a: float, b: float) -> float:
    h = ((a - b) / (a + b)) ** 2
    return math.pi * (a + b) * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))


def oval_for_wrist(wrist_mm: float | None = None, size: str | None = None) -> tuple[float, float]:
    """Inner oval (major, minor) keeping the designer's 60.3 × 50.8 aspect. The medium oval fits a 165 mm wrist
    (its perimeter 174.8 = wrist + 9.8 ease; hinged ovals open, so the hand does not have to pass). S/L are one
    ±6.35 mm (¼ in) wrist step."""
    if wrist_mm is None:
        wrist_mm = {"S": 158.65, "M": 165.0, "L": 171.35, None: 165.0}[size]
    target = wrist_mm + (ellipse_perimeter(OVAL_M[0] / 2, OVAL_M[1] / 2) - 165.0)
    k = target / ellipse_perimeter(OVAL_M[0] / 2, OVAL_M[1] / 2)
    return round(OVAL_M[0] * k, 2), round(OVAL_M[1] * k, 2)


def _oval(a, b, n=360):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[a * np.cos(t), b * np.sin(t)]


@dataclass
class Bangle:
    parts: list  # (name, manifold) cast parts
    dims: dict
    bought: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def bangle(inner: tuple[float, float] = OVAL_M, band_w: float = 10.5, thick: float = 1.6, kind: str = "hinged",
           karat: int = 18, open_back: bool = False, hinge_knuckles: int = 3) -> Bangle:
    """Oval band (inner exact, in the XZ plane, width along Y). kind: 'solid' (one closed band), 'cuff' (gap
    27.8 at the bottom, -Z), 'hinged' (two halves split at the major axis with ≥ 0.3 gaps, knuckles at +X, a
    box-clasp seat at −X). open_back: wrist side channelled out leaving 0.5 side walls (EE: U-channel)."""
    a, b = inner[0] / 2, inner[1] / 2
    t = F.karat_value(thick, "flat", karat)
    ring2d = (m3d.CrossSection([_oval(a, b)]).offset(t, m3d.JoinType.Round) - m3d.CrossSection([_oval(a, b)]))
    band = m3d.Manifold.extrude(ring2d, band_w).translate([0, 0, -band_w / 2]).rotate([90, 0, 0])  # XZ plane, Y width
    if open_back:
        side = F.karat_value(0.5, "flat", karat)
        ch2d = (m3d.CrossSection([_oval(a, b)]).offset(t - side, m3d.JoinType.Round)
                - m3d.CrossSection([_oval(a, b)]).offset(-1.0, m3d.JoinType.Round))
        ch = m3d.Manifold.extrude(ch2d, band_w - 2 * side).translate([0, 0, -(band_w - 2 * side) / 2]).rotate([90, 0, 0])
        band = band - ch
    dims = {"inner": (round(2 * a, 2), round(2 * b, 2)), "band_w": band_w, "thick": t, "kind": kind,
            "inner_perimeter": round(ellipse_perimeter(a, b), 1)}
    bought, notes = [], []
    if kind == "solid":
        return Bangle([("bangle", band)], dims)
    if kind == "cuff":
        cut = _box(CUFF_GAP, band_w + 2, 2 * t + 4, (0, 0, -b - t / 2))
        dims["gap"] = CUFF_GAP
        return Bangle([("cuff", band - cut)], dims)
    # hinged: split at z = 0 with a 0.3 gap, knuckles at +X, box clasp at −X
    big = 4 * (a + b + 10)
    top = band ^ _box(big, big, big, (0, 0, big / 2 + CL / 2))
    bot = band ^ _box(big, big, big, (0, 0, -big / 2 - CL / 2))
    leaf_a, leaf_b, pin = F.hinge_knuckles(band_w - 1.0, hinge_knuckles, karat)
    od = leaf_a.dims["od"]
    hx = a + t + od / 2 - 0.6  # knuckle axis just outside the band end, overlapping it by 0.6
    place = lambda m: m.rotate([0, 0, 90]).translate([hx, 0, 0])  # noqa: E731  knuckles along Y (pin ∥ arm)
    ka, kb = place(leaf_a.manifold()), place(leaf_b.manifold())
    ca = place(F.knuckle_clearance_cutter(leaf_a))
    cb = place(F.knuckle_clearance_cutter(leaf_b))
    # each half carries its own knuckles and is cleared ≥ 0.3 around the other half's knuckles
    top = (top - cb) + ka
    bot = (bot - ca) + kb
    # clasp end: box on the bottom half (its length along −Z, opening up, height outward), tongue on the top half
    clasp = F.box_clasp(band_w - F.RULES["box_width_add"], karat, length=6.0, height=t + 1.6)
    L, W, H = clasp["dims"]["box"]
    to_end = lambda m: m.rotate([0, -90, 0]).translate([-a, 0, -L - CL / 2])  # noqa: E731  inner face flush
    box = to_end(clasp["box"].manifold())
    tongue = to_end(F.to_manifold(clasp["tongue_assembled"]))
    # replace the band end by the box, leaving 0.4 of band inside the box's closed end so they fuse
    env_box = _box(H + 2 * t, band_w + 2, L - 0.4, (-a - H / 2, 0, -(L - 0.4) / 2 - CL / 2))
    tb = tongue.bounding_box()
    env_tongue = _box(H + 2 * t, band_w + 2, tb[5] - CL / 2 - 0.4, (-a - H / 2, 0, (tb[5] - 0.4 + CL / 2) / 2))
    bot = (bot - env_box) + box
    top = (top - env_tongue) + tongue
    gap = F.min_gap(top, bot, 2.0)
    dims.update({"hinge": leaf_a.dims, "hinge_axis_x": round(hx, 3), "halves_gap": round(gap, 3),
                 "clasp_box": clasp["dims"]["box"]})
    if gap < CL - 1e-3:
        notes.append(f"halves gap {gap:.3f} < {CL}")
    bought.append(pin.bought)
    notes += clasp["notes"] + pin.notes
    return Bangle([("bangle_top", top), ("bangle_bottom", bot)], dims, bought, notes)


def layout_flat(parts: list, gap: float = 3.0) -> list:
    """Lay separate cast parts side by side along X with `gap` between bounding boxes (designer layouts)."""
    out, x = [], 0.0
    for name, m in parts:
        bb = m.bounding_box()
        out.append((name, m.translate([x - bb[0], 0, 0])))
        x += (bb[3] - bb[0]) + gap
    return out
