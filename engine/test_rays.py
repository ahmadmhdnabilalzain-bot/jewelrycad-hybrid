"""rays.first_hit against trimesh's own answer.  python engine/test_rays.py"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rays


def _both(mesh, origins, directions):
    far, normal = rays.first_hit(mesh, origins, directions)
    at, ray, face = mesh.ray.intersects_location(origins, directions, multiple_hits=False)
    want, facing = np.full(len(origins), np.inf), np.zeros((len(origins), 3))
    want[ray], facing[ray] = np.linalg.norm(at - origins[ray], axis=1), mesh.face_normals[face]
    return far, normal, want, facing


def test_through_the_walls_of_a_ring():
    mesh = trimesh.creation.torus(9.0, 1.3, major_sections=90, minor_sections=40)
    points, face = trimesh.sample.sample_surface(mesh, 150, seed=1)
    inward = -mesh.face_normals[face]
    far, normal, want, facing = _both(mesh, points + 1e-4 * inward, inward)
    assert np.allclose(far, want, atol=1e-4) and np.einsum('ij,ij->i', normal, facing).min() > .999


def test_across_the_hole_and_past_the_piece():
    mesh = trimesh.creation.torus(9.0, 1.3, major_sections=90, minor_sections=40)
    origins = np.array([[0, .01, .02], [0, .01, .02], [40, .01, .02], [40, .01, .02]])
    directions = np.array([[1., 0, 0], [0, 0, 1.], [-1., 0, 0], [1., 0, 0]])
    far, normal, want, _ = _both(mesh, origins, directions)
    assert np.allclose(far[[0, 2]], want[[0, 2]], atol=1e-4) and np.isinf(far[[1, 3]]).all() and not normal[[1, 3]].any(), far


def test_an_open_mesh_goes_the_slow_way():
    mesh = trimesh.creation.box((2, 2, 2))
    mesh.update_faces(np.arange(len(mesh.faces)) > 0)
    origins, directions = np.array([[.3, .2, .1]] * 3), np.array([[0, 0, 1.], [0, 1., 0], [1., 0, 0]])
    far, _, want, _ = _both(mesh, origins, directions)
    assert np.array_equal(far, want) and np.isfinite(far).sum() >= 2, far


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
