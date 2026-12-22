"""bench/scales.py: overlapping scales, a faceted head and their pavé.  python engine/test_bench_scales.py"""
import itertools
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats
from bench import scales, stone_plan

S = scales.Scale(length=4.2, width=5.6, width_back=5.0, top=2.9, ridge=0.6, lift=0.6, overlap=0.5, point=0.4)


def test_a_scale_is_one_solid_with_a_ridge_down_its_middle() -> None:
    body = S.solid(scales.flat)
    assert len(body.decompose()) == 1 and body.volume() > 30
    assert np.isclose(S.face(1.0, 0.0) - S.face(1.0, S.half(1.0)), S.ridge)


def test_the_next_front_stands_lift_over_this_far_end() -> None:
    assert np.isclose(S.face(-S.overlap, 0.5) - S.face(S.length, 0.5 * S.half(S.length) / S.half(-S.overlap)), S.lift,
                      atol=1e-6)
    assert S.start(0.0) == -S.overlap - S.point and S.start(S.width / 2) == -S.overlap


def test_pave_goes_frame_to_frame_and_no_stone_leaves_the_field() -> None:
    places = S.sites(scales.flat, 1.2)
    at = [(s.frame[0, 3], s.frame[1, 3], s.d) for s in places]
    for u, x, d in at:
        assert S.half(u) - abs(x) - S.frame >= d / 2 - 1e-3 and S.length - S.back - u >= d / 2 - 1e-3
    for a, b in itertools.combinations(places, 2):
        assert np.linalg.norm(a.frame[:3, 3] - b.frame[:3, 3]) >= (a.d + b.d) / 2 + scales.GAP - 0.02
    for side in (1, -1):                        # a row lies against each side frame
        gap = min(S.half(u) - S.frame - side * x - d / 2 for u, x, d in at)
        assert gap < 0.1, gap


def test_under_keeps_seats_out_from_below_the_next_front() -> None:
    for s in S.sites(scales.flat, 1.2, under=S):
        u, x = s.frame[0, 3], s.frame[1, 3]
        assert u + s.d / 2 <= S.length + float(S.start(x))


def test_the_opening_keeps_the_skin_under_the_roof() -> None:
    hole = S.opening(scales.flat, floor=1.0, skin=0.65)
    box = hole.bounding_box()
    assert np.isclose(box[2], 1.0, atol=0.01)
    above = S.solid(scales.flat) - hole
    mid = above ^ m3d.Manifold.cube([0.1, 0.1, 9.0], True).translate([2.0, 0.0, 4.5])
    z = sorted(m.bounding_box()[2] for m in mid.decompose())
    top_part = max(mid.decompose(), key=lambda m: m.bounding_box()[2])
    assert len(z) == 2 and top_part.bounding_box()[5] - z[-1] >= 0.6, z


def test_the_setting_is_for_setting_after_casting_and_every_stone_has_beads() -> None:
    places = S.sites(scales.flat, 1.2)
    cuts, beads, stones = scales.setting(places, depth=1.0)
    assert len(stones) == len(places) == len(cuts)
    man = m3d.Manifold.batch_boolean([S.solid(scales.flat), *beads], m3d.OpType.Add)
    man -= m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
    plan = stone_plan.plan(seats.manifold_to_trimesh(man), stones, 'cz', 18, 'white', False)
    assert not plan['problems'], plan['problems'][:3]
    centres = np.array([s.frame[:3, 3] for s in places])
    tops = np.array([b.bounding_box() for b in beads])
    mids = (tops[:, :2] + tops[:, 3:5]) / 2
    for c, s in zip(centres, places):
        assert (np.linalg.norm(mids - c[:2], axis=1) < s.d / 2 + 0.2).sum() >= 2


def test_head_faces_are_found_and_paved_and_a_covered_seat_is_dropped() -> None:
    solid = scales.head([(0, -3, 0), (0, 3, 0), (7, -3, 0), (7, 3, 0), (7, 0, 3), (0, 0, 1)])
    faces = scales.top_facets(solid, lambda p: np.array([0.0, 0.0, 1.0]))
    assert len(faces) >= 2 and all(n[2] > 0.3 for _, n in faces)
    big = max(faces, key=lambda f: np.ptp(f[0], axis=0).sum())
    places = scales.facet_sites(big[0], 1.2, rim=0.3, toward=big[0].mean(0) + big[1])
    assert places and all(np.isclose(s.frame[:3, 2] @ big[1], 1.0) for s in places)
    wall = m3d.Manifold.cube([1.0, 1.0, 2.0], True).translate(list(places[0].frame[:3, 3]))
    left = scales.clear(places, solid + wall)
    assert len(left) < len(places) and len(scales.clear(places, solid)) == len(places)
    assert scales.arrises(faces, 0.3).volume() > 0


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
