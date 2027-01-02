"""Run: uv run python engine/bench/test_neck.py (the thinnest way between two parts, measured where the wall estimate is blind)"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import export  # noqa: E402
import seats  # noqa: E402
from bench import neck  # noqa: E402

A, B = (0.0, 0.0, 0.0), (1.0, 0.0, 1.0)


def bars(lap: float):
    """Two bars 1 mm thick, lying corner to corner, that share a strip `lap` by `lap`."""
    one = m3d.Manifold.cube([1, 4, 1], True)
    return seats.manifold_to_trimesh(one + one.translate([1 - lap, 0, 1 - lap]))


def test_a_known_neck_is_measured_never_too_thick():
    for lap in (0.2, 0.3, 0.5):
        true = lap * 2 ** 0.5                 # the strip's diagonal: the ball that passes between the two inner corners
        mm = neck.width(bars(lap), A, (1 - lap, 0.0, 1 - lap))
        assert true - 0.06 < mm <= true + 0.001, (lap, true, mm)


def test_a_thin_neck_is_refused_by_name_and_a_sound_one_passes():
    try:
        neck.check(bars(0.2), {'rail into foot': (A, (0.8, 0.0, 0.8))}, least=0.45)
    except ValueError as e:
        assert 'rail into foot 0.2' in str(e), e
    else:
        raise AssertionError('a neck of 0.28 mm passed')
    assert neck.check(bars(0.5), {'rail into foot': (A, (0.5, 0.0, 0.5))}, least=0.45)['rail into foot'] > 0.45


def test_the_sheets_estimate_does_not_see_it():
    assert export.min_wall_estimate(bars(0.2)) > 0.6, 'the estimate sees the neck now: change the words of neck and export'


def test_a_point_in_the_air_is_refused():
    try:
        neck.width(bars(0.3), A, (0.0, 0.0, 3.0))
    except ValueError as e:
        assert 'outside the metal' in str(e), e
    else:
        raise AssertionError('a point in the air was taken')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
