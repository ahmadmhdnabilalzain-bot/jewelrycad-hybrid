"""A halo with a scalloped edge round any centre shape.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_halo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair
import seats
from cad import heads

from bench.part_library import halo

CASES = [('round', 5.0, 5.0, 1.0), ('oval', 8.0, 6.0, 1.3), ('cushion', 7.0, 7.0, 1.6)]


def test_scalloped_edge_open_seats_one_casting():
    for shape, L, W, melee in CASES:
        metal, stones = halo.scalloped(shape, L, W, melee, karat=18)
        assert metal.is_watertight and len(metal.split()) == 1, shape
        man = repair.to_manifold(metal)
        for st in stones:
            gem = heads.gem_solid('round', melee, melee).translate((*st.position[:2], st.position[2] - heads.proportions('round', melee)['girdle'] / 2))
            assert (man ^ gem).volume() < .02 * gem.volume(), (shape, (man ^ gem).volume() / gem.volume())
        x, y = np.array([st.position[:2] for st in stones]).T
        angles = np.degrees(np.arctan2(y, x))
        low = metal.vertices[metal.vertices[:, 2] < metal.bounds[0][2] + .05]
        turn, radius = np.degrees(np.arctan2(low[:, 1], low[:, 0])), np.hypot(low[:, 0], low[:, 1])
        if shape == 'round':
            step = 360 / len(stones)
            lobe = [radius[np.abs((turn - a + 180) % 360 - 180) < 1].max() for a in angles]
            valley = [radius[np.abs((turn - a - step / 2 + 180) % 360 - 180) < 1].max() for a in angles]
            assert min(lobe) - max(valley) > .1, (min(lobe), max(valley))
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (shape, rep['checks'])


def test_every_stone_is_held():
    """No gap over 150 degrees round a stone without metal beside it above its girdle."""
    for case in CASES:
        metal, stones = halo.scalloped(*case, karat=18)
        man = repair.to_manifold(metal)
        for st in stones:
            W = st.size_mm[0]
            frame = np.eye(4)
            frame[:3, 3] = (*st.position[:2], st.position[2] - seats.girdle_level('round', W))
            gap = seats.held_gap(man, 'round', W, W, frame)
            assert gap <= 150, (W, st.position, gap)


def test_outside_the_range_it_says_why():
    for words, call in (('melee', lambda: halo.scalloped('round', 6, 6, .7, karat=18)),
                        ('3 to 14 mm', lambda: halo.scalloped('round', 2, 2, 1.0, karat=18))):
        try:
            call()
        except ValueError as e:
            assert words in str(e), str(e)
        else:
            raise AssertionError(f'accepted: {words}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
