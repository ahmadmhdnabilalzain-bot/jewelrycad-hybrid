"""bench/stone_plan.py: the seats in the metal must be the ones the chosen way needs.  python engine/test_bench_stone_plan.py"""
import sys
from functools import lru_cache
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import seats
from bench import stone_plan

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


def test_bench_set_seats_are_refused_for_casting_in_place() -> None:
    wrong = _plan(False, True)
    assert wrong['problems'] and wrong['casting'] is None, wrong


def test_cast_in_place_seats_are_refused_for_the_setter() -> None:
    wrong = _plan(True, False)
    assert any('setter cannot' in p for p in wrong['problems']), wrong


def test_stones_that_cannot_take_the_flask_are_refused() -> None:
    metal, stones = _piece(True)
    wrong = stone_plan.plan(metal, stones, 'emerald', 18, 'yellow', True)
    assert any('may not be cast in place' in p for p in wrong['problems']), wrong


def test_a_stone_that_names_its_kind_keeps_it() -> None:
    import dataclasses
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
    import dataclasses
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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
