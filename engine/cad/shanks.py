"""FULL-CAD track C (#290, analysis/FULL_CAD.md): the shank and band library, built as exact CadQuery / OCC solids.

Every style a photo can show, sized to the order's finger ID by construction (the bore is the path every section
is swept along, so the innermost metal sits exactly on r = ID / 2):

    plain      closed band (optionally open under a head: head_gap_deg)
    open       open C with a gap (between-the-finger, toi-et-moi): plain with head_gap_deg > 0
    split      one band at the bottom that splits into two arms toward the head (split_deg, split_gap)
    bypass     one strand over 360 + overlap_deg, its ends passing side by side with side clearance (>= 1.0)
    crossover  two strands from one band at the bottom, crossing once at the head, one over the other
    spiral     a coil of `turns` turns, pitch = width + row_gap (>= 0.4), ends at the head
    multirow   `rows` parallel bands joined at the head and the bottom by bars (W1)
    cuff       a wrist piece: an oval (aspect) with an opening (cuff_gap_mm), sized on the inner minor axis
    twist      a bypass twist (H6): one closed band whose shoulders meet the head offset along the finger, +-twist_mm,
               crossing over under the head (twist_y)
    eye        a wavy bypass framing an eye (H2): one strand over 360 deg + its two tips; at the head its passes stand
               eye_open apart and each tip sweeps across the opening into the other pass (eye_strand)

Profiles (sections): flat (rounded rectangle; every designer file), d, knife, euro, comfort, as in shank.py. Gauges
come from shank.FAMILIES (thin, classic, wide, openwork, pave) and are floors (CONVENTIONS §2, §4): T >= 1.0 for any
shank, every strand of a split / bypass / crossover / coil / multirow at least the family's gauge. Taper and shoulders:
the section is lofted smoothly from (width_bottom, thickness_bottom) at the bottom to (width_top, thickness_top) at
the head. Pavé: a row of real seats (girdle bore + pavilion cone + light hole) cut into the top of the band over
pave_deg, with one StonePlacement per seat.

Frame (the FULL_CAD contract, Ref): finger axis = Z, the finger hole centred on the origin, the head toward +Y, the
bottom of the shank at -Y. Units mm. Pure functions, deterministic, no network, no Tripo.

    params = fit(ref)                      # measure a reference ring (Tripo mesh) into ShankParams
    parts = build(params)                  # -> [Part(role='shank', shape=<OCC solid>, stones=[...])]
    mesh = to_mesh(parts[0].shape)         # watertight trimesh at chord 0.005 mm (for checks and export)
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shank as S  # noqa: E402  (the measurement and gauge rules this library is validated against)

try:  # the shared contract (track A writes engine/cad/types.py first)
    from cad.types import Part, StonePlacement  # type: ignore
except Exception:  # until it lands: the same fields, so callers do not change when it does
    @dataclass
    class StonePlacement:  # noqa: D101
        shape: str
        size_mm: float
        position: tuple
        direction: tuple
        setting: str = 'pave'

    @dataclass
    class Part:  # noqa: D101
        name: str
        role: str
        shape: object
        stones: list = field(default_factory=list)

STYLES = ('plain', 'open', 'split', 'bypass', 'crossover', 'spiral', 'multirow', 'cuff', 'twist', 'eye')
SIDE_CLEARANCE_MM = 1.0   # bypass: the ends pass side by side at least this far apart (shank.GAP_CONVENTIONS)
COIL_GAP_MM = 0.4         # coil / multirow: casting fill needs >= 0.4 between turns (CONVENTIONS §4)
CUFF_GAP_MM = (25.0, 35.0)
SEAT = dict(girdle=0.06, pavilion_deg=41.0, hole=0.4, spacing=0.05)  # pavé seat (CONVENTIONS §3): pitch = d + 0.05


@dataclass
class ShankParams:
    style: str = 'plain'
    id_mm: float = S.ring_size_to_id(us=7)
    family: str = 'classic'
    profile: str = 'flat'
    width_bottom: float | None = None
    thickness_bottom: float | None = None
    width_top: float | None = None
    thickness_top: float | None = None
    edge: float | None = None
    head_gap_deg: float = 0.0      # an opening at the head (plain / open / split / multirow)
    split_deg: float = 70.0        # split: the arms run this many degrees on each side of the head
    split_gap: float = 1.2         # split: axial clearance between the two arms at the head
    overlap_deg: float = 50.0      # bypass: how far the ends pass each other
    clearance: float = SIDE_CLEARANCE_MM
    turns: float = 2.0             # spiral
    rows: int = 3                  # multirow
    row_gap: float = 0.6           # spiral / multirow: clearance between turns / rows
    aspect: float = 60.3 / 50.8    # cuff: inner oval major / minor (the designer's medium oval)
    cuff_gap_mm: float = 27.8      # cuff: the opening (TAKIM 6)
    pave_mm: float | None = None   # pavé stone diameter (None: no pavé)
    pave_deg: float = 120.0        # pavé: the arc of the head side that carries stones
    twist_mm: float = 1.2          # twist: each shoulder's offset along the finger where it meets the head
    twist_deg: float = 15.0        # twist: the cross-over under the head runs +-this from the head
    fade_deg: float = 90.0         # twist: the offset fades back to the centre line by this angle from the head
    eye_open: float = 3.0          # eye: the opening between the two passes at the head (the head sits in it)
    eye_deg: float = 35.0          # eye: the opening's half length, from the head to where a tip meets the other pass
    wave_mm: float = 0.0           # eye: an extra S wave of the strand over the back (0: the bypass's own S)
    section: tuple | None = None   # plain / twist: measured (deg from the bottom, W, T) samples (a designer file's
    #                                profile, shank.FAMILIES aside): the band follows them (monotone cubic), not the
    #                                cosine taper; e.g. Stark's linear flare from 4.5 to 7.5 mm over 75 deg
    name: str = 'shank'

    def gauges(self):
        fam = S.FAMILIES[self.family]
        wb = fam['bottom'][0] if self.width_bottom is None else self.width_bottom
        tb = fam['bottom'][1] if self.thickness_bottom is None else self.thickness_bottom
        wt = (fam['top'][0] if self.width_bottom is None else wb) if self.width_top is None else self.width_top
        tt = (fam['top'][1] if self.thickness_bottom is None else tb) if self.thickness_top is None else self.thickness_top
        edge = fam['edge'] if self.edge is None else self.edge
        return wb, tb, wt, tt, edge


# ---------------------------------------------------------------------------------------------------------------
# Sections and sweeps
# ---------------------------------------------------------------------------------------------------------------
PROFILE_STEP_DEG = 3.0   # a section's facets turn at most this (the quality gate's printer bar is 5 deg)


def _round_corners(poly, r, step_deg=PROFILE_STEP_DEG, only=None, facets=None):
    """A closed polygon's corners rounded to radius r, each arc sampled every step_deg. OCC's fillet on the section
    wire swept into approximated surfaces that kink at every section: H1's flat band tessellated with 6.25 deg turns
    along its top, at any angular tolerance (the quality gate's detail check, 5 deg). only: the indices of the corners
    to round (default all). facets: {corner: facets of its arc}, raised here to what this section needs, so the sections
    of one band can share the counts of the finest."""
    if r <= 0:
        return poly
    P = np.asarray(poly, float)
    out = []
    for i in range(len(P)):
        p, a, b = P[i], P[i - 1], P[(i + 1) % len(P)]
        if only is not None and i not in only:
            out.append(tuple(p))
            continue
        u1, u2 = (a - p) / np.linalg.norm(a - p), (b - p) / np.linalg.norm(b - p)
        phi = math.acos(float(np.clip(u1 @ u2, -1.0, 1.0))) / 2  # half the corner's inside angle
        # never past the middle of a neighbouring segment (a short one beside a comfort fit's inner dome)
        rl = min(r, 0.5 * min(np.linalg.norm(a - p), np.linalg.norm(b - p)) * math.tan(phi))
        d = rl / math.tan(phi)
        c = p + (u1 + u2) / np.linalg.norm(u1 + u2) * rl / math.sin(phi)
        t1, t2 = p + u1 * d - c, p + u2 * d - c
        a1, turn = math.atan2(t1[1], t1[0]), math.pi - 2 * phi
        sgn = 1.0 if t1[0] * t2[1] - t1[1] * t2[0] > 0 else -1.0
        n = max(1, math.ceil(round(math.degrees(turn) / step_deg, 6)), (facets or {}).get(i, 1))
        if facets is not None:
            facets[i] = n
        out += [tuple(c + rl * np.array([math.cos(a1 + sgn * turn * k / n), math.sin(a1 + sgn * turn * k / n)]))
                for k in range(n + 1)]
    return out


def _profile_points(w, t, profile, edge, facets=None):
    """The section as (dr, da) points: dr radial from the bore (0 = the bore, innermost), da along the finger axis.
    Corner rounds are sampled into the polygon (_round_corners, facets too), so the second value (an OCC fillet radius) is 0."""
    if profile in ('flat', 'euro'):
        return _round_corners([(0, -w / 2), (t, -w / 2), (t, w / 2), (0, w / 2)], min(edge, 0.3 * min(w, t)), facets=facets), 0.0
    if profile == 'knife':
        ts = S.PROFILE['knife_side'] * t
        return _round_corners([(0, -w / 2), (ts, -w / 2), (t, 0), (ts, w / 2), (0, w / 2)], min(edge, 0.3 * ts), facets=facets), 0.0
    if profile in ('d', 'comfort'):
        ts = S.PROFILE['d_side'] * t
        dome = S.PROFILE['comfort_dome'] if profile == 'comfort' else 0.0
        # sampled by the normal's angle, 3 deg a facet: evenly spaced x left a faceted crease where the dome turns
        # into the side wall (W2's groove along the band); an even parameter angle still turned up to (w/2) / (t - ts)
        # x 4.5 deg there (the quality gate's detail check: H1's shank turn p95 6.1 > 5 deg)
        A, B = w / 2, max(t - ts, 1e-6)
        psi = np.linspace(math.pi, 0.0, 61)
        sc = np.sqrt((A * np.cos(psi)) ** 2 + (B * np.sin(psi)) ** 2)
        outer = [(ts + B * B * math.sin(p_) / s_, A * A * math.cos(p_) / s_) for p_, s_ in zip(psi, sc)]
        inner = [(dome * x * x, x * w / 2) for x in np.linspace(1.0, -1.0, 21)] if dome else [(0, w / 2), (0, -w / 2)]
        # the two corners at the bore rounded to the edge radius (the dome already meets the side walls tangentially):
        # left sharp, W1's and W2's D bands came out sharper than their intent's surface.edge_radius
        poly = outer + inner
        return _round_corners(poly, min(edge, 0.3 * min(w, ts)), only={len(outer), len(poly) - 1}, facets=facets), 0.0
    if profile == 'flat_court':  # flat outside, the comfort dome inside
        dome = S.PROFILE['comfort_dome']
        inner = [(dome * x * x, x * w / 2) for x in np.linspace(1.0, -1.0, 21)]
        poly = [(t, -w / 2), (t, w / 2)] + inner
        return _round_corners(poly, min(edge, 0.3 * min(w, t - dome)), only={0, 1, 2, len(poly) - 1}, facets=facets), 0.0
    raise ValueError(f'unknown profile {profile!r}; one of {S.SECTIONS}')


def _frames(P):
    """Per path point: the tangent, the radial direction (horizontal, away from the finger axis, normal to the
    tangent) and the side direction (in the section plane, along the finger axis as far as the path allows)."""
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    rad = np.c_[P[:, 0], P[:, 1], np.zeros(len(P))]
    rad /= np.linalg.norm(rad, axis=1, keepdims=True)
    side = np.cross(T, rad)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    rad = np.cross(side, T)
    return T, rad, side


def _sweep(P, widths, thicks, profile='flat', edge=0.15, n_sections=24, closed=False):
    """Sweep sections along the 3D path P (the bore line: each section's innermost edge sits on P), widths / thicks
    per path point. OCC pipe shell in binormal mode (binormal = the finger axis): the section never twists off the
    bore, so the inner surface is exactly the path's (a plain Frenet / corrected sweep rolled the sections of a
    climbing bypass 0.7 mm into the finger hole between the given sections)."""
    import cadquery as cq
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.gp import gp_Dir

    P = np.asarray(P, float)
    pts = [cq.Vector(*q) for q in (P[:-1] if closed else P)]
    path = cq.Wire.assembleEdges([cq.Edge.makeSpline(pts, periodic=closed)])
    _, rad, side = _frames(P)
    ps = BRepOffsetAPI_MakePipeShell(path.wrapped)
    ps.SetMode(gp_Dir(0, 0, 1))
    idx = np.unique(np.linspace(0, len(P) - (2 if closed else 1), n_sections).round().astype(int))
    for i in idx:
        poly, rnd = _profile_points(widths[i], thicks[i], profile, edge)
        q = [cq.Vector(*(P[i] + rad[i] * dr + side[i] * da)) for dr, da in poly]
        wire = cq.Wire.makePolygon(q, close=True)
        if rnd > 0:
            wire = wire.fillet(rnd)
        ps.Add(wire.wrapped, False, False)
    ps.Build()
    if not ps.IsDone():
        raise RuntimeError('OCC pipe shell failed')
    ps.MakeSolid()
    solid = cq.Solid(ps.Shape())
    if not solid.isValid():
        raise RuntimeError('the swept strand is not a valid solid')
    return solid


def _ring_path(r, deg, z=0.0, dr=0.0):
    """Points on the bore circle at angles deg (0 = the head, +Y; 180 = the bottom), axial z, radial lift dr."""
    a = np.radians(np.asarray(deg, float)) + math.pi / 2
    rr = r + np.broadcast_to(dr, np.shape(a))
    return np.c_[rr * np.cos(a), rr * np.sin(a), np.broadcast_to(z, np.shape(a))]


def _taper(deg, lo, hi):
    """Smooth cosine loft by the angle from the head: lo at the bottom (180), hi at the head (0)."""
    u = np.clip(np.abs(((np.asarray(deg, float) + 180) % 360) - 180) / 180.0, 0, 1)  # 0 head .. 1 bottom
    f = (1 + np.cos(math.pi * u)) / 2
    return lo + (hi - lo) * f


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _fuse(solids):
    """Union in manifold3d (a Manifold, as the twist / eye strands): OCC's fuzzy fuse of the arms into the band left
    open seams once the sections carried their sampled corner rounds (_round_corners), and took minutes."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import seats
    out = _union([seats.cq_to_manifold(s, 0.005, math.radians(5.0)) for s in solids])
    if out.status().name != 'NoError' or len(out.decompose()) != 1:
        raise RuntimeError('the shank parts did not fuse into one solid')
    return out


# ---------------------------------------------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------------------------------------------
def _plain(p, quiet=False):
    """shank.make_shank_solid in this library's frame. quiet: an internal sub-band (a split's or a crossover's
    bottom band, wider than one strand on purpose), so the family-range warning would only be noise."""
    import warnings

    import cadquery as cq
    wb, tb, wt, tt, edge = p.gauges()
    with warnings.catch_warnings():
        if quiet:
            warnings.simplefilter('ignore')
        solid = S.make_shank_solid(p.id_mm, p.family, wb, tb, wt, tt, p.head_gap_deg, edge, p.profile)
    # shank.py's frame (finger axis Y, head +Z) -> this library's (finger axis Z, head +Y): -90 deg about X
    return solid.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -90)


def _split(p):
    """A full-width band at the bottom; from split_deg on each side of the head it parts into two arms that reach
    the head side by side with split_gap between them (each arm half the band, never under the family gauge)."""
    wb, tb, wt, tt, edge = p.gauges()
    r = p.id_mm / 2
    arm_w = max(wt / 2, S.FAMILIES[p.family]['w'][0] / 2, S.MIN_T)
    off = (arm_w + p.split_gap) / 2
    band = _plain(replace(p, style='plain', head_gap_deg=2 * p.split_deg - 6,
                          width_top=wb, thickness_top=tb), quiet=True)
    end = p.head_gap_deg / 2
    parts = [band]
    for sgn in (-1, 1):            # the side of the head
        for zs in (-1, 1):         # the arm
            deg = np.linspace(sgn * (p.split_deg + 2), sgn * max(end, 0.5), 60)
            u = (p.split_deg + 2 - np.abs(deg)) / (p.split_deg + 2 - max(end, 0.5))  # 0 at the split .. 1 at the head
            z = zs * off * _smooth(u / 0.7)
            P = _ring_path(r, deg, z)
            w = np.full(len(P), arm_w)
            t = tb - 0.05 + (tt - tb + 0.05) * _smooth(u)  # starts just under the band's top, no coplanar faces
            parts.append(_sweep(P, w, t, p.profile, edge, n_sections=12))
    return _fuse(parts)


def _bypass(p):
    """One strand over 360 + overlap_deg: centred at the bottom, its ends passing each other beside the head with the
    side clearance (>= 1.0) between them. s = the angle from the bottom; the axial offset rises smoothly from 0 at the
    bottom to +-h over the overlap, so the two passes there sit 2h = end width + clearance apart."""
    wb, tb, wt, tt, edge = p.gauges()
    r = p.id_mm / 2
    h = (wt + max(p.clearance, SIDE_CLEARANCE_MM)) / 2
    L = 180 - p.overlap_deg / 2
    s = np.linspace(-(180 + p.overlap_deg / 2), 180 + p.overlap_deg / 2, 241)
    z = h * (2 * _smooth((s + L) / (2 * L)) - 1)
    deg = s + 180  # _ring_path: 0 = the head
    P = _ring_path(r, deg, z)
    return _sweep(P, _taper(deg, wb, wt), _taper(deg, tb, tt), p.profile, edge, n_sections=30)


def _crossover(p):
    """Two strands from one band at the bottom, crossing once at the head, one over the other. Strand A runs on the
    bore; strand B passes over it, lifted to sink 0.2 into A's top wherever the two overlap axially. On the sides the
    strands stand apart by the casting gap (>= 0.4). Each strand runs to 170 deg either side of the head and ends
    inside a short bottom band 0.2 wider and 0.03 thicker than the pair (a strand reaching the bottom would overlap its own other end,
    and OCC fuses a self-overlapping solid to nothing; coincident faces made the fuse non-manifold)."""
    wb, tb, wt, tt, edge = p.gauges()
    r = p.id_mm / 2
    w = max(wt / 2, S.MIN_T)
    k = math.sin(math.radians(85))
    h = (w + max(p.row_gap, COIL_GAP_MM)) / (2 * math.sin(math.radians(45)) / k)  # apart by the gap at +-90 deg
    deg = np.linspace(-170, 170, 205)  # 0 = the head
    band_w = 2 * h + w + 0.2
    # the short bottom band stands 0.03 proud of the strands (no coplanar tops where they end in it); the strands
    # keep the full gauge (pass bar C3: never under the 1.0 floor)
    out = [_plain(replace(p, style='plain', head_gap_deg=360 - 2 * 25, width_bottom=band_w, width_top=band_w,
                          thickness_bottom=tb + 0.03, thickness_top=tb + 0.03), quiet=True)]
    th_over = math.degrees(2 * math.asin(min(1.0, w * k / (2 * h))))  # |deg| under which the strands overlap
    for sgn in (1, -1):
        z = sgn * h * np.sin(np.radians(deg) / 2) / k
        lift = 0.0 if sgn > 0 else (tt - 0.2) * _smooth((th_over + 20 - np.abs(deg)) / 20)
        P = _ring_path(r, deg, z, lift)
        out.append(_sweep(P, np.full(len(P), w), _taper(deg, tb, tt), p.profile, edge, n_sections=30))
    return _fuse(out)


def _spiral(p):
    """A coil of `turns` turns, pitch = width + row_gap (row_gap >= 0.4), both ends at the head."""
    wb, tb, wt, tt, edge = p.gauges()
    r = p.id_mm / 2
    gap = max(p.row_gap, COIL_GAP_MM)
    pitch = wb + gap
    deg = np.linspace(0, 360 * p.turns, int(120 * p.turns) + 1)
    z = (deg / 360 - p.turns / 2) * pitch
    P = _ring_path(r, deg, z)
    return _sweep(P, np.full(len(P), wb), np.full(len(P), tb), p.profile, edge, n_sections=int(16 * p.turns))


def _multirow(p):
    """`rows` parallel bands (each the family gauge), row_gap apart, joined by a bar at the head and the bottom."""
    import cadquery as cq
    wb, tb, wt, tt, edge = p.gauges()
    gap = max(p.row_gap, COIL_GAP_MM)
    pitch = wb + gap
    out = []
    for k in range(p.rows):
        z = (k - (p.rows - 1) / 2) * pitch
        band = _plain(replace(p, style='plain', width_top=wb, thickness_top=tb), quiet=True)
        out.append(band.translate(cq.Vector(0, 0, z)))
    span = (p.rows - 1) * pitch + wb
    r = p.id_mm / 2
    for y in (1, -1):  # bars across the rows at the head (+Y) and the bottom (-Y), on the bore
        bar = cq.Solid.makeBox(1.2, tb * 0.9, span, cq.Vector(-0.6, 0, -span / 2))
        bar = bar.translate(cq.Vector(0, y * (r + 0.05) - (tb * 0.9 if y < 0 else 0), 0))
        out.append(bar)
    return _fuse(out)


def _cuff(p):
    """An oval of the given aspect, open by cuff_gap_mm at the head, sized on the inner minor axis (piece_size)."""
    wb, tb, wt, tt, edge = p.gauges()
    b = p.id_mm / 2
    a = b * p.aspect
    gap_half = math.degrees(math.asin(min(0.99, p.cuff_gap_mm / 2 / a)))   # the ends lie a sin(gap_half) off x = 0
    deg = np.linspace(-180 + gap_half, 180 - gap_half, 241)  # 0 at the bottom .. the gap at the head
    th = np.radians(deg) - math.pi / 2
    P = np.c_[a * np.cos(th), b * np.sin(th), np.zeros(len(th))]
    w = _taper(deg + 180, wb, wt)                          # _taper counts from the head
    t = _taper(deg + 180, tb, tt)
    return _sweep(P, w, t, p.profile, edge, n_sections=30)


# ---------------------------------------------------------------------------------------------------------------
# Bypass paths (the plan's ring frame: theta from the head, y along the finger; FULL_CAD types.FRAME). These are the
# curves cad.intent writes into the design intent's elements and cad.plan sweeps, and the library's own 'twist' /
# 'eye' styles below sweep the same curves, so the catalogue and a job build one shape.
# ---------------------------------------------------------------------------------------------------------------
EYE_TIP_END = 0.92     # eye: a tip ends this fraction of the way across (its centre within 0.02 x the opening of the
#                        other pass's centre line, so its end face lies inside that pass)
EYE_TIP_W = 0.65       # eye: the tip tapers to this fraction of the pass's width (inside the other pass's width)
EYE_TIP_T = 0.06       # eye: and this much under its thickness (no coplanar top faces where they merge)
EYE_SHOULDER = 0.45    # eye: the shoulders meet the eye this fraction of h off the centre line (the S over the back)
EYE_BULGE = 1.6        # eye: each pass bows out to h over this x eye_deg each side of the head (a lens, not a rhomb)


def head_angle(theta):
    """The angle from the head, 0..180, of any theta (degrees, any turn)."""
    return np.abs(((np.asarray(theta, float) + 180.0) % 360.0) - 180.0)


def twist_y(theta, offset, twist_deg=15.0, fade_deg=90.0):
    """A bypass twist's axial offset (antisymmetric: y(-theta) = -y(theta)). Under the head the band crosses over on
    a half sine (steepest at the head, flat where it reaches +-offset at twist_deg, so the shoulders run straight
    off the head's sides), then fades back to the centre line by fade_deg (smoothstep): the bottom stays a plain
    band."""
    th = np.asarray(theta, float)
    a = head_angle(th)
    up = np.sin(0.5 * math.pi * np.clip(a / twist_deg, 0, 1))
    down = 1.0 - _smooth((a - twist_deg) / max(fade_deg - twist_deg, 1e-6))
    sgn = np.sign(((th + 180.0) % 360.0) - 180.0)
    return sgn * offset * np.where(a <= twist_deg, up, down)


def eye_strand(id_mm, wb, tb, wt, tt, eye_open=3.0, eye_deg=35.0, wave_mm=0.0, step_deg=2.5):
    """The eye bypass as one strand (H2): s from -(180 + E) to 180 + E (E = eye_deg x EYE_TIP_END), theta = s + 180,
    so it starts at its tip beside the head (theta -E), passes the head (theta 0) at y = +h, runs round the bottom,
    passes the head again (theta 360) at y = -h and ends at its other tip (theta 360 + E). h = (eye_open + wt) / 2.
    The S over the back: y = EYE_SHOULDER h sin(pi s / 360) (+ wave_mm sin(pi s / 180), zero at the bottom and the
    head), so each shoulder meets the eye off the centre line on its own side, and each pass bows out to h at the head
    (cos^2 over EYE_BULGE x eye_deg). Past the head each pass bends across the opening onto the other pass's centre
    line (smoothstep over eye_deg, tangent at both ends), tapering to EYE_TIP_W x its width: the opening between the
    passes is a lens, the eye, and its ends read as the two arms passing each other. Width and
    thickness loft from (wb, tb) at the bottom to (wt, tt) at the head (cosine). Returns the path dict (theta, w, t,
    y, r_in; mirror False)."""
    h = (eye_open + wt) / 2.0
    E = float(eye_deg)
    s_end = 180.0 + E * EYE_TIP_END
    n = int(round(2 * s_end / step_deg)) + 1
    s = np.linspace(-s_end, s_end, n)
    o, Eb = EYE_SHOULDER * h, EYE_BULGE * E

    def centre(s_):
        bump = np.cos(0.5 * math.pi * np.clip(head_angle(s_ + 180.0) / Eb, 0, 1)) ** 2
        return o * np.sin(math.pi * s_ / 360.0) + (h - o) * np.sign(s_) * bump + wave_mm * np.sin(math.pi * s_ / 180.0)
    base = centre(s)
    other = centre(s - 360.0 * np.sign(s))  # the other pass at the same theta (one turn away)
    k = _smooth(np.clip((np.abs(s) - 180.0) / E, 0.0, 1.0))
    y = base + k * (other - base)
    th = s + 180.0
    w = _taper(th, wb, wt) * (1.0 - (1.0 - EYE_TIP_W) * k)
    t = _taper(th, tb, tt) - EYE_TIP_T * k
    return {"theta": th.round(4).tolist(), "w": w.round(4).tolist(), "t": t.round(4).tolist(),
            "y": y.round(4).tolist(), "r_in": [id_mm / 2.0] * n, "mirror": False}


def flare_w(theta, w, head_w, start_deg, head_deg):
    """A shank that widens into its head (H1): from start_deg toward the head the width grows smoothly (smoothstep)
    from the band's own width there to head_w at head_deg, where it meets the head's underside; inside head_deg it
    stays head_w. Whatever the samples held toward the head (a sketch's head bulk) is replaced; beyond start_deg the
    band is unchanged."""
    th = np.asarray(theta, float)
    w = np.asarray(w, float)
    a = head_angle(th)
    w0 = float(np.interp(start_deg, a[np.argsort(a)], w[np.argsort(a)]))
    k = 1.0 - _smooth((a - head_deg) / max(start_deg - head_deg, 1e-6))
    return np.where(a < start_deg, w0 + (head_w - w0) * k, w)


PULL_UP_DEG = 30.0  # a cathedral's shoulders leave the finger this far from the head (pairs/ring021)


def pulled_up(theta, r_in, foot_deg, from_deg=PULL_UP_DEG):
    """The bore line of a band whose shoulders are pulled up into a high head: from from_deg they leave the finger along
    their tangents, straight up to the head's foot (foot_deg), an open arch beneath; under the foot the band is level."""
    a = np.maximum(head_angle(np.asarray(theta, float)), foot_deg)
    return np.asarray(r_in, float) / np.cos(np.radians(np.maximum(from_deg - a, 0.0)))


def path_points(path):
    """A ring-frame path dict -> points in this library's frame (finger axis Z, head +Y), as cad.plan's sweep maps
    them: (r sin theta, r cos theta, -y)."""
    th = np.radians(np.asarray(path["theta"], float))
    r = np.asarray(path["r_in"], float)
    return np.c_[r * np.sin(th), r * np.cos(th), -np.asarray(path["y"], float)]


SLIVER_MM3 = 1e-3  # a union's zero-volume specks (where two swept pieces overlap) are not metal anyone designed


def _union(parts):
    """manifold3d union of swept pieces, specks under SLIVER_MM3 dropped."""
    import manifold3d as m3d
    man = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]
    keep = [q for q in man.decompose() if q.volume() >= SLIVER_MM3]
    return m3d.Manifold.batch_boolean(keep, m3d.OpType.Add) if len(keep) > 1 else keep[0]


def sweep_path(path, profile="flat", edge=0.12, piece_deg=200.0, overlap_deg=10.0):
    """Sweep a (long) ring-frame path in pieces of <= piece_deg overlapping overlap_deg (OCC's pipe shell is reliable
    on gentle spines and never self-overlaps a piece), unioned in manifold3d. Returns a manifold3d Manifold."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import seats
    th = np.asarray(path["theta"], float)
    P = path_points(path)
    w, t = np.asarray(path["w"], float), np.asarray(path["t"], float)
    out, lo = [], th[0]
    while lo < th[-1] - 1e-6:
        hi = min(th[-1], lo + piece_deg)
        sel = (th >= lo - (overlap_deg if out else 0) - 1e-6) & (th <= hi + 1e-6)
        so = _sweep(P[sel], w[sel], t[sel], profile, edge, n_sections=min(int(sel.sum()), 48))
        out.append(seats.cq_to_manifold(so, 0.005, math.radians(5.0)))
        lo = hi
    man = _union(out)
    if man.status().name != "NoError" or len(man.decompose()) != 1:
        raise RuntimeError("the swept strand is not one solid")
    return man


def section_wt(p, theta):
    """W and T at theta (from the head): the measured section samples when given (symmetric about the head-bottom
    line; monotone cubic, so no overshoot between samples), else the cosine taper between the gauges."""
    wb, tb, wt, tt, _ = p.gauges()
    if not p.section:
        return _taper(theta, wb, wt), _taper(theta, tb, tt)
    from scipy.interpolate import PchipInterpolator
    sec = np.asarray(sorted(p.section), float)
    b = 180.0 - head_angle(theta)  # degrees from the bottom, 0..180
    return PchipInterpolator(sec[:, 0], sec[:, 1], extrapolate=True)(b), \
        PchipInterpolator(sec[:, 0], sec[:, 2], extrapolate=True)(b)


def _twist(p):
    """A closed band (a bypass twist, or a plain band on measured sections): two open sweeps, through the head
    (-100..100) and through the bottom (80..280), overlapping 20 deg each side, as cad.plan builds a closed band;
    unioned."""
    edge = p.gauges()[4]
    halves = []
    for lo, hi in ((-100.0, 100.0), (80.0, 280.0)):
        th = np.arange(lo, hi + 1e-9, 2.5)
        w, t = section_wt(p, th)
        y = twist_y(th, p.twist_mm, p.twist_deg, p.fade_deg) if p.style == 'twist' else np.zeros(len(th))
        seg = {"theta": th, "w": w, "t": t, "y": y, "r_in": np.full(len(th), p.id_mm / 2)}
        halves.append(sweep_path(seg, p.profile, edge, piece_deg=400.0))
    return _union(halves)


def _eye(p):
    """The eye bypass: the strand swept in two halves (each holds one tip and the pass that tip does NOT run into,
    so no piece overlaps itself), unioned."""
    wb, tb, wt, tt, edge = p.gauges()
    path = eye_strand(p.id_mm, wb, tb, wt, tt, p.eye_open, p.eye_deg, p.wave_mm)
    th = np.asarray(path["theta"], float)
    halves = []
    for sel in (th <= 190.0, th >= 170.0):
        seg = {k: (np.asarray(v)[sel] if isinstance(v, list) else v) for k, v in path.items()}
        halves.append(sweep_path(seg, p.profile, edge, piece_deg=130.0))
    return _union(halves)


# ---------------------------------------------------------------------------------------------------------------
# Shoulders that rise into the head (the coordinator's W3 / H1 / H6 brief: in every photo the shoulders rise to the
# halo's or the gallery's underside; no gap and no post shows between the band and the head)
# ---------------------------------------------------------------------------------------------------------------
RISE_SINK_MM = 0.25    # the risen shoulder sinks this far into the head's underside, so the two fuse as one body
RISE_MAX_MM = 2.5      # a head higher than this over the band is a cathedral's job (arches), not a shoulder's
RISE_BLEND_DEG = 14.0  # past the head's edge the shoulder falls back to the band's own thickness over this arc
RISE_INNER_DEG = 4.0   # ... and inward of it (under the stone) over this arc
RISE_SMOOTH_DEG = 1.5  # the lift is smoothed over this
RISE_LEVEL_PCT = 25.0  # the plateau: this percentile of the measured gaps (the head's low edge, not one low bead)
RISE_OUTLIER_MM = 0.6  # gaps more than this over their median are grazing hits on the head's outer wall, dropped


def shoulder_rise(theta, t, gap, sink=RISE_SINK_MM, max_rise=RISE_MAX_MM, blend_deg=RISE_BLEND_DEG,
                  inner_deg=RISE_INNER_DEG, cap=None, fill=False):
    """The band's thickness with its shoulders risen to the head. theta: degrees from the head (0..180, ascending,
    evenly spaced); t: the band's thickness there; gap: the measured height from the band's top up to the head's
    metal (NaN where none is over the band: the notch, the open basket under the stone, past the head).
    The shoulder rises where the head's metal is within max_rise, as one plateau at the head's low edge (the
    RISE_LEVEL_PCT percentile of the gaps, outliers dropped) plus sink, across holes between hits (two claws); outward of the head's last reach the rise falls back to t over blend_deg, inward of its first
    reach over inner_deg (the space under the stone stays open: a seat cutter would carve whatever filled it). The
    lift is smoothed and never rises again away from the head: one clean slope. Never thinner than t. cap: per theta,
    the most the shoulder may rise (NaN: no limit), so it stops short of a stone hanging below the head's metal.
    fill: the head's plate closes the space under the stone, so the plateau runs on right through it.
    Returns (t_new, reach_deg) with reach_deg None when the head is nowhere within reach."""
    th = np.asarray(theta, float)
    t = np.asarray(t, float)
    g = np.asarray(gap, float)
    ok = np.isfinite(g) & (g <= max_rise)
    if not ok.any():
        return t.copy(), None
    step = float(np.median(np.diff(th))) if len(th) > 1 else 1.0
    # the head's underside is not flat (a halo's rim hangs lower than its plate between the stones; a ray grazing the
    # rim's outer wall reads far higher): the shoulder rises as one plateau to the head's low edge, outliers dropped
    ok &= g <= float(np.median(g[ok])) + RISE_OUTLIER_MM
    a_h, a_0 = float(th[ok].max()), float(th[ok].min())
    level = float(np.percentile(g[ok], RISE_LEVEL_PCT)) + sink
    lift = np.zeros(len(th))
    lift[(th >= a_0) & (th <= a_h)] = level
    edge_hi = edge_lo = level
    out = th > a_h
    lift[out] = edge_hi * (1.0 - _smooth((th[out] - a_h) / blend_deg))
    inn = th < a_0
    lift[inn] = edge_lo * (1.0 if fill else 1.0 - _smooth((a_0 - th[inn]) / inner_deg))
    from scipy.ndimage import gaussian_filter1d
    lift = gaussian_filter1d(lift, RISE_SMOOTH_DEG / step, mode="nearest")
    k = int(np.argmax(lift))
    lift[k:] = np.minimum.accumulate(lift[k:])  # one slope down from the highest point, away from the head
    if cap is not None:
        c = np.asarray(cap, float)
        lift = np.where(np.isfinite(c), np.minimum(lift, c), lift)
    return t + np.maximum(lift, 0.0), a_h


BUILDERS = {'plain': _plain, 'open': _plain, 'split': _split, 'bypass': _bypass, 'crossover': _crossover,
            'spiral': _spiral, 'multirow': _multirow, 'cuff': _cuff, 'twist': _twist, 'eye': _eye}


# ---------------------------------------------------------------------------------------------------------------
# Pavé
# ---------------------------------------------------------------------------------------------------------------
def _pave(solid, p):
    """Real seats in a row along the top of the band over pave_deg (centred on the head): girdle bore, pavilion
    cone (41 deg), light hole to the bore; one StonePlacement each. The band must be >= the stone + 2 x 0.3."""
    import cadquery as cq
    d = p.pave_mm
    wb, tb, wt, tt, _ = p.gauges()
    r = p.id_mm / 2
    pitch = d + SEAT['spacing']
    n = int(math.radians(p.pave_deg) * (r + tt) // pitch)
    stones = []
    for k in range(n):
        ang = (k - (n - 1) / 2) * pitch / (r + tt)  # radians from the head
        t_here = float(_taper(np.degrees(ang), tb, tt))
        top = r + t_here
        out = np.array([-math.sin(ang), math.cos(ang), 0.0])
        c = out * (top - SEAT['girdle'] - 0.02)  # the table about flush with the top
        dirv = cq.Vector(*out)
        girdle = cq.Solid.makeCylinder(d / 2, top, cq.Vector(*c), dirv)
        h = (d / 2) / math.tan(math.radians(SEAT['pavilion_deg']))
        cone = cq.Solid.makeCone(d / 2, 0.0, h, cq.Vector(*c), -dirv)
        hole = cq.Solid.makeCylinder(SEAT['hole'] * d / 2, top + 1, cq.Vector(0, 0, 0), dirv)
        solid = solid.cut(girdle).cut(cone).cut(hole)
        stones.append(StonePlacement('round', d, tuple(np.round(c, 4)), tuple(np.round(out, 6)), 'pave'))
    return solid.clean(), stones


# ---------------------------------------------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------------------------------------------
def build(params: ShankParams) -> list:
    """ShankParams -> [Part(role='shank')]: the exact solid, sized to params.id_mm, with its pavé stones."""
    p = params
    if p.style not in STYLES:
        raise ValueError(f'unknown shank style {p.style!r}; one of {STYLES}')
    wb, tb, wt, tt, _ = p.gauges()
    if p.section:
        tb = min(tb, min(v[2] for v in p.section))
    if min(tb, tt) < S.MIN_T - 1e-9:
        raise ValueError(f'shank thickness below the designer floor {S.MIN_T} mm')
    if p.style == 'open' and p.head_gap_deg <= 0:
        raise ValueError('an open shank needs head_gap_deg > 0')
    if p.style == 'multirow' and p.head_gap_deg:
        raise ValueError('a multirow band has its bar at the head: head_gap_deg is not built')
    if p.style == 'spiral' and (p.width_top not in (None, wb) or p.thickness_top not in (None, tb)):
        raise ValueError('a spiral is one section all round: a taper (width_top, thickness_top) is not built')
    if p.style == 'cuff' and not CUFF_GAP_MM[0] <= p.cuff_gap_mm <= CUFF_GAP_MM[1]:
        raise ValueError(f'cuff opening {p.cuff_gap_mm} mm outside the brand range {CUFF_GAP_MM}')
    if p.section and p.style not in ('plain', 'twist'):
        raise ValueError('measured sections are built on plain and twist bands')
    solid = (_twist if p.section else BUILDERS[p.style])(p)
    stones = []
    if p.pave_mm:
        if p.style not in ('plain', 'open'):
            raise ValueError('pavé shanks are built on plain / open bands')
        if wt < p.pave_mm + 0.6 - 1e-9:
            raise ValueError(f'a {p.pave_mm} mm pavé row needs a band >= {p.pave_mm + 0.6:.2f} wide at the head')
        solid, stones = _pave(solid, p)
    return [Part(p.name, 'shank', solid, stones)]


def to_mesh(solid, chord=0.005, angle_deg=5.0, bore_r=None):
    """Watertight trimesh of a solid at the export chord (FULL_CAD: 0.005 mm, 5 deg). OCC can leave a few open or
    tripled edges where two swept strands meet (a crossover's crossing): small holes are filled, and a still-open
    mesh is re-tessellated at a nudged tolerance.
    bore_r (rings): the vertices lie exactly on the CAD bore (r = ID / 2, measured), but flat facets across it sag
    up to 0.03 inside and the read ID drops by up to 0.06 at 5 deg (1 deg holds it, at 10x the time). So, as
    shank.make_shank does, edges are split to <= 0.3 and every vertex inside the bore goes back onto it: no metal is
    ever inside the finger hole."""
    import trimesh
    if not hasattr(solid, 'tessellate'):  # a manifold3d solid (the swept 'twist' / 'eye' strands, unioned)
        import seats
        m = seats.manifold_to_trimesh(solid)  # already watertight and merged (merging again pinches slivers)
    else:
        for k in range(4):
            verts, tris = solid.tessellate(chord * (1 - 0.13 * k), math.radians(angle_deg * (1 - 0.1 * k)))
            m = trimesh.Trimesh(np.array([v.toTuple() for v in verts]), np.array(tris), process=True)
            m.merge_vertices()
            if not m.is_watertight:
                trimesh.repair.fill_holes(m)
            if m.is_watertight:
                break
    if not m.is_watertight:
        raise RuntimeError('the shank mesh is not watertight')
    if bore_r is not None:
        v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.3)
        r = np.hypot(v[:, 0], v[:, 1])
        inside = r < bore_r
        v[inside, :2] *= (bore_r / r[inside])[:, None]
        m = trimesh.Trimesh(v, f, process=hasattr(solid, 'tessellate'))
    trimesh.repair.fix_normals(m)
    if not m.is_watertight:
        raise RuntimeError('the shank mesh is not watertight')
    return m


def measure(mesh, category='ring'):
    """The size as the gate reads it (shank.piece_size: inscribed ID; cuffs: the inner oval's minor axis)."""
    return S.piece_size(mesh, category)


def fit(ref, region=None, style=None) -> ShankParams:
    """Measure a reference ring (FULL_CAD Ref: .mesh in the canonical frame, .id_mm, .spec) into ShankParams: the
    style from the DesignSpec (or the geometry, shank.classify_shank), the section at the bottom and under the
    head, the head opening and the split / bypass / coil measurements. The ID is always the order's (ref.id_mm)."""
    mesh = ref.mesh if hasattr(ref, 'mesh') else ref
    id_mm = getattr(ref, 'id_mm', None)
    spec = getattr(ref, 'spec', None)
    sh = getattr(spec, 'shank', None) if spec is not None else None
    hole = S.find_finger_hole(mesh)
    prof = S.shank_profile(mesh, hole)
    cls = S.classify_shank(mesh, hole, prof, style=getattr(sh, 'style', None), open_=getattr(sh, 'open', None))
    fam = cls['family']
    style = style or {'closed': 'plain', 'open': 'open', 'between': 'open', 'bypass': 'bypass', 'coil': 'spiral',
                      'split': 'split', 'double': 'multirow', 'cuff': 'cuff'}.get(fam, 'plain')
    if getattr(sh, 'style', None) == 'shank.crossover':
        style = 'crossover'
    c = prof['centers']
    bottom = np.abs(c) > 150
    top = np.abs(c) < 60
    t = prof['t']
    tb = float(np.clip(np.nanmedian(t[bottom]), S.MIN_T, 3.0))
    tt = float(np.clip(np.nanpercentile(t[top & ~prof['empty']], 25) if (top & ~prof['empty']).any() else tb,
                       S.MIN_T, 3.5))
    family = 'thin' if tb < 1.2 else ('wide' if tb < 1.7 and style == 'plain' else 'classic')
    sectors, _ = S.detect_sectors(mesh, hole, prof)
    head_gap = float(prof['empty'].sum() * prof['bin_deg']) if style == 'open' else 0.0
    p = ShankParams(style=style, id_mm=float(id_mm or hole.id_mm), family=family, thickness_bottom=tb,
                    thickness_top=max(tt, tb), head_gap_deg=head_gap)
    if style == 'bypass' and cls.get('overlap_deg'):
        p.overlap_deg = float(np.clip(cls['overlap_deg'], 20, 120))
    if style == 'spiral':
        p.turns = 2.0
    p.fit_report = dict(family=fam, sectors=sectors, overlap_deg=cls.get('overlap_deg'), gap_deg=cls.get('gap_deg'),
                        measured_id_mm=hole.id_mm)
    return p
