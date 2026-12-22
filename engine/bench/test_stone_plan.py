"""Tests of bench.stone_plan's seat checks. Run: uv run python engine/bench/test_stone_plan.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np

import export
import seats
from bench import stone_plan

D = 1.9
SLAB = m3d.Manifold.cube((8.0, 8.0, 2.0), True).translate((0.0, 0.0, -1.0))
FRAME = seats.frame_at((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
CAB = export.Stone('cabochon', (D, D), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'bezel', material='emerald')


def collet() -> m3d.Manifold:
    """A round cabochon's collar and open seat, as a figure's eye is set after casting."""
    rim = seats.stone_rim('cabochon', D, D, FRAME, walls=(0.35, 0.3))
    seat = seats.cabochon_seat(D, D, FRAME, hole_ratio=0.45, stone_type='emerald')
    return seats.apply_settings(SLAB, [rim, seat], max_faces=None)


def test_an_open_cabochon_collar_can_be_set() -> None:
    assert stone_plan._after_problems(collet(), [CAB]) == []


def test_metal_over_a_cabochon_is_still_found() -> None:
    bridge = m3d.Manifold.cube((D + 1.0, 0.4, 0.3), True).translate((0.0, 0.0, 1.0))
    wall = m3d.Manifold.cube((0.3, 0.4, 1.2), True)
    over = collet() + bridge + wall.translate((-D / 2 - 0.35, 0.0, 0.5)) + wall.translate((D / 2 + 0.35, 0.0, 0.5))
    problems = stone_plan._after_problems(over, [CAB])
    assert len(problems) == 1 and 'cannot put the stone in' in problems[0], problems


def test_a_cabochon_girdle_is_round() -> None:
    radius = np.linalg.norm(export._outline('cabochon', D, D, 48), axis=1)
    assert np.allclose(radius, D / 2), (radius.min(), radius.max())


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'ok')
