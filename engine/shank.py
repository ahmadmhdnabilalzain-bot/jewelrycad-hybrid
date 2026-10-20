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

import numpy as np
import trimesh

# ---------------------------------------------------------------------------------------------
# Ring size conversion
# ---------------------------------------------------------------------------------------------
# US/Canada: ID = 11.63 + 0.8128 * size (mm). The US scale is a linear 0.0320 in (0.8128 mm) ID step
# per whole size from size 0 = 0.458 in (11.63 mm); this is the conversion every designer file in
# this repo agrees with (GROUP_classic.md §1, CONVENTIONS.md §2: US 7 = 17.32 mm).
# EU / ISO 8653:2016 "Jewellery - Ring-sizes - Definition, measurement and designation": the size
# number is the inner circumference in mm, so ID = size / pi.
# UK / Ireland / Australia (BS 6820:1987, withdrawn 1993 but still the trade scale): letter A =
# 37.8 mm inner circumference, +1.25 mm per whole letter (half sizes +0.625), Z+1 ... continue the
# step. Published UK charts disagree by up to ~0.3 mm on individual letters
# (https://navettejewellery.org/2020/05/31/ring-sizes-part-i,
#  https://knowledge.bsigroup.com/products/method-for-measuring-and-designating-the-size-of-rings-used-in-jewellery).
US_ID0, US_STEP = 11.63, 0.8128
UK_C0, UK_STEP = 37.8, 1.25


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


def _section_wire(cq, r_in, phi, w, t, edge, section='flat'):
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
    ts = PROFILE['d_side'] * t
    dome = PROFILE['comfort_dome'] if section == 'comfort' else 0.0
    # polylines, not splines: spline sections of a tapered shank fail OCC's pipe shell (MakeSolid); 24
    # segments over the outside sag < 0.01
    xs = np.linspace(-1.0, 1.0, 25)
    outer = [(ts + (t - ts) * math.sqrt(max(0.0, 1 - x * x)), x * w / 2) for x in xs]
    inner = [(dome * x * x, x * w / 2) for x in xs[::-1]] if dome else [(0, w / 2), (0, -w / 2)]
    return cq.Wire.makePolygon([at(*p) for p in outer + inner], close=True)


def _arc_wire(cq, r, a0, a1):
    p = lambda a: cq.Vector(r * math.sin(a), 0, -r * math.cos(a))  # noqa: E731
    return cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(p(a0), p((a0 + a1) / 2), p(a1))])


def make_shank_solid(id_mm, profile_family='classic', width_bottom=None, thickness_bottom=None,
                     width_top=None, thickness_top=None, open_top_angle_deg=None, edge_round=None, section='flat'):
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
    n = max(4, math.ceil(math.degrees(end) / 15))
    secs = []
    for i in range(n + 1):
        phi = end * i / n
        f = (1 - math.cos(math.pi * phi / end)) / 2  # smooth taper, zero slope at both ends
        secs.append(_section_wire(cq, r_in, phi, wb + (wt - wb) * f, tb_build + (tt - tb_build) * f, edge, section))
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
               width_top=None, thickness_top=None, open_top_angle_deg=None, edge_round=None, section='flat'):
    """Exact shank mesh (trimesh): finger axis Y, bottom at -Z, flat inside at r = id_mm / 2.

    The section is T (radial) x W (along Y) with family edge rounds, lofted with a smooth cosine
    from the bottom values to the top values. open_top_angle_deg removes that arc at the top
    (where a head goes); 0 = closed ring. Openwork defaults to an 8 mm solid sizing segment only.
    section: 'flat' (default, every designer file), 'd', 'knife' (T at the ridge), 'euro' (flat 6 mm
    chord under the bottom, T there) or 'comfort' (court: inside domed 0.3, needs T >= 1.5); see SECTIONS.
    """
    solid = make_shank_solid(id_mm, profile_family, width_bottom, thickness_bottom, width_top,
                             thickness_top, open_top_angle_deg, edge_round, section)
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
    for p, q in ((a, b), (b, a)):
        v = np.asarray(p.vertices)
        v = v[np.all((v >= lo) & (v <= hi), axis=1)]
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

    shells = mesh.split(only_watertight=False) if len(mesh.faces) else []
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
BANGLE_ID_RANGE = (40.0, 85.0)


def id_range_for(category):
    """The hole window for a DesignSpec piece category: bangles, cuffs and bracelets get the wrist window."""
    return BANGLE_ID_RANGE if category in ('bangle', 'cuff', 'bracelet') else RING_ID_RANGE


def _r_window(P, id_range):
    if id_range is None:
        return 5.0, 0.5 * float(np.ptp(P, axis=0).max())
    return 0.5 * id_range[0], 0.5 * id_range[1]


def _mic_2d(P, start=None, id_range=RING_ID_RANGE):
    """Largest empty circle among 2D points whose centre is enclosed by material, diameter within id_range."""
    from scipy.optimize import minimize
    from scipy.spatial import cKDTree

    tree = cKDTree(P)
    f = lambda c: tree.query(c)[0]  # noqa: E731
    r_lo, r_hi = _r_window(P, id_range)
    if start is None:
        lo, hi = P.min(0), P.max(0)
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], 0.5), np.arange(lo[1], hi[1], 0.5))
        G = np.c_[gx.ravel(), gy.ravel()]
        dist = tree.query(G)[0]
        cands = [G[i] for i in np.argsort(-dist)[:400] if dist[i] > 4.0]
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


def find_finger_hole(mesh, refine_axis=True, id_range=RING_ID_RANGE):
    """Finger (or wrist) axis + max inscribed circle over the full width (projection along the axis).
    id_range: accepted hole diameters (RING_ID_RANGE, BANGLE_ID_RANGE, or None = up to the piece's extent)."""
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


def measure_inner(mesh, id_range=BANGLE_ID_RANGE, bin_deg=1.0):
    """Inner opening of a bangle, cuff or ring over its full width: the inscribed ID plus the oval's inner axes.

    Around the hole centre, the projected inner wall is the nearest material per bin_deg sector; an ellipse is
    fitted to it (sectors with no material, such as a cuff's gap, drop out and are reported as gap_deg), so a
    cuff's axes are read across its gap. A round bangle gives major = minor = id_mm; EE1's oval 60.3 x 50.8."""
    hole = find_finger_hole(mesh, id_range=id_range)
    a, u = hole.axis, hole.head
    v = np.cross(a, u)
    q = _surface_points(mesh) - hole.center
    x, y = q @ u, q @ v
    r = np.hypot(x, y)
    nb = round(360 / bin_deg)
    k = (np.degrees(np.arctan2(y, x)) % 360 / bin_deg).astype(int) % nb
    near = np.full(nb, -1)
    order = np.argsort(r)[::-1]
    near[k[order]] = order  # the last write per sector is its nearest point
    near = near[near >= 0]
    c, ax1, ax2, th = _fit_ellipse(x[near], y[near])
    major_dir = math.cos(th) * u + math.sin(th) * v
    return {'id_mm': hole.id_mm, 'major_mm': 2 * ax1, 'minor_mm': 2 * ax2, 'major_dir': major_dir,
            'gap_deg': float((nb - len(near)) * bin_deg), 'axis': a,
            'center': hole.center + c[0] * u + c[1] * v}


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

    # lift: head points must clear the new finger circle: |q + L h| >= r1
    qh, qs = r * np.cos(phi), r * np.sin(phi)
    hp = in_head & (np.abs(qs) < r1)
    need = np.sqrt(r1 ** 2 - qs[hp] ** 2) - qh[hp] if hp.any() else np.array([dr])
    lift = float(max(dr, need.max()))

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
