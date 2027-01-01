"""Flat blind wells told by `bench.flat_wells`: planted pairs. Run: PYTHONPATH=engine python engine/bench/test_flat_wells.py"""
import tempfile

import manifold3d as m3d
import numpy as np

import seats
from bench import checklist, flat_wells as W

BLOCK = m3d.Manifold.cube((8, 8, 7), True)          # its top is at z 3.5


def box(a, b, c, at):
    return m3d.Manifold.cube((a, b, c), True).translate(at)


def pocket(a, b, deep):
    return box(a, b, deep, (0, 0, 3.5 - deep / 2 + 1e-3))


def told(hole, block=BLOCK) -> list:
    return W.wells(seats.manifold_to_trimesh(block - hole))


def test_a_deep_flat_pocket_is_told_and_a_shallow_one_is_not():
    for a, b, deep, over in ((4, 2.4, 6.5, True), (4, 2.4, 4.7, False), (3, 1, 2.6, True), (3, 1, 1.9, False),
                             (2, 0.6, 1.6, True), (2, 0.6, 1.1, False), (6, 1.2, 3.0, True)):
        got = told(pocket(a, b, deep))
        assert len(got) == int(over), (a, b, deep, got)
        if over:
            assert abs(got[0]['wide'] - min(a, b)) < 0.05 and abs(got[0]['deep'] - deep) < 0.2, (a, b, deep, got)


def test_a_round_hole_is_left_to_the_round_check():
    drill = m3d.Manifold.cylinder(2.8, 0.65, 0.65, 48).translate((0, 0, 3.5 - 2.8 + 1e-3))
    assert told(drill) == []


def test_a_gap_between_a_stud_and_a_wide_cup_is_no_well():
    cup = m3d.Manifold.cylinder(1.4, 2.0, 2.0, 64).translate((0, 0, 2.1 + 1e-3))
    studs = sum((m3d.Manifold.cylinder(1.4, 0.35, 0.35, 32).translate((1.25 * np.cos(t), 1.25 * np.sin(t), 2.1))
                 for t in np.linspace(0, 2 * np.pi, 9, endpoint=False)), m3d.Manifold())
    studs += m3d.Manifold.cylinder(1.4, 0.5, 0.5, 32).translate((0, 0, 2.1))   # every gap now 0.4 to 0.6 wide, 1.4 deep
    assert told(cup - studs) == []


def test_a_vent_in_the_side_is_a_way_out_and_a_slit_is_not():
    well = pocket(3, 1, 5.0)                             # floor at z -1.5
    vent = well + box(0.6, 5.0, 0.6, (0, 2.5, 2.4))      # out through the side of the block, 3.6 above the floor
    assert told(vent) == []
    slit = well + box(0.1, 5.0, 4.0, (0, 2.5, 0.8))      # a joint's gap, too narrow to hold a core
    assert len(told(slit)) == 1, told(slit)


def test_a_vent_through_the_floor_is_a_way_out():
    well = pocket(4, 2.4, 6.0)                            # a clasp's box, with and without its core vent
    assert len(told(well)) == 1
    assert told(well + box(0.8, 0.8, 2.0, (0, 0, -3.0))) == []


def test_an_open_slot_with_a_ledge_is_no_well():
    slot = box(1.0, 3.0, 5.0, (0, 0, 2.0)) + box(1.4, 3.0, 3.6, (0, 0, -1.75))
    assert told(slot) == []


def test_the_sign_off_tells_it_and_does_not_refuse_for_it():
    metal = seats.manifold_to_trimesh(BLOCK - pocket(3, 1, 2.6))
    order = checklist.Order('pendant', karat='18k', bail=checklist.Bail((0, 4, 0), 'Z', 1.0))
    with tempfile.TemporaryDirectory() as folder:
        signed = checklist.sign_off(metal, [], order, folder, photo_stones=[])
    said = [line for line in signed['notes'] if 'flat blind well' in line]
    assert len(said) == 1 and '1.00 mm wide' in said[0], signed['notes']
    assert not [line for line in signed['failing'] if 'flat blind' in line], signed['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
