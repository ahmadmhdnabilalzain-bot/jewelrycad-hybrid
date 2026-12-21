"""Track L (ledger #65): pendants and earrings built as CAD, from the reading alone (0 Tripo credits).

The ring path (cad.intent → cad.plan) never covered a piece without a finger hole: a pendant needed a fresh Tripo
sketch and the mesh path (analysis/designer_vs_ours/README.md, "at 0 credits our engine produces nothing" for the
crossrod pendant). This module is the builder library of that path; `cad.pendant_intent` turns a reading into the
elements below and `cad.plan.build` calls them.

| builder | what | designer source |
|---|---|---|
| `outline` | a body outline in the face plane: leaf, teardrop, circle / oval, free (control points) | KOCANLi, GPD-0006 |
| `plate` | a solid body with a round edge (slab inside + a tube of the plate's thickness along its edge) | CONVENTIONS §4 |
| `openwork` | a rim wire on the outline, veins, a cell lattice inside (track I's generator when present) | KOCANLi |
| `hyperboloid` | N straight rods on the generators of a one-sheet hyperboloid, the waist from tangency | crossrod (3alola) |
| `rail` | an outer rail wire offset from part of the outline, on spokes | KOCANLi |
| `loop_bail` / `jump_ring` / `tube_bail` | the fixed loop, a jump ring through it, a tube bail sized to the chain | crossrod, KOCANLi, findings.py |
| `stud_post` / `ear_loop` | a 0.8 × 10 ear post with its locking notch; the eye a hook or lever-back hangs from | findings.py RULES |
| `lattice_hoop` | a hoop band of diamond-mesh wire between edge rails (earring122) | earring122 |
| `pair` | the matching earring, mirrored about the YZ plane, laid flat beside the first | earring.py |

Frame (findings.py): the piece hangs along +Y (bail up), its face is the XY plane, its front faces +Z. Units mm.
Everything is a manifold3d Manifold built at the production chord (cad.types.CHORD_MM): swept tubes and rods are
meshes by construction, so they need no CadQuery tessellation and union exactly.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

CHORD_MM = 0.005          # cad.types.CHORD_MM: the delivered chord error
ANGLE_DEG = 5.0           # cad.types.ANGLE_DEG: neighbouring facets turn at most this (issue #280)
MIN_EDGE_MM = 0.05        # detail_metrics.CAD_MIN_EDGE_MM: on small radii the 5° bound relaxes to facets this wide
SWEEP_STEP_MM = 0.25      # a swept wire has a section ring at least this often along its path
DETAIL_EDGE_MM = 0.095    # detail_metrics.PRINTER detail edge (0.1): a facet that turns more than 5° is narrower

# Mechanical minimums (CONVENTIONS §5 "Bail/jump ring", findings.RULES, the founder's track L bar)
BAIL_ID_MIN = 1.5         # a bail's inner Ø never under this (chains ≤ 1.0 mm still pass with 0.5 to spare)
BAIL_WIRE_MIN = 0.8       # a cast loop's wire never under this (KOCANLi ships 0.65: we round it up)
CHAIN_PASS_MM = 0.5       # vs_bail_chain_fit: the opening clears the chain by this
TUBE_WALL_MIN = 0.8
POST_D, POST_LEN = 0.80, 10.0   # ear post (vs_ear_post: Ø0.80 EU), the founder's 10 mm
POST_NOTCH_FROM_TIP, POST_NOTCH_DEPTH, POST_NOTCH_W = 2.0, 0.08, 0.3
EYE_ID, EYE_WIRE = 1.6, 0.8     # earring122 top eye (ID 1.6 / wire 0.8) for a French hook
LEVER_EYE_ID = 1.6              # a lever-back's open ring (ID 1.25) passes a 0.8 wire with room
INTERLOCK_MIN = 0.3             # CONVENTIONS §5: parts cast in place, interlocked, clear by this
PAIR_GAP = 3.0                  # earring.PAIR_GAP
FAMILY_OFF_MM = 0.06            # lattice_hoop: each wire family this far off the band's surface (crossings not singular)
EMBED = 0.3                     # pendant.EMBED: a finding overlaps the piece by this
POST_SINK = 0.8                 # a bail's post runs this deep into the body (crossrod: from 4.77 into a 5.6 waist top)
FUSE_MM = 0.12                  # tangent_waist: neighbouring rods overlap at least this much (one cast body)
WAIST_OVER_TANGENT = 1.018      # waist r = 1.018 d / (2 sin(π/N)): 3alola-earning1-without.stl measured r 4.65 for
                                # 15 rods of Ø 1.9 (crossrod §6 wrote 0.97 x a nominal 2.0). Our rods cross the axis's
                                # normal plane square at the waist (axes 1.64 apart, fused); the designer's also lean
                                # 0.21 outward, axes 1.50 apart, one end of the bundle wider (r 12.4 vs 9.0)


# ---------------------------------------------------------------------------------------------------------
# Small geometry
# ---------------------------------------------------------------------------------------------------------

def segments(r: float, chord: float = CHORD_MM) -> int:
    """Facets round a circle of radius r at the CAD tessellation standard (detail_metrics.segments): each facet
    sags at most `chord` and turns at most ANGLE_DEG, or is at most MIN_EDGE_MM wide; a multiple of 4."""
    step = max(math.radians(ANGLE_DEG), MIN_EDGE_MM / max(r, 1e-9))
    if r > chord:
        step = min(step, 2 * math.acos(1 - chord / r))
    n = max(12, int(math.ceil(2 * math.pi / step)))
    return n + (-n) % 4


def _path_samples(P: np.ndarray, closed: bool, max_step: float) -> np.ndarray:
    """Keep the samples of a finely sampled path where it has turned ANGLE_DEG (or gone MIN_EDGE_MM on a tight
    curve), or gone max_step: the section rings of a sweep at the CAD standard along its length too."""
    if len(P) < 3:
        return P
    T = _unit(np.diff(np.vstack([P, P[:1]]) if closed else P, axis=0))
    keep = [0]
    t0 = T[0]
    acc = 0.0
    lim = math.radians(ANGLE_DEG)
    for i in range(1, len(P)):
        acc += float(np.linalg.norm(P[i] - P[i - 1]))
        turn = math.acos(float(np.clip(t0 @ T[min(i, len(T) - 1)], -1, 1)))
        if acc >= max_step or (turn >= lim and acc >= MIN_EDGE_MM) or i == len(P) - 1:
            keep.append(i)
            t0 = T[min(i, len(T) - 1)]
            acc = 0.0
    return P[keep]


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n < 1e-12, 1.0, n)


def _catmull(P: np.ndarray, closed: bool, step: float) -> np.ndarray:
    """Catmull-Rom densification: a smooth curve through the points, samples ≤ step apart."""
    P = np.asarray(P, float)
    if len(P) < 3:
        return _resample_line(P, step)
    ext = np.vstack([P[-1:], P, P[:2]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    n = len(P) if closed else len(P) - 1
    for i in range(n):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        k = max(2, int(math.ceil(np.linalg.norm(p2 - p1) / step)))
        t = np.linspace(0, 1, k, endpoint=False)[:, None]
        out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-1:])
    return np.vstack(out)


def _resample_line(P: np.ndarray, step: float, closed: bool = False) -> np.ndarray:
    P = np.asarray(P, float)
    if closed:
        P = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    u = np.linspace(0, s[-1], n)
    Q = np.c_[[np.interp(u, s, P[:, k]) for k in range(P.shape[1])]].T
    return Q[:-1] if closed else Q


def _clean(P: np.ndarray, closed: bool, tol: float = 1e-4) -> np.ndarray:
    keep = [0]
    for i in range(1, len(P)):
        if np.linalg.norm(P[i] - P[keep[-1]]) > tol:
            keep.append(i)
    P = P[keep]
    if closed and len(P) > 2 and np.linalg.norm(P[0] - P[-1]) <= tol:
        P = P[:-1]
    return P


def _mesh(verts: np.ndarray, tris: np.ndarray) -> m3d.Manifold:
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(verts, np.float32), tri_verts=np.asarray(tris, np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"swept solid is not a manifold: {man.status()}")
    return man


def sweep(points, d: float, closed: bool = False, caps: str = "round", smooth: bool = True,
          step: float | None = None, n: int | None = None) -> m3d.Manifold:
    """A round wire of Ø d along a 3D path: section rings carried by parallel transport (no twist), a closed loop's
    seam twist spread along it. caps: 'round' (ball ends) or 'flat'. smooth: Catmull-Rom through the points."""
    r = d / 2
    P = np.asarray(points, float)
    if P.shape[1] == 2:
        P = np.c_[P, np.zeros(len(P))]
    n = n or segments(r)
    if 360.0 / n > ANGLE_DEG + 1e-6:  # a thin wire's facets turn more than 5° round it: keep them under the
        step = min(step or SWEEP_STEP_MM, DETAIL_EDGE_MM)  # printer's 0.1 mm detail edge along it instead
    step = step or SWEEP_STEP_MM
    fine = min(step, MIN_EDGE_MM) / 2
    P = _catmull(P, closed, fine) if smooth else _resample_line(P, fine, closed)
    P = _path_samples(_clean(P, closed), closed, step)
    P = _clean(P, closed)
    if len(P) < 2:
        raise ValueError("a wire needs two distinct points")
    m = len(P)
    if closed:
        T = _unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = np.empty_like(P)
        T[1:-1] = _unit(P[2:] - P[:-2])
        T[0], T[-1] = _unit(P[1] - P[0]), _unit(P[-1] - P[-2])
    a = np.array([0.0, 0.0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    N = np.empty_like(P)
    N[0] = _unit(a - T[0] * (a @ T[0]))
    for i in range(1, m):   # parallel transport: rotate the previous normal by the tangent's turn
        v = N[i - 1] - T[i] * (N[i - 1] @ T[i])
        N[i] = _unit(v) if np.linalg.norm(v) > 1e-9 else N[i - 1]
    B = np.cross(T, N)
    if closed:  # spread the seam's twist so the last ring meets the first
        n_end = N[-1] - T[0] * (N[-1] @ T[0])
        tw = math.atan2(_unit(n_end) @ B[0], _unit(n_end) @ N[0])
        ang = -tw * np.arange(m) / m
        c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
        N, B = c * N + s * B, -s * N + c * B
    th = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ring = np.cos(th)[None, :, None] * N[:, None, :] + np.sin(th)[None, :, None] * B[:, None, :]
    V = (P[:, None, :] + r * ring).reshape(-1, 3)
    j = np.arange(n)
    tris = []
    rings = m if closed else m - 1
    for i in range(rings):
        i2 = (i + 1) % m
        a0, a1 = i * n + j, i * n + (j + 1) % n
        b0, b1 = i2 * n + j, i2 * n + (j + 1) % n
        tris.append(np.c_[a0, a1, b1])
        tris.append(np.c_[a0, b1, b0])
    V = [V]
    if not closed:
        base = m * n
        if caps == "flat":
            V.append(P[[0, -1]])
            c0, c1 = base, base + 1
            tris.append(np.c_[np.full(n, c0), (j + 1) % n, j])
            tris.append(np.c_[np.full(n, c1), (m - 1) * n + j, (m - 1) * n + (j + 1) % n])
        else:  # hemispheres: rings shrinking towards a pole, along -T at the start and +T at the end
            k = max(3, n // 4)
            for end, (p, t, nn, bb, rid) in enumerate(((P[0], -T[0], N[0], B[0], 0), (P[-1], T[-1], N[-1], B[-1], m - 1))):
                first = base + sum(len(v) for v in V[1:])
                pts = []
                for q in range(1, k):
                    phi = q / k * math.pi / 2
                    pts.append(p + t * r * math.sin(phi) + r * math.cos(phi) * (np.cos(th)[:, None] * nn + np.sin(th)[:, None] * bb))
                pts.append((p + t * r)[None])
                V.append(np.vstack(pts))
                prev = rid * n + j
                for q in range(k - 1):
                    cur = first + q * n + j
                    nxt_prev, nxt_cur = np.roll(prev, -1), np.roll(cur, -1)
                    if end == 0:
                        tris.append(np.c_[prev, cur, nxt_cur])
                        tris.append(np.c_[prev, nxt_cur, nxt_prev])
                    else:
                        tris.append(np.c_[prev, nxt_prev, nxt_cur])
                        tris.append(np.c_[prev, nxt_cur, cur])
                    prev = cur
                pole = first + (k - 1) * n
                if end == 0:
                    tris.append(np.c_[prev, np.full(n, pole), np.roll(prev, -1)])
                else:
                    tris.append(np.c_[prev, np.roll(prev, -1), np.full(n, pole)])
    man = _mesh(np.vstack(V), np.vstack(tris))
    if man.volume() < 0:  # inside out (a left-handed frame): flip
        man = _mesh(np.vstack(V), np.vstack(tris)[:, ::-1])
    return man


def rod(p0, p1, d: float) -> m3d.Manifold:
    """A straight round rod with flat cut ends from p0 to p1 (the crossrod's rods)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    v = p1 - p0
    L = float(np.linalg.norm(v))
    c = m3d.Manifold.cylinder(L, d / 2, d / 2, segments(d / 2), False)
    return c.transform(_frame_z_to(v / L, p0))


def _frame_z_to(z, origin) -> np.ndarray:
    """3×4 affine taking +Z onto the unit vector z, the origin onto `origin`."""
    z = _unit(z)
    a = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = _unit(np.cross(a, z))
    y = np.cross(z, x)
    return np.c_[x, y, z, np.asarray(origin, float)]


def ball(p, d: float) -> m3d.Manifold:
    """A sphere at p, its facets turned off the axes: a ball on a wire's axis with its poles and equator lined up
    with the wire's section rings meets them in coincident vertices, which the union leaves as pinch edges."""
    return m3d.Manifold.sphere(d / 2, segments(d / 2)).rotate([17.3, 29.1, 11.7]).translate(list(map(float, p)))


def union(parts) -> m3d.Manifold:
    parts = [p for p in parts if p is not None and not p.is_empty()]
    if not parts:
        return m3d.Manifold()
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add) if len(parts) > 1 else parts[0]


def torus(inner_d: float, wire: float, axis: str = "Z", centre=(0, 0, 0)) -> m3d.Manifold:
    """A round-wire ring, OD = ID + 2 × wire, its axis along X, Y or Z."""
    R = inner_d / 2 + wire / 2
    th = np.linspace(0, 2 * math.pi, max(48, 2 * segments(R)), endpoint=False)
    P = np.c_[R * np.cos(th), R * np.sin(th), np.zeros_like(th)]
    if axis == "X":
        P = P[:, [2, 0, 1]]
    elif axis == "Y":
        P = P[:, [0, 2, 1]]
    return sweep(P + np.asarray(centre, float), wire, closed=True, smooth=False)


# ---------------------------------------------------------------------------------------------------------
# Outlines (face plane XY, hanging along +Y)
# ---------------------------------------------------------------------------------------------------------

OUTLINES = ("leaf", "teardrop", "circle", "oval", "free")


def outline(kind: str, length: float, width: float, *, points=None, asym: float = 0.0, curl: float = 0.0,
            n: int = 360) -> np.ndarray:
    """A closed outline (n × 2, counter-clockwise, no repeated point) centred on its bounding box, its top at +Y.
    leaf: pointed at both ends, the stem at the top; teardrop: point at the top, round at the bottom; circle / oval;
    free: a smooth closed curve through `points` (a designer's control points, in mm, kept where they are).
    asym: one side fuller than the other (−1 … 1); curl: the tip swept sideways by this × width (a paisley)."""
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    if kind in ("circle", "oval"):
        P = np.c_[width / 2 * np.cos(t), length / 2 * np.sin(t)]
    elif kind == "teardrop":
        # y from +L/2 (point) to −L/2 (round): half width ∝ sin(u)·(1 − cos u)/2 sharpened at the top
        u = np.linspace(0, math.pi, n // 2 + 1)
        y = length / 2 * np.cos(u)
        hw = np.sin(u) ** 1.0 * ((1 - np.cos(u)) / 2) ** 0.6
        hw *= width / 2 / hw.max()
        P = np.r_[np.c_[-hw, y], np.c_[hw[::-1], y[::-1]][1:-1]]
    elif kind == "leaf":
        u = np.linspace(0, math.pi, n // 2 + 1)
        y = length / 2 * np.cos(u)
        s = (1 - np.cos(u)) / 2                     # 0 at the stem, 1 at the tip
        hw = np.sin(u) ** 1.15 * (1 + 0.25 * np.sin(u) * (0.5 - s))  # fullest a little above the middle
        hw *= width / 2 / hw.max()
        left, right = hw * (1 + asym), hw * (1 - asym)
        off = curl * width * s ** 2                 # the tip swept to +X
        P = np.r_[np.c_[off - left, y], np.c_[(off + right)[::-1], y[::-1]][1:-1]]
    elif kind == "free":
        if points is None or len(points) < 4:
            raise ValueError("a free outline needs at least 4 control points")
        Q = np.asarray(points, float)[:, :2]
        P = _catmull(Q, True, 0.05)
        P = _resample_line(P, _perimeter(P) / n, closed=True)
    else:
        raise ValueError(f"outline kind {kind!r}: one of {OUTLINES}")
    P = np.asarray(P, float)
    lo, hi = P.min(0), P.max(0)
    if kind != "free":
        P = P - (lo + hi) / 2
    if _signed_area(P) < 0:
        P = P[::-1]
    return P


def _perimeter(P: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1).sum())


def _signed_area(P: np.ndarray) -> float:
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(np.roll(x, -1), y))


def inset(P: np.ndarray, by: float, rmin: float = 0.0) -> list[np.ndarray]:
    """The outline offset inward by `by` (round joins): its loops. rmin: no corner of the loops tighter than this
    radius (a wire of Ø 2 rmin swept along them never folds through itself at a leaf's or a drop's point)."""
    cs = m3d.CrossSection([P.tolist()])
    k = segments(max(by + rmin, 0.1))
    cs = cs.offset(-(by + rmin), m3d.JoinType.Round, 2.0, k)
    if rmin > 0:
        cs = cs.offset(rmin, m3d.JoinType.Round, 2.0, segments(rmin))
    return [np.asarray(q) for q in cs.to_polygons()]


def top_point(P: np.ndarray) -> np.ndarray:
    return P[int(np.argmax(P[:, 1]))]


# ---------------------------------------------------------------------------------------------------------
# Bodies
# ---------------------------------------------------------------------------------------------------------

def plate(P: np.ndarray, t: float, z0: float = 0.0) -> m3d.Manifold:
    """A plate of thickness t on the outline with a fully round edge: the slab inside the outline inset by t/2,
    and a Ø t tube along that inset loop (CONVENTIONS: no knife edges on a hanging piece)."""
    loops = inset(P, t / 2, t / 2 * 1.1)
    if not loops:
        raise ValueError("the outline is narrower than the plate's thickness")
    slab = m3d.Manifold.extrude(m3d.CrossSection([q.tolist() for q in loops]), t).translate([0, 0, z0 - t / 2])
    edges = [sweep(np.c_[q, np.full(len(q), z0)], t, closed=True, smooth=False) for q in loops]
    return union([slab] + edges)


def rim(P: np.ndarray, d: float, z=0.0) -> m3d.Manifold:
    """The frame wire on the outline (its centreline inset by d/2, so the outline is the outer edge)."""
    loops = inset(P, d / 2, d / 2 * 1.1)
    return union([sweep(np.c_[q, np.full(len(q), z)], d, closed=True, smooth=False) for q in loops])


def midline(P: np.ndarray, n: int = 60) -> np.ndarray:
    """The spine of a body from its top point to its bottom point: the mid-points of the outline's horizontal
    chords (a leaf's midrib, a teardrop's axis)."""
    ys = np.linspace(P[:, 1].max(), P[:, 1].min(), n)
    out = []
    from shapely.geometry import LineString, Polygon
    poly = Polygon(P)
    w = np.ptp(P[:, 0]) * 2 + 10
    for y in ys[1:-1]:
        g = poly.intersection(LineString([(-w, y), (w, y)]))
        if g.is_empty:
            continue
        xs = np.asarray(g.bounds)[[0, 2]]
        out.append(((xs[0] + xs[1]) / 2, y))
    top = top_point(P)
    bot = P[int(np.argmin(P[:, 1]))]
    return np.vstack([top, np.asarray(out), bot])


def veins(P: np.ndarray, spine: np.ndarray, pairs: int = 5, angle_deg: float = 40.0, reach: float = 0.85,
          rng=None) -> list[np.ndarray]:
    """Branch veins off the spine: `pairs` per side, leaving at `angle_deg` to the spine towards the tip, curving
    out to `reach` of the way to the edge (2D polylines, ending inside the outline)."""
    from shapely.geometry import LineString, Point, Polygon
    poly = Polygon(P)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(spine, axis=0), axis=1))]
    out = []
    for k in range(pairs):
        f = 0.15 + 0.7 * (k + 0.5) / pairs
        i = int(np.searchsorted(s, f * s[-1]))
        i = min(max(i, 1), len(spine) - 2)
        p = spine[i]
        t = _unit(spine[i + 1] - spine[i - 1])
        for side in (-1, 1):
            a = math.radians(angle_deg) * side
            d = np.array([t[0] * math.cos(a) - t[1] * math.sin(a), t[0] * math.sin(a) + t[1] * math.cos(a)])
            ray = LineString([p, p + d * 100])
            hit = poly.exterior.intersection(ray)
            if hit.is_empty:
                continue
            pts = np.asarray([g.coords[0] for g in getattr(hit, "geoms", [hit])])
            q = pts[np.argmin(np.linalg.norm(pts - p, axis=1))]
            L = np.linalg.norm(q - p) * reach
            # a gentle curve: bend towards the tip (the vein's end turns parallel to the spine)
            mid = p + d * L * 0.5 + t * L * 0.12
            end = p + d * L * 0.95 + t * L * 0.30
            if not poly.contains(Point(end)):
                end = p + d * L * 0.8
            out.append(np.vstack([p, mid, end]))
    return out


def cell_lattice(P: np.ndarray, cell: float, inset_by: float, seed: int = 0, jitter: float = 0.35,
                 waviness: float = 0.12) -> tuple[list[np.ndarray], np.ndarray]:
    """An organic cell lattice inside the outline (KOCANLi's fill): the Voronoi diagram of jittered hexagonal
    seeds `cell` apart, clipped to the outline inset by `inset_by`; each bar gets a slight S-bend (`waviness` × its
    length) so the cells read as grown, not ruled. Returns (bars as 2D polylines, the inner nodes)."""
    from scipy.spatial import Voronoi
    from shapely.geometry import LineString, Point, Polygon
    rng = np.random.default_rng(seed)
    poly = Polygon(P)
    clip = poly.buffer(-inset_by)
    lo, hi = np.asarray(poly.bounds[:2]) - cell, np.asarray(poly.bounds[2:]) + cell
    dy = cell * math.sqrt(3) / 2
    pts = []
    for j, y in enumerate(np.arange(lo[1], hi[1], dy)):
        for x in np.arange(lo[0] + (cell / 2 if j % 2 else 0), hi[0], cell):
            pts.append((x, y))
    pts = np.asarray(pts) + rng.uniform(-jitter, jitter, (len(pts), 2)) * cell
    vor = Voronoi(pts)
    bars, nodes = [], {}
    for (a, b) in vor.ridge_vertices:
        if a < 0 or b < 0:
            continue
        p, q = vor.vertices[a], vor.vertices[b]
        seg = LineString([p, q]).intersection(clip)
        if seg.is_empty or seg.geom_type != "LineString" or seg.length < 0.25 * cell:
            continue
        c = np.asarray(seg.coords)
        p2, q2 = c[0], c[-1]
        v = q2 - p2
        L = float(np.linalg.norm(v))
        nrm = np.array([-v[1], v[0]]) / max(L, 1e-9)
        w = waviness * L * rng.choice([-1, 1])
        mid = np.vstack([p2 + v / 3 + nrm * w, p2 + 2 * v / 3 - nrm * w])
        bars.append(np.vstack([p2, mid, q2]))
        for e in (p2, q2):
            if clip.buffer(-1e-3).contains(Point(e)):
                nodes[(round(e[0], 3), round(e[1], 3))] = e
    # a bar ending on the clip line runs on into the rim
    out = []
    for b in bars:
        b = b.copy()
        for i, j in ((0, 1), (-1, -2)):
            if not clip.buffer(-1e-3).contains(Point(b[i])):
                b[i] = b[i] + _unit(b[i] - b[j]) * (inset_by * 0.9)
        out.append(b)
    return out, np.asarray(list(nodes.values())) if nodes else np.zeros((0, 2))


def track_i_fill(P: np.ndarray, t: float, wire_d: float, rim_d: float):
    """Track I's organic lattice generator (agent 16), when it is in this checkout: None otherwise (the caller
    falls back to `cell_lattice`)."""
    try:  # noqa: SIM105 - the module lands from track I's branch
        from cad import organic  # type: ignore
    except ImportError:
        return None
    fn = getattr(organic, "fill", None)
    if fn is None:
        return None
    out = fn(P, thickness_mm=t, wire_d=wire_d, rim_d=rim_d)
    return out.shape if hasattr(out, "shape") and not isinstance(out, m3d.Manifold) else out


def openwork(P: np.ndarray, rim_d: float, fill: dict | None = None, vein: dict | None = None,
             z: float = 0.0) -> tuple[m3d.Manifold, dict]:
    """An openwork body: the rim wire on the outline, a spine and branch veins, and the cell lattice between them.
    fill: {'cell', 'wire_d', 'seed', 'source': 'track_i' | 'cells'}; vein: {'d', 'pairs', 'angle_deg'}.
    → (solid, what was built)."""
    fill = dict(fill or {})
    parts = [rim(P, rim_d, z)]
    info = {"rim_d": rim_d}
    if vein:
        spine = midline(P)
        vd = float(vein.get("d", 0.55))
        tip_in = rim_d * 0.5
        sp = spine.copy()
        sp[0] += _unit(sp[1] - sp[0]) * tip_in   # the spine ends on the rim, not past it
        sp[-1] += _unit(sp[-2] - sp[-1]) * tip_in
        parts.append(sweep(np.c_[_smooth_open(sp), np.full(len(sp), z)], vd, smooth=True))
        vs = veins(P, spine, int(vein.get("pairs", 5)), float(vein.get("angle_deg", 40.0)))
        parts += [sweep(np.c_[v, np.full(len(v), z)], vd * 0.85) for v in vs]
        info |= {"vein_d": vd, "veins": len(vs) + 1}
    if fill:
        wd = float(fill.get("wire_d", 0.30))
        got = track_i_fill(P, wd, wd, rim_d) if fill.get("source", "track_i") == "track_i" else None
        if got is not None:
            parts.append(got)
            info |= {"fill": "track_i", "fill_wire_d": wd}
        else:
            bars, nodes = cell_lattice(P, float(fill.get("cell", 2.4)), rim_d * 0.5, int(fill.get("seed", 0)),
                                       waviness=float(fill.get("waviness", 0.12)))
            parts += [sweep(np.c_[b, np.full(len(b), z)], wd, step=0.2) for b in bars]
            parts += [ball((x, y, z), wd * 1.15) for x, y in nodes]
            info |= {"fill": "cells", "fill_wire_d": wd, "bars": len(bars), "cell": float(fill.get("cell", 2.4))}
    return union(parts), info


def _smooth_open(P: np.ndarray, iters: int = 4) -> np.ndarray:
    P = P.copy()
    for _ in range(iters):
        P[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
    return P


def rail(P: np.ndarray, start, end, gap: float, d: float, spokes: int, spoke_d: float, side: str = "left",
         z: float = 0.0) -> tuple[m3d.Manifold, dict]:
    """An outer rail beside part of the outline (KOCANLi's frame wire round its open side): the outline offset by
    `gap` + d/2 outward, from the offset point nearest `start` to the one nearest `end`, along the `side` (the way
    that passes the leftmost / rightmost point), carried on `spokes` spokes square to the outline, the first and
    last at the rail's ends. → (solid, info)."""
    from shapely.geometry import LineString, Point, Polygon
    poly = Polygon(P)
    C = np.asarray(poly.buffer(gap + d / 2, join_style=1, quad_segs=32).exterior.coords)[:-1]
    i0 = int(np.argmin(np.linalg.norm(C - np.asarray(start, float)[:2], axis=1)))
    i1 = int(np.argmin(np.linalg.norm(C - np.asarray(end, float)[:2], axis=1)))
    n = len(C)
    fwd = [(i0 + k) % n for k in range((i1 - i0) % n + 1)]
    bwd = [(i0 - k) % n for k in range((i0 - i1) % n + 1)]
    pick = (lambda r: C[r, 0].min()) if side == "left" else (lambda r: -C[r, 0].max())
    R = C[min((fwd, bwd), key=lambda r: pick(np.asarray(r)))]
    parts = [sweep(np.c_[R, np.full(len(R), z)], d, smooth=False)]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))]
    ring = LineString(np.vstack([P, P[:1]]))
    for k in range(spokes):
        f = 0.01 + 0.98 * k / max(spokes - 1, 1)
        q = np.array([np.interp(f * s[-1], s, R[:, 0]), np.interp(f * s[-1], s, R[:, 1])])
        p = np.asarray(ring.interpolate(ring.project(Point(q))).coords[0])
        v = _unit(p - q)
        parts.append(sweep(np.c_[[q, p + v * 0.2], [z, z]], spoke_d, smooth=False))  # into the rim wire
    return union(parts), {"rail_d": d, "gap": gap, "spokes": spokes, "spoke_d": spoke_d,
                          "length_mm": round(float(s[-1]), 2)}


def bend(man: m3d.Manifold, radius: float, x0: float = 0.0, axis: str = "Y") -> m3d.Manifold:
    """Curve a flat piece onto a cylinder of `radius` about a vertical (Y) axis through (x0, ·, −radius): the face
    plane z = 0 becomes the cylinder, arc length kept (KOCANLi is cupped about its long axis, R ≈ 15)."""
    if not radius:
        return man
    R = float(radius)

    def f(v):
        x, y, z = v[0] - x0, v[1], v[2]
        a = x / R
        return [x0 + (R + z) * math.sin(a), y, (R + z) * math.cos(a) - R]
    man = man.refine_to_length(1.0)
    return man.warp(f)


# ---------------------------------------------------------------------------------------------------------
# Rod structures
# ---------------------------------------------------------------------------------------------------------

def _line_dist(p1, d1, p2, d2) -> float:
    n = np.cross(d1, d2)
    nn = np.linalg.norm(n)
    if nn < 1e-12:
        return float(np.linalg.norm(np.cross(p2 - p1, d1)))
    return float(abs((p2 - p1) @ n) / nn)


def hyperboloid_rods(n: int, d: float, length: float, tilt_deg: float, waist_r: float, axis=(1.0, 0, 0)):
    """The rod centre lines: N generators of one family of a one-sheet hyperboloid about `axis`, each centred on
    the waist circle (radius waist_r) every 360/N degrees and tilted tilt_deg from the axis towards its tangent."""
    ax = _unit(axis)
    a = np.array([0, 1.0, 0]) if abs(ax[1]) < 0.9 else np.array([0, 0, 1.0])
    e1 = _unit(a - ax * (a @ ax))
    e2 = np.cross(ax, e1)
    t = math.radians(tilt_deg)
    out = []
    for k in range(n):
        ph = 2 * math.pi * k / n
        c = waist_r * (math.cos(ph) * e1 + math.sin(ph) * e2)
        tang = -math.sin(ph) * e1 + math.cos(ph) * e2
        u = math.cos(t) * ax + math.sin(t) * tang
        out.append((c, u))
    return out


def tangent_waist(n: int, d: float, tilt_deg: float, fuse: float = FUSE_MM) -> float:
    """The waist radius at which neighbouring rods' axes come d − fuse apart (they overlap `fuse` along their
    contact line and cast as one body; the designer's 15 rods only touch, 0.001–0.006, crossrod §4)."""
    target = d - fuse
    lo, hi = 0.1, 10 * d * n

    def gap(r):
        (p1, u1), (p2, u2) = hyperboloid_rods(n, d, 1.0, tilt_deg, r)[:2]
        return _line_dist(p1, u1, p2, u2)
    for _ in range(80):
        mid = (lo + hi) / 2
        if gap(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def hyperboloid(n: int = 15, d: float = 1.9, length: float | None = None, tilt_deg: float = 33.0,
                waist_r: float | str | None = None, fuse: float = FUSE_MM, axis=(1.0, 0, 0)) -> tuple[m3d.Manifold, dict]:
    """The crossed-rod (ruled hyperboloid) body: N straight Ø d rods, flat cut ends, length (default 17.8 d, the
    crossrod's 33.9 / 1.9), on the generators of a hyperboloid about `axis` (X: the bundle lies across the face, the bail on top of the
    waist). waist_r: a radius, 'tangent' (neighbours overlap by `fuse`), or None: the designer's rule
    WAIST_OVER_TANGENT × d / (2 sin(π/N)). → (solid, dims)."""
    length = float(length or 17.8 * d)
    if waist_r == "tangent":
        r = tangent_waist(n, d, tilt_deg, fuse)
    elif waist_r:
        r = float(waist_r)
    else:
        r = WAIST_OVER_TANGENT * d / (2 * math.sin(math.pi / n))
    rods = []
    for c, u in hyperboloid_rods(n, d, length, tilt_deg, r, axis):
        rods.append(rod(c - u * length / 2, c + u * length / 2, d))
    man = union(rods)
    (p1, u1), (p2, u2) = hyperboloid_rods(n, d, length, tilt_deg, r, axis)[:2]
    bb = np.asarray(man.bounding_box())
    return man, {"structure": "hyperboloid", "rods": n, "rod_d": d, "rod_len": round(length, 3),
                 "tilt_deg": tilt_deg, "waist_r": round(r, 3), "len_over_d": round(length / d, 2),
                 "neighbour_axis_gap": round(_line_dist(p1, u1, p2, u2), 3),
                 "extent_mm": np.round(bb[3:] - bb[:3], 2).tolist(), "bodies": len(man.decompose())}


# ---------------------------------------------------------------------------------------------------------
# Anchors and bails
# ---------------------------------------------------------------------------------------------------------

def top_on_line(man: m3d.Manifold, x: float = 0.0, z: float | None = None, half: float = 0.4) -> np.ndarray:
    """The highest point of the solid within `half` of the vertical line at x (and z, when given): where a bail
    meets the body (the crossrod's waist top between the splayed rods, a leaf's stem)."""
    bb = np.asarray(man.bounding_box())
    box = m3d.Manifold.cube([2 * half, bb[4] - bb[1] + 2, (2 * half if z is not None else bb[5] - bb[2] + 2)])
    box = box.translate([x - half, bb[1] - 1, (z - half) if z is not None else bb[2] - 1])
    cut = man ^ box
    if cut.is_empty():
        raise ValueError(f"nothing on the line x = {x}")
    v = np.asarray(cut.to_mesh().vert_properties)[:, :3]
    top = v[v[:, 1] >= v[:, 1].max() - 0.05]
    return np.array([x, float(v[:, 1].max()), float(top[:, 2].mean())])


def bail_size(chain_width: float | None, inner_d: float | None = None, wire: float | None = None) -> tuple[float, float]:
    """(inner Ø, wire): the designer's 2.0 / 1.0 (crossrod) unless the chain needs more; never under the
    mechanical minimums (ID ≥ 1.5, wire ≥ 0.8)."""
    idd = max(BAIL_ID_MIN, inner_d or 2.0, (chain_width + CHAIN_PASS_MM) if chain_width else 0.0)
    return round(idd, 2), round(max(BAIL_WIRE_MIN, wire or 1.0), 2)


def loop_bail(anchor, inner_d: float, wire: float, plane: str = "face", post: float | None = None,
              sink: float = EMBED) -> tuple[m3d.Manifold, dict]:
    """A fixed loop: a round-wire ring above `anchor`, in the face plane (axis Z, the chain passes front to back,
    crossrod: "bail ring in the pendant face plane so it faces forward") or square to it (axis X). post None: the
    ring sinks `sink` into the body; post g: the ring stands g clear of the body on a post sunk POST_SINK into the
    body and into the ring (crossrod: a 1.7 × 1.8 post 2.3 tall, the ring 0.4 clear of the waist). → (solid, dims)."""
    a = np.asarray(anchor, float)
    R = inner_d / 2 + wire / 2
    cy = a[1] + (float(post) + R + wire / 2 if post else R + wire / 2 - sink)
    ring = torus(inner_d, wire, "Z" if plane == "face" else "X", (a[0], cy, a[2]))
    parts = [ring]
    pd = max(wire * 1.6, 1.4)
    if post:
        parts.append(rod((a[0], a[1] - POST_SINK, a[2]), (a[0], cy - R, a[2]), pd))
    man = union(parts)
    return man, {"kind": "loop", "id": inner_d, "wire": wire, "od": round(inner_d + 2 * wire, 3),
                 "plane": plane, "post": post, "post_d": round(pd, 2) if post else None,
                 "centre": np.round([a[0], cy, a[2]], 3).tolist(), "ring_top_y": round(float(cy + R + wire / 2), 3)}


def jump_ring(through: dict, inner_d: float, wire: float) -> tuple[m3d.Manifold, dict]:
    """A jump ring hanging through a fixed loop, square to it, clearing it by ≥ 0.3 (cast in place; or bought, the
    3DM shows it). through: the loop's dims."""
    c = np.asarray(through["centre"], float)
    R_loop = through["id"] / 2 + through["wire"] / 2
    axis = "X" if through["plane"] == "face" else "Z"
    idd = max(inner_d, through["wire"] + 2 * INTERLOCK_MIN + 0.2)
    centre = c + np.array([0, R_loop, 0])  # its hole round the loop's top wire
    ring = torus(idd, wire, axis, centre)
    return ring, {"kind": "jump_ring", "id": round(idd, 3), "wire": wire, "od": round(idd + 2 * wire, 3),
                  "centre": np.round(centre, 3).tolist()}


def tube_bail(anchor, chain_width: float | None, wall: float = TUBE_WALL_MIN, length: float = 4.0,
              where: str = "top") -> tuple[m3d.Manifold, dict]:
    """A tube bail across the top (axis X; the chain runs through it side to side): bore = chain + 0.5, ≥ 1.5 (and
    ≥ the catalogue 2.4 when no chain is given), wall ≥ 0.8, sunk 0.3 into the body. where 'back': behind the
    piece (a hidden bail, axis X, its front wall on the back face)."""
    a = np.asarray(anchor, float)
    bore = max(BAIL_ID_MIN, (chain_width + CHAIN_PASS_MM) if chain_width else 2.4)
    wall = max(TUBE_WALL_MIN, wall)
    ro = bore / 2 + wall
    n = segments(ro)
    tube = m3d.Manifold.cylinder(length, ro, ro, n, True) - m3d.Manifold.cylinder(length + 2, bore / 2, bore / 2, n, True)
    tube = tube.rotate([0, 90, 0])
    c = a + (np.array([0, ro - EMBED, 0]) if where == "top" else np.array([0, -ro, -ro + EMBED]))
    man = tube.translate(list(map(float, c)))
    return man, {"kind": "tube", "bore": round(bore, 3), "wall": wall, "od": round(2 * ro, 3), "length": length,
                 "centre": np.round(c, 3).tolist()}


# ---------------------------------------------------------------------------------------------------------
# Earring findings
# ---------------------------------------------------------------------------------------------------------

def stud_post(at, d: float = POST_D, length: float = POST_LEN, notches: int = 1, sink: float = EMBED,
              pad_d: float | None = None) -> tuple[m3d.Manifold, dict]:
    """An ear post on the back of the piece at `at` (its back face), along −Z: Ø d × length, a locking notch
    POST_NOTCH_FROM_TIP from the tip (vs_ear_post), the tip rounded, sunk `sink` into the piece on a pad (a cast
    post in 18k is work-hardened after casting; posts are often bought: CVB-09)."""
    a = np.asarray(at, float)
    r = d / 2
    n = segments(r)
    z0 = a[2] + sink
    body = m3d.Manifold.cylinder(length + sink - r, r, r, n, False).translate([a[0], a[1], z0 - (length + sink) + r])
    body = body + m3d.Manifold.sphere(r, n).translate([a[0], a[1], z0 - length - sink + r])
    for i in range(notches):
        zc = z0 - length - sink + POST_NOTCH_FROM_TIP + i * 0.6
        groove = (m3d.Manifold.cylinder(POST_NOTCH_W, r + 0.2, r + 0.2, n, True)
                  - m3d.Manifold.cylinder(POST_NOTCH_W + 0.1, r - POST_NOTCH_DEPTH, r - POST_NOTCH_DEPTH, n, True))
        body = body - groove.translate([a[0], a[1], zc])
    pad_d = pad_d or max(2.2, 2.5 * d)
    pad = m3d.Manifold.cylinder(0.6, pad_d / 2, pad_d / 2, segments(pad_d / 2), False).translate([a[0], a[1], a[2] - 0.6 + sink])
    man = union([body, pad])
    return man, {"kind": "stud_post", "d": d, "length": length, "notches": notches,
                 "notch_from_tip": POST_NOTCH_FROM_TIP, "notch_depth": POST_NOTCH_DEPTH, "pad_d": round(pad_d, 2)}


def ear_loop(anchor, finding: str = "french_hook", plane: str = "side") -> tuple[m3d.Manifold, dict]:
    """The cast eye a bought ear wire hangs from: a French hook (earring122: ID 1.6 / wire 0.8) or a lever-back's
    open ring, square to the face (axis X, earring122's eye) so the drop faces forward on the ear."""
    idd = EYE_ID if finding != "lever_back" else LEVER_EYE_ID
    man, dims = loop_bail(anchor, idd, EYE_WIRE, "face" if plane == "face" else "side", None)
    dims["kind"] = f"{finding}_loop"
    return man, dims


# ---------------------------------------------------------------------------------------------------------
# Hoops (earring122)
# ---------------------------------------------------------------------------------------------------------

def lattice_hoop(od: float, height: float = 3.0, depth: float = 2.1, rail_d: float = 0.55, wire_d: float = 0.42,
                 cells: int | None = None, inner_wall: float = 0.0) -> tuple[m3d.Manifold, dict]:
    """A hoop whose band is open diamond mesh (earring122 §6): the hoop lies in the face plane (axis Z), its band
    `height` along Z and `depth` radially; three rails (inner top, inner bottom, outer crown) and two families of
    wires winding across the band's outer half from one inner rail over the crown to the other, crossing in
    diamonds. od: the hoop's outside diameter. → (solid, dims)."""
    Ro = od / 2
    Ri = Ro - depth
    cells = cells or max(12, int(round(2 * math.pi * (Ro - depth / 2) / 2.8)))
    # band section: a half-ellipse from (Ri, -h/2) over (Ro, 0) to (Ri, +h/2), parametrised by s ∈ [-1, 1]
    hz = height / 2 - rail_d / 2
    a_r = depth - rail_d / 2

    def sec(s):
        ang = s * math.pi / 2
        return Ri + rail_d / 2 + a_r * math.cos(ang) - 0.0, hz * math.sin(ang)

    def pt(theta, s, off=0.0):  # off: out along the section's normal
        rr, z = sec(s)
        ang = s * math.pi / 2
        rr, z = rr + off * math.cos(ang), z + off * math.sin(ang)
        return (rr * math.cos(theta), rr * math.sin(theta), z)
    parts = []
    th = np.linspace(0, 2 * math.pi, 361)[:-1]
    for s in (-1.0, 1.0):
        rr, z = sec(s)
        parts.append(sweep(np.c_[rr * np.cos(th), rr * np.sin(th), np.full_like(th, z)], rail_d, closed=True, smooth=False))
    rr, _ = sec(0.0)
    parts.append(sweep(np.c_[rr * np.cos(th), rr * np.sin(th), np.zeros_like(th)], rail_d * 1.15, closed=True, smooth=False))
    if inner_wall:
        parts.append(m3d.Manifold.cylinder(2 * hz, Ri + rail_d / 2 + inner_wall / 2, Ri + rail_d / 2 + inner_wall / 2,
                                           4 * segments(Ri), True)
                     - m3d.Manifold.cylinder(2 * hz + 1, Ri + rail_d / 2 - inner_wall / 2, Ri + rail_d / 2 - inner_wall / 2,
                                             4 * segments(Ri), True))
    dth = 2 * math.pi / cells
    # Two equal wires whose axes meet (a Steinmetz crossing) intersect in a curve with singular points, and a Y of
    # two tubes from one point meets in near-tangent seams: the union leaves both as pinch edges (export.pinch_edges;
    # earring122's delivered STL read back open with 4,038). So the two wires that would leave one rail point start
    # `half` apart, each in its own T on the rail, and the two families run FAMILY_OFF in and out of the band's
    # surface, so where they cross over the crown their axes pass 2 x FAMILY_OFF apart (still fused)
    half = (wire_d + 0.15) / 2 / (Ri + rail_d / 2)
    off = FAMILY_OFF_MM
    S = np.linspace(-1, 1, 13)
    for k in range(cells):
        for sgn in (1, -1):
            P = [pt(k * dth + sgn * (half + (dth - 2 * half) * (s + 1) / 2), s, sgn * off * math.cos(s * math.pi / 2))
                 for s in S]
            parts.append(sweep(np.asarray(P), wire_d, smooth=True, step=0.15))
    man = union(parts)
    return man, {"kind": "lattice_hoop", "od": round(od, 3), "id": round(2 * Ri, 3), "height": height,
                 "depth": depth, "rail_d": rail_d, "wire_d": wire_d, "cells": cells}


def hoop_envelope(dims: dict, n: int = 96) -> m3d.Manifold:
    """The solid a lattice hoop's wires lie in (its band section revolved, rails included), low-poly: the stand-in
    the interlock search measures clearances on (the wires never come nearer than it)."""
    Ri, depth, h, rd = dims["id"] / 2, dims["depth"], dims["height"], dims["rail_d"]
    ang = np.linspace(-1, 1, 25) * math.pi / 2
    r = Ri + rd / 2 + (depth - rd / 2) * np.cos(ang) + rd / 2 + 0.05
    z = (h / 2 - rd / 2) * np.sin(ang) * (1 + rd / h)
    poly = np.c_[r, z].tolist() + [[Ri - 0.05, h / 2 + 0.05], [Ri - 0.05, -h / 2 - 0.05]]
    cs = m3d.CrossSection([poly])
    if cs.area() <= 0:
        cs = m3d.CrossSection([poly[::-1]])
    return m3d.Manifold.revolve(cs, n)  # about Z: the hoop in the XY face plane


def interlock(big: m3d.Manifold, big_dims: dict, small_od: float, tilt_deg: float = 60.0,
              gap: float = 0.62, **hoop_kw):
    """The small hoop above the big one, turned `tilt_deg` about the vertical (Y) axis, its lower band through the
    big hoop's opening and the big band through its own: hung as the earring hangs, the big band resting `gap`
    under the small hoop's lower band (earring122: 0.62; ≥ INTERLOCK_MIN, cast in place as one tree). The search
    runs on the hoops' envelopes; the built wires clear by at least that. → (small, dims)."""
    small, sd = lattice_hoop(small_od, **hoop_kw)
    rot = [0, float(tilt_deg), 0]
    eb, es = hoop_envelope(big_dims), hoop_envelope(sd).rotate(rot)
    Rb, Rs = big_dims["od"] / 2, sd["od"] / 2
    # linked when the big band (y from Rb - depth to Rb at x = 0) lies inside the small hoop's opening; centred
    # there it is loosest. Hanging, the small hoop sits higher, its lower band `gap` under the big band's inside
    y_c = Rb - big_dims["depth"] / 2
    y_top = y_c + Rs

    def clear(y):
        c = es.translate([0, y, 0])
        return 0.0 if (eb ^ c).volume() > 1e-6 else float(eb.min_gap(c, gap + 1.0))
    if clear(y_c) < max(gap, INTERLOCK_MIN):
        raise ValueError("the small hoop's opening is too small to pass the big band with clearance")
    lo, hi = y_c, y_top
    for _ in range(24):
        mid = (lo + hi) / 2
        if clear(mid) >= gap:
            lo = mid
        else:
            hi = mid
    cand = small.rotate(rot).translate([0, lo, 0])
    sd |= {"tilt_deg": tilt_deg, "centre_y": round(lo, 3), "gap_envelope": round(clear(lo), 3),
           "gap": round(float(big.min_gap(cand, gap + 1.0)), 3)}
    return cand, sd


def pair(man: m3d.Manifold, mode: str = "mirror", gap: float = PAIR_GAP) -> tuple[m3d.Manifold, m3d.Manifold]:
    """The matching earring: mirrored about the YZ plane (a designer pair) or a copy, laid flat beside the first."""
    other = man.mirror([1, 0, 0]) if mode == "mirror" else man
    bb, ob = man.bounding_box(), other.bounding_box()
    return man, other.translate([bb[3] - ob[0] + gap, 0, 0])
