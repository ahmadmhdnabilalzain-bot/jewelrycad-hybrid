"""A wall some machine could refuse is read twice, and the closer reading counts: rg230's .33 lip, about .27 mm2 of it,
was read as a .54 wall in five samplings of six.

    uv run python test_second_look.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np

import castability
import seats
from bench import machines


def tube(wall: float):
    """A thin round collar 1.5 high on a block."""
    ring = m3d.CrossSection.circle(1.25 + wall, 160) - m3d.CrossSection.circle(1.25, 160)
    return seats.manifold_to_trimesh(m3d.Manifold.cube((6, 6, 2), True) + ring.extrude(1.6).translate((0, 0, .9)))


def sampled(metal) -> dict:
    return castability.analyse(metal.triangles, kind='pendant', scale=1.0, karat=18)[1]


def test_a_thin_wall_that_the_first_sampling_saw_too_little_of_is_found():
    metal = tube(.33)
    field = sampled(metal)
    unlucky = dict(field, A=np.where(field['T'] < .45, field['A'] * .01, field['A']))     # too little of it seen
    assert machines.measure(unlucky)['wall']['mm'] > .45
    found = machines.measure(unlucky, metal)['wall']
    assert abs(found['mm'] - .33) < .02, found


def test_a_thin_wall_that_the_closer_look_does_not_find_does_not_stand():
    first = sampled(tube(.33))                                  # says .33, of metal that is .8 there
    assert machines.measure(first)['wall']['mm'] < .4
    found = machines.measure(first, tube(.8))['wall']
    assert found is None or found['mm'] > .45, found


def test_the_same_answer_whatever_order_the_faces_come_in():
    metal = tube(.33)
    read = []
    for k in range(4):
        shuffled = metal.copy()
        shuffled.faces = metal.faces[np.random.default_rng(k).permutation(len(metal.faces))]
        read.append(machines.measure(sampled(shuffled), shuffled)['wall']['mm'])
    assert max(read) - min(read) < .015 and abs(read[0] - .33) < .02, read


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
