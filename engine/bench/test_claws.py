"""Claws drawn closed over a stone become claws a setter can use. Run: python engine/bench/test_claws.py"""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, claws, nicks, stone_plan  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad.bracelets import model  # noqa: E402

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


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(f'{name}: ok')
