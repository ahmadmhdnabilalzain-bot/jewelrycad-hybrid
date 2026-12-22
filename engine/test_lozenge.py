"""The lozenge (rhombus) cut: its outline and weight, how it is held, its seat in the stone plan.
python engine/test_lozenge.py"""
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export
import render_gems
import seats
from bench import stone_plan
from cad import quality as Q

L, W = 7.6, 4.88
SIDE = math.hypot(L, W) / 2                 # one side of the rhombus
INNER = L * W / (4 * SIDE)                  # from the axis square to a side
SQUARE_TO_SIDE = np.array([W, L]) / math.hypot(L, W)


def stone(setting: str = 'bezel', shape: str = 'lozenge') -> export.Stone:
    return export.Stone(shape, (L, W), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), setting, (1.0, 0.0, 0.0))


def rhombus(grow: float = 0.0) -> m3d.CrossSection:
    """The girdle, written out here and not taken from the engine; grow: mm square to its sides."""
    k = 1 + grow / INNER
    return m3d.CrossSection([[(k * L / 2, 0), (0, k * W / 2), (-k * L / 2, 0), (0, -k * W / 2)]])


def cup(top: float) -> m3d.Manifold:
    """A collet round the stone, open under it, its wall straight up to `top` over the girdle and 0.03 mm clear."""
    body = m3d.Manifold.extrude(rhombus(0.7), top + 2.4).translate((0, 0, -2.4))
    well = m3d.Manifold.extrude(rhombus(0.03), 3.0)
    under = m3d.Manifold.extrude(rhombus(0.03), 2.0, scale_top=(0.0, 0.0)).mirror((0, 0, 1))
    hole = m3d.Manifold.cylinder(4.0, 0.8, 0.8, 48).translate((0, 0, -3.5))
    return body - well.translate((0, 0, -0.073)) - under.translate((0, 0, -0.073)) - hole


def posts(reach: float) -> m3d.Manifold:
    """A post at the middle of each side, `reach` mm in over the girdle (negative: beside it), above the girdle only."""
    out = []
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        n = SQUARE_TO_SIDE * [sx, sy]
        at = np.array([sx * L / 4, sy * W / 4]) + n * (0.3 - reach)
        turn = math.degrees(math.atan2(n[1], n[0]))
        out.append(m3d.Manifold.cube((0.6, 0.8, 1.2), True).rotate((0, 0, turn)).translate((*at, 0.7)))
    return m3d.Manifold.batch_boolean(out, m3d.OpType.Add)


def held(metal: m3d.Manifold, shape: str = 'lozenge') -> bool:
    return Q.stone_checks(metal, [stone('prong', shape)])['rows'][0]['retained']


def test_the_outline_is_the_rhombus() -> None:
    for n in (48, 64, 96, 197):
        o = export._outline('lozenge', L, W, n)
        assert np.allclose(np.abs(o[:, 0]) / (L / 2) + np.abs(o[:, 1]) / (W / 2), 1.0), n
        for corner in ((L / 2, 0), (0, W / 2), (-L / 2, 0), (0, -W / 2)):
            assert np.linalg.norm(o - corner, axis=1).min() < 1e-9, (n, corner)
        turning = o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]
        assert abs(turning.sum() / 2 - L * W / 2) < 1e-9, (n, turning.sum() / 2)     # and counter-clockwise


def test_the_weight_is_the_solids_own() -> None:
    table, crown, girdle, pavilion = export.CUTS['lozenge']
    volume = L * W / 2 * W * (crown * (1 + table + table ** 2) / 3 + girdle + pavilion / 3)
    gem = export.gem_mesh(stone())
    assert gem.is_watertight and abs(gem.volume - volume) < 1e-6 * volume, (gem.volume, volume)
    assert abs(export.carat(stone()) - volume * 3.52 / 200) < 1e-6, export.carat(stone())
    zirconia = export.Stone('lozenge', (L, W), (0, 0, 0), material='cz')
    assert abs(export.carat(zirconia) / export.carat(stone()) - export.gem_weight.density('cz') / 3.52) < 1e-9
    row = export.stone_table([stone(), stone()])[0]
    assert row['shape'] == 'lozenge' and row['count'] == 2 and row['ct_each'] == round(volume * 3.52 / 200, 3), row


def test_the_picture_is_the_same_stone() -> None:
    m = render_gems.cut_mesh('lozenge', L, W)
    assert m.is_watertight and np.allclose(m.extents[:2], (L, W)), m.extents
    assert (np.abs(m.vertices[:, 0]) / (L / 2) + np.abs(m.vertices[:, 1]) / (W / 2)).max() < 1 + 1e-9


def test_retention_is_measured_against_the_four_sides() -> None:
    beside, over = posts(-0.02), posts(0.4)
    assert held(beside, 'oval'), 'an ellipse of the same size takes these posts for metal over the stone'
    assert not held(beside), 'posts beside the four sides hold nothing down'
    assert held(over), 'tips over the crown hold it'


def test_the_margin_at_a_side_is_in_millimetres() -> None:
    middle = np.array([L / 4, W / 4])
    for inward in (0.03, 0.06, 0.5):
        p = middle - SQUARE_TO_SIDE * inward
        rho = Q.girdle_rho('lozenge', p[0] / (L / 2), p[1] / (W / 2))
        assert abs((1 - rho) / Q.rho_per_mm('lozenge', L, W) - inward) < 1e-9, (inward, rho)
    assert Q.rho_per_mm('oval', L, W) == 2 / W


def _after(metal: m3d.Manifold) -> list[str]:
    return stone_plan.plan(seats.manifold_to_trimesh(metal), [stone()], 'cz', 18, 'yellow', False)['problems']


def _before(metal: m3d.Manifold) -> list[str]:
    return stone_plan.plan(seats.manifold_to_trimesh(metal), [stone('prong')], 'cz', 18, 'yellow', True)['problems']


def test_an_open_seat_is_accepted_and_a_closed_one_refused() -> None:
    """The setter drops the stone into a wall that stands straight up; one already leaning over the crown stops it."""
    collet = cup(0.9)
    circle = m3d.Manifold.cylinder(0.5 * W, 0.48 * W, 0.48 * W, 48).translate((0, 0, 0.05 * W))
    assert (collet ^ circle).volume() > 1e-2, 'the wall stands inside the circle of the width'
    assert _after(collet) == [], _after(collet)
    leaning = collet + posts(0.3).translate((0, 0, 0.6))
    assert any('setter cannot' in p and 'lozenge' in p for p in _after(leaning)), _after(leaning)


def test_a_wall_beside_the_stone_does_not_hold_it_in_the_flask() -> None:
    collet = cup(0.9)
    assert any('nothing closes over' in p for p in _before(collet)), _before(collet)
    closed = collet + posts(0.3).translate((0, 0, 0.6))
    assert not any('nothing closes over' in p for p in _before(closed)), _before(closed)


def test_the_closing_test_is_no_weaker_on_the_other_cuts() -> None:
    """Whatever the circle of the width said is still asked, whole, of every cut that was judged by it."""
    for cut in (*export.CUTS, 'cabochon'):
        if cut == 'lozenge':
            continue
        s = export.Stone(cut, (W,) if cut == 'round' else (L, W), (0, 0, 0), x_axis=(1, 0, 0))
        circle = m3d.Manifold.cylinder(0.5 * W, 0.48 * W, 0.48 * W, 48).translate((0, 0, 0.05 * W))
        left = min((circle - space).volume() for space in stone_plan._crown_spaces(s))
        assert left < 1e-6, (cut, left)
    # a tip over a princess's corner only: the circle misses it, so a setter is now stopped by it, and in the flask it
    # still does not count as enough
    tip = m3d.Manifold.cube((0.6, 0.4, 0.6), True).translate((L / 2 - 0.3, W / 2 - 0.2, 1.2))
    princess = export.Stone('princess', (L, W), (0, 0, 0), x_axis=(1, 0, 0))
    assert stone_plan._metal_over(tip, princess) == [False, True]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
