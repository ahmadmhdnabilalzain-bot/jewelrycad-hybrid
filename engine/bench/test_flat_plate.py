"""A plate with openings: closed, to size, its volume that of the sheet less the holes and the rounded edges.

    cd engine && PYTHONPATH=. uv run python bench/test_flat_plate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability
from bench.flat_plate import flat_plate

SQUARE = [(-5, -4), (5, -4), (5, 4), (-5, 4)]
TURN = np.linspace(0, 2 * np.pi, 120, endpoint=False)
HOLE = np.c_[1.5 * np.cos(TURN), 1.5 * np.sin(TURN)]


def refused(words: str, *args, **kw):
    try:
        flat_plate(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args[1:]} {kw}')


def test_plate_with_a_hole_is_to_size():
    t, r = 1.2, 0.3
    m = flat_plate(SQUARE, t, holes=(HOLE,), round=r, z=2.0)
    assert m.is_watertight and len(m.split()) == 1
    np.testing.assert_allclose(m.extents, (10, 8, t), atol=0.08)
    assert abs(m.bounds.mean(0)[2] - 2.0) < 0.02
    edges = 2 * 10 + 2 * 8 + 2 * np.pi * 1.5
    want = (80 - np.pi * 1.5 ** 2) * t - 2 * (1 - np.pi / 4) * r * r * edges
    assert abs(m.volume - want) < 0.015 * want, (m.volume, want)
    hole = m.section((0, 0, 1), (0, 0, 2.0)).discrete
    inner = min(hole, key=lambda q: np.ptp(q[:, 0]))
    assert abs(np.ptp(inner[:, 0]) - 3.0) < 0.1, np.ptp(inner[:, 0])
    rep, _ = castability.analyse(m.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_floors_and_refusals():
    refused('under the 0.50 mm floor', SQUARE, 0.4)
    assert flat_plate(SQUARE, 0.4, round=0.1, floor=0.25).is_watertight
    refused('filigree floor', SQUARE, 0.4, floor=0.1)
    refused('radius', SQUARE, 1.0, round=0.6)
    refused('narrower than 0.4', SQUARE, 1.0, holes=(HOLE * 0.1,))
    refused('runs over the outline', SQUARE, 1.0, holes=(HOLE + (4, 0),))
    refused('between hole 0 and the edge', SQUARE, 1.0, holes=(HOLE + (3.2, 0),))
    refused('between hole 1 and hole 0', SQUARE, 1.0, holes=(HOLE - (1.6, 0), HOLE + (1.6, 0)))
    refused('crosses itself', [(0, 0), (2, 2), (2, 0), (0, 2)], 1.0)
    refused('at least 3', [(0, 0), (1, 0)], 1.0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
