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
RING_MM = 0.25           # the surface around a spot that its depth is measured from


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
        at = V[spot]
        low, high = at.min(0), at.max(0)
        across = float(np.linalg.norm(high - low))
        if across > ACROSS_MM:
            continue
        centre, radius = (low + high) / 2, across / 2
        outer = np.array(tree.query_ball_point(centre, radius + RING_MM), int)
        far = np.linalg.norm(V[outer] - centre, axis=1)
        inner, ring = outer[far <= radius], outer[far > radius + RING_MM / 3]
        if sharp[ring].any():                                       # not a mark in a plain face: design is around it
            continue
        up = N[ring].mean(0)
        depth = _under(V[inner], V[ring], up)
        if depth >= DEEP_MM and not any(np.linalg.norm(centre - q['at']) < radius + q['across_mm'] / 2 for q in out):
            out.append({'at': centre.round(3).tolist(), 'depth_mm': round(depth, 3), 'across_mm': round(across, 3)})
    return sorted(out, key=lambda q: -q['depth_mm'])


def _under(spot: np.ndarray, ring: np.ndarray, up: np.ndarray) -> float:
    """How far the spot goes under the smooth surface (a quadric) through the ring around it."""
    if len(ring) < 6:
        return 0.0
    up = up / max(np.linalg.norm(up), 1e-12)
    side = np.linalg.svd(np.eye(3) - np.outer(up, up))[0][:, :2]
    centre = ring.mean(0)

    def terms(p):
        u, v = ((p - centre) @ side).T
        return np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], 1), (p - centre) @ up

    a, h = terms(ring)
    fit = np.linalg.lstsq(a, h, rcond=None)[0]
    if np.sqrt(np.mean((a @ fit - h) ** 2)) > DEEP_MM / 2:          # what is around is not one smooth face
        return 0.0
    a, h = terms(spot)
    return float(max((a @ fit - h).max(), 0.0))
