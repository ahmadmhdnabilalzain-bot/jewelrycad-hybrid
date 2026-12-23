"""A ray that runs exactly along an edge of the mesh crosses the surface once there, not twice and not zero times.

Run: PYTHONPATH=. python test_mesh_rays.py
"""
from __future__ import annotations

import numpy as np
import trimesh

import mesh_rays

STEP = 0.1


def _metal_per_ray(mesh: trimesh.Trimesh) -> tuple[np.ndarray, int]:
    """(metal length of every ray that meets the mesh, rays left open)."""
    cross, _ = mesh_rays.lattice(np.asarray(mesh.triangles), STEP)
    ray, lo, hi = cross.runs()
    return np.bincount(ray, hi - lo)[np.unique(ray)], cross.open_rays


def test_rays_on_the_face_diagonals_of_a_cube_cross_it_once():
    cube = trimesh.creation.box(bounds=[[0, 0, 0], [1, 1, 1]])     # its face diagonal lies on the grid's diagonal
    lengths, open_rays = _metal_per_ray(cube)
    assert open_rays == 0 and len(lengths) == 100 and np.allclose(lengths, 1), (open_rays, len(lengths), lengths)


def test_a_ray_through_a_vertex_crosses_once():
    at = (3 - mesh_rays.OFFSET) * STEP                             # a ray of the lattice over a box from 0
    top = trimesh.creation.box(bounds=[[0, 0, 0], [1, 1, 1]]).subdivide()
    v = np.array(top.vertices)
    v[np.all(np.isclose(v[:, :2], .5), axis=1), :2] = at           # the faces' middle vertex onto that ray
    lengths, open_rays = _metal_per_ray(trimesh.Trimesh(v, top.faces, process=False))
    assert open_rays == 0 and np.allclose(lengths, 1), (open_rays, lengths)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
