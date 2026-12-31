"""Draining is read on what is cast: a room shut only by another casting washes out, where the two are declared as
separate castings. Bodies not so declared are cast as they lie.  python -P test_drain_as_cast.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d

import seats
from bench import checklist
from cad.bracelets import model


def cup():
    """A block with a 6 mm room open at the top."""
    return m3d.Manifold.cube([9, 9, 5], True) - m3d.Manifold.cube([6, 6, 4], True).translate([0, 0, 1])


def lid():
    return m3d.Manifold.cube([9, 9, 1], True).translate([0, 0, 3.02])      # 0.02 above the rim, as a shut half sits


def drain_lines(parts, joint=None, apart=False):
    piece = model.Piece('cuff', parts, 9.0, 9.0)
    order = checklist.Order('bracelet', bodies=len(parts), bangle=True, length_mm=9.0, joint=joint)
    metal = seats.manifold_to_trimesh(m3d.Manifold.batch_boolean([m for _, m in parts], m3d.OpType.Add))
    with tempfile.TemporaryDirectory() as out:
        files = tuple((n, seats.manifold_to_trimesh(m)) for n, m in parts)
        rep = checklist.sign_off(metal, [], order, Path(out), [], assembly=piece, parts=files if joint else (),
                                 castings=files if apart else ())
    return [f for f in rep['failing'] if 'hollow.drain' in f]


def test_a_room_that_another_casting_shuts_is_not_called_undrained():
    assert drain_lines([('cup', cup()), ('lid', lid())], apart=True) == []


def test_the_same_two_not_declared_apart_are_cast_as_they_lie():
    assert drain_lines([('cup', cup()), ('lid', lid())])


def test_a_room_sealed_within_one_casting_is_still_refused():
    shut = cup() + m3d.Manifold.cube([9, 9, 1], True).translate([0, 0, 3.0])
    parts = [('box', shut), ('plate', lid().translate([20, 0, 0]))]
    assert drain_lines(parts)
    assert drain_lines(parts, apart=True)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
