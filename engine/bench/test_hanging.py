"""uv run python engine/bench/test_hanging.py: Rest positions against statics worked out by hand, on closed
solids: straight, rolled, nodding, edge on, a drop on a pendant, a drop that cannot swing, one solid through another."""
import math
import sys
from pathlib import Path

import manifold3d as m3d
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import hanging as H
from bench.bail import Bail
from cad.pendants import torus


def near(got: float, want: float, within: float = .01) -> None:
    assert abs(got - want) <= within, f'{got} is not {want} within {within}'


def box(size, centre) -> m3d.Manifold:
    return m3d.Manifold.cube(size, True).translate(centre)


def plate(offset=(0.0, 0.0, 0.0)) -> m3d.Manifold:
    """2 x 6 x 1 mm, its middle 6 mm under the origin, moved by `offset`."""
    return box((2, 6, 1), (offset[0], -6 + offset[1], offset[2]))


def one(solid, **more) -> H.Report:
    return H.hang([H.Free('plate', solid, (0.0, 0.0, 0.0), reach_mm=10, **more)])


def test_a_part_under_its_pivot_stays():
    r = one(plate())
    assert (r.parts[0].faces, r.parts[0].roll_deg, r.parts[0].nod_deg, r.failures) == ('forward', 0.0, 0.0, ())


def test_weight_to_one_side_rolls_it_under_the_pivot():
    r = one(plate((2, 0, 0)))
    near(r.parts[0].roll_deg, -math.degrees(math.atan2(2, 6)), .01)
    assert any(f.startswith('hanging.roll') for f in r.failures)
    moved = plate((2, 0, 0)).transform(r.moves['plate'][:3, :4])
    lo, hi = moved.bounding_box()[0], moved.bounding_box()[3]
    near((lo + hi) / 2, 0, .02)      # the centre of mass lies under the pivot


def test_weight_in_front_makes_the_face_look_down():
    r = one(plate((0, 0, 2)))
    near(r.parts[0].nod_deg, math.degrees(math.atan2(2, 6)), .01)
    near(r.parts[0].front_deg, r.parts[0].nod_deg, .01)
    assert any('looks 18.4 deg down' in f for f in r.failures)


def test_a_joint_with_one_hinge_keeps_the_other_angle():
    r = one(plate((2, 0, 2)), axes=('nod',))
    assert r.parts[0].roll_deg == 0 and r.parts[0].nod_deg > 0


def test_an_earring_frame_has_its_own_up_and_front():
    r = H.hang([H.Free('hoop', box((2, 1, 6), (0, -2, -6)), (0.0, 0.0, 0.0), reach_mm=10)], wear=H.Wear(up=(0, 0, 1), front=(0, -1, 0)))
    near(r.parts[0].nod_deg, 18.43, .01)


def test_each_ring_turns_the_face_a_quarter():
    for axis, rings, turn in (('X', 0, 0), ('Z', 1, 0), ('Z', 0, 90), ('X', 1, 90), ('X', 2, 0)):
        assert H.ring_turn(axis, rings) == turn, (axis, rings)


def pendant() -> m3d.Manifold:
    """A plate under a loop whose opening runs front to back (Z), its middle at the origin."""
    return torus(2.0, 0.8, 'Z') + box((6, 8, 1), (0, -5.6, 0))


def test_a_bail_on_the_chain_itself_turns_the_pendant_edge_on():
    metal = pendant()
    bail = Bail((0.0, 0.0, 0.0), 'Z', 1.0)
    mesh = trimesh.Trimesh(metal.to_mesh().vert_properties[:, :3], metal.to_mesh().tri_verts)
    ringed = H.hang([H.from_bail('pendant', mesh, bail, rings_between=1)])
    bare = H.hang([H.from_bail('pendant', mesh, bail, rings_between=0)])
    assert ringed.failures == ()
    assert bare.parts[0].faces == 'sideways'
    near(bare.parts[0].front_deg, 90, .1)
    assert any(f.startswith('hanging.faces') for f in bare.failures)


def test_a_drop_is_carried_to_its_holder_and_pulls_on_it():
    top = H.Free('top', box((8, 1, 1), (0, -1, 0)), (0.0, 0.0, 0.0), reach_mm=10)
    drop = H.Free('drop', box((1, 2, 1), (3.0, -4, 0)), (3.0, -1.5, 0.0), on='top', reach_mm=10)
    r = H.hang([drop, top])
    assert [p.name for p in r.parts] == ['top', 'drop']
    # 2 mm3 at x = 3 against 8 mm3 at x = 0: the top rolls until the joint of both lies under its pivot
    assert r.parts[0].roll_deg < -20
    # the drop hangs plumb whatever its holder does
    lo, hi = box((1, 2, 1), (3.0, -4, 0)).transform(r.moves['drop'][:3, :4]).bounding_box()[0::3]
    pivot = H._apply(r.moves['top'], drop.pivot)
    near((lo + hi) / 2, pivot[0], .02)


def drop_in_a_frame(gap: float) -> H.Report:
    walls = box((1, 8, 3), (-1 - gap, -5, 0)) + box((1, 8, 3), (1 + gap, -5, 0))
    drop = H.Free('drop', box((1, 4, 1), (0, -5, 0)), (0.0, 0.0, 0.0), swing_deg=H.SWING_DEG, reach_mm=10)
    return H.hang([drop], fixed={'frame': walls})


def test_a_drop_with_room_swings_and_one_in_a_narrow_frame_does_not():
    assert drop_in_a_frame(3.5).failures == ()
    tight = drop_in_a_frame(0.3)
    assert sorted(f.split(' ')[0] for f in tight.failures) == ['hanging.swing:', 'hanging.swing:']
    assert all('before it hits frame' in f for f in tight.failures)


def test_a_part_that_cannot_reach_its_rest_stops_against_what_is_there():
    wall = box((1, 10, 3), (-0.2, -6, 0))
    r = H.hang([H.Free('plate', plate((2, 0, 0)), (0.0, 0.0, 0.0), reach_mm=10)], fixed={'wall': wall})
    (axis, reached, what), = r.parts[0].stops
    assert (axis, what) == ('roll', 'wall') and -18 < reached <= 0
    assert any(f.startswith('hanging.roll') for f in r.failures) is (abs(reached) > H.MAX_ROLL_DEG)


def test_one_solid_through_another_is_said():
    r = H.hang([H.Free('plate', plate(), (0.0, 0.0, 0.0), reach_mm=10)], fixed={'bar': box((6, 1, 6), (0, -6, 0))})
    assert r.crosses[0][:2] == ('plate', 'bar') and any(f.startswith('hanging.cross') for f in r.failures)


def top_bar(**more) -> H.Free:
    return H.Free('top', box((8, 1, 1), (0, -1, 0)), (0.0, 0.0, 0.0), reach_mm=10, **more)


def drop(x: float, name: str = 'drop', **more) -> H.Free:
    return H.Free(name, box((1, 2, 1), (x, -4, 0)), (x, -1.5, 0.0), on='top', reach_mm=10, **more)


def test_a_heavier_drop_pulls_its_holder_down_on_its_side():
    assert H.hang([top_bar(), drop(-3, 'left'), drop(3, 'right')]).parts[0].roll_deg == 0
    uneven = H.hang([top_bar(), drop(-3, 'gold', density=15.5), drop(3, 'pearl', density=2.7)])
    assert uneven.parts[0].roll_deg > 15, uneven.parts[0].roll_deg


def test_a_drop_reads_its_angles_from_the_delivered_pose_not_from_its_holder():
    holder, hung = H.hang([top_bar(), drop(3)]).parts
    assert holder.roll_deg < -20 and abs(hung.roll_deg) < .01, (holder.roll_deg, hung.roll_deg)


def test_a_drop_that_cannot_roll_on_its_joint_weighs_where_it_is():
    """Its mass lies 3 mm to one side of the bar's pivot and it cannot turn under its own pivot at x = 0."""
    stiff = H.Free('drop', box((2, 4, 1), (3, -5, 0)), (0.0, -1.5, 0.0), on='top', axes=('nod',), reach_mm=10)
    holder, hung = H.hang([top_bar(), stiff]).parts
    assert holder.roll_deg < -20, holder.roll_deg
    near(hung.roll_deg, holder.roll_deg, .01)


def test_the_nod_is_worked_out_from_the_roll_that_was_reached():
    solid = box((2, 2, 1), (6, -6, 1.2))
    wall = box((1, 2, 6), (4.4, -6, 0))
    r = H.hang([H.Free('p', solid, (0.0, 0.0, 0.0), reach_mm=10)], fixed={'wall': wall})
    near(r.parts[0].roll_deg, 0, .01)
    near(r.parts[0].nod_deg, math.degrees(math.atan2(1.2, 6)), .01)


def test_a_thin_wire_is_not_stepped_over_by_a_long_drop():
    long = box((0.4, 40, 0.4), (0, -20, 0))
    wire = box((0.4, 0.4, 3), (3.5, -39, 0))                 # in the way at 5 degrees
    hung = H.Free('drop', long, (0.0, 0.0, 0.0), swing_deg=H.SWING_DEG)
    r = H.hang([hung], fixed={'wire': wire})
    assert any(f.startswith('hanging.swing') and 'hits wire' in f for f in r.failures), r.failures


def test_a_drop_asked_to_swing_far_must_swing_that_far():
    walls = box((1, 8, 3), (-4.5, -5, 0)) + box((1, 8, 3), (4.5, -5, 0))
    hung = H.Free('drop', box((1, 4, 1), (0, -5, 0)), (0.0, 0.0, 0.0), swing_deg=60, reach_mm=10)
    r = H.hang([hung], fixed={'frame': walls})
    assert any(f.startswith('hanging.swing') and 'needs 60' in f for f in r.failures), r.failures


def test_a_pivot_that_touches_nothing_is_refused():
    try:
        H.hang([H.Free('a', plate((2, 0, 0)), (0.0, 60.0, 0.0))])
    except H.HangError as err:
        assert 'pivot' in str(err), err
    else:
        raise AssertionError('a pivot 60 mm from the part was accepted')


def test_a_chain_that_does_not_pass_the_bail_is_refused():
    metal = pendant()
    mesh = trimesh.Trimesh(metal.to_mesh().vert_properties[:, :3], metal.to_mesh().tri_verts)
    try:
        H.from_bail('pendant', mesh, Bail((0.0, 0.0, 0.0), 'Z', 5.0), rings_between=1)
    except H.HangError as err:
        assert 'does not pass' in str(err), err
    else:
        raise AssertionError('a 5 mm chain was accepted in a 2 mm opening')


def test_a_question_that_cannot_be_asked_says_why():
    a = H.Free('a', plate(), (0, 0, 0), reach_mm=10)
    for free, message in (([H.Free('a', plate(), (0, -6, 0), reach_mm=10)], 'centre of mass'),
                          ([H.Free('a', plate(), (0, 0, 0), on='b', reach_mm=10)], 'not a free part'),
                          ([H.Free('a', plate(), (0, 0, 0), axes=('yaw',), reach_mm=10)], 'hinge axes'),
                          ([a, a], 'repeat'),
                          ([H.Free('a', m3d.Manifold(), (0, 0, 0))], 'not a closed solid')):
        try:
            H.hang(free)
        except H.HangError as err:
            assert message in str(err), err
        else:
            raise AssertionError(f'accepted: {message}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
