"""engine/bench/machines: the piece measured once, every machine answering from a sourced limit.

    python test_machines.py          # from engine/, no network
"""
from __future__ import annotations

import sys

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
    return machines.measure(castability.analyse(mesh.triangles, kind='pendant')[1])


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
    answer = machines.judge_printer(found, {**machines.pattern_machines()['formlabs_form4'], **profile})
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
