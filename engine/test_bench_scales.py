"""bench/scales.py: overlapping scales, a faceted head and their pavé.  python engine/test_bench_scales.py"""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats
from bench import checklist, pave, scales

S = scales.Scale(length=4.2, width=5.6, width_back=5.0, top=2.9, ridge=0.6, lift=0.6, overlap=0.5, point=0.4)


def test_a_scale_is_one_solid_with_a_ridge_down_its_middle() -> None:
    body = S.solid(scales.flat)
    assert len(body.decompose()) == 1 and body.volume() > 30
    assert np.isclose(S.face(1.0, 0.0) - S.face(1.0, S.half(1.0)), S.ridge)


def test_the_next_front_stands_lift_over_this_far_end() -> None:
    assert np.isclose(S.face(-S.overlap, 0.5) - S.face(S.length, 0.5 * S.half(S.length) / S.half(-S.overlap)), S.lift,
                      atol=1e-6)
    assert S.start(0.0) == -S.overlap - S.point and S.start(S.width / 2) == -S.overlap


def test_the_field_lies_inside_the_frame_and_stays_from_under_the_next_front() -> None:
    p = S.field_points(scales.flat)
    u, x = p[:, 0], p[:, 1]
    assert (S.half(u) - np.abs(x) >= S.frame - 1e-9).all() and (u <= S.length - S.back + 1e-9).all()
    under = S.field_points(scales.flat, under=S)
    assert (under[:, 0] <= S.length + S.start(under[:, 1]) + 1e-9).all() and len(under) < len(p)


def test_rows_fill_the_field_from_frame_to_frame() -> None:
    d, lines = S.stone_rows(scales.flat, 1.2)
    assert d in seats.MELEE_MM and len(lines) >= 2
    room = 2 * (float(S.half(0.45 * S.length)) - S.frame - scales.WALL_ROOM)
    used = len(lines) * d + (len(lines) - 1) * pave.GAP_MM
    assert -0.02 <= room - used < 0.4, (room, used)


def test_the_opening_keeps_the_skin_under_the_roof() -> None:
    hole = S.opening(scales.flat, floor=1.0, skin=0.65)
    box = hole.bounding_box()
    assert np.isclose(box[2], 1.0, atol=0.01)
    above = S.solid(scales.flat) - hole
    mid = above ^ m3d.Manifold.cube([0.1, 0.1, 9.0], True).translate([2.0, 0.0, 4.5])
    z = sorted(m.bounding_box()[2] for m in mid.decompose())
    top_part = max(mid.decompose(), key=lambda m: m.bounding_box()[2])
    assert len(z) == 2 and top_part.bounding_box()[5] - z[-1] >= 0.6, z


def test_a_web_stops_the_two_openings_looking_through() -> None:
    body = S.solid(scales.flat) - S.opening(scales.flat, floor=1.0, skin=0.65, web=0.6)
    across = m3d.Manifold.cube([0.1, 20.0, 0.1], True).translate([2.0, 0.0, 1.5])
    hit = body ^ across
    box = hit.bounding_box()                     # through the slot only the web stands, on the middle line
    assert len(hit.decompose()) == 1 and np.isclose(box[4] - box[1], 0.6, atol=0.01), box


def test_pave_on_a_thin_roof_inside_frames_holds_every_stone() -> None:
    s = scales.Scale(length=5.0, width=5.6, width_back=5.0, top=2.9, ridge=0.35, frame=0.2, front=0.35, back=0.15,
                     proud=0.26, base=0.8)
    metal = s.solid(scales.flat) - s.opening(scales.flat, floor=1.0, skin=1.0, web=0.6)
    d, rows = s.stone_rows(scales.flat, 1.2)
    order = checklist.Order('ring', karat='18k', colour='white', inner_diameter_mm=17.35, design='test')
    laid = scales.pave_faces(metal, [('s', s.field_points(scales.flat, inset=0.18), d, rows)], order)
    assert not [p for p in laid.report['problems'] if not p.startswith('crevice')], laid.report['problems']
    assert len(laid.stones) >= 8
    for stone in laid.stones:                    # no girdle over a frame
        u, x, _ = stone.position
        assert float(s.half(u)) - abs(x) - s.frame >= stone.dims[0] / 2 - 0.1, (u, x, stone.dims)


def test_head_faces_keep_a_polished_border() -> None:
    corners = np.array([(0, 0, 3), (6, 0, 3), (6, 4, 3), (0, 4, 3)], float)
    p = scales.face_points(corners, 0.4)
    assert np.allclose(p[:, 2], 3) and p[:, 0].min() >= 0.4 - 1e-6 and p[:, 0].max() <= 5.6 + 1e-6
    assert p[:, 1].max() <= 3.6 + 1e-6
    solid = scales.head([(0, -3, 0), (0, 3, 0), (7, -3, 0), (7, 3, 0), (7, 0, 3), (0, 0, 1)])
    assert len(solid.decompose()) == 1 and solid.volume() > 20


def test_waist_flare_and_round_back_keep_one_solid() -> None:
    w = scales.Scale(length=4.2, width=5.6, width_back=5.0, top=2.9, ridge=0.5, waist=0.3, flare=0.25, dome=2.0, lip=0.2,
                     front=0.45, proud=0.12)
    assert len(w.solid(scales.flat).decompose()) == 1
    assert w.half(2.0) < (w.half(-w.overlap) + w.half(w.length)) / 2 - 0.2          # the flanks curve in
    assert w.half(-w.overlap) > w.width / 2 + 0.2                                    # and out at the front corners
    mid = w.front / 2 - w.overlap
    assert np.isclose(w.outer(mid, 0.0) - w.face(mid, 0.0), w.proud + w.lip, atol=0.02)


def test_a_snout_is_domed_and_its_field_covers_its_full_width() -> None:
    h = scales.Snout(length=6.0, width=1.4, width_back=5.8, top=3.5, ridge=0.7, dome=2.0, lift=0.0, overlap=0.0,
                     frame=0.2, front=0.35, stations=((0.0, 0.7, 2.0), (2.0, 1.9, 3.0), (6.0, 2.9, 3.5)))
    assert len(h.solid(scales.flat).decompose()) == 1
    assert h.face(3.0, 0.0) > h.face(3.0, 1.5) and h.half(0.0) == 0.7
    assert np.abs(h.field_points(scales.flat)[:, 1]).max() > 2.0


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
