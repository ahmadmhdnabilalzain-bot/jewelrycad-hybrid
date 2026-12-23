"""Self-check for engine/cad/channel_path.py: channel walls along any path.

- a straight bar, an S in plane, a wave over a ring's top and a closed circle hold every stone, one casting, measured
  on the exported STL (cad.setting_proof), stones 1.3 to 5 mm, rounds and straight-sided cuts
- the walls follow the path; a path too tight, too short, or a cut a channel does not hold, is refused
Run: cd engine && PYTHONPATH=. python -P cad/test_channel_path.py"""
import math
import sys
import warnings
from pathlib import Path

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cad import channel_path as CP, setting_proof as SP
from cad.types import Assembly, PlanGap

warnings.filterwarnings("ignore")
UP = (0.0, 0.0, 1.0)


def line(length):
    x = np.linspace(0, length, 40)
    return np.c_[x, 0 * x, 0 * x]


def s_curve(length, swing):
    x = np.linspace(0, length, 120)
    return np.c_[x, swing * np.sin(2 * math.pi * x / length), 0 * x]


def over_a_ring(r, swing):
    """A wave across the top of a ring of radius r, finger axis Y: (points, the way out at each)."""
    a = np.linspace(-1.0, 1.0, 160)
    out = np.c_[np.sin(a), 0 * a, np.cos(a)]
    return out * r + np.c_[0 * a, swing * np.sin(2.5 * a), 0 * a], out


def circle(r):
    a = np.linspace(0, 2 * math.pi, 240, endpoint=False)
    return np.c_[r * np.cos(a), r * np.sin(a), 0 * a]


def holds(part, n=None):
    if n:
        assert len(part.stones) == n, len(part.stones)
    asm = Assembly()
    asm.add(part)
    problems = SP.problems(asm)
    assert not problems, (part.meta, problems[:4])


def test_straight_rounds():
    holds(CP.build(line(12.0), UP, "round", 1.3, count=6), 6)
    holds(CP.build(line(18.0), UP, "round", 3.0), 5)


def test_s_curve():
    holds(CP.build(s_curve(20.0, 2.5), UP, "round", 2.0))


def test_wave_over_a_ring():
    pts, out = over_a_ring(11.0, 1.2)
    holds(CP.build(pts, out, "princess", 2.0))


def test_closed_circle_and_step_cuts():
    holds(CP.build(circle(9.0), UP, "round", 2.5, closed=True))
    holds(CP.build(line(14.0), UP, "baguette", 4.0, along=2.0, count=5), 5)
    holds(CP.build(line(22.0), UP, "emerald", 5.0, along=3.6, count=4), 4)


def test_walls_follow_the_path():
    path = s_curve(20.0, 2.5)
    part = CP.build(path, UP, "round", 2.0)
    v = np.asarray(part.shape.to_mesh().vert_properties)[:, :3]
    away = np.min(np.linalg.norm(v[:, None, :2] - path[None, :, :2], axis=2), axis=1)
    half = part.meta["outer_mm"] / 2
    assert away.max() < half + part.meta["wall_mm"] + 0.3, away.max()
    assert part.meta["wall_mm"] >= 0.55


def refused(what, *args, **kw):
    try:
        CP.build(*args, **kw)
    except PlanGap as e:
        assert what in str(e), (what, str(e))
        return
    raise AssertionError(f"not refused: {what}")


def test_refusals_say_what_to_change():
    refused("open the bend", circle(1.5), UP, "round", 2.0, closed=True)
    refused("at most 3", line(8.0), UP, "round", 2.0, count=6)
    refused("straight sides", line(12.0), UP, "pear", 2.0)
    refused("1.3 to 5", line(12.0), UP, "round", 0.9)
    refused("0.55", line(12.0), UP, "round", 2.0, wall=0.3)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name, flush=True)
