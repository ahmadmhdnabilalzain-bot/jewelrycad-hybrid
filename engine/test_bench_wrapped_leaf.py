"""bench.wrapped_leaf: a leaf wrapped on a turned collar is one closed solid and passes the print-detail bar.
Run: python test_bench_wrapped_leaf.py"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import detail_metrics as DM
import seats
from bench.wrapped_leaf import Leaf, leaf

R, LENGTH = 4.0, 7.0      # the collar the leaf lies on, mm


def on_collar(t: float, across: float, lift: float) -> np.ndarray:
    a, r = across / R, R + lift
    return np.array([r * math.cos(a), r * math.sin(a), LENGTH * t])


def test_solid_and_fine() -> None:
    shape = Leaf(half=1.3, height=.9, curl=.5)
    solid = leaf(on_collar, shape)
    assert len(solid.decompose()) == 1 and solid.volume() > 1
    reach = max(math.hypot(v[0], v[1]) for v in solid.to_mesh().vert_properties[:, :3])
    assert R + shape.height < reach < R + shape.height + shape.curl + .1, reach
    measured = DM.measure(seats.manifold_to_trimesh(solid))
    edge, turn = measured['detail_edge_mm']['p95'], measured['turn_surface_deg']
    assert edge <= DM.PRINTER['detail_edge_mm'], edge
    assert turn <= DM.PRINTER['turn_deg'], turn


def test_bad_sizes_are_named() -> None:
    for bad in ({'half': 0, 'height': 1}, {'half': 1, 'height': 1, 'groove': 2}):
        try:
            Leaf(**bad)
        except ValueError as err:
            assert 'leaf' in str(err)
        else:
            raise AssertionError(f'{bad} was accepted')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
