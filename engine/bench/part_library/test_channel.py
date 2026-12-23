"""Channel walls along a curved line.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_channel.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from cad import quality

from bench import stone_plan
from bench.part_library import channel


def arc(radius: float, degrees: float) -> np.ndarray:
    a = np.radians(np.linspace(0, degrees, 60))
    return np.stack([radius * np.cos(a), radius * np.sin(a)], 1)


def wave(length: float, high: float) -> np.ndarray:
    x = np.linspace(0, length, 80)
    return np.stack([x, high * np.sin(2 * np.pi * x / length)], 1)


# smallest stone on the tightest bend, a wave that bends both ways, the largest stone on a wide arc
CASES = [(arc(channel.BEND * channel.STONE[0], 180), channel.STONE[0]), (wave(20.0, 1.5), 1.5),
         (arc(14.0, 90), channel.STONE[1])]


def pin(at, radius: float, low: float, high: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(high - low, radius, radius, 32).translate((float(at[0]), float(at[1]), low))


def test_walls_follow_the_line_and_every_stone_has_room():
    for line, d in CASES:
        metal, stones = channel.along(line, d)
        assert metal.is_watertight and len(metal.split()) == 1, d
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (d, rep['checks'])
        length = np.linalg.norm(np.diff(line, axis=0), axis=1).sum()
        assert len(stones) >= int(.8 * length / (d + channel.GAP)), (d, len(stones), length)
        man = repair.to_manifold(metal)
        top = metal.bounds[1, 2]
        middles = np.array([s.position for s in stones])
        near = np.linalg.norm(np.diff(middles, axis=0), axis=1)
        assert near.min() > d + .05, (d, 'two stones run into each other', near.min())
        for s in stones:
            assert (s.shape, s.size_mm, s.setting) == ('round', (d,), 'channel')
            assert (man ^ pin(s.position, .2 * d, -5, top + 1)).volume() < 1e-4, (d, 'no light through under a stone')
            assert (man ^ pin(s.position, .4 * d, s.position[2], top + 1)).volume() < 1e-3, (d, 'the slot is not clear')
            assert abs(s.position[2] + channel.table_above_girdle_middle(d) - top) < .03, (d, 'the table is not flush')
        walls = np.ptp(metal.vertices[metal.vertices[:, 2] > top - .02][:, :2], 0)
        assert (walls > 0).all()


def test_joined_onto_a_solid_face_no_culet_is_buried():
    for line, d in CASES:
        metal, stones = channel.along(line, d)
        low, high = metal.bounds
        plate = m3d.Manifold.cube((high[0] - low[0], high[1] - low[1], 2.0)).translate((low[0], low[1], -2.0))
        got = quality.stone_checks(repair.to_manifold(metal) + plate, stones)
        assert not got['problems'], (d, got['problems'][:3])


def test_a_setter_can_put_every_stone_in():
    for line, d in CASES:
        metal, stones = channel.along(line, d)
        stones = stone_plan.marked(stones, 'cz', False)          # set after casting
        got = stone_plan.plan(metal, stones, 'cz', 18, 'yellow', False)
        assert not got['problems'], (d, got['problems'][:2])


def refused(words: str, *args, **kw):
    try:
        channel.along(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args[1:]} {kw}')


def test_outside_the_range_it_says_why():
    refused('1.2 to 3.5 mm', arc(10, 90), .8)
    refused('1.2 to 3.5 mm', arc(10, 90), 4.0)
    refused('bends', arc(2.0, 180), 2.0)
    refused('shorter than', np.array([(0, 0), (2.0, 0)]), 2.0)
    refused('comes back', np.vstack([arc(6, 359), arc(6, 359)[:1]]), 2.0)
    refused('wall', arc(10, 90), 2.0, wall=.3)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
