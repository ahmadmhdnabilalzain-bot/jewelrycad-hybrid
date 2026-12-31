"""Flush (gypsy) set stones sunk into metal that is already there.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_flush.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench.part_library import flush

SIZES = (flush.STONE[0], 2.5, flush.STONE[1])


def plate(x: float, y: float, z: float) -> trimesh.Trimesh:
    """Its top face at z = 0."""
    box = trimesh.creation.box((x, y, z))
    box.apply_translation((0, 0, -z / 2))
    return box


def pin(at, radius: float, low: float, high: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(high - low, radius, radius, 32).translate((at[0], at[1], low))


def test_each_stone_has_a_seat_a_ledge_and_a_way_through():
    for d in SIZES:
        thick = flush.depth(d) + .3
        at = [(-(d / 2 + .5), 0, 0), (d / 2 + .5, 0, 0)]
        metal, stones = flush.set(plate(2 * d + 4, d + 3, thick), at, d)
        assert metal.is_watertight and len(metal.split()) == 1
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (d, rep['checks'])
        man = repair.to_manifold(metal)
        for p, s in zip(at, stones):
            hole = min(flush.HOLE * d, d - 2 * flush.LEDGE)
            assert (man ^ pin(p, hole / 2 - .03, -thick - 1, 1)).volume() < 1e-4, (d, 'the hole does not go through')
            assert (man ^ pin(p, .46 * d, -.02, 1)).volume() < 1e-4, (d, 'the seat is not open at the face')
            under = pin(p, .47 * d, -thick, -flush.depth(d) * .8) - pin(p, hole / 2 + .03, -thick - 1, 1)
            assert (man ^ under).volume() > .3 * under.volume(), (d, 'no metal under the girdle to set on')
            assert (s.shape, s.size_mm, s.setting) == ('round', (d,), 'flush')
            table = s.position[2] + flush.table_above_girdle_middle(d)
            assert abs(table) < 1e-6, (d, 'the table is not flush with the face', table)


def test_stones_sit_round_a_band():
    band = trimesh.creation.annulus(r_min=8.675, r_max=10.8, height=5.0, sections=360)      # finger axis Z
    turns = np.radians((-20, 0, 20))
    out = np.stack([np.cos(turns), np.sin(turns), 0 * turns], 1)
    metal, stones = flush.set(band, 10.8 * out, 2.0, normals=out)
    assert metal.is_watertight and len(metal.split()) == 1 and len(stones) == 3
    assert np.allclose(np.linalg.norm([s.position[:2] for s in stones], axis=1), 10.8 - flush.table_above_girdle_middle(2.0),
                       atol=1e-6)


def refused(words: str, *args, **kw):
    try:
        flush.set(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args[1:]} {kw}')


def test_outside_the_range_it_says_why():
    thick = plate(12, 8, 4)
    refused('1 to 5 mm', thick, [(0, 0, 0)], .8)
    refused('1 to 5 mm', thick, [(0, 0, 0)], 6.0)
    refused('culet would stand out', plate(12, 8, 1.0), [(0, 0, 0)], 3.0)
    refused('metal between', thick, [(0, 0, 0), (2.2, 0, 0)], 2.0)
    refused('metal round', thick, [(5.0, 0, 0)], 2.0)
    refused('not on the metal', thick, [(0, 0, 2.0)], 2.0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
