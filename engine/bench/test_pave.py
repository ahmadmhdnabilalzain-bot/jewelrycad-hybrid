"""Pave on sculpted skin, on forms we know: a dome, a snout, a slit, two walls that face each other.

    uv run python engine/bench/test_pave.py            # no Blender, no network; about three minutes
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from unittest import mock

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export
import repair
import symmetry
from cad import quality

from bench import clay as C
from bench import checklist, machines, stone_gap, trays
from bench import pave as P
from bench.camera import Camera
from bench.checklist import Order

ORDER = Order('pendant')
FROM_ABOVE = Camera(np.eye(3), 300.0, 18000.0, 450, 450, 900, 900)      # 60 px to the mm
MIDDLE = symmetry.Plane((0, 1, 0), 0.0, 1.0, 0.0, 0.0)


def circle(radius_mm: float) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    return 450 + 60 * radius_mm * np.c_[np.cos(a), np.sin(a)]


def dome(wall: float) -> C.Clay:
    """A cap of a 7 mm ball, hollow behind."""
    box = m3d.Manifold.cube([20, 20, 20], True).translate([0, 0, -7])
    cap = m3d.Manifold.sphere(7.0, 160) - m3d.Manifold.sphere(7.0 - wall, 160) - box
    return C._from_mesh(repair.from_manifold(cap.translate([0, 0, -3])), .06, None)


def snout() -> C.Clay:
    """A solid cone from 1.5 mm radius at the nose to 3.2 mm, 7 mm long, flat under it."""
    ends = [m3d.Manifold.sphere(r, 96).translate([x, 0, 0]) for x, r in ((0, 1.5), (7, 3.2))]
    form = m3d.Manifold.batch_hull(ends) - m3d.Manifold.cube([30, 30, 20], True).translate([0, 0, -10.6])
    return C._from_mesh(repair.from_manifold(form), .05, None)


def holds_every_rule(laid: P.Laid) -> None:
    """Asked of the finished metal itself, not of the report."""
    man = repair.to_manifold(laid.metal)
    assert laid.metal.is_watertight and len(man.decompose()) == 1
    stones = quality.stone_checks(man, laid.stones)
    assert stones['pass'], stones['problems']
    assert P.held_beads(man, laid.stones).min() >= 3
    assert machines.too_fine(laid.metal, ORDER, .13) == []
    assert laid.report['problems'] == [], laid.report['problems']
    assert laid.report['girdle_gap_mm']['median'] < .15


def test_dome_honeycomb():
    clay = dome(1.6)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(4.2)),), P.fillers(1.2))
    laid = P.pave(clay, [field], ORDER)
    holds_every_rule(laid)
    assert laid.report['cover'] > .55 and laid.report['open_holes'] > 0, laid.report
    top = max(laid.stones, key=lambda s: s.position[2])
    level = np.linalg.norm(np.add(top.position, (0, 0, 3)))
    assert abs(level - (7 - P.SEAT_UNDER_MM)) < .03, 'the girdle lies level with the skin'
    print('dome', laid.report)


def crease(turn_deg: float, round_mm: float) -> C.Clay:
    """Two flat walls that meet in a valley, its bottom rounded."""
    half = m3d.Manifold.cube([9, 4, 3], True).translate([0, 2, -1.5]).rotate([turn_deg / 2, 0, 0])
    clay = C._from_mesh(repair.from_manifold(half + half.mirror([0, 1, 0])), .05, None)
    return C.smooth(clay, C.Box((-5, -1.2, -1.5), (5, 1.2, 1.5), .1), round_mm)


def test_a_bead_counts_only_where_its_pin_stands_over_the_girdle():
    clay = crease(50, .4)
    field = P.Field('crease', (C.Box((-3, -2.2, -1.3), (3, 2.2, 1.4), .02),), (1.15, 1.1, 1.0), clear_mm=1)
    skin = P._Skin(clay, [field], (), None)
    bed = P._fill(skin, P._thin_out(skin, P._bed(skin, [field]), [field]), [field])
    laid, beads, _ = P._hold_all(skin, P._seats(skin, bed), over_mm=.2)
    seats_cut = m3d.Manifold.batch_boolean(P._cutters(laid, np.full(len(laid.d), .45)), m3d.OpType.Add)
    man = repair.to_manifold(C.finish(clay)[0]) - seats_cut + P._bead_solids(beads, .2)
    stones = [export.Stone('round', (float(d),), tuple(p - P.SEAT_UNDER_MM * n), tuple(n), 'pave')
              for p, n, d in zip(laid.p, laid.n, laid.d)]
    assert len(stones) > 10 and P.held_beads(man, stones).min() >= 3, 'what the plan counts, the metal has'


def tray() -> tuple[C.Clay, P._Skin]:
    """A petal's tray with a thin raised rim, and a field drawn past its floor on to the rim's inner flank."""
    x = np.linspace(-4, 4, 40)
    half = 2.2 * np.sin(np.pi * np.clip((x + 4) / 8, .02, .98)) ** .6 + .3
    form = trays.Tray(np.c_[x, half], np.c_[x, -half], np.eye(4), rim=.36, proud=.5, wall=1.6)
    clay = C._from_mesh(repair.from_manifold(form.solid()), .05, None)
    drawn = 450 + 60 * np.c_[np.r_[x, x[::-1]], np.r_[half - .28, -(half - .28)[::-1]]]
    return clay, P._Skin(clay, [P.Field('petal', (C.patch(clay, FROM_ABOVE, drawn),), (1.2,), clear_mm=3)], (), None)


def test_a_low_bead_stands_as_low_as_asked():
    """The shortest pin is 0.40 mm: it once stood 0.28 over the skin beside a 0.8 mm stone, whatever was asked."""
    for stone in (.8, 1.0, 1.5):
        for over in (.15, .25):
            under, high = P._pin(stone, over)
            assert abs(high - under - over) < 1e-6 and high >= .40, (stone, over, under, high)


def test_beads_do_not_bury_a_small_stone():
    clay = dome(1.6)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(2.6)),), (.8,))
    skin = P._Skin(clay, [field], (), None, .07)
    bed = P._fill(skin, P._thin_out(skin, P._bed(skin, [field]), [field]), [field])
    laid, beads, _ = P._hold_all(skin, P._seats(skin, bed), over_mm=.25)
    over = P._reach(laid, beads.p, beads.n, beads.size)[1]
    assert over.max() < .1 and len(laid.d) > 10, f'a bead reaches {over.max():.3f} mm over a 0.8 mm stone'


def test_a_stone_short_of_beads_chooses_first_next_time():
    """Where bead places are scarce, neighbours took those round a stone and it was left out of the coat."""
    clay = dome(1.6)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(3.4)),), P.fillers(1.2))
    skin = P._Skin(clay, [field], (), None, .07)
    laid = P._seats(skin, P._fill(skin, P._thin_out(skin, P._bed(skin, [field]), [field]), [field]))
    places, size = P._bead_places(skin, laid)
    for share, seed in ((.3, 4), (.2, 2), (.2, 5), (.12, 0), (.12, 5)):
        few = np.random.default_rng(seed).random(len(places)) < share
        with mock.patch.object(P, '_bead_places', lambda *_, few=few: (places[few], size[few])):
            assert (P._bead_plan(skin, laid, over_mm=.15)[1] < P.BEADS).any(), 'the first plan is short here'
            assert P._hold_all(skin, laid, over_mm=.15)[2] == [], f'a stone was given up: {share}, {seed}'


def test_a_thin_rim_does_not_hide_the_outline():
    _, skin = tray()
    foot = skin.drop(np.c_[np.linspace(-1.5, 1.5, 5), np.full(5, 2.1), np.full(5, -.4)])      # low on the inner flank
    room = skin.edge(foot)[0]
    assert room.max() < .6, f'the outline runs along that flank, {room} mm away'


def test_a_small_free_part_is_kept_or_refused():
    clay = dome(1.6)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(4.2)),), (1.2,))
    x, y = np.random.default_rng(0).uniform(-2, 2, (2, 30))
    at = np.c_[x, y, np.sqrt(49 - x ** 2 - y ** 2) - 3]
    room = P._Skin(clay, [field], [C.Ball(q, .06, .02) for q in at], None).edge(at)[0]
    assert room.max() < .1, f'free balls of .06 mm: {room.max()} mm of room on one'
    refused(lambda: P._Skin(clay, [field], (C.Ball(at[0] + (0, 0, .5), .06, .02),), None), 'covers no skin')


def test_a_stone_with_too_little_metal_behind_it_goes_and_the_others_stay():
    ball = m3d.Manifold.sphere(1.2, 96).translate([1.5, 0, 2.55])                # hollows the back at one place
    clay = C._from_mesh(repair.from_manifold(m3d.Manifold.cube([9, 7, 2], True).translate([0, 0, -1])
                                             - ball.translate([0, 0, -4.05])), .05, None)
    field = P.Field('plate', (C.Box((-3.5, -2.5, -.3), (3.5, 2.5, .3), .02),), (1.2, 1.0))
    laid = P.pave(clay, [field], ORDER)
    holds_every_rule(laid)
    assert laid.report['left_out_thin'] or laid.report['smaller_for_metal'], laid.report
    assert len(laid.stones) > 12


def test_iron_under_an_outline_two_fields_share():
    clay = dome(1.6)
    outline = (C.patch(clay, FROM_ABOVE, circle(4.2)),)
    fields = [P.Field(name, outline, P.fillers(1.2)) for name in ('eye', 'coat')]
    once, both = P.iron(clay, fields[:1]), P.iron(clay, fields)
    assert (once.field == both.field).all(), 'an outline that two fields share is ironed once'


def test_a_stone_clicked_over_its_outline_is_named():
    clay = dome(1.6)
    at = C.pick(clay, FROM_ABOVE, np.array([[450, 450], [450 + 60 * 2.6, 450]], float))
    field = P.Field('coat', (C.patch(clay, FROM_ABOVE, circle(3.0)),), (1.2,), lay='centres', at=at, seen_mm=(1.2, 1.2), gives_mm=.3)
    skin = P._Skin(clay, [field], (), None)
    named = P._over_outline(skin, P._bed(skin, [field]))
    assert len(named) == 1 and np.linalg.norm(np.subtract(named[0]['at'], at[1])) < .1 and .25 < named[0]['over_mm'] < .6, named


def test_snout_as_clicked():
    clay = snout()
    seen = np.array([(x, y) for x in (1, 2.4, 3.8, 5.2) for y in (0, -1.35)], float)
    at = C.pick(clay, FROM_ABOVE, seen * [60, -60] + 450)
    nose = C.Ball((-1.4, 0, .6), 1.4, .05)
    field = P.Field('snout', (C.Box((-3, -5, .3), (6.5, .1, 5), .05),), (1.2, 1.1, 1.0), lay='centres', at=at,
                    seen_mm=np.where(seen[:, 1] == 0, 1.2, 1.0), gives_mm=.3)
    clay = P.iron(clay, [field], (nose,), MIDDLE, .1)
    laid = P.pave(clay, [field], ORDER, free=(nose,), mirror=MIDDLE, bright_cut_mm=.3, bead_over_mm=.25)
    holds_every_rule(laid)
    at_mm = np.array([s.position for s in laid.stones])
    assert np.linalg.norm(at_mm - nose.centre, axis=1).min() > 1.4 + .5, 'a stone lies on the nose, which stays polished'
    image = symmetry.reflect(at_mm, MIDDLE.normal, MIDDLE.offset)
    assert np.linalg.norm(at_mm[:, None] - image[None], axis=2).min(1).max() < 1e-6
    for p in at:                                      # each clicked stone is where it was clicked, or made room a little
        assert np.linalg.norm(at_mm - p, axis=1).min() < field.gives_mm + .05
    assert isinstance(laid.report['clicked_over_the_outline'], list)
    assert laid.report['stones'] > 12, 'the ground between the clicked stones is filled'
    print('snout', laid.report)


def test_eye_and_grains():
    """A sapphire eye and its mirror image, clicked into a honeycomb coat: they stay where they were clicked, share the
    coat's beads, and grains stand on the ground left bare."""
    clay = dome(1.6)
    eye = C.pick(clay, FROM_ABOVE, np.array([[450 + 25, 450 + 90]], float))
    outline = (C.patch(clay, FROM_ABOVE, circle(4.2)),)
    fields = [P.Field('eye', outline, (1.5,), lay='centres', at=eye, seen_mm=[1.5], gives_mm=.05,
                      click_materials=('sapphire',)),
              P.Field('coat', outline, P.fillers(1.2))]
    laid = P.pave(clay, fields, ORDER, mirror=MIDDLE, bead_over_mm=.25, grains=True)
    holds_every_rule(laid)
    blue = [s for s in laid.stones if s.material == 'sapphire']
    assert len(blue) >= 2 and {s.material for s in laid.stones} == {'sapphire', 'diamond'}
    pair = np.array([s.position for s in blue])
    assert np.linalg.norm(symmetry.reflect(pair, MIDDLE.normal, MIDDLE.offset)[:, None] - pair, axis=2).min(1).max() < 1e-6
    drift = np.linalg.norm(pair - eye[0], axis=1).min()
    assert drift < fields[0].gives_mm + .03, f'the eye drifted {drift:.2f} mm while the coat could give way'
    man, stones = repair.to_manifold(laid.metal), np.array([s.position for s in laid.stones])
    assert len(laid.grains) == laid.report['grains'] > 5 and P._lost(man, laid.grains, clay.normal(laid.grains), .25) == []
    clear = np.linalg.norm(laid.grains[:, None] - laid.beads[None], axis=2).min()
    assert clear > (min(P.GRAIN_SIZES) + min(P.BEAD_SIZES)) / 2 + .13 - .01, clear
    assert (np.linalg.norm(laid.grains[:, None] - stones[None], axis=2) - [s.dims[0] / 2 for s in laid.stones]).min() > .1
    print('eye and grains', laid.report, 'eye drift', round(drift, 3))


def test_grains_beside_a_polished_part():
    """The strip along the outline is bare ground too: grains once stood only where three stones were near."""
    clay = dome(1.6)
    free = C.Box((-4, 1.0, -1), (4, 4, 4), .05)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(3.0)),), (1.5,), lay='centres', seen_mm=[1.5, 1.5], gives_mm=.05,
                    at=C.pick(clay, FROM_ABOVE, np.array([[376.0, 450], [524.0, 450]])))
    laid = P.pave(clay, [field], ORDER, free=(free,), bead_over_mm=.15, grains=True)
    edge = P._Skin(clay, [field], (free,), None).edge(laid.grains)[0]
    assert (edge < .4).sum() >= 2 and not laid.report['problems'], (edge, laid.report)
    at = np.array([s.position for s in laid.stones])
    off = (np.linalg.norm(laid.grains[:, None] - at[None], axis=2) - [s.dims[0] / 2 for s in laid.stones]).min(1)
    assert off.max() < P.GRAIN_BESIDE_MM + .02, f'a loose ball {off.max():.2f} mm from the nearest stone'


def test_grains_round_the_stones():
    """The field of a photo with no bare gold: small grains bite every stone's edge, and the piece still keeps every rule."""
    clay = dome(1.6)
    field = P.Field('coat', (C.patch(clay, FROM_ABOVE, circle(3.4)),), P.fillers(1.2))
    laid = {g: P.pave(clay, [field], ORDER, bead_over_mm=.2, grains=g) for g in (True, 'round')}
    holds_every_rule(laid['round'])
    at, stones = laid['round'].grains, np.array([s.position for s in laid['round'].stones])
    over = [s.dims[0] / 2 for s in laid['round'].stones] - np.linalg.norm(at[:, None] - stones[None], axis=2) + .15
    print('round', laid['round'].report, 'against', laid[True].report['grains'], 'over', over.max().round(3))
    assert len(at) > 1.5 * laid[True].report['grains']
    assert .02 < over.max() <= P.HOLD_MM[1] + .01, 'grains bite an edge, never more than a holding bead'


def test_rows():
    clay = dome(1.6)
    x = np.linspace(-3, 3, 61)
    lines = []
    for y in (-1.15, 0, 1.15):
        p = np.c_[x, np.full(61, y), np.sqrt(49 - x ** 2 - y ** 2) - 3]
        lines.append(C.Line(p, clay.normal(p)))
    laid = P.pave(clay, [P.Field('rows', (C.patch(clay, FROM_ABOVE, circle(4.2)),), (1.0,), lay='rows', lines=tuple(lines))], ORDER)
    holds_every_rule(laid)
    y = np.array([s.position[1] for s in laid.stones])
    assert (np.abs(y[:, None] - (-1.15, 0, 1.15)).min(1) < .2).sum() >= 15, 'three rows of five or more'


def test_rows_closer_than_the_stones_keep_their_lines():
    clay = C._from_mesh(repair.from_manifold(m3d.Manifold.cube([10, 8, 3], True)), .05, None)
    x = np.linspace(-3.4, 3.4, 41)
    lines = tuple(C.Line(np.c_[x, np.full(41, y), np.full(41, 1.5)], np.tile([0, 0, 1.0], (41, 1))) for y in (-1.28, 0, 1.28))
    field = P.Field('rows', (C.Box((-4, -2.6, 1), (4, 2.6, 2), .02),), (1.3, 1.25, 1.2, 1.1), lay='rows', lines=lines)
    skin = P._Skin(clay, [field], (), None)
    bed = P._thin_out(skin, P._bed(skin, [field]), [field])
    off = np.abs(bed.p[:, 1:2] - (-1.28, 0, 1.28)).min(1)
    assert off.max() < .05 and len(set(bed.d)) == 1, f'{off.max():.2f} mm off the lines, sizes {set(bed.d)}'


def test_a_closer_gap_covers_more():
    clay = dome(1.6)
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(4.2)),), P.fillers(1.2))
    laid = P.pave(clay, [field], ORDER, bead_over_mm=.25, gap_mm=.07)
    holds_every_rule(laid)
    assert laid.report['cover'] > .6 and laid.report['girdle_gap_mm']['median'] < .09, laid.report
    refused(lambda: P.pave(clay, [field], ORDER, gap_mm=.03), '0.05')


def test_finished_stones_keep_the_sign_offs_gap():
    """Settling reads girdles on the skin. The finished stones are sunk and squared to their seats, which on CB01's head left 22
    pairs under 0.05 mm, the least 0.031, where 0.06 was asked and the report found no problem."""
    clay = snout()
    field = P.Field('snout', (C.Box((-1, -4, .3), (6.5, 4, 4), .05),), P.fillers(1.2))
    laid = P.pave(clay, [field], ORDER, mirror=MIDDLE, bead_over_mm=.25, gap_mm=.06)
    assert len(laid.stones) >= 24, len(laid.stones)
    failing = stone_gap.problems(laid.stones)[0]
    assert not failing, failing
    assert not laid.report['problems'], laid.report['problems']
    print('gap', laid.report['changed_for_gap'], len(laid.stones))


def test_the_check_names_stones_too_close():
    flat = repair.to_manifold(C.finish(C._from_mesh(repair.from_manifold(m3d.Manifold.cube([6, 6, 3], True)), .08, None))[0])
    pair = [export.Stone('round', (1.0,), (x, 0, 1.5), (0, 0, 1), 'pave') for x in (0, 1.04)]
    assert any('0.040 mm apart' in line for line in P.check(flat, pair)), P.check(flat, pair)


def test_refusals():
    thin = dome(.45)
    field = P.Field('cheek', (C.patch(thin, FROM_ABOVE, circle(2.5)),), (1.2,))
    refused(lambda: P.pave(thin, [field], ORDER), 'cheek', '0.35 mm', 'mm at [', 'pave.thicken')
    thick = P._Skin(P.thicken(thin, [field]), [field], (), None)
    middle = np.array([[0, 0, 4.0]])
    assert abs(thick.drop(middle)[0, 2] - 4) < .02, 'the skin that is seen stays'
    assert P._keep_off_thin(thick, P._bed(thick, [field]), [field])[1] == [], 'and it carries every stone'
    walls = m3d.Manifold.cube([8, 8, 6], True) - m3d.Manifold.cube([4, 10, 6], True).translate([0, 0, 1])
    clay = C._from_mesh(repair.from_manifold(walls), .08, None)
    between = P.Field('slot', (C.Box((-1.8, -3, -2.3), (1.8, 3, -1.7), .05),), (1.0,))
    refused(lambda: P._Skin(clay, [P.Field('slot', (C.Box((1.8, -3, -1), (2.2, 3, 2.5), .05),), (1.0,))], (), None),
            'slot', 'setter')
    assert P._Skin(clay, [between], (), None).area > 5, 'the floor of the slot looks out'
    refused(lambda: P.Field('coat', (), (1.23,)), 'coat', 'MELEE_MM', '1.25')
    refused(lambda: P.Field('coat', (), (1.2,), 'centres', at=np.zeros((2, 3)), seen_mm=(1.2, 1.2), click_materials=('sapphire',)),
            'coat', 'one for each')


def refused(call, *words):
    try:
        call()
    except ValueError as e:
        assert all(w in str(e) for w in words), e
        return
    raise AssertionError(f'not refused: {words}')


def test_crevice_is_closed():
    """A slit 0.10 mm wide beside a seat: filled, and the seat stays as it was cut."""
    slit = m3d.Manifold.cube([.10, 1.6, .8], True).translate([1.35, 0, 1.5])
    block = m3d.Manifold.cube([6, 6, 3], True) - slit
    clay = C._from_mesh(repair.from_manifold(m3d.Manifold.cube([6, 6, 3], True)), .08, None)
    skin = P._Skin(clay, [P.Field('top', (C.Box((-2, -2, 1), (2, 2, 2), .05),), (1.0,))], (), None)
    laid = P._Seats(np.array([[.6, 0, 1.5]]), np.array([[0, 0, 1.0]]), np.array([1.0]), np.array([0]), np.array(['diamond']))
    cutters = P._cutters(laid, np.array([.45]))
    block = block - cutters[0]
    assert machines.too_fine(repair.from_manifold(block), ORDER, .13)
    mended, left, _ = P._mend(block, cutters, skin, ORDER)
    assert not left and not machines.too_fine(repair.from_manifold(mended), ORDER, .13)
    assert (mended ^ cutters[0]).volume() < 1e-4 and mended.volume() - block.volume() > .8 * slit.volume() / 2


def test_without_fill_only_the_stones_given_are_set():
    clay = dome(1.6)
    at = [(x, y, float(np.sqrt(49 - x * x - y * y)) - 3) for x in (-1.6, 0.0, 1.6) for y in (-.8, .8)]
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(4.2)),), (1.2,), lay='centres', at=at,
                    seen_mm=np.full(len(at), 1.2))
    laid = P.pave(clay, [field], ORDER, fill=False)
    assert len(laid.stones) == len(at) and laid.report['problems'] == [], laid.report
    assert P.held_beads(repair.to_manifold(laid.metal), laid.stones).min() >= 3


def test_every_stone_the_photo_does_not_show_is_named():
    clay = dome(1.6)
    at = [(x, y, float(np.sqrt(49 - x * x - y * y)) - 3) for x in (-1.6, 0.0, 1.6) for y in (-.8, .8)]
    field = P.Field('dome', (C.patch(clay, FROM_ABOVE, circle(4.2)),), (1.2,), lay='centres', at=at,
                    seen_mm=np.full(len(at), 1.2))
    filled = P.pave(clay, [field], ORDER).report
    assert filled['added_count'] == len(filled['added']) == filled['stones'] - len(at) > 0, filled
    one = filled['added'][0]
    assert one['field'] == 'dome' and one['why'] == 'filler in an open place' and len(one['at']) == 3 and one['size'] == 1.2
    bare = P.pave(clay, [field], ORDER, fill=False).report
    assert bare['added'] == [] and bare['added_count'] == 0, bare['added']


def clicked_hex(pitch: float, sizes, radius: float = 4.2, seen: float = 1.2):
    """A coat clicked in a hex grid of known pitch, its stones read `seen` wide: (clay, laid, places clicked)."""
    clay = dome(1.6)
    pts = np.array([(pitch * i + (j % 2) * pitch / 2, pitch * .866 * j) for i in range(-5, 6) for j in range(-4, 5)])
    pts = pts[np.linalg.norm(pts, axis=1) < 2.9]
    at = C.pick(clay, FROM_ABOVE, pts * [60, -60] + 450)
    field = P.Field('coat', (C.patch(clay, FROM_ABOVE, circle(radius)),), sizes, lay='centres', at=at,
                    seen_mm=np.full(len(at), seen))
    return clay, P.pave(clay, [field], ORDER, fill=False), at


def drift(laid: P.Laid, at) -> np.ndarray:
    """Per clicked place: mm to the nearest stone set, measured at the skin."""
    top = np.array([np.add(s.position, P.SEAT_UNDER_MM * np.asarray(s.direction)) for s in laid.stones])
    return cKDTree(top).query(at)[0]


def test_a_clicked_stone_left_out_is_a_problem():
    _, laid, at = clicked_hex(1.3, (1.2,), radius=2.6)          # the outline cuts through the outer stones
    lost = len(at) - len(laid.stones)
    said = [p for p in laid.report['problems'] if 'is not set' in p]
    assert lost > 0 and len(said) == lost, (lost, laid.report['problems'])
    with tempfile.TemporaryDirectory() as out:                  # and the piece is not signed off
        failing = checklist.sign_off(laid.metal, laid.stones, ORDER, out)['failing']
    assert set(said) <= set(failing), failing


def test_a_clicked_stone_moved_past_what_it_gives_is_a_problem():
    _, laid, at = clicked_hex(1.0, P.fillers(1.2))              # 1.0 mm apart: no listed size fits
    far = int((drift(laid, at) > .17).sum())
    assert far > 0 and any('from its click' in p or 'is not set' in p for p in laid.report['problems']), laid.report


def test_clicked_stones_read_large_shrink_and_stay_where_they_were_clicked():
    _, laid, at = clicked_hex(1.2, P.fillers(1.2))              # 1.1 mm stones keep the 0.1 mm gap at this pitch
    assert len(laid.stones) == len(at) and laid.report['problems'] == [], laid.report['problems']
    assert drift(laid, at).max() <= .17, drift(laid, at).round(2)
    assert laid.report['resized'] and all(c['now'] < c['size'] for c in laid.report['resized']), laid.report['resized']


def test_a_seen_size_far_outside_the_fields_sizes_is_refused():
    at = np.zeros((4, 3))
    refused(lambda: P.Field('coat', (), P.fillers(1.2), 'centres', at=at, seen_mm=(0.8, 1.2, 1.8, 2.0)),
            '[0.8, 1.8, 2.0]', 'list their sizes')
    P.Field('coat', (), P.fillers(1.2), 'centres', at=at, seen_mm=(1.05, 1.1, 1.2, 1.25))      # one step: snapped


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
