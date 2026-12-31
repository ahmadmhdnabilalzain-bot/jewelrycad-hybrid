"""The claw seats cad's bracelet builders cut (cad.bracelets.seat) are seats a setter can use: the stone goes in from
above, comes to rest where it is drawn, and the claws stand beside it to be pushed over.

    python bench/test_cad_seats.py"""
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import seats  # noqa: E402
from bench import stone_plan  # noqa: E402
from cad.bracelets import seat  # noqa: E402

CUTS = (('round', 4.0, 4.0), ('oval', 4.0, 3.2), ('pear', 5.0, 3.2), ('marquise', 6.4, 3.2), ('emerald', 4.0, 3.0),
        ('baguette', 5.0, 2.0), ('princess', 4.0, 4.0), ('princess', 5.0, 5.0), ('heart', 4.0, 4.0))


def problems(basket) -> list[str]:
    metal = seats.manifold_to_trimesh(basket.metal)
    return stone_plan.plan(metal, [basket.stone], 'diamond_natural', 18, 'yellow', before_casting=False)['problems']


def test_a_setter_can_put_the_stone_in_every_cut():
    bad = {(s, L, W): got for s, L, W in CUTS if (got := problems(seat.basket(s, L, W)))}
    assert not bad, bad


def test_claws_already_bent_over_the_stone_are_refused():
    """Planted: the seat of casting in place, offered for setting at the bench."""
    for s, L, W in CUTS:
        got = problems(seat.basket(s, L, W, cast_in_place=True))
        assert any('put the stone in' in p for p in got), (s, L, W, got)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
