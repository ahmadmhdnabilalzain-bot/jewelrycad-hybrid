"""Must a finished model be more than one casting, why, where is it cut, and is one casting refused when it must be split.

    PYTHONPATH=. uv run --no-sync python bench/test_split.py        # from engine/, no pytest
"""
from __future__ import annotations

import csv
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
from PIL import Image
import trimesh

import export
import handed_over
import seats
import weight
from bench import checklist, joint, machines, split, versions
from bench import piece as bench_piece
from cad.bracelets import model
from joints import check as gate


def _mesh(m):
    return seats.manifold_to_trimesh(m)


def _box(w, d, h, at=(0, 0, 0)):
    return m3d.Manifold.cube((w, d, h), True).translate(at)


def _piece(solid, order=None, **kw):
    fields = {'metal': _mesh(solid) if isinstance(solid, m3d.Manifold) else solid, 'stones': [], 'findings': (),
              'assembly': None, 'parts': (), 'element_metal': (), 'camera': None, 'as_set': None,
              'castings': ()}
    return SimpleNamespace(order=order or checklist.Order('pendant', length_mm=10.0), **{**fields, **kw})


def _kinds(reasons, route='both'):
    return {r.kind for r in reasons if r.forces and r.route == route}


def _two(gap):
    return _box(3, 3, 1) + _box(3, 3, 1, (3 + gap, 0, 0))


def _chain():
    """Two square links through one another, 0.5 mm of play: one print, never one rubber mould."""
    ring = _box(6, 6, 1) - _box(4, 4, 2)
    other = ring.rotate((90, 0, 0)).translate((3.5, 0, 0))
    assert abs((ring ^ other).volume()) < 1e-6 and ring.min_gap(other, 1.0) >= 0.3
    return ring + other


def test_a_plain_solid_is_one_casting():
    piece = _piece(_box(6, 6, 2))
    reasons = split.needed(piece)
    assert not _kinds(reasons), reasons
    assert split.verdict(piece, reasons) == 'one casting'


def test_two_castings_closer_than_the_cast_in_place_floor_must_be_split():
    piece = _piece(_two(0.15))
    reasons = split.needed(piece)
    moves = [r for r in reasons if r.kind == 'moves']
    assert moves and moves[0].forces and '0.15' in moves[0].why and moves[0].at is not None, reasons
    assert 'moving_clearance' in moves[0].source
    assert split.verdict(piece, reasons) == 'must be split'


def test_at_the_floor_nothing_is_split_and_separate_files_solve_a_close_pair():
    assert not _kinds(split.needed(_piece(_two(0.35), castings=(('both', _mesh(_two(0.35))),))))
    a, b = _box(3, 3, 1), _box(3, 3, 1, (3.15, 0, 0))
    piece = _piece(a + b, checklist.Order('pendant', length_mm=10.0, joint='assembled'),
                   parts=(('left', _mesh(a)), ('right', _mesh(b))))
    reasons = split.needed(piece)
    assert not _kinds(reasons), reasons
    assert split.verdict(piece, reasons) == 'already in parts'


def test_separate_castings_in_one_file_are_already_parts_but_a_pair_is_one_each():
    hinged = _piece(_two(1.0))
    assert split.verdict(hinged, split.needed(hinged)) == 'already in parts'
    pair = _piece(_two(5.0), checklist.Order('earrings', bodies=2, length_mm=10.0))
    assert split.verdict(pair, split.needed(pair)) == 'one casting'
    chain = _piece(_chain())                                 # printed one through another: one casting
    assert split.verdict(chain, split.needed(chain)) == 'one casting'


def test_two_gold_colours_are_two_castings():
    order = checklist.Order('pendant', length_mm=10.0, second_colour='white')
    reasons = split.needed(_piece(_box(6, 6, 2), order))
    assert 'colour' in _kinds(reasons), reasons


def test_a_bought_part_is_listed_and_does_not_cut_the_casting():
    post = _mesh(_box(0.9, 0.9, 8, (0, 0, -4)))
    reasons = split.needed(_piece(_box(6, 6, 2), findings=(('ear post', post),)))
    bought = [r for r in reasons if r.kind == 'bought']
    assert bought and not bought[0].forces and 'ear post' in bought[0].why, reasons
    assert split.verdict(_piece(_box(6, 6, 2), findings=(('ear post', post),)), reasons) == 'one casting'


def test_a_closed_hollow_cannot_be_one_casting():
    reasons = split.needed(_piece(_box(8, 8, 8) - _box(4, 4, 4)))
    assert 'hollow' in _kinds(reasons), reasons


def test_what_no_printer_or_flask_takes_is_split():
    reasons = split.needed(_piece(_box(450, 3, 3)))
    assert 'size' in _kinds(reasons), reasons


def test_a_stone_set_before_a_part_goes_on():
    stone = export.Stone('round', (1.5,), (0, 0, 1), (0, 0, 1), 'bead', extra={'set_before': 'lid'})
    reasons = split.needed(_piece(_box(6, 6, 2), stones=[stone]))
    assert 'stones' in _kinds(reasons), reasons


def test_a_mass_with_more_feeders_than_any_proven_file_is_split():
    cast = {'checks': {'flow': {'verdict': 'fail', 'reasons': ['one part needs 40 hot-spot feeders']}}}
    reasons = split.needed(_piece(_box(6, 6, 2)), cast=cast)
    assert 'feeding' in _kinds(reasons), reasons


def test_linked_bodies_print_in_one_and_need_parts_for_a_rubber_mould():
    reasons = split.needed(_piece(_chain()))
    assert not _kinds(reasons), reasons
    assert _kinds(reasons, 'mould'), reasons


def test_the_mould_answer_measures_what_neither_half_reaches():
    plain = split.mould(_mesh(_box(6, 6, 2)))
    assert plain['shaded'] < 0.01, plain
    tube = m3d.Manifold.cylinder(8, 3, 3, 64, True) - m3d.Manifold.cylinder(9, 2, 2, 64, True)
    assert split.mould(_mesh(tube))['shaded'] < 0.05          # pulled along its bore
    cage = _box(8, 8, 8) - _box(6, 6, 9) - _box(9, 6, 6) - _box(6, 9, 6)
    assert split.mould(_mesh(cage))['shaded'] > 0.2, split.mould(_mesh(cage))


def test_the_proposal_is_one_closed_file_a_body_with_weight_and_order_of_work():
    piece = _piece(_two(0.15))
    plan = split.propose(piece)
    assert [n for n, _ in plan.parts] == ['01_casting', '02_casting'], plan.parts
    assert all(m.is_watertight and len(m.split(only_watertight=False)) == 1 for _, m in plan.parts)
    assert plan.joint == 'assembled' and not plan.unsolved, plan
    rows, total = split.parts_list(piece.order, plan)
    assert sum(r['count'] for r in rows) == 2 and rows[0]['count'] == 2, rows       # two alike
    grams = 18 * weight.density('18k', 'yellow') / 1000
    assert abs(total['castings_g'] - grams) < 0.01 and total['solder_g'] == 0, total
    assert plan.steps[0].startswith('cast') and any('polish' in s for s in plan.steps), plan.steps


def _head_on_a_band():
    band = _box(14, 4, 2.5)
    head = m3d.Manifold.cylinder(3, 2.5, 2.5, 64).translate((0, 0, 1.25))
    return band, head


def test_a_declared_element_is_cut_at_its_own_line_with_a_peg_that_goes_in_one_way():
    band, head = _head_on_a_band()
    order = checklist.Order('pendant', length_mm=14.0, second_colour='white', second_colour_of='head')
    piece = _piece(band + head, order, element_metal=(('band', _mesh(band)), ('head', _mesh(head))))
    plan = split.propose(piece)
    assert [n for n, _ in plan.parts] == ['01_band', '02_head'] and plan.joint == 'soldered', plan
    parts = dict(plan.parts)
    failing, _ = joint.check(_mesh(band + head), plan.parts, 'soldered')
    assert not failing, failing
    low, high = (seats.trimesh_to_manifold(parts[n]) for n in ('01_band', '02_head'))
    peg = high ^ _box(20, 20, 4, (0, 0, -0.75))                     # what reaches below the seam at z 1.25
    assert peg.volume() > 0.5, 'no peg'
    turned = high.rotate((0, 0, 180))
    assert (turned ^ low).volume() > 0.05, 'the peg goes in two ways'


def test_the_cut_never_crosses_a_stone_seat_and_each_half_fits():
    long = _box(450, 4, 3)
    seat = export.Stone('round', (3.0,), (0, 0, 1.5), (0, 0, 1), 'bezel')
    piece = _piece(long, stones=[seat])
    plan = split.propose(piece)
    assert len(plan.parts) == 2 and not plan.unsolved, plan.unsolved
    for _, m in plan.parts:
        lo, hi = m.bounds[0][0], m.bounds[1][0]
        assert not (lo > -1.5 and lo < 1.5) and not (-1.5 < hi < 1.5), (lo, hi)
    assert not joint.check(_mesh(long), plan.parts, 'soldered')[0]


def test_the_files_lie_in_casting_position_beside_the_assembled_model():
    band, head = _head_on_a_band()
    order = checklist.Order('pendant', length_mm=14.0, second_colour='white', second_colour_of='head', design='two')
    piece = _piece(band + head, order, element_metal=(('band', _mesh(band)), ('head', _mesh(head))))
    with tempfile.TemporaryDirectory() as out:
        files = split.write(split.propose(piece), order, out)
        names = sorted(p.name for p in files.values())
        assert names[0] == 'two JOINED - NOT FOR CASTING.stl' and len(names) == 3, names
        for i, name in enumerate(('01_band', '02_head'), 1):
            stl = files[name].name
            assert stl.startswith(f'two PART {i} OF 2 ') and ' 18Y ' in stl and 'mm ' in stl and stl.endswith('g.stl'), stl
            m = trimesh.load(files[name])
            assert abs(m.bounds[0][2]) < 1e-3 and m.is_watertight, (name, m.bounds)
    lines = split.sheet(order, split.propose(piece))
    assert any('01_band' in s and ' g' in s for s in lines) and any('solder' in s for s in lines), lines
    assert any(s.startswith('join: ') for s in lines), lines


def test_the_sign_off_refuses_one_casting_where_parts_are_needed():
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    loose = _box(3, 3, 1.5, (0, 0, 11.05))              # 0.15 over the band
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='fused')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + loose), [], order, out, photo_stones=[])
    assert any(f.startswith('split: ') and '0.3' in f for f in rep['failing']), rep['failing']
    assert any('rubber mould' in n for n in rep['notes']), rep['notes']


def _worn_pair():
    """Two bodies 0.15 apart as the piece is worn, and each as its own casting."""
    a, b = _box(3, 3, 1), _box(3, 3, 1, (3.15, 0, 0))
    return a + b, a, b


def test_declared_castings_are_judged_as_cast_not_as_worn():
    worn, a, b = _worn_pair()
    files = _piece(worn, castings=(('left', _mesh(a)), ('right', _mesh(b))))
    reasons = split.needed(files)
    assert not _kinds(reasons), reasons
    assert split.verdict(files, reasons) == 'already in parts'
    opened = _mesh(a + b.translate((0.2, 0, 0)))        # one file, cast 0.35 apart, worn 0.15 apart
    piece = _piece(worn, castings=(('both', opened),))
    assert not _kinds(split.needed(piece)), split.needed(piece)


def test_declared_castings_that_still_touch_are_refused():
    worn, a, b = _worn_pair()
    for shift in (0.0, -0.15, -0.3):                    # 0.15 apart, touching, run into one another
        one = trimesh.util.concatenate([_mesh(a), _mesh(b.translate((shift, 0, 0)))])
        piece = _piece(worn, castings=(('both', one),))
        reasons = split.needed(piece)
        assert 'moves' in _kinds(reasons), (shift, reasons)
        assert split.verdict(piece, reasons) == 'must be split'


def test_a_declared_set_that_leaves_a_body_out_is_refused():
    worn, a, b = _worn_pair()
    reasons = split.needed(_piece(worn, castings=(('left', _mesh(a)),)))
    assert 'left out' in _kinds(reasons), reasons
    small = _box(1, 1, 1, (8, 0, 0))                    # as many bodies, one of them another's twin and not itself
    reasons = split.needed(_piece(worn + small, castings=(('left', _mesh(a)), ('right', _mesh(b)), ('again', _mesh(b)))))
    assert 'left out' in _kinds(reasons), reasons


def test_one_file_cast_twice_covers_two_bodies():
    worn, a, _ = _worn_pair()
    piece = _piece(worn, castings=(('link', _mesh(a), 2),))
    assert not _kinds(split.needed(piece)), split.needed(piece)
    plan = split.propose(piece)
    rows, total = split.parts_list(piece.order, plan)
    assert rows[0]['count'] == 2 and abs(total['castings_g'] - 18 * weight.density('18k', 'yellow') / 1000) < 0.01
    with tempfile.TemporaryDirectory() as out:
        names = [p.name for p in split.write(plan, piece.order, out).values()]
    assert any('CAST 2' in n and 'PART 1 OF 1' in n for n in names), names


def _parcel(out, *names):
    for name in names:
        (Path(out) / name).write_bytes(b'')
    return Path(out)


PARTS = ('x PART 1 OF 2 a_mm.stl', 'x PART 2 OF 2 b_mm.stl', 'x JOINED - NOT FOR CASTING.stl', 'x JOINED - NOT FOR CASTING.3dm')
RING = checklist.Order('ring', inner_diameter_mm=17.3)


def test_a_delivery_of_parts_with_a_castable_looking_joined_file_is_refused():
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS)
        assert not split.parcel_problems(out, (), RING, True)
        for stray in ('x_ring_US7_18R_v1_mm.stl', 'x_ring_US7_18R_v1_mm.3dm'):      # whoever wrote it
            (out / stray).write_bytes(b'')
            said = split.parcel_problems(out, (), RING, True)
            assert said and stray in said[0], said
            (out / stray).unlink()


def test_a_remark_may_only_name_files_that_are_in_the_parcel():
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS)
        ok = ('Cast x PART 1 OF 2 a_mm.stl first.', 'x JOINED - NOT FOR CASTING.stl shows them joined.')
        assert not split.parcel_problems(out, ok, RING, True)
        said = split.parcel_problems(out, ('Cast it in TWO parts, rg154_ring.stl and rg154_flower.stl, then join them.',
                                           'The signed file (rg154.stl) shows them joined.'), RING, True)
        assert [n for n in ('rg154_ring.stl', 'rg154_flower.stl', 'rg154.stl') if any(f' {n}' in s for s in said)] == [
            'rg154_ring.stl', 'rg154_flower.stl', 'rg154.stl'], said


def test_what_speaks_of_parts_or_joining_or_ships_two_files_must_declare_castings():
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, 'x_ring_mm.stl')
        assert not split.parcel_problems(out, ('Set the stones after casting; the wire is a bought part.',), RING, False)
        for remark in ('test every joint by turning and by pull: a dry joint is what would fail',     # N6: a bought post's solder
                       'polish round the pin\'s joint and catch after casting',                          # met238030: a hinge
                       'pin joint for a 0.80 rivet, soldered to its pad'):
            assert not split.parcel_problems(out, (remark,), RING, False), remark
        for remark in ('Cast it in two parts.', 'Join the flower, straight down.', 'Laser welded at three faces.',
                       'Two castings: shank and bezel.'):
            assert split.parcel_problems(out, (remark,), RING, False), remark
        assert split.parcel_problems(out, (), checklist.Order('ring', inner_diameter_mm=17.3, joint='soldered'), False)
        _parcel(d, 'x_flower.stl')
        said = split.parcel_problems(out, (), RING, False)
        assert said and '2 STL' in said[0], said


def _halves(gap):
    return _box(3, 3, 1) + _box(3, 3, 1, (3 + gap, 0, 0))


def _declared_pair(a, b, **kw):
    """The two as an assembly's parts, with what it says moves."""
    return model.Piece('bangle_hinged', [('a', a), ('b', b)], 60.0, 60.0, **kw)


def test_a_joint_between_two_cast_halves_is_talk_of_parts_and_a_moving_joint_is_not():
    """'joint' is a hinge's word too, so the piece decides: cast faces within the solder gap that nothing declares moving."""
    remark = ('polish round the joint after casting',)
    left, right = _box(3, 3, 1), _box(3, 3, 1, (3.02, 0, 0))
    turns = SimpleNamespace(motion=None, moves=('b',))          # model.Hinge: the names that turn
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, 'x_ring_mm.stl')
        said = lambda piece: split.parcel_problems(out, remark, RING, False, piece=piece)
        for halves in (_piece(_halves(0.02)), _piece(_halves(0.02), assembly=_declared_pair(left, right))):
            assert said(halves) and 'joint' in said(halves)[0], said(halves)
        hinge = _piece(left + right, assembly=_declared_pair(left, right, hinges=[turns]))
        clasp = _piece(left + right, assembly=_declared_pair(left, right, closures=[turns]))
        resting = _piece(left + right, assembly=_declared_pair(left, right, links=[('a', 'b')]))  # chain links that touch
        for moving in (hinge, clasp, resting, _piece(_chain()), _piece(_halves(0.35)), _piece(_box(3, 3, 1))):
            assert not said(moving), said(moving)
        halves = _piece(_halves(0.02))
        assert not split.parcel_problems(out, ('Set the stones after casting.',), RING, False, piece=halves)
        assert not split.parcel_problems(out, remark, RING, False, piece=halves, builders=())   # the engine's own line


def test_the_sign_off_takes_parts_as_built_on_a_read_piece():
    """The gate is given each body to drain, not the letters of 'as built'; the parts picture is drawn after the read
    elements were measured against the designers' files."""
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='two')
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 128, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 128, True).rotate((90, 0, 0)) - hole
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + _box(3, 3, 1.5, (0, 0, 11.05))), [], order, out, photo_stones=[],
                                 castings='as built', elements=[{'name': 'head.prong4'}])
        assert Path(rep['files']['parts_picture']).is_file()


def test_the_sign_off_of_declared_castings_delivers_only_parts_and_a_named_joined_file():
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    top = _box(3, 3, 1.5, (0, 0, 11.05))                # worn 0.15 over the band
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='two')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + top), [], order, out, photo_stones=[],
                                 castings=(('band', _mesh(band)), ('top', _mesh(top))))
        names = sorted(p.name for p in Path(out).rglob('*.stl'))
        assert Path(rep['files']['stl']).is_file() and 'JOINED - NOT FOR CASTING' in Path(rep['files']['stl']).name
        assert Path(rep['files']['parts_picture']).is_file()
        told = checklist._sheet_text(rep['files']['pdf'])
    # the sheet says which machines take each part's own file and all of them, never what the file not for casting would get
    assert 'part band: machines:' in told and 'part top: machines:' in told and told.count('machines:') == 3, told
    assert sum(n.startswith(('part band: machines:', 'part top: machines:')) for n in rep['notes']) == 2, rep['notes']
    assert all('every one of the 2 parts' in n for n in rep['notes'] if n.startswith('machines:')), rep['notes']
    with tempfile.TemporaryDirectory() as out:
        one = checklist.sign_off(_mesh(band), [], order, out, photo_stones=[])
        told = checklist._sheet_text(one['files']['pdf'])
    assert told.count('machines:') == 1 and 'part band' not in told and one['notes'][0].startswith('machines:'), told
    assert len(names) == 3 and sum(' PART ' in n for n in names) == 2, names
    assert not any(f.startswith(('split: ', 'delivery: ')) for f in rep['failing']), rep['failing']
    assert any('PART' not in r and 'part band' in r for r in rep['remarks']), rep['remarks']


def test_the_lightweight_version_never_ships_the_standard_weight_castings():
    full = _box(4, 4, 2)
    left, right = full ^ _box(2, 4, 2, (-1, 0, 0)), full ^ _box(2, 4, 2, (1, 0, 0))
    piece = bench_piece.Piece(_mesh(full), [], checklist.Order('pendant', length_mm=4.0, joint='soldered'), None, [],
                              parts=(('left', _mesh(left)), ('right', _mesh(right))), castings=(('both', _mesh(full)),))
    light = versions.lighter_piece(piece, _mesh(full - _box(2, 2, 1, (0, 0, -0.5))))
    assert abs(sum(m.volume for _, m, *_ in light.castings) - light.metal.volume) < 0.01, light.castings
    assert abs(sum(m.volume for _, m in light.parts) - light.metal.volume) < 0.01, [m.volume for _, m in light.parts]


def test_the_light_version_carries_the_castings_cut_the_same_way():
    """A hinged bangle's light scoop was refused: split had no castings for it (the lead, from reds)."""
    one, two = _handed(), _handed(mirrored=True).translate((0, 8, 0))
    scoop = _box(2.0, 1.5, 0.8, (-2, 0, -0.5))                       # out of the first half only, from below
    turned = lambda m: m.rotate((0, 0, 90)).translate((30, 0, 0))    # cast elsewhere and turned
    piece = bench_piece.Piece(_mesh(one + two), [], checklist.Order('pendant', length_mm=8.0), None, [],
                              castings=(('one', _mesh(turned(one)), 1), ('two', _mesh(two))))
    light = versions.lighter_piece(piece, _mesh(one + two - scoop))
    (_, cast_one, *_), (_, cast_two, *_) = light.castings
    assert abs(cast_one.volume - (one - scoop).volume()) < 0.01 and abs(cast_two.volume - two.volume()) < 1e-6
    assert np.allclose(cast_one.bounds, _mesh(turned(one)).bounds, atol=1e-3)        # still where it is cast
    assert not _kinds(split.needed(light)), split.needed(light)
    as_built = replace(piece, castings='as built')
    assert versions.lighter_piece(as_built, _mesh(one + two - scoop)).castings == 'as built'


def test_a_refusal_for_parts_too_near_says_to_declare_the_castings():
    why = [r.why for r in split.needed(_piece(_two(0.11), checklist.Order('pendant', length_mm=10.0, joint='assembled')))
           if r.kind == 'moves']
    assert why and 'Piece.castings' in why[0] and "'as built'" in why[0], why


def test_parts_of_one_volume_are_named_by_where_they_lie():
    """hoop_l was taken for arm_r: all of one volume, told apart only by place."""
    at = {'hoop_l': (-20, 0, 0), 'arm_l': (-10, 0, 0), 'arm_r': (10, 0, 0), 'hoop_r': (20, 0, 0), 'lid': (0, 0, 0)}
    parts = [(name, _box(3, 3, 3 if name != 'lid' else 2, place)) for name, place in at.items()]
    order = ('arm_r', 'hoop_r', 'lid', 'hoop_l', 'arm_l')            # the file's own bodies, in another order
    laid = dict(parts) | {'lid': _box(3, 3, 2, (0, 9, 0)), 'arm_r': _box(3, 3, 3, (10, 1, 0))}      # two lie elsewhere
    out = split._laid_out(SimpleNamespace(parts=parts), _mesh(m3d.Manifold.compose([laid[n] for n in order])))
    got = {name: np.round(np.reshape(b.bounding_box(), (2, 3)).mean(0)).tolist() for name, b in out}
    assert got == {name: np.round(np.reshape(laid[name].bounding_box(), (2, 3)).mean(0)).tolist() for name in at}, got


def _links(gap, count=5):
    """Square links through one another, `gap` apart at every joint."""
    flat = _box(6, 6, 1) - _box(4, 4, 2)
    step = 4.0 - gap
    out = flat
    for i in range(1, count):
        out += (flat.rotate((90, 0, 0)) if i % 2 else flat).translate((i * step, 0, 0))
    assert len(out.decompose()) == count
    return out


def test_links_threaded_too_close_get_a_plan_that_can_be_put_together():
    piece = _piece(_links(0.15))
    plan = split.propose(piece)
    assert not plan.unsolved and plan.joint == 'soldered', plan.unsolved
    solids = [(n, seats.trimesh_to_manifold(m)) for n, m in plan.parts]
    stuck = [(a, b) for i, (a, x) in enumerate(solids) for b, y in solids[i + 1:] if split.threaded(x, y)]
    assert not stuck and len(solids) == 7, (len(solids), stuck)          # three cast whole, two in halves
    joints = [s for s in plan.steps if s.startswith('joint ')]
    assert len(joints) == 4 and all('solder' in s for s in joints), plan.steps
    assert len(plan.seams) == 2 and all(area > 0 for *_, area in plan.seams), plan.seams
    rows, total = split.parts_list(piece.order, plan)
    assert total['solder_g'] > 0 and abs(total['castings_g'] - _links(0.15).volume() * weight.density('18k', 'yellow') / 1000) < 0.01


def test_a_run_of_links_that_keeps_the_floor_stays_one_casting():
    piece = _piece(_links(0.35), castings=(('run', _mesh(_links(0.35))),))
    reasons = split.needed(piece)
    assert not _kinds(reasons), reasons
    plan = split.propose(piece, reasons)
    assert split.verdict(piece, reasons) == 'one casting' and len(plan.parts) == 1 and not plan.steps, plan


def test_a_kind_that_moves_with_nothing_declared_is_asked_what_moves():
    solid = _box(20, 5, 2)
    for order in (checklist.Order('bracelet', length_mm=180.0), checklist.Order('pendant', length_mm=20.0, style='locket'),
                  checklist.Order('earrings', length_mm=20.0, style='lever back'),
                  checklist.Order('earrings', length_mm=20.0, style='omega'),
                  checklist.Order('bracelet', length_mm=180.0, bangle=True, style='hinged bangle')):
        piece = _piece(solid, order)
        reasons = split.needed(piece)
        asked = [r for r in reasons if r.kind == 'undeclared']
        assert asked and asked[0].forces and 'what moves' in asked[0].why, (order, reasons)
        assert split.verdict(piece, reasons) == 'declare what moves'
        plan = split.propose(piece, reasons)
        assert len(plan.parts) == 1 and any('what moves' in u for u in plan.unsolved), plan      # never cut blind
    for piece in (_piece(solid, checklist.Order('bracelet', length_mm=180.0, bangle=True)),       # a rigid bangle
                  _piece(solid, checklist.Order('bracelet', length_mm=180.0), castings=(('links', _mesh(solid)),)),
                  _piece(solid, checklist.Order('pendant', length_mm=20.0, style='locket'),
                         findings=(('hinge pin', _mesh(_box(1, 1, 1, (0, 0, 5)))),))):
        assert 'undeclared' not in _kinds(split.needed(piece))


def test_polish_access_is_said_as_not_measured_at_every_joint():
    piece = _piece(_links(0.15, count=3))
    lines = split.sheet(piece.order, split.propose(piece))
    said = [s for s in lines if s.startswith('polish: ')]
    assert len(said) == 2 and all('not measured' in s and 'casting_' not in s.split(':')[0] for s in said), lines


def test_a_file_that_lays_the_parts_apart_is_judged_as_it_is_cast():
    """A locket is worn shut, 0.1 mm between case and lid; its file lays the lid beside the case."""
    worn = SimpleNamespace(parts=[('case', _box(3, 3, 2)), ('lid', _box(3, 3, 1, (0, 0, 1.6)))], links=[], hardware=[])
    def file(at):
        return _piece(_box(3, 3, 2) + _box(3, 3, 1, at), assembly=worn)
    assert not _kinds(split.needed(file((4, 0, 0)))), 'laid 1 mm apart'
    assert 'moves' in _kinds(split.needed(file((0, 0, 1.6)))), 'the file as worn'
    assert 'moves' in _kinds(split.needed(file((3.1, 0, 0)))), 'laid apart, but 0.1 mm'
    assert 'moves' in _kinds(split.needed(_piece(_box(3, 3, 3), assembly=worn))), 'one lump for two parts'


def test_the_sign_off_refuses_rg154s_parcel_as_it_was_written():
    """The builder's remarks named its own part files; the sign-off writes others (judge-2)."""
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    flower = _box(3, 3, 1.5, (0, 0, 10.9))
    band -= flower
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='rg154', joint='laser welded')
    remark = ('Cast it in TWO parts, rg154_ring.stl and rg154_flower.stl, set the row, then join them. The signed file '
              'rg154.stl shows them joined: it is not for casting.')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + flower), [], order, out, photo_stones=[], remarks=(remark,),
                                 parts=(('ring', _mesh(band)), ('flower', _mesh(flower))))
        stls = sorted(p.name for p in Path(out).rglob('*.stl'))
    said = [f for f in rep['failing'] if f.startswith('delivery: ')]
    assert len(said) == 3 and all(any(n in f for f in said) for n in ('rg154_ring.stl', 'rg154_flower.stl', ' rg154.stl')), said
    assert len(stls) == 3 and all(' PART ' in n or 'JOINED - NOT FOR CASTING' in n for n in stls), stls


def test_one_word_declares_the_bodies_in_place_as_the_castings():
    piece = _piece(_two(0.15), castings='as built')
    reasons = split.needed(piece)
    assert not _kinds(reasons), reasons
    assert split.verdict(piece, reasons) == 'already in parts'
    assert [n for n, _ in split.propose(piece, reasons).parts] == ['casting_01', 'casting_02']
    linked = _piece(_links(0.35, count=2), castings='as built')      # through one another: they never came apart
    assert 'moves' in _kinds(split.needed(linked)), split.needed(linked)


def test_the_links_question_says_what_to_give():
    said = checklist.assembly_failures(checklist.Order('earrings', bodies=4, length_mm=20.0), None)
    assert said and '4 castings' in said[0] and 'Piece.assembly' in said[0] and 'links=' in said[0], said


def test_the_joining_plan_never_both_forbids_and_asks_for_solder_at_one_joint():
    step = next(s for s in split._steps('assembled') if s.startswith('join: '))
    assert 'moving joint is never soldered' in step and 'jump ring' in step and 'own opening' in step, step


def test_a_pair_of_studs_is_not_told_to_join_its_two_castings():
    """N6: two studs, each one casting, were told to hang their moving parts and to fit the soldered posts after the stones."""
    def lines(solid, **order):
        piece = _piece(solid, castings='as built')
        piece.order = replace(checklist.Order('earrings', bodies=2, length_mm=20.0), **order)
        return split.sheet(piece.order, split.propose(piece, reasons=[]))
    pair = lines(_two(6.0))
    assert not any(line.startswith(('join: ', 'polish: access at the joints')) or 'solder' in line for line in pair), pair
    assert any('not joined to one another' in line for line in pair) and sum(line.startswith('part ') for line in pair) >= 1, pair
    drops = lines(_two(6.0) + _two(6.0).translate((0, 30, 0)), bodies=4)        # a stud and its drop do hang together
    assert any(line.startswith('join: ') for line in drops), drops
    assert any(line.startswith('join: ') for line in lines(_two(6.0), joint='assembled'))


def test_a_piece_without_stones_is_not_told_to_set_any():
    plan = split.Plan((('band', _mesh(_box(4, 4, 2))),), 'assembled', split._steps('assembled'), (), ())
    order = checklist.Order('ring', inner_diameter_mm=17.3)
    bare, set_ = split.sheet(order, plan, stones=False), split.sheet(order, plan)
    assert not any('stone' in line for line in bare) and any('set the other stones' in line for line in set_), bare
    steps = [line for line in bare if line.startswith('join: ')]
    assert [line.split('.')[0] for line in steps] == [f'join: {i}' for i in range(1, len(steps) + 1)], steps


def test_a_lever_back_a_snap_or_close_bodies_without_castings_or_style_are_refused():
    solid = _box(4, 4, 2)
    ear = checklist.Order('earrings', length_mm=20.0)
    pin = (('hinge pin', _mesh(_box(1, 1, 1, (0, 0, 5)))),)
    snap = (('snap', _mesh(_box(1, 1, 1, (0, 0, 5)))),)
    for piece in (_piece(solid, ear, findings=pin), _piece(solid, ear, findings=snap),
                  _piece(_two(0.35), checklist.Order('pendant', length_mm=10.0))):
        reasons = split.needed(piece)
        assert 'undeclared' in _kinds(reasons), (piece.order, reasons)
    for piece in (_piece(solid, replace(ear, style='lever back'), findings=pin),
                  _piece(solid, ear, findings=pin, castings=(('ear', _mesh(solid)),)),
                  _piece(_two(0.45), checklist.Order('pendant', length_mm=10.0)),
                  _piece(_two(0.35), checklist.Order('pendant', length_mm=10.0, joint='soldered')),
                  _piece(solid, ear, findings=(('pin stem and rivet', _mesh(_box(1, 1, 1, (0, 0, 5)))),))):
        assert 'undeclared' not in _kinds(split.needed(piece)), (piece.order, piece.findings)


def _handed(mirrored=False, boss_at=1.5):
    """A half with no two sides alike: a plate, a boss off one corner, a rib along one edge."""
    half = _box(8, 4, 1.5) + _box(1.2, 1.2, 1.5, (boss_at, 1.0, 1.2)) + _box(5, 0.8, 0.8, (-1.0, -1.6, 1.0))
    return half.mirror((0, 1, 0)) if mirrored else half


def _declares(a, b, cast_a, cast_b):
    """The model's two halves a and b, side by side 2 mm apart; what is declared to be cast."""
    model = a + b.translate((0, 8, 0))
    return split.needed(_piece(model, castings=(('left', _mesh(cast_a), 1), ('right', _mesh(cast_b), 1))))


def test_the_casting_must_have_the_shape_of_its_body_not_only_its_volume():
    left, right = _handed(), _handed(mirrored=True)
    assert abs(left.volume() - right.volume()) < 1e-6
    laid = lambda m: m.rotate((0, 0, 90)).translate((30, 0, 0))        # cast elsewhere and turned: the same part
    assert not _kinds(_declares(left, right, laid(left), laid(right)))
    wrong = {'mirrored half': (left.mirror((1, 0, 0)), right),
             'the same half twice': (left, left),
             'a stale part, its boss 0.5 mm off': (left, _handed(mirrored=True, boss_at=1.0)),
             'at 1.02 and no shrink stated': (left, right.scale((1.02, 1.02, 1.02)))}
    for what, (a, b) in wrong.items():
        reasons = _declares(left, right, a, b)
        lost = [r for r in reasons if r.kind == 'left out']
        assert lost and lost[0].forces and 'shape' in lost[0].why, (what, reasons)


def test_a_bar_or_groove_added_at_the_bench_must_be_named_in_its_place():
    body = _handed()
    groove = _box(1.0, 4.0, 0.6, (2.8, 0, 0.75))
    cast = body - groove
    bare = split.needed(_piece(body, castings=(('half', _mesh(cast)),)))
    assert 'left out' in _kinds(bare), bare
    named = split.needed(_piece(body, castings=(('half', _mesh(cast), 1, (('groove for the wire bar', _mesh(groove)),)),)))
    assert not _kinds(named), named
    elsewhere = _box(1.0, 4.0, 0.6, (-2.8, 0, 0.75))
    wrong = split.needed(_piece(body, castings=(('half', _mesh(cast), 1, (('groove', _mesh(elsewhere)),)),)))
    assert 'left out' in _kinds(wrong), wrong


def test_like_links_are_compared_once_and_a_mirrored_one_is_not_taken_for_alike():
    link, other = _handed(), _handed(mirrored=True)
    assert split._print(_mesh(link)) != split._print(_mesh(other))
    turned = link.rotate((20, 30, 40)).translate((5, 6, 7))
    assert split._print(_mesh(link)) == split._print(_mesh(turned))
    model = m3d.Manifold.compose([link.translate((0, 8 * i, 0)) for i in range(6)])
    stale = _handed(boss_at=1.0)
    cast = m3d.Manifold.compose([stale.rotate((0, 0, 90)).translate((30 + 8 * i, 0, 0)) for i in range(6)])
    calls, real = [], split._differs
    split._differs = lambda *a: calls.append(1) or real(*a)
    try:
        reasons = split.needed(_piece(model, castings=(('run', _mesh(cast)),)))
    finally:
        split._differs = real
    assert 'left out' in _kinds(reasons) and len(calls) == 1, (len(calls), reasons)


def test_a_parts_folder_is_read_as_the_whole_piece_never_as_one_of_its_parts():
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS)
        assert split.whole_file(out, '*.stl').name == 'x JOINED - NOT FOR CASTING.stl'
        assert split.whole_file(out, '*.3dm').name == 'x JOINED - NOT FOR CASTING.3dm'
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, 'x_ring.stl')
        assert split.whole_file(out, '*.stl').name == 'x_ring.stl'
        _parcel(d, 'y.stl')
        assert split.whole_file(out, '*.stl') is None
    with tempfile.TemporaryDirectory() as d:
        assert split.whole_file(Path(d), '*.stl') is None
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
    import proof_score_check
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS)
        assert proof_score_check.one_file(out, '*.stl').name == 'x JOINED - NOT FOR CASTING.stl'


def test_a_casting_that_lies_on_its_body_is_not_slid_along_its_own_curve_by_the_fit():
    """The light bangle's lower half: 0.005 mm from its body as it lay, called 0.16 mm off after the fit slid it round."""
    def half_ring(around, section):
        return m3d.Manifold.revolve(m3d.CrossSection.circle(3.0, section).translate((30, 0)), around, 180.0)

    body, cast = split._light(half_ring(360, 96)), split._light(half_ring(331, 64))
    assert split._differs(cast, body, [])[0] <= split.SHAPE_MM, split._differs(cast, body, [])[:2]
    boss = split._light(half_ring(331, 64) + m3d.Manifold.sphere(1.0, 48).translate((0, 33.0, 0)))
    gone, at = split._differs(boss, body, [])[:2]
    assert gone > 0.5 and at is not None, (gone, at)          # what really differs is still found


def test_the_app_does_not_sell_a_piece_in_parts_as_its_joined_file():
    import handed_over
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS, 'x_spec.pdf', 'x_manifest.json')
        for f in out.iterdir():
            f.write_bytes(b'x')
        (out / 'sign_off.json').write_text('{"castable": true}', encoding='utf-8')
        told = {'files': {'stl': PARTS[2], '3dm': PARTS[3], 'pdf': 'x_spec.pdf', 'manifest': 'x_manifest.json',
                          'stl_a': PARTS[0], 'stl_b': PARTS[1]}}
        try:
            handed_over._version(out, told, {'karat': '18k'}, out, '')
        except handed_over.NotDeliverable as error:
            assert '2 part files' in str(error), error
        else:
            raise AssertionError('sold the joined file of a piece that is cast in parts')


def test_a_job_folder_cast_in_parts_is_checked_on_the_whole_piece():
    import verify
    with tempfile.TemporaryDirectory() as d:
        out = _parcel(d, *PARTS)
        assert verify.JobView(out, report={}, photo=out / PARTS[0]).stl_path().name == 'x JOINED - NOT FOR CASTING.stl'


def test_one_picture_shows_each_part_apart_numbered_with_a_line_to_where_it_joins():
    a, b = _box(8, 4, 2, (-6, 0, 0)), _box(3, 3, 3, (6, 0, 0))
    parts = (('shank', _mesh(a.translate((0, 20, 0)))), ('head', _mesh(b.translate((0, -20, 0)))))
    piece = _piece(a + b, castings=(('shank', parts[0][1], 2), ('head', parts[1][1])))
    places = split.places(piece)
    on = places['shank'][0], places['head'][0]
    assert abs(on[0][0] + 2.0) < 0.01 and abs(on[1][0] - 4.5) < 0.01, on      # on each part, where it faces the other
    with tempfile.TemporaryDirectory() as d:
        cells = split.apart(piece.metal, parts, places, (2, 1), Path(d) / 'a.png')
        drawn = np.asarray(Image.open(Path(d) / 'a.png').convert('L'))
    assert [(c['number'], c['name'], c['count']) for c in cells] == [(1, 'shank', 2), (2, 'head', 1)], cells
    top = min(c['box'][1] for c in cells)
    assert cells[0]['mm_per_px'] == cells[1]['mm_per_px'], cells                       # the parts are to one scale
    assert cells[0]['box'][2] <= cells[1]['box'][0], cells                              # side by side, not over one another
    for c in cells:
        x0, y0, x1, y1 = c['box']
        assert (drawn[y0:y1, x0:x1] < 250).sum() > 500                                  # something is drawn there
        assert 0 <= c['to'][1] < top and drawn[c['to'][1], c['to'][0]] < 250, c         # the line ends on the whole piece


def _ring(radius, wire, stretch=1.0):
    """A jump ring lying in XY; stretch > 1 makes an oval link, long along x."""
    section = m3d.CrossSection.circle(wire / 2, 32).translate((radius, 0))
    ring = m3d.Manifold.revolve(section, 96)
    return ring.warp(lambda p: (p[0] * stretch, p[1], p[2])) if stretch != 1.0 else ring


def test_two_linked_rings_are_threaded_and_two_side_by_side_are_not():
    for radius, wire in ((1.5, 0.7), (3.0, 1.0), (7.0, 1.2)):
        one = _ring(radius, wire)
        other = _ring(radius, wire).rotate((90, 0, 0))
        for shift in (radius, 2 * radius - 2 * wire):          # hung centrally, and drawn out to where the wires near
            assert split.threaded(one, other.translate((shift, 0, 0))), (radius, shift)
        assert not split.threaded(one, _ring(radius, wire).translate((2 * radius + wire + 0.2, 0, 0))), radius
        assert not split.threaded(one, other.translate((2 * radius + wire + 0.4, 0, 0))), radius
    oval = _ring(2.0, 0.8, stretch=1.8).rotate((90, 0, 0))
    assert split.threaded(_ring(3.0, 1.0), oval.translate((3.0, 0, 0)))
    assert not split.threaded(_ring(3.0, 1.0), oval.translate((12.0, 0, 0)))


def test_a_named_groove_counts_where_the_casting_is_turned_for_the_pattern():
    body = _handed()
    groove = _box(1.0, 4.0, 0.6, (2.8, 0, 0.75))
    turned = lambda m: m.rotate((90, 0, 30)).translate((30, 4, 9))
    cast, added = turned(body - groove), (('groove for the wire bar', _mesh(turned(groove))),)
    named = split.needed(_piece(body, castings=(('half', _mesh(cast), 1, added),)))
    assert not _kinds(named), named
    off, at, _ = split._differs(_mesh(cast), _mesh(body), [])
    assert off > 0.3 and np.allclose(at, (2.8, 0, 0.6), atol=(0.8, 2.2, 0.5)), (off, at)     # told on the body, at the groove


def test_a_body_with_two_axes_almost_alike_is_still_laid_on_its_copy():
    """glbr0031's curled links: seven of fourteen copies were read as 1.5 mm off."""
    g = np.random.default_rng(1)
    body = _box(10, 4, 4.02)
    for _ in range(3):
        x, side, size = g.uniform(-4, 4), int(g.integers(4)), g.uniform(0.5, 0.9)
        body += _box(size, size, size, (x, 0, 2.0 + size / 3)).rotate((90 * side, 0, 0))
    rng = np.random.default_rng(3)
    for turn in range(3):          # the copy's skin is cut into other triangles, as a curled link's is
        cast = body.rotate(tuple(rng.uniform(0, 360, 3))).translate(tuple(rng.uniform(-20, 20, 3))).refine(3)
        off = split._differs(_mesh(cast), _mesh(body), [])[0]
        assert off <= split.SHAPE_MM, (turn, off)


def test_a_line_the_engine_adds_is_not_the_builder_speaking_of_parts():
    """The camera's own sentence has the word 'parts' in it (jeweller.likeness): only what the builder wrote counts."""
    stock = 'camera fits; does not prove the size of single parts'
    order = checklist.Order('pendant', length_mm=8.0, design='one')

    def said(remarks, builders):
        with tempfile.TemporaryDirectory() as out:
            piece = bench_piece.Piece(_mesh(_box(5, 3, 8.0)), [], order, None, [], remarks=remarks, builder_remarks=builders)
            rep = versions.standard(piece, out)
        return [line for line in rep['failing'] if 'speaks of parts' in line]

    assert said((stock,), ()) == []
    assert said(('Cast it in two parts.', stock), ('Cast it in two parts.',))
    assert said(('Cast it in two parts.',), None)                  # a piece that never says whose: all are the builder's


def test_the_printers_count_for_a_piece_in_parts_is_of_the_parts_not_of_the_joined_body():
    """A thin plate lying on a thick block is hidden in the joined body and refused on its own: nobody casts the joined
    one, so the counts in the report, the notes and the sheet are of the parts, and name the one at fault."""
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 128, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 128, True).rotate((90, 0, 0)) - hole + _box(4, 3, 1.5, (0, 0, 10.8))
    plate = _box(3, 3, 0.3, (0, 0, 11.7))
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='two')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + plate), [], order, out, photo_stones=[],
                                 castings=(('ring', _mesh(band)), ('plate', _mesh(plate))))
        sheet = checklist._sheet_text(rep['files']['pdf'])
    each = [set(machines.usable_printers(t)) for t in rep['part_machines'].values()]
    worst = each[0] & each[1]
    total = len(rep['machines']['printers'])
    assert len(set(machines.usable_printers(rep['part_machines']['plate']))) < total      # the plant holds
    assert set(machines.usable_printers(rep['machines'])) == worst
    refused = [w for a in rep['machines']['printers'].values() for w in a['why']]
    assert refused and all(w.startswith(('part plate: ', 'part ring: ')) for w in refused), refused[:3]
    counted = f'{len(worst)} of {total} printers'
    assert rep['notes'][0].startswith(f'machines: {counted}') and 'every one of the 2 parts' in rep['notes'][0], rep['notes'][0]
    assert counted in sheet and 'every one of the 2 parts' in sheet
    named = f'Worst alone: part ring, {len(each[0])} of {total} printers'       # and it may be printed apart from the other
    assert len(each[0]) < len(each[1]) and named in rep['notes'][0] and 'Worst alone: part ring' in sheet, rep['notes'][0]
    # the other casting warnings too: the joined body has no second mass to feed, the ring cast alone has
    assert any(n.startswith('part ring: casting: flow') for n in rep['notes']), rep['notes']
    assert any(n.startswith('part plate: RISKY') for n in rep['notes'])
    assert not [n for n in rep['notes'] if n.startswith(('casting: ', 'RISKY', 'narrow gap'))], rep['notes']


NOWHERE = 'nothing shows where it belongs'


def _seam_lines(a, b, stones=()):
    order = checklist.Order('pendant', length_mm=10.0, joint='soldered')
    plan = split.given_plan(order, (('low', _mesh(a)), ('high', _mesh(b))))
    return split.sheet(order, plan, stones)


def _posted(n, cut=None, pins=((0, 0),), faces=None):
    """(the lines of a plate with posts standing in the holes of another), each post round and of `n` facets; `cut`: a
    box taken off the post and left in the hole (a flat), or added to both (a key, cut=('key', lo, hi))."""
    low, up = _box(6, 6, 2), _box(6, 6, 2, (0, 0, 2))
    for x, y in pins:
        post = m3d.Manifold.cylinder(1.35, 0.5, 0.5, n).translate((x, y, 0.65))
        hole = m3d.Manifold.cylinder(1.5, 0.52, 0.52, n).translate((x, y, 0.6))
        if cut:
            kind, lo, hi = cut
            wide, deep = float(hi[0] - lo[0]), float(hi[1] - lo[1])
            piece = m3d.Manifold.cube((wide, deep, 1.35)).translate((x + lo[0], y + lo[1], 0.65))
            if kind == 'key':
                slot = m3d.Manifold.cube((wide + 0.04, deep + 0.04, 1.39))
                post, hole = post + piece, hole + slot.translate((x + lo[0] - 0.02, y + lo[1] - 0.02, 0.63))
            else:
                post, hole = post - piece, hole - piece.translate((0.02, 0, 0))
        low, up = low - hole, up + post
    order = checklist.Order('pendant', length_mm=10.0, joint='soldered')
    top = _mesh(up)
    if faces:
        top.metadata['faces'] = faces
    plan = split.given_plan(order, (('low', _mesh(low)), ('high', top)))
    return split.sheet(order, plan, False)


def test_a_round_post_in_a_round_hole_is_free_to_turn_however_finely_it_is_drawn():
    for n in (12, 24, 48, 96):
        line, = [l for l in _posted(n) if l.startswith('seam: low to high')]
        assert 'free to turn: set by eye' in line and 'goes together one way only' not in line, (n, line)
        assert 'which way it faces is not stated' in line and NOWHERE not in line, (n, line)
        strength, = [l for l in _posted(n) if l.startswith('seam strength: low to high')]
        assert 'located: no, free to turn' in strength, (n, strength)
    line, = [l for l in _posted(24, faces='the disc to the front') if l.startswith('seam: low to high')]
    assert 'set by eye' in line and 'faces: the disc to the front' in line and 'not stated' not in line, line


def test_a_post_with_a_flat_or_a_key_and_two_posts_go_together_one_way_only():
    for n in (24, 48):
        for what, lines in (('flat', _posted(n, cut=('flat', (0.3, -0.6), (0.7, 0.6)))),
                            ('key', _posted(n, cut=('key', (0.4, -0.15), (0.75, 0.15)))),
                            ('two posts', _posted(n, pins=((-1.5, 0), (1.5, 0))))):
            line, = [l for l in lines if l.startswith('seam: low to high')]
            assert 'goes together one way only' in line and 'free to turn' not in line, (n, what, line)


def test_a_flat_butt_seam_says_its_contact_and_that_nothing_locates_it():
    lines = _seam_lines(_box(4, 3, 2), _box(4, 3, 2, (0, 0, 2)))
    assert any(l.startswith('seam: low to high') and 'faces within 0.05 mm: 12.0 mm2' in l for l in lines), lines
    assert any(NOWHERE in l and 'give it a peg or a notch' in l for l in lines), lines
    near = _seam_lines(_box(4, 3, 2), _box(4, 3, 2, (0, 0, 2.04)))           # within the solder gap
    assert any('12.0 mm2' in l for l in near), near


def test_solder_fills_the_whole_face_and_a_laser_only_the_edge_it_reaches():
    low, high = _mesh(_box(4, 3, 2)), _mesh(_box(4, 3, 2, (0, 0, 2)))
    whole, edge = split.fused(low, high, 'soldered'), split.fused(low, high, 'laser welded')
    assert abs(whole - 12.0) < 0.6, whole
    assert abs(edge - (12.0 - 3.4 * 2.4)) < 0.6, edge           # a band 0.3 wide round the 4 x 3 face
    pin = m3d.Manifold.cylinder(2.0, 0.8, 0.8, 64).translate((0, 0, -0.5))     # a peg 1.5 deep in a blind bore
    bored, pegged = _box(6, 6, 3) - pin, _box(6, 6, 3, (0, 0, -3)) + pin
    deep = split.fused(_mesh(pegged), _mesh(bored), 'laser welded')
    assert abs(deep - (36 - 5.4 * 5.4)) < 1.2, deep             # nothing of the peg's wall: no beam gets there


def test_every_soldered_or_welded_seam_has_its_line_and_a_weak_one_says_risky():
    said = lambda lines: [l for l in lines if l.startswith('seam strength: low to high')]
    line, = said(_seam_lines(_box(4, 3, 2), _box(4, 3, 2, (0, 0, 2))))
    assert 'contact 12.0 mm2 within 0.05' in line and 'located: no' in line and 'solder fills the whole face' in line, line
    assert 'about 4200 N' in line and 'RISKY' not in line and line.endswith('dental standard, estimate, not tested'), line
    small = _box(0.3, 0.3, 1, (0, 0, 1.5))                       # 0.09 mm2: 32 N
    line, = said(_seam_lines(_box(4, 3, 2), small))
    assert 'RISKY' in line and '49 N' in line and line.endswith('dental standard, estimate, not tested'), line


def test_the_seam_figure_is_the_sourced_row():
    table = Path(__file__).resolve().parents[2] / 'knowledge/expert/metals_casting/casting_rules.csv'
    with open(table, newline='', encoding='utf-8') as f:
        rows = {r['id']: r for r in csv.DictReader(f)}
    for row in ('cast.join.solder_strength', 'cast.join.laser_strength'):
        assert float(rows[row]['value']) == split.SEAM_MPA and rows[row]['source_url'].startswith('https://'), rows[row]


def _pegged(flat: bool):
    low, high = _box(6, 6, 3), _box(6, 6, 3, (0, 0, 3))
    if flat:
        return split._peg(low, high, np.zeros(2), 3.0, (0.0, 0.0, 1.0), 1.5)
    bar = lambda h: m3d.Manifold.cylinder(h, 0.8, 0.8, 48).translate((0, 0, 1.5 - h))
    return low - bar(1.6), high + bar(1.5)


def test_a_keyed_peg_locates_and_a_round_peg_still_turns():
    keyed = _seam_lines(*_pegged(True))
    assert any(l.startswith('seam:') for l in keyed) and not any(NOWHERE in l for l in keyed), keyed
    round_ = _seam_lines(*_pegged(False))
    turns, = [l for l in round_ if l.startswith('seam: low to high')]    # the lead's words for a part that turns
    assert 'free to turn: set by eye (low to high)' in turns and 'goes together one way only' not in turns, turns


def test_a_stone_set_before_a_seam_asks_for_laser_or_a_heat_shield():
    stone = export.Stone('round', (1.0,), (0, 0, 3.0), (0, 0, 1), 'bezel', extra={'set_before': 'high'})
    lines = _seam_lines(*_pegged(True), stones=[stone])
    assert any('laser' in l and 'heat shield' in l for l in lines), lines
    assert not any('heat shield' in l for l in _seam_lines(*_pegged(True)))


def test_the_sign_off_holds_bodies_by_the_slide_not_by_an_opening_passed_through():
    """split.threaded (the sign-off's) asks: can the two be slid apart? joints.check._threaded asks: does one pass
    through an opening of the other? (it only sets how far that gate's escape search goes). A rod through an eye differs."""
    ring = _box(6, 6, 1) - _box(4, 4, 2)
    cap = lambda z: _box(5, 5, 1, (0, 0, z))
    pairs = {'two links': (ring, ring.rotate((90, 0, 0)).translate((3.5, 0, 0)), True, True),
             'a rod through an eye': (ring, _box(1, 1, 8), False, True),
             'a headed pin through an eye': (ring, _box(1, 1, 5) + cap(3) + cap(-3), True, True),
             'side by side': (ring, ring.translate((8, 0, 0)), False, False)}
    for what, (a, b, held, through) in pairs.items():
        assert split.threaded(a, b) is held, (what, 'split')
        assert bool(max(gate._threaded(a, b), gate._threaded(b, a))) is through, (what, 'joints')


def _gold_g(mm3, karat='18k', colour='yellow'):
    return mm3 * weight.density(karat, colour) / 1000


def test_bought_parts_weigh_once_and_a_zone_of_the_casting_not_again():
    metal = _two(1.0)                                          # two bodies, one file
    link = _ring(2.0, 0.8).translate((0, 8, 0))                # loose, beside the casting
    zone = _box(1, 1, 0.5)                                     # wholly inside the first body: a plated zone, no new gold
    pin = _box(0.5, 0.5, 2, (0, 0, 0.5))                       # half in the first body: only what stands out is new
    got = split.bought_mm3(_mesh(metal), [('link_1', _mesh(link)), ('zone', _mesh(zone)), ('pin', _mesh(pin))])
    assert abs(got - (link.volume() + 0.25)) < 1e-3, (got, link.volume() + 0.25)
    assert split.bought_mm3(_mesh(metal), []) == 0
    open_box = _mesh(link)
    open_box.update_faces(np.arange(len(open_box.faces)) > 3)
    try:
        split.bought_mm3(_mesh(metal), [('broken', open_box)])
    except ValueError as e:
        assert 'broken' in str(e)
    else:
        raise AssertionError('a part that is no closed solid was weighed')


def test_the_sign_off_weighs_the_loose_links_and_says_the_three_weights():
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    top = _box(3, 3, 1.5, (0, 0, 11.05))
    links = [('jump_ring', _mesh(_ring(2.0, 0.8).translate((0, 0, 15)))),
             ('chain_1', _mesh(_ring(2.0, 0.8).translate((0, 0, 20))))]
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='two')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band + top), [], order, out, photo_stones=[], findings=links,
                                 castings=(('band', _mesh(band)), ('top', _mesh(top))))
        told = checklist._sheet_text(rep['files']['pdf'])
    cast, bought = _gold_g((band + top).volume()), _gold_g(2 * _ring(2.0, 0.8).volume())
    assert abs(rep['grams'] - cast) < 0.01 and abs(rep['bought_g'] - bought) < 0.01, (rep['grams'], rep['bought_g'])
    line = f'gold of the finished piece {cast + bought:.2f} g: castings {cast:.2f} g + bought or hand-made parts {bought:.2f} g'
    assert line in told and any(line in r for r in rep['remarks']), told
    whole = [r for r in rep['remarks'] if r.startswith('finished whole')]
    assert whole and f'bought or hand-made parts {bought:.2f} g' in whole[0], whole
    solder = float(whole[0].split('solder about ')[1].split()[0])
    assert abs(float(whole[0].split()[2]) - (cast + bought + solder)) < 0.02, whole


def test_every_weight_and_the_saving_count_the_bought_parts():
    w = versions.weights(10.0, 0.5, 2.0)
    assert (w['cast_g'], w['bought_g'], w['gold_g'], w['total_g']) == (10.0, 2.0, 12.0, 12.5), w
    assert w['polished_g'] == round(10.0 * (1 - versions.POLISH_LOSS[1]) + 2.0, 3), w
    assert w['melt_g'] == versions.weights(10.0, 0.5)['melt_g'], 'only the castings are melted'
    # the light version's casting is 2 g lighter, its chain 0.5 g lighter: 2.5 g saved of the 13 g of the standard
    assert versions.saving(light_cast_g=8.0, light_bought_g=2.5, share_of_casting=0.2, standard_bought_g=3.0) == (2.5, 2.5 / 13.0)


def test_the_price_is_quoted_on_castings_and_bought_parts():
    with tempfile.TemporaryDirectory() as tmp:
        folder, out = Path(tmp) / 'standard', Path(tmp) / 'out'
        folder.mkdir(), out.mkdir()
        box = _mesh(_box(5, 5, 5))
        box.export(folder / 'a.stl')
        for name in ('a.3dm', 'a.pdf', 'a.json'):
            (folder / name).write_text('x')
        (folder / 'sign_off.json').write_text('{"castable": true}')
        cast = weight.exact(box, colour='yellow')
        told = {'files': {'stl': 'a.stl', '3dm': 'a.3dm', 'pdf': 'a.pdf', 'manifest': 'a.json'},
                'weight': {'cast_g': cast['18k']['recommended'], 'bought_g': 2.0}}
        got = handed_over._version(folder, told, {'karat': '18k', 'colour': 'yellow'}, out, '')['grams']
    ratio = weight.density('14k', 'yellow') / weight.density('18k', 'yellow')
    assert abs(got['18k'] - cast['18k']['recommended'] - 2.0) < 0.01, got
    assert abs(got['14k'] - cast['14k']['recommended'] - 2.0 * ratio) < 0.01, got


def test_a_loose_part_in_no_findings_is_named_as_not_in_the_weight():
    metal = _mesh(_box(3, 3, 1))
    told, missed = _ring(2.0, 0.8).translate((0, 8, 0)), _ring(2.0, 0.8).translate((0, 16, 0))
    twin = told.translate((0, 16, 0))                          # the told ring's size, and in no finding
    worn = SimpleNamespace(hardware=[('ring_told', told), ('ring_missed', missed), ('ring_twin', twin),
                                     ('pearl', _box(1, 1, 1, (9, 0, 0)))])
    got = split.not_weighed(worn, metal, findings=[('jump_ring', _mesh(told))],
                            fills=[('pearl', _mesh(_box(1, 1, 1, (9, 0, 0))))])
    assert got == ['ring_missed', 'ring_twin'], got
    assert split.not_weighed(None, metal, [], []) == []


def test_a_declared_steel_part_is_not_weighed_as_gold():
    metal = _mesh(_box(3, 3, 1))
    ring, spring = _ring(2.0, 0.8).translate((0, 8, 0)), _ring(2.0, 0.8).translate((0, 16, 0))
    steel = _mesh(spring)
    steel.metadata['metal'] = 'steel'
    rose = _mesh(ring)
    rose.metadata['metal'] = 'gold_18k_rose'
    order = checklist.Order('pendant', '18k', 'yellow', length_mm=10.0)
    gold_g, other = split.bought_parts(order, metal, [('jump_ring', rose), ('spring', steel)])
    assert abs(gold_g - ring.volume() * 15.18 / 1000) < 1e-4, gold_g          # its own colour's density
    assert [(n, m) for n, m, _ in other] == [('spring', 'steel')] and abs(other[0][2] - spring.volume() * 7.85 / 1000) < 1e-4, other
    steel.metadata['metal'] = 'unobtainium'
    try:
        split.bought_parts(order, metal, [('spring', steel)])
    except ValueError as e:
        assert 'unobtainium' in str(e) and 'spring' in str(e), e
    else:
        raise AssertionError('a metal with no known density was weighed')


def test_the_sheet_names_the_other_metal_and_the_part_in_no_weight():
    hole = m3d.Manifold.cylinder(6, 8.65, 8.65, 256, True).rotate((90, 0, 0))
    band = m3d.Manifold.cylinder(3.0, 10.15, 10.15, 256, True).rotate((90, 0, 0)) - hole
    spring = _mesh(_ring(2.0, 0.8).translate((0, 0, 15)))
    spring.metadata['metal'] = 'steel'
    worn = model.Piece('ring', [('band', band)], 17.3, 17.3, hardware=[('lost_link', _ring(2.0, 0.8).translate((0, 0, 25)))])
    order = checklist.Order('ring', inner_diameter_mm=17.3, design='one')
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(_mesh(band), [], order, out, photo_stones=[], findings=[('spring', spring)], assembly=worn)
    assert rep['bought_g'] == 0, rep['bought_g']
    assert any('spring' in r and 'steel' in r and 'not gold' in r for r in rep['remarks']), rep['remarks']
    assert any('not in the weight' in r and 'lost_link' in r for r in rep['remarks']), rep['remarks']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
