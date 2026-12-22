"""engine/bench/coil.py: the chart of a coiled band, solids lofted on it, windows through its side walls.

    python test_bench_coil.py       # from engine/, no Blender, no network
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import seats
from bench import coil, wires

BORE, LINER = 16.0, 1.0
SPIRAL = coil.Coil(BORE, pitch=7.0, y0=2.0, slant=0.5)


def rect(half, lo, hi):
    return lambda a: [(-half, lo), (half, lo), (half, hi), (-half, hi)]


def test_the_chart_falls_one_pitch_per_turn():
    a, b = SPIRAL.place(30, 0, 1), SPIRAL.place(390, 0, 1)
    assert np.allclose(a - b, [0, 7.0, 0])
    assert np.isclose(np.hypot(a[0], a[2]), BORE / 2 + 1)


def test_a_coil_of_over_a_turn_is_one_solid_round_the_finger():
    band = SPIRAL.loft(np.arange(0, 541, 2.0), rect(2.0, -0.3, LINER))
    band -= wires.finger_hole(BORE)
    assert band.status() == m3d.Error.NoError
    assert len(band.decompose()) == 1
    mesh = seats.manifold_to_trimesh(band)
    assert mesh.is_watertight
    assert np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2]).min() > BORE / 2 - 0.01
    want = 4.0 * LINER * SPIRAL.arc(0, 540, LINER / 2)
    assert abs(mesh.volume - want) / want < 0.03


def test_a_window_leaves_the_floor_its_whole_thickness_and_opens_both_sides():
    block = SPIRAL.loft(np.arange(0, 61, 1.0), rect(2.0, -0.3, 3.0))
    hole = SPIRAL.window(10, 50, 3.0, LINER, lambda a: 2.2)
    cut = block - hole - wires.finger_hole(BORE)
    mesh = seats.manifold_to_trimesh(cut)
    assert len(cut.decompose()) == 1
    assert cut.genus() == 1                                  # one opening right through
    mid = SPIRAL.place(np.arange(14, 47, 4.0), 0.0, LINER + 0.3)
    assert not mesh.contains(mid).any()
    floor = SPIRAL.place(np.arange(14, 47, 0.5), 0.0, LINER - 0.03)
    assert mesh.contains(floor).all()                        # a straight cutter's chord would have eaten this
    roof = SPIRAL.place(np.arange(14, 47, 0.5), 0.0, 2.23)
    assert mesh.contains(roof).all()


def test_the_frame_points_out_of_the_band_and_along_it():
    f = SPIRAL.frame(40.0, 0.5, lambda a: 2.0 - a / 200)
    out = SPIRAL.place(40.0, 0.5, 3.0) - SPIRAL.place(40.0, 0.5, 1.0)
    along = SPIRAL.place(41.0, 0.5, 1.8) - SPIRAL.place(39.0, 0.5, 1.8)
    assert f[:3, 2] @ out > 0.99 * np.linalg.norm(out)
    assert f[:3, 0] @ along > 0.99 * np.linalg.norm(along)


def test_loft_refuses_what_is_no_solid():
    try:
        coil.loft([[(0, 0, 0), (1, 0, 0), (0, 1, 0)]])
    except ValueError:
        return
    raise AssertionError('one ring is not a solid')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
