"""FULL-CAD track B (#289, analysis/FULL_CAD.md): the head and setting library, built as exact solids.

Every centre stone sits in a real seat: the gem body (standard cut proportions, seats.fancy_body) is cut out of the
finished head, so each claw carries a bearing notch under the girdle and a lip over the crown, and a bezel a conical
bearing under a straight lip. No stone floats and none is melted into metal.

    halo   halo_d=1.3: a ring of melee round any outline (claws or bezel inside), shared beads, one casting
    style  'prong'  basket head: round claws (and V-prongs on every point and corner), an upper gallery rail just
                    under the girdle, a base rail under the culet the claws stand on (the Matrix/Rhino "basket")
           'bezel'  a tapered wall round the girdle outline (base wall -> lip wall), a 0.3 bearing ledge, open back
    shape  any cut of seats.FANCY_SHAPES: round, oval, pear, marquise, cushion, princess, emerald, radiant,
           asscher, heart

Claw layouts (head-local x = the stone's length):
    round 4 (45 + 90k) or 6 · oval 4 or 6 · cushion 4 on the corners · princess / radiant / asscher / emerald a V-prong
    on each corner · pear a V on the point + 4 claws · marquise a V on each point + 4 claws · heart a V on the point
    + claws on both lobes and the cleft.

Gauges (CONVENTIONS §3, knowledge/expert/gold_production): claw Ø = seats.prong_diameter(W) scaled for the karat
(karat.scale_part, never under the designer floor 0.55); rails 0.8 high (CONVENTIONS "frames 0.8-1.3"), as wide as the
claw; bezel wall karat.part_minimum('bezel_wall') at least, 0.08 W on big stones, lip 0.6 x the base wall but never
under 0.3.

Head-local frame: girdle bottom on z = 0, table up +z, the stone's length along x, centred on its outline. `frame`
places it in the canonical ring frame (cad.types.FRAME: finger axis Y, head +Z); the default puts the girdle
`girdle_above_finger` over the bore top with the stone's length along the finger (north-south).
Tessellation: every circle is cut to the CAD standard (chord <= 0.005 mm, <= 5 deg; #280).

    p = HeadParams(shape='oval', L=8.0, W=6.0, prongs=4, id_mm=17.3)
    [part] = build(p)                 # Part(role='head', shape=Manifold, stones=[StonePlacement])
    Heads().fit(ref, region)          # the Component protocol: region from cad.intent (template head.prong_4 ...)
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import karat as K  # noqa: E402
import seats as S  # noqa: E402
from cad.types import Part, StonePlacement  # noqa: E402

CHORD_MM, ANGLE_DEG = 0.005, 5.0  # cad.types.CHORD_MM / ANGLE_DEG: the production tessellation (#280)
STYLES = ("prong", "bezel")
ID_US7 = 17.32  # the default order (launch gate: US 7)
V_SHAPES = {"princess", "radiant", "asscher", "emerald"}  # every corner on a V-prong
RULES = {
    "seat_fit": 0.02,       # mm on the girdle Ø between the stone and its seat (a setter's bearing, not a press fit)
    "rail_h": 0.8,          # gallery rail height (CONVENTIONS: frames 0.8-1.3 under a centre stone)
    "rail_w_ratio": 0.6,    # rail width = this x the claw Ø, never under 0.6 (the openwork rail floor, CONVENTIONS §2)
    "rail_w_min": 0.6,
    "rail_out": 0.05,       # the upper rail's outer edge this far outside the girdle: hidden under it from the top
    "rail_gap": 0.25,       # upper rail top this far under the girdle, as a fraction of the pavilion depth
    "base_scale": 0.55,     # base rail: the girdle outline scaled to this under the culet
    "base_drop": 0.3,       # base rail top this far under the culet
    "tip_over": 0.45,       # claw tip centre: girdle top + this x crown height (the lip over the crown edge)
    "v_len": 0.55,          # V-prong arms run this x the claw Ø along each side of the point
    "bezel_ledge": 0.3,     # bezel bearing: the opening under the girdle is the outline inset by this
    "bezel_lip": 0.5,       # bezel lip: girdle top + this x crown height
    "bezel_depth": 0.6,     # bezel wall reaches this x the pavilion depth under the girdle
    "bezel_wall_ratio": 0.08,  # bezel base wall on big stones, x W
    "bezel_lip_ratio": 0.6,    # lip wall = this x base wall (CONVENTIONS collet: 0.5 base -> 0.25-0.3 lip)
    "bezel_lip_min": 0.3,
    # halo (any outline): melee on a path offset from the centre's outermost metal, seated in a frame and held by
    # shared beads (seats.halo_head's rg168 rules: pitch stone + 0.05, beads overlap both girdles 0.2 x their Ø)
    "halo_clear": 0.15,     # melee girdle this far outside the centre claws / bezel wall in plan
    "halo_drop": 0.05,      # melee table this far under the centre girdle bottom
    "halo_rim": 0.35,       # frame metal outside the melee girdle (outline gauge 0.6-0.65 with the bead)
    "halo_floor": 0.15,     # frame bottom this far under the melee culet
    "halo_frame_min": 0.8,  # frame height at least (CONVENTIONS: frames 0.8-1.3 under a centre stone)
    "halo_bead_embed": 0.1, # bead pin foot this far into the frame top
}
CLAWS = {  # polar angles (deg) of round claws / V-prongs per cut and count; V on the outline's points and corners
    ("round", 4): ([45, 135, 225, 315], []), ("round", 6): ([30, 90, 150, 210, 270, 330], []),
    ("oval", 4): ([40, 140, 220, 320], []), ("oval", 6): ([0, 60, 120, 180, 240, 300], []),
    ("cushion", 4): ([45, 135, 225, 315], []),
    ("pear", 5): ([70, 155, 205, 290], [0]),
    ("marquise", 6): ([55, 125, 235, 305], [0, 180]), ("marquise", 2): ([], [0, 180]),
    ("heart", 4): ([115, 180, 245], [0]),
}


def segments(radius: float, sweep: float = 2 * math.pi) -> int:
    """Facets of an arc at the CAD standard: chord <= 0.005 mm and <= 5 deg (detail_metrics.segments)."""
    a = math.radians(ANGLE_DEG)
    if radius > CHORD_MM / 2:
        a = min(a, 2 * math.acos(1 - CHORD_MM / radius))
    return max(8, math.ceil(sweep / a))


def gem_dims(shape: str, L: float, W: float) -> dict:
    """Standard cut proportions in the head frame (girdle bottom z = 0): pavilion depth, girdle top, crown, table."""
    pav = S.pavilion_depth(shape, W)
    zt = S.GEM["girdle"] * W
    crown = W / 2 * (1 - S.GEM["table"]) * math.tan(math.radians(S.GEM["crown_deg"]))
    return {"pav": pav, "girdle_top": zt, "crown": crown, "table_z": zt + crown}


@dataclass
class HeadParams:
    style: str = "prong"
    shape: str = "round"
    L: float = 6.5                 # stone length (round: = W)
    W: float = 6.5                 # stone width
    prongs: int = 4
    karat: int = 18
    material: str = "diamond"
    prong_d: float | None = None   # None: seats.prong_diameter(W) for the karat
    rails: int = 2                 # prong: 0 none, 1 base rail only, 2 gallery + base
    bezel_wall: float | None = None
    id_mm: float | None = None     # the ring's finished ID: places the head on the bore top (default frame)
    girdle_above_finger: float | None = None
    length_axis: str = "finger"    # 'finger' (north-south) or 'across' (east-west): the ring axis the length follows
    frame: object = None           # 4x4 head-local -> ring frame; overrides id_mm / girdle_above_finger
    halo_d: float | None = None    # melee Ø of a halo round the centre (any outline); None: no halo
    halo_material: str | None = None  # None: the centre's material
    name: str = "centre_setting"
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.style not in STYLES:
            raise ValueError(f"head style {self.style!r} not in {STYLES}")
        if self.shape not in S.FANCY_SHAPES:
            raise ValueError(f"cut {self.shape!r} not in {S.FANCY_SHAPES}")
        if self.shape in ("round", "asscher"):
            self.L = self.W
        if self.L < self.W - 1e-9:
            self.L, self.W = self.W, self.L

    def claw_d(self) -> float:
        d = S.prong_diameter(self.W) if self.prong_d is None else self.prong_d
        return max(K.scale_part("prong", d, self.karat), K.part_minimum("prong", self.karat))

    def wall(self) -> float:
        w = self.bezel_wall if self.bezel_wall is not None else max(0.5, RULES["bezel_wall_ratio"] * self.W)
        return max(K.scale_part("bezel_wall", w, self.karat), K.part_minimum("bezel_wall", self.karat))


# --- geometry helpers (manifold3d, explicit facet counts) ---------------------------------------------------------
def _ball(c, r):
    return m3d.Manifold.sphere(r, segments(r)).translate(tuple(float(v) for v in c))


def _hull(*balls):
    return m3d.Manifold.batch_hull(list(balls))


def _outline(shape, L, W):
    """Girdle outline (n, 2) CCW at the CAD facet standard for its largest radius."""
    return S.stone_outline(shape, L, W, n=max(96, 4 * (segments(max(L, W) / 2) // 4)))


def _section(pts) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(pts, float).tolist()])


def _offset(cs: m3d.CrossSection, d: float) -> m3d.CrossSection:
    return cs.offset(d, m3d.JoinType.Round, 2.0, segments(max(abs(d), 0.05))) if d else cs


def _ring(cs_path: m3d.CrossSection, width: float, z_top: float, h: float) -> m3d.Manifold:
    """A rail: the band of `width` centred on the path outline, from z_top - h to z_top."""
    band = _offset(cs_path, width / 2) - _offset(cs_path, -width / 2)
    return m3d.Manifold.extrude(band, h).translate((0, 0, z_top - h))


def _arclen(p: np.ndarray) -> np.ndarray:
    seg = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
    return np.r_[0.0, np.cumsum(seg)]


def _at(p: np.ndarray, s: float):
    """Point and outward normal at arc length s along the closed CCW outline p."""
    cum = _arclen(p)
    s = s % cum[-1]
    i = int(np.searchsorted(cum, s, side="right") - 1)
    a, b = p[i], p[(i + 1) % len(p)]
    t = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-12)
    q = a + t * (b - a)
    def normal(u, v):  # CCW: the right-hand normal of the edge u -> v points out
        d = v - u
        return np.array([d[1], -d[0]]) / max(np.linalg.norm(d), 1e-12)
    n = normal(a, b)
    if t < 1e-6:  # on a vertex (a point or a corner): the bisector of its two edges
        n = n + normal(p[i - 1], a)
        n = n / max(np.linalg.norm(n), 1e-12)
    return q, n


def _polar_s(p: np.ndarray, deg: float) -> float:
    """Arc length of the outline point closest to the polar direction `deg` from the centre."""
    ang = np.degrees(np.arctan2(p[:, 1], p[:, 0])) % 360
    i = int(np.argmin(np.abs((ang - deg + 180) % 360 - 180)))
    return float(_arclen(p)[i])


def _corner_angles(p: np.ndarray, n: int = 4) -> list[float]:
    """Polar angles of the n sharpest turns of a faceted outline (princess/emerald corners: their chamfer mid)."""
    d = np.roll(p, -1, 0) - p
    h = np.arctan2(d[:, 1], d[:, 0])
    turn = np.abs((np.roll(h, -1) - h + np.pi) % (2 * np.pi) - np.pi)  # turn at vertex i+1
    quad = [[] for _ in range(4)]
    for i in np.argsort(-turn):
        v = p[(i + 1) % len(p)]
        quad[int(((math.degrees(math.atan2(v[1], v[0])) % 360) // 90))].append(v)
    out = []
    for q in quad[:n]:  # the corner of each quadrant: the mean of its two sharpest vertices (a chamfer's middle)
        v = np.mean(q[:2], axis=0)
        out.append(math.degrees(math.atan2(v[1], v[0])) % 360)
    return out


def claw_layout(shape: str, prongs: int) -> tuple[list[float], list[float]]:
    """(round-claw polar angles, V-prong polar angles) for a cut and a claw count."""
    if shape in V_SHAPES:
        return [], None  # V on every corner, found on the outline
    key = (shape, prongs)
    if key not in CLAWS:
        ok = sorted(n for s, n in CLAWS if s == shape)
        raise ValueError(f"{shape}: {prongs} claws not in the library ({ok})")
    return CLAWS[key]


def _polyline(cs: m3d.CrossSection) -> np.ndarray:
    """The outer contour of a cross-section, (n, 2) counter-clockwise."""
    p = max((np.asarray(q, float) for q in cs.to_polygons()), key=lambda q: abs(_area(q)))
    return p if _area(p) > 0 else p[::-1]


def _area(p):
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def stations(path: np.ndarray, pitch: float, step: float = 0.005) -> np.ndarray:
    """As many points as fit round the closed path with every neighbour (closing pair included) at least `pitch`
    apart in a straight line, spread evenly: the largest common chord, found by bisection. Starts on the +x point,
    so a symmetric outline gets a symmetric ring."""
    i0 = int(np.argmax(path[:, 0] - 1e-6 * np.abs(path[:, 1])))
    p = np.roll(path, -i0, 0)
    seg = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
    cum = np.r_[0.0, np.cumsum(seg)]
    s = np.arange(0.0, cum[-1], step)
    pc = np.vstack([p, p[:1]])
    dense = np.c_[np.interp(s, cum, pc[:, 0]), np.interp(s, cum, pc[:, 1])]

    def walk(c):
        out, j = [0], 0
        while True:
            d = np.linalg.norm(dense[j + 1:] - dense[j], axis=1)
            nxt = np.nonzero(d >= c)[0]
            if not len(nxt):
                return out
            j += int(nxt[0]) + 1
            out.append(j)

    def fits(c, n):
        w = walk(c)
        return len(w) >= n and np.linalg.norm(dense[w[n - 1]] - dense[0]) >= c

    w = walk(pitch)
    n = len(w) if np.linalg.norm(dense[w[-1]] - dense[0]) >= pitch else len(w) - 1
    if n < 3:
        raise ValueError(f"no halo fits: path {cum[-1]:.2f} mm for a pitch of {pitch}")
    lo, hi = pitch, cum[-1] / n * 1.05
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fits(mid, n) else (lo, mid)
    return dense[walk(lo)[:n]]


# --- builders ----------------------------------------------------------------------------------------------------
def _prong_head(p: HeadParams):
    g = gem_dims(p.shape, p.L, p.W)
    pd = p.claw_d()
    r = pd / 2
    out = _outline(p.shape, p.L, p.W)
    lean = pd / 6                                  # claw centre outside the girdle: it overlaps the girdle by pd / 3
    z_tip = g["girdle_top"] + RULES["tip_over"] * g["crown"]
    rail_top = -RULES["rail_gap"] * g["pav"]
    base_top = -g["pav"] - RULES["base_drop"]
    rh = RULES["rail_h"]
    rw = max(RULES["rail_w_min"], RULES["rail_w_ratio"] * pd)
    sb = RULES["base_scale"]
    path = _offset(_section(out), lean)                       # the claws' centre line: the base rail follows it
    under = _offset(_section(out), RULES["rail_out"] - rw / 2)  # the gallery rail: under the girdle, not round it
    solids, claws = [], []

    def leg(top_xy, rr):  # from the girdle point down to the base rail, under the claw
        b = np.asarray(top_xy) * sb
        return _hull(_ball((*top_xy, 0.0), rr), _ball((*b, base_top - rh / 2), rr))

    rounds, vees = claw_layout(p.shape, p.prongs)
    if vees is None:
        vees = _corner_angles(out)
    total = _arclen(out)[-1]
    for deg in rounds:
        q, n = _at(out, _polar_s(out, deg))
        c = q + n * lean
        solids += [_hull(_ball((*c, 0.0), r), _ball((*c, z_tip), r * S.RULES["prong_taper_ratio"])), leg(c, r)]
        claws.append({"kind": "claw", "deg": deg, "xy": c.tolist()})
    for deg in vees:  # a chevron over the point: two arms along its sides, a leg under the apex
        s0 = _polar_s(out, deg)
        arm = RULES["v_len"] * pd + pd / 2
        apex, na = _at(out, s0)
        a = apex + na * lean
        ends = []
        for s in (s0 - arm, s0 + arm):
            q, n = _at(out, s % total)
            ends.append(q + n * lean)
        for e in ends:
            solids.append(_hull(_ball((*a, 0.0), r), _ball((*a, z_tip), r * 0.9), _ball((*e, 0.0), r * 0.9),
                                _ball((*e, z_tip), r * 0.8)))
        solids.append(leg(a, r * 1.1))
        claws.append({"kind": "v", "deg": deg, "xy": a.tolist(), "arms": [e.tolist() for e in ends]})
    if p.rails >= 2:
        solids.append(_ring(under, rw, rail_top, rh))
    if p.rails >= 1:
        solids.append(_ring(path.scale((sb, sb)), rw, base_top + rh / 2, rh))
    metal = m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
    meta = {"claw_d": pd, "claws": claws, "z_tip": z_tip, "rail_h": rh, "rail_w": rw, "rail_top": rail_top,
            "base_top": base_top + rh / 2, "bottom_z": base_top - rh / 2, "setting": "prong"}
    return metal, meta, g


def _bezel(p: HeadParams):
    g = gem_dims(p.shape, p.L, p.W)
    t0 = p.wall()
    t1 = max(RULES["bezel_lip_min"], RULES["bezel_lip_ratio"] * t0)
    cs = _section(_outline(p.shape, p.L, p.W))
    z_bot = -RULES["bezel_depth"] * g["pav"]
    z_top = g["girdle_top"] + RULES["bezel_lip"] * g["crown"]
    h = z_top - z_bot
    base, lip = _offset(cs, t0 + RULES["seat_fit"] / 2), _offset(cs, t1 + RULES["seat_fit"] / 2)
    (x0, y0, x1, y1), (u0, v0, u1, v1) = base.bounds(), lip.bounds()
    wall = m3d.Manifold.extrude(base, h, scale_top=((u1 - u0) / (x1 - x0), (v1 - v0) / (y1 - y0)))
    bore = m3d.Manifold.extrude(_offset(cs, RULES["seat_fit"] / 2), z_top + 1.0)          # over the bearing
    back = m3d.Manifold.extrude(_offset(cs, -RULES["bezel_ledge"]), h + 2.0).translate((0, 0, z_bot - 1.0))
    metal = wall.translate((0, 0, z_bot)) - bore - back
    meta = {"wall": t0, "lip_wall": t1, "bottom_z": z_bot, "top_z": z_top, "ledge": RULES["bezel_ledge"],
            "setting": "bezel"}
    return metal, meta, g


def _halo(p: HeadParams, meta: dict):
    """A ring of melee round the centre, on the centre's own outline offset outward (any cut: the path follows a
    pear's point and a princess's corners, rounded). Each melee sits in a seat in the halo frame with a light hole,
    held by shared bead pins at the half-pitch, inside and outside the ring, each over both neighbouring girdles.
    The frame runs from the centre's girdle outline (under it, clear of the pavilion) out past the outer beads, so
    the centre's claws and gallery rail and the halo are one casting. Returns (metal, cutters, melee, meta)."""
    m = float(p.halo_d)
    gm = gem_dims("round", m, m)
    out = _outline(p.shape, p.L, p.W)
    clear = (2 * meta["claw_d"] / 3) if meta["setting"] == "prong" else meta["wall"] + RULES["seat_fit"] / 2
    D = clear + RULES["halo_clear"] + m / 2
    path = _polyline(_offset(_section(out), D))
    xy = stations(path, S.pave_pitch(m))
    n = len(xy)
    bd = max(S.bead_diameter(m), K.part_minimum("pave_bead", p.karat) or 0.0)
    reach = m / 2 + bd / 2 - S.RULES["halo_bead_overlap"] * bd   # bead centre to each neighbour's centre
    z_table = -RULES["halo_drop"]
    zg = z_table - gm["table_z"]                                 # melee girdle bottom
    top = zg + gm["girdle_top"]                                  # frame top: the girdle flush with it
    bottom = min(zg - gm["pav"] - RULES["halo_floor"], top - RULES["halo_frame_min"])
    beads, t_max = [], 0.0
    for i in range(n):
        a, b = xy[i], xy[(i + 1) % n]
        u = (b - a) / np.linalg.norm(b - a)
        nrm = np.array([u[1], -u[0]])                             # CCW ring: the right-hand normal points out
        half = np.linalg.norm(b - a) / 2
        t = math.sqrt(max(reach ** 2 - half ** 2, 0.0))
        mid = (a + b) / 2
        if t < bd / 2:  # the gap is wider than two beads reach across: one bead in it
            beads.append(mid)
        else:
            beads += [mid + nrm * t, mid - nrm * t]
            t_max = max(t_max, t)
    rim = max(m / 2 + RULES["halo_rim"], t_max + bd / 2 + 0.05)
    frame = _offset(_section(out), D + rim) - _offset(_section(out), RULES["seat_fit"] / 2)
    solids = [m3d.Manifold.extrude(frame, top - bottom).translate((0, 0, bottom))]
    rb = bd / 2
    for c in beads:
        solids.append(_hull(_ball((*c, z_table - rb), rb), _ball((*c, top - RULES["halo_bead_embed"]), rb)))
    body = S.fancy_body("round", m, m, grow=RULES["seat_fit"])
    hr = S.RULES["hole_ratio"] * m / 2
    hole = m3d.Manifold.cylinder(zg - bottom + 0.2, hr, hr, segments(hr))
    cutters = [body.translate((*c, zg)) for c in xy] + [hole.translate((*c, bottom - 0.1)) for c in xy]
    melee = [{"xy": c.tolist(), "zg": zg} for c in xy]
    hmeta = {"halo_d": m, "halo_n": n, "halo_pitch": min(float(np.linalg.norm(xy[i] - xy[i - 1])) for i in range(n)),
             "halo_path_offset": D, "halo_bead_d": bd, "halo_beads": len(beads), "halo_top": top,
             "halo_bottom": bottom, "halo_rim": rim, "halo_z_table": z_table}
    return m3d.Manifold.batch_boolean(solids, m3d.OpType.Add), cutters, melee, hmeta


def head_frame(p: HeadParams) -> np.ndarray:
    """Head-local -> ring frame (finger axis Y, head +Z)."""
    if p.frame is not None:
        return np.asarray(p.frame, float)
    g = gem_dims(p.shape, p.L, p.W)
    if p.girdle_above_finger is not None:
        above = p.girdle_above_finger
    else:  # the head's own depth under the girdle + a 1.7 classic shank top (CONVENTIONS §2)
        under = g["pav"] + RULES["base_drop"] + RULES["rail_h"] if p.style == "prong" else RULES["bezel_depth"] * g["pav"]
        above = under + 1.7
    r_in = (p.id_mm or ID_US7) / 2
    x_axis = (0.0, 1.0, 0.0) if p.length_axis == "finger" else (1.0, 0.0, 0.0)
    return S.frame_at((0.0, 0.0, r_in + above), (0.0, 0.0, 1.0), x_axis)


def build(p: HeadParams) -> list[Part]:
    """The head as one Part: metal with the gem seated (its body cut out: a real seat), in the ring frame."""
    metal, meta, g = (_prong_head if p.style == "prong" else _bezel)(p)
    gem = S.fancy_body(p.shape, p.L, p.W, grow=RULES["seat_fit"])
    melee = []
    if p.halo_d:
        halo, cutters, melee, hmeta = _halo(p, meta)
        metal = (metal + halo) - m3d.Manifold.batch_boolean(cutters, m3d.OpType.Add)
        meta.update(hmeta)
    metal = metal - gem
    if metal.status().name != "NoError" or metal.is_empty():
        raise ValueError(f"{p.style} head for a {p.shape} {p.L}x{p.W}: not a solid ({metal.status()})")
    bodies = len(metal.decompose())
    f = head_frame(p)
    gc = f[:3, :3] @ [0, 0, g["girdle_top"] / 2] + f[:3, 3]
    stone = StonePlacement(p.shape, (p.W,) if p.shape in ("round", "asscher") else (p.L, p.W), tuple(gc),
                           tuple(f[:3, 2]), meta["setting"], None if p.shape == "round" else tuple(f[:3, 0]),
                           p.material, p.name)
    hg = gem_dims("round", p.halo_d, p.halo_d)["girdle_top"] / 2 if p.halo_d else 0.0
    halo = [StonePlacement("round", (p.halo_d,), tuple(f[:3, :3] @ [*h["xy"], h["zg"] + hg] + f[:3, 3]),
                           tuple(f[:3, 2]), "halo", None, p.halo_material or p.material, p.name) for h in melee]
    meta.update(gem=g, bodies=bodies, frame=f, shape=p.shape, size_mm=(p.L, p.W), karat=p.karat, style=p.style)
    return [Part(p.name, "head", S.place(metal, f), [stone] + halo, meta=meta)]


def local_gem(p: HeadParams) -> m3d.Manifold:
    """The stone body in the head frame (for checks and renders)."""
    return S.fancy_body(p.shape, p.L, p.W)


def local_melee(part: Part) -> list[m3d.Manifold]:
    """The halo stones' bodies in the head frame (girdle bottom on each placement's seat)."""
    m = part.meta.get("halo_d")
    if not m:
        return []
    body, hg = S.fancy_body("round", m, m), gem_dims("round", m, m)["girdle_top"] / 2
    inv = np.linalg.inv(part.meta["frame"])
    out = []
    for st in part.stones[1:]:
        c = inv[:3, :3] @ np.asarray(st.position) + inv[:3, 3]
        out.append(body.translate((float(c[0]), float(c[1]), float(c[2] - hg))))
    return out


class Heads:
    """The Component (cad.types) of track B: fit(ref, region) -> HeadParams, build(params) -> [Part]."""
    name = "heads"

    def fit(self, ref, region: dict) -> HeadParams:
        """From a cad.intent region ({template: 'head.prong_4' | 'head.bezel' ..., params, stones}) and the reference
        (finger size, karat). Sizes come from the reading (the intent's stones), never from the raw sketch."""
        tpl = region.get("template", "head.prong_4")
        prm = dict(region.get("params") or {})
        st = (region.get("stones") or [None])[0]
        shape = (getattr(st, "shape", None) or prm.get("shape") or "round").lower()
        size = tuple(getattr(st, "size_mm", None) or (prm.get("L", 6.5), prm.get("W", prm.get("L", 6.5))))
        L, W = (size[0], size[0]) if len(size) == 1 else (max(size[:2]), min(size[:2]))
        style = "bezel" if "bezel" in tpl else "prong"
        halo = prm.get("halo_d")
        if halo is None and "halo" in tpl:  # the reading's second stone is the halo melee, else a 1.3 mm melee
            mel = (region.get("stones") or [None, None])[1:2]
            ms = getattr(mel[0], "size_mm", None) if mel else None
            halo = float(ms[0]) if ms else 1.3
        n = int(prm.get("prongs") or (tpl.rsplit("_", 1)[1] if tpl.rsplit("_", 1)[-1].isdigit() else 0) or 0)
        if not n:
            n = {"pear": 5, "marquise": 6, "heart": 4}.get(shape, 4)
        return HeadParams(style=style, shape=shape if shape in S.FANCY_SHAPES else "round", L=L, W=W, prongs=n,
                          karat=getattr(ref, "karat", 18), material=getattr(st, "material", "diamond"),
                          id_mm=getattr(ref, "id_mm", None), girdle_above_finger=prm.get("girdle_above_finger"),
                          halo_d=halo,
                          name=region.get("element", "centre_setting"))

    def build(self, params) -> list[Part]:
        return build(params if isinstance(params, HeadParams) else HeadParams(**params))


def variants() -> list[HeadParams]:
    """The catalogue: every cut on its standard claw layout, plus the bezel of every cut (a 6.5 mm / 1 ct size)."""
    sizes = {"round": (6.5, 6.5), "oval": (8.0, 6.0), "pear": (9.0, 6.0), "marquise": (10.0, 5.0),
             "cushion": (6.5, 6.0), "princess": (5.5, 5.5), "emerald": (7.0, 5.0), "radiant": (7.0, 5.5),
             "asscher": (5.5, 5.5), "heart": (6.5, 6.5)}
    count = {"pear": 5, "marquise": 6, "heart": 4}
    out = []
    for shape, (L, W) in sizes.items():
        out.append(HeadParams("prong", shape, L, W, count.get(shape, 4)))
        if shape in ("round", "oval"):
            out.append(HeadParams("prong", shape, L, W, 6))
    out += [HeadParams("bezel", s, L, W) for s, (L, W) in sizes.items()]
    return out


__all__ = ["HeadParams", "Heads", "build", "claw_layout", "gem_dims", "head_frame", "local_gem", "local_melee",
           "segments", "stations", "variants", "replace"]
