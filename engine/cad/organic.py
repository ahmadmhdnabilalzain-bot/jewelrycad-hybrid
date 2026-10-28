"""Organic lattice (track I, ledger #65): the irregular "vein filigree" web a designer draws inside a leaf, a dome or a
shank panel, built as ONE watertight solid of round wires with smooth fused nodes.

The reference is KOCANLı (a leaf drop, analysis/track_i): a 0.65 outline and midrib, S-curved veins branching from the
midrib with free round ends, and a 0.30 net of long, gently curved strokes crossing in irregular cells, on a leaf
cupped across its width; a bail loop at the stem and a casting runner arc with its gates beside the leaf.

How it is built (deterministic for a seed):

1. the web, in a 2-D (u, v) domain: seeds Poisson-spread over the region (spacing `cell`, `irregularity` 0 = an
   even foam after Lloyd relaxation, 1 = raw dart throwing), their Voronoi edges noded against the rails (outline,
   midrib, veins), short edges collapsed, dangling ends pruned; then the edges chained into strokes (at each node the
   two edges that continue each other most straightly) and each stroke drawn as a smooth B-spline, every T-end run
   onto the curve it meets: long flowing strokes crossing in irregular cells, as KOCANLı's net reads, not a foam;
2. every curve is mapped onto the surface (a plane, a quadric leaf, a hemisphere dome, a cylinder panel);
3. the solid is the level set of a signed distance field: each wire the exact distance to its polyline minus its
   radius, wires blended pairwise with a polynomial smooth-min (a fillet of k = BLEND x the thinner wire, so nodes
   fuse with no crease), meshed per block by marching cubes on a narrow band, every vertex Newton-projected onto the
   exact field after a tangential relaxation (even triangles, no marching-cubes slivers), decimated, every edge
   split to the printer's detail edge, and checked as a manifold3d Manifold (one body, watertight).

    w = leaf_web(length=39.0, width=19.5)              # the KOCANLı family: outline + midrib + veins + net
    b = pendant(w, cupped(12.8), runner_side=-1)       # Built: watertight trimesh + manifold3d.Manifold
    b = from_params({"kind": "leaf", "runner": True, "runner_side": -1})   # the same, from an intent element
    dome_lattice(r=3.5) / panel_lattice(...)           # the same generator on a dome and on a ring shank panel

Gauges: CONVENTIONS §3-§4 (infill 0.25-0.30 -> outline/veins 0.6-0.65 -> frame/runner 1.2-1.7); KOCANLı measured
0.30 / 0.65 / 1.70 (analysis/A2_designer_sets/notes.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

# KOCANLı's gauges (A2 notes: section area against pi r^2) and the CONVENTIONS hierarchy
GAUGE = {"net": 0.30, "outline": 0.65, "midrib": 0.65, "vein": 0.50, "bail": 0.65, "runner": 1.70, "gate": 0.80}
BLEND = 0.6          # smooth-min fillet width as a share of the thinner wire's radius
VOXEL = 0.035        # marching-cubes cell (mm): 27 cells round a 0.30 wire
BLOCK = 32           # cells per block edge
HOLE_MIN = 0.5       # castability.hole_min: no opening under this
EMPTY = 0.3           # arc_net stops when no point is farther than this x cell from a wire (cells ~ cell across)
MAX_EDGE = 0.08      # after decimation no edge longer: every facet under the printer's 0.1 mm detail edge


# --------------------------------------------------------------------------------------------------------------
# Curves
# --------------------------------------------------------------------------------------------------------------

@dataclass
class Wire:
    """One round wire: a polyline in the (u, v) domain (or already 3-D) and its diameter."""
    P: np.ndarray
    d: float
    kind: str = "net"
    closed: bool = False


@dataclass
class Web:
    """The 2-D drawing of a lattice: wires in (u, v), the region polygon, and what built it."""
    wires: list
    region: np.ndarray                 # closed outline (N, 2)
    meta: dict = field(default_factory=dict)
    extras: list = field(default_factory=list)   # wires already in 3-D (bail, runner): not mapped


def _arclen(P):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]


def resample(P, step, closed=False):
    P = np.asarray(P, float)
    if closed:
        P = np.vstack([P, P[:1]])
    L = _arclen(P)
    n = max(2, int(math.ceil(L[-1] / step)) + 1)
    s = np.linspace(0, L[-1], n)
    Q = np.stack([np.interp(s, L, P[:, k]) for k in range(P.shape[1])], 1)
    return Q[:-1] if closed else Q


def smooth(P, passes=2, closed=False):
    """Chaikin corner cutting (ends kept on an open curve)."""
    P = np.asarray(P, float)
    for _ in range(passes):
        if closed:
            Q = np.roll(P, -1, 0)
            P = np.stack([0.75 * P + 0.25 * Q, 0.25 * P + 0.75 * Q], 1).reshape(-1, P.shape[1])
        else:
            a, b = P[:-1], P[1:]
            mid = np.stack([0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b], 1).reshape(-1, P.shape[1])
            P = np.vstack([P[:1], mid, P[-1:]])
    return P


def hermite(p0, p1, t0, t1, n):
    s = np.linspace(0, 1, n)[:, None]
    h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
    return h00 * p0 + h10 * t0 + h01 * p1 + h11 * t1


# --------------------------------------------------------------------------------------------------------------
# Outlines
# --------------------------------------------------------------------------------------------------------------

def leaf_spine(length, bend=2.5, curl=4.5, n=200):
    """The leaf's midline from the stem (t=0, top, +v) to the tip (t=1): a belly bend to -u and a tip curl to +u
    (KOCANLı: the tip turns 4.5 mm sideways, the belly 2.5 mm the other way)."""
    t = np.linspace(0, 1, n)
    return np.c_[-bend * np.sin(np.pi * t) + curl * t ** 3, length / 2 - length * t], t


def leaf_outline(length=39.0, width=19.5, bend=2.5, curl=6.0, belly=0.40, fullness=(0.85, 1.2), stem_w=0.6, n=200):
    """A closed leaf outline (CCW) round its spine: half-width W/2 * sin(pi t^q)^p, widest at t = `belly`, p running
    from fullness[0] at the stem (full shoulders) to fullness[1] at the tip (a point), a blunt stem of `stem_w`.
    Returns (outline, spine)."""
    S, t = leaf_spine(length, bend, curl, n)
    q = math.log(0.5) / math.log(belly)
    f0, f1 = (fullness, fullness) if np.isscalar(fullness) else fullness
    w = 0.5 * width * np.sin(np.pi * t ** q) ** (f0 + (f1 - f0) * t)
    w = np.maximum(w, stem_w * (1 - t))           # a blunt stem for the bail; the tip runs to a point
    T = np.gradient(S, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.c_[-T[:, 1], T[:, 0]]                  # left of the direction of travel (stem -> tip)
    left, right = S + N * w[:, None], S - N * w[:, None]
    O = np.vstack([right, left[::-1][1:-1]])
    O = smooth(O, 2, closed=True)
    if _area(O) < 0:
        O = O[::-1]
    return O, S


def teardrop_outline(length=30.0, width=18.0, n=200):
    """A drop: round at the bottom, pointed at the top (bail end)."""
    return leaf_outline(length, width, bend=0.0, curl=0.0, belly=0.65, fullness=(1.0, 0.45), n=n)


def _area(O):
    x, y = O[:, 0], O[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


# --------------------------------------------------------------------------------------------------------------
# The web (2-D)
# --------------------------------------------------------------------------------------------------------------

def seeds(region, cell, irregularity, rng, lloyd=None):
    """Poisson-disc seeds over a shapely polygon: dart throwing at a minimum spacing of cell * (1 - 0.45 irr), then
    Lloyd relaxation (fewer passes the more irregular)."""
    import shapely
    lo = np.array(region.bounds[:2])
    hi = np.array(region.bounds[2:])
    rmin = cell * (1 - 0.45 * irregularity)
    n_try = int(40 * region.area / (rmin * rmin)) + 100
    cand = lo + rng.random((n_try, 2)) * (hi - lo)
    cand = cand[shapely.contains_xy(region, cand[:, 0], cand[:, 1])]
    from scipy.spatial import cKDTree
    kept = []
    grid = {}
    for p in cand:
        k = (int(p[0] // rmin), int(p[1] // rmin))
        ok = True
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grid.get((k[0] + dx, k[1] + dy), ()):
                    if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < rmin * rmin:
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            kept.append(p)
            grid.setdefault(k, []).append(p)
    S = np.array(kept)
    passes = lloyd if lloyd is not None else int(round(4 * (1 - irregularity)))
    if passes and len(S) > 3:
        # Lloyd on a dense sample of the region: each seed moves to the centroid of its nearest samples
        m = int(60 * region.area / (cell * cell))
        X = lo + rng.random((m, 2)) * (hi - lo)
        X = X[shapely.contains_xy(region, X[:, 0], X[:, 1])]
        for _ in range(passes):
            _, lab = cKDTree(S).query(X)
            cnt = np.bincount(lab, minlength=len(S))
            ok = cnt > 0
            C = np.stack([np.bincount(lab, X[:, j], len(S)) for j in range(2)], 1)
            S[ok] = C[ok] / cnt[ok, None]
    return S


def _key(p, q=1e-6):
    return (round(float(p[0]) / q), round(float(p[1]) / q))


def web_graph(region_xy, rails, cell, irregularity, rng):
    """The noded net: Voronoi edges of the seeds, split at every rail they cross, inside the region. Returns
    (nodes (N, 2), edges [(i, j)], anchor (N,) bool: the node lies on a rail)."""
    import shapely
    from shapely.geometry import LineString, MultiPoint, Polygon
    from shapely.ops import unary_union
    poly = Polygon(region_xy)
    S = seeds(poly, cell, irregularity, rng)
    vor = shapely.voronoi_polygons(MultiPoint(S), extend_to=poly.buffer(2 * cell))
    lines = [g.exterior for g in vor.geoms]
    rl = [LineString(r) for r in rails]
    net = unary_union(lines + rl)
    net = net.intersection(poly.buffer(1e-4))
    railu = unary_union(rl).buffer(1e-5)
    nodes, idx, edges = [], {}, set()

    def nid(p):
        k = _key(p)
        if k not in idx:
            idx[k] = len(nodes)
            nodes.append(np.asarray(p, float))
        return idx[k]
    for g in getattr(net, "geoms", [net]):
        if g.geom_type != "LineString" or g.is_empty:
            continue
        c = np.asarray(g.coords)
        if railu.contains(g):
            for p in (c[0], c[-1]):
                nid(p)
            continue
        a = nid(c[0])
        for p in c[1:]:
            b = nid(p)
            if a != b:
                edges.add((min(a, b), max(a, b)))
            a = b
    N = np.array(nodes)
    anchor = np.array([railu.contains(shapely.points(p)) for p in N])
    return N, sorted(edges), anchor, len(S)


def collapse(N, edges, anchor, lmin):
    """Merge the ends of every net edge shorter than lmin (a Voronoi sliver, a seed's edge grazing a rail): an
    anchor end keeps its place. Degree-2 interior nodes are kept (they are bends of a stroke)."""
    N = N.copy()
    parent = list(range(len(N)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    changed = True
    while changed:
        changed = False
        for a, b in sorted(edges, key=lambda e: np.linalg.norm(N[e[0]] - N[e[1]])):
            a, b = find(a), find(b)
            if a == b or np.linalg.norm(N[a] - N[b]) >= lmin:
                continue
            if anchor[a] and anchor[b]:
                continue
            if anchor[b]:
                a, b = b, a
            if not anchor[a]:
                N[a] = 0.5 * (N[a] + N[b])
            parent[b] = a
            changed = True
    E = set()
    for a, b in edges:
        a, b = find(a), find(b)
        if a != b:
            E.add((min(a, b), max(a, b)))
    return N, sorted(E)


def prune(N, edges, anchor):
    """Drop dangling net ends (a degree-1 node that is not on a rail) until none is left: every stroke ends in metal."""
    E = set(edges)
    while True:
        deg = np.zeros(len(N), int)
        for a, b in E:
            deg[a] += 1
            deg[b] += 1
        bad = {e for e in E if (deg[e[0]] == 1 and not anchor[e[0]]) or (deg[e[1]] == 1 and not anchor[e[1]])}
        if not bad:
            return sorted(E)
        E -= bad


def strokes(N, edges, anchor, straight=-0.35):
    """Chain the net's edges into strokes: at each interior node the two edges that continue each other most
    straightly (cos < `straight`, i.e. within ~70 deg of a straight line) belong to one stroke, then the next pair
    among the rest (a crossing). Returns [(node list, closed)] longest first."""
    adj = {i: [] for i in range(len(N))}
    for k, (a, b) in enumerate(edges):
        adj[a].append(k)
        adj[b].append(k)
    partner = {}
    for i, ks in adj.items():
        if anchor[i] or len(ks) < 2:
            continue
        dirs = {}
        for k in ks:
            a, b = edges[k]
            v = N[b if a == i else a] - N[i]
            dirs[k] = v / max(np.linalg.norm(v), 1e-12)
        free = list(ks)
        while len(free) >= 2:
            c, x, y = min((float(dirs[x] @ dirs[y]), x, y) for xi, x in enumerate(free) for y in free[xi + 1:])
            if c > straight:
                break
            partner[(x, i)], partner[(y, i)] = y, x
            free.remove(x)
            free.remove(y)
    seen, out = set(), []
    for k0 in range(len(edges)):
        if k0 in seen:
            continue
        seen.add(k0)
        a, b = edges[k0]
        fwd, closed = [a, b], False
        k, node = k0, b
        while (k, node) in partner:
            k = partner[(k, node)]
            if k == k0:
                closed = True
                break
            if k in seen:
                break
            seen.add(k)
            e = edges[k]
            node = e[1] if e[0] == node else e[0]
            fwd.append(node)
        if not closed:
            k, node, back = k0, a, []
            while (k, node) in partner:
                k = partner[(k, node)]
                if k in seen:
                    break
                seen.add(k)
                e = edges[k]
                node = e[1] if e[0] == node else e[0]
                back.append(node)
            fwd = back[::-1] + fwd
        else:
            fwd = fwd[:-1]
        out.append((fwd, closed))
    out.sort(key=lambda sc: -float(np.linalg.norm(np.diff(N[sc[0]], axis=0), axis=1).sum()))
    return out


def stroke_curves(N, edges, anchor, passes=3, step=0.05):
    """Each stroke as a smooth curve (Chaikin's quadratic B-spline through its nodes, the ends kept), then every
    stroke end that meets the middle of another stroke (a T) moved onto that stroke's curve, the move ramped in over
    the last 0.8 mm so the end runs smoothly into the wire it joins."""
    from scipy.spatial import cKDTree
    S = strokes(N, edges, anchor)
    curves = []
    for nodes, closed in S:
        C = smooth(N[nodes], passes, closed=closed)
        curves.append(resample(C, step, closed=closed))
    interior = {}
    for si, (nodes, closed) in enumerate(S):
        for x in (nodes if closed else nodes[1:-1]):
            interior.setdefault(x, []).append(si)
    trees = {}
    for si, (nodes, closed) in enumerate(S):
        if closed:
            continue
        C = curves[si]
        for end in (0, -1):
            x = nodes[end]
            hosts = [h for h in interior.get(x, []) if h != si]
            if anchor[x] or not hosts:
                continue
            h = hosts[0]
            if h not in trees:
                trees[h] = cKDTree(curves[h])
            _, j = trees[h].query(C[end])
            dv = curves[h][j] - C[end]
            L = _arclen(C if end == 0 else C[::-1])
            ramp = np.clip(1 - L / 0.8, 0, 1) ** 2
            ramp = ramp if end == 0 else ramp[::-1]
            C = C + ramp[:, None] * dv
        curves[si] = C
    return curves, S


def vein_curves(spine, n_per_side=5, reach=0.85, angle_deg=32.0, sway=1.5, t0=0.08, t1=0.70, half_w=None,
                rng=None):
    """Secondary veins: from the midrib at stations t0..t1, leaving at `angle_deg` towards the tip, reaching
    `reach` of the half-width, with an S-sway; each ends free (a round cap) inside the net."""
    rng = rng or np.random.default_rng(0)
    L = _arclen(spine)
    T = np.gradient(spine, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    Nn = np.c_[-T[:, 1], T[:, 0]]
    out = []
    for side in (1, -1):
        ts = np.linspace(t0, t1, n_per_side) + rng.uniform(-0.03, 0.03, n_per_side) + (0.04 if side < 0 else 0)
        for t in ts:
            i = int(np.clip(round(t * (len(spine) - 1)), 1, len(spine) - 2))
            hw = half_w[i] if half_w is not None else 8.0
            Lv = reach * hw / math.sin(math.radians(angle_deg)) * rng.uniform(0.85, 1.15)
            a = math.radians(angle_deg)
            d0 = math.cos(a) * T[i] + math.sin(a) * side * Nn[i]
            s = np.linspace(0, 1, max(8, int(Lv / 0.1)))[:, None]
            # an S: out along d0, curving back towards the spine direction, with a sideways sway
            j = min(len(spine) - 1, int(i + Lv / max(L[-1], 1e-9) * len(spine)))
            d1 = T[j]
            p0 = spine[i]
            p1 = p0 + d0 * Lv * 0.75 + d1 * Lv * 0.3
            C = hermite(p0, p1, d0 * Lv * 0.9, d1 * Lv * 0.9, len(s))
            C = C + side * Nn[i] * sway * np.sin(2 * np.pi * s) * (s * (1 - s)) * 2
            out.append(C)
    return out


TRIES = 24            # arc_net: candidate arcs tried through each empty point
VEIN_MIN = 3.0        # a vein clipped shorter than this (mm) is a stub: dropped
TINY = 0.2            # clean_net: an opening narrower than this is a pinhole (it casts as a blob): merged away


def _close_run(P, tree, near):
    """The longest stretch (mm) of P closer than `near` to the wires already laid (`tree`: a KD-tree of their
    samples; a crossing at 30 deg or more is shorter than 4 x near, a near-parallel run, a sliver of an opening,
    is longer)."""
    d = tree.query(P, distance_upper_bound=near)[0]
    close = d < near
    S = _arclen(P)
    best, start = 0.0, None
    for k, c in enumerate(close):
        if c and start is None:
            start = S[k]
        if (not c or k == len(close) - 1) and start is not None:
            best = max(best, S[k] - start)
            start = None
    return best


def _arc_through(p0, R, th, poly, outline, net, rng, stop, step, cell):
    """One arc of radius R through p0 heading th, each end run out until it stops on a wire (T, probability
    `stop`), meets the outline or leaves the region; a loose end is trimmed back to its last wire. None if what is
    left is shorter than a cell."""
    import shapely
    from shapely.geometry import LineString, Point
    c = p0 + R * np.array([-math.sin(th), math.cos(th)])
    a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
    ends = []
    for sgn in (1, -1):
        t = a0 + sgn * np.arange(0, math.pi, step / R)
        Q = c + R * np.c_[np.cos(t), np.sin(t)]
        inside = shapely.contains_xy(poly, Q[:, 0], Q[:, 1])
        n = int(np.argmin(inside)) if not inside.all() else len(Q)
        Q = Q[:max(n + 1, 2)]                     # one point past the outline: the arc meets it and stops on it
        L = LineString(Q)
        hits = L.intersection(net)
        pts = [h for h in getattr(hits, "geoms", [hits]) if h.geom_type == "Point"] if not hits.is_empty else []
        s_end = L.length
        for h in sorted(pts, key=lambda h: L.project(h)):
            sh = L.project(h)
            if sh < 2 * step:
                continue
            if outline.distance(h) < 1e-6 or rng.random() < stop:
                s_end = sh
                break
        k = int(np.searchsorted(_arclen(Q), s_end))
        ends.append(np.vstack([Q[:k], np.asarray(L.interpolate(s_end).coords)]))
    P = np.vstack([ends[1][::-1], ends[0][1:]])
    Lp = LineString(P)
    on = [Lp.project(h) for h in getattr(Lp.intersection(net), "geoms", []) if h.geom_type == "Point"]
    if not on:
        return None
    okL = outline.distance(Point(P[0])) < 0.01 or any(abs(x) < 1e-6 for x in on)
    okR = outline.distance(Point(P[-1])) < 0.01 or any(abs(x - Lp.length) < 1e-6 for x in on)
    s0 = 0.0 if okL else min(on)
    s1 = Lp.length if okR else max(on)
    if s1 - s0 < cell:
        return None
    S = _arclen(P)
    keep = (S > s0) & (S < s1)
    return np.vstack([np.asarray(Lp.interpolate(s0).coords), P[keep], np.asarray(Lp.interpolate(s1).coords)])


def _meets_steeply(P, metal, min_deg=30.0):
    """Both ends of P meet the wire they end on at min_deg or more (a shallow T leaves a slim wedge of an opening
    too narrow to cast open)."""
    from shapely.geometry import Point
    for end, nxt in ((P[0], P[min(4, len(P) - 1)]), (P[-1], P[max(-5, -len(P))])):
        e = Point(end)
        line = min(metal, key=lambda g: g.distance(e))
        s = line.project(e)
        a = np.asarray(line.interpolate(max(s - 0.1, 0)).coords[0])
        b = np.asarray(line.interpolate(min(s + 0.1, line.length)).coords[0])
        t, u = b - a, nxt - end
        c = abs(float(t @ u)) / max(np.linalg.norm(t) * np.linalg.norm(u), 1e-12)
        if c > math.cos(math.radians(min_deg)):
            return False
    return True


def arc_net(region_xy, rails, cell, irregularity, rng, step=0.05, stop=0.45, radius=(5.0, 15.0), near=0.8,
            near_run=3.0, heading=None, spread_deg=45.0):
    """KOCANLı's net: overlapping circular arcs. Each arc is laid through the emptiest point of the region (radius
    `radius` mm, a random heading); from there each end runs out along the arc and, at every wire it meets, stops ON
    it with probability `stop` (a T-junction) or crosses (an X), else runs to the outline. Arcs are added until no
    point is farther than EMPTY x cell from a wire. An arc that runs within `near` of a wire for more than `near_run`
    mm (a sliver of an opening beside a near-parallel wire) is refused and another tried. `irregularity` widens the
    radius range. `heading`: a function point -> preferred direction (rad) the arcs scatter about by `spread_deg`
    (a leaf's net runs across its spine); None = any direction. Returns [polyline (M, 2)]."""
    import shapely
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    from scipy.spatial import cKDTree
    poly = Polygon(region_xy)
    lo, hi = np.array(poly.bounds[:2]), np.array(poly.bounds[2:])
    g = min(0.15, cell / 8)
    gx, gy = np.meshgrid(np.arange(lo[0], hi[0], g), np.arange(lo[1], hi[1], g))
    G = np.c_[gx.ravel(), gy.ravel()]
    G = G[shapely.contains_xy(poly, G[:, 0], G[:, 1])]
    samples = [resample(r, step) for r in rails]
    tree = cKDTree(np.vstack(samples))
    dist = tree.query(G)[0]
    metal = [LineString(r) for r in rails]
    outline = LineString(np.vstack([region_xy, region_xy[:1]]))
    r0, r1 = radius[0] * (1 - 0.4 * irregularity), radius[1]   # more irregular: tighter arcs too
    arcs = []
    while True:
        i = int(np.argmax(dist + rng.uniform(0, 0.05 * cell, len(dist))))
        if dist[i] < EMPTY * cell:
            break
        p0 = G[i]
        net = unary_union(metal)
        P = None
        for _ in range(TRIES):
            th = rng.uniform(0, 2 * np.pi) if heading is None else \
                heading(p0) + rng.normal(0, math.radians(spread_deg)) + rng.choice([0, np.pi])
            P = _arc_through(p0, rng.uniform(r0, r1), th, poly, outline, net, rng, stop, step, cell)
            if P is None or _close_run(P, tree, near) > near_run or not _meets_steeply(P, metal):
                P = None
                continue
            break
        if P is None:   # no arc fits through here: leave this pocket (a disc of EMPTY x cell) as it is
            dist[np.linalg.norm(G - p0, axis=1) < EMPTY * cell] = 0.0
            continue
        arcs.append(P)
        metal.append(LineString(P))
        samples.append(P)
        tree = cKDTree(np.vstack(samples))
        dist = np.minimum(dist, cKDTree(P).query(G, distance_upper_bound=4 * cell)[0])
    return arcs


def clean_net(net_lines, rails, region_xy, net_d, rail_d, gap=TINY):
    """The arcs as a planar graph, cleaned for casting: while an opening (a cell less half its wires) is narrower than
    `gap` (a pinhole the metal would bridge: a blob, not an opening), the shortest net edge on its border is taken
    out (two cells become one); then dangling net ends are pruned back to the wire they hang from. Returns the net as
    merged polylines."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import linemerge, polygonize, unary_union
    rail_u = unary_union([LineString(r) for r in rails])
    rail_buf = rail_u.buffer(1e-5)
    def overshoot(p, e=0.01):   # a T-end lies on its wire only to rounding: run it 0.01 past so it is noded there
        p = np.asarray(p, float).copy()
        for i, j in ((0, 1), (-1, -2)):
            v = p[i] - p[j]
            p[i] = p[i] + v / max(np.linalg.norm(v), 1e-12) * e
        return p
    noded = unary_union([LineString(overshoot(p)) for p in net_lines] + [rail_u])
    segs = [g for g in getattr(noded, "geoms", [noded]) if g.length > 1e-9]
    net = [g for g in segs if not rail_buf.contains(g)]
    rail_segs = [g for g in segs if rail_buf.contains(g)]
    region = Polygon(region_xy).buffer(1e-4)
    for _ in range(200):
        faces = [f for f in polygonize(unary_union(net + rail_segs)) if region.contains(f.representative_point())]
        bad = None
        for f in faces:
            wall = rail_d / 2 if f.boundary.buffer(1e-4).intersection(rail_u).length > 1e-3 else net_d / 2
            if f.buffer(-(wall + gap / 2)).is_empty:
                bad = f
                break
        if bad is None:
            break
        edge = bad.boundary.buffer(1e-6)
        border = [g for g in net if edge.contains(g)]
        if not border:
            break
        net.remove(min(border, key=lambda g: g.length))
    # dangling ends: a net end that meets nothing (degree 1, off the rails) is pruned back
    while True:
        ends = {}
        for g in net:
            for c in (g.coords[0], g.coords[-1]):
                k = (round(c[0], 6), round(c[1], 6))
                ends[k] = ends.get(k, 0) + 1
        from shapely.geometry import Point
        loose = [g for g in net if any(ends[(round(c[0], 6), round(c[1], 6))] == 1 and
                                         (rail_u.distance(Point(c)) > 1e-5 or g.length < 0.02)
                                         for c in (g.coords[0], g.coords[-1]))]
        if not loose:
            break
        net = [g for g in net if g not in loose]
    merged = linemerge(net) if net else None
    return [np.asarray(g.coords) for g in getattr(merged, "geoms", [merged])] if merged is not None else []


def web(region, rails=(), cell=1.5, irregularity=0.6, smoothness=3, seed=7, net_d=GAUGE["net"],
        rail_d=GAUGE["outline"], step=0.05, style="voronoi", stop=0.45, heading=None):
    """The generic web: any closed outline (u, v) filled with a net of Ø`net_d`, the outline itself as a rail of
    Ø`rail_d` and any extra rails [(polyline, d)] (midrib, veins) the net is noded against. style "voronoi": a
    seeded Voronoi foam chained into strokes (even cells); "arcs": overlapping circular arcs laid through the
    emptiest point, each end stopping on a wire it meets (a T) or crossing it (an X): arc_net, KOCANLı's net."""
    rng = np.random.default_rng(seed)
    O = np.asarray(region, float)
    if _area(O) < 0:
        O = O[::-1]
    if cell - net_d < HOLE_MIN:
        raise ValueError(f"cell {cell} leaves openings under {HOLE_MIN} mm")
    rails = [(np.asarray(p, float), float(d)) for p, d in rails]
    if style == "arcs":
        R = [np.vstack([O, O[:1]])] + [p for p, _ in rails]
        C = arc_net(O, R, cell, irregularity, rng, step, stop, heading=heading)
        C = clean_net(C, R, O, net_d, max([rail_d] + [d for _, d in rails]))
        wires = [Wire(resample(O, step, closed=True), rail_d, "outline", closed=True)]
        wires += [Wire(resample(p, step), d, "rail") for p, d in rails]
        wires += [Wire(resample(c, step), net_d, "net") for c in C]
        return Web(wires, O, {"style": style, "cell": cell, "irregularity": irregularity, "stop": stop,
                              "seed": seed, "strokes": len(C), "net_d": net_d, "rail_d": rail_d})
    N, E, anchor, n_seeds = web_graph(O, [np.vstack([O, O[:1]])] + [p for p, _ in rails], cell, irregularity, rng)
    N, E = collapse(N, E, anchor, 0.38 * cell)
    E = prune(N, E, anchor)
    curves, S = stroke_curves(N, E, anchor, passes=smoothness, step=step)
    wires = [Wire(resample(O, step, closed=True), rail_d, "outline", closed=True)]
    wires += [Wire(resample(p, step), d, "rail") for p, d in rails]
    wires += [Wire(c, net_d, "net", closed=sc[1]) for c, sc in zip(curves, S)]
    return Web(wires, O, {"style": style, "cell": cell, "irregularity": irregularity, "smoothness": smoothness, "seed": seed,
                          "seeds": n_seeds, "net_edges": len(E), "strokes": len(S), "net_d": net_d,
                          "rail_d": rail_d})


def leaf_web(length=39.0, width=19.5, bend=2.5, curl=6.0, cell=2.4, irregularity=0.8, veins=5, midrib=True,
             midrib_wave=0.35, seed=7, net_d=GAUGE["net"], outline_d=GAUGE["outline"], vein_d=GAUGE["vein"],
             cup_radius=12.8, belly=0.40, fullness=(0.85, 1.2), vein_kw=None, smoothness=4, **kw):
    """KOCANLı's family: a leaf outline, a (wavy) midrib from stem to tip, `veins` S-veins a side, the net between.
    The leaf is cupped across its width (radius `cup_radius`, None = flat)."""
    O, S = leaf_outline(length, width, bend, curl, belly=belly, fullness=fullness)
    rails = []
    if midrib:
        T = np.gradient(S, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        Nn = np.c_[-T[:, 1], T[:, 0]]
        t = np.linspace(0, 1, len(S))
        M = S + Nn * (midrib_wave * np.sin(2 * np.pi * 2.3 * t) * np.sin(np.pi * t))[:, None]
        M = M[(t > 0.02) & (t < 0.985)]
        # the midrib runs on into the outline at both ends
        M = np.vstack([S[0] + (M[0] - S[0]) * -0.2, M, S[-1] + (M[-1] - S[-1]) * -0.2])
        rails.append((smooth(M, 2), GAUGE["midrib"]))
        if veins:
            f = fullness[0] + (fullness[1] - fullness[0]) * t
            hw = 0.5 * width * np.sin(np.pi * t ** (math.log(0.5) / math.log(belly))) ** f
            from shapely.geometry import LineString, Point, Polygon
            inner = Polygon(O).buffer(-(outline_d / 2 + vein_d + 0.4))   # a vein stops short of the outline
            for C in vein_curves(M, veins, half_w=np.interp(np.linspace(0, 1, len(M)), t, hw),
                                 rng=np.random.default_rng(seed + 1), **(vein_kw or {})):
                g = LineString(C).intersection(inner)
                parts = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "LineString" and not q.is_empty]
                root = [q for q in parts if q.distance(Point(C[0])) < 1e-6]
                if root and root[0].length > VEIN_MIN:
                    rails.append((np.asarray(root[0].coords), vein_d))
    from scipy.spatial import cKDTree
    Ts = np.gradient(S, axis=0)
    tree = cKDTree(S)

    def across(p):   # the net runs across the leaf: normal to the spine's nearest stretch
        t = Ts[tree.query(p)[1]]
        return math.atan2(t[1], t[0]) + math.pi / 2
    kw.setdefault("style", "arcs")
    w = web(O, rails, cell, irregularity, smoothness, seed=seed, net_d=net_d, rail_d=outline_d,
            heading=across if kw["style"] == "arcs" else None, **kw)
    w.meta.update({"outline": "leaf", "length": length, "width": width, "bend": bend, "curl": curl,
                   "veins": veins, "midrib": midrib, "cup_radius": cup_radius})
    w.meta["spine"] = S
    return w


# --------------------------------------------------------------------------------------------------------------
# Surfaces: (u, v) -> (x, y, z)
# --------------------------------------------------------------------------------------------------------------

def cupped(radius=None, axis_u=0.0, u_lim=None):
    """A leaf cupped across u: the top-view drawing projected straight down onto a cylinder of `radius` along v
    (crown at u = axis_u), as a designer projects a drawn outline onto a surface; None = flat. Past u_lim = (lo, hi)
    the surface runs on along its tangent (a runner beside the leaf stays in the leaf's plane at its edge)."""
    def f(P):
        P = np.asarray(P, float)
        if radius is None:
            return np.c_[P[:, 0], P[:, 1], np.zeros(len(P))]
        u = P[:, 0]
        lo, hi = u_lim if u_lim is not None else (axis_u - 0.9 * radius, axis_u + 0.9 * radius)
        lo, hi = max(lo, axis_u - 0.9 * radius), min(hi, axis_u + 0.9 * radius)
        uc = np.clip(u, lo, hi)
        d = uc - axis_u
        z = np.sqrt(radius * radius - d * d) - radius
        slope = -d / np.sqrt(radius * radius - d * d)
        return np.c_[u, P[:, 1], z + slope * (u - uc)]
    return f


def hemisphere(R, z0=0.0):
    """Azimuthal equidistant: a disc of radius pi R / 2 in (u, v) onto a dome of radius R (crown at +z)."""
    def f(P):
        P = np.asarray(P, float)
        rho = np.linalg.norm(P, axis=1)
        phi = rho / R
        th = np.arctan2(P[:, 1], P[:, 0])
        return np.c_[R * np.sin(phi) * np.cos(th), R * np.sin(phi) * np.sin(th), z0 + R * np.cos(phi)]
    return f


def cylinder_panel(R):
    """A ring shank panel: u = arc length round the finger (0 at the top, +z), v along the finger axis (y)."""
    def f(P):
        P = np.asarray(P, float)
        a = P[:, 0] / R
        return np.c_[R * np.sin(a), P[:, 1], R * np.cos(a)]
    return f


# --------------------------------------------------------------------------------------------------------------
# The solid: smooth-union SDF of polyline tubes, meshed on a narrow band
# --------------------------------------------------------------------------------------------------------------

class Tubes:
    """Polyline tubes (3-D) as one field: f(x) = smin over wires of (distance to the wire's polyline - radius)."""

    def __init__(self, wires, blend=BLEND):
        A, B, R, C = [], [], [], []
        for c, w in enumerate(wires):
            P = np.asarray(w.P, float)
            if w.closed:
                P = np.vstack([P, P[:1]])
            if len(P) < 2:
                continue
            A.append(P[:-1])
            B.append(P[1:])
            R.append(np.full(len(P) - 1, w.d / 2))
            C.append(np.full(len(P) - 1, c))
        self.A, self.B = np.vstack(A), np.vstack(B)
        self.r, self.cid = np.concatenate(R), np.concatenate(C)
        self.blend = blend
        self.rmax = float(self.r.max())
        self.lo = np.minimum(self.A, self.B) - self.r[:, None]
        self.hi = np.maximum(self.A, self.B) + self.r[:, None]

    def field(self, X, segs):
        """f at points X (n, 3) from the segments `segs` (sorted by wire, then index)."""
        if len(segs) == 0:
            return np.full(len(X), 1e3)
        cid = self.cid[segs]
        starts = np.r_[0, np.nonzero(np.diff(cid))[0] + 1, len(segs)].astype(np.int64)
        return _field_kernel()(np.ascontiguousarray(X, np.float64), self.A[segs], self.B[segs], self.r[segs], starts,
                               float(self.blend))


_KERNEL = None


def _field_py(X, A, B, r, starts, blend):
    """The field kernel (compiled by numba, `_field_kernel`): per point, the hard min over each wire's segments,
    then the polynomial smooth-min across wires in wire order."""
    n = X.shape[0]
    nw = starts.shape[0] - 1
    out = np.empty(n)
    for p in _prange(n):
        x0, x1, x2 = X[p, 0], X[p, 1], X[p, 2]
        acc = 1e3
        racc = 0.0
        first = True
        for w in range(nw):
            dmin = 1e30
            for s in range(starts[w], starts[w + 1]):
                a0, a1, a2 = A[s, 0], A[s, 1], A[s, 2]
                e0, e1, e2 = B[s, 0] - a0, B[s, 1] - a1, B[s, 2] - a2
                q0, q1, q2 = x0 - a0, x1 - a1, x2 - a2
                l2 = e0 * e0 + e1 * e1 + e2 * e2
                t = 0.0
                if l2 > 1e-18:
                    t = (q0 * e0 + q1 * e1 + q2 * e2) / l2
                    t = min(1.0, max(0.0, t))
                d0, d1, d2 = q0 - t * e0, q1 - t * e1, q2 - t * e2
                d = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2) - r[s]
                if d < dmin:
                    dmin = d
            rw = r[starts[w]]
            if first:
                acc = dmin
                racc = rw
                first = False
                continue
            k = blend * min(racc, rw)
            h = max(k - abs(acc - dmin), 0.0)
            m = min(acc, dmin) - h * h / (4.0 * k)
            if dmin < acc:
                racc = rw
            acc = m
        out[p] = acc
    return out


def _prange(n):
    return range(n)


def _field_kernel():
    """numba (cadquery's dependency; engine/surface_fit.py uses it too) compiles `_field_py` once per process."""
    global _KERNEL, _prange
    if _KERNEL is None:
        import numba as nb
        _prange = nb.prange
        _KERNEL = nb.njit(parallel=True, cache=False)(_field_py)
    return _KERNEL


def _blocks(T, voxel):
    """The narrow band's blocks: (lo, nb, {block: [segment]}), each block with every segment that can change the
    surface in it (within BLEND x r + 3 cells)."""
    pad = T.rmax + 3 * voxel
    lo = T.lo.min(0) - pad
    hi = T.hi.max(0) + pad
    nb = np.ceil((hi - lo) / (voxel * BLOCK)).astype(int)
    reach = BLEND * T.rmax + 3 * voxel
    blo = np.floor((T.lo - reach - lo) / (voxel * BLOCK)).astype(int).clip(0, nb - 1)
    bhi = np.floor((T.hi + reach - lo) / (voxel * BLOCK)).astype(int).clip(0, nb - 1)
    blocks = {}
    for s in range(len(T.A)):
        for i in range(blo[s, 0], bhi[s, 0] + 1):
            for j in range(blo[s, 1], bhi[s, 1] + 1):
                for k in range(blo[s, 2], bhi[s, 2] + 1):
                    blocks.setdefault((i, j, k), []).append(s)
    return lo, nb, blocks


def mesh_tubes(wires, voxel=VOXEL, blend=BLEND, project=2, relax=4):
    """Marching cubes on a narrow band of the tubes' field, block by block; then `relax` rounds of tangential
    smoothing (each vertex halfway to its neighbours' centroid, then back onto the exact field), which spreads the
    marching-cubes slivers into even triangles; then every vertex Newton-projected onto the exact field. Returns a
    watertight trimesh and the field."""
    import trimesh
    from skimage.measure import marching_cubes
    T = Tubes(wires, blend)
    h = voxel
    lo, nb, blocks = _blocks(T, voxel)
    g = np.arange(BLOCK + 1)
    gx, gy, gz = np.meshgrid(g, g, g, indexing="ij")
    G = np.c_[gx.ravel(), gy.ravel(), gz.ravel()].astype(float)
    verts, faces, nv = [], [], 0
    for (i, j, k), segs in blocks.items():
        segs = np.array(sorted(segs, key=lambda s: (T.cid[s], s)))
        o = np.array([i, j, k]) * BLOCK
        X = lo + (G + o) * h
        f = T.field(X, segs).reshape(BLOCK + 1, BLOCK + 1, BLOCK + 1)
        if f.min() > 0 or f.max() < 0:
            continue
        v, fc, _, _ = marching_cubes(f, 0.0, spacing=(1.0, 1.0, 1.0), allow_degenerate=False)
        verts.append(v + o)            # grid units: shared faces of two blocks give the same numbers
        faces.append(fc + nv)
        nv += len(v)
    V = np.vstack(verts)
    F = np.vstack(faces)
    # weld the block seams (grid units, quantised)
    q = np.round(V * 2 ** 20).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    inv = inv.ravel()
    Vw = np.zeros((inv.max() + 1, 3))
    Vw[inv] = V
    F = inv[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    Vw = lo + Vw * h
    m = trimesh.Trimesh(Vw, F, process=False)
    m.remove_unreferenced_vertices()
    V = np.asarray(m.vertices)
    if relax:
        from scipy import sparse
        e = m.edges_unique
        A = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])),
                              shape=(len(V), len(V))).tocsr()
        deg = np.asarray(A.sum(1)).ravel()[:, None]
        for _ in range(relax):
            V = V + 0.5 * (A @ V / deg - V)
            V = project_vertices(T, V, lo, h, nb, blocks, iters=1)
    if project:
        V = project_vertices(T, V, lo, h, nb, blocks, iters=project)
    m.vertices = V
    # skimage orients faces by the gradient; field < 0 inside, so normals may point in
    if m.volume < 0:
        m.invert()
    return m, T


def project_vertices(T, V, lo, h, nb, blocks, iters=2, eps=1e-4):
    V = V.copy()
    bi = np.floor((V - lo) / (h * BLOCK)).astype(int).clip(0, nb - 1)
    key = bi[:, 0] * nb[1] * nb[2] + bi[:, 1] * nb[2] + bi[:, 2]
    order = np.argsort(key)
    uk, st = np.unique(key[order], return_index=True)
    st = np.r_[st, len(order)]
    E = np.eye(3) * eps
    for a in range(len(uk)):
        ids = order[st[a]:st[a + 1]]
        kk = int(uk[a])
        b = (kk // (nb[1] * nb[2]), (kk // nb[2]) % nb[1], kk % nb[2])
        segs = blocks.get(b)
        if not segs:
            continue
        segs = np.array(sorted(segs, key=lambda s: (T.cid[s], s)))
        X = V[ids]
        for _ in range(iters):
            P = np.vstack([X] + [X + E[c] for c in range(3)] + [X - E[c] for c in range(3)])
            f = T.field(P, segs).reshape(7, -1)
            g = np.stack([(f[1 + c] - f[4 + c]) / (2 * eps) for c in range(3)], 1)
            g2 = np.maximum((g * g).sum(1), 1e-12)
            step = (f[0] / g2)[:, None] * g
            n = np.linalg.norm(step, axis=1, keepdims=True)
            X = X - step * np.minimum(1.0, 0.75 * h / np.maximum(n, 1e-12))   # never more than a cell
        V[ids] = X
    return V


def to_manifold(m):
    import manifold3d as m3d
    M = m3d.Manifold(m3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
    if M.status() != m3d.Error.NoError:
        raise RuntimeError(f"organic lattice: not a manifold ({M.status()})")
    return M


def decimate(m, faces):
    """Quadric decimation to about `faces` triangles (the exact surface is re-projected after)."""
    import fast_simplification
    import trimesh
    if len(m.faces) <= faces:
        return m
    v, f = fast_simplification.simplify(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32),
                                        target_reduction=1 - faces / len(m.faces))
    return trimesh.Trimesh(v.astype(float), f, process=False)


# --------------------------------------------------------------------------------------------------------------
# Elements: bail, runner, the pendant
# --------------------------------------------------------------------------------------------------------------

def bail_loop(at, direction, od=3.4, d=GAUGE["bail"], n=96):
    """A round loop lying in the piece's plane (KOCANLı: OD 3.4, ID 2.1, Ø0.65 wire), its rim on `at`, its centre
    out along `direction`."""
    u = np.asarray(direction, float)
    u /= np.linalg.norm(u)
    Rc = (od - d) / 2
    c = np.asarray(at, float) + u * (Rc - 0.15)     # sunk 0.15 into the stem: a fused joint, not a tangent touch
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return Wire(np.c_[c[0] + Rc * np.cos(a), c[1] + Rc * np.sin(a)], d, "bail", closed=True)


def runner(outline, side, gap=3.8, d=GAUGE["runner"], gates=6, gate_d=GAUGE["gate"], span=(0.06, 1.0), spine=None):
    """A casting runner (CONVENTIONS C12): an arc of Ø`d` offset `gap` from one side of the outline, fed to it by
    `gates` straight gates. side +1 = left of the stem->tip spine. Returns [Wire] in (u, v)."""
    from shapely.geometry import LineString, Point, Polygon
    poly = Polygon(outline)
    off = np.asarray(poly.buffer(gap, 64).exterior.coords)[:-1]
    S = np.asarray(spine, float)
    # keep the offset points on the chosen side of the spine and inside the spine's span
    from scipy.spatial import cKDTree
    _, j = cKDTree(S).query(off)
    T = np.gradient(S, axis=0)
    D = off - S[j]
    side_of = np.sign(T[j, 0] * D[:, 1] - T[j, 1] * D[:, 0])
    t = j / (len(S) - 1)
    keep = (side_of == side) & (t >= span[0]) & (t <= span[1])
    if keep.sum() < 4:
        raise ValueError("no room for a runner on that side")
    # the longest run of kept points along the (closed) offset
    idx = np.nonzero(keep)[0]
    runs, cur = [], [idx[0]]
    for a, b in zip(idx[:-1], idx[1:]):
        if b == a + 1:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    runs.append(cur)
    if len(runs) > 1 and runs[0][0] == 0 and runs[-1][-1] == len(off) - 1:
        runs[0] = runs[-1] + runs[0]
        runs.pop()
    R = smooth(off[max(runs, key=len)], 2)
    R = resample(R, 0.1)
    out = [Wire(R, d, "runner")]
    L = _arclen(R)
    ext = LineString(np.vstack([outline, outline[:1]]))
    for s in np.linspace(0.04, 0.96, gates) * L[-1]:
        p = np.array([np.interp(s, L, R[:, 0]), np.interp(s, L, R[:, 1])])
        q = np.asarray(ext.interpolate(ext.project(Point(p))).coords[0])
        v = (q - p) / max(np.linalg.norm(q - p), 1e-9)
        out.append(Wire(np.array([p, q + v * 0.1]), gate_d, "gate"))
    return out


@dataclass
class Built:
    mesh: object          # trimesh, watertight
    manifold: object      # manifold3d.Manifold
    meta: dict


def build(w: Web, surface=None, voxel=VOXEL, blend=BLEND, faces=None, extras=(), max_edge=MAX_EDGE):
    """The web on a surface -> one watertight solid. `extras`: wires already in 3-D. faces: decimate to about this
    many triangles, then split every edge over `max_edge` (each step re-projected onto the exact field)."""
    import time
    t0 = time.time()
    surface = surface or cupped(None)
    W3 = []
    for wr in w.wires:
        P = surface(wr.P) if wr.P.shape[1] == 2 else wr.P
        W3.append(Wire(P, wr.d, wr.kind, wr.closed))
    W3 += list(w.extras) + list(extras)
    m, T = mesh_tubes(W3, voxel, blend)
    if faces:
        lo, nb, blocks = _blocks(T, voxel)
        m = decimate(m, faces)
        m.vertices = project_vertices(T, m.vertices, lo, voxel, nb, blocks, iters=2)
        # no facet wider than the printer's detail edge (detail_metrics.PRINTER 0.1 mm): decimation coarsens the
        # thicker wires most, where a wide facet turns the most; split them and put the new vertices on the surface
        r = to_manifold(m).refine_to_length(max_edge).to_mesh()
        import trimesh
        m = trimesh.Trimesh(np.asarray(r.vert_properties)[:, :3].astype(float), np.asarray(r.tri_verts), process=False)
        m.vertices = project_vertices(T, m.vertices, lo, voxel, nb, blocks, iters=2)
    M = to_manifold(m)
    parts = M.decompose()
    if len(parts) > 1:   # a fragment that touches nothing would cast loose: keep the body that holds the rest
        M = max(parts, key=lambda q: q.volume())
    out = M.to_mesh()
    import trimesh
    tm = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    meta = dict(w.meta)
    meta.pop("spine", None)
    meta.update({"wires": {k: sum(1 for x in W3 if x.kind == k) for k in sorted({x.kind for x in W3})},
                 "gauges": {k: next(x.d for x in W3 if x.kind == k) for k in sorted({x.kind for x in W3})},
                 "fragments_dropped": len(parts) - 1, "volume_mm3": round(M.volume(), 3),
                 "faces": len(tm.faces), "watertight": bool(tm.is_watertight), "genus": int(M.genus()),
                 "voxel": voxel, "blend": blend, "seconds": round(time.time() - t0, 1)})
    return Built(tm, M, meta)


def pendant(w: Web, surface=None, bail=True, runner_side=None, runner_kw=None, **kw):
    """A pendant from a leaf / drop web: the bail loop at the stem (top), optionally a runner arc with its gates
    on one side (KOCANLı ships its runner: side +1). All wires go through one field: one solid."""
    S = w.meta.get("spine")
    extra2d = []
    if bail and S is not None:
        top = S[0]
        u = S[0] - S[3]
        extra2d.append(bail_loop(top, u))
    if runner_side and S is not None:
        extra2d += runner(w.region, runner_side, spine=S, **(runner_kw or {}))
    w2 = Web(list(w.wires) + extra2d, w.region, dict(w.meta), list(w.extras))
    return build(w2, surface, **kw)


def as_part(b: Built, name="organic_lattice"):
    """The engine/cad Part (role ornament; shape a manifold3d Manifold)."""
    from cad.ornaments import Part
    p = Part(name=name, role="ornament", shape=b.manifold)
    p.meta = dict(b.meta)
    return p


# --------------------------------------------------------------------------------------------------------------
# The same generator on a dome and on a ring shank panel (I6)
# --------------------------------------------------------------------------------------------------------------

def dome_lattice(r=2.76, cell=1.1, net_d=0.25, rim_d=0.5, irregularity=0.6, seed=3, core=True, **kw):
    """011's centre: a ball (radius r - net_d / 2, `core`) carrying a net of 0.25 wire over its upper half, a 0.5
    rim at the equator; core=False: an open lattice dome of radius r. The ball is one more primitive of the same
    field (a zero-length tube), so the net fuses onto it with the same fillet."""
    Rd = math.pi * r / 2
    a = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    O = np.c_[Rd * np.cos(a), Rd * np.sin(a)]
    w = web(O, (), cell, irregularity, seed=seed, net_d=net_d, rail_d=rim_d)
    w.meta.update({"outline": "dome", "r": r, "core": core})
    if core:   # 011 measured: ball R 2.63 under 0.25 wire (analysis/track_i)
        w.extras.append(Wire(np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1e-4]]), 2 * (r - net_d / 2), "core"))
    return build(w, hemisphere(r), **kw)


def panel_lattice(R=9.5, arc_deg=70.0, width=6.0, cell=1.6, net_d=0.3, rail_d=0.6, irregularity=0.6, seed=5, **kw):
    """A ring shank panel: an arc of `arc_deg` round a finger radius R (outside of the band), `width` along the
    finger, framed by its rails (CONVENTIONS C10: 0.6 rails, fine cross wires) and filled with the organic net."""
    L = R * math.radians(arc_deg)
    O = np.array([[-L / 2, -width / 2], [L / 2, -width / 2], [L / 2, width / 2], [-L / 2, width / 2]])
    O = resample(O, 0.2, closed=True)
    w = web(O, (), cell, irregularity, seed=seed, net_d=net_d, rail_d=rail_d)
    w.meta.update({"outline": "shank_panel", "R": R, "arc_deg": arc_deg, "width": width})
    return build(w, cylinder_panel(R), **kw)


# --------------------------------------------------------------------------------------------------------------
# From the design intent (cad.intent element "ornament.organic_lattice", built by cad.plan)
# --------------------------------------------------------------------------------------------------------------

LEAF_DEFAULT = {"length": 39.0, "width": 19.5, "bend": 2.5, "curl": 6.0, "cup_radius": 12.8}   # KOCANLı (A2)


def from_params(p: dict, faces: int | None = 600_000) -> Built:
    """Build an intent element's params: kind "leaf" | "teardrop" (a pendant: bail, optional runner), "dome"
    (radius r, centred on `centre`), "shank_panel" (R, arc_deg, width): one watertight solid."""
    kind = p.get("kind", "leaf")
    common = {k: p[k] for k in ("cell", "irregularity", "seed") if k in p}
    if kind == "dome":
        b = dome_lattice(r=p.get("r", 2.76), net_d=p.get("net_d", 0.25), rim_d=p.get("rail_d", 0.5),
                         core=p.get("core", True), faces=faces, **common)
    elif kind == "shank_panel":
        b = panel_lattice(R=p["R"], arc_deg=p.get("arc_deg", 70.0), width=p.get("width", 6.0),
                          net_d=p.get("net_d", 0.3), rail_d=p.get("rail_d", 0.6), faces=faces, **common)
    elif kind in ("leaf", "teardrop"):
        L, W = p.get("length", LEAF_DEFAULT["length"]), p.get("width", LEAF_DEFAULT["width"])
        if kind == "leaf":
            common.setdefault("cell", 2.4)
            common.setdefault("irregularity", 0.8)
        if kind == "leaf":
            w = leaf_web(L, W, p.get("bend", LEAF_DEFAULT["bend"]), p.get("curl", LEAF_DEFAULT["curl"]),
                         veins=p.get("veins", 5), midrib=p.get("midrib", True), net_d=p.get("net_d", GAUGE["net"]),
                         outline_d=p.get("rail_d", GAUGE["outline"]), **common)
        else:
            O, S = teardrop_outline(L, W)
            w = web(O, (), net_d=p.get("net_d", GAUGE["net"]), rail_d=p.get("rail_d", GAUGE["outline"]), **common)
            w.meta["spine"] = S
        lo, hi = w.region[:, 0].min(), w.region[:, 0].max()
        cup = p.get("cup_radius", LEAF_DEFAULT["cup_radius"] * W / LEAF_DEFAULT["width"])
        axis = float(np.interp(0.45, np.linspace(0, 1, len(w.meta["spine"])), w.meta["spine"][:, 0]))
        b = pendant(w, cupped(cup, axis, (lo, hi)) if cup else None, bail=p.get("bail", True),
                    runner_side=p.get("runner_side") if p.get("runner") else None, faces=faces)
    else:
        raise ValueError(f"organic lattice kind {kind!r}")
    if p.get("centre") is not None:   # a dome / panel placed in the piece's frame
        M = b.manifold.translate(list(map(float, p["centre"])))
        b = Built(_trimesh(M), M, b.meta)
    return b


def _trimesh(M):
    import trimesh
    o = M.to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
