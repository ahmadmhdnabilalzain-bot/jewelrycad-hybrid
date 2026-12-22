"""engine/bench/machines: the piece measured once, every machine answering from a sourced limit.

    python test_machines.py          # from engine/, no network
"""
from __future__ import annotations

import sys

import numpy as np
import trimesh

import castability
import printers
from bench import machines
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
