"""Run: PYTHONPATH=. uv run python test_estimate.py"""
import math

import weight
from bench import estimate


def test_a_flat_band_is_its_section_round_the_finger():
    volume = 2.0 * 1.2 * math.pi * (17.3 + 1.2)
    assert math.isclose(estimate.band(17.3, 2.0, 1.2, '18k'), volume * weight.density('18k') / 1000)


def test_a_round_section_and_a_hollow_weigh_less():
    solid = estimate.band(17.3, 4.0, 2.0, '18k', section='round')
    assert math.isclose(solid, estimate.band(17.3, 4.0, 2.0, '18k') * math.pi / 4)
    assert estimate.tube(50.0, 6.0, 0.6, '18k') < estimate.tube(50.0, 6.0, 3.0, '18k')
    assert math.isclose(estimate.tube(50.0, 6.0, 3.0, '18k'), estimate.band(50.0, 6.0, 6.0, '18k', section='round'))


def test_a_section_that_cannot_be_is_refused():
    for bad in (lambda: estimate.band(17.3, 2.0, 1.2, '18k', section='oval?'), lambda: estimate.tube(50.0, 6.0, 4.0, '18k'),
                lambda: estimate.band(17.3, 0.0, 1.2, '18k')):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError('accepted')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
