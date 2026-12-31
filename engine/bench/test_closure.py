"""What keeps it shut and how it opens, on plain made-up boxes.  python -P test_closure.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d

import joints as J
from bench import checklist, closure
from cad.bracelets import model


def cube(x, y, z, at):
    return m3d.Manifold.cube([x, y, z]).translate(list(at))


def socket():
    """A tube along x, 4 x 2 inside, with a window in its roof: the tongue's nib drops into it."""
    return cube(10, 6, 4, (0, -3, -2)) - cube(9, 4, 2, (-0.5, -2, -1)) - cube(2, 2, 2, (4, -1, 0.5))


def tongue(nib=0.3):
    """The tongue, drawn out toward -x, its nib standing `nib` above the flat, up into the window."""
    bar = cube(8, 3.8, 0.8, (-2, -1.9, -0.9))
    return bar + cube(1.6, 1.6, 1.15 + nib, (4.2, -0.8, -0.15)) if nib else bar


def clasp(nib=0.3, spring=(8.0, 0.4, 'hard'), **kw):
    return model.Closure('clasp', ('tongue',), J.Motion('slide', (-1, 0, 0), 0.0, 9.0),
                         catch=((4.0, -1.0, -0.15), (6.0, 1.0, 2.0)), give=(0, 0, -1), spring=spring, **kw)


def said(tongue_solid, c, karat=18, kind='line', stones=()):
    piece = model.Piece(kind, [('socket', socket()), ('tongue', tongue_solid)], 1, 1, closures=[c] if c else [],
                        stones=list(stones))
    return checklist.closure_failures(piece, karat)[0]


def test_a_nib_behind_a_window_passes():
    assert said(tongue(0.3), clasp(0.3)) == []


def test_planted_faults_are_refused():
    assert 'nothing it snaps behind' in ' '.join(said(tongue(0), clasp(0))) or 'no metal' in ' '.join(said(tongue(0), clasp(0)))
    assert 'gone after polishing' in ' '.join(said(tongue(0.05), clasp()))
    assert 'spring gives' in ' '.join(said(tongue(0.3), clasp(spring=(2.0, 0.4, 'cast'))))
    assert 'one solid' in ' '.join(said(tongue(0.3) + cube(1, 1, 1, (0, 1.5, -1)), clasp()))
    assert 'no spring in 22k' in ' '.join(said(tongue(0.3), clasp(), karat=22))


def test_a_clasp_that_declares_nothing_is_not_signed():
    assert 'declares no closure' in ' '.join(said(tongue(), None, kind='bangle_hinged'))
    piece = model.Piece('tennis', [('clasp_box', socket()), ('clasp_tongue', tongue())], 1, 1)
    assert 'declares no closure' in ' '.join(checklist.closure_failures(piece, 18)[0])
    assert checklist.closure_failures(model.Piece('tennis', [('link_01', socket())], 1, 1), 18) == ([], [])


def pinned(balls):
    """Two knuckles and a pin along z; balls: the pin has one fused on each end, as two judges found."""
    bore = m3d.Manifold.cylinder(12, 0.6, 0.6, 48).translate([0, 0, -6])
    low = cube(3, 3, 2, (-1.5, -1.5, -2.05)) + cube(6, 1, 2, (1.0, -0.5, -2.05)) - bore
    high = cube(3, 3, 2, (-1.5, -1.5, 0.05)) + cube(6, 1, 2, (-7.0, -0.5, 0.05)) - bore
    pin = m3d.Manifold.cylinder(5, 0.5, 0.5, 48).translate([0, 0, -2.5])
    if balls:
        pin += m3d.Manifold.sphere(0.9, 48).translate([0, 0, -2.9]) + m3d.Manifold.sphere(0.9, 48).translate([0, 0, 2.9])
    piece = model.Piece('line', [('low', low), ('high', high)], 1, 1, hardware=[('pin', pin)], closures=[
        model.Closure('clasp pin', ('high',), J.Motion('slide', (-1, 0, 0), 0.0, 8.0), pin=('pin', (0, 0, 1)))])
    return checklist.closure_failures(piece, 18)[0]


def test_a_pin_that_cannot_be_put_in_is_refused():
    assert pinned(False) == []
    assert 'cannot be drawn out or put in' in ' '.join(pinned(True))


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
