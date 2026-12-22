"""engine/bench/heights.py: heights and widths worked out by hand, errors by name, one body on a ring.

    python test_bench_heights.py           # from engine/, no Blender, no network
"""
from __future__ import annotations

import resource

import numpy as np

import seats
from bench import heights as H
from bench import relief, wires
from bench.trace import Finger, Flat

SQUARE = [(-2, -2), (2, -2), (2, 2), (-2, 2)]


def sheet(half: float = 3.0, cell: float = 0.05) -> H.Sheet:
    return H.Sheet((-half, -half, half, half), cell)


def at(s: H.Sheet, *places) -> np.ndarray:
    return s.height(np.array(places, float))


def near(got, want, tol: float = 2e-3) -> None:
    assert np.allclose(got, want, atol=tol), (np.round(got, 4).tolist(), want)


def raises(word, f, *a, **k) -> None:
    try:
        f(*a, **k)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError(f'{word!r} was expected')


def test_a_cushion_rises_from_its_outline():
    s = sheet()
    H.plump(s, SQUARE, height=.5, rise=1)
    # on the outline 0, half way up the rise sqrt(1 - .5^2), level from 1 mm inside, nothing outside
    near(at(s, (2, 0), (1.5, 0), (1, 0), (0, 0), (2.5, 0)), [0, .5 * np.sqrt(.75), .5, .5, 0])


def test_the_higher_form_shows_and_a_blend_fills_the_valley():
    s = sheet()
    H.plump(s, SQUARE, .2, 1)
    H.plump(s, SQUARE, .5, 1)
    near(at(s, (0, 0)), [.5])
    H.plump(s, SQUARE, .5, 1, blend=.2)
    near(at(s, (0, 0), (2.5, 0)), [.55, 0])              # equal heights: blend / 4 higher, the ground untouched


def test_a_ribbon_has_its_width_and_its_heights():
    s = sheet()
    H.ribbon(s, [(-2, 0), (2, 0)], width=1, height=.4)
    near(at(s, (0, 0), (0, .25), (0, .5), (0, .8), (2.25, 0)), [.4, .4 * np.sqrt(.75), 0, 0, .4 * np.sqrt(.75)])
    taper = sheet()
    H.ribbon(taper, [(-2, 0), (2, 0)], width=[.4, 1.2], height=[.2, .6], smooth=None)
    near(at(taper, (0, 0), (0, .2), (0, .4)), [.4, .4 * np.sqrt(.75), 0])          # half way: .8 wide, .4 high


def test_a_ribbon_rides_over_or_cuts_in():
    s = sheet()
    H.plump(s, SQUARE, .5, .5)
    H.ribbon(s, [(-2, 0), (2, 0)], .6, .2, on_top=True)
    near(at(s, (0, 0), (0, 1)), [.7, .5])
    H.ribbon(s, [(0, -2), (0, 2)], .6, -.3)
    near(at(s, (0, 1), (0, 0)), [.2, .4])


def test_a_button_is_an_oval_at_its_angle():
    s = sheet()
    H.button(s, (0, 0), 2, 1, .6, angle=90)
    near(at(s, (0, 0), (0, 1), (.5, 0), (0, 2), (1, 0)), [.6, .6 * np.sqrt(.75), .6 * np.sqrt(.75), 0, 0])
    H.button(s, (0, 0), .5, .5, -.2)
    near(at(s, (0, 0)), [.4])


def test_ribs_close_the_ends_and_the_floor_lies_between():
    s = sheet()
    H.ribbed_groove(s, [(-2, 0), (2, 0)], width=1, depth=.3, pitch=1, wall=.25)
    near(at(s, (-2, 0), (-1, 0), (-1.5, 0), (-1.5, .375), (-1.5, .6)), [0, 0, -.3, -.15, 0])


def test_scales_stand_highest_at_their_tips():
    s = sheet()
    H.scales(s, SQUARE, row=.8, width=1, height=.4)          # tips point to +v, one of them at (0, 0)
    near(at(s, (0, 0), (0, -.4), (0, -.8), (.5, .8), (2.5, 0)), [.4, .3, .2, .4, 0])


def test_ruling_leaves_the_forms_alone():
    s = sheet()
    H.button(s, (0, 0), .5, .5, .3)
    H.ruling(s, SQUARE, pitch=.5, depth=.1)
    near(at(s, (1, .5), (1, .75), (1, .625), (0, 0), (2.5, .5)), [-.1, 0, -.05, .3, 0])


def test_the_picture_of_the_picture():
    s = sheet()
    H.button(s, (0, 0), 1, 1, .5)
    im = np.asarray(H.shade(s, clock=12, above_deg=30), float)
    assert im.shape == s.h.shape
    mid = im.shape[0] // 2
    assert im[mid - 14, mid] > im[mid + 14, mid] + 20, 'the side that faces the lamp (+v, up) is the brighter one'


def test_errors_name_the_problem():
    s = sheet()
    raises('s1 > s0', H.Sheet, (1, 0, 0, 1))
    raises('in mm', H.Sheet, (0, 0, 500, 500))
    raises('cell', H.Sheet, (0, 0, 1, 1), 0)
    raises('off the sheet', H.button, s, (9, 9), 1, 1, .2)
    raises('rise', H.plump, s, SQUARE, .5, 0)
    raises('crosses itself', H.plump, s, [(0, 0), (1, 1), (1, 0), (0, 1)], .5, .2)
    raises('at least two', H.ribbon, s, [(0, 0)], .5, .2)
    raises('twice', H.ribbon, s, [(0, 0), (0, 0), (1, 0)], .5, .2)
    raises('values of width', H.ribbon, s, [(0, 0), (1, 0)], [.5, .5, .5], .2)
    raises('all raised', H.ribbon, s, [(0, 0), (1, 0)], .5, [.2, -.2])
    raises('wall', H.ribbed_groove, s, [(0, 0), (1, 0)], .4, .2, .3, .3)
    H.ruling(s, SQUARE, .5, .2)
    raises('ground', H.solid, s, Flat(), SQUARE, ground=.1)
    raises('runs off', H.solid, s, Flat(), [(-4, -1), (1, -1), (1, 1)], ground=.3)
    assert np.isclose(s.h.min(), -.2)


def test_a_picture_goes_onto_a_ring():
    chart, bore = Finger(10), 17.0
    s = sheet(2.5)
    H.button(s, (0, 0), 1.2, 1.2, .5)
    H.ribbon(s, [(-1.5, -1.3), (1.5, -1.3)], .6, -.2)
    body = H.solid(s, chart, SQUARE, ground=.3, step=.05)
    band = seats.trimesh_to_manifold(wires.solid(Finger(10), [], wires.RingBand(bore, 5, 1.5), step=.1))
    ring = seats.manifold_to_trimesh(band + seats.trimesh_to_manifold(body))
    assert ring.is_watertight and len(seats.trimesh_to_manifold(ring).decompose()) == 1
    got = relief.skin_height(ring, chart, [(0, 0), (0, -1.3), (-1.7, 1)])
    near(got, [.8, .1, .3], tol=.015)                        # ground + boss, ground - groove, ground


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
    print(f'{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB peak')
