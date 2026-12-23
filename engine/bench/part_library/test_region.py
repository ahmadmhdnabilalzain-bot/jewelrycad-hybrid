"""A texture inside an outline traced on the photo.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_region.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench import pierced
from bench.part_library import region

TOP = 2.0      # mm, the plate's face


def disc(radius: float, n: int = 24) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return pierced.closed_curve(np.stack([radius * np.cos(a), radius * np.sin(a)], 1))


def plate(radius: float):
    return repair.from_manifold(pierced.sheet(disc(radius), [], TOP).translate((0, 0, TOP)))


def test_the_texture_stays_inside_the_traced_outline():
    for radius, inner, kind in ((4.0, 2.5, 'hammered'), (8.0, 5.0, 'florentine'), (12.0, 7.0, 'bark')):
        before, outline = plate(radius), disc(inner)
        after = region.textured(before, outline, kind)
        assert after.is_watertight and len(after.split()) == 1
        inside = Polygon(outline)
        v = after.vertices[after.vertices[:, 2] > TOP - .5]
        cut = v[(v[:, 2] < TOP - .02) & (np.hypot(v[:, 0], v[:, 1]) < radius * .9)]     # not the side wall
        assert len(cut) > 100, len(cut)
        assert all(inside.buffer(.1).contains(Point(x, y)) for x, y, _ in cut[::7]), kind
        assert abs(after.vertices[:, 2].max() - TOP) < 1e-6 and after.vertices[:, 2].min() > -1e-6
        assert cut[:, 2].min() > TOP - .5
        rep, _ = castability.analyse(after.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_outside_the_range_it_says_why():
    for words, call in (('one of', lambda: region.textured(plate(4), disc(2), 'satin')),
                        ('3 mm2', lambda: region.textured(plate(4), disc(.8), 'hammered')),
                        ('no face', lambda: region.textured(plate(4), disc(2) + 20, 'hammered'))):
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
