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
from bench import closures, trace, versions, words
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
                         links=[('body', 'pin')], joints=[('body', 'pin', (1., 2., 3.))], castings=(('body',),),
                         bought=[{'item': 'pin', 'qty': 1}], notes=['solder'], heads={'claw'}, soldered=[('body', 'pin')],
                         hinges=[model.Hinge(J.Motion('rotate', (0, 1, 0), 0.0, 30.0, (1., 0., 0.)), ('pin',),
                                             pressed=(('pin', box),), mouth_at=(1., 2., 3.), mouth_mm=40.0)],
                         closures=[closures.Closure('clasp', ('pin',), path=(J.Motion('slide', (1, 0, 0), 0.0, 3.0),),
                                                    pressed=(('pin', box),), holds='undercut',
                                                    spring=closures.Spring('pin', (0., 0., 0.), (5., 0., 0.), (0, -1.0, 0), 'hardened',
                                                                           ('solder', 'harden', 'polish'), (5.0, .4)),
                                                    thread=closures.Thread('pin', None, .5, (0., 0., 0.), (0, 0, 1.0)),
                                                    touch=((1., 0., 0.), (0, 1.0, 0)), catch=((0., 0., 0.), (1., 1., 1.)),
                                                    filed=.1, pin=('pin', (1.0, 0, 0)), free=(('body', 'pin'),),
                                                    pose=(('pin', ((1.0, 0, 0, 9.0), (0, 1.0, 0, 0), (0, 0, 1.0, 0), (0, 0, 0, 1.0))),))],
                         pins=[closures.Pin('pin', (0, 0, 1.0), 'out', 'clasp', 'body')])
    return Piece(metal, [gem], checklist.Order('ring', inner_diameter_mm=17.0, design='x', closed_by=(('f', 'lasered'),)),
                 camera.facing((100, 100), .1, (50, 50)), [ReadStones('accent', 'round', 1, 1.0)],
                 findings=(('f', metal),), assembly=linked, fills=(('onyx', metal),), plated=(('rhodium', metal),),
                 poses=(np.eye(4),), as_set=metal.copy(), remarks=('set the stone',), built=(('a', 1),),
                 element_metal=(('a', metal),), parts=(('solder me', metal),),
                 castings=(('cast me', metal.copy().apply_translation((0, 0, 7)), 2, (('groove', metal.copy()),)),), words=(words.Words('AB', 'engraved', .3, trace.Flat(1.0)),), shut_mm=2.0)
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
        assert p == closures.Pin('pin', (0.0, 0.0, 1.0), 'out', 'clasp', 'body'), p
        assert c.free == (('body', 'pin'),), c.free
        assert c.pose == (('pin', ((1.0, 0.0, 0.0, 9.0), (0.0, 1.0, 0.0, 0.0), (0.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 1.0))),), c.pose


def _crossed(d: Path, build: str):
    (d / 'build.py').write_text(build)
    Image.new('RGBA', (100, 100)).save(d / 'blank.png')
    handover.pack(d / 'build.py', d / 'blank.png', d)
    return handover.unpack(d, (100, 100))


def test_the_castings_cross_as_they_were_and_a_bad_or_lost_one_stops():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        piece = _crossed(d, BUILD)
        assert piece.order.closed_by == (('f', 'lasered'),), piece.order.closed_by
        (name, mesh, times, added), = piece.castings
        assert (name, times, [what for what, _ in added]) == ('cast me', 2, ['groove']), piece.castings
        assert np.allclose(mesh.bounds, piece.metal.bounds + (0, 0, 7)) and np.allclose(added[0][1].bounds, piece.metal.bounds)
        packed = json.loads((d / 'piece.json').read_text())
        with np.load(d / 'solids.npz') as data:
            meshes = dict(data)
        row = packed['castings'][0]
        bad = [[row | {'name': '../x'}], [row | {'name': ''}], [row | {'name': 'x' * 200}], [row | {'times': 0}],
               [row | {'times': 1.5}], [row | {'times': True}], 'as cast', [row] * 500]
        for wrong in [None, *bad]:
            (d / 'piece.json').write_text(json.dumps({k: v for k, v in packed.items() if k != 'castings'} if wrong is None
                                                     else packed | {'castings': wrong}))
            try:
                handover.unpack(d, (100, 100))
            except (KeyError, ValueError) as e:
                assert 'casting' in str(e), (wrong, e)
            else:
                raise AssertionError(f'read: {str(wrong)[:80]}')
        (d / 'piece.json').write_text(json.dumps(packed))
        for spoil in (lambda m: {k: v for k, v in m.items() if not k.startswith('casting_0.')},          # lost
                      lambda m: m | {'casting_0.f': m['casting_0.f'][:-1]}):                             # open
            np.savez(d / 'solids.npz', **spoil(meshes))
            try:
                handover.unpack(d, (100, 100))
            except (KeyError, ValueError) as e:
                assert 'casting' in str(e), e
            else:
                raise AssertionError('a lost or open casting was read')


def test_the_crossed_piece_is_delivered_in_parts():
    two = BUILD.split('def build(')[0] + '''def build(photo, light=False):
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 128, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 128, True).rotate((90, 0, 0)) - hole
    top = m3d.Manifold.cube((3, 3, 1.5), True).translate((0, 0, 10.9))
    band -= top
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='x', joint='soldered')
    mesh = seats.manifold_to_trimesh
    return Piece(mesh(band + top), [], order, camera.facing((100, 100), .1, (50, 50)), [],
                 castings=(('band', mesh(band)), ('top', mesh(top))))
'''
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        piece = _crossed(d, two)
        assert [c[0] for c in piece.castings] == ['band', 'top']
        versions.standard(piece, d / 'out')
        names = sorted(p.name for p in (d / 'out').rglob('*.stl'))
        assert sum(' PART ' in n and ' OF 2 ' in n for n in names) == 2, names
        assert _crossed(d, two.replace("castings=(('band', mesh(band)), ('top', mesh(top))))", "castings='as built')")
                        ).castings == 'as built'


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


def test_a_declared_metal_crosses_and_a_steel_spring_is_not_gold_on_the_far_side():
    steel = "findings=(('f', metal), ('spring', metal.copy())),"
    build = BUILD.replace("findings=(('f', metal),),", steel)
    build = build.replace("    return Piece(metal, [gem]", "    sprung = metal.copy()\n    sprung.metadata['metal'] = 'steel'\n"
                          "    return Piece(metal, [gem]").replace("('spring', metal.copy())", "('spring', sprung)")
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        piece = _crossed(d, build)
        said = {name: mesh.metadata.get('metal') for name, mesh in piece.findings}
        assert said == {'f': None, 'spring': 'steel'}, said
        packed = json.loads((d / 'piece.json').read_text())
        for wrong in ({'findings_1': 'unobtainium'}, {'findings_1': 7}, {'findings_9': 'steel'}, 'steel'):
            (d / 'piece.json').write_text(json.dumps(packed | {'metals': wrong}))
            try:
                handover.unpack(d, (100, 100))
            except ValueError as e:
                assert 'metal' in str(e), e
            else:
                raise AssertionError(f'{wrong!r} was read as a declared metal')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
