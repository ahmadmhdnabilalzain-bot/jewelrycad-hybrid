"""A swivel ring: band and bezel close an oval opening together. A sound one passes, each way of being wrong fails, and
without the declaration nothing changes.

    uv run python engine/bench/test_swivel.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import final_check as FC
import seats

from bench import checklist, piece, split, swivel

SIZE = 18.2                       # foot to the bezel's underside; from side to side it is 26
FOOT, UNDER, PIVOT = -13.0, 5.2, 7.2


def along_x(r, x0, x1, z=PIVOT):
    return m3d.Manifold.cylinder(x1 - x0, r, r, 64).rotate((0, 90, 0)).translate((x0, 0, z))


def block(x0, x1, y, z0, z1):
    return m3d.Manifold.cube((x1 - x0, 2 * y, z1 - z0)).translate((x0, -y, z0))


def band(top=10.0):
    """Half a round band with its two arms going straight up beside the bezel."""
    tube = m3d.Manifold.cylinder(4, 15, 15, 256, True) - m3d.Manifold.cylinder(6, 13, 13, 256, True)
    half = tube.rotate((90, 0, 0)).trim_by_plane((0, 0, -1), 0)
    arms = block(-15, -13, 2, -.01, top) + block(13, 15, 2, -.01, top)
    return half + arms - along_x(.65, -16, 16)


def bezel(under=UNDER, half=12.85):
    # the pin's blind hole is 2.5 deep: under twice its 1.3 width, or its core breaks in the pour (hole.blind_deep)
    return block(-half, half, 5, under, 9.2) - along_x(.65, -16, -10.35) - along_x(.65, 10.35, 16)


PINS = (('pin left', along_x(.6, -15, -10.45)), ('pin right', along_x(.6, 10.45, 15)))


def mesh(m):
    return seats.manifold_to_trimesh(m)


def bad(shank=None, head=None, size=SIZE, pins=PINS, declared=True, bushes=(), **more) -> str:
    """What the two halves of the check say, failures only."""
    metal = mesh((shank or band()) + (head or bezel()))
    order = checklist.Order('ring', bodies=2, inner_diameter_mm=size, swivel=declared, bushes=bushes, **more)
    said = [r.line() for r in FC.check_band(metal, FC.Expected('ring', 2, size, swivel=declared, **more)) if not r.ok]
    if declared:
        said += swivel.problems(metal, [(n, mesh(p)) for n, p in pins], order)
    return '; '.join(said)


def test_a_sound_swivel_ring_passes():
    assert bad() == '', bad()


def test_undeclared_it_is_refused_as_before():
    said = bad(declared=False)
    assert 'band.closed' in said, said


def test_the_ordered_size_is_the_circle_that_passes():
    assert 'ring.size' in bad(size=SIZE + .08) and 'ring.size' in bad(size=SIZE - .08)      # a round ring's +-0.05
    assert 'ring.size' in bad(head=bezel(under=UNDER - .1)), 'a bezel that hangs lower takes the size with it'
    assert bad(size=SIZE + .04) == ''


def test_a_gap_anywhere_is_found():
    assert 'band.closed' in bad(shank=band() - block(-1, 1, 9, -16, -12)), 'at the foot'
    assert 'band.closed' in bad(shank=band() - block(12, 16, 9, 1, 2)), 'in one arm'
    assert 'band.closed' in bad(shank=band(top=3.0), pins=()), 'arms that end under the bezel'


def test_the_band_is_measured_wherever_there_is_band():
    thin = band() - block(13.4, 16, 9, 0, 2)
    assert 'band.thickness' in bad(shank=thin)
    narrow = band() - (block(12, 16, 9, 0, 2) - block(12, 16, .3, 0, 2))
    assert 'band.width' in bad(shank=narrow)
    beside_the_bezel = band() - block(13.4, 16, 9, 4.4, 6.4)
    assert 'band.thickness' in bad(shank=beside_the_bezel), 'an arm is not hidden by the bezel in front of it'


def test_the_bezel_is_measured():
    hollow = bezel() - block(-9, 9, 6, UNDER + .4, 9.3)
    assert 'bezel.thickness' in bad(head=hollow)
    assert 'bezel.width' in bad(head=bezel() - (block(-2, 2, 9, 5, 10) - block(-2, 2, .25, 5, 10)))


def test_the_bezel_is_held_at_both_ends():
    assert 'on its +X side: no bought pin' in bad(pins=PINS[:1])
    assert 'on its -X side: pin left does not sit in both' in bad(pins=(('pin left', along_x(.6, -15, -12.8)), PINS[1]))
    undrilled = block(-12.85, 12.85, 5, UNDER, 9.2)
    assert 'bore its hole' in bad(head=undrilled)
    assert 'stand into the finger opening' in bad(pins=(*PINS, ('stray', along_x(.6, -12.9, -7, 0))))


BUSH = 'bush left', 'bush right'
FIXED = tuple((name, 'lasered') for name in BUSH)


def bushed(half=12.85, r=1.7):
    """The bezel with a wide hole in each end, for a bush."""
    return block(-half, half, 5, UNDER, 9.2) - along_x(r, -16, -9.6) - along_x(r, 9.6, 16)


def bush(side, outer=1.67, inner=.65, x=(10.4, 12.85)):
    x0, x1 = (-x[1], -x[0]) if side < 0 else x
    return along_x(outer, x0, x1) - along_x(inner, x0 - 1, x1 + 1)


def bush_said(left=None, bushes=FIXED, head=None, more=()):
    pins = (*PINS, (BUSH[0], left or bush(-1)), (BUSH[1], bush(1)), *more)
    return bad(head=head or bushed(), pins=pins, bushes=bushes)


def test_a_pin_may_turn_in_a_bush_fixed_in_the_bezel():
    assert bush_said() == '', bush_said()


def test_a_bush_is_held_to_what_a_pin_is_held_to():
    nothing = 'nothing holds the bezel on its -X side'
    assert bush_said(left=bush(-1, outer=1.62)) == ''
    for said, why in ((bush_said(left=bush(-1, outer=1.45)), ''),                              # loose in the bezel
                      (bush_said(left=bush(-1, x=(13.1, 13.4))), ''),                          # does not reach the bezel
                      (bush_said(left=bush(-1, inner=.85)), ''),                               # the pin rattles in it
                      (bush_said(left=bush(-1, outer=1.45, inner=.85)), ''),                   # loose in both
                      (bush_said(bushes=FIXED[1:]), 'slides out along the pin'),               # nothing stops it
                      (bush_said(head=bushed(r=1.4)), 'of bush left lies in solid metal'),      # its hole is too small
                      (bush_said(left=bush(-1, outer=1.52, inner=.78)), 'mm together'),        # loose in both, by less than a pin may be in each
                      (bush_said(left=bush(-1, x=(11.7, 12.85)), more=(('second', bush(-1, x=(10.4, 11.6))),)), 'one a side')):
        assert nothing in said and why in said, (why, said)
    alone = bad(head=bushed(), pins=(PINS[0], *PINS[1:], (BUSH[1], bush(1))), bushes=FIXED[1:])
    assert nothing in alone, 'a pin without its bush: ' + alone


def test_a_bush_closed_at_its_inner_end_stops_the_pin():
    hollow = bushed() - block(-9.8, 9.8, 4, UNDER + 1, 8.2)            # as a cored box is: nothing behind the bush
    pin, far = mesh(PINS[0][1]), 5.0
    vent, floor = along_x(.25, -11, -9), along_x(1.67, -10.35, -9.85)
    def goes(tube):
        return swivel.slides_in(pin, [mesh(hollow), mesh(tube)], far)
    assert goes(bush(-1)) == far, 'an open bush lets it into the box'
    assert goes(bush(-1) + floor) <= .1 + 1e-9
    assert goes(bush(-1) + floor - vent) <= .1 + 1e-9, 'a vent narrower than the pin still stops it'
    assert goes(bush(-1) + floor - along_x(.65, -11, -9)) == far, 'a hole as wide as the bore does not'


def test_how_far_a_pin_goes_inward_is_said_and_refuses_nothing():
    hollow = bushed() - block(-9.8, 9.8, 4, UNDER + 1, 8.2)
    floor = along_x(1.67, -10.35, -9.85)
    pins = (*PINS, (BUSH[0], bush(-1) + floor), (BUSH[1], bush(1)))
    order = checklist.Order('ring', bodies=2, inner_diameter_mm=SIZE, swivel=True, bushes=FIXED)
    found = [(n, mesh(p)) for n, p in pins]
    metal = mesh(band() + hollow)
    left, right = swivel.remarks(metal, found, order)
    washer = ('washer left', mesh(along_x(1.2, -12.99, -12.86) - along_x(.65, -14, -12)))
    assert swivel.remarks(metal, [*found, washer], order)[1:] == [right], 'a washer is not welded: it is no pin'
    assert 'pin left goes 0.' in left and 'stopped' in left and 'RISKY' not in left, left
    assert 'RISKY' in right and 'nothing stops pin right' in right, right
    assert swivel.problems(metal, found, order) == []
    blind = swivel.remarks(mesh(band() + bezel()), [(n, mesh(p)) for n, p in PINS], checklist.Order('ring', bodies=2, inner_diameter_mm=SIZE, swivel=True))
    assert len(blind) == 2 and all('stopped' in s for s in blind), blind


def test_the_bush_declaration_names_a_part_and_a_way():
    assert 'no bought part' in bush_said(bushes=(*FIXED, ('ghost', 'lasered')))
    assert 'fixed how' in bush_said(bushes=(FIXED[0], (BUSH[1], 'glued')))


def test_the_sheet_names_the_seam_and_weighs_the_bushes():
    order = checklist.Order('ring', bodies=2, inner_diameter_mm=SIZE, swivel=True, bushes=FIXED)
    parts = [(n, mesh(bush(s))) for n, s in zip(BUSH, (-1, 1))]
    lines = swivel.sheet(order)
    assert len(lines) == 2 and all('lasered to the bezel' in s and 'before the pin' in s and 'heat harms' in s for s in lines), lines
    grams = swivel.bush_grams(order, [*parts, ('pin', mesh(PINS[0][1]))])
    assert abs(grams - sum(m.volume for _, m in parts) * .0155) < .02 and grams > .4, grams
    plan = split.Plan((('band', mesh(band())),), 'assembled', (), (), ())
    whole = [float(next(s for s in split.sheet(order, plan, False, g) if 'finished whole' in s).split()[2]) for g in (0.0, grams)]
    assert abs(whole[1] - whole[0] - grams) < .011, whole


def test_a_band_whose_own_ends_go_into_the_bezel_needs_no_pin():
    own = band() + along_x(.6, -14.5, -10.45) + along_x(.6, 10.45, 14.5) + along_x(.8, -14.8, -13.1) + along_x(.8, 13.1, 14.8)
    assert bad(shank=own, pins=()) == '', bad(shank=own, pins=())


def test_the_declaration_must_fit_the_piece():
    tube = m3d.Manifold.cylinder(4, 11, 11, 256, True) - m3d.Manifold.cylinder(6, 9.1, 9.1, 256, True)
    ring = mesh(tube.rotate((90, 0, 0)))
    said = {r.name: r for r in FC.check_band(ring, FC.Expected('ring', 1, 18.2, swivel=True))}
    assert not said['ring.swivel'].ok and not said['ring.size'].ok and not said['band.closed'].ok
    assert all(r.ok for r in FC.check_band(ring, FC.Expected('ring', 1, 18.2)))
    assert 'swivel and open shank at once' in bad(open_shank=True)
    assert 'only a ring' in swivel.problems(ring, (), checklist.Order('pendant', swivel=True))[0]


def test_the_sign_off():
    metal, pins = mesh(band() + bezel()), [(n, mesh(p)) for n, p in PINS]
    castings = (('shank', mesh(band())), ('bezel', mesh(bezel())))      # 0.150 apart: never one casting (bench.split)
    with tempfile.TemporaryDirectory() as d:
        order = checklist.Order('ring', bodies=2, inner_diameter_mm=SIZE, swivel=True, design='swivel')
        for found, held in ((pins, True), (pins[:1], False)):
            rep = checklist.sign_off(metal, [], order, d, photo_stones=[], findings=found, castings=castings)
            assert rep['castable'] == held, rep['failing']
            assert held or [f for f in rep['failing'] if 'nothing holds the bezel' in f] == rep['failing'], rep['failing']
        whole = checklist.sign_off(metal, [], order, Path(d) / 'whole', photo_stones=[], findings=pins)
        assert any(f.startswith('split:') for f in whole['failing']), whole['failing']


def test_what_lies_on_the_bezel_is_the_bezels_though_the_bands_box_holds_it_too():
    parts = [mesh(band()), mesh(bezel())]
    skin = parts[1].vertices[parts[1].vertices[:, 2] > PIVOT]
    for castings, its in ((parts, 1), (parts[::-1], 0)):
        assert piece.nearest_casting(castings, skin) == its
        assert piece.nearest_casting(castings, parts[0].vertices[parts[0].vertices[:, 2] < 0]) == 1 - its


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
