"""Fillets where two built parts meet: the soft inside corner a goldsmith leaves between a claw leg and the band, a strut
and its rail, a shoulder and the head (a raw intersection tears in casting and cannot be polished).

`fillet(a, b, k)` gives only the extra metal of each joint: round the place where the parts cross, both are read as
signed distances on a fine grid and joined with a smooth minimum of width k; the level taken lies FILLET_INSET_MM inside
the parts, so away from the joint nothing of it shows and the parts keep their exact surfaces. Units mm.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

import seats
from cad import contour as K

GRID_MM = 0.06            # the distance grid: about six cells across a 0.4 fillet
FILLET_INSET_MM = 0.012   # how far inside the parts the joint's solid lies where it adds nothing
LEAST_JOINT_MM3 = 1e-3    # parts that only touch have no joint to fill
MOST_CELLS = 6_000_000    # one joint's grid; a longer joint is read in tiles


def fillet(a: m3d.Manifold, b: m3d.Manifold, k: float, smooth: bool = False) -> m3d.Manifold:
    """The fillet metal of every place where a and b cross (radius about 0.85 k at a square corner); empty where they
    do not."""
    cross = a ^ b
    if cross.is_empty():
        return m3d.Manifold()
    sa, sb = _surface(a), _surface(b)
    out = []
    for piece in cross.decompose():
        if piece.volume() < LEAST_JOINT_MM3:
            continue
        box = np.asarray(piece.bounding_box(), float).reshape(2, 3)
        out += [_joint(sa, sb, lo, hi, k, smooth) for lo, hi in _tiles(box[0] - 2.5 * k, box[1] + 2.5 * k)]
    return K.union(out)


def _tiles(lo: np.ndarray, hi: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """The box, cut across its longest side until each piece fits the grid's budget (pieces share their faces)."""
    if np.prod((hi - lo) / GRID_MM + 3) <= MOST_CELLS:
        return [(lo, hi)]
    i = int(np.argmax(hi - lo))
    mid = (lo[i] + hi[i]) / 2
    left, right = hi.copy(), lo.copy()
    left[i], right[i] = mid + GRID_MM, mid - GRID_MM
    return _tiles(lo, left) + _tiles(right, hi)


def _surface(m: m3d.Manifold) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(m)


def _distance(tm: trimesh.Trimesh, grid: np.ndarray, lo: np.ndarray, hi: np.ndarray, reach: float) -> np.ndarray:
    """Signed distance (negative inside) of the grid points to the surface, exact to a sampling step near it."""
    tri = tm.triangles
    near = np.all((tri.max(1) >= lo - reach) & (tri.min(1) <= hi + reach), axis=1)
    if not near.any():
        return np.full(len(grid), np.inf)
    part = trimesh.Trimesh(tri[near].reshape(-1, 3), np.arange(3 * int(near.sum())).reshape(-1, 3), process=False)
    n = int(np.clip(part.area / GRID_MM ** 2, 2000, 400_000))
    pts, face = trimesh.sample.sample_surface(part, n, seed=0)
    nrm = part.face_normals[face]
    dist, idx = cKDTree(pts).query(grid, k=4)
    away = np.einsum("ijk,ijk->ij", grid[:, None] - pts[idx], nrm[idx])  # height over each nearest sample's plane
    side = np.where(away.sum(1) >= 0, 1.0, -1.0)
    flat = np.abs(away[:, 0])
    return side * np.where(dist[:, 0] < 3 * GRID_MM, flat, dist[:, 0])


def _joint(a: trimesh.Trimesh, b: trimesh.Trimesh, lo: np.ndarray, hi: np.ndarray, k: float,
           smooth: bool = False) -> m3d.Manifold:
    cell = GRID_MM / 2 if smooth else GRID_MM
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    axes = [lo[i] + cell * np.arange(n[i]) for i in range(3)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    da, db = (_distance(s, grid, lo, hi, k) for s in (a, b))
    h = np.maximum(k - np.abs(da - db), 0.0) / k
    field = (np.minimum(da, db) - h * h * k / 4 + FILLET_INSET_MM).reshape(n)
    field = np.pad(field, 1, constant_values=GRID_MM)  # closed at the box's sides
    if not (field < 0).any():
        return m3d.Manifold()
    v, f, _, _ = marching_cubes(field, 0.0, spacing=(cell,) * 3)
    if smooth:  # the grid's steps and the sampled distances' jitter show as pits where the fillet is in view
        v = trimesh.smoothing.filter_taubin(trimesh.Trimesh(v, f, process=False), iterations=20).vertices
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v + lo - cell, np.float32),
                                tri_verts=np.asarray(f, np.uint32)))
    if man.volume() < 0:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v + lo - cell, np.float32),
                                    tri_verts=np.asarray(f[:, ::-1], np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"a joint's fillet is not a closed solid ({man.status()})")
    return man
