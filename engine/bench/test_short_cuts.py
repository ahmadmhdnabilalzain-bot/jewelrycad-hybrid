"""Engraved cuts just under the area a reading needs are told, not lost. Run: PYTHONPATH=engine python engine/bench/test_short_cuts.py"""
import tempfile

import manifold3d as m3d
import numpy as np

import seats
from bench import checklist, cuts, machines


def engraved(long: float):
    """A plate with a V cut 70 degrees open, 0.15 deep (0.105 wide at half its depth), `long` mm long."""
    half = 0.15 * np.tan(np.radians(35))
    v = m3d.CrossSection([[(0.0, -0.15), (half * 1.4, 0.06), (-half * 1.4, 0.06)]]).extrude(long)
    cut = v.rotate((90, 0, 90)).translate((-long / 2, 0, 0))
    return seats.manifold_to_trimesh(m3d.Manifold.cube((3, 3, 1), True).translate((0, 0, -0.5)) - cut)


def test_a_cut_long_enough_is_read_and_one_just_short_of_it_is_told():
    for long, read, short in ((0.9, 1, 0), (0.55, 0, 1), (0.2, 0, 0)):      # walls 0.33, 0.20 and 0.07 mm2
        near: list = []
        found, _ = cuts.find(engraved(long), short=near)
        assert (len(found), len(near)) == (read, short), (long, found, near)
        for c in found + near:
            assert abs(c['mm'] - 0.105) < 0.015, c


def test_the_line_says_how_many_and_how_narrow():
    assert machines.short_line({'short_cuts': []}) == []
    line = machines.short_line({'short_cuts': [{'mm': 0.104, 'at': [1.0, 2.0, 3.0]}, {'mm': 0.2, 'at': [0, 0, 0]}]})
    assert len(line) == 1 and '2 engraved cuts' in line[0] and '0.10 mm' in line[0] and '[1.0, 2.0, 3.0]' in line[0], line


def test_a_piece_cast_in_parts_says_the_short_cuts_of_each_part():
    a = seats.trimesh_to_manifold(engraved(0.55))
    b = a.translate((3.2, 0, 0))
    order = checklist.Order('pendant', length_mm=6.2)
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(seats.manifold_to_trimesh(a + b), [], order, out, photo_stones=[],
                                 castings=(('left', seats.manifold_to_trimesh(a)), ('right', seats.manifold_to_trimesh(b))))
    told = [n for n in rep['notes'] if 'too short to be judged' in n]
    assert [n.split(':')[0] for n in told] == ['part left', 'part right'], (told, rep['failing'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
