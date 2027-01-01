"""bench/stone_plan.py: the seats in the metal must be the ones the chosen way needs.  python engine/test_bench_stone_plan.py"""
import dataclasses
import functools
import sys
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import seats
from bench import claws, stone_plan
from cad import heads

D = 1.5


@lru_cache(maxsize=None)
def _piece(cast_in_place: bool, stone_type: str = 'cz'):
    """One claw head on a block, built the way named, and its stone."""
    frame = seats.frame_at((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    rules = stone_plan.rules_for(export.Stone('round', (D,), (0, 0, 0)), stone_type, 18, 'yellow', cast_in_place)
    head = seats.prong_head(D, frame, **rules['seats_kwargs']['prong_head'])
    block = m3d.Manifold.cube((4.0, 4.0, 0.8), True).translate((0.0, 0.0, -0.8))
    metal = seats.manifold_to_trimesh(seats.apply_settings(block, [head], max_faces=None))
    z = head.meta['seat_frame'][2, 3] + seats.girdle_height(D, 'seat', head.stones[0].pavilion_deg) + seats.GEM['girdle'] * D / 2
    return metal, [export.Stone('round', (D,), (0.0, 0.0, z), (0.0, 0.0, 1.0), 'prong')]


def _plan(built: bool, ordered: bool, stone_type: str = 'cz'):
    metal, stones = _piece(built, stone_type)
    return stone_plan.plan(metal, stones, stone_type, 18, 'yellow', ordered)


def test_seats_built_for_the_order_pass() -> None:
    before, after = _plan(True, True), _plan(False, False)
    assert before['problems'] == [] and after['problems'] == [], (before['problems'], after['problems'])
    assert before['casting']['process'] == 'stone-in-place' and before['casting']['burnout_max_c'] <= 630
    assert 'boric acid' in before['casting']['investment'] and 'NO boric' in before['casting']['investment']
    assert after['casting'] is None and any('set stones' in s for s in after['steps']), after


def test_each_kind_of_stone_gets_its_way_tool_allowance_and_limits() -> None:
    before, after = _plan(True, True)['rows'][0], _plan(False, False)['rows'][0]
    assert before['count'] == 1 and before['set'] == 'before casting' and before['seat_allowance_mm'] == 0.03, before
    assert '630 C' in before['heat'] and 'tweezers' in before['tool'], before
    assert after['set'] == 'after casting' and 'bur' in after['tool'] and after['seat_allowance_mm'] == 0.0, after
    assert after['why'] and '1 %' in after['shrinkage'], after


def test_a_flat_backed_stone_gets_a_flat_seat_and_no_round_bur() -> None:
    """A round bur cuts a pointed seat, and a flat back rocks and cracks on it: the plan sent the setter to one."""
    def tool(shape, setting):
        known = [(export.Stone(shape, (3.0, 3.0), (0, 0, 0), (0, 0, 1), setting), 'cz')]
        return stone_plan.rows(known, [stone_plan.rules_for(known[0][0], 'cz', 18, 'yellow', False)])[0]['tool']
    assert 'no round setting bur' in tool('cabochon', 'bezel') and 'lip' in tool('cabochon', 'bezel')
    assert 'no round setting bur' in tool('cabochon', 'prong') and 'lip' not in tool('cabochon', 'prong')
    assert tool('round', 'bezel').startswith('setting bur of the stone size'), tool('round', 'bezel')


def test_bench_set_seats_are_refused_for_casting_in_place() -> None:
    wrong = _plan(False, True)
    assert wrong['problems'] and wrong['casting'] is None, wrong


def test_cast_in_place_seats_are_refused_for_the_setter() -> None:
    wrong = _plan(True, False)
    assert any('setter cannot' in p for p in wrong['problems']), wrong


@functools.cache
def _claw_head(size: float, opened: bool):
    """A basket head of cad.heads, its claws as drawn (closed over the crown) or as cast for a setter, and its stone."""
    part = heads.claw_head('round', size, size, karat=18)
    man = part.shape
    for cutter in part.cutters:
        man = man - cutter
    metal, stone = seats.manifold_to_trimesh(man), part.stones[0].to_export()
    return (claws.open_claws(metal, [stone])[0] if opened else metal), stone


def test_a_set_after_stone_must_sit_on_its_seat() -> None:
    for size in (5.0, 6.5):
        metal, stone = _claw_head(size, opened=True)
        assert stone_plan.plan(metal, [stone], 'cz', 18, 'yellow', False)['problems'] == [], size
        for opened, lift in [(o, z) for o in (True, False) for z in (0.4, 0.8, -0.5)] + [(True, 0.15)]:
            metal, stone = _claw_head(size, opened)
            x, y, z = stone.position
            moved = dataclasses.replace(stone, position=(x, y, z + lift))
            problems = stone_plan.plan(metal, [moved], 'cz', 18, 'yellow', False)['problems']
            assert problems, f'{size} mm, claws {"open" if opened else "closed"}, stone moved {lift}: passed'


def test_a_refusal_names_the_stone_the_distance_and_the_way() -> None:
    metal, stone = _claw_head(5.0, opened=True)
    x, y, z = stone.position
    for lift, way in ((0.4, 'down'), (-0.5, 'up')):
        moved = dataclasses.replace(stone, position=(x, y, z + lift))
        said = stone_plan.plan(metal, [moved], 'cz', 18, 'yellow', False)['problems'][0]
        assert said.startswith('stones: ') is False and said.startswith('stone 0 (round 5 mm)'), said
        assert f'{way} its axis by' in said, said
        mm = float(said.split(' by ')[1].split()[0]) if way == 'up' else float(said.split('floats ')[1].split()[0])
        assert 0.6 * abs(lift) <= mm <= abs(lift) + 0.02, said
        told = dataclasses.replace(stone, position=(x, y, z + lift + (mm if way == 'up' else -mm)))
        assert stone_plan.plan(metal, [told], 'cz', 18, 'yellow', False)['problems'] == [], f'did as told: {said}'
    high = dataclasses.replace(stone, position=(x, y, z + 0.04))
    plan = stone_plan.plan(metal, [high], 'cz', 18, 'yellow', False)
    assert plan['problems'] == [] and any('above its seat' in n for n in plan['notes']), plan


def test_beads_over_the_girdle_are_the_burs_to_cut() -> None:
    """A pavé bead leans over its stone as cast (signed H5 and rehearsal_r6); the same overlap on a claw is refused."""
    metal, stone = _claw_head(5.0, opened=False)
    x, y, z = stone.position
    moved = dataclasses.replace(stone, position=(x, y, z + 0.4))
    for setting, refused in (('prong', True), ('pave', False)):
        said = stone_plan.plan(metal, [dataclasses.replace(moved, setting=setting)], 'cz', 18, 'yellow', False)
        assert any('reach in over' in p for p in said['problems']) is refused, (setting, said['problems'])


def _pave_field(d: float):
    """Three pavé stones of seats.pave_field in a plate, each at the height its drawn seat was cut for."""
    field = seats.pave_field(seats.SurfacePatch('plane', np.eye(4), 4 * d, 1.6 * d), d, karat=18)
    block = m3d.Manifold.cube((8 * d, 4 * d, 1.5), True).translate((0.0, 0.0, -0.75))
    stones = []
    for _, frame, _ in field.stones:
        z = seats.girdle_height(d) + seats.GEM['girdle'] * d / 2
        stones.append(export.Stone('round', (d,), tuple(frame[:3, 3] + frame[:3, 2] * z), tuple(frame[:3, 2]), 'pave',
                                   tuple(frame[:3, 0])))
    return seats.manifold_to_trimesh(seats.apply_settings(block, [field], max_faces=None)), stones


def _sunk(stones, mm: float) -> list:
    return [dataclasses.replace(s, position=(s.position[0], s.position[1], s.position[2] - mm)) for s in stones]


def test_a_seat_drawn_too_deep_is_judged_in_mm_against_the_bur() -> None:
    """Pavé at the depth its seat is drawn passes; 0.4 mm deeper is refused. A 5 mm claw stone 0.2 mm deep is within
    what the bur takes (0.30 mm) and passes; 0.5 mm deep is not."""
    for d in (1.0, 1.5, 2.0):
        metal, stones = _pave_field(d)
        assert stone_plan.plan(metal, stones, 'cz', 18, 'yellow', False)['problems'] == [], d
        said = stone_plan.plan(metal, _sunk(stones, 0.4), 'cz', 18, 'yellow', False)['problems']
        assert len(said) == len(stones), (d, said)
    metal, stone = _claw_head(5.0, opened=True)
    assert stone_plan.plan(metal, _sunk([stone], 0.2), 'cz', 18, 'yellow', False)['problems'] == []
    said = stone_plan.plan(metal, _sunk([stone], 0.5), 'cz', 18, 'yellow', False)['problems']
    assert said and 'mm below its seat' in said[0], said


def test_stones_that_cannot_take_the_flask_are_refused() -> None:
    metal, stones = _piece(True)
    wrong = stone_plan.plan(metal, stones, 'emerald', 18, 'yellow', True)
    assert any('may not be cast in place' in p for p in wrong['problems']), wrong


def test_a_stone_that_names_its_kind_keeps_it() -> None:
    metal, stones = _piece(True)
    green = [dataclasses.replace(stones[0], material='emerald_cz')]
    assert stone_plan.marked(green, 'cz', True)[0].material == 'emerald_cz'
    assert not stone_plan.plan(metal, green, 'cz', 18, 'yellow', True)['problems'], 'green zirconia is zirconia'
    for name in ('emerald', 'onyx'):
        other = [dataclasses.replace(stones[0], material=name)]
        assert stone_plan.plan(metal, other, 'cz', 18, 'yellow', True)['problems'], f'{name} does not go into the flask'
    metal, stones = _piece(False)
    other = [dataclasses.replace(stones[0], material='onyx')]
    after = stone_plan.plan(metal, other, 'cz', 18, 'yellow', False)
    assert not after['problems'] and 'onyx' in after['notes'][0], after


def test_a_red_stone_in_a_zirconia_order_is_said_to_be_planned_as_a_natural_ruby() -> None:
    metal, stones = _piece(False)
    red, cz = ([dataclasses.replace(s, material=m) for s in stones] for m in ('ruby', 'ruby_cz'))
    said = [n for n in stone_plan.plan(metal, red, 'cz', 18, 'yellow', False)['notes'] if "material='ruby_cz'" in n]
    assert len(said) == 1 and said[0].startswith(f'{len(stones)} x ruby'), said
    for these, order in ((cz, 'cz'), (stones, 'cz'), (red, 'ruby')):
        assert not [n for n in stone_plan.plan(metal, these, order, 18, 'yellow', False)['notes'] if '_cz' in n], order


def test_the_gems_carry_kind_and_way() -> None:
    gem = stone_plan.marked(_piece(True)[1], 'cz', True)[0]
    assert gem.material == 'cz' and gem.extra['cast_in_place'] is True


def test_an_open_pear_seat_is_not_closed_over_and_a_tip_over_it_is() -> None:
    """The stone's own outline is asked, not a circle: a pear is narrower than the circle of its width."""
    pear = export.Stone('pear', (3.0, 1.8), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'prong', (1.0, 0.0, 0.0))
    # a rim beside the blunt-to-point flank: inside the circle of 0.96 x W, outside the stone
    beside = m3d.Manifold.cube((0.3, 0.1, 0.3), True).translate((0.55, 0.75, 0.3))
    assert not stone_plan._closed_over(beside, pear), 'metal beside the flank is not over the crown'
    over = m3d.Manifold.cube((0.3, 0.3, 0.3), True).translate((1.2, 0.0, 0.3))
    assert stone_plan._closed_over(over, pear), 'metal over the point closes the seat'


def test_a_round_bezel_does_not_close_over_a_cabochon() -> None:
    """A collar that only stands beside the dome is open: the outline of a cabochon is its ellipse, not the square round it."""
    cab = export.Stone('cabochon', (4.0, 4.0), (0, 0, 0), (0, 0, 1), 'bezel')
    ring = m3d.CrossSection.circle(2.6, 96) - m3d.CrossSection.circle(2.05, 96)
    assert not stone_plan._closed_over(m3d.Manifold.extrude(ring, 1.0), cab), 'the wall is beside the stone'
    lip = m3d.CrossSection.circle(2.6, 96) - m3d.CrossSection.circle(1.7, 96)
    assert stone_plan._closed_over(m3d.Manifold.extrude(lip, 1.0), cab), 'a lip over the dome closes the seat'


def test_a_stone_raised_in_straight_claws_passes_only_while_they_stand_over_it() -> None:
    """The setter cuts the bearing in the claws, so a claw stone drawn high is set where it is drawn as long as the
    claws still reach the set position of PR-004 over its girdle (0.1 mm under 3 mm stones)."""
    setting = seats.prong_head(2.0, seats.frame_at((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
    plate = m3d.Manifold.cube((6.0, 6.0, 2.0), True).translate((0.0, 0.0, -1.0))
    metal = seats.manifold_to_trimesh(seats.apply_settings(plate, [setting], max_faces=None))
    top = float(setting.meta['seat_frame'][2, 3]) + seats.girdle_level('round', 2.0)
    for raised, holds in ((0.0, True), (0.15, True), (0.3, True), (0.5, False)):
        stone = export.Stone('round', (2.0,), (0.0, 0.0, top + raised), (0.0, 0.0, 1.0), 'prong')
        problems = stone_plan.plan(metal, [stone], 'cz', 18, 'yellow', False)['problems']
        assert (problems == []) is holds, (raised, problems)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
