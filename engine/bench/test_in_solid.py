"""What the reading lists must be in the finished solid, or be refused by name (audit 2026-12-23, CC-06).

    uv run python engine/bench/test_in_solid.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import seats

from bench import in_solid, reading

BAND = m3d.Manifold.cylinder(3, 10, 10, 128, True) - m3d.Manifold.cylinder(4, 8.7, 8.7, 128, True)
TABLE = m3d.Manifold.cube((8, 2.5, 6), True).translate((0, 10.6, 0)) - m3d.Manifold.cylinder(8, 8.7, 8.7, 128, True)


def mesh(man):
    return seats.manifold_to_trimesh(man)


def said(*elements: tuple) -> reading.Reading:
    return reading.parse({'kind': 'ring.signet', 'worn': 'on a finger', 'metal': '18k yellow', 'size': 'US 7',
                          'elements': [{'name': n, 'count': c, 'technique': t, 'role': 'main'} for n, t, c in elements]},
                         'reading.yaml')


SIGNET = said(('shank.plain', 'plain', 1), ('head.signet_table', 'plain', 1))


def check(read, metal, claimed=(), **more) -> list[str]:
    return in_solid.problems(read, mesh(metal), [(n, mesh(m)) for n, m in claimed], **more)


def test_a_signet_delivered_as_a_bare_band_is_refused_by_name() -> None:
    none = check(SIGNET, BAND)
    assert any('head.signet_table' in p and 'no solid' in p for p in none), none
    air = check(SIGNET, BAND, [('shank.plain', BAND), ('head.signet_table', TABLE)])
    assert any('head.signet_table' in p and '0 of 1' in p for p in air), air
    twice = check(SIGNET, BAND, [('shank.plain', BAND), ('head.signet_table', BAND)])
    assert any('same metal' in p for p in twice), twice
    assert check(SIGNET, BAND + TABLE, [('shank.plain', BAND), ('head.signet_table', TABLE)]) == []


def test_every_copy_of_an_element_must_be_there() -> None:
    read = said(('motif.leaf', 'plain', 2))
    leaf = m3d.Manifold.sphere(1.0, 32)
    one = leaf.translate((0, 10, 0))
    other = leaf.translate((10, 0, 0))
    assert check(read, BAND + one + other, [('motif.leaf', one), ('motif.leaf', other)]) == []
    short = check(read, BAND + one, [('motif.leaf', one), ('motif.leaf', other)])
    assert any('1 of 2' in p for p in short), short


def test_an_engraving_and_a_hammered_skin_are_cuts_that_must_be_there() -> None:
    table = BAND + TABLE
    groove = m3d.Manifold.cube((5, 0.3, 0.4), True).translate((0, 11.85, 0))
    for technique in ('engraving.hand', 'texture.hammered'):
        read = said(('head.signet_table', technique, 1))
        assert check(read, table - groove, [('head.signet_table', groove)]) == [], technique
        assert check(read, table, [('head.signet_table', groove)]), f'{technique}: nothing was cut'
        assert check(read, table, [('head.signet_table', TABLE)]), f'{technique}: the plain table is not a cut'
        lying = groove.translate((0, 0.2, 0))       # just outside the table's face: air, but no wall of the metal
        assert check(read, table, [('head.signet_table', lying)]), f'{technique}: a body over the skin is not a cut'


def test_openwork_must_be_pierced() -> None:
    plate = m3d.Manifold.cube((12, 12, 1), True)
    holes = plate
    for x in (-3, 0, 3):
        holes -= m3d.Manifold.cylinder(2, 1, 1, 32, True).translate((x, 0, 0))
    read = said(('motif.leaf', 'openwork.pierced_sheet', 1))
    assert check(read, holes, [('motif.leaf', holes)]) == []
    solid = check(read, plate, [('motif.leaf', plate)])
    assert any('motif.leaf' in p and 'ways through' in p for p in solid), solid


def test_enamel_and_a_bench_finish_must_be_declared() -> None:
    enamel = said(('head.signet_table', 'enamel.champleve', 1))
    claimed = [('head.signet_table', TABLE)]
    missing = check(enamel, BAND + TABLE, claimed)
    assert any('enamel' in p for p in missing), missing
    assert check(enamel, BAND + TABLE, claimed, fills=[('enamel_blue', mesh(TABLE))]) == []
    satin = said(('head.signet_table', 'texture.satin_brushed', 1))
    assert any('satin_yellow' in p for p in check(satin, BAND + TABLE, claimed))
    assert check(satin, BAND + TABLE, claimed, plated=[('satin_yellow', mesh(TABLE))]) == []


def test_a_claim_for_something_the_reading_does_not_list_is_said() -> None:
    wrong = check(said(('shank.plain', 'plain', 1)), BAND, [('shank.plain', BAND), ('motif.leaf', TABLE)])
    assert any('does not list' in p for p in wrong), wrong


def test_a_solid_that_shows_nowhere_is_not_an_element() -> None:
    """CC-06 again: a block cut out of the plain band's own metal was taken for the motif."""
    buried = m3d.Manifold.cube((0.6, 2, 2), True).translate((9.35, 0, 0))
    hidden = check(said(('motif.leaf', 'plain', 1)), BAND, [('motif.leaf', buried)])
    assert any('0 of 1' in p for p in hidden), hidden


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
