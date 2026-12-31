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

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import export  # noqa: E402
import seats  # noqa: E402
import weight  # noqa: E402
import final_check  # noqa: E402
from bench import checklist  # noqa: E402
from cad.bracelets import model  # noqa: E402
from bench.test_length_ruler import bracelet  # noqa: E402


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


def loop_of_links(length: float, open_by: int = 0):
    """Interlocked links closed round that length, their joints stated; open_by links left out."""
    built, k = bracelet(171.0), length / 180          # pulls out to 180 (30 joints of 0.3); scaled whole
    built.parts = [(n, m.scale([k, k, k])) for n, m in built.parts]
    built.joints = [(x, y, tuple(k * v for v in c)) for x, y, c in built.joints]
    if open_by:
        built.parts = built.parts[:-open_by]
        names = {n for n, _ in built.parts}
        built.joints = [j for j in built.joints if j[0] in names and j[1] in names]
    return built.metal(), built, len(built.parts)


def test_a_length_is_measured_on_the_assembly_not_taken_from_the_script():
    for kind in ('necklace', 'bracelet'):
        for built, open_by, wanted in ((180, 0, []), (60, 0, [f'{kind}.length']), (180, 8, ['size: not measured'])):
            man, assembly, n = loop_of_links(built, open_by=open_by)
            order = checklist.Order(kind, bodies=n, length_mm=180, built_length_mm=180)    # the script's claim
            found = about(signed(man, order, assembly=assembly), f'{kind}.length', 'size: not measured')
            assert [f.startswith(w) for f, w in zip(found, wanted)] == [True] * len(wanted) and len(found) == len(wanted), (
                kind, built, open_by, found)


def test_the_sheet_says_the_pulled_length_and_the_play():
    man, assembly, n = loop_of_links(180)
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(seats.manifold_to_trimesh(man), [], checklist.Order('bracelet', bodies=n, length_mm=180), d,
                                 assembly=assembly, photo_stones=[])
    assert '180 mm pulled straight; 9.0 mm play' in rep['remarks'], rep['remarks']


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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
