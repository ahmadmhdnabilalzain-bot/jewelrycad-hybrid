"""bench.prism (sheets with openings) and bench.views (cameras and sizes from several photos).
Run: python engine/test_bench_prism_views.py"""
import numpy as np

from bench import forms
from bench.camera import Camera
from bench.prism import Prism
from bench.views import View, fit_views

SQUARE = [(-4, -4), (4, -4), (4, 4), (-4, 4)]
HOLE = [(-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)]


def _refusal(call) -> str:
    try:
        call()
    except ValueError as e:
        return str(e)
    raise AssertionError('not refused')


def test_a_pierced_sheet_is_one_closed_solid_of_its_own_volume():
    metal = forms.solid([forms.Stroke(Prism(SQUARE, 0, 1.2, holes=(HOLE,), round=.15))], step=.08)
    assert metal.is_watertight
    assert abs(metal.volume / ((64 - 9) * 1.2) - 1) < .03
    assert np.allclose(np.ptp(metal.bounds, 0), [8, 8, 1.2], atol=.08)
    assert not metal.contains([[0, 0, .6]])[0] and metal.contains([[2.8, 0, .6]])[0]


def test_a_sheet_thinner_than_its_rounded_edges_is_refused():
    assert 'thick' in _refusal(lambda: Prism(SQUARE, 0, .2, round=.2))


def _places(p):
    a, c, h = p
    return {'r': (a, 0, h), 'l': (-a, 0, h), 'n': (a / 2, -c, h), 'f': (-a / 2, c, h), 'e': (a / 2, c, h),
            'w': (-a / 2, -c, h), 'u': (0, -c, h - 2), 'b': (0, 0, -h)}


def test_sizes_and_cameras_come_back_from_two_photos():
    truth = np.array([12.0, 10.0, 11.0])
    seen = {}
    for name, towards, right in (('top', (0, .35, .94), (1, 0, 0)), ('side', (0, -.9, .44), (1, 0, 0))):
        rot = View(1000, 900, {}, towards, right).start()
        cam = Camera(rot, 150, 150 * 30, 500, 450, 1000, 900)
        px = {k: tuple(cam.project(v)[0]) for k, v in _places(truth).items()}
        seen[name] = View(1000, 900, px, towards=(towards[0] + .1, towards[1], towards[2]), right=right)
    p, cams, miss = fit_views(_places, [10, 8, 9], seen, priors=lambda p: [(2 * p[0] - 24) / .5])
    assert np.allclose(p, truth, atol=.25), p
    assert max(max(m.values()) for m in miss.values()) < .15
    assert cams['side'].towards_viewer[1] < 0


def test_a_place_that_is_not_known_is_named():
    view = View(100, 100, {'x': (1, 1)}, (0, 0, 1), (1, 0, 0))
    assert 'no place named x' in _refusal(lambda: fit_views(_places, [1, 1, 1], {'v': view}))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
