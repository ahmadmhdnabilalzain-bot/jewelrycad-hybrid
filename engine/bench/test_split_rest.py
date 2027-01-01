"""Run: PYTHONPATH=engine python -P engine/bench/test_split_rest.py: a casting that already lies on its body is measured
there. The light bangle's halves lay within 0.005 mm and the search for a pose slid them 0.16 mm and refused them."""
import manifold3d as m3d
import numpy as np

import seats
from bench import split


def body():
    # a piece's size: 2000 sample points lie a millimetre apart on it, so "is it in place?" is asked of the skin
    return m3d.Manifold.cube((60, 20, 10), True) + m3d.Manifold.cylinder(15.0, 6.0, 6.0, 64).translate((20, 0, 0))


def drifting(call):
    """`call` with a search for the pose that lands 0.2 mm aside, whatever it is handed."""
    settled = split._settled
    aside = np.eye(4)
    aside[0, 3] = 0.2
    split._settled = lambda points, on, move: aside @ move
    try:
        return call()
    finally:
        split._settled = settled


def test_a_casting_that_lies_on_its_body_is_not_moved_off_it():
    cast = body() - m3d.Manifold.sphere(0.02, 32).translate((-30, 0, 0))       # a crumb of difference, under SHAPE_MM
    gone = drifting(lambda: split._differs(split._light(cast).subdivide(), split._light(body()), ()))
    assert gone[0] <= split.SHAPE_MM, gone[:2]


def test_another_shape_in_the_same_place_is_still_another_part():
    cast = body() + m3d.Manifold.cube((1, 1, 1), True).translate((-15, 0, 5.2))  # a boss the body has not
    gone = split._differs(split._light(cast), split._light(body()), ())
    assert gone[0] > split.SHAPE_MM, gone[:2]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
