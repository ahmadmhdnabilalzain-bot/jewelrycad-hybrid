"""Faults a caster would send back, planted and refused (night casting): a drilled hole too narrow to clear, and solids
that only meet at a point. Run: uv run python test_planted_faults.py (from engine/, offline)."""
import tempfile

from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import trimesh

import export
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


def pocketed(behind, rim):
    """(solid, stones): a round stone over a pocket with `behind` of metal at its back, open only under that stone, and a
    second stone whose well leaves a `rim` beside a window through the block (a leaf beside a flower)."""
    def well_of(d, x, low, high):
        return m3d.Manifold.cylinder(high - low, d / 2, d / 2, 96).translate((x, 0, low))
    x = 3.2
    window = x + 2.02 + rim + 1.2
    solid = (m3d.Manifold.cube([18, 9, 3], True) - well_of(6.4, -3, -1.5 + behind, .1) - well_of(4.4, -3, 0, 1)
             - well_of(6.04, -3, .9, 2) - well_of(4.04, x, .3, 2) - well_of(2.4, window, -2, 2))
    return solid, [export.Stone('cabochon', (d, d), (at, 0, z), (0, 0, 1), 'bezel') for d, at, z in ((6., -3, .91), (4., x, .31))]


def test_a_pocket_under_a_stone_is_held_to_its_own_number_and_a_stone_rim_is_not():
    def got(behind, rim, **declared):
        solid, stones = pocketed(behind, rim)
        mesh = seats.manifold_to_trimesh(solid)
        return F.check_hollow_walls(mesh, F._surface(mesh), F.Expected('pendant', 1, None, **declared), stones)
    drawn = dict(hollow='pocket behind the large stone', wall_mm=.75)
    thin = got(.6, 1.5, **drawn)
    assert thin.status == F.FAIL and abs(thin.value - .6) < .02, thin
    sound = got(.75, .52, **drawn)
    assert sound.status == F.PASS, sound                                # the rim is the stone's, not the pocket's
    assert got(.6, .52, **drawn).status == F.FAIL                       # and does not hide the pocket's own fault
    assert got(.6, .52, hollow='pocket', wall_mm=.6).status == F.PASS
    bare = got(.75, .3)                                                 # a rim is judged as on a piece that declares nothing
    assert (got(.75, .3, **drawn).status, got(.75, .3, **drawn).value) == (bare.status, bare.value) and bare.status != F.PASS, bare
    assert got(.75, .15, **drawn).status == got(.75, .15).status == F.FAIL


def test_a_ring_wall_round_a_shallow_blind_hole_is_a_wall_and_a_dimple_is_none():
    def boss(wall, deep, hole=1.1):      # a post boss: 1.2 high on a plate, a blind hole in its top
        round_ = lambda r, h, z: m3d.Manifold.cylinder(h, r, r, 96).translate((0, 0, z))
        return (m3d.Manifold.cube([6, 6, 1], True).translate((0, 0, -.5)) + round_(hole / 2 + wall, 1.2, 0)
                - round_(hole / 2, deep + 1, 1.2 - deep))
    skin = bores(boss(.25, 1.0))
    assert skin.status == F.FAIL, skin
    assert bores(boss(.5, 1.0)).status == F.PASS, bores(boss(.5, 1.0))                # at the floor
    assert bores(boss(.25, .25)).status == F.PASS, bores(boss(.25, .25))              # a flat dimple in a boss


def test_the_lip_beside_a_flat_backed_stone_is_its_collet_and_a_wall_away_from_it_is_not():
    """A flat-backed stone's place is its back, so its lip stands higher over that place than a collet over a girdle."""
    def lipped(lip, high=.6, stone=True, dome=.7):       # a stone on a ledge, a free lip round it
        round_ = lambda r, h, z: m3d.Manifold.cylinder(h, r, r, 96).translate((0, 0, z))
        solid = m3d.Manifold.cube([9, 9, 2], True).translate((0, 0, -1.)) + round_(.84 + lip, high, 0) - round_(.84, high + 1, 0)
        mesh = seats.manifold_to_trimesh(solid)
        cab = export.Stone('cabochon', (1.6, 1.6), (0, 0, .01), (0, 0, 1), 'bezel', extra={'dome_mm': dome, 'table': .85})
        return F.check_hollow_walls(mesh, F._surface(mesh), F.Expected('pendant', 1, None), [cab] if stone else [])
    whole = lipped(.35, .85)
    assert whole.status == F.WARN and abs(whole.value - .35) < .02, whole             # said, and open
    assert lipped(.15, .85).status == F.FAIL                                          # thinner than any designer's collet
    assert lipped(.35, .85, stone=False).status == F.FAIL                             # the same ring with no stone in it
    assert lipped(.35, 2.0).status == F.FAIL                                          # and a tube standing far over its stone


def blade(degrees, long):
    """A wedge standing off the right face of the block, sharp at its free end."""
    deep = 1.5
    rise = deep * np.tan(np.radians(degrees))
    pts = [(x, y, z) for y in (-long / 2, long / 2) for x, z in ((2.4, -rise), (2.4, 0.0), (2.5 + deep, 0.0))]
    return BLOCK + m3d.Manifold.hull_points(np.array(pts))


def test_a_feather_edge_is_refused_and_a_crisp_or_short_one_is_no_fault():
    def feather(solid):
        mesh = seats.manifold_to_trimesh(solid)
        return F.check_feather_edges(mesh, F._surface(mesh))
    got = feather(blade(8, 1.2))
    assert got.status == F.FAIL and got.value >= 1.0 and 'feather edge' in got.reason, (got.status, got.reason)
    for at in range(5):                                    # a fin as narrow as it is thin: two thin strips of face
        fin = BLOCK + m3d.Manifold.cube((.07, 2.5, .07), True).translate((2.53, .01 * at, 0))
        assert feather(fin).status == F.FAIL, ('a narrow fin', at)
    for name, solid in (('a block', BLOCK), ('a 45 degree edge', blade(45, 3.0)), ('0.5 long', blade(8, .5))):
        assert feather(solid).status == F.PASS, (name, feather(solid).reason)


def test_a_deep_blind_hole_is_refused_and_a_shallow_or_open_one_is_no_fault():
    def drilled(wide, deep, long=4.0):
        hole = m3d.Manifold.cylinder(deep, wide / 2, wide / 2, 48).translate((0, 0, long / 2 - deep + 1e-3))
        mesh = seats.manifold_to_trimesh(m3d.Manifold.cube((4, 4, long), True) - hole)
        return F.check_blind_wells(F._surface(mesh))
    for wide in (.4, .5, .6):                       # a narrow floor holds few samples, hardly one on the axis
        assert drilled(wide, 2.6 * wide).status == F.FAIL, ('narrow', wide)
    for wide in (.5, 1.3):                                            # both sides of the limit
        assert drilled(wide, 2.0 * wide).status == F.PASS, ('at the limit', wide, drilled(wide, 2.0 * wide).reason)
        assert drilled(wide, 2.0 * wide + .1).status == F.FAIL, ('over it', wide)
    got = drilled(.96, 2.42)
    assert got.status == F.FAIL and 2.3 < got.value < 2.7 and 'blind hole' in got.reason, (got.status, got.value)
    for name, args in (('1.5 x width', (.96, 1.45)), ('open at both ends', (.72, 2.6, 2.5))):
        assert drilled(*args).status == F.PASS, (name, drilled(*args).reason)


def test_a_seat_hole_may_go_to_the_designers_depth_and_no_deeper():
    stone = SimpleNamespace(position=(0.0, 0.0, 2.0), direction=(0.0, 0.0, 1.0), size_mm=(1.3,), dims=(1.3, 1.3))
    def drilled(deep):
        hole = m3d.Manifold.cylinder(deep, .25, .25, 48).translate((0, 0, 2 - deep + 1e-3))
        mesh = seats.manifold_to_trimesh(m3d.Manifold.cube((4, 4, 4), True) - hole)
        return F.check_blind_wells(F._surface(mesh), [stone]), F.check_blind_wells(F._surface(mesh))
    under, bare = drilled(1.12)                          # 2.24 x its width, read in 0.1 steps as about 2.2
    assert (under.status, bare.status) == (F.PASS, F.FAIL), (under.reason, bare.reason)
    under, _ = drilled(1.3)                                                       # 2.6 x
    assert under.status == F.FAIL and under.limit == 2.25, under.reason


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
