"""What a sign-off must never leave unmeasured (audit 2026-12-23): the size of every kind of piece, what holds separate
castings, and the stones against the photo.

    uv run python engine/bench/test_sign_off_complete.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
from PIL import Image

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import export  # noqa: E402
import seats  # noqa: E402
import weight  # noqa: E402
import final_check  # noqa: E402
from bench import break_through, checklist, stone_plan  # noqa: E402
from jeweller import __main__ as jeweller  # noqa: E402
from test_break_through import drill, piece as drilled  # noqa: E402
from cad.bracelets import model  # noqa: E402


def signed(man, order: checklist.Order, **more) -> list[str]:
    with tempfile.TemporaryDirectory() as d:
        return checklist.sign_off(seats.manifold_to_trimesh(man), [], order, d, **more)['failing']


def sheet(man, order: checklist.Order) -> tuple[dict, str]:
    """(the report, the spec sheet's text)."""
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(seats.manifold_to_trimesh(man), [], order, d, photo_stones=[])
        return rep, final_check.pdf_text(rep['files']['pdf'])


def drops(height: float) -> m3d.Manifold:
    one = m3d.Manifold.cube([6, height, 2], True)
    return one + one.translate([12, 0, 0])


def about(failing: list[str], *names: str) -> list[str]:
    return [f for f in failing if f.startswith(names)]


def signed_with_the_file_replaced(built, written) -> dict:
    """The report when the STL on disk is not the mesh the build holds."""
    deliver = export.deliver

    def other_file(*args, **kw):
        files = deliver(*args, **kw)
        seats.manifold_to_trimesh(written).export(files['stl'])
        return files

    export.deliver = other_file
    try:
        with tempfile.TemporaryDirectory() as d:
            return checklist.sign_off(seats.manifold_to_trimesh(built), [], checklist.Order('pendant', length_mm=20), d,
                                      photo_stones=[])
    finally:
        export.deliver = deliver


def test_castability_is_judged_on_the_written_file_not_the_built_mesh():
    clean = m3d.Manifold.cube([12, 20, 4], True)
    webbed = clean + m3d.Manifold.cube([8, 6, .1], True).translate([9.9, 0, 0])
    bad = signed_with_the_file_replaced(clean, webbed)
    assert not bad['castable'] and about(bad['failing'], 'casting: thickness'), bad['failing']
    good = signed_with_the_file_replaced(webbed, clean)
    assert not about(good['failing'], 'casting: thickness'), good['failing']
    said = [n for n in good['notes'] if n.startswith('built mesh and written file differ')]
    assert said and 'volume' in said[0] and 'thinnest wall' in said[0], good['notes']


def test_an_earring_pair_is_held_to_the_ordered_length():
    order = checklist.Order('earrings', bodies=2, length_mm=40)
    assert about(signed(drops(150), order), 'earring.length')
    assert not about(signed(drops(40), order), 'earring.length', 'size')


def test_a_pendant_is_held_to_the_ordered_size_bail_or_not():
    order = checklist.Order('pendant', length_mm=20)
    assert not about(signed(m3d.Manifold.cube([12, 20, 2], True), order), 'pendant.size', 'size')
    assert not about(signed(m3d.Manifold.cube([12, 24, 2], True), order), 'pendant.size')     # 4 mm of cast bail
    for wrong in (2.0, 200.0):
        assert about(signed(m3d.Manifold.cube([wrong * 0.6, wrong, 2], True), order), 'pendant.size'), wrong


def test_a_hung_piece_with_no_ordered_size_is_not_signed_off():
    for kind, bodies in (('pendant', 1), ('necklace', 1), ('earrings', 2)):
        man = drops(30) if bodies == 2 else m3d.Manifold.cube([12, 20, 2], True)
        assert about(signed(man, checklist.Order(kind, bodies=bodies)), 'size: not measured'), kind


def assembly_of(parts: list, links: list):
    return model.Piece('necklace', [(f'part {i}', m) for i, m in enumerate(parts)], 0.0, 0.0,
                       links=[(f'part {a}', f'part {b}') for a, b in links])


def test_separate_castings_that_nothing_joins_are_refused_for_every_kind():
    disc = m3d.Manifold.cylinder(2, 6, 6, 64, True)
    two = disc + disc.translate([30, 0, 0])
    for kind, size in (('necklace', 450), ('pendant', 42), ('ring', None)):
        order = checklist.Order(kind, bodies=2, length_mm=size, inner_diameter_mm=17.35 if kind == 'ring' else None)
        assert about(signed(two, order), 'links: not measured'), kind
    order = checklist.Order('necklace', bodies=2, length_mm=450)
    apart = [disc, disc.translate([30, 0, 0])]
    assert about(signed(two, order, assembly=assembly_of(apart, [(0, 1)])), 'assembly: holds')


def test_the_two_of_a_pair_need_not_hold_each_other():
    drop = m3d.Manifold.cube([6, 30, 2], True)
    pair = drop + drop.translate([12, 0, 0])
    order = checklist.Order('earrings', bodies=2, length_mm=30)
    assert not about(signed(pair, order), 'links', 'assembly')


def test_a_sign_off_with_no_photo_count_is_refused_even_with_no_stones_listed():
    band = m3d.Manifold.cylinder(2, 10, 10, 96, True) - m3d.Manifold.cylinder(4, 8.675, 8.675, 96, True)
    order = checklist.Order('ring', inner_diameter_mm=17.35)
    assert any('not measured' in f for f in about(signed(band, order), 'stones.count'))
    assert not about(signed(band, order, photo_stones=[]), 'stones.count')


def loop_of_beads(length: float, n: int = 24, open_by: int = 0):
    """Beads round a circle of that circumference, each declared linked to the next; open_by beads left out."""
    r, step = length / (2 * np.pi), 2 * np.pi / n
    beads = [m3d.Manifold.sphere(1.0, 32).translate([r * np.cos(i * step), r * np.sin(i * step), 0])
             for i in range(n - open_by)]
    links = [(i, (i + 1) % n) for i in range(n - open_by - (1 if open_by else 0))]
    return m3d.Manifold.batch_boolean(beads, m3d.OpType.Add), assembly_of(beads, links), len(beads)


def test_a_length_is_measured_on_the_assembly_not_taken_from_the_script():
    for kind in ('necklace', 'bracelet'):
        for built, open_by, wanted in ((180, 0, []), (60, 0, [f'{kind}.length']), (180, 8, ['size: not measured'])):
            man, assembly, n = loop_of_beads(built, open_by=open_by)
            order = checklist.Order(kind, bodies=n, length_mm=180, built_length_mm=180)    # the script's claim
            found = about(signed(man, order, assembly=assembly), f'{kind}.length', 'size: not measured')
            assert [f.startswith(w) for f, w in zip(found, wanted)] == [True] * len(wanted) and len(found) == len(wanted), (
                kind, built, open_by, found)


def test_the_alloy_filed_is_the_alloy_weighed():
    for karat in ('14k', '18k'):
        for colour in ('yellow', 'white', 'rose'):
            name = checklist.Order('ring', karat, colour).metal
            assert export.METALS[name]['density'] == weight.density(karat, colour), (name, karat, colour)
    assert checklist.Order('ring', '14k', 'white').metal.endswith('_pd')     # engine_defaults: palladium is the default


def ring(wall: float, width: float = 2.0) -> m3d.Manifold:
    r = 17.35 / 2
    return (m3d.Manifold.cylinder(width, r + wall, r + wall, 360, True)
            - m3d.Manifold.cylinder(width + 2, r, r, 360, True)).rotate([90, 0, 0])


def test_soft_gold_is_told_to_the_factory():
    for karat, told in (('22k', True), ('18k', False)):
        rep, text = sheet(ring(1.0), checklist.Order('ring', karat, inner_diameter_mm=17.35))
        assert any(f'{karat} minimum' in n for n in rep['notes']) is told, rep['notes']
        assert ('may bend' in text) is told


def test_a_wall_under_what_a_casting_service_takes_is_noted():
    plate = m3d.Manifold.cube([12, 12, 0.3], True)
    for man, noted in ((plate, True), (m3d.Manifold.cube([12, 12, 0.9], True), False)):
        rep, _ = sheet(man, checklist.Order('pendant', length_mm=12))
        assert any('RISKY' in n and '0.5 mm' in n for n in rep['notes']) is noted, rep['notes']


def test_a_slit_inside_one_casting_that_metal_would_fill_is_noted():
    band = ring(1.2, width=3.0)
    for gap, noted in ((0.05, True), (1.0, False)):     # the slit runs half way through the band's width
        slit = m3d.Manifold.cube([gap, 4, 2], True).translate([0, 1.5, 17.35 / 2 + 0.6])
        rep, _ = sheet(band - slit, checklist.Order('ring', inner_diameter_mm=17.35))
        assert any('narrow gap' in n and '0.4 mm' in n for n in rep['notes']) is noted, (gap, rep['notes'])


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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
