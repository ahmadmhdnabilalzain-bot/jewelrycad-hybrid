"""Rope-wire petals and leaves, and the ring of petals round a flower's middle.

    cd engine && PYTHONPATH=. ../.venv/bin/python bench/part_library/test_rope.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability

from bench.part_library import rope

PETAL = ([(0, 3), (1.6, 4.4), (2.6, 7), (1.8, 9.4), (0, 10.5), (-1.8, 9.4), (-2.6, 7), (-1.6, 4.4)], (0, 3), (0, 10.5))
CASES = [{'rope': .6}, {'rope': .9, 'cup': 1.0, 'curl': 1.5}, {'rope': 1.2, 'strands': 3, 'ribs': [[(0, 3), (0, 10.5)]]},
         {'rope': .8, 'fill': 'diamond', 'cell': 1.6, 'cup': -.8}]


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


def test_one_petal_casts_over_its_range():
    for kw in CASES:
        metal = rope.petal(*PETAL, **kw)
        cast(metal)
        assert abs(np.ptp(metal.vertices[:, 0]) - 5.2) < .6, np.ptp(metal.vertices[:, 0])   # over the rope: the trace


def test_a_ring_of_petals_is_one_piece_with_every_petal():
    for count in (3, 5, 8):
        outline = PETAL[0] if count < 8 else [(x * .7, y) for x, y in PETAL[0]]
        metal = rope.ring(outline, PETAL[1], PETAL[2], count, centre=(0, 0), rope=.8)
        cast(metal)
        v = metal.vertices
        turn = np.arctan2(v[:, 0], v[:, 1])[np.hypot(v[:, 0], v[:, 1]) > 9.8]
        tips = np.unique(np.round(turn % (2 * np.pi) / (2 * np.pi / count)).astype(int) % count)
        assert len(tips) == count, tips


def test_outside_the_range_it_says_why():
    refused('0.6 to 1.6', rope.petal, *PETAL, rope=.4)
    refused('0.6 to 1.6', rope.petal, *PETAL, rope=2.0)
    refused('3 to 12', rope.ring, *PETAL, 2, centre=(0, 0))
    refused('from the middle', rope.ring, *PETAL, 5, centre=(0, 2.8))
    refused('openings', rope.ring, *PETAL, 12, centre=(0, 0))     # wider than its sector: slivers that would close


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
