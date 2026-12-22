"""Shading normals for the render of a tessellated CAD body (geometry untouched).

Blender's area- or angle-weighted vertex normals tilt where a long strip of a band meets the small triangles of its
edge round, and alternate where the strips' diagonals do: a polished band then mirrors the studio in a zigzag, and
every tessellation seam shows. Here the normal at a triangle's corner is the mean of the faces round that vertex
that belong to the same smooth surface, by two rules:

- weight sin(angle) / (|e1| |e2|) (N. Max, "Weights for computing vertex normals from facet normals", 1999): exact when
  the vertices lie on a sphere, and right for the strips of a cylinder, whose uneven steps area weights get wrong;
- a face much smaller than the largest one at that vertex does not vote: a flat or a cylinder keeps its own normal up
  to the seam with its edge round.

A bore pierced by the holes of its pave is cut into triangles of every size and direction, several degrees apart, and no
weighting of face normals is right there (2.8 deg off, a ragged highlight). The vertices do lie on the surface, so where
the voting faces turn by more than COARSE_DEG the normal comes from the quadric through the neighbouring vertices.
"""
from __future__ import annotations

import numpy as np

SMOOTH_DEG = 32.0  # faces that meet at more than this keep a sharp edge between them
MINOR_FACE = 0.08  # share of the largest face at a vertex under which a face has no say in that vertex's normal
COARSE_DEG = 1.0  # voting faces of one corner further apart than this: fit the surface instead of averaging them,
COARSE_MM2 = 0.005  # when one of them is larger than this (a 0.1 mm triangle, 16 px in the 4000 px hero)
CURVATURE_RIDGE = 1e-6  # keeps a fit with too few neighbours solvable, by the flattest quadric
PAIRS_PER_CHUNK = 4_000_000


def _face_data(V: np.ndarray, F: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(unit normals, areas, corner weights m x 3)."""
    P = V[F]
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    twice = np.linalg.norm(n, axis=1)
    side = np.maximum(np.stack([np.sum((P[:, (k + 1) % 3] - P[:, k]) ** 2, axis=1) for k in range(3)], 1), 1e-18)
    weight = twice[:, None] / (side * side[:, [2, 0, 1]])  # the two edges that leave corner k: k and k - 1
    return n / np.maximum(twice, 1e-18)[:, None], twice / 2, weight


def _quadric_normals(V, F, corner_vertex, normal, corner, face, first) -> np.ndarray:
    """The normals of the quadrics h = a u + b v + c u2/2 + d uv + e v2/2 over the tangent planes of `normal`, fitted to
    the vertices of the voting faces (`face`, those of corner i from first[i] on; `corner` = i for each)."""
    helper = np.where(np.abs(normal[:, :1]) < 0.7, [[1.0, 0, 0]], [[0, 1.0, 0]])
    t1 = np.cross(normal, helper)
    t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(normal, t1)
    ata, atb = np.zeros((len(normal), 5, 5)), np.zeros((len(normal), 5))
    offsets = [V[F[face, k]] - V[corner_vertex[corner]] for k in range(3)]  # one of the three is the vertex itself: 0
    scale = np.sqrt(np.add.reduceat(sum(np.sum(d * d, axis=1) for d in offsets), first))
    for d in offsets:
        d = d / scale[corner][:, None]
        u, v, h = (np.sum(d * axis[corner], axis=1) for axis in (t1, t2, normal))
        w = 1.0 / np.maximum(u * u + v * v, 1e-9) * (np.sum(d * d, axis=1) > 1e-18)
        row = np.stack([u, v, u * u / 2, u * v, v * v / 2], axis=1)
        ata += np.add.reduceat((row * w[:, None])[:, :, None] * row[:, None, :], first, axis=0)
        atb += np.add.reduceat(row * (w * h)[:, None], first, axis=0)
    ata[:, range(5), range(5)] += CURVATURE_RIDGE * np.trace(ata, axis1=1, axis2=2)[:, None]
    slope = np.linalg.solve(ata, atb[:, :, None])[:, :2, 0]
    n = normal - slope[:, :1] * t1 - slope[:, 1:] * t2
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def corner_normals(V: np.ndarray, F: np.ndarray, smooth_deg: float = SMOOTH_DEG) -> np.ndarray:
    """(3 m, 3) float32: one unit normal per triangle corner, in the order of F.ravel()."""
    V, F = np.asarray(V, float), np.asarray(F)
    normal, area, weight = _face_data(V, F)
    weight = weight.ravel()
    order = np.argsort(F.ravel(), kind="stable")  # corners grouped by vertex
    face = order // 3
    degree = np.bincount(F.ravel(), minlength=len(V))
    start = np.cumsum(degree) - degree
    group = np.repeat(np.arange(len(V)), degree)
    pairs = degree[group]  # each corner looks at every corner of its vertex
    out = np.empty((F.size, 3))
    cuts = np.searchsorted(np.cumsum(pairs), np.arange(PAIRS_PER_CHUNK, pairs.sum() + PAIRS_PER_CHUNK, PAIRS_PER_CHUNK))
    begin = 0
    for end in np.unique(np.minimum(cuts + 1, len(order))):
        mine = np.arange(begin, end)
        n = pairs[mine]
        me = np.repeat(mine, n)
        first = np.cumsum(n) - n
        other = start[group[me]] + np.arange(len(me)) - np.repeat(first, n)
        same = np.einsum("ij,ij->i", normal[face[me]], normal[face[other]]) > np.cos(np.radians(smooth_deg))
        a = np.where(same, area[face[other]], 0.0)
        biggest = np.maximum.reduceat(a, first)
        w = np.where(a >= MINOR_FACE * np.repeat(biggest, n), weight[order[other]], 0.0) * same
        s = np.add.reduceat(normal[face[other]] * w[:, None], first, axis=0)
        length = np.linalg.norm(s, axis=1)
        flat = length < 1e-12  # a degenerate corner keeps its face's normal
        s[flat], length[flat] = normal[face[mine[flat]]], 1.0
        s /= length[:, None]
        nearest = np.where(w > 0, np.einsum("ij,ij->i", s[me - begin], normal[face[other]]), 1.0)
        spread = np.minimum.reduceat(nearest, first)  # cos of the widest angle between a voting face and the mean
        coarse = (spread < np.cos(np.radians(COARSE_DEG))) & (biggest > COARSE_MM2)
        if coarse.any():
            pick = coarse[me - begin] & (w > 0)
            corner = np.cumsum(coarse)[me[pick] - begin] - 1
            fit = _quadric_normals(V, F, group[mine[coarse]], s[coarse], corner, face[other[pick]],
                                   np.searchsorted(corner, np.arange(coarse.sum())))
            inside = np.einsum("ij,ij->i", fit, s[coarse]) >= spread[coarse]  # a fit outside its own faces is noise
            s[np.nonzero(coarse)[0][inside]] = fit[inside]
        out[order[mine]] = s
        begin = end
    return out.astype(np.float32)
