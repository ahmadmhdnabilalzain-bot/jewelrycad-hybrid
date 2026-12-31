"""The through-thickness measure on finely cut metal keeps its memory bounded and reads the same thickness.

A lightened flat piece (a tie bar, a comb) has so many small triangles beside each sample that taking them all at once
needed over 13 GB, and the sign-off was killed for memory.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_thickness_memory.py
"""
import tracemalloc

import numpy as np
import trimesh

import castability
import seats

MOST_MB = 700       # what one batch of ray and triangle pairs may take, with room


def test_a_finely_cut_plate_is_measured_in_bounded_memory():
    plate = trimesh.creation.box((3.0, 3.0, 0.1)).subdivide_to_size(0.03, max_iter=20)
    top = np.flatnonzero(plate.face_normals[:, 2] > .9)
    P, N = plate.triangles_center[top], plate.face_normals[top]
    F = {'P': P, 'N': N, 'L': np.zeros(len(P), int)}
    body = seats.trimesh_to_manifold(plate)
    tracemalloc.start()
    got = castability.through([body], F, 0.15)
    peak = tracemalloc.get_traced_memory()[1] / 2**20
    tracemalloc.stop()
    assert np.allclose(got, 0.1, atol=1e-6), (got.min(), got.max())
    assert peak < MOST_MB, f'{peak:.0f} MB for {len(P)} samples'


def needle_plate(long=20.0, wide=2.0, thick=1.0, strips=100):
    """A plate meshed as the lighter version's cut leaves one: its two faces are needles, `long` by wide / strips."""
    v = np.array([(x, y, z) for z in (0.0, thick) for y in np.linspace(0, wide, strips + 1) for x in (0.0, long)])
    n = 2 * (strips + 1)                                        # vertices of one face
    low = [f for i in range(strips) for f in ((2 * i, 2 * i + 3, 2 * i + 1), (2 * i, 2 * i + 2, 2 * i + 3))]
    faces = low + [(a + n, c + n, b + n) for a, b, c in low]
    for a, b in [(0, 1), (2 * strips + 1, 2 * strips)]:         # the two long sides
        faces += [(a, b, b + n), (a, b + n, a + n)]
    for i in range(strips):                                     # the two short ends
        a, b = 2 * i, 2 * i + 2
        faces += [(b, a, a + n), (b, a + n, b + n), (a + 1, b + 1, b + 1 + n), (a + 1, b + 1 + n, a + 1 + n)]
    mesh = trimesh.Trimesh(v, faces, process=False)
    assert mesh.is_watertight and np.isclose(mesh.volume, long * wide * thick), (mesh.is_watertight, mesh.volume)
    return mesh


def test_needle_triangles_are_cut_along_their_length_only():
    mesh = needle_plate()
    cut = castability.fine_triangles(mesh)
    edges = np.linalg.norm(cut.triangles - np.roll(cut.triangles, 1, axis=1), axis=2)
    assert edges.max() <= castability.SAMPLE_FACE_MM + 1e-9, edges.max()
    assert np.isclose(cut.area_faces.sum(), mesh.area, rtol=1e-9), (cut.area_faces.sum(), mesh.area)
    for way in np.unique(mesh.face_normals.round(6), axis=0):      # each side keeps its area and its normal
        mine = np.linalg.norm(cut.face_normals - way, axis=1) < 1e-5
        theirs = np.linalg.norm(mesh.face_normals - way, axis=1) < 1e-5
        assert np.isclose(cut.area_faces[mine].sum(), mesh.area_faces[theirs].sum(), rtol=1e-9), way
    assert len(edges) < 200_000, f'{len(edges)} pieces from {len(mesh.faces)} triangles'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
