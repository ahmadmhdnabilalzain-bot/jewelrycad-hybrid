"""The figure-eight link and the tapered wire: closed, to size, their eyes open and their floors held.

    cd engine && PYTHONPATH=. uv run python bench/test_links.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability
from bench.links import figure_eight, tapered_wire


def refused(words: str, make, *args, **kw):
    try:
        make(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args} {kw}')


def cast(mesh) -> None:
    assert mesh.is_watertight and len(mesh.split()) == 1
    rep, _ = castability.analyse(mesh.triangles, kind='pendant', karat=18, scale=1.0)
    assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_tapered_wire_has_its_diameters_and_volume():
    m = tapered_wire([(0, 0, 0), (5, 0, 0), (10, 0, 0)], (1.6, 0.8))
    cast(m)
    for x, d in ((1.0, 1.52), (5.0, 1.2), (9.0, 0.88)):
        cut = np.vstack(m.section((1, 0, 0), (x, 0, 0)).discrete)
        assert abs(np.ptp(cut[:, 1]) - d) < 0.03, (x, np.ptp(cut[:, 1]))
    a, b = 0.8, 0.4
    want = np.pi * 10 / 3 * (a * a + a * b + b * b) + 2 / 3 * np.pi * (a ** 3 + b ** 3)
    assert abs(m.volume - want) < 0.02 * want, (m.volume, want)


def test_wire_through_space_passes_its_points():
    points = [(0, 0, 0), (3, 2, 1), (6, 0, 3), (8, -2, 2)]
    m = tapered_wire(points, [0.6, 1.2, 1.0, 0.6])
    cast(m)
    for p, d in zip(points, (0.6, 1.2, 1.0, 0.6)):
        assert abs(np.linalg.norm(m.vertices - p, axis=1).min() - d / 2) < 0.04, p


def test_figure_eight_is_to_size_with_open_eyes():
    for turn in (0, 90):
        m, eyes = figure_eight(6.0, 2.4, 0.7, turn=turn)
        cast(m)
        assert abs(m.extents[1] - 6.0) < 0.06, m.extents
        lower = m.vertices[m.vertices[:, 1] < -1.0]
        assert abs(np.ptp(lower[:, 0]) - 2.4) < 0.05
        upper = m.vertices[m.vertices[:, 1] > 1.0]
        assert abs(np.ptp(upper[:, 2 if turn else 0]) - 2.4) < 0.05
        for eye in eyes:                                    # the eye: no metal within its radius of the centre
            assert abs(np.linalg.norm(m.vertices - eye, axis=1).min() - (2.4 - 2 * 0.7) / 2) < 0.05


def test_floors_and_refusals():
    refused('under the 0.60', figure_eight, 6.0, 2.4, 0.5)
    assert figure_eight(6.0, 2.4, 0.5, floor=0.5)[0].is_watertight
    refused('eye is', figure_eight, 6.0, 1.6, 0.7)
    refused('no waist', figure_eight, 3.4, 2.4, 0.7)
    refused('share of the length', figure_eight, 6.0, 2.4, 0.7, upper=1.2)
    line = [(0, 0, 0), (2, 0, 0), (4, 0, 0)]
    refused('0.40 mm at point 2', tapered_wire, line, [1, 1, 0.4])
    refused('same place', tapered_wire, [(0, 0, 0), (0, 0, 0)], 1.0)
    refused('diameters for', tapered_wire, line, [1, 1, 1, 1])
    refused('filigree floor', tapered_wire, line, 0.2, floor=0.1)
    refused('at least two', tapered_wire, [(0, 0, 0)], 1.0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
