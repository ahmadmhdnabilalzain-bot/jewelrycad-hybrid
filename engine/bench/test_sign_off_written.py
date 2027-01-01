"""What a sign-off must never leave unmeasured, part 2 (test_sign_off_complete.py, split to stay under the CI runner's time
limit for one file): the written file, walls and slits, weight and gold, the photo checks.

    uv run python engine/bench/test_sign_off_written.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import export  # noqa: E402
import seats  # noqa: E402
from bench import break_through, checklist, stone_plan  # noqa: E402
from jeweller import __main__ as jeweller  # noqa: E402
from bench.test_break_through import drill, piece as drilled  # noqa: E402
import design_spec  # noqa: E402
import final_check  # noqa: E402
from cad import bracelets  # noqa: E402
from cad.bracelets import chain  # noqa: E402
from bench.test_sign_off_complete import about, signed, sheet, ring  # noqa: E402


def test_a_wall_under_what_a_casting_service_takes_is_noted():
    plate = m3d.Manifold.cube([12, 12, 0.3], True)
    for man, noted in ((plate, True), (m3d.Manifold.cube([12, 12, 0.9], True), False)):
        rep, _ = sheet(man, checklist.Order('pendant', length_mm=12))
        assert any('RISKY' in n and '0.5 mm' in n for n in rep['notes']) is noted, rep['notes']


def test_walls_under_the_wax_figure_are_one_remark_on_the_sheet_and_no_refusal():
    order = checklist.Order('pendant', length_mm=12)
    for wall, told in ((0.5, True), (1.2, False)):
        rep, text = sheet(m3d.Manifold.cube([12, 12, wall], True), order)
        assert ('walls under 0.8 mm' in text) is told, (wall, text[:600])
        assert not [f for f in rep['failing'] if '0.8 mm' in f], rep['failing']


def test_a_slit_inside_one_casting_that_metal_would_fill_is_noted():
    band = ring(1.2, width=3.0)
    for gap, noted in ((0.05, True), (1.0, False)):     # the slit runs half way through the band's width
        slit = m3d.Manifold.cube([gap, 4, 2], True).translate([0, 1.5, 17.35 / 2 + 0.6])
        rep, _ = sheet(band - slit, checklist.Order('ring', inner_diameter_mm=17.35))
        assert any('narrow gap' in n and '0.4 mm' in n for n in rep['notes']) is noted, (gap, rep['notes'])


def test_a_hole_under_what_investment_keeps_open_is_noted():
    """CS-06 again: a 0.15 mm hole has so few samples that they did not find their opposite wall, and nothing was said."""
    band = ring(1.2, width=3.0)
    hole = m3d.Manifold.cylinder(6, 0.075, 0.075, 32).translate([0, 0, 17.35 / 2 - 2])
    rep, _ = sheet(band - hole, checklist.Order('ring', inner_diameter_mm=17.35))
    assert any('narrow gap' in n for n in rep['notes']), rep['notes']


def test_the_closure_check_finds_the_meshes_without_their_tables():
    """met451447, 4.3 million facets: closures.check takes 4.4 GB more, on top of 9.9 GB of tables that every mesh can make again."""
    held, real = [], checklist.closures.check

    def look(sent, *rest, **named):
        held.append(sorted(k for k in sent._cache.cache if 'normals' not in k))
        return real(sent, *rest, **named)
    checklist.closures.check = look
    try:
        rep, _ = sheet(ring(1.2, width=3.0), checklist.Order('ring', inner_diameter_mm=17.35))
    finally:
        checklist.closures.check = real
    assert held and not [k for k in held[0] if k in ('triangles_tree', 'face_adjacency', 'triangles_center', 'vertex_faces', 'edges_unique')], held
    assert rep['notes']


def test_what_the_export_changed_is_what_gets_graded():
    block = m3d.Manifold.cube([8, 8, 2], True)
    fin = seats.manifold_to_trimesh(block + m3d.Manifold.cube([0.08, 6, 6], True).translate([0, 0, 3.9]))
    order = checklist.Order('pendant', length_mm=8)
    assert not [f for f in signed(block, order) if 'thickness' in f]
    real = export.clean_for_stl
    export.clean_for_stl = lambda mesh, **_: (fin, {'rounds': 1, 'flips': 0, 'rods': 1})    # a seal that left a fin
    try:
        failing = signed(block, order)
    finally:
        export.clean_for_stl = real
    assert [f for f in failing if 'thickness' in f], failing


def test_fancy_stones_end_to_end_need_the_cast_in_place_gap():
    for gap, told in ((0.06, True), (0.2, False)):
        pair = [export.Stone('emerald', (7.0, 5.0), (x, 0.0, 0.0), setting='pave') for x in (0.0, 7.0 + gap)]
        plate = seats.manifold_to_trimesh(m3d.Manifold.cube([20, 8, 1], True).translate([3.5, 0, -6]))
        problems = stone_plan.plan(plate, pair, 'cz', 18, 'yellow', True)['problems']
        assert any('girdles' in p for p in problems) is told, (gap, problems)


def test_a_photo_that_could_not_be_compared_stops_the_sign_off():
    p = drilled(drill(3, 1, .6))
    noise = Image.fromarray(np.random.default_rng(0).integers(0, 255, (600, 600, 3), np.uint8))
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(p.metal, [], p.order, d, photo_stones=[], holes=break_through.check(p, noise))
    assert [f for f in rep['failing'] if f.startswith('holes: not measured')], rep['failing']


def test_a_gold_nobody_makes_is_refused_when_the_order_is_taken():
    for karat in ('22k', '21k'):
        for colour in ('white', 'rose'):
            try:
                checklist.Order('ring', karat, colour)
            except ValueError as refused:
                assert f'no {karat} {colour} gold' in str(refused)
            else:
                raise AssertionError(f'{karat} {colour} was taken')
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / 'job'
        try:
            jeweller.main(['--photo', 'none.png', '--out', str(out), '--kind', 'pendant', '--karat', '22k', '--colour', 'rose'])
        except SystemExit as stop:
            assert stop.code == 2 and not out.exists(), stop.code
        else:
            raise AssertionError('the command line took 22k rose')


def test_the_weight_the_files_state_is_checked_against_the_stl():
    band, order = ring(1.0), checklist.Order('ring', inner_diameter_mm=17.35)
    assert not [f for f in signed(band, order) if 'weight.claim' in f]
    real = export.DENSITY[order.metal]
    export.DENSITY[order.metal] = 12.6          # the sheet weighs another alloy than the order's
    try:
        failing = signed(band, order)
    finally:
        export.DENSITY[order.metal] = real
    assert [f for f in failing if 'weight.claim' in f], failing


def test_a_flat_thin_sheet_is_not_called_lumpy():
    failing = signed(m3d.Manifold.cube([12, 12, 0.2], True), checklist.Order('pendant', length_mm=12))
    assert not [f for f in failing if 'lumpy' in f], failing


def test_ordered_lettering_the_piece_does_not_declare_stops_the_sign_off():
    order = checklist.Order('pendant', length_mm=20, ordered_text='AMIR')
    failing = signed(m3d.Manifold.cube([12, 20, 2], True), order, photo_stones=[])
    assert about(failing, 'lettering: the order asks for "AMIR"'), failing


def test_a_chain_laid_straight_is_measured_end_to_end_with_its_play_and_clasp():
    for kind in ('curb', 'cable'):
        spec = design_spec.from_dict({'piece': {'category': 'bracelet', 'type': 'bracelet.link'}, 'notes': f'{kind} chain'})
        read = bracelets.read(spec, bracelets.Order(length_mm=180), karat=18)
        built = chain.build(bracelets.Design(read.kind, read.order, (), 18))
        got = checklist.loop_length(built)
        assert got is not None and abs(got - built.size_mm) <= final_check.LENGTH_TOL_MM, (kind, got, built.size_mm)


def chain_bracelet(length: int):
    spec = design_spec.from_dict({'piece': {'category': 'bracelet', 'type': 'bracelet.link'}, 'notes': 'curb chain'})
    read = bracelets.read(spec, bracelets.Order(length_mm=length), karat=18)
    return chain.build(bracelets.Design(read.kind, read.order, (), 18))


def test_a_chain_is_measured_from_the_written_file_and_a_short_one_fails():
    order = checklist.Order('bracelet', length_mm=180)
    for length, cut, wanted in ((180, 0, 'pass'), (170, 0, 'fail'), (180, 4, 'fail')):
        built = chain_bracelet(length)
        links = [m for _, m in built.parts][:len(built.parts) - cut]     # cut: the file holds fewer links than the build
        with tempfile.TemporaryDirectory() as d:
            trimesh.util.concatenate([seats.manifold_to_trimesh(m) for m in links]).export(f'{d}/sent.stl')
            sent = trimesh.load(f'{d}/sent.stl')
        got = checklist.loop_length(built, sent)
        exp = checklist.expected(order, [], built_length_mm=got)
        said = [r.status for r in final_check.check_bracelet_size(sent, exp)]
        assert said == [wanted], (length, cut, got, said)


def test_a_ring_ordered_as_a_chain_is_refused_by_name():
    ring = m3d.Manifold.cylinder(2, 12, 12, 96, True) - m3d.Manifold.cylinder(3, 10, 10, 96, True)
    found = about(signed(ring, checklist.Order('bracelet', length_mm=180), photo_stones=[]),
                  'size: not measured', 'bracelet.length')
    assert found, found


def test_a_spec_sheet_that_says_other_figures_than_the_file_is_refused():
    band = trimesh.creation.annulus(8.675, 10.4, 3.0, sections=128)
    order = checklist.Order('ring', inner_diameter_mm=17.35, design='sheet')
    stone = export.Stone('round', (1.5,), (0, 0, 10.4), setting='pave', material='cz')
    meta = {'design': 'sheet', 'metal': order.metal, 'inner_diameter_mm': 17.35}
    true = export.metal_report(band, meta)
    with tempfile.TemporaryDirectory() as d:
        def told(name, meta=meta, stones=(stone,), report=true) -> list[str]:
            pdf = export.spec_sheet(meta, band, list(stones), Path(d) / f'{name}.pdf', previews=[], report=report)
            return checklist.sheet_problems(pdf, band, [stone], order)
        assert told('true') == []
        heavier = true | {'weights_g': {k: v + .3 for k, v in true['weights_g'].items()}}
        wrong = {'weight': told('w', report=heavier),
                 'metal': told('m', meta=meta | {'metal': 'gold_14k_yellow'}),
                 'stone': told('s', stones=(stone, stone)),
                 'ring size': told('r', meta=meta | {'inner_diameter_mm': 16.0}),
                 'overall size': told('e', report=true | {'extents_mm': [30.0, 30.0, 3.0]})}
        for what, lines in wrong.items():
            assert any(line.startswith('sheet: ') and what in line for line in lines), (what, lines)


def test_a_long_material_and_size_are_found_on_the_sheet_and_a_missing_row_is_not():
    """A row that wraps in its cell was told as not on the sheet (N7's and r7's sign-offs)."""
    band = trimesh.creation.annulus(8.675, 10.4, 3.0, sections=128)
    order = checklist.Order('ring', inner_diameter_mm=17.35, design='sheet')
    long = export.Stone('pear', (10.46, 8.07), (0, 0, 10.4), setting='prong', material='chrysoberyl_cz')
    longer = export.Stone('wedge', (3.83, 3.79), (0, 0, -10.4), setting='bezel', material='synthetic_alexandrite_cz')
    meta = {'design': 'sheet', 'metal': order.metal, 'inner_diameter_mm': 17.35}
    with tempfile.TemporaryDirectory() as d:
        pdf = export.spec_sheet(meta, band, [long, longer], Path(d) / 'a.pdf', previews=[], report=export.metal_report(band, meta))
        assert checklist.sheet_problems(pdf, band, [long, longer], order) == []
        pdf = export.spec_sheet(meta, band, [long], Path(d) / 'b.pdf', previews=[], report=export.metal_report(band, meta))
        said = checklist.sheet_problems(pdf, band, [long, longer], order)
        assert any('stone row "wedge' in s for s in said) and not any('stone row "pear' in s for s in said), said


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)


def test_a_stone_missing_from_the_count_of_the_reading_is_refused():
    plate = seats.manifold_to_trimesh(m3d.Manifold.cube([8, 8, 2], True))
    stones = [export.Stone('round', (1.5,), (x, 0.0, 1.0), setting='pave', material='cz') for x in (-2.0, 2.0)]
    for counts, told in ((None, False), ({'pave': (2, 0)}, False), ({'pave': (1, 1)}, False),
                         ({'pave': (2, 0), 'centre': (1, 0)}, True)):
        order = checklist.Order('pendant', length_mm=8, stone_counts=counts)
        with tempfile.TemporaryDirectory() as d:
            failing = checklist.sign_off(plate, stones, order, d, photo_stones=[])['failing']
        assert any(f.startswith('stones: 2 in the piece') for f in failing) is told, (counts, failing)


def test_a_bought_chain_is_named_and_the_cast_part_is_measured_in_the_file():
    head = seats.manifold_to_trimesh(m3d.Manifold.cube([8.8, 6, 2], True))
    for cast_mm, ok in ((8.8, True), (12.0, False)):
        order = checklist.Order('necklace', length_mm=cast_mm, chain_bought_mm=441.0)
        with tempfile.TemporaryDirectory() as d:
            rep = checklist.sign_off(head, [], order, d, photo_stones=[])
            text = final_check.pdf_text(Path(rep['files']['pdf']))
        sized = [f for f in rep['failing'] if 'necklace.length' in f or f.startswith(('size:', 'sheet:'))]
        assert (not sized) is ok, (cast_mm, sized)
        assert 'bought chain 441 mm' in ' '.join(text.split()), text[-600:]
