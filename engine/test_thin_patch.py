"""A thin patch that would not cast is refused, however small: a membrane between two pockets, down to 0.23 mm
across. What tapers to an edge, and a wall of 0.25 mm or more, is not one. Run: uv run python test_thin_patch.py
(from engine/, offline)."""
from __future__ import annotations

import manifold3d as m3d

import castability
import seats


def pocket_floor(t: float, d: float) -> m3d.Manifold:
    """A block with a round pocket from above and one from below, leaving a floor `t` thick and `d` across."""
    pocket = m3d.Manifold.cylinder(3, d / 2, d / 2, 96)
    return (m3d.Manifold.cube([6, 6, 3], True) - pocket.translate((0, 0, t / 2))) - pocket.translate((0, 0, -3 - t / 2))


def thickness(part: m3d.Manifold, **kw) -> dict:
    metal = seats.manifold_to_trimesh(part)
    return castability.analyse(metal.triangles, kind='pendant', scale=1.0, **kw)[0]['checks']['thickness']


def walls(got: dict) -> list[dict]:
    return [l for l in got['locations'] if l.get('kind') == 'wall']


def test_a_planted_membrane_is_refused_at_every_depth_and_size():
    for t in (.03, .06, .1):
        for d in (.28, .4, .6, 1.0, 1.8):
            got = thickness(pocket_floor(t, d))
            found = walls(got)
            assert got['verdict'] == 'fail' and found, (t, d, got['verdict'], got['reasons'])
            assert abs(found[0]['thickness_mm'] - t) < .005 and found[0]['level'] == 'fail', (t, d, found[0])


def test_a_thin_floor_is_refused_once_it_is_large_enough_and_a_sound_one_never():
    """Under 0.25 mm a wall does not cast (the wax route): refused from 0.25 mm2 of faces on. 0.3 mm is sound."""
    for t in (.14, .2):
        got = thickness(pocket_floor(t, 1.0))
        assert got['verdict'] == 'fail' and walls(got), (t, got['verdict'], got['reasons'])
        assert abs(walls(got)[0]['thickness_mm'] - t) < .005, (t, walls(got)[0])
        assert not walls(thickness(pocket_floor(t, .3))), t
    for d in (.4, 1.0):
        got = thickness(pocket_floor(.3, d))
        assert not walls(got), (d, got['reasons'])


def test_a_knife_edge_of_a_wide_angle_and_a_pointed_tip_are_no_wall():
    wedge = m3d.CrossSection([[(0, 0), (4, 0), (4, 1.2)]]).extrude(4)          # 17 degrees to a sharp edge
    cone = m3d.Manifold.cylinder(2, .8, 0.0, 96)
    base = m3d.Manifold.cube([4, 4, 1], True)
    for part in (wedge, base + cone.translate((0, 0, .4))):
        got = thickness(part)
        assert not walls(got), got['reasons']


def test_two_surfaces_a_few_microns_apart_are_a_seam():
    assert not walls(thickness(pocket_floor(.008, 1.0)))


def test_a_designer_file_is_told_and_not_refused_for_it():
    got = thickness(pocket_floor(.06, 1.0), designer_file=True)
    assert got['verdict'] == 'warn' and walls(got)[0]['level'] == 'warn', (got['verdict'], got['reasons'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
