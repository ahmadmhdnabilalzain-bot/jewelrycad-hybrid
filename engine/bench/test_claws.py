"""Claws drawn closed over a stone become claws a setter can use. Run: python engine/bench/test_claws.py"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, claws, held, nicks, quick_check, stone_plan  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad.bracelets import model, seat  # noqa: E402

STONE = export.Stone('round', (6.0,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'prong', (1.0, 0.0, 0.0))


def box(x, y, z):
    return m3d.Manifold.cube([x[1] - x[0], y[1] - y[0], z[1] - z[0]]).translate([x[0], y[0], z[0]])


def head(bend: bool) -> m3d.Manifold:
    """Four square claws on a base plate under the stone; `bend` pushes each tip 0.8 mm in over the crown."""
    parts = [box((-4, 4), (-4, 4), (-4, -3))]
    for turn in (0, 90, 180, 270):
        claw = box((3.0, 3.9), (-0.45, 0.45), (-3.1, 1.6))
        if bend:
            claw += box((2.2, 3.1), (-0.45, 0.45), (0.9, 1.6))
        parts.append(claw.rotate([0, 0, turn]))
    return m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)


def opened(metal: m3d.Manifold, stones=(STONE,)):
    cast, report = claws.open_claws(seats.manifold_to_trimesh(metal), list(stones))
    return seats.trimesh_to_manifold(cast), report


def test_closed_claws_stand_free_and_keep_their_length():
    cast, report = opened(head(bend=True))
    assert stone_plan._closed_over(head(bend=True), STONE) and not stone_plan._closed_over(cast, STONE)
    assert len(report) == 4 and len(cast.decompose()) == 1
    path = box((-2.9, 2.9), (-0.45, 0.45), (0.01, 5.0))             # the stone drops in from above
    assert (cast ^ path).volume() < 1e-6
    for row in report:                                              # 1.6 up + 0.8 in + 0.2 to file
        assert abs(row['tip_mm'] - 2.6) < 0.05, row
    assert abs(cast.bounding_box()[5] - 2.6) < 0.05


# the riser section of one of N5's square claws as claws._claws_of cut it (commit 311fa63c): x,y in the stone's frame
N5_CORNER = """
    -1.905,-3.244 -1.882,-3.241 -1.858,-3.236 -1.835,-3.228 -1.813,-3.219 -1.792,-3.208 -1.772,-3.195 -1.752,-3.181
    -1.735,-3.164 -1.719,-3.147 -1.704,-3.128 -1.691,-3.107 -1.68,-3.086 -1.671,-3.064 -1.664,-3.041 -1.658,-3.018
    -1.655,-2.994 -1.654,-2.97 -1.654,-2.837 -1.664,-2.831 -1.668,-2.817 -1.82,-2.723 -1.994,-2.598 -2.16,-2.462
    -2.316,-2.315 -2.462,-2.16 -2.598,-1.994 -2.709,-1.839 -2.721,-1.837 -2.729,-1.824 -2.97,-1.824 -2.994,-1.825
    -3.018,-1.828 -3.041,-1.833 -3.064,-1.841 -3.086,-1.85 -3.107,-1.861 -3.128,-1.874 -3.147,-1.888 -3.164,-1.905
    -3.181,-1.922 -3.195,-1.941 -3.208,-1.962 -3.219,-1.983 -3.228,-2.005 -3.236,-2.028 -3.241,-2.051 -3.244,-2.075
    -3.245,-2.099 -3.245,-2.97 -3.244,-2.994 -3.241,-3.018 -3.236,-3.041 -3.228,-3.064 -3.219,-3.086 -3.208,-3.107
    -3.195,-3.128 -3.181,-3.147 -3.164,-3.164 -3.147,-3.181 -3.128,-3.195 -3.107,-3.208 -3.086,-3.219 -3.064,-3.228
    -3.041,-3.236 -3.018,-3.241 -2.994,-3.244 -2.97,-3.245 -1.929,-3.245
"""


def test_the_end_of_a_square_corner_claw_has_no_nick():
    """Its straight sides were single edges and its dome long slivers, which the sign-off refused as a nick 0.29 mm deep
    (piece-1)."""
    section = m3d.CrossSection([[[float(v) for v in point.split(',')] for point in N5_CORNER.split()]])
    foot = m3d.Manifold.extrude(section.offset(0.3, m3d.JoinType.Round, 2.0, 64), 0.6).translate([0, 0, -0.55])
    end = seats.manifold_to_trimesh(claws._claw_end(section, 1.7430) + foot)
    assert nicks.find(end) == [], nicks.find(end)


def test_the_end_of_a_claw_with_a_hollow_side_has_no_nick():
    """A heart's tip claw: its section has hollow sides and repeated outline points, which made slivers in the dome."""
    basket = seat.basket('heart', 4.07, 4.07, 18)
    cast, _ = claws.open_claws(seats.manifold_to_trimesh(basket.metal), [basket.stone])
    assert nicks.find(quick_check._as_sent(cast)) == []


def test_the_wall_of_a_cast_claw_over_the_drop_path_leaves_no_touching_edge():
    """A basket's seat was cut with the drop path's own clearance: at a corner of the path the writer welded the two walls
    into one edge, and the export laid a peg there. It shows where 32-bit rounding is coarse, far along a bracelet."""
    for shape, length, width, x in (('marquise', 6.51, 3.26, 123.0), ('pear', 5.09, 3.26, 67.0)):
        basket = seat.basket(shape, length, width, 18)
        stone = replace(basket.stone, position=tuple(np.add(basket.stone.position, (x, 0.0, 0.0))))
        metal = seats.manifold_to_trimesh(basket.metal.translate([x, 0.0, 0.0]))
        cast, report = claws.open_claws(metal, [stone], claws.LINKED_END)
        assert report and not len(export.pinch_edges(cast)), (shape, len(export.pinch_edges(cast)))


def test_an_open_head_is_left_exactly_as_it_is():
    mesh = seats.manifold_to_trimesh(head(bend=False))
    cast, report = claws.open_claws(mesh, [STONE])
    assert cast is mesh and report == []


def test_beads_pushed_over_a_pave_stone_are_raised_not_pushed():
    stone = export.Stone('round', (1.6,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'pave', (1.0, 0.0, 0.0))
    plate = box((-2, 2), (-2, 2), (-1.5, 0.0)) - seats.trimesh_to_manifold(export.gem_mesh(stone))
    bead = m3d.Manifold.sphere(0.3, 48).translate([0.7, 0.55, 0.15])
    cast, report = opened(plate + bead, [stone])
    assert len(report) == 1 and not stone_plan._closed_over(cast, stone)
    assert cast.bounding_box()[5] > (plate + bead).bounding_box()[5]     # raised, with the allowance


def test_a_stone_on_a_tilted_frame_opens_the_same_way():
    turn = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])
    tilted = export.Stone('round', (6.0,), (5.0, 0.0, 0.0), tuple(turn @ (0, 0, 1)), 'prong', (1.0, 0.0, 0.0))
    metal = head(bend=True).transform(np.column_stack([turn, (5.0, 0.0, 0.0)]))
    cast, report = opened(metal, [tilted])
    assert len(report) == 4 and not stone_plan._closed_over(cast, tilted)


def test_the_pictures_show_the_closed_claws_and_the_files_the_cast_ones():
    closed = seats.manifold_to_trimesh(head(bend=True))
    cast, _ = claws.open_claws(closed, [STONE])
    piece = Piece(cast, [STONE], None, None, [], as_set=closed)
    assert piece.shown().metal is closed and piece.metal is cast and piece.shown().shown().metal is closed


def test_a_drawn_look_that_differs_away_from_the_stones_is_refused():
    closed = seats.manifold_to_trimesh(head(bend=True))
    cast = seats.manifold_to_trimesh(opened(head(bend=True))[0] + box((6, 8), (0, 1), (-4, -3)))
    try:
        Piece(cast, [STONE], None, None, [], as_set=closed).shown()
    except claws.ClawError as error:
        assert 'away from the stones' in str(error)
    else:
        raise AssertionError('a picture of another piece was accepted')


def test_a_lip_turned_in_behind_a_stone_from_behind_is_no_other_piece():
    """Only for a stone that goes in from behind, only round its back, and no deeper than a lip stands."""
    def frame(lip, deep=0.0):
        ring = m3d.Manifold.cylinder(3.0, 6.0, 6.0, 96).translate((0, 0, -1.5)) - m3d.Manifold.cylinder(3.0, 4.05, 4.05, 96).translate((0, 0, -1.5))
        for inner, outer, low in lip:
            ring += (m3d.Manifold.cylinder(.5, outer, outer, 96) - m3d.Manifold.cylinder(.5, inner, inner, 96)).translate((0, 0, low - deep))
        return seats.manifold_to_trimesh(ring)

    def said(stone, set_, cast):
        try:
            claws.check_as_set(set_, cast, [stone])
        except claws.ClawError as e:
            return str(e)
        return ''
    plain = export.Stone('cabochon', (8.0, 8.0), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.))
    stone = export.Stone('cabochon', (8.0, 8.0), (0., 0., 0.), (0., 0., 1.), 'bezel', (1., 0., 0.), extra={'from_behind': True})
    cast, shut = frame([]), frame([(3.7, 4.2, -.55)])
    assert said(stone, shut, cast) == ''
    assert 'away from the stones' in said(plain, shut, cast)                                    # put in from the front: refused as before
    assert 'away from the stones' in said(stone, frame([(3.7, 4.2, -.55)], deep=.4), cast)      # too deep for a lip
    wide = m3d.Manifold.cylinder(.4, 1.0, 1.0, 32).translate((7.5, 0, -.5)) + seats.trimesh_to_manifold(shut)
    assert 'away from the stones' in said(stone, seats.manifold_to_trimesh(wide), cast)         # beside the stone's place


def test_a_linked_piece_is_opened_part_by_part():
    far = head(bend=False).translate([30, 0, 0])
    linked = model.Piece('tennis', [('a', head(bend=True)), ('b', far)], 180.0, 180.0, [STONE])
    piece = Piece(seats.manifold_to_trimesh(linked.metal()), [STONE], None, None, [], assembly=linked)
    out = claws.open_piece(piece)
    assert not stone_plan._closed_over(seats.trimesh_to_manifold(out.metal), STONE) and out.as_set is piece.metal
    assert dict(out.assembly.parts)['b'] is far and dict(out.assembly.parts)['a'] is not None
    assert claws.open_piece(out) is out


def test_the_sign_off_judges_holding_on_the_set_form_only():
    # the tips burnished down onto the crown, as a set stone has them
    lips = [box((2.2, 3.1), (-0.45, 0.45), (0.0, 1.6)).rotate([0, 0, turn]) for turn in (0, 90, 180, 270)]
    closed = head(bend=True) + m3d.Manifold.batch_boolean(lips, m3d.OpType.Add)
    closed -= seats.trimesh_to_manifold(export.gem_mesh(STONE))
    cast = opened(closed)[0]
    metal, as_set = seats.manifold_to_trimesh(cast), seats.manifold_to_trimesh(closed)

    def not_held(rep) -> bool:
        return any('not retained' in r['what'] for r in rep['rejects'])
    assert not_held(checklist._quality(metal, None, [STONE], 'pendant', 18))
    assert not not_held(checklist._quality(metal, as_set, [STONE], 'pendant', 18))


def test_a_claw_with_no_room_beside_the_stone_is_refused():
    lips = [box((2.2, 3.2), (-0.45, 0.45), (-3.1, 1.6)).rotate([0, 0, turn]) for turn in (0, 90, 180, 270)]
    drawn = box((-4, 4), (-4, 4), (-4, -3)) + m3d.Manifold.batch_boolean(lips, m3d.OpType.Add)
    try:
        opened(drawn)
    except claws.ClawError as error:
        assert 'beside the girdle' in str(error)
    else:
        raise AssertionError('a claw thinner than its casting floor was written')


# A claw cast over the stone's edge, with its foot in the seat: the setter's bur takes the foot (claws._feet)
RAIL = 0.45                                                     # of the claw stands beside the stone


def foot_head(foot: float = 0.5, claws_up: bool = True) -> tuple[m3d.Manifold, m3d.Manifold]:
    """(as set, as cast): four claws 0.9 thick that start 0.45 inside the girdle of a 6 mm stone. As set the stone's own
    room is cut out of them; as cast that room is still full of metal down to `foot` under the girdle."""
    gem = seats.trimesh_to_manifold(export.gem_mesh(STONE))
    parts, inner = [box((-4, 4), (-4, 4), (-4, -3))], []
    for turn in (0, 90, 180, 270):
        parts.append((box((1.6, 3 + RAIL), (-0.45, 0.45), (-3.1, 0.0)) + box((2.55, 3 + RAIL), (-0.45, 0.45), (-0.1, 1.1))).rotate([0, 0, turn]))
        inner.append(box((2.55, 3.05), (-0.45, 0.45), (-foot, 1.1 if claws_up else 0.0)).rotate([0, 0, turn]))
    solid = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    done = solid - gem
    return done, done + (m3d.Manifold.batch_boolean(inner, m3d.OpType.Add) ^ solid)


def answer(done: m3d.Manifold, cast: m3d.Manifold) -> str:
    try:
        claws.check_as_set(seats.manifold_to_trimesh(done), seats.manifold_to_trimesh(cast), [STONE])
    except claws.ClawError as error:
        return str(error)
    return ''


def test_a_claws_foot_in_the_seat_is_the_setters_to_cut():
    done, cast = foot_head()
    assert (cast - done - box((-9, 9), (-9, 9), (-0.05, 9))).volume() > 4 * claws.ELSEWHERE_MM3      # refused without the rule
    assert answer(done, cast) == '', answer(done, cast)
    rows = claws.bearings(seats.manifold_to_trimesh(done), seats.manifold_to_trimesh(cast), [STONE])
    assert len(rows) == 4 and {r['stone'] for r in rows} == {0}
    for r in rows:
        assert 0.4 < r['depth_mm'] <= 0.51 and abs(r['left_mm'] - RAIL) < 0.05 and abs(r['cast_mm'] - 0.9) < 0.05, r
        assert abs(r['left_at']) < 0.12 and 0.4 < r['share'] < 0.6 and r['cut_mm3'] > 0.1, r


def test_a_rounded_tip_is_not_told_as_cut_away():
    done, cast = foot_head()
    tips = [box((2.0, 3.3), (-1, 1), (1.0, 1.2)).rotate([0, 0, turn]) for turn in (0, 90, 180, 270)]      # 0.15 left on top
    rows = claws.bearings(seats.manifold_to_trimesh(done - m3d.Manifold.batch_boolean(tips, m3d.OpType.Add)),
                          seats.manifold_to_trimesh(cast), [STONE])
    assert len(rows) == 4 and all(0.4 < r['share'] < 0.6 for r in rows), rows


def test_the_setter_reads_which_how_deep_which_bur_and_what_is_left():
    done, cast = foot_head()
    line, = claws.bearing_remark(seats.manifold_to_trimesh(done), seats.manifold_to_trimesh(cast), [STONE], 15.0)
    for words in ('4 claws, on stone 1 (6 mm)', '90 degree bur', 'mm under the girdle', 'mm3 a claw', 'LEFT at the thinnest: 0.4'):
        assert words in line, line
    plain = seats.manifold_to_trimesh(head(bend=False))
    assert claws.bearing_remark(plain, plain, [STONE], 15.0) == ()


def test_metal_that_is_no_claws_foot_stays_refused():
    """Each planted into a true piece whose own feet are accepted."""
    done, cast = foot_head()
    planted = {
        'a plate under the stone': box((-1.5, 1.5), (-1.5, 1.5), (-1.3, -1.0)),
        'a block under the open middle of a side': box((1.7, 2.3), (1.7, 2.3), (-0.6, -0.1)),
        'a window in the rail filled': box((2.0, 2.5), (0.5, 1.2), (-2.4, -1.6)),
        'a lump on the outer side': box((3.4, 3.7), (-0.3, 0.3), (-1.4, -0.8)),
        'a foot down to the culet': box((1.0, 2.6), (-0.45, 0.45), (-1.9, -0.4)),
    }
    for name, more in planted.items():
        assert 'away from the stones' in answer(done, cast + more), name


def test_a_foot_that_hangs_on_no_claw_is_refused():
    done, cast = foot_head(claws_up=False)                      # feet up to the girdle, and nothing cut over it
    slit = box((-2.99, 2.99), (-2.99, 2.99), (-0.12, 0.02))     # and a foot parted from its claw by a slit
    for loose in (cast - (cast - done ^ box((-9, 9), (-9, 9), (-0.05, 9))), foot_head()[1] - (foot_head()[1] - done ^ slit)):
        assert 'away from the stones' in answer(done, loose)


def test_a_claw_that_the_cut_goes_through_is_refused():
    done, cast = foot_head()
    slit = box((2.0, 4.0), (-1, 1), (0.1, 0.25))
    assert 'cuts 1 claws through' in answer(done - slit, cast), answer(done - slit, cast)
    thread = box((2.0, 3 + RAIL - 0.05), (-1, 1), (0.1, 0.25))
    assert 'cuts 1 claws through' in answer(done - thread, cast)
    gone = box((2.0, 4.0), (-1, 1), (0.0, 2.0))
    assert 'cuts 1 claws through' in answer(done - gone, cast)


def test_the_feet_are_read_anew_when_the_metal_changes():
    done, cast = foot_head()
    look, metal = seats.manifold_to_trimesh(done), seats.manifold_to_trimesh(cast)
    first = claws.bearings(look, metal, [STONE])
    metal.vertices[:, 2] += 9.0                                 # the same object, moved away from its stone
    assert len(first) == 4 and claws.bearings(look, metal, [STONE]) != first


def sheet(as_set: m3d.Manifold, metal: m3d.Manifold) -> str:
    """The spec sheet of a piece whose builder gave no remark at all."""
    with tempfile.TemporaryDirectory() as out:
        rep = checklist.sign_off(seats.manifold_to_trimesh(metal), [STONE], checklist.Order('pendant', design='head'), out,
                                 photo_stones=[], as_set=seats.manifold_to_trimesh(as_set))
        return ' '.join(checklist._sheet_text(rep['files']['pdf']).split())


def test_the_sign_off_puts_the_bearings_on_the_sheet_without_the_builders_help():
    said = sheet(*foot_head())
    assert said.count('BEARINGS') == 1 and '4 claws, on stone 1' in said and 'LEFT at the thinnest: 0.4' in said, said
    assert 'BEARINGS' not in sheet(head(bend=True), opened(head(bend=True))[0])         # claws with no foot: nothing to say


def test_a_claw_drawn_set_is_the_cast_claw_moved_and_adds_no_gold():
    """Four cast posts with the stone's way bitten out of their inner faces, as a seat bur leaves them."""
    gem = seats.trimesh_to_manifold(export.gem_mesh(STONE))
    crown = gem.bounding_box()[5]
    posts = [box((2.75, 3.65), (-0.45, 0.45), (-3.1, 0.35)).rotate([0, 0, turn]) for turn in (0, 90, 180, 270)]
    way_in = m3d.Manifold.cylinder(8, 3.05, 3.05, 256).translate([0, 0, -0.6])
    cast = box((-4, 4), (-4, 4), (-4, -3)) + m3d.Manifold.batch_boolean(posts, m3d.OpType.Add) - way_in
    mesh = seats.manifold_to_trimesh(cast)
    shut = claws.press(mesh, [STONE], posts)
    row, = held.set_gold(mesh, shut, [STONE])
    assert not row['from_nothing'] and row['added_mm3'] > .05 and abs(row['added_mm3'] - row['removed_mm3']) <= held.GOLD_TOL_MM3, row     # moved, not made
    over = m3d.Manifold.cylinder(crown, 2.9, 2.9, 256) - m3d.Manifold.cylinder(crown, 2.0, 2.0, 256)
    assert (seats.trimesh_to_manifold(shut) ^ over).volume() > .02, 'the claws reach over the stone'
    assert (seats.trimesh_to_manifold(shut) ^ gem).volume() < 1e-3, 'and stand on it, not in it'
    assert len(seats.trimesh_to_manifold(shut).decompose()) == 1, 'one piece, as the casting is: no crumbs, no loose tip'
    # the fault: the uncut posts drawn back over the casting is gold that nobody cast
    drawn = seats.manifold_to_trimesh(cast + m3d.Manifold.batch_boolean(posts, m3d.OpType.Add) - gem)
    assert held.set_gold(mesh, drawn, [STONE])[0]['from_nothing']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(f'{name}: ok')
