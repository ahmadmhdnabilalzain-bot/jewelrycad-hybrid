"""Woven claws: each claw rises from two feet, and the bars cross on the way up.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_woven.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair
import seats
from cad import heads

from bench.part_library import woven

CASES = [(4.0, 4, .7), (6.5, 6, .8), (9.0, 6, 1.0)]


def test_every_claw_is_over_the_girdle_the_seat_is_open_and_it_casts():
    for d, n, wire in CASES:
        metal, stones = woven.claws(d, n, wire=wire)
        assert metal.is_watertight and len(metal.split()) == 1, (d, n)
        man = repair.to_manifold(metal)
        pr = heads.proportions('round', d)
        under = heads.girdle_z('round', d)
        gem = heads.gem_solid('round', d, d).translate((0, 0, under))
        assert (man ^ gem).volume() < .002 * gem.volume(), (d, (man ^ gem).volume() / gem.volume())
        r = d / 2 - .1
        for k in range(2 * n):
            a = np.pi * k / n
            pin = m3d.Manifold.cylinder(pr['crown'] + .6, .08, .08, 8).translate((r * np.cos(a), r * np.sin(a), under + pr['girdle']))
            over = (man ^ pin).volume()
            assert (over > 1e-4) == (k % 2 == 0), (d, k, over)              # a claw at every other half step
        assert stones[0].size_mm == (d,)
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (d, rep['checks'])


def test_every_stone_is_held():
    """No gap over 150 degrees round a stone without metal beside it above its girdle."""
    for d, n, wire in CASES:
        metal, stones = woven.claws(d, n, wire=wire)
        man = repair.to_manifold(metal)
        for st in stones:
            W = st.size_mm[0]
            frame = np.eye(4)
            frame[:3, 3] = (*st.position[:2], st.position[2] - seats.girdle_level('round', W))
            gap = seats.held_gap(man, 'round', W, W, frame)
            assert gap <= 150, (W, st.position, gap)


def test_outside_the_range_it_says_why():
    for words, call in (('3 to 10 mm', lambda: woven.claws(12, 6)), ('4 or 6', lambda: woven.claws(6, 5)),
                        ('wire', lambda: woven.claws(6, 6, wire=.4))):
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
