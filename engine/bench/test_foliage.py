"""bench/foliage.py: leaves, feathers and scrolls from traced edges, in layers.  python engine/bench/test_foliage.py"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import castability  # noqa: E402
import detail_metrics  # noqa: E402
from bench import foliage as F  # noqa: E402

PPM = 10.0
AT = (0.0, 0.0)


def px(*mm):
    """(x, y) mm, y up, as photo pixels."""
    return [(x * PPM, -y * PPM) for x, y in mm]


# a leaf 12 long along x, its upper half wider (3) than its lower (2)
UPPER = px((0, 0), (3, 2.4), (6, 3), (9, 2.2), (12, 0))
LOWER = px((0, 0), (3, -1.6), (6, -2), (9, -1.5), (12, 0))
MIDDLE = px((0, 0), (12, 0))
LEAF = F.Blade(UPPER, LOWER, MIDDLE)


def closed(mesh):
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0, 'not a closed solid'
    return mesh


def hits(mesh, x, y):
    """Heights where a line straight down at (x, y) crosses the skin, from the top."""
    at, _, _ = mesh.ray.intersects_location([(x, y, 50.0)], [(0, 0, -1.0)])
    return sorted(np.reshape(at, (-1, 3))[:, 2].tolist(), reverse=True)


def build(blades, style=F.Style(), plate=None):
    return closed(F.build(blades, PPM, AT, style, plate))


def fails(words, *args):
    try:
        F.build(*args)
    except F.FoliageError as e:
        assert words in str(e), f'{words!r} is not said: {e}'
        return
    raise AssertionError('did not fail')


def test_a_blade_has_the_traced_outline():
    leaf = build([LEAF])
    trace = UPPER + LOWER[::-1]
    miss = F.outline_miss(leaf, trace, PPM, AT)
    # the tips are squared off to the narrowest castable width, so the worst point is at a tip
    assert miss['mean'] < 0.08 and miss['p95'] < 0.2 and miss['max'] < 0.6, miss
    assert abs(leaf.bounds[1, 1] - 3) < 0.15 and abs(leaf.bounds[0, 1] + 2) < 0.15, leaf.bounds


def test_the_same_trace_gives_the_same_solid():
    a, b = build([LEAF]), build([LEAF])
    assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces)


def test_the_midrib_is_a_crisp_ridge():
    s = F.Style(cup_mm=0, ridge_mm=0.3, ridge_half_mm=0.3, tilt_mm=(0, 0), arch_mm=0, lip_mm=0)
    leaf = build([LEAF], s)
    top = np.array([hits(leaf, 6, y)[0] for y in (-0.45, -0.3, 0.0, 0.3, 0.45)])
    assert abs(top[2] - top[1] - 0.3) < 0.03 and abs(top[2] - top[3] - 0.3) < 0.03, top
    assert abs(top[0] - top[1]) < 0.03 and abs(top[3] - top[4]) < 0.03, top      # flat beside it: the ridge has a foot


def test_without_a_lip_the_leaf_draws_straight_off_its_back():
    leaf = build([LEAF], F.Style(lip_mm=0))
    for x in np.linspace(1, 11, 11):
        for y in np.linspace(-1.9, 2.9, 25):
            assert len(hits(leaf, x + 0.013, y + 0.007)) in (0, 2), (x, y)


def test_the_lip_overhangs_by_no_more_than_asked_and_is_a_wall_thick():
    s = F.Style(wall_mm=0.7, lip_mm=0.4, cup_mm=0, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0, rise_mm=1.6)
    leaf = build([LEAF], s)
    under = [hits(leaf, 6, 3 - d) for d in (0.2,)]
    assert len(under[0]) == 2 and abs(under[0][0] - under[0][1] - 0.7) < 0.05, under      # the free edge itself
    inside = hits(leaf, 6, 3 - 0.6)
    assert abs(inside[-1] + s.back_mm) < 1e-3, inside                                      # past the lip: metal to the back


def test_an_upper_layer_stands_over_the_lower_with_a_gap():
    over = F.Blade(px((4, 6), (5.5, 1), (6, -4)), px((8, 6), (7.5, 1), (7, -4)), layer=1)
    s = F.Style(layer_mm=1.3, wall_mm=0.6, lip_mm=0.5, cup_mm=0, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0)
    pair = build([LEAF, over], s)
    x = 7.5 - 0.25                                                                        # inside the upper blade's lip
    found = hits(pair, x, 1.0)
    assert len(found) == 4, found                       # upper top, its underside, the lower leaf's top, the back
    assert found[1] - found[2] > 0.3, found             # air between the layers


def test_tilt_raises_the_tip_over_the_root():
    s = F.Style(tilt_mm=(0.0, 1.0), arch_mm=0, cup_mm=0, ridge_mm=0, lip_mm=0)
    leaf = build([LEAF], s)
    assert hits(leaf, 10.5, 0)[0] - hits(leaf, 1.5, 0)[0] > 0.65


def test_a_rolled_edge_stands_proud_of_the_face_beside_it():
    rolled = F.Blade(UPPER, LOWER, MIDDLE, roll_mm=(0.5, 0.0))
    s = F.Style(cup_mm=0, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0)
    leaf = build([rolled], s)
    crest, face = hits(leaf, 6, 3 - 0.5)[0], hits(leaf, 6, 3 - 1.6)[0]
    assert abs(crest - face - 0.5) < 0.05, (crest, face)
    assert hits(leaf, 6, -2 + 0.5)[0] - hits(leaf, 6, -1.0)[0] < 0.05                    # the other edge is plain


def test_flutes_are_cut_beside_the_midrib():
    s = F.Style(flutes=1, flute_mm=0.25, cup_mm=0, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0)
    leaf = build([LEAF], s)
    valley = hits(leaf, 6, 1.5)[0]                                                       # half way to the edge
    assert abs(hits(leaf, 6, 0.6)[0] - valley - 0.25) < 0.03


def test_the_face_is_hollowed_between_the_midrib_and_the_edge():
    plain = dict(cup_mm=-.4, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0, lip_mm=0)
    at = lambda **more: np.array([hits(build([LEAF], F.Style(**plain, **more)), 6, y)[0] for y in (0.0, 1.4, 2.6)])
    flat, dished = at(), at(hollow_mm=.25)
    assert abs(flat[0] - dished[0]) < 0.01 and abs(flat[1] - dished[1] - 0.25) < 0.02, (flat, dished)
    assert flat[0] - flat[2] > 0.25, flat                                     # the thickness falls to the edge


def test_the_midrib_dies_out_at_the_tip():
    s = F.Style(cup_mm=0, ridge_mm=.3, fade=.4, tilt_mm=(0, 0), arch_mm=0, lip_mm=0)
    leaf = build([LEAF], s)
    ridge = [hits(leaf, x, 0)[0] - hits(leaf, x, 0.45)[0] for x in (4.0, 9.6, 11.4)]
    assert abs(ridge[0] - 0.3) < 0.03 and 0.05 < ridge[1] < 0.25 and ridge[2] < 0.06, ridge


def test_a_point_brings_a_square_end_down_to_a_tip():
    left, right = F.rails(px((0, 0), (10, 0)), [20.0, 20.0])                             # 2 wide from end to end
    plain = dict(cup_mm=0, ridge_mm=0, tilt_mm=(0, 0), arch_mm=0, lip_mm=0, tip_mm=.3)
    blunt, pointed = build([F.Blade(left, right)], F.Style(**plain)), build([F.Blade(left, right)], F.Style(point_mm=3, **plain))
    assert hits(blunt, 9.8, 0.8), 'the plain blade is full width to its end'
    assert not hits(pointed, 9.8, 0.4) and hits(pointed, 5, 0.8), 'narrow only near the tip'
    assert hits(pointed, 9.8, 0)[0] < hits(pointed, 5, 0)[0] - 0.5 and hits(pointed, 0.2, 0.8), 'low at the tip, not the root'


def test_the_traced_edges_are_drawn_on_the_photo_before_anything_is_built():
    photo = Image.new('RGB', (200, 100), (0, 0, 0))
    left, right = F.rails([(20, 50), (180, 50)], [30, 30])
    shown = F.drawn(photo, [F.Blade(left, right)])
    red = np.argwhere(np.asarray(shown)[:, 100, 0] > 200).ravel()                # the column across its middle
    assert len(red) >= 2 and abs(red.min() - 35) <= 1 and abs(red.max() - 65) <= 1, red
    assert np.asarray(photo).max() == 0, 'the photo itself is left alone'


def test_a_hollow_that_overhangs_seal_in_is_filled():
    """Under one blade's lip, walled by a taller neighbour and two blades across: nothing cast can stay empty there."""
    band = lambda a, b, w, layer=0: F.Blade(*F.rails(px(a, b), [w * PPM, w * PPM]), layer=layer)
    blades = [band((0, 0), (10, 0), 2.0), band((0, 1.6), (10, 1.6), 2.0, 1), band((3, -2), (3, 3), 1.6, 2),
              band((7, -2), (7, 3), 1.6, 2)]
    s = F.Style(tilt_mm=(0, 0), arch_mm=0, cup_mm=0, lip_mm=.4, wall_mm=.7)
    solid = build(blades, s, plate=px((-.5, -1), (10.5, -1), (10.5, 2.5), (-.5, 2.5)))
    assert len(solid.split(only_watertight=False)) == 1, 'a sealed hollow is still inside'


def test_an_s_scroll_from_a_line_and_widths():
    t = np.linspace(0, 1, 9)
    line = px(*zip(16 * t, 3 * np.sin(2 * np.pi * t)))
    left, right = F.rails(line, np.array([4, 16, 18, 16, 14, 16, 18, 16, 4], float))
    scroll = build([F.Blade(left, right, roll_mm=(0.4, 0.4))])
    assert len(scroll.split(only_watertight=False)) == 1
    assert F.outline_miss(scroll, left + right[::-1], PPM, AT)['p95'] < 0.25


def test_a_blade_wider_than_its_curl_is_refused():
    a = np.linspace(0, np.pi, 12)
    line = px(*zip(2 * np.cos(a), 2 * np.sin(a)))
    left, right = F.rails(line, np.full(12, 60.0))                                        # 6 wide round a radius of 2
    fails('folds', [F.Blade(left, right)], PPM, AT)


def test_a_blade_whose_turns_lie_over_each_other_is_refused():
    a = np.linspace(0, 3 * np.pi, 30)
    line = px(*zip(3 * np.cos(a), 3 * np.sin(a)))
    left, right = F.rails(line, np.full(30, 10.0))
    fails('over itself', [F.Blade(left, right)], PPM, AT)


def test_blades_that_do_not_touch_need_a_plate():
    away = F.Blade(px((0, 9), (6, 11), (12, 9)), px((0, 9), (6, 7), (12, 9)))
    fails('plate', [LEAF, away], PPM, AT)
    plate = px((-1, -3), (13, -3), (13, 12), (-1, 12))
    both = build([LEAF, away], plate=plate)
    assert len(both.split(only_watertight=False)) == 1


def test_a_trace_with_too_few_points_or_a_layer_below_zero_is_refused():
    fails('at least 2 points', [F.Blade(UPPER[:1], LOWER)], PPM, AT)
    fails('layer', [F.Blade(UPPER, LOWER, layer=-1)], PPM, AT)


def test_a_layered_field_is_castable():
    feathers = [F.Blade(px((x, 3), (x + 2, 4), (x + 5, 3)), px((x, 3), (x + 2, 0), (x + 5, 3)), roll_mm=(0.25, 0.25))
                for x in (0.0, 3.0, 6.0)]
    field = build(feathers, F.Style(tilt_mm=(0.0, 0.9)), px((0, 2), (11, 2), (11, 4), (0, 4)))
    cast, _ = castability.analyse(field.triangles, kind='pendant', karat=18, scale=1.0)
    assert cast['verdict'] != 'fail', cast['checks']


def test_a_tight_narrow_scroll_passes_the_printers_detail_bar():
    """The sign-off's surface-detail grades, on a fluted, rolled spiral half a mm wide."""
    a = np.linspace(0, 3 * np.pi, 16)
    r = np.linspace(1.4, .45, len(a))
    line = np.stack([r * np.cos(a), r * np.sin(a)], 1)
    left, right = F.rails(line, np.r_[.35, np.full(14, .45), .2])
    style = F.Style(rise_mm=.3, cup_mm=.12, ridge_mm=.12, ridge_half_mm=.1, flutes=1, flute_mm=.09, flute_half_mm=.07,
                    lip_mm=0, back_mm=.35, tip_mm=.22)
    mesh = F.build([F.Blade(left, right, roll_mm=(.09, .09))], 1.0, (0, 0), style)
    m = detail_metrics.measure(mesh)
    assert m['detail_edge_mm']['p95'] <= .10 and m['turn_surface_deg'] <= 5.0, (m['detail_edge_mm'], m['turn_surface_deg'])


def test_a_narrow_blade_takes_a_shallower_midrib_and_hollow_and_passes_the_detail_bar():
    a = np.linspace(0, 3 * np.pi, 16)
    r = np.linspace(1.6, .45, len(a))
    left, right = F.rails(np.stack([r * np.cos(a), r * np.sin(a)], 1), np.r_[.2, np.full(14, .36), .14])
    style = F.Style(rise_mm=.24, tilt_mm=(0, .08), arch_mm=.08, cup_mm=-.14, hollow_mm=.07, ridge_mm=.12,
                    ridge_half_mm=.1, fade=.35, point_mm=.8, wall_mm=.25, lip_mm=0, back_mm=.35, tip_mm=.14)
    mesh = F.build([F.Blade(left, right, roll_mm=(.06, .06))], 1.0, (0, 0), style)
    turn = detail_metrics.measure(mesh)['turn_surface_deg']
    assert turn <= 5.0, turn


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
