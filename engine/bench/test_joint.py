"""A piece cast in parts and then soldered or laser welded: every part is a sound casting, they add up to the signed
piece, they touch, and a stone set before a part goes on is read without that part.

    PYTHONPATH=. uv run --no-sync python bench/test_joint.py        # from engine/, no pytest
"""
from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

import export
import seats
from bench import checklist, joint, setter
from bench.test_setter import D, TOP, _bead, _mesh, _plate, _stone


def _parts():
    """A band face with one bead-set stone and a lid on two posts over it, in two castings that meet on the post tops."""
    low = _plate((0.0,)) + sum((m3d.Manifold.cube((0.8, 0.8, 1.45), True).translate((x, 0, 0.67))
                                for x in (-1.3, 1.3)), m3d.Manifold())
    lid = m3d.Manifold.cube((3.4, 3.0, 0.8), True).translate((0, 0, 1.395 + 0.4))
    low -= lid
    return low, lid


def _named(low, lid):
    return (('ring', _mesh(low)), ('lid', _mesh(lid)))


def test_two_castings_that_meet_are_told_with_their_faces():
    low, lid = _parts()
    failing, notes = joint.check(_mesh(low + lid), _named(low, lid), 'soldered')
    assert not failing, failing
    assert any('2 faces' in n and 'ring to lid' in n for n in notes), notes


def test_what_does_not_join_is_refused():
    low, lid = _parts()
    failing, _ = joint.check(_mesh(low + lid), _named(low, lid.translate((0, 0, 0.3))), 'soldered')
    assert any('lid is joined to nothing' in f for f in failing), failing
    failing, _ = joint.check(_mesh(low + lid), _named(low, lid.translate((0, 0, -0.2))), 'soldered')
    assert any('overlap' in f for f in failing), failing
    failing, _ = joint.check(_mesh(low + lid), (('ring', _mesh(low)),), 'soldered')
    assert any('at least two' in f for f in failing), failing
    failing, _ = joint.check(_mesh(low + lid + _bead(0, 2.5, 1.0, 0.0)), _named(low, lid), 'soldered')
    assert any('do not add up' in f for f in failing), failing


def test_fitted_parts_need_not_touch_but_still_add_up():
    low, lid = _parts()
    apart = lid.translate((0, 0, 0.4))
    assert joint.check(_mesh(low + apart), _named(low, apart), 'assembled')[0] == []
    failing, _ = joint.check(_mesh(low + lid.translate((0, 0, -0.2))), _named(low, lid.translate((0, 0, -0.2))), 'assembled')
    assert any('overlap' in f for f in failing), failing


def test_a_stone_set_first_is_read_without_the_part_that_goes_on_after():
    low, lid = _parts()
    sent, parts = _mesh(low + lid), _named(low, lid)
    shut, _ = setter.problems(sent, [_stone()])
    assert shut, 'under the lid no setter gets in'
    stone = _stone(set_before='lid')
    assert joint.setter_room(sent, [stone], parts)[0] == []
    failing, _ = joint.setter_room(sent, [_stone(set_before='the moon')], parts)
    assert any("no part 'the moon'" in f for f in failing), failing


def test_the_order_takes_only_known_joints():
    try:
        checklist.Order('ring', joint='glued')
    except ValueError:
        return
    raise AssertionError('a glued joint was taken')


def test_the_sign_off_writes_every_part_and_says_the_joint():
    """A plain band with a flat top soldered on: signed with its two castings beside it, and the joint on the sheet."""
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    flat = m3d.Manifold.cube((8, 3.0, 20), True).translate((0, 0, 10))
    band = band - flat.translate((0, 0, 9.9))            # a flat seat at z 9.9
    top = m3d.Manifold.cube((5, 3.0, 1.2), True).translate((0, 0, 10.5))
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='two_part', joint='soldered')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + top), [], order, out, photo_stones=[],
                                 parts=(('band', _mesh(band)), ('top', _mesh(top))))
        assert not [f for f in rep['failing'] if f.startswith(('joint', 'part '))], rep['failing']
        assert {'stl_band', 'stl_top'} <= set(rep['files']) and all(Path(rep['files'][k]).is_file()
                                                                    for k in ('stl_band', 'stl_top')), rep['files']
        assert any(n.startswith('soldered: band to top') for n in rep['notes']), rep['notes']
        assert any('cast in 2 parts' in r for r in rep['remarks']), rep['remarks']


def test_a_part_no_machine_makes_is_refused_though_the_joined_piece_hides_it():
    """A 0.15 mm pin 3 mm long on the band that sits in a bore of the block over it: joined it is solid metal, cast alone it is a hair."""
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    band -= m3d.Manifold.cube((8, 3.0, 20), True).translate((0, 0, 19.9))
    pin = m3d.Manifold.cylinder(3.4, 0.075, 0.075, 32).translate((0, 0, 9.5))         # rooted in the band
    top = m3d.Manifold.cube((5, 3.0, 3.0), True).translate((0, 0, 11.4)) - pin
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='pinned', joint='soldered')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + pin + top), [], order, out, photo_stones=[],
                                 parts=(('band', _mesh(band + pin)), ('top', _mesh(top))))
    assert any(f.startswith('part band: machines:') for f in rep['failing']), rep['failing']
    assert not any(f.startswith(('machines:', 'joint')) for f in rep['failing']), rep['failing']
    assert set(rep['part_machines']) == {'band', 'top'}, rep.get('part_machines')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
