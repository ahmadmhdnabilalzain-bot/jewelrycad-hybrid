"""Sculptural filigree (FULL-CAD track M; analysis/designer_vs_ours/README.md): petal heads of lattice sheets,
granulated domes, rope-wire petals, loop galleries and caged shanks, built as true wire geometry.

The designer's big filigree rings (011: ten folded star-lattice petals; the sunflower 1.stl: a granulated dome in
rope-wire petals over a caged shank) are wire work. They hold thousands of 0.25 mm bars in 0.4-0.6 mm rails, and
hundreds of 0.48 mm granules. An OCC sweep per bar takes hours at that count, so every wire here is a tube mesh
made directly as a manifold3d solid (rotation-minimising frames, closed caps) and fused in one batch union.

1. **Patterns** are 2-D segment graphs in a chart's (u, v) mm: asanoha (the star / hemp-leaf lattice of 011's
   petals), grid, hex, diamond, or any engine/lattice.PATTERNS curve set. `clip` nodes them (each shared bar once),
   cuts them to an outline and runs every bar that meets the outline into its rail.
2. **Charts** map (u, v) to 3-D: `PetalChart` (a petal sheet: rises from its base, curls outward, cups across its
   width, twists, all from a handful of numbers), `CapChart` (a spherical cap: a dome), `BandChart` (round the
   finger: u = arc length on a radius, v along the finger). Bars are straight in (u, v) and are subdivided before
   mapping, so they follow the curved sheet.
3. **Builders** add tubes and balls to a `Net`: `lattice_sheet` (rail + pattern + node beads), `granule_field`,
   `rope`, `wire_petal`, `loop_row`, `milgrain`, `lattice_dome`, `granule_dome`, `cage_shank`, `rosette`.
4. **Heads** are tiers read off the design reading (`reading_params`): a centre (lattice or granulated dome), rings
   of petals (lattice sheets, pointed wires or rope loops), leaves, a loop gallery, and a caged shank with a solid
   sizing plate. `filigree_intent` writes them as a cad.intent.DesignIntent, and `build_from_intent` builds them
   for cad.plan.

Gauges are the designer's (CONVENTIONS §3-4, techniques.yaml; the designer floor wins, ledger #23): lattice wire
0.25, rails 0.45-0.6, granules 0.48 at pitch 1.05 d, rope strands 0.3-0.4, a solid sizing plate 3.3 x 1.4 at the
bottom of an openwork shank (A1 C9). Ring frame: finger axis Y, head +Z, ring centre at the origin.
"""
from __future__ import annotations

import math
import re

import manifold3d as m3d
import numpy as np

SOURCE = "analysis/A1_designer_large/notes.md (011), analysis/pairs/sunflower.md, techniques.yaml filigree / granulation"

GAUGE = {
    "lattice": 0.25,      # 011 section short side p10/p50 0.245 / 0.249 (A1); sunflower lattice 0.25-0.30
    "rail": 0.5,          # 011 petal-edge rails 0.40-0.60 (p90 0.50)
    "hub": 0.6,           # the ring every petal starts from
    "granule": 0.48,      # sunflower dome granules, pitch 0.498 (ORNAMENTS.md §4)
    "granule_pitch": 1.05,
    "strand": 0.34,       # sunflower rope wire 0.25-0.6 overall: two strands
    "ornament": 0.45,     # pointed petals, leaf outlines, loops: ornament wire 0.4-0.6 (pairs/sunflower §4)
    "shank_rail": 0.6,    # 011 cage side rails 0.60 x 0.88-1.09; sunflower edge rails 0.6-0.7
    "cross": 0.25,        # cage cross wires
    "plate_w": 3.34, "plate_t": 1.40,   # 011 solid sizing plate (A1)
    "milgrain": 0.42,     # beaded edges
    "sheet": 0.25,        # a solid strip in a lattice petal (011's plate class p50 0.246)
}
CHORD_MM = 0.0025     # tube facets: the sagitta of a facet across the wire (the sunflower file's chord p95 is 4 um)
MIN_SIDES = 16        # never fewer facets round a wire (16: a 22.5 deg turn, under the designers' 25-35 deg p95)
STEP_MM = 0.25        # a bar mapped onto a curved chart is split this fine (chord ~13 um, detail edge ~0.18)
SIMPLIFY_MM = 1e-4    # collapse tolerance on the finished wire solid (0.1 um: lossless at any printer resolution)
MAX_EDGE_MM = 0.6     # plan.to_mesh's edge split for a wire solid: a tube's facets are 0.25 long and stay as built
NODE_SHIFT = 0.08     # x the wire: alternate lattice chains' offset along the sheet normal (20 um at 0.25)
NODE_OVER_WIRE = 1.12  # a bead at every lattice node of degree >= 3: the bars meet in it, not in knife seams


# ---------------------------------------------------------------------------------------------------------
# Wire primitives: tubes and balls straight into manifold3d
# ---------------------------------------------------------------------------------------------------------

def sides(d: float) -> int:
    """Facets round a wire of Ø d: the chord stays under CHORD_MM, never fewer than MIN_SIDES."""
    r = d / 2
    n = math.pi / math.acos(max(-1.0, 1 - CHORD_MM / r)) if r > CHORD_MM else 3
    return int(max(MIN_SIDES, 4 * math.ceil(n / 4)))


def _frames(P: np.ndarray, closed: bool):
    T = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    a = np.array([0, 0, 1.0]) if abs(T[0, 2]) < 0.9 else np.array([1.0, 0, 0])
    N = np.zeros_like(P)
    v = a - (a @ T[0]) * T[0]
    N[0] = v / np.linalg.norm(v)
    for i in range(1, len(P)):
        v = N[i - 1] - (N[i - 1] @ T[i]) * T[i]
        nv = np.linalg.norm(v)
        N[i] = v / nv if nv > 1e-12 else N[i - 1]
    if closed:  # spread the transport's closing twist over the loop, so the last ring meets the first unturned
        B0 = np.cross(T[-1], N[-1])
        tw = math.atan2(float(B0 @ N[0]), float(N[-1] @ N[0]))
        ang = tw * np.arange(len(P)) / len(P)
        B = np.cross(T, N)
        N = np.cos(ang)[:, None] * N + np.sin(ang)[:, None] * B
    return T, N, np.cross(T, N)


SQUIRCLE = 3.0  # a strip's section |x|^e + |y|^e = r^e: a square with round corners (a pierced sheet's web)


def section(n: int, square: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """A wire's section as unit (cos, sin)-like coordinates round its centre: a circle, or a squircle whose flat
    faces lie along the frame's N and B (a strip lattice cut from sheet: faces parallel to the sheet)."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    if not square:
        return c, s
    k = 2.0 / SQUIRCLE
    return np.sign(c) * np.abs(c) ** k, np.sign(s) * np.abs(s) ** k


def tube_mesh(P, d: float, closed: bool = False, n: int | None = None, up=None, square: bool = False,
              stretch: float = 1.0):
    """A wire of Ø d along the polyline P as a closed triangle mesh (V, F), outward-facing: rings of n
    vertices on rotation-minimising frames (or, with `up` per point, frames whose N follows it: a strip's faces
    stay parallel to the sheet it lies in), flat end caps on an open wire."""
    P = np.asarray(P, float)
    if closed and np.linalg.norm(P[0] - P[-1]) < 1e-9:
        P = P[:-1]
    keep = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-6]
    P = P[keep]
    m = len(P)
    if m < 2:
        raise ValueError("a wire needs two distinct points")
    n = n or sides(d)
    T, N, B = _frames(P, closed)
    if up is not None:
        U = np.asarray(up, float)[keep] if np.ndim(up) == 2 else np.tile(np.asarray(up, float), (m, 1))
        U = U - np.einsum("ij,ij->i", U, T)[:, None] * T
        ok = np.linalg.norm(U, axis=1) > 1e-9
        if ok.all():
            N = U / np.linalg.norm(U, axis=1, keepdims=True)
            B = np.cross(T, N)
    c, s = section(n, square)
    c = c * stretch   # an oval: `stretch` x d along N (a shank rail 0.6 wide, 1.0 deep)
    V = (P[:, None, :] + (d / 2) * (c[None, :, None] * N[:, None, :] +
                                    s[None, :, None] * B[:, None, :])).reshape(-1, 3)
    rings = m if closed else m - 1
    i = np.arange(rings)[:, None]
    j = np.arange(n)[None, :]
    a0, a1 = i * n + j, i * n + (j + 1) % n
    b0, b1 = ((i + 1) % m) * n + j, ((i + 1) % m) * n + (j + 1) % n
    F = np.concatenate([np.stack([a0, b1, b0], -1).reshape(-1, 3), np.stack([a0, a1, b1], -1).reshape(-1, 3)])
    if not closed:   # flat caps, fanned from the ring's first vertex (n - 2 triangles each)
        jj = np.arange(1, n - 1)
        F = np.vstack([F, np.stack([np.zeros(n - 2, int), jj + 1, jj], -1),
                       np.stack([np.full(n - 2, (m - 1) * n), (m - 1) * n + jj, (m - 1) * n + jj + 1], -1)])
    return V, F


def mesh_solid(V, F) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(V, np.float32), tri_verts=np.asarray(F, np.uint32)))


_ICO: dict = {}


def _ico(sub: int):
    if sub not in _ICO:
        import trimesh
        m = trimesh.creation.icosphere(subdivisions=sub, radius=1.0)
        _ICO[sub] = (np.asarray(m.vertices, float), np.asarray(m.faces, np.int64))
    return _ICO[sub]


def ball(c, d: float, n: int | None = None) -> m3d.Manifold:
    """A ball Ø d at c: a geodesic sphere (even facets, no poles), subdivided until a facet sags under CHORD_MM."""
    r = d / 2
    sub = 2
    while sub < 5:
        edge = 1.1 * r * 2 * math.pi / (5 * 2 ** sub)        # an icosphere's edge at this subdivision
        if r - math.sqrt(max(r * r - (edge / 2) ** 2, 0)) <= CHORD_MM / 2:
            break
        sub += 1
    V, F = _ico(sub)
    return mesh_solid(V * r + np.asarray(c, float), F)


class Net:
    """Wires and balls collected for one batch union (a part of the piece)."""

    def __init__(self, name: str = "filigree"):
        self.name = name
        self.solids: list[m3d.Manifold] = []
        self.length = 0.0        # wire length laid, mm
        self.counts: dict[str, int] = {}

    def count(self, key: str, k: int = 1):
        self.counts[key] = self.counts.get(key, 0) + k

    def wire(self, P, d: float, closed: bool = False, ends: bool = False, key: str | None = None, up=None,
             square: bool = False, stretch: float = 1.0):
        P = np.asarray(P, float)
        if len(P) < 2:
            return
        try:
            V, F = tube_mesh(P, d, closed, n=sides(d * stretch) if stretch > 1 else None, up=up, square=square,
                             stretch=stretch)
        except ValueError:
            return
        s = mesh_solid(V, F)
        if s.status() != m3d.Error.NoError or s.is_empty():
            return
        self.solids.append(s)
        seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]) if closed else P, axis=0), axis=1).sum()
        self.length += float(seg)
        if ends and not closed:
            self.solids += [ball(P[0], d), ball(P[-1], d)]
        if key:
            self.count(key)

    def ball(self, c, d: float, key: str | None = None):
        self.solids.append(ball(c, d))
        if key:
            self.count(key)

    def add(self, s: m3d.Manifold, key: str | None = None):
        if s is not None and not s.is_empty():
            self.solids.append(s)
            if key:
                self.count(key)

    def solid(self) -> m3d.Manifold:
        if not self.solids:
            return m3d.Manifold()
        return m3d.Manifold.batch_boolean(self.solids, m3d.OpType.Add) if len(self.solids) > 1 else self.solids[0]


# ---------------------------------------------------------------------------------------------------------
# 2-D patterns (segment graphs in chart mm) and clipping
# ---------------------------------------------------------------------------------------------------------

def asanoha(lo, hi, a: float, rot_deg: float = 0.0):
    """The asanoha (hemp-leaf star) lattice: an equilateral triangle grid of side a with every triangle's centroid
    joined to its three corners, so each grid node is a 12-spoke star (011's petals). Segments (k, 2, 2)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    c = (lo + hi) / 2
    R = np.linalg.norm(hi - lo) / 2 + 2 * a
    h = a * math.sqrt(3) / 2
    nj = int(R / h) + 2
    ni = int(R / a) + 2
    segs = []
    for j in range(-nj, nj + 1):
        for i in range(-ni, ni + 1):
            p = np.array([i * a + (j % 2) * a / 2, j * h])
            q1, q2 = p + [a, 0], p + [a / 2, h]          # the up triangle p, q1, q2
            q3 = p + [-a / 2, h]                        # the down triangle p, q2, q3
            segs += [(p, q1), (p, q2), (p, q3)]
            g1 = (p + q1 + q2) / 3
            g2 = (p + q2 + q3) / 3
            segs += [(g1, p), (g1, q1), (g1, q2), (g2, p), (g2, q2), (g2, q3)]
    S = np.array(segs)
    th = math.radians(rot_deg)
    Rm = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    S = S @ Rm.T + c
    keep = np.all((S.min(1) < hi + a) & (S.max(1) > lo - a), axis=1)
    return S[keep]


def grid(lo, hi, pu: float, pv: float | None = None, rot_deg: float = 0.0):
    """A rectangular wire grid, pitch pu along u and pv along v. Segments (k, 2, 2)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    pv = pv or pu
    c = (lo + hi) / 2
    R = np.linalg.norm(hi - lo) / 2 + max(pu, pv)
    segs = []
    for u in np.arange(-R, R + 1e-9, pu):
        segs.append(((u, -R), (u, R)))
    for v in np.arange(-R, R + 1e-9, pv):
        segs.append(((-R, v), (R, v)))
    S = np.array(segs, float)
    th = math.radians(rot_deg)
    Rm = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    return S @ Rm.T + c


def curves_pattern(name: str, lo, hi, cell: float):
    """An engine/lattice.PATTERNS curve set (diamond, hex, flower_of_life, scales, hatch) as segments."""
    import lattice as LT
    curves, _ = LT.PATTERNS[name](np.asarray(lo, float), np.asarray(hi, float), cell)
    segs = []
    for q in curves:
        q = np.atleast_2d(np.asarray(q, float))[:, :2]
        segs += [(a, b) for a, b in zip(q[:-1], q[1:])]
    return np.array(segs, float)


def pattern(name: str, lo, hi, cell: float, rot_deg: float = 0.0):
    if name == "asanoha":
        return asanoha(lo, hi, cell, rot_deg)
    if name == "grid":
        return grid(lo, hi, cell, None, rot_deg)
    return curves_pattern(name, lo, hi, cell)


def chains(E, tol_deg: float = 2.0) -> list[np.ndarray]:
    """Bars that continue each other straight through a node joined into one polyline (a triangle grid's lines, the
    collinear medians of opposite triangles): no end caps meet face to face inside a node, and one tube runs through
    it. E: (k, 2, 2) segments. Returns polylines (m, 2)."""
    key = lambda p: (round(float(p[0]), 4), round(float(p[1]), 4))  # noqa: E731
    ends: dict = {}
    for i, (a, b) in enumerate(E):
        ends.setdefault(key(a), []).append((i, 0))
        ends.setdefault(key(b), []).append((i, 1))
    cos_t = -math.cos(math.radians(tol_deg))
    nxt: dict = {}   # (edge, end) -> (edge, end) continuing straight through that end's node
    for k, lst in ends.items():
        used = set()
        dirs = []
        for i, e in lst:
            p, q = E[i][e], E[i][1 - e]
            v = q - p
            dirs.append(v / max(np.linalg.norm(v), 1e-12))
        for x in range(len(lst)):
            if x in used:
                continue
            best, bc = None, cos_t
            for y in range(len(lst)):
                if y == x or y in used:
                    continue
                c = float(dirs[x] @ dirs[y])
                if c < bc:
                    best, bc = y, c
            if best is not None:
                used |= {x, best}
                nxt[lst[x]] = lst[best]
                nxt[lst[best]] = lst[x]
    seen = set()
    out = []
    for i in range(len(E)):
        if i in seen:
            continue
        # walk back to a chain end from edge i's end 0, then forward
        e, side = i, 0
        guard = 0
        while (e, side) in nxt and guard < len(E):
            e2, s2 = nxt[(e, side)]
            if e2 == i:
                break
            e, side = e2, 1 - s2
            guard += 1
        start = (e, side)
        pts = [E[e][side]]
        cur, cs = start
        while True:
            seen.add(cur)
            pts.append(E[cur][1 - cs])
            nx = nxt.get((cur, 1 - cs))
            if nx is None or nx[0] in seen:
                break
            cur, cs = nx
        out.append(np.array(pts))
    return out


def clip(S, poly, reach: float = 0.0, min_len: float = 0.0):
    """A segment set noded (shared bars once, crossings split) and cut to the shapely polygon `poly`. A bar ending
    on the outline runs `reach` on past it (into the rail). Returns (edges (k, 2, 2), nodes (m, 2), degree (m,))."""
    from shapely import STRtree
    from shapely.geometry import LineString, MultiLineString, Point
    from shapely.ops import unary_union
    lines = [LineString(s) for s in S if np.linalg.norm(s[1] - s[0]) > 1e-9]
    if not lines:
        return np.zeros((0, 2, 2)), np.zeros((0, 2)), np.zeros(0, int)
    tree = STRtree(lines)
    idx = tree.query(poly)
    net = unary_union([lines[i] for i in idx]).intersection(poly)
    key = lambda p: (round(float(p[0]), 4), round(float(p[1]), 4))  # noqa: E731
    edges, deg, nodes = {}, {}, {}
    geoms = getattr(net, "geoms", [net])
    for g in geoms:
        if g.is_empty or g.geom_type not in ("LineString", "LinearRing"):
            continue
        c = np.asarray(g.coords)
        for p0, p1 in zip(c[:-1], c[1:]):
            if np.linalg.norm(p1 - p0) < 1e-6:
                continue
            k = tuple(sorted((key(p0), key(p1))))
            if k in edges:
                continue
            edges[k] = [p0.copy(), p1.copy()]
            for p in (p0, p1):
                nodes[key(p)] = p
                deg[key(p)] = deg.get(key(p), 0) + 1
    inner = poly.buffer(-1e-3)
    out = []
    for e in edges.values():
        for i, j in ((0, 1), (1, 0)):
            if reach and not inner.contains(Point(e[i])):
                dv = e[i] - e[j]
                e[i] = e[i] + dv / np.linalg.norm(dv) * reach
        if np.linalg.norm(e[1] - e[0]) >= min_len:
            out.append(e)
    E = np.array(out, float).reshape(-1, 2, 2)
    ks = [k for k in nodes if inner.contains(Point(nodes[k]))]
    Nd = np.array([nodes[k] for k in ks], float).reshape(-1, 2)
    D = np.array([deg[k] for k in ks], int)
    return E, Nd, D


# ---------------------------------------------------------------------------------------------------------
# Charts: (u, v) -> xyz, vectorised; normal by finite differences
# ---------------------------------------------------------------------------------------------------------

class Chart:
    def xyz(self, u, v):  # pragma: no cover - interface
        raise NotImplementedError

    def normal(self, u, v, h: float = 1e-3):
        u, v = np.asarray(u, float), np.asarray(v, float)
        du = (self.xyz(u + h, v) - self.xyz(u - h, v))
        dv = (self.xyz(u, v + h) - self.xyz(u, v - h))
        n = np.cross(du, dv)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)

    def path(self, uv, step: float = STEP_MM, closed: bool = False):
        """A (u, v) polyline subdivided to `step` and mapped to 3-D."""
        Q = np.asarray(uv, float)
        if closed:
            Q = np.vstack([Q, Q[:1]])
        seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
        L = np.r_[0, np.cumsum(seg)]
        n = max(2, int(math.ceil(L[-1] / step)) + 1)
        s = np.linspace(0, L[-1], n)
        U, Vv = np.interp(s, L, Q[:, 0]), np.interp(s, L, Q[:, 1])
        X = self.xyz(U, Vv)
        return X[:-1] if closed else X


def _uv_path(uv, step: float = STEP_MM):
    Q = np.asarray(uv, float)
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    n = max(2, int(math.ceil(L[-1] / step)) + 1)
    s = np.linspace(0, L[-1], n)
    return np.c_[np.interp(s, L, Q[:, 0]), np.interp(s, L, Q[:, 1])]


class PetalChart(Chart):
    """A petal sheet. u: along the petal from its base (0) to its tip (length), v: across (arc length), both mm.

    The centreline leaves `base` (ring frame) heading out along azimuth `az` (+ `yaw`, a pinwheel lean) at
    `rise_deg` over the horizontal and bends outward at `curl` (1/mm: 0 straight, > 0 the tip rolls down and
    out). The cross-section is an arc of radius `cup` (mm; None flat) cupped toward the sheet's inner side, so a
    small `cup` rolls the petal into a funnel; `twist_deg` turns the section about the centreline from base to tip
    (a folded petal); `cup_tip` lets the cup open toward the tip (a flared funnel)."""

    def __init__(self, base, az_deg: float, rise_deg: float, curl: float = 0.0, cup: float | None = None,
                 twist_deg: float = 0.0, yaw_deg: float = 0.0, length: float = 10.0, cup_tip: float | None = None,
                 droop: float = 0.0):
        self.base = np.asarray(base, float)
        self.az, self.yaw = math.radians(az_deg), math.radians(yaw_deg)
        self.rise, self.curl = math.radians(rise_deg), float(curl)
        self.cup0, self.cup1 = cup, (cup_tip if cup_tip is not None else cup)
        self.twist = math.radians(twist_deg)
        self.L = float(length)
        self.droop = float(droop)
        a = self.az + self.yaw
        self.er = np.array([math.cos(self.az), math.sin(self.az), 0.0])
        self.ed = np.array([math.cos(a), math.sin(a), 0.0])      # the petal's heading in plan
        self.ep = np.array([-math.sin(a), math.cos(a), 0.0])     # across, horizontal
        self.ez = np.array([0.0, 0.0, 1.0])

    def centre(self, s):
        s = np.asarray(s, float)
        k = self.curl
        b = self.rise - k * s - self.droop * (s / self.L) ** 2
        if abs(k) < 1e-9 and not self.droop:
            rho, z = s * math.cos(self.rise), s * math.sin(self.rise)
        else:  # integrate the heading numerically (exact for any curl / droop law)
            ss = np.linspace(0, max(float(np.max(s)), 1e-6), 400)
            bb = self.rise - k * ss - self.droop * (ss / self.L) ** 2
            rr = np.r_[0, np.cumsum(np.cos(bb[1:]) * np.diff(ss))]
            zz = np.r_[0, np.cumsum(np.sin(bb[1:]) * np.diff(ss))]
            rho, z = np.interp(s, ss, rr), np.interp(s, ss, zz)
        return b, rho, z

    def xyz(self, u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        b, rho, z = self.centre(u)
        C = self.base + rho[..., None] * self.ed + z[..., None] * self.ez
        t = np.cos(b)[..., None] * self.ed + np.sin(b)[..., None] * self.ez
        nrm = -np.sin(b)[..., None] * self.ed + np.cos(b)[..., None] * self.ez   # the sheet's inner (upper) side
        tw = self.twist * np.clip(u / self.L, 0, 1)
        bx = np.cos(tw)[..., None] * self.ep + np.sin(tw)[..., None] * nrm
        nx = -np.sin(tw)[..., None] * self.ep + np.cos(tw)[..., None] * nrm
        del t
        if self.cup0 is None:
            return C + v[..., None] * bx
        f = np.clip(u / self.L, 0, 1)
        Rc = (1 - f) * self.cup0 + f * self.cup1
        ang = v / Rc
        return C + (Rc * np.sin(ang))[..., None] * bx + (Rc * (1 - np.cos(ang)))[..., None] * nx


class CapChart(Chart):
    """A spherical cap round `centre` (ring frame), pole along +z: u, v are the azimuthal-equidistant plane of the
    sphere (mm of arc from the pole), so a pattern drawn in (u, v) covers the dome evenly near its top."""

    def __init__(self, centre, R: float):
        self.c, self.R = np.asarray(centre, float), float(R)

    def xyz(self, u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        s = np.hypot(u, v)
        th = s / self.R
        ph = np.arctan2(v, u)
        return self.c + self.R * np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1)


class BandChart(Chart):
    """Round the finger at radius r(u): u is the arc length at r_ref from the bottom (theta = 0, -z) toward +x, v
    along the finger (y). r may vary with the angle (a callable of theta in radians)."""

    def __init__(self, r, r_ref: float | None = None):
        self.r = r if callable(r) else (lambda th, r=float(r): np.full_like(th, r))
        self.rr = float(r_ref if r_ref is not None else (r if not callable(r) else 10.0))

    def theta(self, u):
        return np.asarray(u, float) / self.rr

    def xyz(self, u, v):
        th = self.theta(u)
        r = self.r(th)
        v = np.asarray(v, float)
        return np.stack([r * np.sin(th), v * np.ones_like(th), -r * np.cos(th)], -1)


# ---------------------------------------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------------------------------------

def blade(length: float, width: float, base_w: float = 0.0, p: float = 0.7, tip: float = 0.0, n: int = 72,
          skew: float = 0.0) -> np.ndarray:
    """A closed petal / leaf outline in (u, v): base at u = 0 (half-width base_w / 2), widest past the middle,
    pointed (tip = 0) or rounded at u = length. skew shifts the widest point (−1 … 1)."""
    x = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
    xs = np.clip(x ** (1.0 + 0.6 * skew) if skew >= 0 else x, 0, 1)
    w = 0.5 * width * np.sin(np.pi * np.clip(xs * 0.92 + 0.04, 0, 1)) ** p
    w = np.maximum(w, 0.5 * base_w * (1 - x) + 0.5 * tip * x)
    u = x * length
    top = np.c_[u, w]
    bot = np.c_[u[::-1], -w[::-1]]
    O = np.vstack([top, bot[1:-1]])
    return O


def round_petal(length: float, width: float, base_w: float, n: int = 96) -> np.ndarray:
    """A rounded (spatulate) petal outline: narrow at the base, widest at ~0.65 of its length, a round tip."""
    t = np.linspace(0, 1, n)
    x = t
    w = 0.5 * base_w + (0.5 * width - 0.5 * base_w) * np.sin(np.pi / 2 * np.clip(x / 0.65, 0, 1)) ** 0.8
    tipz = x > 0.65
    w = np.where(tipz, 0.5 * width * np.sqrt(np.clip(1 - ((x - 0.65) / 0.35) ** 2, 0, 1)), w)
    u = x * length
    top = np.c_[u, w]
    O = np.vstack([top, np.c_[u[::-1], -w[::-1]][1:-1]])
    return O


def lattice_sheet(net: Net, chart: Chart, outline, kind: str = "asanoha", cell: float = 2.0,
                  wire_d: float = GAUGE["lattice"], rail_d: float = GAUGE["rail"], rot_deg: float = 0.0,
                  nodes: bool = False, rib: bool = False, strip: bool = False, bar_step: float = STEP_MM) -> dict:
    """An open lattice sheet: the outline as a rail (Ø rail_d), the pattern clipped inside it, every bar run into
    the rail and a bead at every node of degree >= 3. outline in the chart's (u, v)."""
    from shapely.geometry import Polygon
    O = np.asarray(outline, float)
    poly = Polygon(O).buffer(0)
    if poly.is_empty:
        return {"bars": 0}
    net.wire(chart.path(O, closed=True), rail_d, closed=True, key="rails")
    lo, hi = np.array(poly.bounds[:2]), np.array(poly.bounds[2:])
    S = pattern(kind, lo, hi, cell, rot_deg)
    inner = poly.buffer(-rail_d * 0.25)
    E, Nd, D = clip(S, inner, reach=rail_d * 0.25, min_len=wire_d * 0.6)
    for k, e in enumerate(chains(E)):
        q = _uv_path(e, bar_step)
        nq = chart.normal(q[:, 0], q[:, 1])
        if strip:   # a pierced-sheet web: a squircle section, its faces parallel to the sheet
            net.wire(chart.xyz(q[:, 0], q[:, 1]), wire_d, up=nq, square=True)
        else:   # chains crossing in a node sit a hair apart along the normal: equal tubes axis to axis touch tangentially
            net.wire(chart.xyz(q[:, 0], q[:, 1]) + nq * (NODE_SHIFT * wire_d * (1 if k % 2 else -1)), wire_d)
    if nodes and len(Nd) and not strip:
        X = chart.xyz(Nd[D >= 3, 0], Nd[D >= 3, 1])
        for c in X:
            net.ball(c, wire_d * NODE_OVER_WIRE)
    if rib:   # a midrib rail (a fold line) from the base to the tip
        u0, u1 = O[:, 0].min(), O[:, 0].max()
        net.wire(chart.path(np.array([[u0, 0.0], [u1 - rail_d, 0.0]])), rail_d)
    net.count("bars", len(E))
    return {"bars": int(len(E)), "nodes": int((D >= 3).sum()) if len(D) else 0}


def granule_field(net: Net, chart: Chart, outline=None, d: float = GAUGE["granule"],
                  pitch: float | None = None, sink: float = 0.35, lo=None, hi=None, region=None) -> int:
    """Granules (balls Ø d) on a hex packing at `pitch` in the chart, lifted (1 − sink) d / 2 off the sheet along
    its normal, inside a (u, v) outline (or a region callable(U, V) → bool)."""
    from shapely import contains_xy
    from shapely.geometry import Polygon
    pitch = pitch or GAUGE["granule_pitch"] * d
    if outline is not None:
        poly = Polygon(np.asarray(outline, float)).buffer(-d / 2)
        lo, hi = np.array(poly.bounds[:2]), np.array(poly.bounds[2:])
    h = pitch * math.sqrt(3) / 2
    vs = np.arange(lo[1], hi[1] + 1e-9, h)
    pts = []
    for j, v in enumerate(vs):
        us = np.arange(lo[0] + (pitch / 2 if j % 2 else 0), hi[0] + 1e-9, pitch)
        pts += [(u, v) for u in us]
    P = np.array(pts, float).reshape(-1, 2)
    if outline is not None and len(P):
        P = P[contains_xy(poly, P[:, 0], P[:, 1])]
    if region is not None and len(P):
        P = P[region(P[:, 0], P[:, 1])]
    if not len(P):
        return 0
    X = chart.xyz(P[:, 0], P[:, 1]) + chart.normal(P[:, 0], P[:, 1]) * ((1 - sink) * d / 2)
    for c in X:
        net.ball(c, d)
    net.count("granules", len(X))
    return int(len(X))


def helix(P: np.ndarray, radius: float, pitch: float, phase: float = 0.0, closed: bool = False,
          step: float | None = None) -> np.ndarray:
    """A strand wound round the centreline P at `radius`, one turn per `pitch` (rotation-minimising frames)."""
    P = np.asarray(P, float)
    step = step or pitch / 24   # 24 stations a turn: chord ~3 um, detail edge ~0.08 on a 0.3 strand
    Q = np.vstack([P, P[:1]]) if closed else P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    if closed:  # a whole number of turns round a closed loop, so the strand meets itself
        pitch = L[-1] / max(1, round(L[-1] / pitch))
    n = max(4, int(math.ceil(L[-1] / step)))
    s = np.linspace(0, L[-1], n, endpoint=not closed)
    C = np.stack([np.interp(s, L, Q[:, k]) for k in range(3)], 1)
    _, N, B = _frames(C, closed)
    a = 2 * np.pi * s / pitch + phase
    return C + radius * (np.cos(a)[:, None] * N + np.sin(a)[:, None] * B)


def rope(net: Net, P, strand_d: float = GAUGE["strand"], strands: int = 2, pitch: float | None = None,
         closed: bool = False, fuse: float = 0.12, core: bool = False):
    """A rope wire: `strands` strands (Ø strand_d) twisted round P, overlapping by `fuse` × strand_d so the rope
    casts as one; a thin core wire inside keeps an open rope's strands joined end to end."""
    pitch = pitch or 3.5 * strand_d * strands / 2
    r = (strand_d / 2) * (1 - fuse)
    for k in range(strands):
        net.wire(helix(P, r, pitch, 2 * np.pi * k / strands, closed), strand_d, closed=closed)
    if core:
        net.wire(np.asarray(P, float), strand_d * 0.9, closed=closed)
    net.count("ropes")


def milgrain(net: Net, P, bead_d: float = GAUGE["milgrain"], closed: bool = False, overlap: float = 0.12):
    """Beads along P, overlapping a little so the row casts as one."""
    P = np.asarray(P, float)
    Q = np.vstack([P, P[:1]]) if closed else P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    pitch = bead_d * (1 - overlap)
    n = max(2, int(L[-1] / pitch))
    s = np.linspace(0, L[-1], n, endpoint=not closed)
    for p in np.stack([np.interp(s, L, Q[:, k]) for k in range(3)], 1):
        net.ball(p, bead_d)
    net.count("milgrain_beads", n)


def wire_petal(net: Net, chart: Chart, outline, d: float = GAUGE["ornament"], rope_strand: float | None = None,
               rib: bool = False, inner: float = 0.0, fill: str | None = None, granule_d: float = GAUGE["granule"]):
    """A petal / leaf drawn in wire: its outline (plain wire Ø d, or a rope of two rope_strand strands), an
    optional midrib, an optional inner echo `inner` mm inside, an optional granule fill."""
    from shapely.geometry import Polygon
    O = np.asarray(outline, float)
    P = chart.path(O, step=0.12 if rope_strand else 0.1, closed=True)
    if rope_strand:
        rope(net, P, rope_strand, closed=True)
    else:
        net.wire(P, d, closed=True)
    if rib:
        u0, u1 = O[:, 0].min(), O[:, 0].max()
        net.wire(chart.path(np.array([[u0, 0.0], [u1 - 0.6 * d, 0.0]])), d * 0.8)
    if inner:
        q = Polygon(O).buffer(-inner)
        if not q.is_empty and q.geom_type == "Polygon":
            net.wire(chart.path(np.asarray(q.exterior.coords)[:-1], closed=True), d * 0.8, closed=True)
    if fill == "granules":
        granule_field(net, chart, Polygon(O).buffer(-d / 2).exterior.coords, granule_d)
        # the backing the granules sit in: a sheet under them (granulation is fused to a ground)
        sheet = Polygon(O).buffer(-d * 0.3)
        if not sheet.is_empty:
            sheet_on_chart(net, chart, np.asarray(sheet.exterior.coords)[:-1], GAUGE["sheet"])
    net.count("wire_petals")


def sheet_on_chart(net: Net, chart: Chart, outline, t: float, res: float = 0.25):
    """A solid sheet of thickness t over a (u, v) outline on a chart: the polygon triangulated (earcut on the
    resampled outline, then split to `res`), offset ±t/2 along the chart normal and closed by a side wall on the
    triangulation's own boundary edges."""
    import trimesh
    from shapely.geometry import Polygon
    poly = Polygon(_resample2(np.asarray(outline, float), res)).buffer(0)
    if poly.is_empty or poly.geom_type != "Polygon":
        return
    UV, T = trimesh.creation.triangulate_polygon(poly)
    UV3, T = trimesh.remesh.subdivide_to_size(np.c_[UV, np.zeros(len(UV))], T, res)
    UV = UV3[:, :2]
    mesh2 = trimesh.Trimesh(np.c_[UV, np.zeros(len(UV))], T, process=True)
    UV, T = mesh2.vertices[:, :2], mesh2.faces
    a = UV[T]
    cross = (a[:, 1, 0] - a[:, 0, 0]) * (a[:, 2, 1] - a[:, 0, 1]) - (a[:, 1, 1] - a[:, 0, 1]) * (a[:, 2, 0] - a[:, 0, 0])
    T = np.where(cross[:, None] > 0, T, T[:, ::-1])          # counter-clockwise in (u, v)
    X = chart.xyz(UV[:, 0], UV[:, 1])
    Nn = chart.normal(UV[:, 0], UV[:, 1])
    n = len(UV)
    V = np.vstack([X + Nn * t / 2, X - Nn * t / 2])
    # boundary edges (used once), in the direction they run in their ccw triangle
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = np.sort(E, axis=1)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    B = E[cnt[inv.ravel()] == 1]
    F = np.vstack([T, T[:, ::-1] + n, np.c_[B[:, 1], B[:, 0], B[:, 0] + n], np.c_[B[:, 1], B[:, 0] + n, B[:, 1] + n]])
    for FF in (F, F[:, ::-1]):
        s = mesh_solid(V, FF)
        if s.status() == m3d.Error.NoError and s.volume() > 0:
            net.add(s, key="sheets")
            return


def _resample2(P: np.ndarray, step: float) -> np.ndarray:
    Q = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    n = max(8, int(L[-1] / step))
    s = np.linspace(0, L[-1], n, endpoint=False)
    return np.c_[np.interp(s, L, Q[:, 0]), np.interp(s, L, Q[:, 1])]


def _signed_area(P: np.ndarray) -> float:
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def loop_row(net: Net, rail: np.ndarray, up: np.ndarray, n: int, h: float, w: float, d: float = GAUGE["ornament"],
             lean: float = 0.0, closed: bool = False):
    """A row of oval wire loops standing on a rail (a loop gallery): n loops of height h and width w along the
    rail, each in the plane of the rail's tangent and `up` (per point, unit), overlapping their neighbours."""
    rail = np.asarray(rail, float)
    Q = np.vstack([rail, rail[:1]]) if closed else rail
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.r_[0, np.cumsum(seg)]
    s = np.linspace(0, L[-1], n, endpoint=not closed) if closed else np.linspace(w / 2, L[-1] - w / 2, n)
    C = np.stack([np.interp(s, L, Q[:, k]) for k in range(3)], 1)
    U = np.stack([np.interp(s, L, np.vstack([up, up[:1]])[:, k] if closed else up[:, k]) for k in range(3)], 1)
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    T = np.gradient(C, axis=0) if len(C) > 2 else np.tile(Q[-1] - Q[0], (len(C), 1))
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    for c, tv, uv in zip(C, T, U):
        uv = uv - (uv @ tv) * tv
        uv /= np.linalg.norm(uv)
        P = c + (h / 2) * (1 - np.cos(t))[:, None] * uv + (w / 2) * np.sin(t)[:, None] * (tv + lean * uv)
        net.wire(P, d, closed=True)
    net.count("loops", n)


def lattice_dome(net: Net, centre, R: float, cap_deg: float = 90.0, cell: float = 0.9,
                 wire_d: float = GAUGE["lattice"], base_d: float = GAUGE["hub"]) -> dict:
    """A lattice hemisphere (011's centre): a geodesic triangle net of ~cell bars on a sphere of radius R round
    `centre`, cut at cap_deg from the pole and closed by a base ring."""
    c = np.asarray(centre, float)
    V, E = _geodesic(R, cell)
    pol = np.degrees(np.arccos(np.clip(V[:, 2] / R, -1, 1)))
    keep = pol <= cap_deg + 1e-6
    ring_z = R * math.cos(math.radians(cap_deg))
    bars = 0
    for a, b in E:
        if not (keep[a] or keep[b]):
            continue
        P = _arc(V[a], V[b], R)
        if not (keep[a] and keep[b]):  # cut at the base ring
            if P[:, 2].max() < ring_z:
                continue
            P = P[P[:, 2] >= ring_z - base_d / 2]
            if len(P) < 2:
                continue
        net.wire(P + c, wire_d)
        bars += 1
    deg = np.zeros(len(V), int)
    for a, b in E:
        deg[a] += 1
        deg[b] += 1
    rr = R * math.sin(math.radians(cap_deg))
    t = np.linspace(0, 2 * np.pi, max(48, int(2 * np.pi * rr / 0.3)), endpoint=False)
    net.wire(c + np.c_[rr * np.cos(t), rr * np.sin(t), np.full_like(t, ring_z)], base_d, closed=True)
    net.count("dome_bars", bars)
    return {"bars": bars}


def _arc(a: np.ndarray, b: np.ndarray, R: float, step: float = STEP_MM) -> np.ndarray:
    ang = math.acos(float(np.clip(a @ b / (R * R), -1, 1)))
    n = max(2, int(math.ceil(ang * R / step)) + 1)
    t = np.linspace(0, 1, n)[:, None]
    P = (1 - t) * a + t * b
    return P / np.linalg.norm(P, axis=1, keepdims=True) * R


def _geodesic(R: float, cell: float):
    """An icosphere subdivided until its edges are about `cell` long: (vertices × R, unique edges)."""
    import trimesh
    sub = 0
    while True:
        m = trimesh.creation.icosphere(subdivisions=sub, radius=R)
        if m.edges_unique_length.mean() <= cell * 1.15 or sub >= 6:
            break
        sub += 1
    return np.asarray(m.vertices), np.asarray(m.edges_unique)


def granule_dome(net: Net, centre, R: float, cap_deg: float, d: float = GAUGE["granule"],
                 pitch: float | None = None, shell_t: float = 0.35, sink: float = 0.4) -> int:
    """A granulated dome: a spherical-cap shell (thickness shell_t) round `centre`, covered with granules Ø d at
    `pitch` (a Fibonacci spiral packing, so no seams), each sunk `sink` × d into the shell."""
    c = np.asarray(centre, float)
    pitch = pitch or GAUGE["granule_pitch"] * d
    Rg = R + (1 - sink) * d / 2
    area = 2 * np.pi * Rg ** 2 * (1 - math.cos(math.radians(cap_deg)))
    n = int(area / (pitch ** 2 * math.sqrt(3) / 2))
    k = np.arange(n) + 0.5
    zc = 1 - (1 - math.cos(math.radians(cap_deg))) * k / n
    phi = k * math.pi * (3 - math.sqrt(5))
    rr = np.sqrt(1 - zc ** 2)
    P = np.c_[rr * np.cos(phi), rr * np.sin(phi), zc] * Rg + c
    for p in P:
        net.ball(p, d)
    net.add(cap_shell(c, R, cap_deg, shell_t), key="shells")
    net.count("granules", n)
    return n


def cap_shell(c, R: float, cap_deg: float, t: float) -> m3d.Manifold:
    """A spherical-cap shell (outer radius R, wall t) round c, pole +z, cut at cap_deg."""
    n = max(48, sides(2 * R))
    outer = m3d.Manifold.sphere(R, n)
    inner = m3d.Manifold.sphere(R - t, n)
    zc = R * math.cos(math.radians(cap_deg))
    box = m3d.Manifold.cube([4 * R, 4 * R, 2 * R], True).translate([0, 0, zc + R])
    return ((outer - inner) ^ box).translate(tuple(float(x) for x in c))


def rosette(net: Net, centre, normal, r: float, n_petals: int = 8, d: float = GAUGE["ornament"] * 0.8,
            granule_d: float = GAUGE["granule"]):
    """A small wire rosette (the sunflower's side flowers): n round wire petals round a granule boss."""
    c = np.asarray(centre, float)
    nz = np.asarray(normal, float) / np.linalg.norm(normal)
    ex = np.cross(nz, [0, 0, 1.0]) if abs(nz[2]) < 0.9 else np.cross(nz, [1.0, 0, 0])
    ex /= np.linalg.norm(ex)
    ey = np.cross(nz, ex)
    t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    pw = 2 * np.pi * r / n_petals * 0.55
    for k in range(n_petals):
        a = 2 * np.pi * k / n_petals
        er, ep = math.cos(a) * ex + math.sin(a) * ey, -math.sin(a) * ex + math.cos(a) * ey
        P = c + (granule_d * 0.4 + (r / 2) * (1 - np.cos(t)))[:, None] * er + (pw / 2 * np.sin(t))[:, None] * ep
        net.wire(P, d, closed=True)
    net.ball(c + nz * granule_d * 0.2, granule_d * 1.6)
    net.wire(c + (r + d / 2) * (np.cos(t)[:, None] * ex + np.sin(t)[:, None] * ey), d, closed=True)
    net.count("rosettes")


# ---------------------------------------------------------------------------------------------------------
# The caged shank: rails, a cross-wire mesh, a solid sizing plate at the bottom
# ---------------------------------------------------------------------------------------------------------

def _smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def shank_width(p: dict):
    """w(theta) (theta in rad from the bottom): the bottom width to the top width, widening past `flare_from_deg`."""
    if p.get("w_table"):   # (deg from the bottom, width) stations, eased between: a band that widens in stages
        T = np.asarray(p["w_table"], float)
        a, w = np.radians(T[:, 0]), T[:, 1]

        def W(th):
            x = np.abs(np.asarray(th, float))
            k = np.clip(np.searchsorted(a, x) - 1, 0, len(a) - 2)
            f = _smooth01((x - a[k]) / np.maximum(a[k + 1] - a[k], 1e-9))
            return w[k] + (w[k + 1] - w[k]) * f
        return W
    wb, wt = float(p["w_bottom"]), float(p["w_top"])
    a0 = math.radians(p.get("flare_from_deg", 60.0))
    a1 = math.radians(p.get("flare_to_deg", 165.0))
    return lambda th: wb + (wt - wb) * _smooth01((np.abs(np.asarray(th, float)) - a0) / max(a1 - a0, 1e-6))


def sizing_plate(r0: float, w: float, t: float, deg: float, edge: float = 0.2) -> m3d.Manifold:
    """The solid sizing segment (A1 C9): a w x t rounded section revolved over `deg` at the bottom of the ring."""
    cs = m3d.CrossSection.square([t + 0.1, w]).translate([r0 - 0.1, -w / 2])   # into the bore: the bore cut makes its inside
    e = min(edge, t / 2 - 0.01, w / 2 - 0.01)
    cs = cs.offset(-e, m3d.JoinType.Round).offset(e, m3d.JoinType.Round)
    n = max(96, int(360 / 1.0))
    s = m3d.Manifold.revolve(cs, n, deg)
    # revolve: x radial, the section's y becomes the axis z, from +x toward +y. Centre it on -z of the ring frame
    s = s.rotate([0.0, 0.0, 90.0 - deg / 2]).rotate([-90.0, 0.0, 0.0])
    return s


def cage_shank(net: Net, p: dict) -> dict:
    """An openwork shank round the finger (A1 C10, pairs/sunflower §3): two side rails (each a pair of round wires
    stacked radially, `rail_d`, spanning the band's thickness), a cross-wire grid on the outside (and, with
    inner_lift, a second grid lifted off the finger), optional rope rails along the outside edges and milgrain on
    them, and a solid sizing plate over the bottom `plate_deg`."""
    r0 = float(p["id_mm"]) / 2
    t = float(p["t"])
    rd = float(p.get("rail_d", GAUGE["shank_rail"]))
    cd = float(p.get("cross_d", GAUGE["cross"]))
    W = shank_width(p)
    half = math.radians(p.get("plate_deg", 40.0) / 2) if p.get("plate_deg") else 0.0
    th = np.linspace(-math.pi, math.pi, 1441)[:-1]
    out = []
    # side rails: closed loops round the finger, the plate sits on them
    # each side rail one oval wire rd wide spanning the band's depth (011: 0.60 x 0.88-1.09), just off the bore
    depth = max(rd, min(t - 0.06, float(p.get("rail_depth", 99.0))))
    rc = max(r0 + 0.03 + depth / 2, r0 + t - depth / 2)   # flush with the band's outside: the cross grid ends in it
    radial = np.c_[np.sin(th), np.zeros_like(th), -np.cos(th)]
    for side in (-1, 1):
        y = side * (W(th) / 2 - rd / 2)
        net.wire(np.c_[rc * np.sin(th), y, -rc * np.cos(th)], rd, closed=True, key="shank_rails", up=radial,
                 stretch=depth / rd)
        out.append(float(np.max(np.abs(y))))
    # middle rails (a wire bundle shank: parallel wires across the width)
    mids = int(p.get("mid_rails", 0))
    for k in range(mids):
        f = (k + 1) / (mids + 1) * 2 - 1
        y = f * (W(th) / 2 - rd / 2)
        P = np.c_[(r0 + t - rd / 2) * np.sin(th), y, -(r0 + t - rd / 2) * np.cos(th)]
        if p.get("mid_rope"):   # rope wires along the band (a wire-bundle shank of twisted wire)
            rope(net, P, float(p.get("strand_d", GAUGE["strand"])), closed=True)
        else:
            net.wire(P, rd, closed=True, key="shank_rails")
    # the cross-wire grid on the outside face (and inside, lifted)
    layers = [r0 + t - cd / 2]
    if p.get("inner_lift"):
        layers.append(r0 + float(p["inner_lift"]))
    if p.get("kind") == "rails":
        layers = []   # a railed (not caged) shank: rails and ropes only
    pu, pv = float(p.get("grid_u", 0.7)), float(p.get("grid_v", 0.7))
    keep_from = half + math.radians(1.0)
    bars = 0
    for rl in layers:
        ch = BandChart(rl, rl)
        umax = math.pi * rl
        # transverse wires (across the finger, along y) every pu of arc
        for u in np.arange(-umax, umax, pu):
            a = u / rl
            if abs(a) < keep_from:
                continue
            hw = W(np.array([a]))[0] / 2 - rd / 2
            net.wire(ch.path(np.array([[u, -hw - rd * 0.3], [u, hw + rd * 0.3]]), step=0.12), cd)
            bars += 1
        # longitudinal wires (round the finger) every pv across, inside the rails, stopping at the plate
        wmax = float(np.max(W(th)))
        for v in np.arange(-wmax / 2 + rd + pv / 2, wmax / 2 - rd, pv):
            a = np.linspace(keep_from - math.radians(0.5), 2 * math.pi - keep_from + math.radians(0.5), 1200)
            a = np.where(a > math.pi, a - 2 * math.pi, a)
            inside = (W(a) / 2 - rd * 0.6) > abs(v)
            # runs of the arc where the band is wide enough for this wire
            idx = np.flatnonzero(inside)
            if not len(idx):
                continue
            ang = np.unwrap(a)
            runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
            for rr in runs:
                if len(rr) < 4:
                    continue
                aa = ang[rr]
                rv = rl - 0.2 * cd   # just under the cross wires: equal tubes crossing axis to axis touch tangentially
                net.wire(np.c_[rv * np.sin(aa), np.full(len(aa), v), -rv * np.cos(aa)], cd)
                bars += 1
    # rope wires along the outside edges, milgrain beside them
    if p.get("rope_edges"):
        for side in (-1, 1):
            y = side * (W(th) / 2 - rd / 2)
            P = np.c_[(r0 + t + 0.1) * np.sin(th), y, -(r0 + t + 0.1) * np.cos(th)]
            rope(net, P, float(p.get("strand_d", GAUGE["strand"])), closed=True)
    if p.get("milgrain"):
        for side in (-1, 1):
            y = side * (W(th) / 2 - 0.1)
            r = r0 + t / 2
            milgrain(net, np.c_[r * np.sin(th), y, -r * np.cos(th)], float(p.get("milgrain_d", GAUGE["milgrain"])),
                     closed=True)
    if half:
        net.add(sizing_plate(r0, float(p["plate_w"]), float(p["plate_t"]), float(p["plate_deg"])), key="plate")
    net.count("shank_bars", bars)
    return {"bars": bars, "half_width_max": round(max(out), 3)}


# ---------------------------------------------------------------------------------------------------------
# Heads: a centre, rings of petals, leaves, a loop gallery, all from one parameter dict
# ---------------------------------------------------------------------------------------------------------

def petal_outline(ring: dict) -> np.ndarray:
    L, Wd = float(ring["length"]), float(ring["width"])
    if ring.get("shape", "round") == "round":
        return round_petal(L, Wd, float(ring.get("base_w", 1.5)))
    return blade(L, Wd, float(ring.get("base_w", 0.6)), p=float(ring.get("fullness", 0.7)),
                 tip=float(ring.get("tip_w", 0.0)))


def petal_ring(net: Net, ring: dict, hub_r: float, hub_z: float) -> dict:
    """n petals round the head's axis, each a PetalChart from the hub ring: kind 'lattice' (a lattice sheet in a
    rail), 'wire' (an outline wire, optional rib / inner echo), 'rope' (a rope-wire outline), 'granules' (a wire
    outline filled with granules). Petal k sits at azimuth phase + k * 360 / n; `alt` alternates its rise and
    curl (two staggered layers in one ring)."""
    n = int(ring["n"])
    O = petal_outline(ring)
    rb = float(ring.get("r_base", hub_r))
    zb = float(ring.get("z_base", hub_z))
    built = {"petals": n, "bars": 0}
    for k in range(n):
        alt = (-1) ** k * float(ring.get("alt", 0.0))
        az = float(ring.get("phase", 0.0)) + 360.0 * k / n
        ch = PetalChart([rb * math.cos(math.radians(az)), rb * math.sin(math.radians(az)), zb], az,
                        float(ring["rise"]) + float(ring.get("rise_alt", 12.0)) * alt / max(float(ring.get("alt", 1.0)), 1e-9), float(ring.get("curl", 0.0)) * (1 + 0.25 * alt),
                        ring.get("cup"), float(ring.get("twist", 0.0)) * (1 - 0.3 * alt), float(ring.get("yaw", 0.0)),
                        float(ring["length"]), ring.get("cup_tip"), float(ring.get("droop", 0.0)))
        kind = ring.get("kind", "lattice")
        if kind == "lattice":
            r = lattice_sheet(net, ch, O, ring.get("pattern", "asanoha"), float(ring.get("cell", 2.0)),
                              float(ring.get("wire_d", GAUGE["lattice"])), float(ring.get("rail_d", GAUGE["rail"])),
                              rot_deg=float(ring.get("pattern_rot", 0.0)) + 17.0 * k, rib=bool(ring.get("rib")),
                              strip=ring.get("section") == "strip", bar_step=float(ring.get("bar_step", STEP_MM)))
            built["bars"] += r["bars"]
            if ring.get("echo"):    # a second rail inside the rim (a double frame)
                from shapely.geometry import Polygon
                q = Polygon(O).buffer(-float(ring["echo"]))
                if not q.is_empty and q.geom_type == "Polygon":
                    net.wire(ch.path(np.asarray(q.exterior.coords)[:-1], closed=True),
                             0.8 * float(ring.get("rail_d", GAUGE["rail"])), closed=True, key="rails")
            if ring.get("strip"):   # a solid strip along part of the rim (011's polished folds)
                _rim_strip(net, ch, O, float(ring["strip"]), float(ring.get("sheet_t", GAUGE["sheet"])))
        else:
            wire_petal(net, ch, O, float(ring.get("wire_d", GAUGE["ornament"])),
                       rope_strand=float(ring.get("strand_d", GAUGE["strand"])) if kind == "rope" else None,
                       rib=bool(ring.get("rib")), inner=float(ring.get("inner", 0.0)),
                       fill="granules" if kind == "granules" else None,
                       granule_d=float(ring.get("granule_d", GAUGE["granule"])))
    net.count("petals", n)
    return built


def _rim_strip(net: Net, ch: Chart, O: np.ndarray, width: float, t: float):
    """A solid band `width` wide inside the outer half of a petal's rim (from 0.45 of its length to the tip)."""
    from shapely.geometry import Polygon, box
    poly = Polygon(O).buffer(0)
    band = poly.difference(poly.buffer(-width))
    L = O[:, 0].max()
    band = band.intersection(box(0.45 * L, -1e3, L + 1, 1e3))
    for g in getattr(band, "geoms", [band]):
        if g.geom_type == "Polygon" and g.area > 0.5:
            sheet_on_chart(net, ch, np.asarray(g.exterior.coords)[:-1], t, res=0.3)


def hub_posts(net: Net, hub_r: float, hub_z: float, r_land: float, n: int = 6, d: float = GAUGE["hub"],
              phase: float = 0.0):
    """Posts from the hub ring straight down into the shank (to radius r_land round the finger axis)."""
    for k in range(n):
        a = math.radians(phase + 360.0 * k / n)
        x, y = hub_r * math.cos(a), hub_r * math.sin(a)
        z1 = math.sqrt(max(r_land ** 2 - x * x, 0.0))
        net.wire(np.array([[x, y, hub_z], [x, y, z1]]), d)
    net.count("posts", n)


def flower_head(net: Net, p: dict) -> dict:
    """The whole head: hub ring, centre dome, petal rings, leaves, gallery, posts into the shank."""
    r0 = float(p["id_mm"]) / 2
    hub_r, hub_z = float(p["hub_r"]), float(p["hub_z"])
    rep = {}
    t = np.linspace(0, 2 * np.pi, max(64, int(2 * np.pi * hub_r / 0.3)), endpoint=False)
    net.wire(np.c_[hub_r * np.cos(t), hub_r * np.sin(t), np.full_like(t, hub_z)], float(p.get("hub_d", GAUGE["hub"])),
             closed=True, key="hub")
    c = p.get("centre") or {}
    if c.get("kind") == "lattice_dome":
        rep["centre"] = lattice_dome(net, (0, 0, float(c["z"])), float(c["R"]), float(c.get("cap_deg", 90.0)),
                                     float(c.get("cell", 0.9)), float(c.get("wire_d", GAUGE["lattice"])))
    elif c.get("kind") == "granule_dome":
        rep["centre"] = {"granules": granule_dome(net, (0, 0, float(c["z"])), float(c["R"]),
                                                  float(c.get("cap_deg", 75.0)), float(c.get("d", GAUGE["granule"])),
                                                  shell_t=float(c.get("shell_t", 0.3)))}
        if c.get("collar"):   # the dome's foot: a rope collar
            rr = float(c["R"]) * math.sin(math.radians(float(c.get("cap_deg", 75.0))))
            zz = float(c["z"]) + float(c["R"]) * math.cos(math.radians(float(c.get("cap_deg", 75.0))))
            tt = np.linspace(0, 2 * np.pi, 160, endpoint=False)
            rope(net, np.c_[rr * np.cos(tt), rr * np.sin(tt), np.full_like(tt, zz)], GAUGE["strand"], closed=True)
        # a skirt from the dome's foot down to the hub ring: a short tube wall, so the dome stands on the hub
        cd_ = math.radians(float(c.get("cap_deg", 75.0)))
        zf = float(c["z"]) + float(c["R"]) * math.cos(cd_)
        rf = float(c["R"]) * math.sin(cd_)
        if zf > hub_z + 0.05:
            r_out = max(rf, hub_r) + 0.05
            wall = float(c.get("skirt_t", 0.3))
            sk = m3d.Manifold.cylinder(zf - hub_z + 0.4, r_out, r_out, 96) - \
                m3d.Manifold.cylinder(zf - hub_z + 0.6, r_out - wall, r_out - wall, 96).translate([0, 0, -0.1])
            net.add(sk.translate([0, 0, hub_z - 0.2]), key="skirt")
    rep["rings"] = [petal_ring(net, ring, hub_r, hub_z) for ring in p.get("rings", [])]
    for lf in p.get("leaves", []):
        rep.setdefault("leaves", 0)
        rep["leaves"] += leaf(net, lf)
    if p.get("rim"):
        rim = p["rim"]
        a, b, z = float(rim["a"]), float(rim["b"]), float(rim["z"])
        tt = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        P = np.c_[a * np.cos(tt), b * np.sin(tt), np.full_like(tt, z)]
        if rim.get("rope"):
            rope(net, P, float(rim.get("strand_d", GAUGE["strand"])), closed=True)
        else:
            net.wire(P, float(rim.get("d", GAUGE["ornament"])), closed=True)
        rep["rim"] = True
    g = p.get("gallery")
    if g:
        rep["gallery"] = gallery(net, p, g)
    if p.get("posts"):
        hub_posts(net, hub_r, hub_z, r0 + float(p["post_land"]), int(p["posts"]), phase=float(p.get("post_phase", 0.0)))
    return rep


def leaf(net: Net, lf: dict) -> int:
    """A leaf (mirrored when lf['mirror']): a PetalChart blade from `base`, heading `az`, drawn as a rope or wire
    outline with a midrib, filled with granules or a lattice."""
    O = blade(float(lf["length"]), float(lf["width"]), float(lf.get("base_w", 0.8)), p=0.8)
    n = 0
    for sgn in ((1, -1) if lf.get("mirror") else (1,)):
        bx, by, bz = lf["base"]
        ch = PetalChart([sgn * bx, by, bz], float(lf["az"]) if sgn > 0 else 180.0 - float(lf["az"]),
                        float(lf.get("rise", 0.0)), float(lf.get("curl", 0.0)), lf.get("cup"), float(lf.get("twist", 0.0)) * sgn,
                        0.0, float(lf["length"]), lf.get("cup_tip"), float(lf.get("droop", 0.0)))
        fill = lf.get("fill", "granules")
        if fill == "lattice":
            lattice_sheet(net, ch, O, lf.get("pattern", "asanoha"), float(lf.get("cell", 1.6)))
        else:
            wire_petal(net, ch, O, float(lf.get("wire_d", GAUGE["ornament"])),
                       rope_strand=float(lf["strand_d"]) if lf.get("rope") else None, rib=True,
                       fill="granules", granule_d=float(lf.get("granule_d", GAUGE["granule"])))
        n += 1
    net.count("leaves", n)
    return n


def gallery(net: Net, p: dict, g: dict) -> dict:
    """A loop gallery under the head (the sunflower's oval-loop wall): on each side of the head, a row of upright
    oval loops standing on the band's edge rail, each reaching the head's rim height, so the row's top follows the
    rim while its foot follows the band round the finger (the photo's wavy gallery)."""
    r0 = float(p["id_mm"]) / 2
    sp = p["shank"]
    W = shank_width(sp)
    a0 = math.radians(float(g.get("from_deg", 120.0)))
    t = float(sp["t"])
    z_top = float(g.get("z_top", (p.get("rim") or {}).get("z", r0 + t + float(g.get("h", 2.5)))))
    lw = float(g.get("loop_w", 1.0))
    d = float(g.get("d", GAUGE["ornament"])) * 0.8
    th = np.linspace(a0, 2 * math.pi - a0, 600)
    rails = 0
    for side in (-1, 1):
        y = side * (W(th) / 2 - float(sp.get("rail_d", GAUGE["shank_rail"])) / 2)
        base = np.c_[(r0 + t - 0.15) * np.sin(th), y, -(r0 + t - 0.15) * np.cos(th)]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(base, axis=0), axis=1))]
        n = max(3, int(L[-1] / (lw * float(g.get("pitch", 1.0)))))
        s = np.linspace(lw / 2, L[-1] - lw / 2, n)
        C = np.stack([np.interp(s, L, base[:, k]) for k in range(3)], 1)
        tt = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        tops = []
        for c in C:
            h = z_top - c[2]
            if h < 0.6:
                continue
            ex = np.array([1.0, 0.0, 0.0])
            tt = np.linspace(0, 2 * np.pi, max(48, int((2 * h + lw) * 1.6 / 0.08)), endpoint=False)
            P = c + (h / 2) * (1 - np.cos(tt))[:, None] * np.array([0, 0, 1.0]) + (lw / 2) * np.sin(tt)[:, None] * ex
            net.wire(P, d, closed=True)
            tops.append(c + [0, 0, h])
        net.count("loops", len(tops))
        if len(tops) >= 2:
            T = np.array(tops)
            if g.get("rope_top"):
                rope(net, T, float(g.get("strand_d", GAUGE["strand"])))
            else:
                net.wire(T, float(g.get("d", GAUGE["ornament"])))
        rails += 1
    return {"sides": rails}


def head_and_shank(p: dict) -> tuple[m3d.Manifold, m3d.Manifold, dict]:
    """The head and shank solids from one parameter dict (see reading_params)."""
    import time
    t0 = time.time()
    hs = Net("shank")
    rep = {"shank": cage_shank(hs, dict(p["shank"], id_mm=p["id_mm"]))}
    hn = Net("head")
    rep["head"] = flower_head(hn, p)
    sh, he = hs.solid(), hn.solid()
    rep["counts"] = {**hs.counts, **{k: v for k, v in hn.counts.items()}}
    rep["wire_m"] = round((hs.length + hn.length) / 1000, 2)
    rep["seconds"] = round(time.time() - t0, 1)
    return he, sh, rep


def connect(s: m3d.Manifold, d: float = 0.5, max_gap: float = 3.0, min_vol: float = 0.05, rounds: int = 4):
    """Every loose piece (volume >= min_vol) joined to the main body by a short bridge wire (Ø d) between their
    closest points, when they are within max_gap: (solid, report). A piece farther off stays and is reported (the
    job's one-body check flags it); slivers under min_vol are left for plan.to_mesh's debris rule."""
    from scipy.spatial import cKDTree
    rep = {"bridges": 0, "left": []}
    for _ in range(rounds):
        parts = sorted(s.decompose(), key=lambda q: -q.volume())
        others = [q for q in parts[1:] if q.volume() >= min_vol]
        if not others:
            break
        Vm = np.asarray(parts[0].to_mesh().vert_properties[:, :3], float)
        tree = cKDTree(Vm)
        add = []
        for q in others:
            Vq = np.asarray(q.to_mesh().vert_properties[:, :3], float)
            dist, idx = tree.query(Vq)
            j = int(np.argmin(dist))
            if dist[j] > max_gap:
                rep["left"].append({"mm3": round(q.volume(), 3), "gap_mm": round(float(dist[j]), 2)})
                continue
            a, b = Vq[j], Vm[idx[j]]
            u = (b - a) / max(np.linalg.norm(b - a), 1e-9)
            V, F = tube_mesh(np.array([a - u * 0.6 * d, b + u * 0.6 * d]), d)
            add += [mesh_solid(V, F), ball(a - u * 0.3 * d, d), ball(b + u * 0.3 * d, d)]
            rep["bridges"] += 1
        if not add:
            break
        s = m3d.Manifold.batch_boolean([s] + add, m3d.OpType.Add)
        rep["left"] = []
    return s, rep


# ---------------------------------------------------------------------------------------------------------
# The reading → the head and shank: designer exemplars, switched by what the reading says
# ---------------------------------------------------------------------------------------------------------

# Two designer constructions, measured on the training STLs (lengths in mm at the exemplar's ID; every length scales
# with the finger, every gauge stays): 011.stl (A1 notes: ten star-lattice petals 0.25 wire in 0.4-0.6 rails, a
# lattice hemisphere R 3.5 at 3-7.6 over the finger top, a cage shank of 0.6 rails and 0.25 cross wires, a 3.34 x 1.40
# sizing plate) and the sunflower 1.stl (pairs/sunflower.md: a granulated dome Ø ~5 of 0.48 granules, a 12-24 crown
# of pointed petals at r 1.5-3.5, 24 rope-wire loops at r 4-7, granule-filled leaves at ±7, a looped gallery on the
# sides at w ±7.4, a cage shank 3.05 → 15.3 wide with an inner 0.25 grid lifted 0.5-1.0 off the finger).
LATTICE_FLOWER = {
    "exemplar": "011.stl", "id_mm": 20.0, "span": 41.4, "top_over_finger": 12.4,
    "hub_r": 3.3, "hub_z": 11.0, "posts": 6, "post_land": 0.6,
    "centre": {"kind": "lattice_dome", "R": 3.4, "z": 11.6, "cap_deg": 90, "cell": 0.9},
    "rings": [{"kind": "lattice", "n": 10, "length": 17.0, "width": 21.0, "base_w": 2.0, "rise": 36, "rise_alt": 16,
               "alt": 0.6, "curl": 0.07, "cup": 5.5, "cup_tip": 10.0, "twist": 25, "yaw": 20, "cell": 1.55,
               "pattern": "asanoha", "rail_d": 0.55, "rib": True, "strip": 1.8, "echo": 2.2, "bar_step": 0.3},
              {"kind": "lattice", "n": 5, "length": 9.5, "width": 9.0, "base_w": 1.5, "rise": 72, "curl": 0.05,
               "cup": 2.8, "cup_tip": 4.0, "twist": 20, "yaw": 15, "cell": 1.4, "alt": 0.0, "rail_d": 0.5,
               "phase": 18, "pattern": "asanoha", "bar_step": 0.3}],
    "shank": {"w_bottom": 3.6, "w_top": 4.6, "t": 1.0, "rail_d": 0.6, "grid_u": 0.65, "grid_v": 0.65,
              "plate_deg": 40, "plate_w": 3.34, "plate_t": 1.4},
}
GRANULE_FLOWER = {
    "exemplar": "1.stl (sunflower)", "id_mm": 18.93, "span": 15.3, "top_over_finger": 7.76,
    "hub_r": 2.6, "hub_z": 13.5, "posts": 4, "post_land": 0.5,
    "centre": {"kind": "granule_dome", "R": 2.6, "z": 14.4, "cap_deg": 100, "d": 0.48, "collar": True, "shell_t": 0.25,
               "skirt_t": 0.25},
    "rings": [{"kind": "wire", "n": 24, "length": 5.2, "width": 2.0, "base_w": 0.5, "shape": "pointed", "rise": 58,
               "rise_alt": 14, "alt": 0.5, "curl": 0.12, "cup": None, "wire_d": 0.4, "rib": True},
              {"kind": "rope", "n": 24, "length": 5.8, "width": 1.6, "base_w": 0.6, "shape": "round", "rise": 14,
               "curl": 0.05, "cup": None, "strand_d": 0.3, "phase": 7.5}],
    "leaves": [{"base": [7.3, 0.0, 13.35], "az": 0, "length": 8.0, "width": 4.6, "rise": -38, "curl": 0.06,
                "cup": 6.0, "rope": True, "strand_d": 0.3, "mirror": True}],
    "rim": {"a": 7.6, "b": 7.5, "z": 13.5, "rope": True, "strand_d": 0.32},
    "gallery": {"from_deg": 122, "z_top": 13.5, "loop_w": 1.1, "d": 0.45, "rope_top": True},
    "shank": {"w_table": [[0, 3.2], [40, 4.0], [80, 5.4], [115, 6.1], [150, 14.6], [180, 15.3]], "t": 1.06,
              "rail_d": 0.45, "rail_depth": 0.7, "grid_u": 1.4, "grid_v": 1.3, "inner_lift": 0.55, "mid_rails": 2,
              "mid_rope": True,
              "strand_d": 0.3, "plate_deg": 20, "plate_w": 3.05, "plate_t": 1.06},
}
FLOWER_WORDS = ("flower", "sunflower", "daisy", "rose", "lotus", "blossom", "floral", "petal", "chrysanthemum")
FILIGREE_TECH = ("filigree", "granulation", "openwork.lattice")
NUMBERS = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
           "twelve": 12, "fourteen": 14, "sixteen": 16, "eighteen": 18, "twenty": 20, "twenty-four": 24}
LEN_KEYS = ("length", "width", "base_w", "r_base", "z_base", "R", "z", "hub_r", "hub_z", "a", "b", "w_bottom",
            "w_top", "plate_w")
SCALE_SKIP = ("rail_d", "wire_d", "strand_d", "d", "cell", "t", "plate_t", "grid_u", "grid_v", "inner_lift")


def is_filigree(spec) -> bool:
    """A ring reading this builder takes: filigree / granulation / lattice work with no centre stone, read as a
    figurative or openwork head (a flower motif or the notes' petals), or a flower ring of openwork."""
    if spec is None or spec.piece.category != "ring":
        return False
    tech = set(spec.techniques)
    if not tech & set(FILIGREE_TECH):
        return False
    main = spec.main_stone()
    if main is not None and main.role == "centre":
        return False
    hs = spec.head.style if spec.head is not None else None
    if hs not in (None, "head.figurative", "head.none_openwork", "head.flower_cluster"):
        return False
    return _flower(spec) or (spec.openwork and hs in ("head.figurative", "head.none_openwork"))


def _words(spec) -> str:
    return " ".join([spec.notes or "", " ".join(spec.motifs), " ".join(spec.styles)]).lower()


def _flower(spec) -> bool:
    w = _words(spec)
    return any(f in w for f in FLOWER_WORDS)


def _clauses(spec) -> list[str]:
    return [c.strip() for c in re.split(r"[;.\n]", (spec.notes or "").lower()) if c.strip()]


def _together(spec, *groups) -> bool:
    """Some word of every group in one clause of the notes ("lattice" ... "petal" in one clause)."""
    return any(all(any(w in c for w in g) for g in groups) for c in _clauses(spec))


def petal_count(spec, overrides: dict | None = None) -> int | None:
    if (overrides or {}).get("petals"):
        return int(overrides["petals"])
    notes = (spec.notes or "").lower()
    m = re.search(r"(\d+)[- ]?petal", notes)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b[\w\s,-]{0,30}?petal", notes)
    return NUMBERS[m.group(1)] if m else None


def _scaled(d, k: float):
    """A recipe's lengths times k (its gauges, counts and angles kept)."""
    if isinstance(d, list):
        return [_scaled(x, k) for x in d]
    if not isinstance(d, dict):
        return d
    out = {}
    for key, v in d.items():
        if key in ("w_table",):
            out[key] = [[a, round(w * k, 3)] for a, w in v]
        elif key == "base" and isinstance(v, list):
            out[key] = [round(x * k, 3) for x in v]
        elif isinstance(v, (dict, list)):
            out[key] = _scaled(v, k)
        elif key in LEN_KEYS and isinstance(v, (int, float)) and not isinstance(v, bool):
            out[key] = round(v * k, 3)
        else:
            out[key] = v
    return out


def reading_params(spec, id_mm: float, overrides: dict | None = None) -> tuple[dict, list]:
    """The head and shank parameters from the reading, at the designer exemplar's proportions over the finger:
    (params, report rows). The construction follows the reading: lattice petals (lattice / star said of the
    petals, or a lattice flower without granulation), a granulated centre (granulation with seed beads, granules
    or a granulated centre), rope petals (twisted_wire.rope with a granulated flower), granule leaves (a leaf
    motif), a loop gallery (wire loops), a caged shank (lattice or cage said of the shank, or any openwork
    filigree ring) and always a solid sizing plate at its bottom (A1 C9)."""
    tech, w = set(spec.techniques), _words(spec)
    granular = "granulation" in tech and (any(x in w for x in ("seed", "granul", "bead")) or "sunflower" in w)
    lattice_petals = ("openwork.lattice" in tech or "lattice" in w) and (
        _together(spec, ("lattice", "star", "mesh"), ("petal",)) or not granular)
    base = LATTICE_FLOWER if lattice_petals else GRANULE_FLOWER
    k = id_mm / base["id_mm"]
    p = _scaled({key: v for key, v in base.items() if key not in ("exemplar", "id_mm", "span", "top_over_finger")}, k)
    p["id_mm"] = round(id_mm, 3)
    rows = []
    n = petal_count(spec, overrides)
    if lattice_petals:
        if n:
            p["rings"][0]["n"] = int(n)
            p["rings"][1]["n"] = max(3, int(round(n / 2)))
        star = any(x in w for x in ("star", "asanoha", "hemp"))
        pat = "asanoha" if star or "filigree" in tech else "diamond"
        for r in p["rings"]:
            r["pattern"] = pat
        cupped = any(x in w for x in ("cup", "fold", "funnel", "curl", "ruffle"))
        if not cupped:
            for r in p["rings"]:
                r["cup"], r["cup_tip"], r["twist"] = None, None, 0.0
        rows.append({"element": "head", "photo": f"{', '.join(spec.motifs) or 'flower'}: {spec.notes[:120]}",
                     "sketch": "-", "intent": f"{p['rings'][0]['n']} {'cupped, folded ' if cupped else ''}{pat} "
                                              f"lattice petals (wire {GAUGE['lattice']}, rails {p['rings'][0]['rail_d']}) "
                                              f"+ {p['rings'][1]['n']} inner cones round a lattice dome R "
                                              f"{p['centre']['R']}", "why": "011.stl construction, " + SOURCE})
    else:
        if n:
            p["rings"][0]["n"] = int(n)
            p["rings"][1]["n"] = int(n)
        if "twisted_wire.rope" not in tech:
            p["rings"] = p["rings"][:1]
            p["rim"]["rope"] = False
            p["gallery"]["rope_top"] = False
        rows.append({"element": "head", "photo": f"{', '.join(spec.motifs) or 'flower'}: {spec.notes[:120]}",
                     "sketch": "-", "intent": f"granulated dome R {p['centre']['R']} of Ø{GAUGE['granule']} granules, "
                                              f"{p['rings'][0]['n']} pointed wire petals"
                                              + (f", {p['rings'][1]['n']} rope-wire loops" if len(p['rings']) > 1 else ""),
                     "why": "1.stl (sunflower) construction, " + SOURCE})
    if any("leaf" in m for m in spec.motifs) or "leaves" in w:
        if not p.get("leaves"):
            p["leaves"] = _scaled(GRANULE_FLOWER["leaves"], k)
        fill = "granules" if ("granulation" in tech and _together(spec, ("leaf", "leaves"), ("granul",))) or \
            "granulation" in tech else "lattice"
        for lf in p["leaves"]:
            lf["fill"] = fill
        rows.append({"element": "leaves", "photo": "leaf motif", "sketch": "-",
                     "intent": f"a mirrored pair of {fill}-filled leaves on the shoulders", "why": "pairs/sunflower §3"})
    else:
        p["leaves"] = []
    if not (any(x in w for x in ("loop", "gallery"))):
        p["gallery"] = None
    sh = p["shank"]
    cage = any(x in w for x in ("cage", "caged", "lattice shank", "openwork shank", "grid")) or \
        _together(spec, ("lattice", "mesh", "wire"), ("shank",)) or spec.openwork
    sh["kind"] = "cage" if cage else "rails"
    if not cage:
        sh["grid_u"] = sh["grid_v"] = 99.0
        sh.pop("inner_lift", None)
    if "twisted_wire.rope" in tech and spec.shank is not None and spec.shank.style == "shank.wire_bundle":
        sh["mid_rope"] = True
        sh.setdefault("mid_rails", 3)
    sh["milgrain"] = "milgrain" in tech or any(x in w for x in ("milgrain", "beaded edge"))
    rows.append({"element": "shank", "photo": f"{spec.shank.style if spec.shank else '-'}; {', '.join(sorted(tech))}",
                 "sketch": "-", "intent": f"{'caged' if cage else 'railed'} shank: rails Ø{sh['rail_d']}"
                                          + (f", cross wires Ø{GAUGE['cross']} at {sh['grid_u']}" if cage else "")
                                          + (", rope wires" if sh.get("mid_rope") else "")
                                          + (", milgrain edges" if sh["milgrain"] else "")
                                          + f"; solid sizing plate {sh['plate_w']} x {sh['plate_t']} over "
                                            f"{sh['plate_deg']}°", "why": "A1 C9-C10; techniques.yaml openwork.lattice"})
    p["construction"] = "lattice_flower" if lattice_petals else "granule_flower"
    p["exemplar"] = base["exemplar"]
    p["scale"] = round(k, 4)
    return p, rows


def filigree_intent(spec, rec, id_mm: float, karat: int, report: list, overrides: dict | None = None):
    """The complete DesignIntent of a filigree ring (cad.intent.DesignIntent): a caged shank and a filigree head,
    their joint, the hidden sides; no stones."""
    from cad import intent as I
    p, rows = reading_params(spec, id_mm, overrides)
    report += rows
    it = I.DesignIntent(spec.piece.type, id_mm, int(karat), str(rec.metal["colour"].value), spec.symmetry,
                        report=report)
    sh = dict(p["shank"])
    W = shank_width(sh)
    th = np.array(I.ANGLES, float)
    r0 = id_mm / 2
    path = {"theta": th.tolist(), "w": np.round(W(np.radians(th)), 3).tolist(), "t": [sh["t"]] * len(th),
            "y": [0.0] * len(th), "r_in": [r0] * len(th)}
    head = {key: v for key, v in p.items() if key != "shank"}
    E = I.Element
    it.elements = [E("shank", "shank", "shank.cage", "filigree", sh, path, {"kind": "wire"},
                     [f"solid sizing plate {sh['plate_w']} x {sh['plate_t']} over the bottom {sh['plate_deg']}° (CONV §2 "
                      "resize rule, A1 C9)"]),
                   E("head", "head", "head.filigree", "filigree", head, None, {"kind": "wire"},
                     ["an open cage under the head: posts from the hub ring into the shank"])]
    it.joints = [I.Joint("shank", "head", "weld", 180.0, {"posts": p.get("posts")}, "posts from the hub ring")]
    it.stones = []
    it.archetype = "filigree"
    top = _head_top(p)
    span = 2 * max(max((r.get("r_base", p["hub_r"]) + r["length"]) for r in p["rings"]) * 0.95,
                   (p.get("rim") or {}).get("a", 0.0))
    it.sides = {"back": {"element": "shank", "spec": f"solid sizing plate ±{sh['plate_deg'] / 2}° at the bottom"},
                "underside": {"parts": [{"element": "head", "spec": "open: hub ring and posts, the petals' backs"}]},
                "gallery": {"element": "head", "spec": "loop gallery" if p.get("gallery") else "posts only"}}
    it.expect = {"id_mm": round(id_mm, 3), "bottom_w": round(float(sh.get("plate_w")), 3),
                 "bottom_t": round(float(sh.get("plate_t")), 3), "head_top": round(top, 2),
                 "head_x": round(span, 2), "head_y": round(span, 2), "arms": 0, "stones": 0, "main_stone_mm": 0.0}
    it.notes.append(f"filigree head from {p['exemplar']} proportions ×{p['scale']} ({p['construction']})")
    return it


def _head_top(p: dict) -> float:
    c = p.get("centre") or {}
    top = float(c.get("z", 0)) + float(c.get("R", 0))
    for r in p.get("rings", []):
        top = max(top, float(r.get("z_base", p["hub_z"])) + float(r["length"]) * math.sin(math.radians(r["rise"])))
    return top - float(p["id_mm"]) / 2


def params_of(d: dict) -> dict:
    """The head + shank parameter dict back from a filigree intent (as a dict)."""
    p = {}
    for e in d["elements"]:
        if e["template"] == "head.filigree":
            p.update(e["params"])
        elif e["template"] == "shank.cage":
            p["shank"] = dict(e["params"])
    p["id_mm"] = float(d["id_mm"])
    return p


def build_from_intent(d: dict, report: list):
    """cad.plan's entry: the filigree head and caged shank as one Part (one manifold3d solid: the head, the shank,
    the bore cleared, every loose piece bridged to the body)."""
    from cad.types import Part
    p = params_of(d)
    he, sh, rep = head_and_shank(p)
    r0 = p["id_mm"] / 2
    n = max(256, int(math.pi / math.acos(1 - 0.005 / r0)))   # plan.union's own bore, so its cut is a no-op
    bore = m3d.Manifold.cylinder(200.0, r0, r0, n, True).rotate([90.0, 0.0, 0.0])
    solid = (he + sh) - bore
    solid, cr = connect(solid)
    # the booleans of thousands of wires leave edges a fraction of a micron long: collapsed (the surface moves
    # under SIMPLIFY_MM), so a float32 STL welded at 1e-5 (castability, any slicer) stays one closed solid
    solid = solid.simplify(SIMPLIFY_MM)
    c = rep["counts"]
    report.append({"element": "shank", "built": f"shank.cage: {c.get('shank_rails', 0)} rails, {c.get('shank_bars', 0)} "
                                                f"cross wires, {c.get('ropes', 0)} ropes, sizing plate"})
    report.append({"element": "head", "built": f"head.filigree ({p.get('construction')}): {c.get('petals', 0)} petals, "
                                               f"{c.get('bars', 0) + c.get('dome_bars', 0)} lattice bars, "
                                               f"{c.get('granules', 0)} granules, {c.get('loops', 0)} loops, "
                                               f"{c.get('leaves', 0)} leaves; {rep['wire_m']} m of wire, "
                                               f"{cr['bridges']} bridges"})
    return [Part("filigree", "head", solid, meta={"counts": c, "wire_m": rep["wire_m"], "bridges": cr["bridges"],
                                                  "loose": cr["left"], "seconds": rep["seconds"]})]


def route(d: dict, ref=None) -> dict | None:
    """The filigree intent cad.plan builds from `d`: d itself when it holds head.filigree; a filigree intent from the
    reading terms when d holds a figurative head read as filigree / granulation and there is no sketch (the old
    "PlanGap: a figurative head needs the reference sketch"); else None."""
    els = d.get("elements") or []
    if any(e["template"] == "head.filigree" for e in els):
        return d
    fig = next((e for e in els if e["template"] == "head.figurative"), None)
    if fig is None or (ref is not None and getattr(ref, "mesh", None) is not None):
        return None
    pr = fig.get("params") or {}
    if not set(pr.get("techniques") or []) & set(FILIGREE_TECH):
        return None
    from types import SimpleNamespace as NS
    band = next((e for e in els if e.get("role") == "shank"), None)
    spec = NS(piece=NS(category="ring", type=d.get("piece") or "ring.figurative", subtypes=[]),
              motifs=list(pr.get("motifs") or []), techniques=list(pr.get("techniques") or []), styles=[],
              notes=str(pr.get("notes") or ""), openwork=True, stones=[],
              shank=NS(style=(band or {}).get("template")), head=NS(style="head.figurative"),
              main_stone=lambda: None)
    p, rows = reading_params(spec, float(d["id_mm"]))
    head = {k: v for k, v in p.items() if k != "shank"}
    return {"id_mm": d["id_mm"], "piece": d.get("piece"), "karat": d.get("karat"), "symmetry": d.get("symmetry"),
            "elements": [{"name": "shank", "role": "shank", "template": "shank.cage", "params": p["shank"]},
                         {"name": fig["name"], "role": "head", "template": "head.filigree", "params": head}],
            "stones": [], "report_rows": rows}
