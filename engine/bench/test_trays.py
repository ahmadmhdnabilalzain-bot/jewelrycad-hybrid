"""uv run python engine/bench/test_trays.py

A plain almond petal, 12 mm long and 5 mm wide, drawn here from two circle arcs: every measure is known beforehand.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seats
from bench import trays

LONG, WIDE = 12.0, 5.0
WALL, PROUD, BACK, RIM = 1.3, 0.36, 0.25, 0.34


def almond(long: float = LONG, wide: float = WIDE) -> tuple[np.ndarray, np.ndarray]:
    u = np.linspace(-long / 2, long / 2, 40)
    radius = (long ** 2 / 4 + wide ** 2 / 4) / wide
    v = np.sqrt(radius ** 2 - u ** 2) - (radius - wide / 2)
    return np.c_[u, v], np.c_[u, -v]


def petal(frame=None, sides=None, **k) -> trays.Tray:
    a, b = sides or almond()
    return trays.Tray(a, b, np.eye(4) if frame is None else frame,
                      **{'rim': RIM, 'proud': PROUD, 'wall': WALL, 'back': BACK, **k})


def raises(make, words: str) -> None:
    try:
        make()
    except ValueError as error:
        assert words in str(error), f'expected "{words}" in "{error}"'
        return
    raise AssertionError(f'nothing raised; expected "{words}"')


def spans(solid, x: float, y: float) -> list[tuple[float, float]]:
    """The heights between which metal lies on a vertical line."""
    mesh = seats.manifold_to_trimesh(solid)
    hits, _, _ = mesh.ray.intersects_location([[x, y, -20]], [[0, 0, 1]], multiple_hits=True)
    z = np.unique(hits[:, 2].round(4))
    return list(zip(z[::2], z[1::2]))


def test_one_closed_body_of_the_asked_size():
    solid = petal().solid()
    assert len(solid.decompose()) == 1 and solid.genus() == 0
    low, high = np.reshape(solid.bounding_box(), (2, 3))
    assert abs(high[1] - low[1] - WIDE) < 0.08 and abs(high[0] - low[0] - LONG) < 0.6, (low, high)
    assert abs(high[2]) < 0.01 and abs(low[2] + WALL) < 0.01


def test_field_rim_and_hollow_back():
    solid = petal().solid()
    (low, high), = spans(solid, 0.01, 0.01)
    assert abs(high + PROUD) < 0.01 and abs(low - (BACK - WALL)) < 0.01, (low, high)
    (low, high), = spans(solid, 0.01, WIDE / 2 - RIM / 2)
    assert abs(high) < 0.01 and abs(low + WALL) < 0.01, (low, high)


def test_flared_wall_ends_in_one_ridge_at_the_tip():
    flare = 0.12
    foot = petal(flare=flare).ring(-flare, -WALL)
    assert foot[0, -1, 0] > petal().ring(0, 0)[0, -1, 0] + flare, 'the lower edge stops short of its mitre'
    assert np.ptp(foot[:, -1, 1]) < 0.2, f'the tip is cut square, {np.ptp(foot[:, -1, 1]):.2f} mm across'


def test_field_gives_place_and_normal_in_the_piece():
    frame = np.array([[0, 0, 1, 5.0], [1, 0, 0, 6.0], [0, 1, 0, 7.0], [0, 0, 0, 1]])    # the face looks along x
    place, normal = petal(frame).field(0.5, 0.5)
    assert np.allclose(place, [5 - PROUD, 6, 7], atol=0.03), place
    assert np.allclose(normal, [1, 0, 0], atol=0.01), normal
    lifted, _ = petal(dome=0.1).field(0.5, 0.5)
    assert abs(lifted[2] - 0.1 + PROUD) < 0.01, lifted


def test_a_dished_petal_is_a_bowl_and_keeps_its_thickness():
    tray = petal(back=0.0, wall=1.0, dome=-0.2, belly=0.3)
    (low, high), = spans(tray.solid(), 0.01, 0.01)
    assert abs(high + PROUD + 0.2) < 0.01 and abs(low + 1.3) < 0.01, (low, high)
    assert abs(tray.middle - (high - low)) < 0.02, tray.middle
    (low, _), = spans(tray.solid(), 0.01, WIDE / 2 - RIM / 2)
    assert abs(low + 1.0) < 0.01, f'the wall is {-low:.2f} mm high at the rim'
    behind = trays.m3.Manifold.cube([30, 30, 6], True).translate([0, 0, -2]) - tray.room(0.25, 4)
    assert tray.solid().min_gap(behind, 1.0) > 0.2


def test_above_is_empty_over_a_clean_field_and_clears_what_comes_through():
    tray = petal()
    solid, post = tray.solid(), trays.m3.Manifold.cylinder(6, 0.8, 0.8, 40, True)
    assert (tray.above(0.3) ^ solid).volume() < 0.01
    assert (tray.above(0.3) ^ (solid + post)).volume() > 0.3
    assert (tray.above(0.3) ^ (solid + (post - tray.above(4, 0.2)))).volume() < 0.01


def test_room_leaves_the_gap_it_was_asked_for():
    tray = petal(flare=0.1)
    behind = trays.m3.Manifold.cube([30, 30, 6], True).translate([0, 0, -2]) - tray.room(0.25, 4)
    gap = tray.solid().min_gap(behind, 1.0)
    assert 0.2 < gap < 0.27, gap


def test_petals_that_cannot_be_made_are_refused():
    raises(lambda: petal(wall=0.9), 'at least 0.5')
    raises(lambda: petal(back=0.0, wall=1.0, dome=-0.2), 'at least 0.5')
    raises(lambda: petal(rim=0.2), 'no top left')
    raises(lambda: petal(sides=almond(wide=0.6)).solid(), 'leaves nothing')
    raises(lambda: petal(sides=almond()[::-1]).solid(), 'leaves nothing')
    raises(lambda: trays.smooth_side([(0, 0), (1, 1)]), 'four (u, v) points')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
