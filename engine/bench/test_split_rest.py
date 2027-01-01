"""Run: PYTHONPATH=engine python -P engine/bench/test_split_rest.py: a casting that already lies on its body is measured
there. The light bangle's halves lay within 0.005 mm and the search for a pose slid them 0.16 mm and refused them."""
import manifold3d as m3d
import numpy as np
import trimesh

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


def test_a_film_the_cut_left_in_the_air_is_no_part_of_the_casting():
    """Cutting the light bangle's castings left flat double faces in the open mouths; the sign-off read them as walls."""
    real = seats.manifold_to_trimesh(body() + m3d.Manifold.cube((0.3, 0.3, 0.3), True).translate((0, 0, 30)))
    film = trimesh.Trimesh([[-10, 0, 15], [-9, 0, 15], [-10, 1, 15], [-10, 0, 15.00001]],       # a hair thick
                           [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]], process=False)
    dirty = trimesh.util.concatenate([real, film])
    assert len(seats.trimesh_to_manifold(dirty).decompose()) == 3, 'the film was not planted'
    clean = split._without_films(dirty)
    assert clean.area < real.area + 0.01, 'the film is still there'
    kept = sorted(q.volume() for q in seats.trimesh_to_manifold(clean).decompose())
    assert len(kept) == 2 and abs(kept[0] - 0.027) < 1e-4, ('a small real part was dropped', kept)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
