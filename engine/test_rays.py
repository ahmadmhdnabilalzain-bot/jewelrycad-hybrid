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


def test_metal_along_an_axis_as_one_ray_at_a_time():
    ring = trimesh.creation.torus(9.0, 1.3, major_sections=90, minor_sections=40)
    ball = trimesh.creation.icosphere(subdivisions=4, radius=2.0)
    ball.apply_translation([9.5, 1.0, 2.5])
    mesh = trimesh.util.concatenate([ring, ball])
    solid = rays._solid(mesh)
    points = np.random.default_rng(3).uniform(mesh.bounds[0] - .5, mesh.bounds[1] + .5, (4000, 3))
    for axis in (np.array([0., 0, 1]), np.array([.3, -.5, .8]) / np.linalg.norm([.3, -.5, .8])):
        above, below = rays.metal_along(mesh, points, axis)
        for sign, got in ((1, above), (-1, below)):
            want = np.array([len(solid.ray_cast(tuple(p), tuple(p + sign * 60 * axis))) > 0 for p in points])
            assert (got != want).sum() == 0 and 200 < want.sum() < 3800, ((got != want).sum(), want.sum())


def test_a_kept_solid_answers_as_a_new_one_and_never_for_a_changed_mesh():
    built, calls = rays._built, []
    rays._built = lambda mesh: calls.append(1) or built(mesh)
    try:
        mesh = trimesh.creation.torus(9.0, 1.3, major_sections=90, minor_sections=40)
        points, face = trimesh.sample.sample_surface(mesh, 100, seed=2)
        inward = -mesh.face_normals[face]
        first, again = (rays.first_hit(mesh, points + 1e-4 * inward, inward) for _ in range(2))
        assert len(calls) == 1 and all(np.array_equal(a, b) for a, b in zip(first, again)), calls
        start, up = np.array([[9., 0, -40]]), np.array([[0, 0, 1.]])
        before = rays.first_hit(mesh, start, up)[0][0]
        mesh.vertices[:, 2] += 5                     # written into the same array
        assert abs(rays.first_hit(mesh, start, up)[0][0] - before - 5) < 1e-4
        mesh.apply_translation([0, 0, 2])
        assert abs(rays.first_hit(mesh, start, up)[0][0] - before - 7) < 1e-4
        mesh.update_faces(np.arange(len(mesh.faces)) > 0)       # no closed solid any more
        assert rays._solid(mesh) is None
    finally:
        rays._built = built


def test_few_solids_are_kept_and_none_outlives_its_mesh():
    import gc
    boxes = [trimesh.creation.box((2, 2, 2 + k)) for k in range(5)]
    for box in boxes:
        rays.first_hit(box, np.array([[0, 0, 0.]]), np.array([[0, 0, 1.]]))
        assert len(rays._kept) <= rays.KEEP
    assert [k[0]() is b for k, b in zip(rays._kept, boxes[-rays.KEEP:])] == [True] * rays.KEEP
    del box, boxes
    gc.collect()
    assert not rays._kept


def test_metal_along_with_nothing_to_ask():
    above, below = rays.metal_along(trimesh.creation.box((2, 2, 2)), np.zeros((0, 3)), [0, 0, 1.])
    assert len(above) == len(below) == 0


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
