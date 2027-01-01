"""The first wall a ray meets, on dense meshes (0.2 to 2 million faces), in microseconds a ray.

trimesh's ray query without embree looks at every face near the whole ray: 3,000 rays through a 1.2 million face piece took
six minutes. manifold3d keeps its own tree, but a ray costs what the box round it covers. So each ray goes out in short steps,
and only those that met nothing go further.
"""
from __future__ import annotations

import weakref

import manifold3d
import numba as nb
import numpy as np
import trimesh

STEPS_MM = (0.5, 2.0, 8.0)      # then to the far side of the piece
PER_CELL = 4                    # points to a cell of the grid that parallel rays are sorted into
MAX_CELLS = 2000                # along one side of that grid
KEEP = 2                        # solids kept for the next call: one of 4.5 million faces takes 2.4 s to build and up to 1 GB
_kept: list[tuple] = []         # (weak reference to the mesh, hash of its points and faces, its solid), the newest last


def _solid(mesh: trimesh.Trimesh) -> manifold3d.Manifold | None:
    """The mesh's solid, kept while the mesh lives and is unchanged, for the last KEEP meshes: bench.stray_rods asks ten times for
    every peg, and built it 4,000 times over for one ring (3 hours)."""
    state = hash(mesh.vertices), hash(mesh.faces)
    for of, was, solid in _kept:
        if of() is mesh and was == state:
            return solid
    solid = _built(mesh)
    _kept[:] = [k for k in _kept if k[0]() not in (None, mesh)][1 - KEEP:] + [(weakref.ref(mesh, _drop), state, solid)]
    return solid


def _drop(gone: weakref.ref) -> None:
    _kept[:] = [k for k in _kept if k[0] is not gone]


def _built(mesh: trimesh.Trimesh) -> manifold3d.Manifold | None:
    solid = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    return solid if solid.status() == manifold3d.Error.NoError and not solid.is_empty() else None


def first_hit(mesh: trimesh.Trimesh, origins, directions, chunk: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """(mm to the first wall, the normal of that wall) for each ray; inf and 0 where there is none. directions: unit vectors.
    A mesh that is no closed solid goes the slow way, `chunk` rays at a time (its memory grows with rays x faces)."""
    origins, directions = np.asarray(origins, float), np.asarray(directions, float)
    far, normal = np.full(len(origins), np.inf), np.zeros((len(origins), 3))
    solid = _solid(mesh)
    if solid is None:
        for i in range(0, len(origins), chunk):
            at, ray, face = mesh.ray.intersects_location(origins[i:i + chunk], directions[i:i + chunk], multiple_hits=False)
            far[i + ray] = np.linalg.norm(at - origins[i + ray], axis=1)
            normal[i + ray] = mesh.face_normals[face]
        return far, normal
    to_middle = np.linalg.norm(origins - mesh.bounds.mean(0), axis=1).max(initial=0)
    todo, start = np.arange(len(origins)), 0.0
    for end in (*STEPS_MM, float(to_middle + np.linalg.norm(mesh.extents))):
        if end <= start:
            continue
        a, b = origins[todo] + start * directions[todo], origins[todo] + end * directions[todo]
        hits = [solid.ray_cast(tuple(p), tuple(q)) for p, q in zip(a, b)]
        met = np.array([len(h) > 0 for h in hits], bool)
        far[todo[met]] = [start + h[0].distance * (end - start) for h in hits if h]
        normal[todo[met]] = np.array([h[0].normal for h in hits if h]).reshape(-1, 3)
        todo, start = todo[~met], end
    return far, normal


@nb.njit(cache=False)
def _cover(tri, uv, w, start, order, lo, cell, nx, ny, above, below):
    """For every point, whether a triangle crosses its line above and below it. tri: corners as (u, v, w)."""
    for t in range(len(tri)):
        (au, av, aw), (bu, bv, bw), (cu, cv, cw) = tri[t]
        area = (bu - au) * (cv - av) - (cu - au) * (bv - av)
        if area == 0.0:                                   # seen edge-on: its neighbours cover the line
            continue
        i0, i1 = int((min(au, bu, cu) - lo[0]) / cell), int((max(au, bu, cu) - lo[0]) / cell)
        j0, j1 = int((min(av, bv, cv) - lo[1]) / cell), int((max(av, bv, cv) - lo[1]) / cell)
        for i in range(max(i0, 0), min(i1, nx - 1) + 1):
            for j in range(max(j0, 0), min(j1, ny - 1) + 1):
                for k in range(start[i * ny + j], start[i * ny + j + 1]):
                    p = order[k]
                    if above[p] and below[p]:
                        continue
                    u, v = uv[p]
                    a = ((bu - u) * (cv - v) - (cu - u) * (bv - v)) / area
                    b = ((cu - u) * (av - v) - (au - u) * (cv - v)) / area
                    if a < 0 or b < 0 or a + b > 1:
                        continue
                    z = a * aw + b * bw + (1 - a - b) * cw
                    if z > w[p]:
                        above[p] = True
                    elif z < w[p]:
                        below[p] = True


def metal_along(mesh: trimesh.Trimesh, points, axis) -> tuple[np.ndarray, np.ndarray]:
    """Per point, whether the surface is met along +axis and along -axis, however far. The rays are all parallel, so the
    triangles are laid on a grid across the axis once: a second where one ray at a time took 40 minutes (CB04, 340,000
    points on 1.2 million faces)."""
    points, axis = np.asarray(points, float), np.asarray(axis, float) / np.linalg.norm(axis)
    above, below = np.zeros(len(points), bool), np.zeros(len(points), bool)
    if not len(points):
        return above, below
    u = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
    frame = np.stack([u / np.linalg.norm(u), np.cross(axis, u / np.linalg.norm(u)), axis], 1)
    q, tri = points @ frame, np.ascontiguousarray(mesh.triangles @ frame)
    lo, size = q[:, :2].min(0), np.ptp(q[:, :2], axis=0)
    cell = max(float(np.sqrt(max(size[0] * size[1], 1e-9) * PER_CELL / len(q))), float(size.max()) / MAX_CELLS, 1e-6)
    nx, ny = (int(s / cell) + 1 for s in size)
    at = np.minimum(((q[:, 0] - lo[0]) / cell).astype(np.int64), nx - 1) * ny \
        + np.minimum(((q[:, 1] - lo[1]) / cell).astype(np.int64), ny - 1)
    start = np.r_[0, np.cumsum(np.bincount(at, minlength=nx * ny))]
    _cover(tri, q[:, :2].copy(), q[:, 2].copy(), start, np.argsort(at, kind='stable'), lo, cell, nx, ny, above, below)
    return above, below
