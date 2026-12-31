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


def test_long_slivers_are_cut_finely_without_millions_of_triangles():
    """A comb's side walls are triangles as long as the piece: cut in four each time, one made 260 000."""
    bar = trimesh.creation.box((200.0, 0.5, 0.5))
    tracemalloc.start()
    fine = castability.fine_faces(bar)
    peak = tracemalloc.get_traced_memory()[1] / 2**20
    tracemalloc.stop()
    assert fine.edges_unique_length.max() <= castability.SAMPLE_FACE_MM + 1e-9
    assert abs(fine.area - bar.area) < 1e-6 * bar.area, (fine.area, bar.area)
    assert len(fine.faces) < 1_000_000 and peak < MOST_MB, (len(fine.faces), f'{peak:.0f} MB')


def test_a_mesh_within_the_budget_is_cut_as_it_always_was():
    plate = trimesh.creation.box((5.0, 3.0, 1.0))
    was = plate.subdivide_to_size(castability.SAMPLE_FACE_MM, max_iter=20)
    assert np.array_equal(castability.fine_faces(plate).triangles, was.triangles)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
