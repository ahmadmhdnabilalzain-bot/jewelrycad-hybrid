"""engine/bench/machines: the piece measured once, every machine answering from a sourced limit.

    python test_machines.py          # from engine/, no network
"""
from __future__ import annotations

import sys

import numpy as np
import trimesh

import castability
import printers
from bench import cuts, machines
from bench.checklist import Order

PENDANT = Order('pendant')


def box(x, y, z, at=(0, 0, 0)):
    m = trimesh.creation.box((x, y, z))
    m.apply_translation(at)
    return m


def joined(*parts):
    return trimesh.boolean.union(list(parts), engine='manifold')


def measured(mesh):
    return machines.measure(castability.analyse(mesh.triangles, kind='pendant', scale=1.0)[1])


def test_a_thin_sheet_is_refused_by_size_and_place():
    sheet = joined(box(6, 6, 0.15), box(2, 6, 1.5, (-4, 0, 0)))
    rep = machines.table(sheet, PENDANT)
    wall = rep['measures']['wall']
    assert abs(wall['mm'] - 0.15) < 0.03 and wall['at'][0] > -3, wall
    cast = rep['casting_process']['resin']
    assert cast['answer'] == 'no' and 'wall 0.1' in cast['why'][0] and 'at [' in cast['why'][0], cast
    form3 = rep['printers']['formlabs_form3']
    assert form3['answer'] == 'no' and '2 x the 85' in form3['why'][0], form3      # 0.15 < 0.17
    assert rep['printers']['asiga_max_x27']['answer'] == 'yes', rep['printers']['asiga_max_x27']


def test_a_rod_is_a_wire_and_has_its_diameter():
    rod = trimesh.creation.cylinder(radius=0.25, height=6, sections=96)
    found = measured(joined(rod, box(2, 2, 2, (0, 0, -3.8))))
    assert found['wire'] and abs(found['wire']['mm'] - 0.5) < 0.05, found


def test_a_slot_is_a_gap_and_a_cube_has_none():
    block = joined(box(4, 4, 1), box(4, 4, 1, (0, 0, 1.08)), box(1, 4, 2.08, (-2, 0, 0.54)))
    found = measured(block)
    assert found['gap'] and abs(found['gap']['mm'] - 0.08) < 0.03, found
    assert measured(box(3, 3, 3))['gap'] is None
    profile = printers.profile('formlabs_form4')
    answer = machines.judge_printer(found, {**machines.pattern_machines()['formlabs_form4'], **profile},
                                    machines.judge_section(found, 'resin', machines.casting_data()))
    assert answer['answer'] == 'no' and any(w.startswith('gap') for w in answer['why']), answer


def test_what_no_maker_states_is_unknown_not_invented():
    rep = machines.table(box(3, 3, 1), PENDANT)
    jet = rep['printers']['solidscape_s300']
    assert jet['answer'] == 'yes' and jet['why'] == [], jet
    assert machines.printer_limits(machines.pattern_machines()['solidscape_s300']) == {}
    assert all('no maker figure for the thinnest section it fills' in c['unknown'] for c in rep['casters'].values())


def test_a_piece_too_large_for_the_machine_or_flask():
    rep = machines.table(box(140, 140, 2), PENDANT)
    assert rep['printers']['asiga_max_x27']['answer'] == 'no'
    assert rep['casters']['neutec_j2r']['answer'] == 'no', rep['casters']['neutec_j2r']              # 102 mm flask
    assert rep['casters']['schultheiss_vpc100']['answer'] == 'yes'                  # stood on edge: 140 in 150 x 400
    assert rep['casters']['galloni_g5']['unknown'][0].startswith('flask size')


def test_a_tiny_thin_piece_is_not_read_as_centimetres():
    rep = machines.table(box(6, 6, 0.12), PENDANT)
    assert rep['measures']['size_mm'][0] < 6.1 and rep['casting_process']['resin']['answer'] == 'no', rep['measures']
    assert all(c['answer'] == 'no' and c['why'] for c in rep['casters'].values()), 'a caster took an unfillable sheet'


def test_a_tapering_slot_is_judged_where_it_closes():
    from shapely.geometry import Polygon
    wedge = trimesh.creation.extrude_polygon(Polygon([(-3, -0.03), (3, -0.5), (3, 0.5), (-3, 0.03)]), 4.0)
    wedge.apply_translation((0, 0, -2))
    block = trimesh.boolean.difference([box(8, 6, 1.5), wedge], engine='manifold')
    found = measured(block)
    assert found['gap'] and found['gap']['mm'] < 0.15, found


def test_a_short_thin_pin_is_named_as_a_risk():
    pin = trimesh.creation.cylinder(radius=0.1, height=0.7, sections=48)
    pin.apply_translation((0, 0, 1.0))
    rep = machines.table(joined(box(5, 3, 1.5), pin), PENDANT)
    assert rep['measures']['spot']['mm'] < 0.25, rep['measures']
    assert rep['printers']['formlabs_form3']['risks'], rep['printers']['formlabs_form3']


def test_a_piece_larger_than_every_flask_is_refused_not_a_crash():
    found = {'size_mm': [500.0, 500.0, 500.0], 'wall': None, 'wire': None}
    machine = {m['id']: m for m in machines.casting_data()['machines']}['schultheiss_vpc100']
    assert machines.judge_caster(found, machine, {'resin': {'answer': 'yes', 'why': [], 'risks': []}})['answer'] == 'no'


def test_a_thin_wall_is_named_by_every_machine_that_takes_it():
    rep = machines.table(joined(box(6, 6, 0.32), box(2, 6, 1.5, (-4, 0, 0))), PENDANT)
    for group in ('printers', 'casters'):
        for name, answer in rep[group].items():
            assert any('wall 0.3' in r for r in answer['risks']), (group, name, answer)


def test_a_flask_with_only_a_height_still_refuses_a_piece_too_tall_for_it():
    found = {'size_mm': [500.0, 500.0, 500.0], 'wall': None, 'wire': None}
    machine = {m['id']: m for m in machines.casting_data()['machines']}['italimpianti_fim10']
    answer = machines.judge_caster(found, machine, {'resin': {'answer': 'yes', 'why': [], 'risks': []}})
    assert answer['answer'] == 'no' and 'taller' in answer['why'][0], answer


def test_a_raised_v_on_solid_metal_is_not_a_thin_wall():
    from shapely.geometry import Polygon
    ridge = trimesh.creation.extrude_polygon(Polygon([(-0.225, 0), (0.225, 0), (0, 0.4)]), 6.0)
    ridge.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    ridge.apply_translation((0, 3, 0.99))
    found = measured(joined(box(8, 8, 2), ridge))
    assert all(found[q] is None or found[q]['mm'] >= 0.4 for q in ('wall', 'wire')), found


def test_castable_names_a_printer_and_a_casting_machine():
    good, thin = machines.table(box(4, 4, 4), PENDANT), machines.table(joined(box(6, 6, .15), box(2, 6, 1.5, (-4, 0, 0))), PENDANT)
    assert machines.no_route(good) == []
    assert machines.no_route(thin)[0].startswith('machines: no casting machine fills it: wall 0.1'), machines.no_route(thin)
    # a printer that prints it, and a casting that fills only the other kind of pattern: still nobody
    pattern = machines.pattern_machines()
    good['printers'] = {n: a | {'answer': 'yes' if pattern[n]['pattern'] == 'resin' else 'no'} for n, a in good['printers'].items()}
    good['casting_process']['resin'] = good['casting_process']['resin'] | {'answer': 'no'}
    told = machines.no_route(good)
    assert told and told[0].startswith('machines: only resin patterns print it and only wax patterns fill'), told


def test_a_printer_counts_only_when_its_pattern_casts():
    from jeweller import factory
    rep = machines.table(box(4, 4, 4), PENDANT)
    kinds = {n: p['pattern'] for n, p in machines.pattern_machines().items()}
    assert set(machines.usable_printers(rep)) == {n for n, a in rep['printers'].items() if a['answer'] == 'yes'}
    rep['casting_process']['wax'] = rep['casting_process']['wax'] | {'answer': 'no'}
    usable = machines.usable_printers(rep)
    old = rep | {'printers': {'dws_xfab' if n == 'dws_029mkiii_hr' else n: a for n, a in rep['printers'].items()}}
    assert machines.usable_printers(old) == usable      # a record signed under the machine's former name
    assert usable and all(kinds[n] == 'resin' for n in usable)
    can, wasted = (next(x for x in factory.machines_said(rep) if x.startswith(said)) for said in ('Can make it', 'Prints it, but'))
    wax = [machines.pattern_machines()[n]['label'] for n in kinds if kinds[n] == 'wax' and rep['printers'][n]['answer'] == 'yes']
    assert wax and all(w not in can and w in wasted for w in wax), (can, wasted)


def test_a_crevice_does_not_depend_on_where_the_samples_fall():
    """A round pin 0.04 mm off a wall, about the smallest crevice that counts: every shift of the piece finds it."""
    pin = trimesh.creation.cylinder(radius=.25, height=1.0, sections=64)
    pin.apply_translation((0, .29, .4))
    piece = joined(box(4, 4, 1, (0, 0, -.5)), box(4, 1, 1, (0, -.5, .4)), pin)
    for shift in (0, .013, .029):
        at = piece.copy()
        at.apply_translation((shift, 0, 0))
        near = [g for g in machines.too_fine(at, PENDANT, .13) if np.linalg.norm(np.subtract(g['at'], (shift, 0, .4))) < .4]
        assert near and near[0]['mm'] < .13, (shift, near)


def plate_less(*tools):
    return trimesh.boolean.difference([box(8, 8, 2, (0, 0, -1)), *tools], engine='manifold')


def v_tool(open_deg, surface_mm):
    """A prism that cuts a V of this opening, this wide at z = 0, along y."""
    from shapely.geometry import Polygon
    slope = 2 * np.tan(np.radians(open_deg / 2))
    depth, above = surface_mm / slope, .5
    half = (depth + above) * slope / 2
    tool = trimesh.creation.extrude_polygon(Polygon([(0, -depth), (half, above), (-half, above)]), 9)
    tool.apply_translation((0, 0, -4.5))
    tool.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    return tool


def refused_for_a_cut(rep):
    assert all((a['answer'] == 'no') == bool(a['why']) for a in rep['printers'].values())
    return {n for n, a in rep['printers'].items() if any(w.startswith('V cut') for w in a['why'])}


def test_an_open_v_cut_is_refused_where_the_pixel_is_too_coarse():
    coarse = {'formlabs_form3', 'asiga_pro4k', 'b9_core_xl', 'asiga_max2_62'}           # 0.17, 0.13, 0.13, 0.124 mm
    for open_deg, surface, refusing in ((90, .22, coarse), (70, .30, {'formlabs_form3'})):
        rep = machines.table(plate_less(v_tool(open_deg, surface)), PENDANT)
        cut = rep['measures']['cut']
        assert cut and abs(cut['mm'] - surface / 2) < .005 and abs(cut['open_deg'] - open_deg) <= 1, cut
        assert abs(cut['surface_mm'] - surface) < .02 and abs(cut['at'][0]) < .02, cut
        no = {n for n, a in rep['printers'].items() if a['answer'] == 'no'}
        assert no == refusing == refused_for_a_cut(rep), (open_deg, no)
        for a in rep['printers'].values():
            assert machines.OPEN_GROOVES not in a['unknown'] and machines.ROUND_GROOVES in a['unknown'], a
        assert 'no maker figure for the smallest detail' in rep['printers']['solidscape_s300']['unknown']


def test_a_turned_v_cut_and_two_that_cross_read_the_same():
    slanted = v_tool(70, .30)
    slanted.apply_transform(trimesh.transformations.rotation_matrix(.7, (0, 0, 1)))
    piece = plate_less(v_tool(90, .22), slanted)
    piece.apply_transform(trimesh.transformations.rotation_matrix(1.1, (.3, .5, .8)))
    found = cuts.find(piece)[0]
    assert {round(c['open_deg'], -1) for c in found} == {90, 70}, found
    assert all(abs(c['mm'] - (.11 if c['open_deg'] > 80 else .15)) < .005 for c in found), found


def from_field(field, step=.03):
    """The metal where field(x, y, z) < 0, as the bench's grids mesh it: within 2 mm of the middle."""
    from skimage import measure
    axis = np.arange(-2.2, 2.2, step)
    x, y, z = np.meshgrid(axis, axis, axis, indexing='ij', sparse=True)
    block = np.maximum(np.maximum(abs(x), abs(y)) - 2, -z - 2)
    solid = np.maximum(block, field(x, y, z)).astype(np.float32)
    points, faces, _, _ = measure.marching_cubes(solid, 0, spacing=(step,) * 3)
    mesh = trimesh.Trimesh(points - 2.2, faces)
    assert mesh.volume > 0
    return mesh


def test_a_v_cut_on_a_grid_mesh_is_found_within_a_cell():
    def v_90(x, y, z):
        return np.maximum(z, np.sqrt(.5) * (z + .11 - abs(x * np.cos(.4) + y * np.sin(.4))))
    found = cuts.find(from_field(v_90))[0]
    assert len(found) == 1 and abs(found[0]['mm'] - .11) < .03, found


def test_smooth_open_curvature_is_no_cut():
    def dish(x, y, z):
        return np.maximum(z, 3 - np.sqrt(x ** 2 + y ** 2 + (z - 2.9) ** 2))

    def filleted_corner(x, y, z):
        return .3 - np.hypot(np.maximum(.3 - x, 0), np.maximum(.3 - z, 0))

    def waves(x, y, z):
        return z + .05 * np.sin(6 * x) * np.cos(5 * y)
    for shape in (dish, filleted_corner, waves):
        assert cuts.find(from_field(shape)) == ([], []), shape.__name__


def test_coarse_facets_a_corner_and_a_step_are_no_cuts():
    """Their edges turn sharply enough to be looked at, and none has the two lips of a cut."""
    from shapely.geometry import Point, Polygon
    ball = trimesh.creation.icosphere(subdivisions=2, radius=6)
    ball.apply_translation((0, 0, 5.8))
    corner = Polygon([(0, 0), (3, 0), (3, 1), (1.4, 1), (1, 1.4), (1, 3), (0, 3)])
    filleted = corner.difference(Point(1.4, 1.4).buffer(.4, quad_segs=6))
    shapes = {'dish': plate_less(ball), 'corner': joined(box(4, 4, 1), box(1, 4, 3, (-1.5, 0, 1))),
              'step': joined(box(8, 8, 2), box(3, 8, .15, (0, 0, 1.07))),
              'fillet': trimesh.creation.extrude_polygon(filleted, 4)}
    for name, shape in shapes.items():
        assert len(cuts._seeds(cuts._connected(shape)).P), f'{name}: no edge was looked at'
        assert cuts.find(shape) == ([], []), name


def test_a_cut_too_open_to_judge_is_said_not_judged():
    rep = machines.table(plate_less(v_tool(135, .22)), PENDANT)
    assert rep['measures']['cut'] is None and rep['measures']['unmeasured_cuts'], rep['measures']
    assert any('not judged' in u for u in rep['printers']['formlabs_form3']['unknown']), rep['printers']['formlabs_form3']
    assert rep['printers']['formlabs_form3']['answer'] == 'yes'
    assert not any('not judged' in u for u in rep['printers']['asiga_max_x27']['unknown'])


def test_every_limit_has_a_source():
    for name, p in machines.pattern_machines().items():
        assert p['build_mm'] and p['castable'] and p['pattern'] in ('resin', 'wax'), name
        assert any(r.startswith('printer.table.') for r in p['rows']), name
        for q, v in (p.get('minimums') or {}).items():
            assert q in machines.QUANTITIES and v['url'].startswith('https://'), (name, q)
    data = machines.casting_data()
    assert len(data['machines']) >= 8
    for m in data['machines'] + list(data['process_floor'].values()):
        assert m['url'].startswith('https://'), m


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed')
    sys.exit(0)
