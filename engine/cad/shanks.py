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

STYLES = ('plain', 'open', 'split', 'bypass', 'crossover', 'spiral', 'multirow', 'cuff')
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
def _profile_points(w, t, profile, edge):
    """The section as (dr, da) points: dr radial from the bore (0 = the bore, innermost), da along the finger axis.
    Corner rounds for 'flat' / 'euro' are left to OCC's fillet (returned as edge)."""
    if profile in ('flat', 'euro'):
        return [(0, -w / 2), (t, -w / 2), (t, w / 2), (0, w / 2)], min(edge, 0.3 * min(w, t))
    if profile == 'knife':
        ts = S.PROFILE['knife_side'] * t
        return [(0, -w / 2), (ts, -w / 2), (t, 0), (ts, w / 2), (0, w / 2)], min(edge, 0.3 * ts)
    if profile in ('d', 'comfort'):
        ts = S.PROFILE['d_side'] * t
        dome = S.PROFILE['comfort_dome'] if profile == 'comfort' else 0.0
        xs = np.linspace(-1.0, 1.0, 25)
        outer = [(ts + (t - ts) * math.sqrt(max(0.0, 1 - x * x)), x * w / 2) for x in xs]
        inner = [(dome * x * x, x * w / 2) for x in xs[::-1]] if dome else [(0, w / 2), (0, -w / 2)]
        return outer + inner, 0.0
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


def _fuse(solids, tol=0.005):
    """Union, fuzzy by tol: an arm starting inside the band shares its bore to within a spline's deviation."""
    out = solids[0]
    for s in solids[1:]:
        out = out.fuse(s, tol=tol)
    out = out.clean()
    if not out.isValid():
        raise RuntimeError('the shank parts did not fuse into a valid solid')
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
    inside a short bottom band 0.2 wider than the pair (a strand reaching the bottom would overlap its own other end,
    and OCC fuses a self-overlapping solid to nothing; coincident faces made the fuse non-manifold)."""
    wb, tb, wt, tt, edge = p.gauges()
    r = p.id_mm / 2
    w = max(wt / 2, S.MIN_T)
    k = math.sin(math.radians(85))
    h = (w + max(p.row_gap, COIL_GAP_MM)) / (2 * math.sin(math.radians(45)) / k)  # apart by the gap at +-90 deg
    deg = np.linspace(-170, 170, 205)  # 0 = the head
    band_w = 2 * h + w + 0.2
    out = [_plain(replace(p, style='plain', head_gap_deg=360 - 2 * 25, width_bottom=band_w, width_top=band_w,
                          thickness_top=tb), quiet=True)]
    th_over = math.degrees(2 * math.asin(min(1.0, w * k / (2 * h))))  # |deg| under which the strands overlap
    for sgn in (1, -1):
        z = sgn * h * np.sin(np.radians(deg) / 2) / k
        lift = 0.0 if sgn > 0 else (tt - 0.2) * _smooth((th_over + 20 - np.abs(deg)) / 20)
        P = _ring_path(r, deg, z, lift)
        out.append(_sweep(P, np.full(len(P), w), _taper(deg, tb, tt) - 0.03, p.profile, edge, n_sections=30))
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
    gap_half = math.degrees(math.asin(min(0.99, p.cuff_gap_mm / 2 / b)))
    deg = np.linspace(-180 + gap_half, 180 - gap_half, 241) + 180  # 0 at the bottom .. the gap at the head
    th = np.radians(deg) - math.pi / 2
    P = np.c_[a * np.cos(th), b * np.sin(th), np.zeros(len(th))]
    w = _taper(deg, wb, wt)
    t = _taper(deg, tb, tt)
    return _sweep(P, w, t, p.profile, edge, n_sections=30)


BUILDERS = {'plain': _plain, 'open': _plain, 'split': _split, 'bypass': _bypass, 'crossover': _crossover,
            'spiral': _spiral, 'multirow': _multirow, 'cuff': _cuff}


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
    if min(tb, tt) < S.MIN_T - 1e-9:
        raise ValueError(f'shank thickness below the designer floor {S.MIN_T} mm')
    if p.style == 'open' and p.head_gap_deg <= 0:
        raise ValueError('an open shank needs head_gap_deg > 0')
    if p.style == 'cuff' and not CUFF_GAP_MM[0] <= p.cuff_gap_mm <= CUFF_GAP_MM[1]:
        raise ValueError(f'cuff opening {p.cuff_gap_mm} mm outside the brand range {CUFF_GAP_MM}')
    solid = BUILDERS[p.style](p)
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
    for k in range(4):
        verts, tris = solid.tessellate(chord * (1 - 0.13 * k), math.radians(angle_deg * (1 - 0.1 * k)))
        m = trimesh.Trimesh(np.array([v.toTuple() for v in verts]), np.array(tris), process=True)
        m.merge_vertices()
        if not m.is_watertight:
            trimesh.repair.fill_holes(m)
        if m.is_watertight:
            break
    else:
        raise RuntimeError('the shank mesh is not watertight')
    if bore_r is not None:
        v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.3)
        r = np.hypot(v[:, 0], v[:, 1])
        inside = r < bore_r
        v[inside, :2] *= (bore_r / r[inside])[:, None]
        m = trimesh.Trimesh(v, f, process=True)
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
