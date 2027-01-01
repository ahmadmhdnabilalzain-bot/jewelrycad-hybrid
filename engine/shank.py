"""Exact ring shank at any ordered size, and head-preserving resizing of an existing ring.

Rules (analysis/CONVENTIONS.md §2, analysis/pairs/GROUP_classic.md, GROUP_rosegold.md):
- ring size = ID = max inscribed circle of the finger hole over the FULL shank width
  (= MIC of the free region of the projection along the finger axis)
- inside is flat (no comfort fit) by default, so the section starts exactly at r = ID / 2; `section`
  adds the D, knife-edge, euro (square bottom) and comfort-fit profiles a photo can ask for
- section families (W = across the finger axis, T = radial), bottom of the shank:
    thin       1.00 T x 1.28-1.62 W, narrowing to ~0.9 under the head, 0.10 edge rounds
    classic    1.7-2.1 T x 2.0-3.4 W (solitaire, row, bar)
    wide       1.4-1.75 T x 4.0-6.1 W (wide band, signet)
    openwork   solid sizing segment 1.25-1.6 T x 3.3-4.0 W, 7-9 mm of arc at the bottom only
- the section is lofted (smooth cosine) from the bottom values to the top values
- stone-set rings are NEVER uniformly scaled (it changes seat sizes): `resize_ring` keeps the head
  rigid and only bends the shank, with a smooth blend at the shoulders

Frame of generated shanks: finger axis = Y, centre of the finger hole at the origin, bottom of the
shank at -Z, head (top) at +Z. All lengths in mm.
"""
import math
import warnings
from dataclasses import dataclass

import numba as nb
import numpy as np
import trimesh
import shells as _canon

# ---------------------------------------------------------------------------------------------
# Ring size conversion
# ---------------------------------------------------------------------------------------------
# US/Canada: ID = 11.63 + 0.8128 * size (mm). The US scale is a linear 0.0320 in (0.8128 mm) ID step
# per whole size from size 0 = 0.458 in (11.63 mm); this is the conversion every designer file in
# this repo agrees with (GROUP_classic.md §1, CONVENTIONS.md §2: US 7 = 17.32 mm).
# EU / ISO 8653:2016 "Jewellery - Ring-sizes - Definition, measurement and designation": the size
# number is the inner circumference in mm, so ID = size / pi.
# UK / Ireland / Australia (BS 6820:1987, withdrawn 1993 but still the trade scale): letter A =
# 37.5 mm inner circumference, +1.25 mm per whole letter (half sizes +0.625), Z+1 ... continue the
# step: the value knowledge/expert/sizing_findings/README.md chose and web/lib/sizes.ts (the order form) uses.
# Published UK charts disagree by up to ~0.3 mm on individual letters
# (https://navettejewellery.org/2020/05/31/ring-sizes-part-i,
#  https://knowledge.bsigroup.com/products/method-for-measuring-and-designating-the-size-of-rings-used-in-jewellery).
US_ID0, US_STEP = 11.63, 0.8128
UK_C0, UK_STEP = 37.5, 1.25


def _uk_index(uk):
    s = str(uk).strip().upper().replace(' ', '')
    half = 0.0
    for tag in ('½', '1/2', '.5'):
        if s.endswith(tag):
            s, half = s[: -len(tag)], 0.5
            break
    plus = 0
    if '+' in s:
        s, p = s.split('+', 1)
        plus = int(p)
    if len(s) != 1 or not 'A' <= s <= 'Z':
        raise ValueError(f'bad UK size {uk!r}')
    return ord(s) - ord('A') + plus + half


def ring_size_to_id(us=None, eu=None, uk=None, id_mm=None):
    """Inner diameter (mm) for exactly one of: US/Canada size, EU/ISO size, UK letter, or ID in mm."""
    given = [x is not None for x in (us, eu, uk, id_mm)]
    if sum(given) != 1:
        raise ValueError('give exactly one of us, eu, uk, id_mm')
    if us is not None:
        d = US_ID0 + US_STEP * float(us)
    elif eu is not None:
        d = float(eu) / math.pi
    elif uk is not None:
        d = (UK_C0 + UK_STEP * _uk_index(uk)) / math.pi
    else:
        d = float(id_mm)
    if not 10.0 <= d <= 30.0:
        raise ValueError(f'ring ID {d:.2f} mm is outside 10-30 mm')
    return d


def id_to_us(id_mm):
    return (id_mm - US_ID0) / US_STEP


# ---------------------------------------------------------------------------------------------
# Section families (designer floors: shank T >= 1.0, CONVENTIONS §4)
# ---------------------------------------------------------------------------------------------
FAMILIES = {
    #             bottom W range    bottom T range    default (W, T) bottom -> top        edge round
    'thin':     dict(w=(1.28, 1.62), t=(1.00, 1.00), bottom=(1.43, 1.00), top=(0.90, 1.00), edge=0.10),
    'classic':  dict(w=(2.0, 3.4), t=(1.7, 2.1), bottom=(2.07, 1.76), top=(3.55, 2.30), edge=0.15),
    'wide':     dict(w=(4.0, 6.1), t=(1.4, 1.75), bottom=(5.0, 1.58), top=(5.0, 1.58), edge=0.25),
    'openwork': dict(w=(3.3, 4.0), t=(1.25, 1.6), bottom=(3.6, 1.4), top=(3.6, 1.4), edge=0.15),
    # pavé shank under a solitaire/halo head: B C12 "pavé seats in band/plate 0.95-1.2 thick" (154/158/168),
    # 168's halo on a 1.60 x 1.01 band; >= 2.0 wide to carry the melee row
    'pave':     dict(w=(1.6, 3.4), t=(1.0, 1.2), bottom=(2.0, 1.2), top=(2.6, 1.56), edge=0.10),
}
OPENWORK_ARC_MM = 8.0  # solid sizing segment: 7-9 mm of arc (CONVENTIONS §2)
MIN_T = 1.0            # designer floor for any shank


# Section profiles (knowledge/expert/design_vocabulary/taxonomy.yaml profile.* / shank.*). Every designer file
# here has a flat bore (taxonomy: comfort dome 0.00-0.11), so 'flat' stays the default; the others are what a
# photo can ask for. The innermost point of every profile lies on r_in, so the ring size is unchanged.
SECTIONS = ('flat', 'd', 'knife', 'euro', 'comfort')
PROFILE = {
    'd_side': 0.4,          # D shape: side height 0.4 x T, half-ellipse over the outside
    'knife_side': 0.45,     # knife edge: two faces from 0.45 x T at the sides up to the central ridge
    'comfort_dome': 0.3,    # court / comfort fit: the inside domed 0.3 at the edges ...
    'comfort_min_t': 1.5,   # ... which needs >= 1.5 of depth (profile.court, whiteflash.comfort)
    'euro_flat_mm': 6.0,    # euro / square bottom: a flat 6 mm chord on the outside of the bottom
}


def _section_wire(cq, r_in, phi, w, t, edge, section='flat', d_side=None, inside_dome=None, inside_round=None):
    """Section T x W in the plane through the finger axis at angle phi (0 = bottom, +X side), its
    innermost point exactly on r_in. 'flat' (and 'euro') is the rounded rectangle; 'd' and 'comfort'
    have a half-elliptical outside, 'knife' two faces meeting in a ridge; 'comfort' domes the inside."""
    radial = cq.Vector(math.sin(phi), 0, -math.cos(phi))
    axial = cq.Vector(0, 1, 0)
    at = lambda dr, da: radial * (r_in + dr) + axial * da  # noqa: E731
    if section in ('flat', 'euro'):
        wire = cq.Wire.makePolygon([at(*p) for p in ((0, -w / 2), (t, -w / 2), (t, w / 2), (0, w / 2))], close=True)
        if edge > 0:
            wire = wire.fillet(min(edge, 0.3 * min(w, t)))
        return wire
    if section == 'knife':
        ts = PROFILE['knife_side'] * t
        rf = min(edge, 0.3 * ts)
        # the ridge round would lower the apex by rf (1 / sin(a) - 1), a the half-angle at the ridge
        tr = t + (rf * (1 / math.sin(math.atan2(w / 2, t - ts)) - 1) if rf > 0 else 0.0)
        for _ in range(3):  # the half-angle moves with the raised apex
            tr = t + (rf * (1 / math.sin(math.atan2(w / 2, tr - ts)) - 1) if rf > 0 else 0.0)
        wire = cq.Wire.makePolygon([at(*p) for p in ((0, -w / 2), (ts, -w / 2), (tr, 0), (ts, w / 2), (0, w / 2))],
                                   close=True)
        return wire.fillet(rf) if rf > 0 else wire
    if section not in ('d', 'comfort'):
        raise ValueError(f'unknown shank section {section!r}; one of {SECTIONS}')
    ts = (PROFILE['d_side'] if d_side is None else d_side) * t
    dome = (PROFILE['comfort_dome'] if section == 'comfort' else 0.0) if inside_dome is None else inside_dome
    # polylines, not splines: spline sections of a tapered shank fail OCC's pipe shell (MakeSolid); 24
    # segments over the outside sag < 0.01
    xs = np.linspace(-1.0, 1.0, 25)
    outer = [(ts + (t - ts) * math.sqrt(max(0.0, 1 - x * x)), x * w / 2) for x in xs]
    rc = min(float(inside_round or 0.0), 0.4 * w, 0.4 * ts)
    if rc > 0:  # the inside's edges rounded over rc (a circle into the side wall): sampled densely across the round
        a = np.concatenate([np.linspace(0, 1 - 2 * rc / w, 13)[:-1], 1 - 2 * rc / w * np.cos(np.linspace(0, np.pi / 2, 9))])
        ys = np.concatenate([-a[::-1], a[1:]])
        q = lambda y: rc - math.sqrt(max(0.0, rc * rc - max(0.0, abs(y) * w / 2 - (w / 2 - rc)) ** 2))  # noqa: E731
        inner = [(dome * y * y + q(y), y * w / 2) for y in ys[::-1]]
    else:
        inner = [(dome * x * x, x * w / 2) for x in xs[::-1]] if dome else [(0, w / 2), (0, -w / 2)]
    return cq.Wire.makePolygon([at(*p) for p in outer + inner], close=True)


def _arc_wire(cq, r, a0, a1):
    p = lambda a: cq.Vector(r * math.sin(a), 0, -r * math.cos(a))  # noqa: E731
    return cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(p(a0), p((a0 + a1) / 2), p(a1))])


def make_shank_solid(id_mm, profile_family='classic', width_bottom=None, thickness_bottom=None,
                     width_top=None, thickness_top=None, open_top_angle_deg=None, edge_round=None, section='flat',
                     d_side=None, inside_dome=None, t_knots=None, inside_round=None):
    """CadQuery solid of the shank (see make_shank)."""
    import cadquery as cq

    fam = FAMILIES[profile_family]
    wb = fam['bottom'][0] if width_bottom is None else width_bottom
    tb = fam['bottom'][1] if thickness_bottom is None else thickness_bottom
    wt = (fam['top'][0] if width_bottom is None else wb) if width_top is None else width_top
    tt = (fam['top'][1] if thickness_bottom is None else tb) if thickness_top is None else thickness_top
    edge = fam['edge'] if edge_round is None else edge_round
    r_in = id_mm / 2
    if open_top_angle_deg is None:
        open_top_angle_deg = 360 - math.degrees(OPENWORK_ARC_MM / r_in) if profile_family == 'openwork' else 0.0
    t_at = None
    if t_knots:  # T(phi) through the knots (deg from the bottom, T), shape-preserving: no overshoot under a waist
        from scipy.interpolate import PchipInterpolator
        k = sorted((math.radians(a), float(t)) for a, t in t_knots)
        t_at = PchipInterpolator([a for a, _ in k], [t for _, t in k], extrapolate=True)
    if min(tb, tt) < MIN_T - 1e-9:
        raise ValueError(f'shank thickness below the designer floor {MIN_T} mm')
    lo, hi = fam['w']
    if not lo - 1e-9 <= wb <= hi + 1e-9:
        warnings.warn(f'{profile_family}: bottom width {wb} outside designer range {fam["w"]}')
    lo, hi = fam['t']
    if not lo - 1e-9 <= tb <= hi + 1e-9:
        warnings.warn(f'{profile_family}: bottom thickness {tb} outside designer range {fam["t"]}')
    if not 0 <= open_top_angle_deg < 360:
        raise ValueError('open_top_angle_deg must be in [0, 360)')
    if section not in SECTIONS:
        raise ValueError(f'unknown shank section {section!r}; one of {SECTIONS}')
    if section == 'comfort' and min(tb, tt) < PROFILE['comfort_min_t'] - 1e-9:
        raise ValueError(f'comfort fit needs >= {PROFILE["comfort_min_t"]} mm of depth (profile.court)')
    tb_build = tb
    if section == 'euro':  # built thicker at the bottom, then cut flat back to tb: a flat chord on the outside
        r_o = r_in + tb
        tb_build = math.hypot(r_o, PROFILE['euro_flat_mm'] / 2) - r_in + 0.02

    end = math.pi - math.radians(open_top_angle_deg) / 2  # half-shank runs phi = 0 (bottom) .. end
    n = max(4, math.ceil(math.degrees(end) / (5 if t_at is not None else 15)))
    secs = []
    for i in range(n + 1):
        phi = end * i / n
        f = (1 - math.cos(math.pi * phi / end)) / 2  # smooth taper, zero slope at both ends
        t = tb_build + (tt - tb_build) * f if t_at is None else float(t_at(phi))
        secs.append(_section_wire(cq, r_in, phi, wb + (wt - wb) * f, t, edge, section,
                                  d_side, inside_dome, inside_round))
    half = cq.Solid.sweep_multi(secs, _arc_wire(cq, r_in, 0.0, end), makeSolid=True, isFrenet=False)
    solid = half.fuse(half.mirror('YZ')).clean()
    if section == 'euro':
        big = 4 * (r_in + max(tb_build, tt)) + 10
        solid = solid.cut(cq.Solid.makeBox(big, big, big, cq.Vector(-big / 2, -big / 2, -(r_in + tb) - big))).clean()
    if not solid.isValid():
        raise RuntimeError('CadQuery produced an invalid shank solid')
    return solid


def solid_to_mesh(solid, tol=0.005, ang_tol=0.1):
    verts, tris = solid.tessellate(tol, ang_tol)
    m = trimesh.Trimesh(np.array([v.toTuple() for v in verts]), np.array(tris), process=True)
    m.merge_vertices()
    trimesh.repair.fix_normals(m)
    return m


def make_shank(id_mm, profile_family='classic', width_bottom=None, thickness_bottom=None,
               width_top=None, thickness_top=None, open_top_angle_deg=None, edge_round=None, section='flat',
               d_side=None, inside_dome=None, t_knots=None, inside_round=None):
    """Exact shank mesh (trimesh): finger axis Y, bottom at -Z, flat inside at r = id_mm / 2.

    The section is T (radial) x W (along Y) with family edge rounds, lofted with a smooth cosine
    from the bottom values to the top values. open_top_angle_deg removes that arc at the top
    (where a head goes); 0 = closed ring. Openwork defaults to an 8 mm solid sizing segment only.
    section: 'flat' (default, every designer file), 'd', 'knife' (T at the ridge), 'euro' (flat 6 mm
    chord under the bottom, T there) or 'comfort' (court: inside domed 0.3, needs T >= 1.5); see SECTIONS.
    d_side: the 'd' / 'comfort' side height × T (default PROFILE['d_side'], 0.4: a half-ellipse); inside_dome: the
    inside's dome at the edges in mm for 'd' / 'comfort' (default 0 / PROFILE['comfort_dome']; designer files 0–0.11).
    t_knots: [(deg from the bottom, T), ...] replaces the cosine T taper by a monotone spline through the knots
    (a bar ring's waist, analysis/pairs/fivestone.md §3); the knots are the caller's, never under its own floors.
    inside_round: for 'd' / 'comfort', the inside's two edges rounded over this radius in mm (fivestone's 0.25).
    """
    solid = make_shank_solid(id_mm, profile_family, width_bottom, thickness_bottom, width_top,
                             thickness_top, open_top_angle_deg, edge_round, section, d_side,
                             inside_dome, t_knots, inside_round)
    m = solid_to_mesh(solid, tol=0.005, ang_tol=0.1)
    # The flat bore is exactly the cylinder r = id/2 (every section's inner edge sits on the sweep
    # path). Triangle chords sag inside it by up to r(1 - cos(ang_tol/2)) ~ 0.01 mm, so split edges
    # to <= 0.3 mm and put the new bore vertices back on the exact cylinder (sag <= 0.0015 mm).
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.3)
    r_in = id_mm / 2
    r = np.hypot(v[:, 0], v[:, 2])
    bore = r < r_in  # no metal is inside the bore: every vertex there is chord sag (≈ 0.1 mm at a 55-60 mm bangle)
    v[bore, 0] *= r_in / r[bore]
    v[bore, 2] *= r_in / r[bore]
    return trimesh.Trimesh(v, f, process=True)


def union(meshes):
    """Boolean union through manifold3d (shank + head, or overlapping shells of one design)."""
    import manifold3d as m3d

    out = None
    for m in meshes:
        mm = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                   tri_verts=np.asarray(m.faces, np.uint32)))
        if mm.status() != m3d.Error.NoError:
            raise ValueError(f'mesh is not a manifold: {mm.status()}')
        out = mm if out is None else out + mm
    res = out.to_mesh()
    return trimesh.Trimesh(res.vert_properties[:, :3], res.tri_verts, process=True)


# Bodies closer than this print as one: half the finest XY pixel in printer_profiles.yaml (10 µm). Designer files
# glue pads face to face on the solid (Ring_StarkHouse: 8-vertex pads within 0.002 mm), and whether manifold3d
# unions such a zero-volume contact flips with float rounding, so the raw body count is not stable under resize.
TOUCH_MM = 0.005


def _touching(a, b, tol):
    """True if trimesh bodies a and b come within tol: vertices of either near the other's surface (only the
    vertices inside the other's tol-grown box are queried)."""
    lo = np.maximum(a.bounds[0], b.bounds[0]) - tol
    hi = np.minimum(a.bounds[1], b.bounds[1]) + tol
    if np.any(lo > hi):
        return False
    from scipy.spatial import cKDTree
    for p, q in ((a, b), (b, a)):
        v = np.asarray(p.vertices)
        v = v[np.all((v >= lo) & (v <= hi), axis=1)]
        if not len(v):
            continue
        # a point farther than tol + q's longest edge from every vertex of q is farther than tol from q's surface
        # (every point of a triangle is within its longest edge of a vertex): only the rest need closest_point,
        # the exact query that took 13 s on a 400k-face ring with two loose parts
        qv = np.asarray(q.vertices)
        reach = tol + float(q.edges_unique_length.max())
        v = v[cKDTree(qv).query(v, distance_upper_bound=reach)[0] <= reach]
        # unsigned distance only: signed_distance ray-casts an inside test per vertex, which ran a 32 GB runner
        # out of memory on 1 (193).stl. Separate bodies never overlap, so the unsigned distance is the gap.
        for k in range(0, len(v), 4096):
            if trimesh.proximity.closest_point(q, v[k:k + 4096])[1].min() <= tol:
                return True
    return False


def solid_bodies(mesh, min_volume_mm3=1e-3, touch_mm=TOUCH_MM):
    """Volumes of the separate solid bodies (mm3, largest first). Overlapping shells count as ONE body (they are
    unioned through manifold3d), and so do bodies within touch_mm of each other (they print fused); a part
    standing clear of the rest (0.01 mm: synth C0028's sculpted top) stays its own body, and so does anything
    floating. A ring must be one body: a detached head is an uncastable part."""
    import manifold3d as m3d

    shells = _canon.split(mesh) if len(mesh.faces) else []
    mans = []
    for sh in shells:
        mm = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(sh.vertices, np.float32),
                                   tri_verts=np.asarray(sh.faces, np.uint32)))
        if mm.status() != m3d.Error.NoError:
            raise ValueError(f'shell is not a manifold: {mm.status()}')
        mans.append(mm)
    if not mans:
        return []
    whole = m3d.Manifold.batch_boolean(mans, m3d.OpType.Add) if len(mans) > 1 else mans[0]
    parts = [b for b in whole.decompose() if b.volume() > min_volume_mm3]
    vols = [b.volume() for b in parts]
    if len(parts) < 2 or not touch_mm:
        return sorted(vols, reverse=True)
    tms = []
    for b in parts:
        m = b.to_mesh()
        tms.append(trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False))
    group = list(range(len(parts)))  # union-find over touching pairs

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            if root(i) != root(j) and _touching(tms[i], tms[j], touch_mm):
                group[root(j)] = root(i)
    merged = {}
    for i, v in enumerate(vols):
        merged[root(i)] = merged.get(root(i), 0.0) + v
    return sorted(merged.values(), reverse=True)


class DetachedError(ValueError):
    """A resize split the ring into more solid bodies than it had (issue #88)."""


# ---------------------------------------------------------------------------------------------
# Measuring the finger hole
# ---------------------------------------------------------------------------------------------
@dataclass
class FingerHole:
    id_mm: float
    axis: np.ndarray    # unit finger axis
    center: np.ndarray  # 3D point on the finger axis (axial position = middle of the ring)
    head: np.ndarray    # unit vector from the centre toward the head (perpendicular to axis)


def _basis(a):
    a = a / np.linalg.norm(a)
    t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(a, t)
    u /= np.linalg.norm(u)
    return a, u, np.cross(a, u)


def _surface_points(mesh, spacing=0.05, cap=600_000, seed=0):
    n = int(min(cap, max(20_000, mesh.area / spacing ** 2)))
    pts = trimesh.sample.sample_surface(mesh, n, seed=seed)[0]
    return np.vstack([np.asarray(mesh.vertices), pts])


def _enclosed(P, c, r):
    """True if material surrounds circle (c, r): the largest angular gap of nearby points < 180 deg."""
    d = P - c
    rr = np.hypot(d[:, 0], d[:, 1])
    near = rr < r + 2.0
    if near.sum() < 20:
        return False
    a = np.sort(np.arctan2(d[near, 1], d[near, 0]))
    gaps = np.diff(np.r_[a, a[0] + 2 * math.pi])
    return gaps.max() < math.pi * 0.95


# Hole diameters measure_id accepts (mm). A ring's finger hole is 10-30 (US 0 = 11.6, US 16 = 24.6); a bangle's
# or cuff's wrist opening is 40-85 (bracelet.py: oval 60.3 x 50.8, round S/M/L 60.3/66.7/69.9; kids' 45).
# None derives the window from the piece itself: any hole from 10 mm up to the piece's in-plane extent.
RING_ID_RANGE = (10.0, 30.0)
MIC_GRID_MAX = 1_000_000  # seed points of the empty-circle search (_mic_2d)
BANGLE_ID_RANGE = (40.0, 85.0)


def id_range_for(category):
    """The hole window for a DesignSpec piece category: bangles, cuffs and bracelets get the wrist window."""
    return BANGLE_ID_RANGE if category in ('bangle', 'cuff', 'bracelet') else RING_ID_RANGE


def _r_window(P, id_range):
    if id_range is None:
        return 5.0, 0.5 * float(np.ptp(P, axis=0).max())
    return 0.5 * id_range[0], 0.5 * id_range[1]


@nb.njit(cache=True)
def _nearest(P, x, y):
    """Distance from (x, y) to the nearest of the points P (n, 2). By brute force: from the middle of a ring every
    point of the wall is about as near as the next, a k-d tree visits them all, and the search took 30 s a sketch."""
    best = np.inf
    for i in range(len(P)):
        dx, dy = P[i, 0] - x, P[i, 1] - y
        best = min(best, dx * dx + dy * dy)
    return math.sqrt(best)


def _mic_2d(P, start=None, id_range=RING_ID_RANGE):
    """Largest empty circle among 2D points whose centre is enclosed by material, diameter within id_range."""
    from scipy.optimize import minimize
    from scipy.spatial import cKDTree

    tree = cKDTree(P)
    P = np.ascontiguousarray(P, float)
    f = lambda c: _nearest(P, c[0], c[1])  # noqa: E731
    r_lo, r_hi = _r_window(P, id_range)
    if start is None:
        lo, hi = P.min(0), P.max(0)
        # seed grid at 0.5 mm, coarser when the points span more than ~0.5 m: a mis-scaled mesh (CB08 at x962,
        # 20 m across) made a 27484 x 27168 grid and ran the gate's 52 GB runner out of memory on every attempt
        step = max(0.5, float(np.sqrt(np.prod(hi - lo + 1e-9) / MIC_GRID_MAX)))
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step))
        G = np.c_[gx.ravel(), gy.ravel()]
        dist = tree.query(G)[0]
        # seeds well inside the window's smallest hole: 4 mm on the mm windows (r_lo >= 5), lower on a nominal
        # window (the gate's CB04 at 22 mm across: a 7.8 mm bore, every seed under the old fixed 4 mm, #209)
        seed = min(4.0, 0.8 * r_lo)
        cands = [G[i] for i in np.argsort(-dist)[:400] if dist[i] > seed]
    else:
        cands = [np.asarray(start, float)]
    for c0 in cands:
        res = minimize(lambda c: -f(c), c0, method='Nelder-Mead',
                       options=dict(xatol=1e-5, fatol=1e-6, initial_simplex=c0 + np.array([[0, 0], [0.4, 0], [0, 0.4]])))
        c, r = res.x, f(res.x)
        if r_lo <= r <= r_hi and _enclosed(P, c, r):
            return c, r
    return None


def _plane_frame(a, u0):
    u = u0 - a * (a @ u0)
    u /= np.linalg.norm(u)
    return u, np.cross(a, u)


_HOLES = {}       # find_finger_hole by mesh content: one job step measures the same mesh up to 5 times
_HOLES_MAX = 64


def _mesh_key(mesh, *extra):
    import hashlib
    h = hashlib.blake2b(digest_size=20)
    h.update(np.ascontiguousarray(mesh.vertices, dtype=np.float64).tobytes())
    h.update(np.ascontiguousarray(mesh.faces, dtype=np.int64).tobytes())
    h.update(repr(extra).encode())
    return h.digest()


def find_finger_hole(mesh, refine_axis=True, id_range=RING_ID_RANGE):
    """Finger (or wrist) axis + max inscribed circle over the full width (projection along the axis).
    id_range: accepted hole diameters (RING_ID_RANGE, BANGLE_ID_RANGE, or None = up to the piece's extent).
    Deterministic (fixed sampling seeds), so it is memoised on the mesh's exact vertices and faces: step_shank and
    resize_shank measured one unchanged mesh up to 5 times, at 30-60 s each on a 500k-face Tripo ring (N4's shank
    step took 294-810 s an attempt). A miss (no finger hole found) raises and is not cached."""
    key = _mesh_key(mesh, bool(refine_axis), None if id_range is None else tuple(map(float, id_range)))
    hit = _HOLES.get(key)
    if hit is None:
        hit = _find_finger_hole(mesh, refine_axis, id_range)
        if len(_HOLES) >= _HOLES_MAX:
            _HOLES.pop(next(iter(_HOLES)))
        _HOLES[key] = hit
    return FingerHole(hit.id_mm, hit.axis.copy(), hit.center.copy(), hit.head.copy())


def _find_finger_hole(mesh, refine_axis=True, id_range=RING_ID_RANGE):
    from scipy.optimize import minimize

    cand = [np.eye(3)[i] for i in range(3)]
    try:
        cand += list(np.asarray(mesh.principal_inertia_vectors))
    except Exception:  # non-watertight meshes can give garbage inertia; world axes remain
        pass
    pts = _surface_points(mesh)
    mid = pts.mean(0)
    pts = pts - mid  # tilting the axis about this point barely moves the hole in projection
    sub = pts[np.random.default_rng(0).choice(len(pts), min(len(pts), 80_000), replace=False)]
    best = None
    for a in cand:
        a, u, v = _basis(np.asarray(a, float))
        r = _mic_2d(sub @ np.c_[u, v], id_range=id_range)
        if r is not None and (best is None or r[1] > best[3]):
            best = (a, u, r[0], r[1])
    if best is None:
        raise ValueError('no finger hole found')
    a0, u0, c0, r_best = best
    v0 = np.cross(a0, u0)
    a = a0
    if refine_axis:  # small tilt search: the true finger axis maximises the projected hole

        def tilt(x):
            ax = a0 + x[0] * u0 + x[1] * v0
            return ax / np.linalg.norm(ax)

        def neg(x):
            ax = tilt(x)
            r = _mic_2d(sub @ np.c_[_plane_frame(ax, u0)], start=c0, id_range=id_range)
            return 0.0 if r is None else -r[1]
        x = minimize(neg, [0, 0], method='Nelder-Mead',
                     options=dict(xatol=1e-4, fatol=1e-6, initial_simplex=[[0, 0], [0.02, 0], [0, 0.02]])).x
        if -neg(x) > r_best + 1e-4:
            a = tilt(x)
    u, v = _plane_frame(a, u0)
    found = (_mic_2d(pts @ np.c_[u, v], start=c0, id_range=id_range)
             or _mic_2d(pts @ np.c_[u, v], id_range=id_range))
    if found is None:
        raise ValueError('no finger hole found')
    c2, r = found
    center = mid + c2[0] * u + c2[1] * v + np.median(pts @ a) * a
    # head = mean in-plane direction of the outermost 3 % of the surface
    q = pts + mid - center
    q -= np.outer(q @ a, a)
    rad = np.linalg.norm(q, axis=1)
    top = rad > np.percentile(rad, 97)
    h = (q[top] / rad[top, None]).mean(0)
    h -= a * (a @ h)
    return FingerHole(2 * float(r), a, center, h / np.linalg.norm(h))


def measure_id(mesh, id_range=RING_ID_RANGE):
    """Ring size as designers label it: max inscribed circle over the full shank width (mm).
    Bangles and cuffs: measure_id(mesh, BANGLE_ID_RANGE) (for an oval this is the minor axis; see measure_inner)."""
    return find_finger_hole(mesh, id_range=id_range).id_mm


def _fit_ellipse(x, y):
    """Least-squares ellipse through 2D points (Halir & Flusser 1998): centre, semi-axes (a >= b), major angle."""
    D1 = np.c_[x * x, x * y, y * y]
    D2 = np.c_[x, y, np.ones_like(x)]
    S1, S2, S3 = D1.T @ D1, D1.T @ D2, D2.T @ D2
    T = -np.linalg.solve(S3, S2.T)
    M = S1 + S2 @ T
    M = np.array([M[2] / 2, -M[1], M[0] / 2])
    w, vec = np.linalg.eig(M)
    vec = np.real(vec)
    a1 = vec[:, np.argmax(4 * vec[0] * vec[2] - vec[1] ** 2 > 0)]
    A, B, C, Dx, Ey, F = np.r_[a1, T @ a1]
    den = B * B - 4 * A * C
    x0, y0 = (2 * C * Dx - B * Ey) / den, (2 * A * Ey - B * Dx) / den
    num = 2 * (A * Ey * Ey + C * Dx * Dx - B * Dx * Ey + den * F)
    root = math.hypot(A - C, B)
    ax1 = -math.sqrt(num * (A + C + root)) / den
    ax2 = -math.sqrt(num * (A + C - root)) / den
    theta = 0.5 * math.atan2(-B, C - A)
    if ax1 < ax2:
        ax1, ax2, theta = ax2, ax1, theta + math.pi / 2
    return np.array([x0, y0]), float(ax1), float(ax2), theta


def measure_inner(mesh, id_range=BANGLE_ID_RANGE, bin_deg=1.0, vertices_only=False):
    """Inner opening of a bangle, cuff or ring over its full width: the inscribed ID plus the oval's inner axes.

    Around the hole centre, the projected inner wall is the nearest material per bin_deg sector; an ellipse is
    fitted to it (sectors with no material, such as a cuff's gap, drop out and are reported as gap_deg), so a
    cuff's axes are read across its gap. A round bangle gives major = minor = id_mm; EE1's oval 60.3 x 50.8.
    vertices_only: read the wall from the mesh vertices alone (no random surface samples), so a deformed copy
    of the same mesh is measured on the same points; on a bumpy AI surface the sampled fit wanders by ~0.1 mm."""
    hole = find_finger_hole(mesh, id_range=id_range)
    a, u = hole.axis, hole.head
    v = np.cross(a, u)
    q = (np.asarray(mesh.vertices, float) if vertices_only else _surface_points(mesh)) - hole.center
    x, y = q @ u, q @ v
    r = np.hypot(x, y)
    nb = round(360 / bin_deg)
    k = (np.degrees(np.arctan2(y, x)) % 360 / bin_deg).astype(int) % nb
    near = np.full(nb, -1)
    order = np.argsort(r)[::-1]
    near[k[order]] = order  # the last write per sector is its nearest point
    near = near[near >= 0]
    c, ax1, ax2, th = _fit_ellipse(x[near], y[near])
    for _ in range(4):  # drop sectors whose nearest metal is not the inner wall (a cuff's terminals seen
        # through its gap sit well outside the oval) and refit
        ct, st = math.cos(th), math.sin(th)
        dx, dy = x[near] - c[0], y[near] - c[1]
        u_, v_ = dx * ct + dy * st, -dx * st + dy * ct
        rad = np.hypot(u_, v_)
        r_fit = 1 / np.sqrt((u_ / np.maximum(rad, 1e-9) / ax1) ** 2 + (v_ / np.maximum(rad, 1e-9) / ax2) ** 2)
        keep = rad - r_fit < 0.3
        if keep.all() or keep.sum() < 20:
            break
        near = near[keep]
        c, ax1, ax2, th = _fit_ellipse(x[near], y[near])
    major_dir = math.cos(th) * u + math.sin(th) * v
    return {'id_mm': hole.id_mm, 'major_mm': 2 * ax1, 'minor_mm': 2 * ax2, 'major_dir': major_dir,
            'gap_deg': float((nb - len(near)) * bin_deg), 'axis': a,
            'center': hole.center + c[0] * u + c[1] * v,
            'wall_vertices': near if vertices_only else None, 'frame': (hole.center, u, v)}


def inner_oval_on(mesh, wall_vertices, frame):
    """(major, minor) of the ellipse through the given inner-wall vertices, projected in frame (origin, u, v):
    measure_inner's oval re-read on the same vertices after they moved (a resize keeps the vertex order)."""
    o, u, v = frame
    q = np.asarray(mesh.vertices, float)[wall_vertices] - o
    _, ax1, ax2, _ = _fit_ellipse(q @ u, q @ v)
    return 2 * ax1, 2 * ax2


# ---------------------------------------------------------------------------------------------
# Head-preserving resize
# ---------------------------------------------------------------------------------------------
def _polar(mesh_pts, hole):
    a, h = hole.axis, hole.head
    s = np.cross(a, h)
    q = mesh_pts - hole.center
    x, y, z = q @ h, q @ s, q @ a
    return np.arctan2(y, x), np.hypot(x, y), z, s


def _head_extent(pts, hole, bin_deg, margin_deg):
    phi, r, _, _ = _polar(pts, hole)
    r0 = hole.id_mm / 2
    deg = np.degrees(phi)
    nb = round(360 / bin_deg)
    idx = np.clip(((deg + 180) / bin_deg).astype(int), 0, nb - 1)
    r_out = np.full(nb, -np.inf)
    np.maximum.at(r_out, idx, r)
    centers = -180 + bin_deg * (np.arange(nb) + 0.5)
    bot = (np.abs(centers) > 150) & np.isfinite(r_out)
    tb = float(np.median(r_out[bot]) - r0) if bot.any() else 1.0
    thr = r0 + max(1.5 * tb, tb + 0.8)
    # heads alternate tall prongs and low cradles every few degrees: judge each bin by its +-5 deg window
    from scipy.ndimage import maximum_filter1d
    r_out_w = maximum_filter1d(r_out, size=2 * int(round(5 / bin_deg)) + 1, mode='wrap')
    headish = ~np.isfinite(r_out) | (r_out_w > thr)

    def extent(sign):
        last, miss = 0.0, 0
        for k in range(nb // 2):
            c = sign * (k + 0.5) * bin_deg
            if headish[int((c + 180) / bin_deg) % nb]:
                last, miss = abs(c) + bin_deg / 2, 0
            else:
                miss += 1
                if miss >= 3:
                    break
        return min(last + margin_deg, 150.0)
    return extent(+1), extent(-1), tb


def detect_head(mesh, hole, bin_deg=2.0, margin_deg=2.0):
    """Angular extent of the head sector, in deg from the head direction on each side (+s, -s).

    The head is where the ring stops looking like a shank: metal (within +-5 deg) reaches higher above
    the finger than max(1.5 x, +0.8 mm) the bottom thickness, or there is no metal (open C ends).
    Cathedral shoulders and the open arch under them count as shank: they must bend with the size,
    otherwise a rigid pair of shoulders sits wider than the new finger circle. The head direction is then re-centred on the middle of that sector
    (the outermost points can sit off-centre, e.g. one tall claw).
    Returns (left_deg, right_deg, bottom_thickness, head_direction)."""
    pts = _surface_points(mesh, spacing=0.1, cap=300_000)
    left, right, tb = _head_extent(pts, hole, bin_deg, margin_deg)
    if abs(left - right) > bin_deg:
        th = math.radians((left - right) / 2)
        s = np.cross(hole.axis, hole.head)
        hole = FingerHole(hole.id_mm, hole.axis, hole.center, math.cos(th) * hole.head + math.sin(th) * s)
        left, right, tb = _head_extent(pts, hole, bin_deg, margin_deg)
    return left, right, tb, hole.head


def _smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


ALL_AROUND_DEG = 90.0  # a "head" wider than this per side is ornament all around the band (a1, 1.stl)


def rigid_lift(qh, qs, r0, r1):
    """resize_ring's head lift: how far the rigid head moves along its direction so every head point (qh along the
    head direction, qs sideways, from the bore centre) clears the new finger circle r1; at least r1 - r0."""
    hp = np.abs(qs) < r1
    need = np.sqrt(r1 ** 2 - qs[hp] ** 2) - qh[hp] if hp.any() else np.array([r1 - r0])
    return float(max(r1 - r0, need.max()))


def resize_ring(ring_mesh, target_id_mm, blend_deg=35.0, hole=None, head_deg=None):
    """Resize a ring to target_id_mm keeping the head RIGID (translated only, never scaled).

    Shank: every point keeps its height above the bore (r -> r + dr), so the section (W x T) is
    unchanged; its angles are spread evenly between the head's new attachment angle and the bottom,
    so the arc length changes by ~ID1/ID0 (features along the band, e.g. pave holes, stretch with it). Head sector: translated along
    the head direction by `lift` (>= dr, raised further if a curved head underside would otherwise
    sit inside the new finger circle). Blend zone (blend_deg past each side of the head sector): the
    mismatch between the two at the sector boundary decays with a smoothstep, clamped outside the bore.

    All-around designs (head sector > ALL_AROUND_DEG per side, e.g. ornament on 3/4 of the band): no
    rigid head can follow the new circle (its lift would be ~dr / cos(sector), many mm), so the whole
    ring is bent: r -> r + dr at unchanged angles. Sections are kept; features along the band stretch by
    (r + dr) / r, reported as 'stretch'.

    Returns a new trimesh with the same faces; mesh.metadata['resize'] holds the numbers.
    """
    hole = hole or find_finger_hole(ring_mesh)
    if head_deg is None:
        left, right, tb, head_dir = detect_head(ring_mesh, hole)
        hole = FingerHole(hole.id_mm, hole.axis, hole.center, head_dir)
    else:
        left, right = head_deg if isinstance(head_deg, (tuple, list)) else (head_deg, head_deg)
        tb = float('nan')
    detected = (left, right)
    all_around = max(left, right) > ALL_AROUND_DEG
    if all_around:
        left = right = 0.0
    r0, r1 = hole.id_mm / 2, target_id_mm / 2
    dr = r1 - r0
    V = np.asarray(ring_mesh.vertices, float)
    phi, r, z, s = _polar(V, hole)
    a, h = hole.axis, hole.head
    side = np.where(phi >= 0, left, right)
    dphi = np.abs(np.degrees(phi)) - side  # <= 0 inside the head sector
    in_head = (dphi <= 0) & (not all_around)

    lift = rigid_lift((r * np.cos(phi))[in_head], (r * np.sin(phi))[in_head], r0, r1)

    # Shank: keep the height above the bore (r -> r + dr) and spread the angles evenly between the
    # bottom and the head's new attachment angle (where its bore corner lands after the lift).
    # Blend: at the sector boundary, a point at height t above the bore must land exactly where the
    # rigid head puts it; that mismatch (angle and radius, a function of t) decays to zero over
    # blend_deg with a smoothstep. Nothing of the rigid motion is extrapolated into the shank.
    ph = np.radians(side)
    ph_new = np.arctan2(r0 * np.sin(ph), r0 * np.cos(ph) + lift)
    k = (np.pi - ph_new) / (np.pi - ph)
    t = r - r0
    bx, by = (r0 + t) * np.cos(ph) + lift, (r0 + t) * np.sin(ph)
    d_ang = np.arctan2(by, bx) - ph_new
    d_rad = np.hypot(bx, by) - (r1 + t)
    g = 1 - _smoothstep(dphi / blend_deg)
    phi_n = np.sign(phi) * (ph_new + (np.abs(phi) - ph) * k + g * d_ang)
    r_n = np.maximum(r + dr + g * d_rad, r1)
    out = hole.center + np.outer(z, a) + np.outer(r_n * np.cos(phi_n), h) + np.outer(r_n * np.sin(phi_n), s)
    out[in_head] = V[in_head] + lift * h  # exact rigid translation
    res = trimesh.Trimesh(out, np.asarray(ring_mesh.faces), process=False)
    res.metadata['resize'] = dict(id_before=hole.id_mm, id_target=target_id_mm, lift=lift, dr=dr,
                                  head_deg=(left, right), detected_head_deg=detected, blend_deg=blend_deg, bottom_t=tb,
                                  mode='all_around' if all_around else 'rigid_head', stretch=r1 / r0,
                                  head_vertex_mask=in_head, axis=a, center=hole.center, head_dir=h)
    return res


def resize_exact(ring_mesh, target_id_mm, tol_mm=0.005, max_iter=4, blend_deg=35.0):
    """resize_ring, then measure: a rigid head's bore is not on the new circle (shrinking leaves its
    corners outside it, 1 (158): +0.07 mm), so the aim is corrected by the measured error until the
    measured ID is within tol_mm of the target. The head and shank detection run once, on the input.

    Connectivity is verified (issue #88): the resized ring must not have more solid bodies than the input
    (`bodies_before` / `bodies_after` in the metadata), else DetachedError. An input that is already more
    than one body (e.g. a sculpted top resting on a thin shank at a point) is reported, not repaired here:
    it is the caller's job to fuse it before casting."""
    before = solid_bodies(ring_mesh)
    hole = find_finger_hole(ring_mesh)
    left, right, tb, head_dir = detect_head(ring_mesh, hole)
    hole = FingerHole(hole.id_mm, hole.axis, hole.center, head_dir)
    aim, trace = target_id_mm, []
    for _ in range(max_iter):
        out = resize_ring(ring_mesh, aim, blend_deg=blend_deg, hole=hole, head_deg=(left, right))
        got = measure_id(out)
        trace.append((round(aim, 4), round(got, 4)))
        if abs(got - target_id_mm) <= tol_mm:
            break
        if len(trace) > 1 and trace[-1][1] != trace[-2][1]:  # secant on aim -> measured
            (a0, g0), (a1, g1) = trace[-2], trace[-1]
            aim = a1 + (target_id_mm - g1) * (a1 - a0) / (g1 - g0)
        else:
            aim -= got - target_id_mm
    after = solid_bodies(out)
    out.metadata['resize'].update(id_target=target_id_mm, id_aim=trace[-1][0], id_measured=got, bottom_t=tb,
                                  iterations=trace, bodies_before=len(before), bodies_after=len(after))
    if len(after) > len(before):
        raise DetachedError(f'resize to ID {target_id_mm:.3f} split the ring: {len(before)} solid bodies -> '
                            f'{len(after)} ({[round(v, 2) for v in after]} mm3)')
    return out


# ---------------------------------------------------------------------------------------------
# Open and non-circular shanks (issue #70): bypass, coil/wrap, between-the-finger, open / toi-et-moi,
# split, double band, open cuff
# ---------------------------------------------------------------------------------------------
# The ring size of every family is still the max inscribed circle of the projection along the finger axis
# (the finger meets the inner-most surface of every turn, strand or end). What differs is what must stay
# rigid. resize_open generalises resize_ring from one rigid head to several rigid SECTORS (angular ranges
# about the finger axis, through every turn and strand):
#   - sculpted heads and terminals (metal much taller above the bore than the shank section),
#   - the two ends around an open gap, moved TOGETHER with the terminals between them, so the gap (toi-et-moi,
#     between-the-finger, open ring, cuff opening) is kept exactly at its designer value.
# The free arcs between sectors bend exactly like resize_ring's shank: every point keeps its height above the
# bore and its axial position (so a coil's pitch, a bypass's side clearance, a split's or a double band's
# strand gap and every section W x T are unchanged); its angle is spread evenly between the sectors' new
# attachment angles; a smoothstep blend absorbs the height-dependent mismatch at each sector edge.
# Rings bend by a constant radial offset (the bore stays round); bangles and cuffs ('scale') scale their inner
# profile, so an oval keeps its aspect and its section.
OPEN_FAMILIES = ('closed', 'bypass', 'coil', 'between', 'open', 'split', 'double', 'cuff')
STYLE_FAMILY = {'shank.bypass': 'bypass', 'shank.crossover': 'bypass', 'shank.split': 'split',
                'shank.wire_bundle': 'double', 'shank.twisted': 'double'}
GAP_CONVENTIONS = {  # designer and brand conventions for the open gap (mm); kept exactly by the resize
    'bypass': (1.0, None),   # side clearance where the ends pass (issue #70)
    'coil': (0.4, None),     # between turns: pitch = section W + gap (casting fill needs >= 0.4, CONVENTIONS §4)
    'open': (1.0, None),     # toi-et-moi / open ring: the heads must not touch
    'between': (1.0, None),
    'cuff': (25.0, 35.0),    # TAKIM 6 27.8; brands 27-35 (knowledge/expert/sizing_findings vs_cuff_gap)
}
CUFF_EASE_MM = 9.8  # inner perimeter - wrist of the designer's medium oval (bracelet.oval_for_wrist)


def _circ_runs(mask):
    """(start, length) of the True runs of a circular boolean array."""
    n = len(mask)
    if mask.all():
        return [(0, n)]
    if not mask.any():
        return []
    k0 = int(np.argmin(mask))  # a False bin: start scanning there so no run is cut by the wrap
    runs, start = [], None
    for j in range(1, n + 1):
        i = (k0 + j) % n
        if mask[i] and start is None:
            start = j
        if not mask[i] and start is not None:
            runs.append(((k0 + start) % n, j - start))
            start = None
    return runs


def shank_profile(mesh, hole, bin_deg=2.0):
    """Per angular bin about the finger axis (angle 0 = hole.head): material count, inner and outer radius of the
    projection, section height T = r_out - r_in, and the number of separate strands at the bore (z clusters of
    the inner-most material, split at > 0.4 mm). Also the smooth inner profile rho(phi), gaps interpolated."""
    from scipy.ndimage import median_filter, uniform_filter1d

    P = _surface_points(mesh, spacing=0.08, cap=500_000)
    phi, r, z, _ = _polar(P, hole)
    nb = round(360 / bin_deg)
    k = ((np.degrees(phi) + 180) / bin_deg).astype(int) % nb
    cnt = np.bincount(k, minlength=nb)
    r_in = np.full(nb, np.nan)
    r_out = np.full(nb, np.nan)
    strands = np.zeros(nb, int)
    z_lo = np.full(nb, np.nan)  # axial centre of the lowest strand at the bore
    z_gap = np.zeros(nb)        # largest axial clearance between strands at the bore
    order = np.argsort(k, kind='stable')
    bounds = np.searchsorted(k[order], np.arange(nb + 1))
    for b in range(nb):
        idx = order[bounds[b]:bounds[b + 1]]
        if len(idx) < 3:
            cnt[b] = 0
            continue
        rb = r[idx]
        r_in[b], r_out[b] = rb.min(), rb.max()
        zz = np.sort(z[idx][rb < rb.min() + 0.5])
        d = np.diff(zz)
        cut = np.flatnonzero(d > 0.4)
        strands[b] = 1 + len(cut)
        if len(cut):
            z_lo[b] = 0.5 * (zz[0] + zz[cut[0]])
            z_gap[b] = d[cut].max()
    empty = cnt == 0
    rho = r_in.copy()
    if empty.any():  # interpolate across gaps, circularly
        x = np.arange(nb)
        good = ~empty
        rho[empty] = np.interp(x[empty], np.r_[x[good] - nb, x[good], x[good] + nb],
                               np.r_[rho[good], rho[good], rho[good]])
    rho = uniform_filter1d(median_filter(rho, size=5, mode='wrap'), size=5, mode='wrap')
    centers = -180 + bin_deg * (np.arange(nb) + 0.5)
    return dict(bin_deg=bin_deg, centers=centers, count=cnt, empty=empty, r_in=r_in, r_out=r_out,
                t=r_out - r_in, strands=strands, z_lo=z_lo, z_gap=z_gap, rho=rho, r0=hole.id_mm / 2)


def classify_shank(mesh=None, hole=None, prof=None, style=None, open_=None, category='ring'):
    """Shank family from the geometry (a DesignSpec `shank.style` / `shank.open` refines it):
    closed (one strand all round), open (an angular gap; 'between' when the gap is flanked by terminals),
    bypass (two strands over part of the circle, one of them ending), split (two strands that merge),
    coil (two strands all round whose axial position drifts with angle), double (two strands at constant axial
    positions all round), cuff (open, wrist-sized)."""
    prof = prof or shank_profile(mesh, hole)
    bd = prof['bin_deg']
    gap_deg = float(prof['empty'].sum() * bd)
    multi = prof['strands'] >= 2
    overlap_deg = float(multi.sum() * bd)
    out = dict(gap_deg=gap_deg, overlap_deg=overlap_deg)
    if category in ('bangle', 'cuff', 'bracelet'):
        fam = 'cuff' if gap_deg > 0 else 'closed'
    elif gap_deg > 0:
        fam = 'open'
    elif overlap_deg >= 330:
        fam = 'double'
        # coil: the lowest strand's axial centre drifts by about one pitch around the circle (a double band's
        # strands stay put)
        zl = prof['z_lo'][multi]
        pitch = np.nanmedian(prof['z_gap'][multi]) + np.nanmedian(prof['t'])  # rough: clearance + a section
        if np.isfinite(zl).sum() > 10 and np.nanpercentile(zl, 95) - np.nanpercentile(zl, 5) > 0.3 * pitch:
            fam = 'coil'
    elif overlap_deg > 4 * bd:
        fam = 'bypass'
        # split: next to the two-strand run, the single strand spans (nearly) both strands' axial range
        runs = _circ_runs(multi)
        if runs and mesh is not None and hole is not None:
            V = _surface_points(mesh, spacing=0.15, cap=150_000)
            ph, r, z, _ = _polar(V, hole)
            deg = (np.degrees(ph) + 180) % 360
            s0, n = max(runs, key=lambda x: x[1])
            def span(a0, a1):  # noqa: E306
                sel = (((deg - a0) % 360) < (a1 - a0) % 360) & (r < prof['r0'] + 0.6)
                return np.ptp(z[sel]) if sel.sum() > 10 else 0.0
            both = span(s0 * bd, (s0 + n) * bd)
            ends = [span(((s0 - 3) * bd) % 360, s0 * bd), span(((s0 + n) * bd) % 360, ((s0 + n + 3) * bd) % 360)]
            if both > 0 and min(ends) >= 0.75 * both:
                fam = 'split'
    else:
        fam = 'closed'
    if style in STYLE_FAMILY and fam != 'closed':
        fam = STYLE_FAMILY[style] if fam not in ('coil', 'open', 'cuff') else fam
    if open_ and fam == 'closed':
        fam = 'open'
    out['family'] = fam
    return out


def detect_sectors(mesh, hole, prof=None, margin_deg=2.0, end_mm=2.5, merge_deg=20.0, outer=True):
    """Rigid sectors (start_deg, width_deg) about the finger axis, angle 0 = hole.head, start in [0, 360).

    A bin is rigid when metal within +-5 deg rises above max(1.5 T, T + 0.8) over the local bore (T = the
    median section height, the same rule as detect_head) or when it is empty (an open gap). outer (rings): the
    same rule on the outer metal's height above the finger circle, H = r_out - r0, as detect_head reads it: a head
    over an open gallery lifts the bore under it, so its section T stays low while its metal rises well above the
    finger (H2's marquise cluster: no bin over the T threshold, 70 deg of head by H). The bins within
    end_mm of arc next to a gap are rigid too: they are the ends that hold the gap. Rigid runs closer than
    merge_deg join (a head and a terminal beside it, two terminals across a gap, move as one). Returns
    (sectors, T); no sectors when the rigid part exceeds 2 x ALL_AROUND_DEG (ornament all round: bend all)."""
    from scipy.ndimage import maximum_filter1d

    prof = prof or shank_profile(mesh, hole)
    bd, nb = prof['bin_deg'], len(prof['t'])
    t = prof['t']
    tb = float(np.nanmedian(t))
    thr = max(1.5 * tb, tb + 0.8)
    tw = maximum_filter1d(np.nan_to_num(t, nan=-np.inf), size=2 * int(round(5 / bd)) + 1, mode='wrap')
    rigid = (tw > thr) | prof['empty']
    if outer:
        h = prof['r_out'] - prof['r0']
        hb = float(np.nanmedian(h))
        hw = maximum_filter1d(np.nan_to_num(h, nan=-np.inf), size=2 * int(round(5 / bd)) + 1, mode='wrap')
        rigid |= hw > max(1.5 * hb, hb + 0.8)
    if prof['empty'].any():
        ext = max(1, int(math.ceil(math.degrees(end_mm / prof['r0']) / bd)))
        e = prof['empty']
        grown = e.copy()
        for s in range(1, ext + 1):
            grown |= np.roll(e, s) | np.roll(e, -s)
        rigid |= grown
    # close small free runs between rigid ones
    free = _circ_runs(~rigid)
    for s, n in free:
        if n * bd < merge_deg and len(free) > 0 and rigid.any():
            rigid[(s + np.arange(n)) % nb] = True
    if rigid.sum() * bd > 2 * ALL_AROUND_DEG:
        return [], tb
    sectors = []
    for s, n in _circ_runs(rigid):
        if n * bd < 3 * bd and not prof['empty'][(s + np.arange(n)) % nb].any():
            continue  # a lone 2-4 deg spike (Tripo noise) is not a head
        a0 = (s * bd - margin_deg) % 360  # bin s starts at angle -180 + s*bd; shift to [0, 360) with 0 = head
        sectors.append(((a0 - 180) % 360, n * bd + 2 * margin_deg))
    return sectors, tb


def _locate(theta, sectors):
    """For angles theta (deg, [0,360)): the index of the sector holding each angle, -1 when free."""
    sec = np.full(len(theta), -1)
    for i, (a, w) in enumerate(sectors):
        sec[((theta - a) % 360) < w] = i
    return sec


def resize_open(mesh, target_id_mm, hole=None, sectors=None, mode='offset', blend_deg=35.0, prof=None,
                id_range=RING_ID_RANGE, size_mm=None):
    """Resize an open or non-circular shank to target_id_mm with every sector RIGID (translated only).

    mode 'offset' (rings): the bore stays round, every shank point moves out by dr = r1 - r0 at its height.
    mode 'scale' (bangles, cuffs): the inner profile rho(phi) scales by r1 / r0 (an oval keeps its aspect).
    size_mm: the piece's current size that target_id_mm replaces (default the inscribed ID; cuffs and bangles
    pass the inner oval's minor axis, see piece_size).
    Sectors: from detect_sectors unless given as [(start_deg, width_deg)] (angle 0 = hole.head).
    Each sector moves along its bisector by its lift (>= the local radial move, raised further so that none of
    its metal sits inside the new finger circle). Free arcs between sectors: heights above the bore, axial
    positions and sections kept; angles spread evenly between the neighbouring sectors' new attachment angles;
    the height-dependent mismatch at each sector edge decays over blend_deg with a smoothstep.
    Returns a new trimesh with the same faces; metadata['resize'] holds the numbers and the rigid masks."""
    hole = hole or find_finger_hole(mesh, id_range=id_range)
    prof = prof or shank_profile(mesh, hole)
    if sectors is None:
        sectors, _ = detect_sectors(mesh, hole, prof, outer=mode == 'offset')
    sectors = sorted(((a % 360, w) for a, w in sectors), key=lambda x: x[0])
    size_mm = hole.id_mm if size_mm is None else size_mm
    dr, kscale = (target_id_mm - size_mm) / 2, target_id_mm / size_mm
    r0 = hole.id_mm / 2
    r1 = r0 + dr if mode == 'offset' else r0 * kscale  # the new inscribed circle: no metal may sit inside it
    bd, nb = prof['bin_deg'], len(prof['rho'])
    rho_b = prof['rho']

    def rho_at(theta_deg):  # inner profile at absolute angles (deg from the head, [0,360))
        x = ((np.asarray(theta_deg) + 180) % 360) / bd - 0.5
        return np.interp(x, np.arange(-1, nb + 1), np.r_[rho_b[-1], rho_b, rho_b[0]])

    def move_at(theta_deg):  # radial move of the free shank
        return np.full(np.shape(theta_deg), dr) if mode == 'offset' else (kscale - 1) * rho_at(theta_deg)

    V = np.asarray(mesh.vertices, float)
    phi, r, z, s_ax = _polar(V, hole)
    a_ax, h_ax = hole.axis, hole.head
    theta = np.degrees(phi) % 360
    sec = _locate(theta, sectors)

    # lift per sector: metal must clear the new finger circle r1 (and move at least the local radial move)
    lifts, dirs, edges_new = [], [], []
    for i, (a, w) in enumerate(sectors):
        c = math.radians(a + w / 2)
        m_ = sec == i
        rel = phi[m_] - c
        qh, qs = r[m_] * np.cos(rel), r[m_] * np.sin(rel)
        hp = np.abs(qs) < r1
        need = (np.sqrt(r1 ** 2 - qs[hp] ** 2) - qh[hp]).max() if hp.any() else -np.inf
        L = float(max(move_at(a + w / 2), need))
        lifts.append(L)
        dirs.append(math.cos(c) * h_ax + math.sin(c) * s_ax)
        new = []  # new attachment angle (deg) of the bore corner at each edge (start, end)
        for e in (a, a + w):
            al = math.radians(e) - c
            re = float(rho_at(e % 360)) if mode == 'scale' else r0
            new.append(math.degrees(c + math.atan2(re * math.sin(al), re * math.cos(al) + L)))
        edges_new.append(new)

    out = V.copy()
    rad_move = move_at(theta)
    if not sectors:  # all-around ornament or a plain open strand: bend everything
        r_n = r + rad_move
        phi_n = phi
        free = np.ones(len(V), bool)
    else:
        free = sec < 0
        phi_n = phi.copy()
        r_n = r + rad_move
        n = len(sectors)
        for i in range(n):  # free arc i: from the end of sector i to the start of sector i+1
            a_i, w_i = sectors[i]
            a_j, _ = sectors[(i + 1) % n]
            e0 = a_i + w_i
            span = (a_j - e0) % 360 or 360.0
            m_ = free & (((theta - e0) % 360) < span)
            if not m_.any():
                continue
            u = ((theta[m_] - e0) % 360) / span  # 0 at this edge, 1 at the next
            n0 = edges_new[i][1]
            n1 = edges_new[(i + 1) % n][0]
            new_span = (n1 - n0) % 360
            base = n0 + u * new_span
            # height-dependent residual at each edge: where the rigid sector puts the edge point at height t
            tt = r[m_] - (rho_at(theta[m_]) if mode == 'scale' else r0)
            res_ang = np.zeros(m_.sum())
            res_rad = np.zeros(m_.sum())
            for (k_sec, edge, end_new, dist) in ((i, e0, n0, u * span), ((i + 1) % n, a_j, n1, (1 - u) * span)):
                c = math.radians(sectors[k_sec][0] + sectors[k_sec][1] / 2)
                al = math.radians(edge) - c
                re = float(rho_at(edge % 360)) if mode == 'scale' else r0
                bx = (re + tt) * math.cos(al) + lifts[k_sec]
                by = (re + tt) * math.sin(al)
                d_ang = np.degrees(np.arctan2(by, bx)) - (end_new - math.degrees(c))
                d_ang = (d_ang + 180) % 360 - 180
                d_rad = np.hypot(bx, by) - (re + float(move_at(edge % 360)) + tt)
                g = 1 - _smoothstep(dist / blend_deg)
                res_ang += g * d_ang
                res_rad += g * d_rad
            phi_n[m_] = np.radians(base + res_ang)
            r_n[m_] = r[m_] + rad_move[m_] + res_rad
    if mode == 'offset':
        r_n = np.where(free, np.maximum(r_n, r1), r_n)
    q = hole.center + np.outer(z, a_ax) + np.outer(r_n * np.cos(phi_n), h_ax) + np.outer(r_n * np.sin(phi_n), s_ax)
    out[free] = q[free]
    rigid_masks = []
    for i in range(len(sectors)):
        m_ = sec == i
        out[m_] = V[m_] + lifts[i] * dirs[i]  # exact rigid translation
        rigid_masks.append(m_)
    res = trimesh.Trimesh(out, np.asarray(mesh.faces), process=False)
    res.metadata['resize'] = dict(id_before=size_mm, id_target=target_id_mm, dr=dr, mode=mode,
                                  sectors=[(round(a, 2), round(w, 2)) for a, w in sectors],
                                  lifts=lifts, sector_dirs=[d.tolist() for d in dirs],
                                  rigid_masks=rigid_masks, axis=a_ax, center=hole.center, head_dir=h_ax,
                                  blend_deg=blend_deg, stretch=kscale if mode == 'scale' else r1 / r0)
    return res


def end_gap(mesh, hole, prof=None):
    """The open gap the design keeps (mm): for an angular gap, the chord between the material on either side of
    it; for two strands over part of the circle (bypass, coil, split, double), the largest axial clearance
    between the strands at the bore (a bypass's side clearance, a coil's pitch minus its section W).
    None when there is neither (e.g. toi-et-moi pearls that hide their gap in projection: it sits inside one
    rigid sector and is kept exactly)."""
    prof = prof or shank_profile(mesh, hole)
    bd = prof['bin_deg']
    P = _surface_points(mesh, spacing=0.08, cap=500_000)
    phi, r, z, _ = _polar(P, hole)
    deg = (np.degrees(phi) + 180) % 360
    runs = _circ_runs(prof['empty'])
    if runs:
        from scipy.spatial import cKDTree
        s, n = max(runs, key=lambda x: x[1])
        a0, a1 = s * bd, (s + n) * bd
        left = ((a0 - deg) % 360) < 3 * bd
        right = ((deg - a1) % 360) < 3 * bd
        if left.sum() and right.sum():
            return float(cKDTree(P[left]).query(P[right])[0].min())
        return None
    multi = prof['strands'] >= 2
    if not multi.any():
        return None
    return float(prof['z_gap'][multi].max())


def piece_size(mesh, category='ring'):
    """The size a piece is ordered by (mm): rings, the inscribed finger ID (measure_id); bangles and cuffs, the
    inner oval's minor axis read across any gap (measure_inner), which a cuff's gap would otherwise enlarge."""
    rng = id_range_for(category)
    if category in ('bangle', 'cuff', 'bracelet'):  # dense meshes: vertices only, so a resize is measured stably
        return measure_inner(mesh, id_range=rng, vertices_only=len(mesh.vertices) >= 30_000)['minor_mm']
    return measure_id(mesh, id_range=rng)


def cuff_target_id(wrist_mm, aspect=1.0, ease_mm=CUFF_EASE_MM):
    """Inner minor axis of a cuff or bangle for a wrist (the size piece_size measures): inner perimeter = wrist + ease, at the
    piece's own aspect major / minor (the designer medium oval 60.3 x 50.8 fits a 165 mm wrist)."""
    from scipy.optimize import brentq

    def per(b):
        a = aspect * b
        h = ((a - b) / (a + b)) ** 2
        return math.pi * (a + b) * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))
    return 2 * brentq(lambda b: per(b) - (wrist_mm + ease_mm), 5, 200)


def resize_shank(mesh, target_id_mm, category='ring', style=None, open_=None, tol_mm=0.005, max_iter=6,
                 blend_deg=35.0):
    """Exact head-rigid resize of any shank family (rings: target = finger ID; bangles/cuffs: the inner oval's
    minor axis, see piece_size and cuff_target_id). A closed one-strand ring goes through resize_exact unchanged; every
    other family through resize_open, refined on the measured ID like resize_exact. The open gap
    (end_gap) is measured before and after; the number of solid bodies must not grow (DetachedError)."""
    id_range = id_range_for(category)
    hole = find_finger_hole(mesh, id_range=id_range)
    prof = shank_profile(mesh, hole)
    cls = classify_shank(mesh, hole, prof, style=style, open_=open_, category=category)
    fam = cls['family']
    if fam == 'closed' and category not in ('bangle', 'cuff', 'bracelet'):
        out = resize_exact(mesh, target_id_mm, tol_mm=tol_mm, blend_deg=blend_deg)
        out.metadata['resize'].update(family='closed', **{k: v for k, v in cls.items() if k != 'family'})
        return out
    mode = 'scale' if category in ('bangle', 'cuff', 'bracelet') else 'offset'
    before = solid_bodies(mesh)
    sectors, tb = detect_sectors(mesh, hole, prof, outer=mode == 'offset')
    gap0 = end_gap(mesh, hole, prof)
    if mode == 'scale':  # the cuff's inner oval, re-read on the same wall vertices after each resize: on a bumpy
        # AI surface a fresh fit picks other points each time and wanders by ~0.1 mm, which stalls the refinement
        inner = measure_inner(mesh, id_range=id_range, vertices_only=True)
        size_of = lambda o: inner_oval_on(o, inner['wall_vertices'], inner['frame'])[1]  # noqa: E731
    else:
        size_of = lambda o: piece_size(o, category)  # noqa: E731
    size0 = size_of(mesh)
    aim, trace = target_id_mm, []
    for _ in range(max_iter):
        out = resize_open(mesh, aim, hole=hole, sectors=sectors, mode=mode, blend_deg=blend_deg, prof=prof,
                          id_range=id_range, size_mm=size0)
        got = size_of(out)
        trace.append((round(aim, 4), round(got, 4)))
        if abs(got - target_id_mm) <= tol_mm:
            break
        if len(trace) > 1 and trace[-1][1] != trace[-2][1]:
            (a0, g0), (a1, g1) = trace[-2], trace[-1]
            aim = a1 + (target_id_mm - g1) * (a1 - a0) / (g1 - g0)
        else:
            aim -= got - target_id_mm
    after = solid_bodies(out)
    hole1 = find_finger_hole(out, id_range=id_range)
    gap1 = end_gap(out, hole1, shank_profile(out, hole1))
    out.metadata['resize'].update(id_target=target_id_mm, id_aim=trace[-1][0], id_measured=got, bottom_t=tb,
                                  iterations=trace, bodies_before=len(before), bodies_after=len(after),
                                  family=fam, gap_before=gap0, gap_after=gap1,
                                  **{k: v for k, v in cls.items() if k != 'family'})
    if len(after) > len(before):
        raise DetachedError(f'resize to ID {target_id_mm:.3f} split the piece: {len(before)} solid bodies -> '
                            f'{len(after)}')
    return out


# ---------------------------------------------------------------------------------------------
# Parametric open-shank families: a section swept along a path, plus sculpted terminals
# ---------------------------------------------------------------------------------------------
def _round_rect(w, t, edge=0.15, n_corner=3):
    """Section polygon (radial u in [0, t], axial v in [-w/2, w/2]), counter-clockwise, inner face at u = 0."""
    e = min(edge, 0.3 * min(w, t))
    pts = []
    for cu, cv, a0 in ((t - e, w / 2 - e, 0), (e, w / 2 - e, 90), (e, -w / 2 + e, 180), (t - e, -w / 2 + e, 270)):
        for k in range(n_corner + 1):
            a = math.radians(a0 + 90 * k / n_corner)
            pts.append((cu + e * math.cos(a), cv + e * math.sin(a)))
    return np.array(pts)


def sweep_section(path, section, closed=False, radial=None):
    """Watertight tube: `section` (u radial, v along the binormal) swept along `path` (N x 3, finger axis Y). The
    inner face u = 0 lies on the path. radial: N x 3 outward directions (default: away from the Y axis)."""
    path = np.asarray(path, float)
    T = np.gradient(path, axis=0)
    if closed:
        T = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    R = np.c_[path[:, 0], np.zeros(len(path)), path[:, 2]] if radial is None else np.asarray(radial, float)
    R = R - T * np.sum(R * T, 1)[:, None]
    R /= np.linalg.norm(R, axis=1)[:, None]
    B = np.cross(T, R)
    ns, n = len(section), len(path)
    V = (path[:, None, :] + section[None, :, 0, None] * R[:, None, :] + section[None, :, 1, None] * B[:, None, :])
    V = V.reshape(-1, 3)
    F = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        j = (i + 1) % n
        for k in range(ns):
            k2 = (k + 1) % ns
            a, b, c, d = i * ns + k, i * ns + k2, j * ns + k2, j * ns + k
            F += [(a, b, c), (a, c, d)]
    if not closed:  # fan caps
        c0, c1 = len(V), len(V) + 1
        V = np.vstack([V, path[0] + R[0] * section[:, 0].mean(), path[-1] + R[-1] * section[:, 0].mean()])
        for k in range(ns):
            k2 = (k + 1) % ns
            F += [(c0, k2, k), (c1, (n - 1) * ns + k, (n - 1) * ns + k2)]
    m = trimesh.Trimesh(V, np.array(F), process=True)
    trimesh.repair.fix_normals(m)
    return m


def _ring_pt(r, theta, y=0.0):
    """Point on the finger circle: theta from the bottom (-Z) toward +X, finger axis Y."""
    return np.array([r * math.sin(theta), y, -r * math.cos(theta)])


def _terminal(center, radius, outward, lift=0.6):
    """A sculpted terminal (head, pearl, flower): a sphere resting on the strand, lifted outward."""
    s = trimesh.creation.icosphere(subdivisions=3, radius=radius)
    s.apply_translation(np.asarray(center) + np.asarray(outward) * (radius * 0.5 + lift))
    return s


def make_open_shank(id_mm, family, width=2.0, thick=1.6, gap=1.2, overlap_deg=25.0, turns=2.0,
                    terminal_r=2.6, gap_deg=40.0, n=720):
    """Synthetic shank of each open/non-circular family, exact inner circle at id_mm (finger axis Y,
    terminals at the top +Z):
      bypass   one strand over 360 + overlap_deg, its ends passing side by side with `gap` clearance; a terminal
               on each end
      coil     `turns` helical turns, pitch = width + gap; a head on one end
      between  open C with a gap_deg gap at the top and a large terminal on each end (between-the-finger)
      open     toi-et-moi: open C, a pearl on each end, `gap` between the pearls
      split    one strand that splits into two strands (gap apart) over the top half, with a head on top
      double   two closed strands (gap apart) joined by a head
      cuff     wrist piece: oval inner (1.2:1, id_mm = minor axis), 27.8 mm gap at the back, terminals at the
               ends (scale the section to a cuff yourself)
    Returns one watertight manifold (manifold3d union)."""
    r = id_mm / 2
    sec = _round_rect(width, thick)
    parts = []
    up = np.array([0, 0, 1.0])
    if family == 'bypass':
        span = 2 * math.pi + math.radians(overlap_deg)
        th0 = math.pi - math.radians(overlap_deg) / 2
        ts = th0 + span * np.linspace(0, 1, n)
        off = (width + gap) / 2
        ys = -off * np.cos(math.pi * np.linspace(0, 1, n))
        path = np.array([_ring_pt(r, t, y) for t, y in zip(ts, ys)])
        parts.append(sweep_section(path, sec))
        for i in (0, -1):
            out = path[i] * np.array([1, 0, 1]) / r
            parts.append(_terminal(path[i] + out * thick, terminal_r * 0.8, out))
    elif family == 'coil':
        pitch = width + gap
        ts = np.linspace(0, 2 * math.pi * turns, n)
        ys = pitch * (ts / (2 * math.pi) - turns / 2)
        path = np.array([_ring_pt(r, t + math.pi, y) for t, y in zip(ts, ys)])
        parts.append(sweep_section(path, sec))
        out = path[-1] * np.array([1, 0, 1]) / r
        parts.append(_terminal(path[-1] + out * thick, terminal_r * 0.8, out))
    elif family in ('between', 'open'):
        g = math.radians(gap_deg) if family == 'between' else None
        if family == 'open':  # pearls of radius terminal_r with `gap` between them at the top
            g = 2 * math.asin(min(0.99, (terminal_r + gap / 2) / (r + thick + terminal_r * 0.5)))
        ts = np.linspace(math.pi + g / 2, 3 * math.pi - g / 2, n)
        path = np.array([_ring_pt(r, t) for t in ts])
        parts.append(sweep_section(path, sec))
        for i in (0, -1):
            out = path[i] * np.array([1, 0, 1]) / r
            tr = terminal_r * (1.2 if family == 'between' else 1.0)
            parts.append(_terminal(path[i] + out * thick, tr, out, lift=0.0 if family == 'open' else 0.6))
    elif family == 'split':
        parts.append(sweep_section(np.array([_ring_pt(r, t) for t in np.linspace(-0.6 * math.pi, 0.6 * math.pi, n)]),
                                   sec))  # the single lower strand, overlapping the two upper strands at the joins
        off = (width + gap) / 2
        for sgn in (-1, 1):
            tt = np.linspace(0.45 * math.pi, 1.55 * math.pi, n)
            f = np.clip((np.abs(tt - math.pi) - 0.55 * math.pi) / (-0.3 * math.pi), 0, 1)  # 0 at the joins, 1 at top
            ys = sgn * off * (f * f * (3 - 2 * f))
            parts.append(sweep_section(np.array([_ring_pt(r, t, y) for t, y in zip(tt, ys)]), sec))
        parts.append(_terminal(_ring_pt(r + thick, math.pi), terminal_r, up))
    elif family == 'double':
        off = (width + gap) / 2
        ts = np.linspace(0, 2 * math.pi, n, endpoint=False)
        for sgn in (-1, 1):
            parts.append(sweep_section(np.array([_ring_pt(r, t, sgn * off) for t in ts]), sec, closed=True))
        head = trimesh.creation.box(extents=(2 * terminal_r, 2 * off + width, 2.0))
        head.apply_translation([0, 0, r + thick + 0.6])
        parts.append(head)
    elif family == 'cuff':
        a, b = 1.2 * r, r
        gap_mm = 27.8
        per = np.linspace(0, 2 * math.pi, 4 * n)
        pts = np.c_[a * np.sin(per), np.zeros_like(per), b * np.cos(per)]  # starts at the top (+Z)
        keep = np.hypot(pts[:, 0], pts[:, 2] + b) > gap_mm / 2  # gap at the back (-Z)
        idx = np.flatnonzero(keep)
        path = pts[idx]
        nrm = np.c_[pts[idx, 0] / a ** 2, np.zeros(len(idx)), pts[idx, 2] / b ** 2]
        path = np.roll(path, -int(np.argmax(np.diff(idx) > 1)) - 1, 0)  # start right after the gap
        nrm = np.roll(nrm, -int(np.argmax(np.diff(idx) > 1)) - 1, 0)
        parts.append(sweep_section(path, sec, radial=nrm))
        for i in (0, -1):
            out = nrm[i] / np.linalg.norm(nrm[i])
            parts.append(_terminal(path[i] + out * thick, terminal_r, out))
    else:
        raise ValueError(f'unknown family {family!r}; one of {OPEN_FAMILIES[1:]}')
    return union(parts)


# ---------------------------------------------------------------------------------------------
# Wide rigid figures, two-bore rings and body-as-shank (issue #70, remaining items 3, 2, 1)
# ---------------------------------------------------------------------------------------------
# 3. A rigid sector cannot follow a much bigger (or smaller) finger: its inner arc keeps radius r0 while the
#    finger circle becomes r1, so after the lift that clears the new circle, the middle (growing) or the ends
#    (shrinking) stand off the finger by the RELIEF. A photo has no absolute scale (job.NOMINAL_MM is a guess),
#    so the figure is scaled to a reference ring size (the trade's sample size) and only pulled toward the
#    ordered size as far as the relief allows: the figure keeps one real size across ring sizes, and the
#    shank absorbs the rest with every figure still sitting on the finger.
REF_ID_MM = US_ID0 + US_STEP * 6.5  # US 6.5 = 16.91: the middle of the women's sample sizes (6-7) a photo shows
RELIEF_MAX_MM = 0.3  # a figure standing off the finger by less than the 0.3 gap rule (repair closes < 0.3) sits on it


def sector_relief(r0, r1, width_deg, n=181):
    """Largest stand-off (mm) of a rigid sector's inner arc (radius r0, width_deg about the finger axis) from the new
    finger circle r1 after resize_open's lift (>= r1 - r0, raised until no metal is inside r1). A worst case: the
    sector touches the old circle over its whole width (a figure lying on the finger)."""
    a = np.radians(np.linspace(-width_deg / 2, width_deg / 2, n))
    qh, qs = r0 * np.cos(a), r0 * np.sin(a)
    hp = np.abs(qs) < r1
    need = float((np.sqrt(r1 ** 2 - qs[hp] ** 2) - qh[hp]).max()) if hp.any() else -np.inf
    lift = max(r1 - r0, need)
    return float((np.hypot(qh + lift, qs) - r1).max())


def nominal_scale_id(target_id_mm, widths_deg=(), ref_id_mm=REF_ID_MM, relief_max_mm=RELIEF_MAX_MM, relief_fn=None):
    """The finger-hole ID to scale an AI piece to before the shank is resized to target_id_mm: as close to the
    reference size as the relief allows (<= relief_max_mm). relief_fn (figure_relief_fn of the actual piece) gives
    the relief its sectors would really get; without it, the worst case of the widest rigid sector (sector_relief:
    the sector lying on the finger over its whole width). No sectors (everything bends): the reference itself.
    Never above the order: a figure scaled up past it gains hot-spot masses for nothing (CB09 at US 5, scaled to
    16.57 for a 15.69 order, failed castability flow with 24 feeders where scaled to the order it warns), so an
    order at or below the reference keeps the whole piece at the order."""
    if target_id_mm <= ref_id_mm:
        return float(target_id_mm)
    w = max(widths_deg, default=0.0)

    def rel(s):
        if relief_fn is not None:
            return relief_fn(s, target_id_mm)
        return sector_relief(s / 2, target_id_mm / 2, w)
    if rel(ref_id_mm) <= relief_max_mm:
        return float(ref_id_mm)
    ok, bad = float(target_id_mm), float(ref_id_mm)  # rel(target) = 0
    for _ in range(40):
        mid = 0.5 * (ok + bad)
        ok, bad = (mid, bad) if rel(mid) <= relief_max_mm else (ok, mid)
    return ok


def figure_relief_fn(mesh, hole=None, sectors=None, touch_mm=0.3, bin_deg=2.0, cap=60_000):
    """relief(scale_id, target_id): the relief resize_open would add (measured_relief's definition) if the piece
    were scaled about its bore centre to finger ID scale_id and then resized to target_id, predicted from the rigid
    sectors' own vertices (resize_open's lift, then the touching bins' innermost metal). Cheap: no resize is run.
    NOT a bound: it ignores resize_shank's refinement and where the finger circle settles, and on CB03 it predicted
    0.30 where the resize left 1.0-1.3 mm (analysis/OPEN_SHANKS.md Part 2). The job uses the worst-case
    sector_relief; this is a diagnostic."""
    hole = hole or find_finger_hole(mesh)
    if sectors is None:
        sectors, _ = detect_sectors(mesh, hole)
    V = np.asarray(mesh.vertices, float)
    phi, r, _, _ = _polar(V, hole)
    theta = np.degrees(phi) % 360
    sec = _locate(theta, sectors)
    r0 = hole.id_mm / 2
    data = []
    rng = np.random.default_rng(0)
    for i, (a, w) in enumerate(sectors):
        idx = np.flatnonzero(sec == i)
        if len(idx) > cap:
            idx = rng.choice(idx, cap, replace=False)
        c = math.radians(a + w / 2)
        rel = phi[idx] - c
        k = ((theta[idx] / bin_deg).astype(int))
        data.append((r[idx] * np.cos(rel), r[idx] * np.sin(rel), r[idx], k, a + w / 2))

    def relief(scale_id, target_id):
        f = scale_id / (2 * r0)
        rs0, r1 = r0 * f, target_id / 2
        worst = 0.0
        for qh, qs, rr, k, mid in data:
            qh, qs, rr = qh * f, qs * f, rr * f
            hp = np.abs(qs) < r1
            need = float((np.sqrt(r1 ** 2 - qs[hp] ** 2) - qh[hp]).max()) if hp.any() else -np.inf
            L = max(r1 - rs0, need)
            r_out = np.hypot(qh + L, qs)
            for b in np.unique(k[rr < rs0 + touch_mm]):
                sel = k == b
                worst = max(worst, float((r_out[sel].min() - r1) - (rr[sel].min() - rs0)))
        return worst
    return relief


def measured_relief(src, out, hole1=None, touch_mm=0.3, bin_deg=2.0):
    """Relief actually added by a resize (mm): over the rigid sectors' bins where the input's metal touched its
    finger circle (within touch_mm), the largest growth of that metal's stand-off from the finger circle
    (output stand-off - input stand-off; the AI's own small stand-offs are not counted).
    out: a resize_open / resize_shank result (metadata['resize'] with the rigid masks); hole1: its finger hole
    (default find_finger_hole(out))."""
    md = out.metadata['resize']
    masks = md.get('rigid_masks') or []
    if not masks:
        return 0.0
    a, c = np.asarray(md['axis'], float), np.asarray(md['center'], float)
    h = np.asarray(md['head_dir'], float)
    hole0 = FingerHole(float(md['id_before']), a, c, h)
    r0 = hole0.id_mm / 2
    hole1 = hole1 or find_finger_hole(out)
    r1 = hole1.id_mm / 2
    V0, V1 = np.asarray(src.vertices, float), np.asarray(out.vertices, float)
    worst = 0.0
    for m_ in masks:
        phi, r_in, _, _ = _polar(V0[m_], hole0)
        _, r_out, _, _ = _polar(V1[m_], FingerHole(hole1.id_mm, hole1.axis, hole1.center, h))
        k = ((np.degrees(phi) % 360) / bin_deg).astype(int)
        for b in np.unique(k[r_in < r0 + touch_mm]):
            sel = k == b
            worst = max(worst, float((r_out[sel].min() - r1) - (r_in[sel].min() - r0)))
    return worst


# 2. Two bores side by side (one ring over two fingers): each bore is sized on its own, with everything that
#    belongs to the other bore (its band, the shared wall, the bridge or head across) one rigid sector.
def _disc_points(c, r, step=0.25):
    g = np.arange(-r, r + step, step)
    gx, gy = np.meshgrid(g, g)
    G = np.c_[gx.ravel(), gy.ravel()]
    return np.asarray(c, float) + G[np.hypot(G[:, 0], G[:, 1]) <= r]


def find_finger_holes(mesh, n=2, id_range=RING_ID_RANGE):
    """The n largest finger holes through one piece, sharing the first hole's axis (find_finger_hole); each next
    hole is the largest enclosed empty circle once the holes found so far are plugged. Ordered along the line
    between the first two centres (its largest component positive), so 'first' and 'second' are stable."""
    h1 = find_finger_hole(mesh, id_range=id_range)
    u, v = _plane_frame(h1.axis, h1.head)
    P = _surface_points(mesh)
    P = P[np.random.default_rng(0).choice(len(P), min(len(P), 80_000), replace=False)]
    Q = (P - h1.center) @ np.c_[u, v]
    holes = [(np.zeros(2), h1.id_mm / 2)]
    for _ in range(n - 1):
        found = _mic_2d(np.vstack([Q] + [_disc_points(c, r) for c, r in holes]), id_range=id_range)
        if found is None:
            break
        c2 = _mic_2d(Q, start=found[0], id_range=id_range)  # refined without the plugs
        holes.append(c2 if c2 is not None else found)
    centers = [h1.center + c[0] * u + c[1] * v for c, _ in holes]
    out = []
    for i, (c, r) in enumerate(holes):
        other = centers[1 - i] if len(holes) > 1 else None
        hd = h1.head if other is None else other - centers[i]
        hd = hd - h1.axis * (h1.axis @ hd)
        out.append(FingerHole(2 * float(r), h1.axis, centers[i], hd / np.linalg.norm(hd)))
    if len(out) > 1:
        d = out[1].center - out[0].center
        d = d * np.sign(d[np.argmax(np.abs(d))])
        out.sort(key=lambda h: float(h.center @ d))
    return out


def bore_id(mesh, hole, id_range=RING_ID_RANGE):
    """Inscribed ID of one bore (the empty circle grown from hole.center in hole's plane), for pieces with more
    than one finger hole, where measure_id would read only the largest."""
    u, v = _plane_frame(hole.axis, hole.head)
    found = _mic_2d((_surface_points(mesh) - hole.center) @ np.c_[u, v], start=(0.0, 0.0), id_range=id_range)
    if found is None:
        raise ValueError('bore not found')
    return 2 * float(found[1])


def _anchored_offset(mesh, hole, other, target_id_mm, blend_mm=1.0):
    """One bore of a two-bore piece grown or shrunk to target_id_mm by re-offsetting ITS OWN band only.

    The band (metal nearer to this bore's axis than to the other's, up to the band section T above the bore) keeps
    its height above the bore and its angle, on a new circle of radius r1 internally tangent to the old one at the
    anchor: the mean direction where the band carries something taller (the head, the shared wall, the other
    bore). Everything else stays where it is. So the finger meets a true circle all round, and where the band
    joins the rigid parts it moves by only |dr| * |e(phi) - e(anchor)| (reported as seam_shift_mm); a rigid
    sector would instead lift the whole head and other bore along one direction and leave its middle or ends off
    the finger. Above T the move fades out over blend_mm (smoothstep), so the head is never deformed."""
    prof = shank_profile(mesh, hole)
    t = prof['t']
    tb = float(np.nanpercentile(t, 25))  # the plain band (the head and the other bore are the tall bins)
    tall = np.nan_to_num(t, nan=0.0) > tb + 0.5
    ang = np.radians(prof['centers'])
    n_ang = math.atan2(np.sin(ang[tall]).sum(), np.cos(ang[tall]).sum()) if tall.any() else 0.0
    spread = float(np.degrees(np.abs((ang[tall] - n_ang + math.pi) % (2 * math.pi) - math.pi)).max()) \
        if tall.any() else 0.0
    r0, r1 = hole.id_mm / 2, target_id_mm / 2
    dr = r1 - r0
    V = np.asarray(mesh.vertices, float)
    a = hole.axis
    d_self = np.linalg.norm(np.cross(V - hole.center, a), axis=1)
    d_other = np.linalg.norm(np.cross(V - other.center, a), axis=1)
    phi, r, _, s_ax = _polar(V, hole)
    h = hole.head
    g = (1 - _smoothstep((r - r0 - tb) / blend_mm)) * (d_self <= d_other)
    e_phi = np.outer(np.cos(phi), h) + np.outer(np.sin(phi), s_ax)
    e_n = math.cos(n_ang) * h + math.sin(n_ang) * s_ax
    out = V + (g * dr)[:, None] * (e_phi - e_n)
    res = trimesh.Trimesh(out, np.asarray(mesh.faces), process=False)
    return res, dict(anchor_deg=round(math.degrees(n_ang), 2), spread_deg=round(spread, 2), band_t=round(tb, 3),
                     seam_shift_mm=round(abs(dr) * 2 * math.sin(math.radians(min(spread, 180.0)) / 2), 4),
                     moved=int((g > 0).sum()))


def resize_two_bore(mesh, target_ids, tol_mm=0.005, max_iter=6):
    """Size each bore of a two-bore ring (find_finger_holes order) to its own ordered ID, one after the other, with
    _anchored_offset: each bore's band is re-offset, the head, the shared wall's far side and the other bore stay.
    Scale the AI piece by two_bore_scale first, so each bore only absorbs a small residual. Bodies must not grow
    (DetachedError). metadata['resize'] holds both bores."""
    holes = find_finger_holes(mesh, 2)
    if len(holes) < 2:
        raise ValueError('only one finger hole found: not a two-bore piece')
    before = solid_bodies(mesh)
    cur, reps = mesh, []
    for i in (0, 1):
        hole, other = holes[i], holes[1 - i]
        size0 = bore_id(cur, hole)
        hole = FingerHole(size0, hole.axis, hole.center, hole.head)
        aim, trace = target_ids[i], []
        for _ in range(max_iter):
            out, info = _anchored_offset(cur, hole, other, aim)
            got = bore_id(out, hole)
            trace.append((round(aim, 4), round(got, 4)))
            if abs(got - target_ids[i]) <= tol_mm:
                break
            if len(trace) > 1 and trace[-1][1] != trace[-2][1]:
                (a0, g0), (a1, g1) = trace[-2], trace[-1]
                aim = a1 + (target_ids[i] - g1) * (a1 - a0) / (g1 - g0)
            else:
                aim -= got - target_ids[i]
        reps.append(dict(id_before=size0, id_target=target_ids[i], id_measured=got, iterations=trace, **info))
        cur = out
    after = solid_bodies(cur)
    cur.metadata['resize'] = dict(family='two_bore', bores=reps, bodies_before=len(before), bodies_after=len(after))
    if len(after) > len(before):
        raise DetachedError(f'two-bore resize split the piece: {len(before)} solid bodies -> {len(after)}')
    return cur


def two_bore_scale(bore_ids_mm, target_ids_mm):
    """Uniform scale for a two-bore AI piece before resize_two_bore: the geometric mean of the two bores' target /
    current ratios, so the residual each bore's resize absorbs (and its relief under the head) is split evenly."""
    return math.sqrt((target_ids_mm[0] / bore_ids_mm[0]) * (target_ids_mm[1] / bore_ids_mm[1]))


def make_two_bore(id1_mm, id2_mm, width=2.0, thick=1.6, head=(4.0, 2.2)):
    """Synthetic two-bore ring: two bands (finger axis Y) side by side along X sharing a wall `thick` wide at the
    bottom of the bridge, and an ellipsoid head across both tops (head = (extra half-length, height))."""
    r1, r2 = id1_mm / 2, id2_mm / 2
    x1, x2 = -(r1 + thick / 2), r2 + thick / 2
    sec = _round_rect(width, thick)
    ts = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    parts = []
    for x, r in ((x1, r1), (x2, r2)):
        p = np.array([_ring_pt(r, t) for t in ts])
        parts.append(sweep_section(p, sec, closed=True, radial=p))
        parts[-1].apply_translation([x, 0, 0])
    rt = max(r1, r2)
    hx = (x2 - x1) / 2 + head[0]
    e = trimesh.creation.icosphere(subdivisions=4, radius=1.0)
    e.apply_scale([hx, width / 2 + 1.0, head[1]])
    e.apply_translation([(x1 + x2) / 2, 0, rt + thick + 0.5])
    parts.append(e)
    return union(parts)


# 1. Body-as-shank (CB05 tiger, serpents wrapping the finger): the AI figure IS the shank, so there is no band to
#    bend. The figure keeps its form; an inner sizing liner (a comfort band 0.8-1.0 thick, its inner face the exact
#    ordered ID) is fused inside it, and any figure metal inside the ordered bore is trimmed away.
LINER_T = 0.9      # comfort sizing liner 0.8-1.0 (issue #70)
LINER_BITE = 0.3   # the liner reaches this far into the figure's innermost metal, so the two fuse over an area
LINER_W = (1.5, 5.0)  # liner width limits (mm); it never shows beyond the figure's own width at the bore


def liner_scale_id(target_id_mm, thick=LINER_T, bite=LINER_BITE):
    """The finger-hole ID to scale a body-as-shank figure to, so that a liner `thick` thick at target_id_mm reaches
    `bite` into the figure's innermost metal."""
    return target_id_mm + 2 * (thick - bite)


def add_sizing_liner(mesh, target_id_mm, thick=LINER_T, bite=LINER_BITE, width=None, id_range=(5.0, 30.0)):
    """Fuse an inner sizing liner into a body-as-shank figure: a closed comfort band (round-edged section,
    inner face exactly at target_id_mm) centred on the figure's metal at the bore, width = the figure's narrow
    width there (10th percentile over 5 deg bins, within LINER_W) unless given. Figure metal inside the ordered
    bore is cut away first. When the figure's bore is too wide for the liner to reach `bite` into it, the liner
    is thickened to reach (reported). Returns (mesh, report)."""
    import manifold3d as m3d

    hole = find_finger_hole(mesh, id_range=id_range)
    a = hole.axis
    u, v = _plane_frame(a, hole.head)
    rt, rf = target_id_mm / 2, hole.id_mm / 2
    t_eff = max(thick, rf - rt + bite)
    t_eff = thick if t_eff < thick + 0.01 else t_eff  # within 0.01: the figure is where liner_scale_id put it
    P = _surface_points(mesh, spacing=0.1, cap=300_000)
    q = P - hole.center
    z = q @ a
    rr = np.hypot(q @ u, q @ v)
    near = rr < rt + t_eff + 1.0
    k = ((np.degrees(np.arctan2(q @ v, q @ u)) % 360) / 5).astype(int)
    spans, mids = [], []
    for b in np.unique(k[near]):
        zz = z[near & (k == b)]
        if len(zz) > 10:
            spans.append(np.ptp(zz))
            mids.append(0.5 * (zz.min() + zz.max()))
    w = float(np.clip(np.percentile(spans, 10), *LINER_W)) if width is None else float(width)
    zc = float(np.median(mids))
    origin = hole.center + zc * a
    frame = np.eye(4)
    frame[:3, 0], frame[:3, 1], frame[:3, 2] = u, a, np.cross(u, a)
    frame[:3, 3] = origin
    ts = np.linspace(0, 2 * math.pi, 720, endpoint=False)
    path = np.array([_ring_pt(rt / math.cos(math.pi / 720), t) for t in ts])  # polygon inscribed circle = rt
    liner = sweep_section(path, _round_rect(w, t_eff, edge=0.45 * t_eff), closed=True, radial=path)
    liner.apply_transform(frame)
    trimmed = 0.0
    fig = mesh
    if rf < rt:  # figure metal inside the ordered bore: cut it away
        cyl = trimesh.creation.cylinder(radius=rt / math.cos(math.pi / 256), height=float(np.ptp(z)) + 4,
                                        sections=256)
        cframe = frame.copy()
        cframe[:3, 1], cframe[:3, 2] = np.cross(u, a), a  # trimesh cylinders run along their Z
        cframe[:3, 3] = hole.center + float(np.median(z)) * a
        cyl.apply_transform(cframe)
        man = lambda m_: m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(m_.vertices, np.float32),  # noqa: E731
                                              tri_verts=np.asarray(m_.faces, np.uint32)))
        res = (man(mesh) - man(cyl)).to_mesh()
        fig = trimesh.Trimesh(res.vert_properties[:, :3], res.tri_verts, process=True)
        trimmed = float(mesh.volume - fig.volume)
    out = union([fig, liner])
    rep = dict(figure_id_mm=round(2 * rf, 4), target_id_mm=target_id_mm, liner_t=round(t_eff, 3),
               thickened=bool(t_eff > thick), liner_w=round(w, 3), trimmed_mm3=round(trimmed, 3),
               liner_mm3=round(float(liner.volume), 3))
    return out, rep


# ---------------------------------------------------------------------------------------------
# Section fit floor (issue #138): fitting a Tripo band to the recommended section never thins its metal below the floor
# ---------------------------------------------------------------------------------------------
# The floors are castability's warn floors with a small margin, so the fit never thins metal into a new warning,
# and no further: on scrollband 1.0 / 0.3 keeps the solid shank at 1.43 mm (was 0.87) for 8.32 g of 18k against the
# designer's 7.92 (part C weight: <= 1.10 x); 1.15 / 0.6 is 10.76 g, 1.36 x (analysis/SHANK_GATE_RESULTS.md §6)
FIT_FLOOR = MIN_T          # the band's wall (castability shank warn 1.0)
FIT_ORNAMENT_FLOOR = 0.3   # relief standing off the bore, shells and ledges (castability plate / wire warn 0.25)
BORE_REACH = 0.3           # a run starting this close to the bore is the band's wall, held to FIT_FLOOR
MIN_RUN = 0.05             # a thinner run is a ray grazing an edge, not metal
FIT_SKIN = 0.8            # job.FIT_SKIN: the outer layer (beads, pavé, texture) the fit moves rigidly


def layered_heights(h, t_ai, t_new, skin=FIT_SKIN):
    """job.fit_section's height map (heights above the bore, mm) for a band whose peak goes t_ai -> t_new: the outer
    L = min(skin, t_new / 2) shifts in rigidly by t_ai - t_new (beads, pavé, texture keep their height), the core
    under it is compressed by (t_new - L) / (t_ai - L). Continuous and increasing in h. (A floor in the map itself,
    keeping the metal under it in place, was tried and withdrawn: on a thin band it crushes the layer between the
    floor and the skin, H2 a 0.097 mm web, N2 wall p5 0.97 -> 0.43; SHANK_GATE_RESULTS §6.)"""
    L = np.minimum(skin, 0.5 * t_new)
    core = (t_new - L) / np.maximum(t_ai - L, 1e-6)
    return np.where(h >= t_ai - L, h - (t_ai - t_new), h * core)


def layer_runs(mesh, R, centers_deg, yc=None, w=None, step_y=0.3, edge=0.15, min_run=MIN_RUN):
    """The band's radial metal runs per angular bin (centres in deg from the head, +Z, about the finger axis Y; the
    bore centre at the origin; R the bore radius): a list per bin of (a, b) heights above the bore (mm) where a ray
    from the axis is inside metal. Sections across the finger axis every step_y mm inside the band (its middle
    1 - 2 x edge of the width, so the rounded edges don't read as thin), one ray per bin through each; runs under
    min_run are a ray grazing an edge, not metal. (0.15 was tried: it lets H2's 0.82 mm solid shank through.) A Tripo relief band has valleys and layers (scrollband: scrolls over a thin
    ground), so its peak height says nothing about how thin its metal already is."""
    import manifold3d as m3
    import shapely
    from shapely.geometry import LineString, Point
    centers_deg = np.asarray(centers_deg, float)
    nb = len(centers_deg)
    V = np.asarray(mesh.vertices, float)
    man = m3.Manifold(m3.Mesh(vert_properties=V.astype(np.float32), tri_verts=np.asarray(mesh.faces, np.uint32)))
    if yc is None or w is None:  # the band's full axial extent (vertex percentiles follow the tessellation density)
        lo, hi = V[:, 1].min(), V[:, 1].max()
        yc, w = np.full(nb, (lo + hi) / 2), np.full(nb, hi - lo)
    half = float(np.median(w)) * (0.5 - edge)
    ys = float(np.median(yc)) + np.linspace(-half, half, max(3, round(2 * half / step_y) + 1))
    rot = man.rotate([90.0, 0.0, 0.0])  # Y -> Z: slice() cuts at constant Z; (x, y) of the slice = (x, -z)
    R_out = float(np.max(np.hypot(V[:, 0], V[:, 2]))) + 1.0
    runs = [[] for _ in range(nb)]
    o = Point(0, 0)
    for y in ys:
        polys = rot.slice(float(y)).to_polygons()
        if not polys:
            continue
        geom = shapely.Polygon()
        for p in polys:  # contours, the bore and every hole included: even-odd, so a hole is not filled
            if len(p) >= 3:
                geom = shapely.symmetric_difference(geom, shapely.make_valid(shapely.Polygon(p)))
        if geom.is_empty:
            continue
        shapely.prepare(geom)
        for j, c in enumerate(np.radians(centers_deg)):
            d = np.array([np.sin(c), -np.cos(c)])  # angle c from +Z towards +X; in the slice plane +Z maps to -y
            g = geom.intersection(LineString([max(R - 0.3, 0.0) * d, R_out * d]))
            for s_ in getattr(g, 'geoms', [g]):
                if s_.geom_type == 'LineString' and s_.length >= min_run:
                    d0 = s_.distance(o)
                    runs[j].append((d0 - R, d0 + s_.length - R))
    return runs


def fit_kt_floor(t_ai, runs, floor=FIT_FLOOR, skin=FIT_SKIN, ornament_floor=FIT_ORNAMENT_FLOOR,
                 reach=BORE_REACH, kt_lo=0.35, iters=30):
    """Per bin, the least thickness ratio kt = t_new / t_ai that job.fit_section's height map (layered_heights) may
    apply without thinning the bin's metal runs (layer_runs) too far: a run that reaches the bore (within `reach`)
    is the band's wall and keeps min(its thickness, floor); relief standing off the bore (a shell, a ledge over the
    band's sides) keeps min(its thickness, ornament_floor). A relief valley or a thin wall already under the floor is
    never compressed. The map is increasing in kt, so a bisection on [kt_lo, 1]. 1 where t_ai is not a band (NaN or
    <= 0)."""
    t_ai = np.asarray(t_ai, float)
    nb = len(t_ai)
    n = max([len(r) for r in runs] + [1])
    A, B = np.full((nb, n), np.nan), np.full((nb, n), np.nan)
    for j, r in enumerate(runs):
        if r:
            A[j, :len(r)], B[j, :len(r)] = np.asarray(r, float).T
    wall = A <= reach
    A = np.maximum(A, 0.0)  # the bore wall sits at the bore: below it nothing moves
    need = np.minimum(B - A, np.where(wall, floor, ornament_floor)) - 1e-6
    T = t_ai[:, None]

    def ok(kt):
        tn = T * kt[:, None]
        got = layered_heights(B, T, tn, skin) - layered_heights(A, T, tn, skin)
        return np.all(~(got < need), axis=1)  # NaN pads pass

    lo, hi = np.full(nb, kt_lo), np.ones(nb)
    good = ok(lo)
    hi[good] = lo[good]
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        m = ok(mid)
        hi = np.where(m, mid, hi)
        lo = np.where(m, lo, mid)
    return np.where(np.isfinite(t_ai) & (t_ai > 0), hi, 1.0)


def thin_wall_flag(mesh):
    """castability's own `solid shank` reading of a fitted ring: its reason (str) when the solid shank is under the
    warn floor (scrollband 0.874 mm < 1.0, H2 0.807), else None. job.step_shank fits again with the wall floor only
    then, so a ring whose fit leaves no thin solid shank keeps its gold (the floor cost H6 +1.1 g, N2 +2.0 g for no
    warning, analysis/SHANK_GATE_RESULTS.md §6). A cheaper radial proxy could not tell H6 and rg230 (clean) from
    scrollband and H2 (flagged): all read 0.91-0.93 mm."""
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind='ring', scale=1.0)
    sh = ((rep.get('checks') or {}).get('thickness') or {}).get('shank') or {}
    t, warn = sh.get('thickness_mm'), C.THRESHOLDS['shank']['warn']
    if t is not None and t < warn:
        return f'solid shank {t} mm < {warn}'
    return None


# ---------------------------------------------------------------------------------------------
# Shank quality measurements (issues #138, #139): each arm's gauge and the profile's symmetry
# ---------------------------------------------------------------------------------------------
ARM_MIN_T = MIN_T   # every strand of a split, double or crossover shank at least the designer floor, radially
ARM_MIN_W = 1.0     # and across (along the finger axis); the thin fashion shank is 1.28-1.62 wide at the bottom


def arm_gauge(mesh, hole=None, sectors=None, bin_deg=4.0, split_mm=0.4, reach_mm=0.5, cap=400_000):
    """Every strand's section on the free shank (outside the rigid sectors): per angular bin, the metal is split
    into strands at axial clearances > split_mm; a strand whose innermost metal is within reach_mm of the bin's
    bore is an arm, and its W (along the finger axis) and T (radial, innermost to outermost metal) are read. Returns dict(min_w, min_t, median_w, median_t, strands =
    the largest strand count over the free bins, bins = [(centre_deg, [(w, t), ...]), ...])."""
    hole = hole or find_finger_hole(mesh)
    if sectors is None:
        sectors = detect_sectors(mesh, hole)[0]
    P = _surface_points(mesh, spacing=0.08, cap=cap)
    phi, r, z, _ = _polar(P, hole)
    theta = np.degrees(phi) % 360
    free = _locate(theta, sectors) < 0
    nb = round(360 / bin_deg)
    k = (theta / bin_deg).astype(int) % nb
    rows, ws, ts = [], [], []
    for b in range(nb):
        sel = free & (k == b)
        if sel.sum() < 20:
            continue
        o = np.argsort(z[sel])
        zz, rr = z[sel][o], r[sel][o]
        bore = rr.min()
        cut = np.flatnonzero(np.diff(zz) > split_mm)
        arms = []
        for zs, rs in zip(np.split(zz, cut + 1), np.split(rr, cut + 1)):
            # an arm carries the finger: it reaches the bore (beads, prongs and ornament standing on the
            # shank's outside are not arms)
            if len(zs) < 5 or rs.min() > bore + reach_mm:
                continue
            arms.append((float(np.ptp(zs)), float(np.ptp(rs))))
        if arms:
            rows.append((b * bin_deg + bin_deg / 2, arms))
            ws += [a[0] for a in arms]
            ts += [a[1] for a in arms]
    if not rows:
        return dict(min_w=None, min_t=None, median_w=None, median_t=None, strands=0, bins=[])
    return dict(min_w=float(np.min(ws)), min_t=float(np.min(ts)), median_w=float(np.median(ws)),
                median_t=float(np.median(ts)), strands=max(len(a) for _, a in rows), bins=rows)


def profile_symmetry(mesh, hole=None, bin_deg=2.0, prof=None):
    """How far the shank's outer profile is from mirror-symmetric about the head (mm): the median and the
    95th percentile of |T(phi) - T(-phi)| over the bins that have metal on both sides."""
    hole = hole or find_finger_hole(mesh)
    prof = prof or shank_profile(mesh, hole, bin_deg=bin_deg)
    t = prof['t']
    d = np.abs(t - t[::-1])  # bin i is centred at -180 + (i + 0.5) bd: its mirror about 0 is bin nb - 1 - i
    d = d[np.isfinite(d)]
    if not len(d):
        return dict(median=None, p95=None)
    return dict(median=float(np.median(d)), p95=float(np.percentile(d, 95)))
