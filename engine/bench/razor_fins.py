"""Razor fins: places where two faces of the built metal meet along one bare edge, so the metal there has no width at all.

A leaf whose blunt end comes out narrower than a reader's weld closes into such an edge, as high as the leaf stands. The
wall check (castability.thin_walls) cannot see it, having no thickness to measure, and the export's cleaning lays a peg
over it, which bench.stray_rods names only where the peg stands proud. Told, never refused: the cure is in the drawing.
"""
from __future__ import annotations

import numpy as np
import trimesh

import export

HIGH_MM = 0.1       # the order's figure: a shorter bare edge is a speck where surfaces cross, and polishing takes it off
TURN = 0.94         # cosine of 20 degrees: faces nearer one plane than this round an edge are a flat face, no fin
NEEDLE_MM = 2e-5    # a triangle lower than this has no side of its own; those of scrollband's fins were 5e-5 and up
TOLD = 5            # places named in the line; the count is of all


def _turning(metal: trimesh.Trimesh, bare: np.ndarray) -> np.ndarray:
    """Which bare edges have faces that turn there. Needle triangles lying in a flat face weld into such edges too."""
    from scipy.spatial import cKDTree
    faces = np.asarray(metal.faces)
    order = np.argsort(faces.ravel(), kind='stable')                        # the faces at each corner, by its number
    first = np.searchsorted(faces.ravel()[order], np.arange(len(metal.vertices) + 1))
    at = cKDTree(metal.vertices).query_ball_point(bare.reshape(-1, 3), 2 * export.WELD_MM)
    out = np.zeros(len(bare), bool)
    for i in range(len(bare)):
        a, b = (np.unique(np.concatenate([order[first[v]:first[v + 1]] for v in near]) // 3) for near in at[2 * i:2 * i + 2])
        here = np.intersect1d(a, b)
        corners = metal.vertices[faces[here]]
        sides = corners - np.roll(corners, 1, axis=1)
        normal = np.cross(sides[:, 1], sides[:, 2])
        twice = np.linalg.norm(normal, axis=1)
        whole = twice > NEEDLE_MM * np.linalg.norm(sides, axis=2).max(axis=1)
        n = normal[whole] / twice[whole, None]
        out[i] = len(n) > 2 and float((n @ n.T).min()) < TURN
    return out


def fins(metal: trimesh.Trimesh) -> list[dict]:
    """[{'mm': from end to end of the bare edge, 'at': its middle}] of the built metal, the longest first."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    bare = export.pinch_edges(metal)
    bare = bare[np.linalg.norm(np.diff(bare, axis=1)[:, 0], axis=1) > export.WELD_MM]
    bare = bare[_turning(metal, bare)]
    if not len(bare):
        return []
    _, end = np.unique(bare.reshape(-1, 3), axis=0, return_inverse=True)     # edges that share a corner are one edge
    pair = end.reshape(-1, 2)
    n = int(pair.max()) + 1
    label = connected_components(coo_matrix((np.ones(len(pair)), (pair[:, 0], pair[:, 1])), shape=(n, n)), directed=False)[1]
    found = []
    for c in np.unique(label):
        corners = bare[label[pair[:, 0]] == c].reshape(-1, 3)
        mm = float(np.linalg.norm(np.ptp(corners, axis=0)))
        if mm > HIGH_MM:
            found.append({'mm': mm, 'at': np.round((corners.min(0) + corners.max(0)) / 2, 2).tolist()})
    return sorted(found, key=lambda f: -f['mm'])


def remarks(castings) -> list[str]:
    """The line for the sheet. castings: (name, mesh) of each body cast on its own; the name '' for a piece cast whole."""
    found = sorted(((f, name) for name, mesh in castings for f in fins(mesh)), key=lambda f: -f[0]['mm'])
    if not found:
        return []
    places = ', '.join(f"{f['mm']:.2f} mm at {f['at']}" + (f' of {name}' if name else '') for f, name in found[:TOLD])
    more = f' and {len(found) - TOLD} more' if len(found) > TOLD else ''
    return [f'razor fins: {len(found)} bare edges with no metal behind them ({places}{more}): they print ragged or not at '
            'all; draw the end wider, or let the two parts sink into each other by 0.05 mm']
