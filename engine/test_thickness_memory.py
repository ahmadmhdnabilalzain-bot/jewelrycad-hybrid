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


if __name__ == '__main__':
    test_a_finely_cut_plate_is_measured_in_bounded_memory()
    print('PASS test_a_finely_cut_plate_is_measured_in_bounded_memory')
