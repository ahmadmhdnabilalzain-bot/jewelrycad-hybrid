"""Run: PYTHONPATH=engine python -P engine/bench/test_way_in.py (metal that stands in a stone's way in: a claw that rises
through the corner or end of the cut outline counts; claws beside it, a bezel wall round it and a ledge under it do not)."""
import sys
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).parent.parent))
import export  # noqa: E402
from bench import stone_plan  # noqa: E402

SHAPES = {'baguette': (4.0, 2.0), 'princess': (5.5, 5.5), 'oval': (6.0, 4.0)}


def stone(shape: str) -> export.Stone:
    return export.Stone(shape, SHAPES[shape], (0, 0, 0), setting='prong')


def post(x: float, y: float, r: float = 0.4) -> m3d.Manifold:
    """An upright claw from under the stone to well over its table."""
    return m3d.Manifold.cylinder(3.0, r, r, 48).translate((x, y, -1.5))


def ledge(shape: str) -> m3d.Manifold:
    L, W = SHAPES[shape]
    return m3d.Manifold.cube((L + 1.0, W + 1.0, 0.5), True).translate((0, 0, -0.015 * W - 0.25))


def test_a_claw_through_the_corner_counts_and_a_ledge_under_it_hides_nothing():
    for shape, at in (('baguette', (2.0, 1.0)), ('princess', (2.75, 2.75)), ('oval', (3.0, 0.0))):
        through = post(at[0] + 0.05, at[1] + (0.05 if at[1] else 0.0))
        for metal in (through, through + ledge(shape)):
            assert stone_plan.way_in(metal, stone(shape)) > stone_plan.HANG_MM3, (shape, metal.num_tri())


def test_claws_beside_the_stone_a_bezel_and_a_ledge_leave_the_way_free():
    for shape, (L, W) in SHAPES.items():
        beside = post(L / 2 + 0.4, 0.0) + post(-L / 2 - 0.4, 0.0) + post(0.0, W / 2 + 0.4) + ledge(shape)
        lip = m3d.CrossSection([export._outline(shape, L, W, 96).tolist()])
        wall = m3d.Manifold.extrude(lip.offset(0.6, m3d.JoinType.Round, 2.0, 96) - lip, 1.5).translate((0, 0, -0.5))
        for metal in (beside, wall, ledge(shape)):
            assert stone_plan.way_in(metal, stone(shape)) <= stone_plan.HANG_MM3, shape


def test_the_plan_names_the_carried_claw_in_its_own_line_and_refuses_nothing_new():
    for shape, at in (('baguette', (2.0, 1.0)), ('princess', (2.75, 2.75)), ('oval', (3.0, 0.0))):
        through = post(at[0] + 0.05, at[1] + (0.05 if at[1] else 0.0)) + ledge(shape)
        assert stone_plan._way_notes(through, [stone(shape)]), shape
        assert not stone_plan._way_notes(ledge(shape), [stone(shape)]), shape
        lip = export.Stone(shape, SHAPES[shape], (0, 0, 0), setting='bezel')
        assert not stone_plan._way_notes(through, [lip]), shape


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
