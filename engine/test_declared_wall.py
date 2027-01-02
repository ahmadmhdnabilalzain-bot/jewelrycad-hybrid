"""A hollow or thin worn wall is declared by its builder and measured on the file (lead, audit 04).

    uv run python test_declared_wall.py
"""
import manifold3d as m3d
import numpy as np

import export as E
import final_check as F
import seats

ID, WIDTH, DEEP = 17.0, 5.0, 2.5


def tube(r_in, r_out, width):
    m = m3d.Manifold.cylinder(width, r_out, r_out, 360, True) - m3d.Manifold.cylinder(width + 1, r_in, r_in, 360, True)
    return m.rotate((90, 0, 0))                     # the finger runs along +Y


def band(bore_wall=None, skin=0.8):
    """A ring band; with bore_wall, a cavity that leaves that much over the finger and `skin` outside and at the sides."""
    m = tube(ID / 2, ID / 2 + DEEP, WIDTH)
    if bore_wall:
        m -= tube(ID / 2 + bore_wall, ID / 2 + DEEP - skin, WIDTH - 2 * skin)
    return seats.manifold_to_trimesh(m)


def drained(metal):
    """The hollow opened to the outside at one side, as a cast hollow has to be (a sealed one is `voids`' to refuse)."""
    hole = m3d.Manifold.cylinder(3.0, .5, .5, 48).rotate((-90, 0, 0)).translate((0, .5, ID / 2 + 1.1))
    return seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal) - hole)


def wall(metal, declared=None):
    return F.check_wall(metal, F.Expected('ring', 1, ID, wall_mm=declared))


def seat(metal_wall):
    """A 4 mm stone over the top of the band, looking out: the metal under it is a seat's."""
    return [E.Stone('round', (4.0, 4.0, 2.4), (0.0, 0.0, ID / 2 + DEEP), (0.0, 0.0, 1.0), 'bezel', None, 'cz', {})]


def test_an_undeclared_thin_wall_is_refused_away_from_a_seat():
    got = wall(drained(band(.38)))
    assert got.status == F.FAIL and 'design says solid' in got.reason and abs(got.value - .38) < .02, (got.status, got.reason)


def under_a_stone(bore_wall):
    """A band hollow only under the top, where the stone sits."""
    cavity = tube(ID / 2 + bore_wall, ID / 2 + DEEP - .8, 3.0) ^ m3d.Manifold.cube([3.0, 3.0, 8.0], True).translate(
        (0, 0, ID / 2 + 3))
    return seats.manifold_to_trimesh(tube(ID / 2, ID / 2 + DEEP, WIDTH) - cavity)


def test_under_a_stone_seat_it_stays_open_down_to_the_designers_thinnest():
    for built, status in ((.3, F.WARN), (.2, F.FAIL)):
        metal = drained(under_a_stone(built))
        got = F.check_wall(metal, F.Expected('ring', 1, ID), seat(built))
        assert got.status == status and abs(got.value - built) < .02, (built, got.status, got.reason)
        assert F.check_wall(metal, F.Expected('ring', 1, ID)).status == F.FAIL      # no stone there: refused


def test_behind_a_sealed_cavity_the_voids_check_refuses():
    metal = band(.38)
    assert wall(metal).status == F.WARN
    assert [r for r in F.check_bodies(metal, F.Expected('ring', 1, ID)) if r.name == 'voids'][0].status == F.FAIL


def side_groove(over_finger, lip=.33, deep=1.5):
    """A groove cut into one side face of a solid band, round the whole ring: a lip `lip` thick over it."""
    cut = tube(ID / 2 + over_finger, ID / 2 + DEEP - lip, 2 * deep).translate((0, WIDTH / 2, 0))
    return seats.manifold_to_trimesh(tube(ID / 2, ID / 2 + DEEP, WIDTH) - cut)


def thin_outside(n=1, width=.6, high=.6):
    """A cavity that leaves .38 outside (.8 over the finger), with n windows through one side face into it."""
    m = tube(ID / 2, ID / 2 + DEEP, WIDTH) - tube(ID / 2 + .8, ID / 2 + DEEP - .38, WIDTH - 1.6)
    for k in range(n):
        cut = m3d.Manifold.cube([width, 2.0, high], True).translate((0, WIDTH / 2 - .2, ID / 2 + 1.46))
        m -= cut.rotate((0, 360 * k / n, 0))
    return seats.manifold_to_trimesh(m)


def test_a_lip_over_a_groove_open_to_the_outside_is_no_hollow():
    got = wall(side_groove(1.0))
    assert got.status != F.FAIL, (got.status, got.reason)


def test_the_wall_over_the_finger_under_a_groove_is_still_read():
    got = wall(side_groove(.38, lip=.8))
    assert got.status == F.FAIL and abs(got.value - .38) < .02, (got.status, got.reason)


def test_a_drain_light_openings_and_a_gallery_leave_it_a_hollow():
    """The thin skin is the outer one: the case the openness of the gap decides. A drain, windows in the side, and so
    many wide ones that thin bars are left between them: from inside, nearly all round is still metal."""
    for n, width, high in ((1, .6, .6), (4, 1.5, 1.0), (12, 3.0, 1.0)):
        got = wall(thin_outside(n, width, high))
        assert got.status == F.FAIL and abs(got.value - .38) < .02, (n, got.status, got.reason)


def beside(part):
    """The hollow band (.8 all round, drained) with `part` running beside it outside the top, joined at one end."""
    m = tube(ID / 2, ID / 2 + DEEP, WIDTH) - tube(ID / 2 + .8, ID / 2 + DEEP - .8, WIDTH - 1.6)
    post = m3d.Manifold.cube([.8, .8, 1.6], True).translate((0, -WIDTH / 2 + .4, ID / 2 + DEEP + .6))
    return drained(seats.manifold_to_trimesh(m + post + part.translate((0, 0, ID / 2 + DEEP + 1.9))))


def test_a_ray_that_clips_a_solid_corner_is_no_thinner_wall():
    rod = m3d.Manifold.cube([1.5, WIDTH, 1.5], True).rotate((0, 45, 0))        # its side corners run out to nothing
    got = wall(beside(rod), .7)
    assert got.status == F.PASS, (got.status, got.value, got.reason)


def test_a_thin_solid_fin_under_the_declared_wall_is_still_refused():
    fin = m3d.Manifold.cube([3.0, WIDTH, .38], True).translate((0, 0, -.7))
    got = wall(beside(fin), .7)
    assert got.status == F.FAIL and got.value < .7, (got.status, got.value, got.reason)


def test_a_declared_wall_passes_and_is_said():
    for d in (.38, .6):
        got = wall(band(d), declared=d)
        assert got.status == F.PASS and f'declared {d:g}' in got.reason and abs(got.value - d) < .02, (d, got.reason)


def test_a_ray_that_grazes_an_edge_is_not_the_wall_and_a_thin_patch_is():
    skin = np.full((40, 30), .6)
    skin[5, 5], skin[20, 12], skin[0, 29] = .01, .06, .04                  # single rays clipping an edge
    skin[30:33, 10:13] = .2                                                # a wall three rays wide each way
    held = F._across(skin)
    assert held[5, 5] == held[20, 12] == held[0, 29] == .6 and held[31, 11] == .2 and held.min() == .2


def test_thinner_than_declared_is_refused():
    for d, built in ((.6, .38), (.8, .38), (.8, .6)):
        got = wall(band(built), declared=d)
        assert got.status == F.FAIL and abs(got.value - built) < .02, (d, built, got.status, got.reason)


def test_a_solid_band_and_its_edges_are_no_wall():
    assert wall(band()).status == F.PASS
    round_ = m3d.Manifold.revolve(m3d.CrossSection.circle(1.0, 64).translate((ID / 2 + 1.0, 0)), 360)
    got = wall(seats.manifold_to_trimesh(round_.rotate((90, 0, 0))))       # a round wire: thin only toward its sides
    assert got.status == F.PASS, got.reason


def test_a_thin_place_in_a_wide_declared_hollow_is_refused_by_the_patch():
    """A 1.2 mm place of 0.3 under a declared 0.7 is under 1% of a wide band: `wall.declared`'s figure does not see
    it, `wall.hollow` refuses it by the patch."""
    hole = m3d.Manifold.cylinder(3.0, .5, .5, 48).rotate((-90, 0, 0)).translate((0, 14.0 / 2 - 2, ID / 2 + 1.2))
    full = tube(ID / 2, ID / 2 + DEEP, 14.0) - tube(ID / 2 + .7, ID / 2 + DEEP - .8, 14.0 - 1.6) - hole
    pocket = m3d.Manifold.cube((1.2, 1.2, .6), True).translate((0, 0, -(ID / 2 + .6))) - tube(.1, ID / 2 + .3, 14.0)
    for man, status in ((full, F.PASS), (full - pocket, F.FAIL)):
        metal = seats.manifold_to_trimesh(man)
        got = F.check_hollow_walls(metal, F._surface(metal), F.Expected('ring', 1, ID, wall_mm=.7), None)
        assert got.status == status, (got.status, got.reason)


def collet(thick, high=2.2):
    """A 3 mm stone in its own round collet standing on the band: the cast rim beside the stone, `thick` wide."""
    base = ID / 2 + DEEP - .15
    wall_ = (m3d.Manifold.cylinder(high, 1.5 + thick, 1.5 + thick, 180) - m3d.Manifold.cylinder(high + 1, 1.5, 1.5, 180).translate((0, 0, -.5)))
    metal = seats.manifold_to_trimesh(tube(ID / 2, ID / 2 + DEEP, WIDTH) + wall_.translate((0, 0, base)))
    stone = E.Stone('round', (3.0,), (0.0, 0.0, base + high - .5), (0.0, 0.0, 1.0), 'bezel', None, 'cz', {})
    return metal, [stone]


def hollow(metal, stones=None):
    return F.check_hollow_walls(metal, F._surface(metal), F.Expected('ring', 1, ID), stones)


def test_a_rim_its_seat_describes_is_judged_by_the_seats_rule_only():
    metal, stones = collet(.25)                                   # a bezel's own lip, at the seat's floor for it
    assert hollow(metal).status == F.FAIL          # no seat describes it: told
    got = hollow(metal, stones)
    assert got.status == F.PASS, (got.status, got.value, got.reason)
    metal, stones = collet(.25)                                   # the same wall with its stone set elsewhere: told
    stones[0] = E.Stone('round', (3.0,), (6.0, 0.0, stones[0].position[2]), (0.0, 0.0, 1.0), 'bezel', None, 'cz', {})
    assert hollow(metal, stones).status == F.FAIL
    metal, stones = collet(.25)                                   # and a claw seat describes no rim
    stones[0] = E.Stone('round', (3.0,), stones[0].position, (0.0, 0.0, 1.0), 'prong', None, 'cz', {})
    assert hollow(metal, stones).status != F.PASS
    thin, stones = collet(.17)                                    # under the seat's own floor: still told
    got = hollow(thin, stones)
    assert got.status != F.PASS and abs(got.value - .17) < .02, (got.status, got.value, got.reason)


def test_a_lip_with_a_second_hole_behind_it_is_that_holes_wall_too():
    well = lambda d, x, low, high: m3d.Manifold.cylinder(high - low, d / 2, d / 2, 96).translate((x, 0, low))
    solid = m3d.Manifold.cube([14, 9, 3], True) - well(4.04, 0, .3, 2) - well(2.4, 2.02 + .25 + 1.2, -2, 2)
    stone = E.Stone('round', (4.0,), (0.0, 0.0, .9), (0.0, 0.0, 1.0), 'bezel', None, 'cz', {})
    metal = seats.manifold_to_trimesh(solid)
    got = F.check_hollow_walls(metal, F._surface(metal), F.Expected('pendant', 1, None), [stone])
    assert got.status != F.PASS and .24 < got.value < .35, (got.status, got.value, got.reason)    # .25 at its narrowest


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
