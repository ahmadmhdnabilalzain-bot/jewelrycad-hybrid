"""Run from engine/: PYTHONPATH=. uv run --no-sync python test_handover_fields.py"""
import json
import tempfile
from dataclasses import MISSING, fields
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image

import seats
from bench import closures, trace, words
from bench.piece import Piece
from cad.bracelets import model
from jeweller import handover

# every field of a Piece and of its assembly set to something that is not its default
BUILD = '''
import numpy as np, trimesh, manifold3d as m3d
import export, seats
from bench import camera, checklist, closures, trace, words
from bench.piece import Piece
from cad.bracelets import model
from final_check import ReadStones
import joints as J

def build(photo, light=False):
    box = m3d.Manifold.cube((4, 4, 2), True)
    metal = seats.manifold_to_trimesh(box)
    gem = export.Stone('round', (1.0,), (0, 0, 1), (0, 0, 1), 'pave')
    linked = model.Piece('bangle', [('body', box)], 60.0, 60.0, hardware=[('pin', box.translate((9, 0, 0)))],
                         links=[('body', 'pin')], joints=[('body', 'pin', (1., 2., 3.))],
                         bought=[{'item': 'pin', 'qty': 1}], notes=['solder'], heads={'claw'},
                         hinges=[model.Hinge(J.Motion('rotate', (0, 1, 0), 0.0, 30.0, (1., 0., 0.)), ('pin',),
                                             pressed=(('pin', box),), mouth_at=(1., 2., 3.), mouth_mm=40.0)],
                         closures=[closures.Closure('clasp', ('pin',), path=(J.Motion('slide', (1, 0, 0), 0.0, 3.0),),
                                                    pressed=(('pin', box),), holds='undercut',
                                                    spring=closures.Spring('pin', (0., 0., 0.), (5., 0., 0.), (0, -1.0, 0), 'hardened',
                                                                           ('solder', 'harden', 'polish'), (5.0, .4)),
                                                    thread=closures.Thread('pin', None, .5, (0., 0., 0.), (0, 0, 1.0)),
                                                    touch=((1., 0., 0.), (0, 1.0, 0)), catch=((0., 0., 0.), (1., 1., 1.)),
                                                    filed=.1, pin=('pin', (1.0, 0, 0)))],
                         pins=[closures.Pin('pin', (0, 0, 1.0), 'out')])
    return Piece(metal, [gem], checklist.Order('ring', inner_diameter_mm=17.0, design='x'),
                 camera.facing((100, 100), .1, (50, 50)), [ReadStones('accent', 'round', 1, 1.0)],
                 findings=(('f', metal),), assembly=linked, fills=(('onyx', metal),), plated=(('rhodium', metal),),
                 poses=(np.eye(4),), as_set=metal.copy(), remarks=('set the stone',), built=(('a', 1),),
                 element_metal=(('a', metal),), parts=(('solder me', metal),), words=(words.Words('AB', 'engraved', .3, trace.Flat(1.0)),), shut_mm=2.0)
'''


def test_every_field_of_a_piece_crosses_or_is_named_as_staying():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(BUILD)
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        handover.pack(d / 'build.py', d / 'blank.png', d)
        piece = handover.unpack(d, (100, 100))
    for prefix, kind, got in (('', Piece, piece), ('assembly.', model.Piece, piece.assembly)):
        for f in fields(kind):
            name = prefix + f.name
            if name in handover.STAYS_BEHIND:
                continue
            value = getattr(got, f.name)
            default = f.default if f.default is not MISSING else f.default_factory() if f.default_factory is not MISSING else MISSING
            empty = default is not MISSING and not isinstance(value, np.ndarray) and value == default
            assert not empty, (f'{name} did not cross: set it in this test and pack it in jeweller/handover.py, '
                               'or name it in STAYS_BEHIND with the reason')


def test_words_links_and_as_set_cross_as_they_were_and_losing_one_stops():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(BUILD.replace('as_set=metal.copy()', 'as_set=metal.copy().apply_translation((0, 0, .25))'))
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        handover.pack(d / 'build.py', d / 'blank.png', d)
        piece = handover.unpack(d, (100, 100))
        assert piece.words == (words.Words('AB', 'engraved', .3, trace.Flat(1.0)),), piece.words
        assert piece.assembly.links == [('body', 'pin')], piece.assembly.links
        assert piece.assembly.joints == [('body', 'pin', (1.0, 2.0, 3.0))], piece.assembly.joints
        assert np.allclose(piece.as_set.bounds, piece.metal.bounds + (0, 0, .25)), piece.as_set.bounds
        packed = json.loads((d / 'piece.json').read_text())
        for lost in ('words', 'as_set', 'seats', 'assembly'):          # a packer that drops one cannot be read
            (d / 'piece.json').write_text(json.dumps({k: v for k, v in packed.items() if k != lost}))
            try:
                handover.unpack(d, (100, 100))
            except KeyError as e:
                assert lost in str(e), e
            else:
                raise AssertionError(f'a piece packed without its {lost} was read')


def test_what_a_closure_declares_crosses_as_it_was():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(BUILD)
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        handover.pack(d / 'build.py', d / 'blank.png', d)
        linked = handover.unpack(d, (100, 100)).assembly
        (c,), (p,) = linked.closures, linked.pins
        (name, pressed), = c.pressed
        assert (name, round(pressed.volume(), 3)) == ('pin', 32.0), (name, pressed.volume())
        assert c.spring == closures.Spring('pin', (0.0, 0.0, 0.0), (5.0, 0.0, 0.0), (0.0, -1.0, 0.0), 'hardened',
                                           ('solder', 'harden', 'polish'), (5.0, 0.4)), c.spring
        assert c.thread == closures.Thread('pin', None, 0.5, (0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), c.thread
        assert (c.moves, c.filed, c.pin, c.touch, c.catch) == (('pin',), 0.1, ('pin', (1.0, 0.0, 0.0)),
            ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))), c
        assert [(m.kind, m.hi) for m in c.path] == [('slide', 3.0)], c.path
        assert p == closures.Pin('pin', (0.0, 0.0, 1.0), 'out'), p


def test_a_build_that_drops_the_setting_record_does_not_leave_the_sandbox():
    cut = ('def build(photo, light=False):\n    box = m3d.Manifold.cube((4, 4, 2), True)\n'
           "    box -= seats.tag_seat(m3d.Manifold.cylinder(2, .5, .5, 32), 'round', 'round', 1.0, 1.0)\n")
    kept = BUILD.replace('def build(photo, light=False):\n    box = m3d.Manifold.cube((4, 4, 2), True)\n', cut)
    assert kept != BUILD
    lost = kept.replace('metal = seats.manifold_to_trimesh(box)',
                        'metal = trimesh.Trimesh(*(lambda t: (t.vertices, t.faces))(seats.manifold_to_trimesh(box)), process=False)')
    lost = lost.replace(
        "model.Piece('bangle', [('body', box)]", "model.Piece('bangle', [('body', m3d.Manifold.cube((4, 4, 2), True))]")
    lost = lost.replace('as_set=metal.copy()', 'as_set=None')
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        (d / 'build.py').write_text(kept)
        handover.pack(d / 'build.py', d / 'blank.png', d)
        assert handover.unpack(d, (100, 100)).metal.metadata['seats'], 'the control build kept no record'
        (d / 'build.py').write_text(lost)
        try:
            handover.pack(d / 'build.py', d / 'blank.png', d)
        except ValueError as e:
            assert 'setting record lost' in str(e), e
        else:
            raise AssertionError('a lost setting record was packed')


def test_a_build_with_its_own_dataclass_is_packed():
    own = 'from __future__ import annotations\nfrom dataclasses import dataclass\n@dataclass\nclass Wire:\n    mm: float = 1.0\n'
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / 'build.py').write_text(own + BUILD)
        Image.new('RGBA', (100, 100)).save(d / 'blank.png')
        handover.pack(d / 'build.py', d / 'blank.png', d)
        assert handover.unpack(d, (100, 100)).stones


def test_joined_bodies_keep_their_seat_records_and_their_geometry():
    cut = seats.tag_seat(m3d.Manifold.cylinder(2, .5, .5, 32), 'round', 'round', 1.0, 1.0)
    one = seats.manifold_to_trimesh(m3d.Manifold.cube((4, 4, 2), True) - cut)
    moves = [(-3, 0, 0), (3, 1, 0)]
    plain = trimesh.util.concatenate([one.copy().apply_translation(m) for m in moves])
    got = seats.join([(one, m) for m in moves])
    assert np.array_equal(got.vertices, plain.vertices) and np.array_equal(got.faces, plain.faces), 'the design moved'
    was = one.metadata['seats'][0][1][:, 3]
    assert [tuple(pose[:, 3] - was) for _, pose in got.metadata['seats']] == moves, got.metadata['seats']


def test_a_font_or_chart_from_outside_is_refused():
    for bad in ({'font': '../../etc/passwd'}, {'chart': ['Shell', 1.0]}, {'mode': 'glued'}, {'height': float('nan')}):
        row = {'text': 'AB', 'mode': 'engraved', 'height': .3, 'chart': ['Flat', 1.0], 'at': [0, 0], 'font': 'naskh',
               'mirror': False} | bad
        try:
            handover._words([row])
        except ValueError as e:
            assert 'words' in str(e), e
        else:
            raise AssertionError(bad)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
