"""A pocket cut behind a stone that nobody declares is told (bench.under_stone), and never refused. Planted: a flat ruby and
a round diamond over a closed pocket, which final_check's wall.hollow passes in silence. Beside them what must stay quiet:
the same seats solid, drilled through, a shallow saw mark, and an open gallery. Run: python -P test_under_stone.py"""
import tempfile
import warnings
from pathlib import Path

import manifold3d as m3d

import export
import final_check
import seats as S
from bench import checklist, under_stone

warnings.filterwarnings('ignore')

RUBY = export.Stone('cabochon', (5.0, 5.0), (0.0, 0.0, -0.5), (0, 0, 1), 'bezel', (1, 0, 0), 'ruby', {'dome_mm': 1.5})
ROUND = export.Stone('round', (5.0,), (0.0, 0.0, 0.0), (0, 0, 1), 'bezel')


def tube(r: float, lo: float, hi: float):
    return m3d.Manifold.cylinder(hi - lo, r, circular_segments=120).translate((0, 0, lo))


def plate(*cuts, thick: float = 4.5):
    body = m3d.Manifold.cube((9.0, 9.0, thick), True).translate((0, 0, -thick / 2))
    for cut in cuts:
        body -= cut
    return body


FLAT = tube(2.53, -0.5, 1.0)                                                            # the ruby's level seat
CONE = m3d.Manifold.cylinder(2.3, 0.05, 2.55, 120).translate((0, 0, -2.3)) + tube(2.55, -0.01, 1.0)   # the round one's
POCKET = tube(1.9, -4.0, -0.4)                                                          # 0.5 mm of metal behind it


def said(body, stone, hollow=None) -> list[str]:
    return under_stone.said(S.manifold_to_trimesh(body), [stone], hollow)


def test_an_undeclared_pocket_under_a_flat_stone_is_told() -> None:
    body = plate(FLAT, POCKET)
    got, row = said(body, RUBY), under_stone.rooms(S.manifold_to_trimesh(body), [RUBY])[0]
    assert len(got) == 1 and 'closed pocket' in got[0] and 'Order.hollow' in got[0], got
    assert abs(row['deep_mm'] - 3.5) < 0.05 and abs(row['behind_mm'] - 0.5) < 0.05, row
    assert abs(row['room_mm3'] - 3.5 * 3.1416 * 1.9 ** 2) < 2.0, row


def test_an_undeclared_pocket_under_a_cut_stone_is_told() -> None:
    got = said(plate(CONE, POCKET), ROUND)
    assert len(got) == 1, got


def test_the_wall_check_alone_says_nothing_of_it() -> None:
    """Why the line is needed: 0.35 mm behind the pocket, under any worn wall, and wall.hollow passes undeclared."""
    thin = S.manifold_to_trimesh(plate(FLAT, tube(1.9, -4.15, -0.4)))
    got = final_check.check_hollow_walls(thin, final_check._surface(thin), final_check.Expected('pendant', 1, None), [RUBY])
    assert got.status == final_check.PASS, got
    assert '0.35 mm of metal behind' in under_stone.said(thin, [RUBY])[0]


def test_a_sign_off_tells_it_and_does_not_refuse_for_it() -> None:
    def report(body, hollow=None) -> dict:
        order = checklist.Order('pendant', hollow=hollow, wall_mm=0.5 if hollow else None)
        with tempfile.TemporaryDirectory() as out:
            return checklist.sign_off(S.manifold_to_trimesh(body), [RUBY], order, Path(out), [])
    told, solid, declared = report(plate(FLAT, POCKET)), report(plate(FLAT)), report(plate(FLAT, POCKET), 'pocket')
    line = [n for n in told['notes'] if 'closed pocket' in n]
    assert len(line) == 1, told['notes']
    assert not any('closed pocket' in f for f in told['failing']), told['failing']
    assert not any('closed pocket' in n for r in (solid, declared) for n in (*r['notes'], *r['failing']))


def test_a_pin_hole_does_not_open_a_pocket() -> None:
    assert len(said(plate(FLAT, POCKET, tube(0.5, -6.0, -1.0)), RUBY)) == 1


def test_a_drained_box_is_open_though_the_far_side_of_the_ring_ends_the_ray() -> None:
    far = m3d.Manifold.cube((9.0, 9.0, 1.0), True).translate((0, 0, -30.0))
    body = plate(FLAT, POCKET, tube(1.3, -6.0, -1.0)) + far
    assert said(body, RUBY) == [], said(body, RUBY)


def test_a_declared_pocket_is_left_to_the_wall_check() -> None:
    assert said(plate(FLAT, POCKET), RUBY, 'pocket behind the stone') == []


def test_what_is_no_closed_pocket_stays_quiet() -> None:
    bore = tube(1.9, -6.0, -0.4)
    for name, body, stone in (('solid flat seat', plate(FLAT), RUBY), ('solid cone', plate(CONE), ROUND),
                              ('open back, flat', plate(FLAT, bore), RUBY), ('open back, cut', plate(CONE, bore), ROUND),
                              ('culet drilled through', plate(CONE, tube(0.6, -6.0, -1.0)), ROUND),
                              ('pocket with a 2.6 mm hole in its floor', plate(FLAT, POCKET, tube(1.3, -6.0, -1.0)), RUBY),
                              ('saw mark in the floor', plate(FLAT, tube(1.0, -0.8, -0.4)), RUBY)):
        assert said(body, stone) == [], (name, said(body, stone))


def test_an_open_gallery_between_claws_is_no_pocket() -> None:
    base = plate(thick=1.0).translate((0, 0, -4.0))
    for x in (-1, 1):
        for y in (-1, 1):
            base += tube(0.5, -4.5, 0.5).translate((1.9 * x, 1.9 * y, 0))
    assert said(base, ROUND) == [], said(base, ROUND)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('PASS', name)
