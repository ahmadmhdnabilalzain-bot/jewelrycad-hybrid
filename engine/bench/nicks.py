"""Nicks: small deep pits in a finished surface, which a jeweller sees however little area they cover.

    from bench import nicks
    nicks.find(metal)          # [{'at': [x, y, z], 'depth_mm': .055, 'across_mm': .2}, ..], deepest first

A nick is found where faces turn sharply within a small spot of a plain face (one smooth surface all around, no
sharp edge near), and it lies under that surface. A wide shallow wave is bench.ripple's to judge. A nick that touches a designed edge, or the bottom of a
crease, is not seen here: without the sketch nothing tells it from the design.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

SHARP_DEG = 8.0          # faces turning more than this from each other: a designed round at these facets turns less
ACROSS_MM = 0.9          # a sharp spot whose box diagonal is no longer (a round one 0.6 mm wide) is a mark, not a form
DEEP_MM = 0.02           # shallower goes in normal polishing
GAP_EDGES = 2            # sharp places this many edges apart belong to one spot
JUDGED_MM = 0.45         # a place this near a sharp edge has no plain face around it to judge by
RING_MM = 0.25           # the surface around a spot that its depth is measured from
SECOND_LOOK_MM = 0.04    # the second look reads the faces round a named place at points this far apart


def find(metal: trimesh.Trimesh) -> list[dict]:
    pairs = metal.face_adjacency_edges[metal.face_adjacency_angles > np.radians(SHARP_DEG)]
    if not len(pairs):
        return []
    n = len(metal.vertices)
    marked = np.unique(pairs)
    sharp = np.zeros(n, bool)
    sharp[marked] = True
    edges = metal.edges_unique
    links = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), (n, n)).tocsr()
    links = links + links.T
    near = sharp.copy()
    for _ in range(GAP_EDGES):                                      # the arcs of one pit's rim are one spot
        near |= links @ near > 0
    both = edges[near[edges].all(1)]
    _, label = connected_components(coo_matrix((np.ones(len(both)), (both[:, 0], both[:, 1])), (n, n)), directed=False)
    order = marked[np.argsort(label[marked], kind='stable')]
    # plain arrays: trimesh hashes the whole mesh at every read of its own
    V, N = np.array(metal.vertices), np.array(metal.vertex_normals)
    tree = cKDTree(V)
    out = []
    for spot in np.split(order, np.flatnonzero(np.diff(label[order])) + 1):
        while True:
            at = V[spot]
            low, high = at.min(0), at.max(0)
            across = float(np.linalg.norm(high - low))
            if across > ACROSS_MM:
                break
            centre, radius = (low + high) / 2, across / 2
            outer = np.array(tree.query_ball_point(centre, radius + RING_MM), int)
            far = np.linalg.norm(V[outer] - centre, axis=1)
            inner, ring = np.union1d(spot, outer[far <= radius]), outer[far > radius + RING_MM / 3]   # a lone edge's ends round off `radius`
            more = np.setdiff1d(ring[sharp[ring]], spot)
            if len(more):                  # one pit's rim can come in arcs further apart than GAP_EDGES: take them in
                spot = np.r_[spot, more]
                continue
            if len(ring) < 6 or sharp[ring].any():      # nothing around to judge by, or design around it
                break
            up = N[ring].mean(0)
            depth = _under(V[inner], V[ring], up)
            if depth >= DEEP_MM:           # the ring's corners may lie all to one side of it: ask the faces too
                points, facing = _around(metal, centre, radius + RING_MM / 3, radius + RING_MM, up)
                depth = min(depth, _under(V[inner], points, facing)) if len(points) >= 6 else 0.0
            if depth >= DEEP_MM and not any(np.linalg.norm(centre - q['at']) < radius + q['across_mm'] / 2 for q in out):
                out.append({'at': centre.round(3).tolist(), 'depth_mm': round(depth, 3), 'across_mm': round(across, 3)})
            break
    return sorted(out, key=lambda q: -q['depth_mm'])


def _around(metal: trimesh.Trimesh, centre: np.ndarray, near: float, far: float,
            up: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(points, mean normal) on the faces that look `up`'s way, between `near` and `far` from `centre`: an even grid
    on each face, so a large face counts for what it covers and not for where its corners are."""
    T, N = np.asarray(metal.triangles), np.asarray(metal.face_normals)
    middle = T.mean(1)
    reach = np.linalg.norm(T - middle[:, None], axis=2).max(1)
    picked = np.flatnonzero((np.linalg.norm(middle - centre, axis=1) - reach <= far) & (N @ up > 0))
    points, normals = [np.zeros((0, 3))], [np.zeros((0, 3))]
    for k in picked:
        n = int(np.ceil(np.linalg.norm(T[k] - np.roll(T[k], 1, 0), axis=1).max() / SECOND_LOOK_MM))
        i, j = np.divmod(np.arange((n + 1) ** 2), n + 1)
        inside = i + j <= n
        share = np.stack([i[inside], j[inside], n - i[inside] - j[inside]], 1) / max(n, 1)
        p = share @ T[k]
        away = np.linalg.norm(p - centre, axis=1)
        p = p[(away > near) & (away <= far)]
        points.append(p)
        normals.append(np.repeat(N[k][None], len(p), 0))
    normals = np.concatenate(normals)
    return np.concatenate(points), normals.mean(0) if len(normals) else np.asarray(up)


def unjudged(metal: trimesh.Trimesh) -> str:
    """Where `find` cannot see a nick, for the spec sheet: the sides of the piece and how much of each lies within
    JUDGED_MM of a sharp edge; '' where next to nothing does. Top is +Z, left -X, front -Y."""
    V = np.array(metal.vertices)
    marked = np.unique(metal.face_adjacency_edges[metal.face_adjacency_angles > np.radians(SHARP_DEG)])
    if not len(marked):
        return ''
    middles = np.array(metal.triangles_center)
    near = np.isfinite(cKDTree(V[marked]).query(middles, distance_upper_bound=JUDGED_MM, workers=-1)[0])
    area = np.array(metal.area_faces)
    out = (middles - metal.bounds.mean(0)) / np.maximum(np.ptp(metal.bounds, 0), 1e-9)
    axis = np.abs(out).argmax(1)
    side = 2 * axis + (out[np.arange(len(out)), axis] > 0)
    said = []
    for k, name in enumerate(('left', 'right', 'front', 'back', 'bottom', 'top')):
        all_of = area[side == k].sum()
        share = area[(side == k) & near].sum() / all_of if all_of else 0.0
        if share >= 0.05:
            said.append(f'{name} ({share:.0%})')
    return ', '.join(said)


def _under(spot: np.ndarray, ring: np.ndarray, up: np.ndarray) -> float:
    """How far the spot goes under the smooth surface (a quadric) through the ring around it; 0 where the ring is not
    one smooth face, or dips half as far itself (the hollow between two ridges of a texture)."""
    up = up / max(np.linalg.norm(up), 1e-12)
    side = np.linalg.svd(np.eye(3) - np.outer(up, up))[0][:, :2]
    centre = ring.mean(0)

    def terms(p):
        u, v = ((p - centre) @ side).T
        return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 1), (p - centre) @ up

    a, h = terms(ring)
    size = np.abs((ring - centre) @ side).max()
    spread = np.linalg.svd(a / [1, size, size, size ** 2, size ** 2, size ** 2], compute_uv=False)
    if spread[-1] < 1e-2 * spread[0]:          # the ring is one circle (round a bead's shank): it tells no curvature,
        flat = terms                            # and a quadric through it falls away under the bead's top

        def terms(p):
            a, h = flat(p)
            return a[:, :3], h
        a, h = terms(ring)
    fit = np.linalg.lstsq(a, h, rcond=None)[0]
    off = a @ fit - h
    if np.sqrt(np.mean(off ** 2)) > DEEP_MM / 2:
        return 0.0
    a, h = terms(spot)
    depth = float(max((a @ fit - h).max(), 0.0))
    return depth if depth >= 2 * off.max() else 0.0
