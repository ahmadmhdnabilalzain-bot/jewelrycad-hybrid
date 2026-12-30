"""Faults a caster would send back, planted and refused (night casting): a drilled hole too narrow to clear, and solids
that only meet at a point. Run: uv run python test_planted_faults.py (from engine/, offline)."""
import manifold3d as m3d

import final_check as F
import seats

BLOCK = m3d.Manifold.cube([5, 5, 3], True)


def well(d, deep, x=0.0):
    return m3d.Manifold.cylinder(deep + 1, d / 2, d / 2, 64).translate((x, 0, 1.5 - deep))


def holes(solid):
    return F.check_narrow_holes(F._surface(seats.manifold_to_trimesh(solid)))


def test_a_drilled_hole_under_the_floor_is_refused():
    for name, cut in (('blind 0.3', well(.3, 2.4)), ('through 0.3', well(.3, 4.0)), ('blind 0.2', well(.2, 1.5))):
        got = holes(BLOCK - cut)
        assert got.status == F.FAIL, (name, got.status, got.reason)


def test_wide_and_shallow_holes_and_open_slits_are_no_fault():
    slit = m3d.Manifold.cube([.3, 8, 2], True).translate((0, 0, 1))
    for name, cut in (('0.6 wide', well(.6, 2.4)), ('0.3 wide, 0.3 deep', well(.3, .3)), ('a slit open at its ends', slit),
                      ('nothing', m3d.Manifold())):
        got = holes(BLOCK - cut)
        assert got.status == F.PASS, (name, got.status, got.reason)


def test_solids_that_meet_at_a_corner_are_two():
    corner = m3d.Manifold.cube([1, 1, 1], True).translate((3, 3, 2))
    got = F.check_bodies(seats.manifold_to_trimesh(BLOCK + corner), F.Expected('pendant', 1, None))[0]
    assert got.name == 'bodies' and got.status == F.FAIL and got.value == 2, (got.status, got.value)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
