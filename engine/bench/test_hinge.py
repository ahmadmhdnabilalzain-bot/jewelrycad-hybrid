"""A hinged piece is turned about its pin as far as it says it opens: the halves must not meet on the way.

    PYTHONPATH=. uv run --no-sync python bench/test_hinge.py        # from engine/, no pytest
"""
from __future__ import annotations

from dataclasses import replace

import manifold3d as m3d

import joints as J
from bench import checklist, hinge
from cad.bracelets import model


def _box(lo, hi) -> m3d.Manifold:
    return m3d.Manifold.cube([b - a for a, b in zip(lo, hi)]).translate(lo)


def _ring(extra: m3d.Manifold | None = None) -> model.Piece:
    """A square frame in the XZ plane, cut in two: the right half turns about a pin (along Y) at the outer edge of the bottom middle."""
    pin = m3d.Manifold.cylinder(6, 0.5, 0.5, 48, True).rotate((90, 0, 0)).translate((0, 0, -1.5))
    bore = m3d.Manifold.cylinder(8, 0.6, 0.6, 48, True).rotate((90, 0, 0)).translate((0, 0, -1.5))
    left = _box((-12, -2, -1.5), (-0.1, 2, 1.5)) + _box((-12, -2, 0), (-9, 2, 20)) + _box((-12, -2, 17), (-0.2, 2, 20)) - bore
    right = _box((0.1, -2, -1.5), (12, 2, 1.5)) + _box((9, -2, 0), (12, 2, 20)) + _box((0.2, -2, 17), (12, 2, 20)) - bore
    if extra is not None:
        right += extra
    return model.Piece('bangle_hinged', [('left', left), ('right', right)], 0.0, 0.0, hardware=[('pin', pin)],
                       links=[('left', 'pin'), ('left', 'right')])


def _hinge(**more) -> model.Hinge:
    return model.Hinge(J.Motion('rotate', (0, 1, 0), 0.0, 40.0, (0, 0, -1.5)), ('right',), **more)


def test_a_hoop_that_swings_free_passes_and_says_how_far():
    failing, notes = hinge.check(_ring(), _hinge(mouth_at=(0, 0, 18.5), mouth_mm=8.0))
    assert not failing and '40 degrees' in notes[0] and 'mouth' in notes[0], (failing, notes)


def test_halves_that_meet_on_the_way_are_refused_with_the_angle():
    """A lip of the right half under the left top arm: it rises into it after a few degrees."""
    jam = _ring(_box((-4, -1, 15.5), (1.3, 1, 16.95)) + _box((0.3, -1, 16.5), (1.3, 1, 17.5)))
    failing, _ = hinge.check(jam, _hinge())
    assert len(failing) == 1 and 'jams' in failing[0] and 'degrees' in failing[0], failing
    way = replace(_hinge(), motion=J.Motion('rotate', (0, -1, 0), 0.0, 40.0, (0, 0, -1.5)))
    assert hinge.check(_ring(), way)[0], 'turned the wrong way the halves run into each other at once'


def test_a_mouth_too_narrow_for_the_wearer_is_refused():
    failing, _ = hinge.check(_ring(), _hinge(mouth_at=(0, 0, 18.5), mouth_mm=40.0))
    assert any('mouth' in f for f in failing), failing


def test_halves_that_touch_when_shut_and_a_missing_name_are_refused():
    failing, _ = hinge.check(_ring(_box((-1, -1, 17), (0.5, 1, 20))), _hinge())
    assert any('shut' in f for f in failing), failing
    failing, _ = hinge.check(_ring(), replace(_hinge(), moves=('lid',)))
    assert any("no part 'lid'" in f for f in failing), failing


def test_a_hinge_that_turns_nothing_cannot_pass_the_piece():
    """A declaration comes from the build's own script: no opening named, or nothing left standing, proves nothing."""
    for empty in (replace(_hinge(), motion=J.Motion('rotate', (0, 1, 0), 0.0, 0.0)), replace(_hinge(), moves=()),
                  replace(_hinge(), removed=('left', 'pin'))):
        assert hinge.check(_ring(), empty)[0], empty


def test_a_hinged_piece_that_declares_no_hinge_is_not_signed():
    order = checklist.Order('bracelet', bodies=2, bangle=True, length_mm=160.0)
    said = checklist.assembly_failures(order, _ring())
    assert any(f.startswith('hinge:') and 'not turned' in f for f in said), said
    declared = _ring()
    declared.hinges = [_hinge()]
    assert not [f for f in checklist.assembly_failures(order, declared) if f.startswith('hinge')]


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
