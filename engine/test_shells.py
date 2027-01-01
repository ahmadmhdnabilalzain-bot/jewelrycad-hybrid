"""Run: PYTHONPATH=engine python -P engine/test_shells.py: one mesh, its triangles in any order, reads the same. trimesh's
split sorts unstably, so AVX-512 and other machines handed the checks one file's faces in different orders: on N6 one
warned of three patches down to 0.14 mm and the other of none."""
import json
import re

import manifold3d as m3d
import numpy as np
import trimesh

import castability
import seats
import shells


def piece() -> trimesh.Trimesh:
    """Two bodies: a block with thin fins of several thicknesses standing on it, and a loose ball beside."""
    solid = m3d.Manifold.cube((12, 6, 2), True)
    for i, t in enumerate((0.2, 0.3, 0.42, 0.47)):
        solid += m3d.Manifold.cube((t, 3.0, 1.5)).rotate((0, 0, 7 * i)).translate((-4.5 + 3 * i, -1.5, 0.9))
    solid = (solid + m3d.Manifold.sphere(1.5, 48).translate((11, 0, 0))).refine_to_length(0.05)   # many faces a grid cell
    return seats.manifold_to_trimesh(solid)


def shuffled(mesh, seed):
    rng = np.random.default_rng(seed)
    move = rng.permutation(len(mesh.vertices))                  # the vertices too: a file may list them in any order
    back = np.empty_like(move)
    back[move] = np.arange(len(move))
    faces = back[mesh.faces][rng.permutation(len(mesh.faces))]
    return trimesh.Trimesh(mesh.vertices[move], faces, process=False)


def read(mesh):
    rep = castability.analyse(mesh.triangles, kind='brooch', karat=18, scale=1.0)[0]
    return rep['samples'], re.findall(r'RISKY[^"]*', json.dumps(rep, default=str))


def test_shuffled_faces_give_the_same_samples_and_patches():
    mesh = piece()
    first = read(mesh)
    assert any('patches' in line for line in first[1]), first
    for seed in (1, 2):
        assert read(shuffled(mesh, seed)) == first, (seed, read(shuffled(mesh, seed)), first)



def test_the_built_mesh_and_its_own_file_come_in_one_order():
    """The quick check reads the mesh in memory, the sign-off the written STL."""
    built = piece()
    built.apply_transform(trimesh.transformations.rotation_matrix(0.3, (1, 2, 3)))      # coordinates float32 cannot hold
    turn = trimesh.transformations.rotation_matrix(np.pi / 2, (0, 0, 1))                # and a side with many equal ones
    for mesh in (built, piece().apply_transform(turn)):
        written = trimesh.Trimesh(mesh.vertices.astype(np.float32), mesh.faces, process=False)
        a, b = shells.split(mesh), shells.split(written)
        assert len(a) == len(b) == 2
        for p, q in zip(a, b):
            assert np.array_equal(p.faces, q.faces) and np.abs(p.vertices - q.vertices).max() < 1e-5

if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
