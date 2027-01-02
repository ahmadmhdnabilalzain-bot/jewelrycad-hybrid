"""valleys.fillings closes what a ball cannot enter, leaves the drawn skin exact, and closes nothing else.

    python engine/bench/test_valleys.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seats  # noqa: E402
from bench import cuts, valleys  # noqa: E402

R, BALL = 0.25, 0.16


def pair(gap: float) -> m3d.Manifold:
    return sum((m3d.Manifold.sphere(R, 96).translate((s * (R + gap / 2), 0, 0)) for s in (-1, 1)), m3d.Manifold())


def filled(man: m3d.Manifold) -> m3d.Manifold:
    return man + valleys.fillings(seats.manifold_to_trimesh(man), BALL)


def waist(man: m3d.Manifold) -> float:
    lo, hi = np.reshape((man ^ m3d.Manifold.cube((.004, 9, 9), True)).bounding_box(), (2, 3))
    return float((hi - lo)[1] / 2)


def test_two_balls_are_bridged_as_a_rolling_ball_does_and_never_by_a_thread():
    for gap in (0.02, 0.05, 0.08, 0.11, 0.13):
        man = filled(pair(gap))
        rolled = np.sqrt((R + BALL / 2) ** 2 - (R + gap / 2) ** 2) - BALL / 2          # 0.12 down to 0.02
        assert max(rolled - .02, .065) < waist(man) < R - .05, (gap, waist(man), rolled)
        assert len([b for b in man.decompose() if b.volume() > 1e-4]) == 1


def test_a_gap_the_ball_passes_stays_open():
    man = filled(pair(BALL + 0.03))
    assert len([b for b in man.decompose() if b.volume() > 1e-4]) == 2
    assert abs(man.volume() - pair(BALL + 0.03).volume()) < 1e-3


def test_two_parts_with_nothing_between_them_are_closed_each_on_its_own():
    one = pair(0.05)
    far = one + one.translate((9, 0, 0))                # more empty planes between them than are worked on at a time
    assert abs(valleys.fillings(seats.manifold_to_trimesh(far), BALL).volume()
               - 2 * valleys.fillings(seats.manifold_to_trimesh(one), BALL).volume()) < 1e-4


def test_an_open_corner_stays():
    step = m3d.Manifold.cube((1, 1, .4)) + m3d.Manifold.cube((.5, 1, .8))
    assert abs(filled(step).volume() - step.volume()) < 1e-4                       # 90 degrees


def test_an_open_groove_too_narrow_for_a_printer_gets_a_round_floor_and_a_wide_one_stays():
    def plate(open_deg, depth):                             # a V of that opening across a plate of 2 by 2 by 0.6
        w = depth * np.tan(np.radians(open_deg / 2))
        outline = m3d.CrossSection([[(-1, 0), (1, 0), (1, .6), (w, .6), (0, .6 - depth), (-w, .6), (-1, .6)]])
        return outline.extrude(2)
    narrow, wide = plate(100, .08), plate(100, .4)
    assert cuts.find(seats.manifold_to_trimesh(narrow))[0][0]['mm'] < .13
    q = valleys.floors(narrow, .13)
    assert not [c for c in cuts.find(seats.manifold_to_trimesh(q))[0] if c['mm'] < .13]
    assert 0 < q.volume() - narrow.volume() < .08 * .08 * np.tan(np.radians(50)) * 2      # less than the whole groove
    assert np.allclose(q.bounding_box(), narrow.bounding_box(), atol=1e-3)                # and nothing stands proud
    assert abs(valleys.floors(wide, .13).volume() - wide.volume()) < 1e-6


def test_the_drawn_skin_stays():
    man, drawn = seats.manifold_to_trimesh(filled(pair(.05))), pair(.05)
    out = np.linalg.norm(np.abs(man.vertices) * [1, 1, 1] - [R + .025, 0, 0], axis=1)
    far = np.abs(man.vertices[:, 0]) > .2
    assert out[far].max() < R + 1e-5 and out[far].min() > R - 1e-5, 'the grid shows on the drawn balls'
    assert man.is_watertight and man.volume > drawn.volume()


def test_a_notch_with_no_run_is_closed_and_nothing_else_is_touched():
    block = m3d.Manifold.cube((3, 3, 1.5), True)
    # three short V cuts that cross, as where three parts meet: 90 degrees open, .2 wide at the skin
    v = m3d.CrossSection([[(-.1, .001), (0, -.099), (.1, .001)]]).extrude(.7, n_divisions=12).translate((0, 0, -.35)).rotate((90, 0, 0))
    v = m3d.Manifold.batch_boolean([v.rotate((0, 0, a)) for a in (0, 60, 120)], m3d.OpType.Add).translate((.3, 0, .75))
    notched = block - v
    found = cuts.find(seats.manifold_to_trimesh(notched))[0]
    assert found and found[0]['mm'] < .12, found
    whole, left = valleys.mended(notched)
    assert not left and not [c for c in cuts.find(seats.manifold_to_trimesh(whole))[0] if c['mm'] < .126]
    assert 0 < whole.volume() - notched.volume() < 1.2 * v.volume()
    same, none = valleys.mended(block)
    assert not none and abs(same.volume() - block.volume()) < 1e-9


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
