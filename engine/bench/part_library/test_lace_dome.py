"""A pierced dome: the openings traced on the photo (seen from the top), cut through a shell.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_lace_dome.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench.part_library import lace_dome


def drop(at: float, out: float, long: float, wide: float) -> np.ndarray:
    """A drop-shaped opening, its middle `out` mm from the axis at `at` degrees, as traced in the top view."""
    t = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    r, s = out + long / 2 * np.cos(t), wide / 2 * np.sin(t) * (1 + .25 * np.cos(t))
    a = np.radians(at)
    return np.stack([r * np.cos(a) - s * np.sin(a), r * np.sin(a) + s * np.cos(a)], 1)


def middle(t: float = 0.0) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    return np.stack([t * np.ones_like(a) + .9 * np.cos(a), .9 * np.sin(a)], 1)


CASES = [{'across': 8.0, 'rise': 2.0, 'holes': [drop(0, 2.2, 1.8, 1.1)], 'repeat': 6},
         {'across': 16.0, 'rise': 6.0, 'holes': [drop(0, 3.5, 3.0, 1.6), drop(15, 6.0, 1.8, 1.2)], 'repeat': 10},
         {'across': 30.0, 'rise': 5.0, 'thickness': 1.0, 'holes': [drop(0, 9.0, 6.0, 3.0), middle()], 'repeat': 1}]


def refused(words: str, **kw):
    try:
        lace_dome.dome(**CASES[0] | kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {kw}')


def test_every_traced_opening_goes_through_and_the_dome_casts():
    for case in CASES:
        metal = lace_dome.dome(**case)
        n = len(case['holes']) * case['repeat']
        assert metal.is_watertight and len(metal.split()) == 1
        assert 1 - metal.euler_number // 2 == n, (1 - metal.euler_number // 2, n)
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']
        assert abs(np.ptp(metal.vertices[:, 0]) - case['across']) < .05 and abs(metal.vertices[:, 2].max() - case['rise']) < .02
        # straight down through the middle of each traced opening there is air
        man = repair.to_manifold(metal)
        for hole in case['holes']:
            x, y = hole.mean(0)
            pin = m3d.Manifold.cylinder(case['rise'] + 2, .05, .05, 12).translate((x, y, -1))
            assert (man ^ pin).volume() < 1e-6, ('metal in an opening', x, y)


def test_an_edge_stands_up_round_every_opening():
    for case in CASES:
        edge = .45
        metal = lace_dome.dome(**case, edge=edge)
        n = len(case['holes']) * case['repeat']
        assert metal.is_watertight and len(metal.split()) == 1
        assert 1 - metal.euler_number // 2 == n, (1 - metal.euler_number // 2, n)
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']
        r = ((case['across'] / 2) ** 2 + case['rise'] ** 2) / (2 * case['rise'])
        out = np.linalg.norm(metal.vertices - (0, 0, case['rise'] - r), axis=1) - r     # over the dome's face
        for hole in case['holes']:
            for x, y in hole[::8]:
                near = np.hypot(metal.vertices[:, 0] - x, metal.vertices[:, 1] - y) < edge
                assert out[near].max() > .8 * edge / 2, (x, y, out[near].max())


def test_outside_the_range_it_says_why():
    refused('5 to 40 mm', across=4.0)
    refused('rise', rise=4.0)
    refused('thickness', thickness=.3)
    refused('under 0.4 mm', holes=[drop(0, 2.2, 1.8, .3)])
    refused('0.4 to 0.8 mm', edge=.2)
    refused('web', holes=[drop(0, 2.2, 1.8, 1.1)], repeat=20)
    refused('rim', holes=[drop(0, 3.1, 1.6, 1.0)])
    refused('off the dome', holes=[drop(0, 5.0, 1.0, 1.0)])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
