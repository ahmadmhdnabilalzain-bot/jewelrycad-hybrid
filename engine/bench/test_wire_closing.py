"""Run: PYTHONPATH=engine uv run python -P engine/bench/test_wire_closing.py"""
from bench.wires import closes


def refused(*args, **kw) -> str:
    try:
        closes(*args, **kw)
    except ValueError as e:
        return str(e)
    raise AssertionError(f'not refused: {args} {kw}')


def test_a_plait_that_does_not_close_on_the_ring_is_refused_with_the_nearest_counts_that_do():
    said = refused('plait', 3, 9, around_mm=60.16)
    assert '3 cords, not 1' in said, said
    assert '8 (7.52 mm each)' in said and '10 (6.02 mm each)' in said, said
    assert closes('plait', 3, 10, around_mm=60.16) == 10


def test_a_rope_and_a_star_close_by_the_same_count():
    assert closes('rope', 4, 3) == 3
    assert 'nearest that close: 1, 3' in refused('rope', 4, 2)
    assert closes('star', 8, 3) == 3                     # {8/3}
    assert 'nearest that close: 3' in refused('star', 8, 2)


def test_a_design_of_several_cords_can_be_asked_for():
    assert closes('plait', 3, 9, cords=3) == 9
    assert 'cannot' in refused('plait', 3, 9, cords=2)


def test_an_unknown_pattern_or_a_count_below_one_is_refused():
    assert 'plait, rope, star' in refused('knot', 3, 4)
    assert 'at least 1' in refused('plait', 3, 0)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'ok {name}')
