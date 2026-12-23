"""A looped or arcaded gallery: the open ring of wire work under a head.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_gallery.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench.part_library import gallery

CASES = [{'top': (5.0, 5.0), 'height': 1.6, 'count': 8, 'style': 'loops', 'wire': .7, 'rail': .8},
         {'top': (9.0, 7.0), 'height': 3.0, 'count': 10, 'style': 'arches'},
         {'top': (14.0, 14.0), 'height': 4.0, 'count': 16, 'style': 'loops', 'wire': 1.0, 'rail': 1.2}]


def middle_of_bay(case: dict, k: int) -> tuple[np.ndarray, float]:
    """The middle of bay k on the wall, and the direction out of it (radians)."""
    a = 2 * np.pi * (k + .5) / case['count']
    foot = gallery.FOOT
    s = (1 + foot) / 2
    z = case['height'] / 2 if case['style'] == 'loops' else case['height'] * .3
    s = foot + (1 - foot) * z / case['height']
    return np.array([case['top'][0] / 2 * s * np.cos(a), case['top'][1] / 2 * s * np.sin(a), z]), a


def test_every_bay_is_open_and_the_ring_casts():
    for case in CASES:
        metal = gallery.ring(**case)
        assert metal.is_watertight and len(metal.split()) == 1
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']
        rail = case.get('rail', 1.0)
        assert abs(np.ptp(metal.vertices[:, 2]) - case['height'] - rail) < .06
        assert abs(np.ptp(metal.vertices[:, 0]) - case['top'][0] - rail) < .1
        man = repair.to_manifold(metal)
        for k in range(case['count']):
            at, a = middle_of_bay(case, k)
            pin = m3d.Manifold.cylinder(2.0, .1, .1, 12, center=True).rotate((0, 90, 0))
            pin = pin.rotate((0, 0, np.degrees(a))).translate(tuple(at))
            assert (man ^ pin).volume() < 1e-6, ('metal in bay', k)


def test_a_loop_swells_at_its_sides():
    case = CASES[2]
    man = repair.to_manifold(gallery.ring(**case))
    # the side on +x, where two loops meet, half way up
    s = gallery.FOOT + (1 - gallery.FOOT) / 2
    pin = m3d.Manifold.cylinder(4.0, .02, .02, 8, center=True).rotate((0, 90, 0))
    pin = pin.translate((case['top'][0] / 2 * s, 0, case['height'] / 2))
    box = (man ^ pin).bounding_box()
    assert box[3] - box[0] > 1.2 * case['wire'], box[3] - box[0]


NEW = [{'top': (9.0, 7.0), 'height': 3.0, 'count': 8, 'style': 'trellis', 'wire': .7},
       {'top': (14.0, 14.0), 'height': 4.0, 'count': 12, 'style': 'trellis', 'wire': .8},
       {'top': (11.0, 9.0), 'height': 3.5, 'count': 6, 'style': 'scroll', 'wire': .6},
       {'top': (14.0, 14.0), 'height': 4.5, 'count': 8, 'style': 'scroll', 'wire': .7}]


def pin_volume(man, case: dict, turn: float, up: float) -> float:
    """Metal in a fine radial pin through the wall at `turn` bays round and `up` of the height."""
    a = 2 * np.pi * turn / case['count']
    s = gallery.FOOT + (1 - gallery.FOOT) * up
    at = (case['top'][0] / 2 * s * np.cos(a), case['top'][1] / 2 * s * np.sin(a), case['height'] * up)
    pin = m3d.Manifold.cylinder(1.6, .08, .08, 12, center=True).rotate((0, 90, 0))
    return (man ^ pin.rotate((0, 0, np.degrees(a))).translate(at)).volume()


def test_trellis_and_scroll_cast_are_open_and_have_their_wires():
    for case in NEW:
        metal = gallery.ring(**case)
        assert metal.is_watertight and len(metal.split()) == 1, case
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (case, rep['checks'])
        man = repair.to_manifold(metal)
        for k in range(case['count']):
            if case['style'] == 'trellis':                      # open diamond between crossings, metal at a crossing
                assert pin_volume(man, case, k, .5) < 1e-6, ('closed diamond', k)
                assert pin_volume(man, case, k + .5, .5) > 1e-4, ('no crossing', k)
            else:                                               # open between the two curls, the curl's side is metal
                assert pin_volume(man, case, k + .5, .55) < 1e-6, ('closed bay', k)
                assert pin_volume(man, case, k + .5 + gallery.CURL_OUT, .5) > 1e-4, ('no curl', k)


def refused(words: str, **kw):
    try:
        gallery.ring(**CASES[1] | kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {kw}')


def test_outside_the_range_it_says_why():
    refused('style', style='basket')
    refused('3 to 25 mm', top=(2.5, 2.5))
    refused('oval', top=(20.0, 6.0))
    refused('wire', wire=.4)
    refused('rail', rail=.5)
    refused('height', height=1.0)
    refused('use fewer', count=40)
    refused('use fewer', style='scroll', count=12, height=4.0)
    refused('use fewer', style='trellis', count=30)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
