"""A ribbed rosette by its size and petal count.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_star_rosette.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench.part_library import star_rosette


def test_the_corners_of_the_range_are_one_casting_of_the_asked_size():
    for across, petals in ((9, 6), (9, 16), (25, 6), (25, 16), (12, 10), (16, 8)):
        metal = star_rosette.rosette(across, petals)
        assert metal.is_watertight and len(metal.split()) == 1, (across, petals)
        assert abs(np.ptp(metal.vertices[:, :2], 0).max() - across) < .04 * across, (across, petals, np.ptp(metal.vertices, 0))
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (across, petals, rep['checks'])


def test_every_petal_is_held_alike():
    for across, petals in ((9, 6), (12, 10)):
        man = repair.to_manifold(star_rosette.rosette(across, petals))
        off = man.volume() - (man ^ man.rotate((0, 0, 360 / petals))).volume()
        assert off < .01 * man.volume(), (petals, off / man.volume())


def test_outside_the_range_it_says_why():
    for words, call in (('9 to 25 mm', lambda: star_rosette.rosette(7, 10)),
                        ('6 to 16 petals', lambda: star_rosette.rosette(12, 5))):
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
