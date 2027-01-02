"""Faceted gem solids for the renders, built the way a cutter builds them: by planes.

A brilliant is the intersection of half-spaces (table, bezels, stars, upper halves, girdle, lower halves, pavilion
mains), so every facet is exactly flat and no two facets are folded or merged. The outline is the one the seats are
cut to (`seats.stone_outline`), the heights are `export.CUTS`.

Seat rule: a seat cutter's pavilion is the straight cone from the girdle outline to the culet (`cad.heads.gem_solid`).
A main facet that touches that cone along its middle stands outside it along its two edges, so the pavilion is fitted
(`_fit_pavilion`): raised by up to MAX_GIRDLE_LIFT of the girdle, and for a long fancy cut given a slightly shallower
culet, until no render stone reaches into the metal.

Every solid: girdle centre at the origin, table up (+Z), length along X. Built for width 1, then scaled.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import HalfspaceIntersection, cKDTree

import export
import seats
from export import CUTS, Stone, cabochon_mesh

BRILLIANTS = ("round", "oval", "pear", "marquise", "cushion", "wedge", "princess", "radiant", "heart")
CALIBRATED_FANCY = ("hexagon", "kite", "trapezoid", "halfmoon")  # step cuts on export's own outline
KNOWN_CUTS = (*seats.FANCY_SHAPES, "baguette", "triangle", "cabochon", *CALIBRATED_FANCY)
N_MAINS = 8  # bezels on the crown and mains on the pavilion, aligned
STAR_LENGTH = 0.55  # star facet: share of the way from the table edge to the girdle (GIA Excellent 0.45-0.65)
LOWER_HALF_LENGTH = 0.77  # lower girdle facet: share of the way from the girdle to the culet (GIA Excellent 0.70-0.85)
CHEVRON_CUTS = ("princess", "radiant")
# their three nested V's: (where a V leaves the corner's edge, where its tip crosses the side's middle line), as shares
# of the outline
CHEVRONS = ((0.72, 0.50), (0.42, 0.22))
CHEVRON_BOW = 0.10  # how much a corner's edge bows out from the straight line to the culet, share of the depth
CORNER_LIFT = 0.35  # share of the girdle the first V rises towards the corners
OUTLINE_POINTS = 96
MAX_GIRDLE_LIFT = 0.35  # share of the girdle the pavilion may take when it is raised into the seat cone
# a step cut's pavilion: (outline scale at the lower edge, slope as a share of the seat cone's). The first step lies on
# the cone and the next two are flatter, so all three stay inside it
PAVILION_STEPS = ((0.62, 1.0), (0.30, 0.90), (0.0, 0.80))
CROWN_STEPS = ((0.5, 1.12), (1.0, 0.88))  # (share of the way from girdle to table, slope against the mean crown slope)
_MERGE = 2e-6  # corners closer than this (width 1) are one corner


def proportions(shape: str) -> tuple[float, float, float, float]:
    """(table, crown, girdle, pavilion) per unit of width. A heart is cut as a pear, as the seats have it
    (`seats.PAVILION_REL`), and a triangle as a round, as the placement solid has it (`export.gem_mesh`)."""
    return CUTS[{"heart": "pear", "triangle": "round"}.get(shape, shape)]


def outline(shape: str, L: float, W: float) -> np.ndarray:
    """The girdle outline the seat is cut to, counter-clockwise."""
    if shape in seats.FANCY_SHAPES:
        return seats.stone_outline(shape, L, W, OUTLINE_POINTS)
    if shape in CALIBRATED_FANCY:
        return export._outline(shape, L, W, OUTLINE_POINTS)
    a, b = L / 2, W / 2
    if shape == "triangle":
        return np.array([(a, 0.0), (-a, b), (-a, -b)])
    return np.array([(a, -b), (a, b), (-a, b), (-a, -b)])  # baguette


# ---------------------------------------------------------------------------------------------------------
# Half-spaces to a solid
# ---------------------------------------------------------------------------------------------------------

def _plane(p, q, r, inside) -> np.ndarray:
    """(n, d) with n·x + d <= 0 on the side of `inside`, through three points."""
    n = np.cross(np.subtract(q, p), np.subtract(r, p))
    n = n / np.linalg.norm(n)
    d = -float(n @ p)
    return np.r_[n, d] if n @ inside + d < 0 else np.r_[-n, -d]


def _merge(points: np.ndarray) -> np.ndarray:
    pairs = cKDTree(points).query_pairs(_MERGE, output_type="ndarray")
    n = len(points)
    _, label = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (n, n)), False)
    return np.array([points[label == k].mean(0) for k in range(label.max() + 1)])


def _solid(planes, inside) -> trimesh.Trimesh:
    """The convex solid of the half-spaces; each facet is a fan over its own corners."""
    planes = np.asarray(planes, float)
    V = HalfspaceIntersection(planes, np.asarray(inside, float)).intersections
    V = _merge(V[np.isfinite(V).all(1)])
    F, seen = [], set()
    for a in planes:
        on = np.flatnonzero(np.abs(V @ a[:3] + a[3]) < 4 * _MERGE)
        if len(on) < 3 or frozenset(on) in seen:
            continue
        seen.add(frozenset(on))
        n = a[:3]
        u = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
        q = V[on] - V[on].mean(0)
        order = on[np.argsort(np.arctan2(q @ np.cross(n, u), q @ u))]
        F += [(order[0], order[i], order[i + 1]) for i in range(1, len(order) - 1)]
    return trimesh.Trimesh(V, np.array(F), process=False)


# ---------------------------------------------------------------------------------------------------------
# Brilliants
# ---------------------------------------------------------------------------------------------------------

def _main_points(o: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where the mains and the girdle facets meet the outline: N_MAINS main points (the four axis points of the
    outline among them), their tangents, and the points half-way (by arc length) between neighbours."""
    closed = np.r_[o, o[:1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    at = lambda t: np.c_[np.interp(t % s[-1], s, closed[:, 0]), np.interp(t % s[-1], s, closed[:, 1])]
    axis = [s[int(np.argmax(o @ d))] for d in ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))]
    t = []
    for k in range(4):
        a, b = axis[k], axis[(k + 1) % 4]
        t += [a, a + ((b - a) % s[-1]) / 2]
    t = np.array(t)
    gap = (np.roll(t, -1) - t) % s[-1]
    e = 1e-3 * s[-1]
    tangent = at(t + e) - at(t - e)
    return at(t), tangent / np.linalg.norm(tangent, axis=1, keepdims=True), at(t + gap / 2)


def _ridge_point(p: np.ndarray, q: np.ndarray, towards: np.ndarray, share: float) -> np.ndarray:
    """The point on the edge between planes p and q that lies, seen from above, `share` of the way from the outline
    point `towards` to the axis, along the edge."""
    direction = np.cross(p[:3], q[:3])
    base = np.linalg.lstsq(np.array([p[:3], q[:3]]), -np.array([p[3], q[3]]), rcond=None)[0]
    want = (1 - share) * np.linalg.norm(towards)
    u = towards / np.linalg.norm(towards)
    return base + direction * (want - base[:2] @ u) / (direction[:2] @ u)


def _tier(M, tangent, G, z_edge: float, top, share: float, inside) -> tuple[list, list, list]:
    """One side of a brilliant from the outline inwards: the main (or bezel) planes, one per main point, through `top`;
    a pair of half facets per girdle point G; and the points where each pair meets the edge between two mains. M is a
    closed ring when it has as many points as G, else an open run (half a heart)."""
    n = len(M)
    P, Q = np.c_[M, np.full(n, z_edge)], np.c_[G, np.full(len(G), z_edge)]
    mains = [_plane(P[k], P[k] + np.r_[tangent[k], 0.0], top[k], inside) for k in range(n)]
    halves, meets = [], []
    for k in range(len(G)):
        j = (k + 1) % n
        meet = _ridge_point(mains[k], mains[j], G[k], share)
        halves += [_plane(P[k], Q[k], meet, inside), _plane(Q[k], P[j], meet, inside)]
        meets.append(meet)
    return mains, halves, meets


def _crown(M, tangent, G, shape: str, inside) -> list:
    table, crown, girdle, _ = proportions(shape)
    zt = girdle / 2 + crown
    corners = np.c_[M * table, np.full(len(M), zt)]
    share = (1 - table) * (1 - STAR_LENGTH)  # from the girdle, as _ridge_point measures it
    bezels, upper, meets = _tier(M, tangent, G, girdle / 2, corners, share, inside)
    stars = [_plane(corners[k], corners[(k + 1) % len(M)], meet, inside) for k, meet in enumerate(meets)]
    return [np.array([0, 0, 1.0, -zt]), *bezels, *stars, *upper]


def _brilliant_pavilion(M, tangent, G, z_edge: float, culet_z: float, inside) -> list:
    mains, lower, _ = _tier(M, tangent, G, z_edge, np.tile([0.0, 0.0, culet_z], (len(M), 1)), LOWER_HALF_LENGTH, inside)
    return [*lower, *mains]


def _chevron_pavilion(o: np.ndarray, z_edge: float, lift: float, culet_z: float, inside) -> list:
    """The pavilion of a princess or a radiant: on each side, three pairs of facets nested as V's that point to the
    culet. Every pair is cut through two points of the corner's edge and one of the side's middle line (CHEVRONS)."""
    depth = z_edge - culet_z
    drop = lambda r: depth * (1 - r) * (1 + CHEVRON_BOW * r)  # the corner's edge bows out from its chord
    planes = []
    for a, b in zip(o, np.roll(o, -1, 0)):
        if np.linalg.norm(b - a) < 0.5:  # the cut corner: one narrow facet
            low = np.r_[(a + b) / 2 * CHEVRONS[-1][0], z_edge + lift - drop(CHEVRONS[-1][0])]
            planes.append(_plane(np.r_[a, z_edge + lift], np.r_[b, z_edge + lift], low, inside))
            continue
        middle = (a + b) / 2
        for corner in (a, b):
            edge = [np.r_[corner * r, z_edge + (lift if r == 1 else 0) - drop(r)]
                    for r in (1.0, *(c for c, _ in CHEVRONS), 0.0)]
            tip = np.r_[middle, z_edge]
            for i, meet in enumerate((*(m for _, m in CHEVRONS), 0.0)):
                planes.append(_plane(edge[i], edge[i + 1], tip, inside))
                n, d = planes[-1][:3], planes[-1][3]
                tip = np.r_[middle * meet, -(n[:2] @ (middle * meet) + d) / n[2]]
    return planes


def _girdle(o: np.ndarray, inside) -> list:
    return [_plane(np.r_[a, 0], np.r_[b, 0], np.r_[a, 1], inside) for a, b in zip(o, np.roll(o, -1, 0))]


def cone_excess(V: np.ndarray, o: np.ndarray, girdle: float, pav: float) -> float:
    """How far (in height, same units as V) the pavilion's fullest corner lies below the straight cone from the outline
    `o` at the girdle's lower edge to the culet; <= 0 when the pavilion is inside the seat."""
    low = V[V[:, 2] < -1e-9]
    a, b = o, np.roll(o, -1, 0)
    det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    # low = u·a + v·b for the edge whose sector holds the point (u, v >= 0); u + v is its share of the outline
    u = (low[:, :1] * b[:, 1] - low[:, 1:2] * b[:, 0]) / det
    v = (a[:, 0] * low[:, 1:2] - a[:, 1] * low[:, :1]) / det
    scale = (u + v)[np.arange(len(low)), np.minimum(u, v).argmax(1)]
    return float((-girdle / 2 - pav * (1 - scale) - low[:, 2]).max())


def _fit_pavilion(build, o: np.ndarray, shape: str) -> trimesh.Trimesh:
    """`build(lift, depth)` with its pavilion inside the seat cone: raised first, then made shallower."""
    _, _, girdle, pav = proportions(shape)
    lift, depth = 0.0, 1.0
    for _ in range(60):
        m = build(lift, depth)
        over = cone_excess(np.asarray(m.vertices), o, girdle, pav)
        if over <= 1e-7:
            return m
        room = MAX_GIRDLE_LIFT * girdle - lift
        lift += min(over, room)
        depth -= max(0.0, over - room) / pav
    raise RuntimeError(f"{shape}: the pavilion does not fit the seat cone, {over:.5f} x width outside it")


def _convex_brilliant(o: np.ndarray, shape: str, lift: float, depth: float) -> trimesh.Trimesh:
    _, _, girdle, pav = proportions(shape)
    centre = np.zeros(3)
    M, tangent, G = _main_points(o)
    edge, culet_z = -girdle / 2 + lift, -girdle / 2 + lift - depth * pav
    if shape in CHEVRON_CUTS:
        pavilion = _chevron_pavilion(o, -girdle / 2, CORNER_LIFT * girdle, -girdle / 2 - (depth - lift / pav) * pav, centre)
    else:
        pavilion = _brilliant_pavilion(M, tangent, G, edge, culet_z, centre)
    return _solid([*_crown(M, tangent, G, shape, centre), *_girdle(o, centre), *pavilion], centre)


def _half_heart(o: np.ndarray) -> np.ndarray:
    """The +y lobe of a heart outline as a convex run from the middle line (cleft) to the middle line (point). Where
    the outline bends inwards the lobe runs on straight, inside the curve."""
    start = int(np.argmax(o[:, 1]))
    turn = lambda p, q, r: (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])

    def run(step: int) -> list:
        pts = [o[start], o[(start + step) % len(o)]]
        while True:
            q = o[(start + step * len(pts)) % len(o)]
            if step * turn(pts[-2], pts[-1], q) <= 0 or q[1] <= 0:
                p, q = pts[-2], pts[-1]
                return pts[1:] + [np.array([q[0] - q[1] * (q[0] - p[0]) / (q[1] - p[1]), 0.0])]
            pts.append(q)

    return np.array([*run(-1)[::-1], o[start], *run(1)])  # counter-clockwise: point, lobe, cleft


def _heart(o: np.ndarray, lift: float, depth: float) -> trimesh.Trimesh:
    """Half a heart cut like a brilliant (a bezel and a main at its point, its widest, its cleft and between),
    then its mirror image, welded along the middle."""
    _, _, girdle, pav = proportions("heart")
    lobe = _half_heart(o)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lobe, axis=0), axis=1))]
    at = lambda t: np.c_[np.interp(t, s, lobe[:, 0]), np.interp(t, s, lobe[:, 1])]
    widest, k = s[np.argmax(lobe[:, 1])], N_MAINS // 4
    t = np.r_[np.linspace(0, widest, k + 1), np.linspace(widest, s[-1], k + 1)[1:]]
    e = 1e-3 * s[-1]
    tangent = at(np.minimum(t + e, s[-1])) - at(np.maximum(t - e, 0))
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    M, G = at(t), at((t[1:] + t[:-1]) / 2)
    inside = np.array([0.0, 0.1, 0.0])
    edge = -girdle / 2 + lift
    side = [_plane(np.r_[p, 0], np.r_[q, 0], np.r_[p, 1], inside) for p, q in zip(lobe[:-1], lobe[1:])]
    middle = np.array([0, -1.0, 0, 0])
    half = _solid([*_crown(M, tangent, G, "heart", inside), *side, middle,
                   *_brilliant_pavilion(M, tangent, G, edge, edge - depth * pav, inside)], inside)
    V, F = np.asarray(half.vertices), np.asarray(half.faces)
    F = F[~(np.abs(V[F][:, :, 1]) < 4 * _MERGE).all(1)]
    whole = trimesh.Trimesh(np.vstack([V, V * [1, -1, 1]]), np.vstack([F, F[:, ::-1] + len(V)]), process=False)
    whole.merge_vertices(digits_vertex=5)
    return whole


@lru_cache(maxsize=64)
def _unit_brilliant(shape: str, ratio: float) -> trimesh.Trimesh:
    o = outline(shape, ratio, 1.0)
    if shape == "heart":
        return _fit_pavilion(lambda lift, depth: _heart(o, lift, depth), o, shape)
    return _fit_pavilion(lambda lift, depth: _convex_brilliant(o, shape, lift, depth), o, shape)


def brilliant_mesh(shape: str, L: float, W: float) -> trimesh.Trimesh:
    """A brilliant of L x W mm, closed, one flat fan per facet."""
    return _unit_brilliant(shape, round(L / W, 4)).copy().apply_scale([L / round(L / W, 4), W, W])


# ---------------------------------------------------------------------------------------------------------
# Step cuts
# ---------------------------------------------------------------------------------------------------------

def step_mesh(shape: str, L: float, W: float) -> trimesh.Trimesh:
    """Emerald, asscher, baguette, lozenge, triangle: parallel steps on the outline's own corners."""
    table, crown, girdle, pav = (k * W for k in proportions(shape))
    o = outline(shape, L, W)
    table /= W
    rings, z, s = [(1.0, girdle / 2)], girdle / 2, 1.0
    slope_total = sum((b - a) * k for (a, _), (b, k) in zip(((0.0, 0.0), *CROWN_STEPS), CROWN_STEPS))
    done = 0.0
    for share, slope in CROWN_STEPS:
        z += crown * (share - done) * slope / slope_total
        done = share
        rings.insert(0, (1 - (1 - table) * share, z))
    z, s = -girdle / 2, 1.0
    rings.append((1.0, z))
    for scale, slope in PAVILION_STEPS:
        z -= pav * (s - scale) * slope
        s = scale
        if scale > 0:
            rings.append((scale, z))
    n = len(o)
    V = np.vstack([np.c_[o * k, np.full(n, h)] for k, h in rings] + [[(0, 0, rings[0][1])], [(0, 0, z)]])
    top, bottom, i = len(rings) * n, len(rings) * n + 1, np.arange(n)
    j = (i + 1) % n
    F = [np.c_[np.full(n, top), i, j]]
    for r in range(len(rings) - 1):
        a, b = r * n + i, r * n + j
        F += [np.c_[a, a + n, b], np.c_[b, a + n, b + n]]
    last = (len(rings) - 1) * n
    F.append(np.c_[np.full(n, bottom), last + j, last + i])
    return trimesh.Trimesh(V, np.vstack(F), process=False)


def cut_mesh(shape: str, L: float, W: float | None = None) -> trimesh.Trimesh:
    """The faceted solid of one stone (Stone.dims) in its own frame. An unknown cut is an error, never a round."""
    W = L if W is None else W
    if shape not in KNOWN_CUTS:
        raise ValueError(f"no render cut for a {shape!r} stone; known: {KNOWN_CUTS}")
    if shape == "cabochon":
        return cabochon_mesh(Stone("cabochon", (L, W), (0.0, 0.0, 0.0)))
    return brilliant_mesh(shape, L, W) if shape in BRILLIANTS else step_mesh(shape, L, W)
