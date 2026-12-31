"""Faults a caster would send back, planted and refused (night casting): a drilled hole too narrow to clear, and solids
that only meet at a point. Run: uv run python test_planted_faults.py (from engine/, offline)."""
import tempfile

import manifold3d as m3d
import trimesh

import final_check as F
import seats
from bench import checklist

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


def bores(solid, **declared):
    mesh = seats.manifold_to_trimesh(solid)
    return F.check_hollow_walls(mesh, F._surface(mesh), F.Expected('pendant', 1, None, **declared), [])


def test_a_thin_wall_of_a_bore_is_refused_undeclared_and_held_to_the_number_declared():
    over = BLOCK - m3d.Manifold.cylinder(8, .6, .6, 96, True).rotate((90, 0, 0)).translate((0, 0, .52))   # 0.38 left
    bore = m3d.Manifold.cylinder(8, .6, .6, 96, True).rotate((90, 0, 0))
    between = BLOCK - bore.translate((-.79, 0, 0)) - bore.translate((.79, 0, 0))
    for name, solid in (('over a bore', over), ('between two bores', between)):
        assert bores(solid).status == F.FAIL, (name, bores(solid))
        assert bores(solid, hollow='pin bores', wall_mm=.38).status == F.PASS, (name, bores(solid, wall_mm=.38))
        assert bores(solid, hollow='pin bores', wall_mm=.45).status == F.FAIL, name
    assert bores(BLOCK - bore).status == F.PASS                                  # 0.9 of metal all round
    flange = BLOCK + m3d.Manifold.cube([7, 5, .38], True)                         # thin, and no hollow behind it
    assert bores(flange).status == F.PASS, bores(flange)


def test_a_file_that_is_no_solid_is_refused_by_name():
    whole = seats.manifold_to_trimesh(BLOCK)
    holed = trimesh.Trimesh(whole.vertices, whole.faces[2:], process=False)
    order = checklist.Order('pendant', karat='18k', colour='yellow')
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(holed, [], order, d)
    assert not rep['castable'] and rep['failing'][0].startswith('solid:') and not rep['files'], rep


def test_solids_that_meet_at_a_corner_are_two():
    corner = m3d.Manifold.cube([1, 1, 1], True).translate((3, 3, 2))
    got = F.check_bodies(seats.manifold_to_trimesh(BLOCK + corner), F.Expected('pendant', 1, None))[0]
    assert got.name == 'bodies' and got.status == F.FAIL and got.value == 2, (got.status, got.value)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
