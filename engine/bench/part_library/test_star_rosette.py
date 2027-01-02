"""A ribbed rosette by its size and petal count.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_star_rosette.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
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


def top_at(man, x: float, y: float) -> float:
    pin = m3d.Manifold.cylinder(20.0, .02, .02, 8, center=True).translate((x, y, 0))
    return (man ^ pin).bounding_box()[5]


def test_a_petal_has_a_crease_a_groove_each_side_and_a_lip():
    across, petals = 16, 8
    man = repair.to_manifold(star_rosette.rosette(across, petals))
    r = .33 * across                                          # along the petal that points down +x, past its middle
    half = np.pi * r / petals
    for side in (-1, 1):
        heights = [top_at(man, r, side * f * half) for f in np.linspace(0, .95, 20)]
        floor = int(np.argmin(heights[:12]))
        assert heights[0] - heights[floor] > .15, ('crease', heights)
        assert max(heights[floor:]) - heights[floor] > .15, ('lip', heights)


def test_a_petal_tip_is_rounded():
    metal = star_rosette.rosette(16, 8)
    v = metal.vertices
    tip = v[(np.abs(v[:, 1]) < 1.0) & (v[:, 0] > 7.4)]
    end = tip[tip[:, 0] > tip[:, 0].max() - .02]
    assert np.ptp(end[:, 2]) < np.ptp(tip[:, 2]) - .3, (np.ptp(end[:, 2]), np.ptp(tip[:, 2]))


def test_a_petal_ends_in_a_point():
    metal = star_rosette.rosette(16, 8)
    tip = metal.section(plane_origin=(8 - 1.0, 0, 0), plane_normal=(1, 0, 0)).vertices
    wide = np.ptp(tip[np.abs(tip[:, 1]) < 2.0, 1])
    assert wide < 1.3, f'{wide:.2f} mm wide 1 mm behind the tip'


def test_a_petal_is_thin_at_the_rim_and_its_underside_rises():
    across = 16
    man = repair.to_manifold(star_rosette.rosette(across, 8))
    r = .42 * across

    def pin(y):
        box = (man ^ m3d.Manifold.cylinder(20.0, .02, .02, 8, center=True).translate((r, y, 0)))
        return None if box.is_empty() else (box.bounding_box()[2], box.bounding_box()[5])
    edge = [z for z in (pin(y) for y in np.linspace(0, 2.0, 81)) if z][-1]
    assert edge[1] - edge[0] < .65, f'{edge[1] - edge[0]:.2f} mm thick at the rim'
    assert pin(0.0)[0] > .4, f'the underside stands {pin(0.0)[0]:.2f} mm over the back'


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
