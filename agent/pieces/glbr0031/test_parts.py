"""glbr0031's parts() for the live bench: together they are the piece build() makes, and one change rebuilds one part.

    python agent/pieces/glbr0031/test_parts.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
import seats  # noqa: E402
from bench import live, look  # noqa: E402


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def test_the_parts_together_are_the_piece():
    m = module()
    made = {p.name: p.make(*p.args) for p in m.parts(None)}
    assert list(made) == ['links', 'clasp_box', 'clasp_tongue', 'safety', 'pin', 'stones']
    piece = m.build(None).shown()                           # with its claws pushed over; the casting has them upright
    assert made['stones'] == piece.stones
    cam = m.camera_of(None)
    one = look.silhouette(cam, trimesh.util.concatenate([piece.metal, *[f for _, f in piece.findings]]))
    together = np.any([look.silhouette(cam, live.repair_mesh(made[n])) for n in list(made)[:-1]], axis=0)
    assert (one & together).sum() / (one | together).sum() > 0.99


def test_a_change_of_the_catch_tab_rebuilds_the_clasp_box_alone():
    m = module()
    before = keys(m)
    m.TAB_LOW = m.TAB_LOW + 0.1
    after = keys(m)
    assert [n for n in before if before[n] != after[n]] == ['clasp_box']


# --- length and clasp, on the finished solids ------------------------------------------------------------------------

def straight_pair(m):
    """(link, the step between two joints): the link laid flat, its own joint at x = 0."""
    before = m.joint_angle(m.half_link(m.JOINT))           # its bar lies this far before its middle
    chord = 2 * m.JOINT * np.sin(m.STEP / 2)
    flat = m.one_link().rotate([0, np.degrees(before - m.STEP / 2), 0])      # the two joints now lie level
    return flat.translate([chord / 2, 0, -m.JOINT * np.cos(m.STEP / 2)]), chord


def test_pulled_straight_the_line_is_as_long_as_ordered():
    """The links lie flat side by side, and each joint gives as much as `pulled_length` counts."""
    m = module()
    flat, chord = straight_pair(m)
    nxt = lambda gap: (flat ^ flat.translate([chord + gap, 0, 0])).volume()
    assert nxt(m.RUN - 0.02) < 1e-4, 'the links meet before the joint is drawn out: the line cannot lie flat'
    low, high = m.RUN - 0.02, m.RUN + 0.2
    while high - low > 0.002:
        mid = (low + high) / 2
        low, high = (mid, high) if nxt(mid) < 1e-4 else (low, mid)
    box, short, _, _ = m.clasp_halves()
    meets = lambda s: (box ^ short.rotate([0, np.degrees(s / m.JOINT), 0])).volume() > 1e-4
    latch = next(s for s in np.arange(0, 1.5, 0.01) if meets(s))
    clasp = 2 * m.JOINT * np.sin((m.UNITS - m.LINKS) * m.STEP / 2)
    total = m.LINKS * chord + (m.LINKS + 1) * low + clasp + latch
    print(f'  a joint gives {low:.3f} mm, the shut clasp {latch:.2f} mm, the line is {total:.2f} mm long')
    assert abs(total - 180.0) < 1.0


def test_the_clasp_holds_shut_opens_when_pressed_and_the_safety_swings_free():
    from cad.bracelets import seat
    m = module()
    box, short, strap, pin = m.clasp_halves()
    gems = [seat.gem_solid(m.stone_at(s, 0.0), -0.01) for s in m.GEMS[:2]]
    fixed = box + gems[0] + gems[1]
    out = lambda solid, s: (fixed ^ solid.rotate([0, np.degrees(s / m.JOINT), 0])).volume()
    assert out(short, 0.8) > 0.05, 'unpressed, the tongue slides past the tab'
    aside = lambda y, z: max((fixed ^ short.translate([0, y, z]).rotate([0, np.degrees(s / m.JOINT), 0])).volume() for s in (0.0, 0.3, 0.6, 0.9))
    loose = [(y, z) for y in (-0.4, -0.3, -0.2, 0.2, 0.3) for z in (-0.2, 0.0, 0.2) if aside(y, z) < 0.01]
    assert not loose, f'pushed aside by {loose} mm the tongue slips past the tab'
    freed = m.seated(m.clasp_short() + m.flow(m.tongue(m.PRESS + 0.03), 0.0), [m.stone_at(m.GEMS[2], 0.0)], 'pressed')
    way = {round(s, 2): round(out(freed, s), 4) for s in np.arange(0, 11.5, 0.25)}
    assert max(way.values()) < 1e-3, f'pressed, it strikes on the way out: {way}'
    down = m.flow(m.button().translate([0, -m.travel_of_button() * (m.PRESS + 0.03) / m.PRESS, 0]), 0.0)
    struck = (down ^ m.clasp_short()).volume() + (down ^ box).volume()
    assert struck < 1e-3, f'the button strikes the floor of its slot before it frees the tongue: {struck:.4f} mm3'
    assert m.spring_strain() <= 0.0025, f'{100 * m.spring_strain():.3f} % strain'
    shut = strap ^ short.rotate([0, np.degrees(2.5 / m.JOINT), 0])
    assert shut.volume() > 0.05, 'the peg does not stop a tongue whose spring has let go'
    swing = {d: (hinged(m, strap, d) ^ (box + short)).volume() for d in range(15, 121, 5)}
    assert max(swing.values()) < 1e-3, f'the safety strikes as it opens: {swing}'


def hinged(m, strap, deg: float):
    from joints.base import rotation_about
    return strap.transform(rotation_about((0, m.AXIS[0], m.AXIS[1]), (1, 0, 0), deg))


def test_the_safety_snaps_shut_and_its_strap_stays_elastic():
    """Shut, nothing touches. On the way open the nib meets the rim of its groove and passes when the hook gives way by
    SNAP, no more; a strap without its nib would swing freely."""
    m = module()
    box, short, strap, _ = m.clasp_halves()
    from cad.bracelets.check import MIN_GAP
    assert (strap ^ box).volume() < 1e-4 and strap.min_gap(box, 1.0) > MIN_GAP      # the joints of the hinge, a line as in the photo
    away = strap.trim_by_plane((0, -1, 0), -(m.BOX_Y - 0.75))                       # below the knuckles it stands between
    print(f'  shut, the strap lies {strap.min_gap(box, 1.0):.3f} mm from the knuckles, {away.min_gap(box, 1.0):.3f} mm from the box')
    assert away.min_gap(box, 1.0) > 0.15, 'the strap lies too close to the box'
    way = np.arange(0.0, 15.1, 0.5)
    rigid = max((hinged(m, strap, d) ^ box).volume() for d in way)
    assert rigid > 1e-3, 'nothing holds the safety shut'
    hook = strap.trim_by_plane((0, -1, 0), 0.0)                                    # what springs: the hinge stays where it is
    gives = lambda dy: max((hinged(m, hook, d).translate([0, -dy, 0]) ^ box).volume() for d in way if d > 0.4)
    low, high = 0.0, 0.6
    while high - low > 0.004:
        mid = (low + high) / 2
        low, high = (low, mid) if gives(mid) < 1e-4 else (mid, high)
    strain, force = m.catch_spring()
    print(f'  the nib bites {high:.3f} mm as cast; filed to {m.BITE} mm the hook gives way at {100 * strain:.3f} % strain and {force:.1f} N; '
          f'the thumb travel of the spring {100 * m.spring_strain():.3f} %')
    assert low >= m.BITE + 0.1 - 0.01, 'polishing takes 0.1 mm: the bite left is too small'
    assert strain <= 0.0025
    worn = lambda d: (hinged(m, hook, d).translate([0, -(m.SNAP - m.BITE) - (m.PIN_HOLE - m.PIN_D), 0]) ^ box).volume()
    assert max(worn(d) for d in way) > 1e-3, 'filed to fit and with the play of its pin, the catch lets go by itself'


def test_the_line_bends_to_the_wrist_and_rolls_up_further():
    """Two links as worn, then turned about their joint: flat, worn, and 18 degrees a link tighter (13 links in a round)."""
    from joints.base import rotation_about
    m = module()
    one = m.one_link()
    nxt = one.rotate([0, np.degrees(m.STEP), 0])
    a = m.STEP - m.joint_angle(m.half_link(m.JOINT))
    joint = (m.JOINT * np.sin(a), 0, m.JOINT * np.cos(a))
    pull = np.array([np.cos(m.STEP), 0, -np.sin(m.STEP)])
    bent = lambda deg, slack: (one ^ nxt.transform(rotation_about(joint, (0, 1, 0), deg)).translate(slack * pull)).volume()
    claws = lambda k: k.trim_by_plane((0, 0, 1), m.FRONT - 1.0)
    print(f'  between the claws of two links {claws(one).min_gap(claws(nxt), 1.0):.3f} mm worn, between the links {one.min_gap(nxt, 1.0):.3f} mm')
    assert one.min_gap(nxt, 1.0) > 0.2
    assert max(bent(d, 0.0) for d in range(0, 19, 2)) < 1e-4
    assert bent(-np.degrees(m.STEP), m.RUN - 0.005) < 1e-3, 'the line cannot lie flat'


def test_the_upright_claws_stand_on_the_metal():
    """As cast: no slit under a claw's foot (it was 0.02 mm high), and nothing in the way of the stone."""
    m = module()
    box, short = m.clasp_halves()[:2]
    gems = [m.stone_at(s, 0.0) for s in m.GEMS]
    way = m.m3d.CrossSection.square([m.STONE, m.STONE], True).extrude(3.0)
    for name, solid, stones in (('link', m.one_link(), [m.stone_at(0.0, 0.0)]), ('clasp box', box, gems[:2]), ('short half', short, gems[2:])):
        cast = m.opened(solid, stones)
        for stone in stones:
            turn = np.degrees(np.arctan2(stone.direction[0], stone.direction[2]))
            at = cast.rotate([0, -turn, 0]).translate([0, 0, -m.GIRDLE])
            both = at.slice(0.30) ^ at.slice(-0.12) ^ m.m3d.CrossSection.square([6.5, 7.2], True)
            slit = max((both - at.slice(z)).area() for z in (-0.09, -0.05, -0.02, 0.01, 0.05))
            assert slit < 0.005, f'{name}: {slit:.2f} mm2 of slit under the claws'
            assert (at ^ way).volume() < 1e-3, f'{name}: the stone cannot go down between the claws'


def test_the_links_of_one_casting_stay_apart():
    """Cast in each other they need 0.3 mm (chains.yaml cast_link_clearance); all castings together are the bracelet."""
    m = module()
    for light in (False, True):
        files = m.castings(m.bracelet(light, cast=True))
        run = [seats.trimesh_to_manifold(x) for x in files[0][1].split(only_watertight=False)]
        assert len(run) == m.RUN_OF and len(run) * files[0][2] == m.LINKS
        gap = min(a.min_gap(b, 1.0) for i, a in enumerate(run) for b in run[i + 1:]
                  if np.linalg.norm(np.subtract(a.bounding_box(), b.bounding_box())) < 25)
        print(f'  {"light" if light else "standard"}: {gap:.3f} mm between the links of one casting')
        assert gap >= 0.30


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
