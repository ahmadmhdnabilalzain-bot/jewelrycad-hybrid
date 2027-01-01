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
    for light in (False, True):                             # the light box once kept metal in the button's recess
        box, short, strap, pin = m.clasp_halves(light)
        gems = [seat.gem_solid(m.stone_at(s, 0.0), -0.01) for s in m.GEMS[:2]]
        fixed = box + gems[0] + gems[1]
        out = lambda solid, s: (fixed ^ solid.rotate([0, np.degrees(s / m.JOINT), 0])).volume()
        assert out(short, 0.8) > 0.05, 'unpressed, the tongue slides past the tab'
        aside = lambda y, z: max((fixed ^ short.translate([0, y, z]).rotate([0, np.degrees(s / m.JOINT), 0])).volume() for s in (0.0, 0.3, 0.6, 0.9))
        loose = [(y, z) for y in (-0.4, -0.3, -0.2, 0.2, 0.3) for z in (-0.2, 0.0, 0.2) if aside(y, z) < 0.01]
        assert not loose, f'pushed aside by {loose} mm the tongue slips past the tab'
        pressed = m.flow(m.tongue(m.PRESS + 0.03), 0.0)
        freed = m.seated(m.clasp_short(light) + pressed, [m.stone_at(m.GEMS[2], 0.0)], 'pressed')
        way = {round(s, 2): round(out(freed, s), 4) for s in np.arange(0, 11.5, 0.25)}
        assert max(way.values()) < 1e-3, f'pressed, it strikes on the way out: {way}'
        arm = lambda t: free_arm(m, m.flow(m.tongue(t), 0.0))
        struck = {t: round((arm(t) ^ m.clasp_short(light)).volume() + (arm(t) ^ box).volume(), 4) for t in np.linspace(0, m.PRESS * (1 + 0.15 / m.travel_of_button()), 6)}      # and 0.15 mm further
        assert max(struck.values()) < 1e-3, f'the pressed arm strikes metal before it frees the tongue: {struck}'
        assert m.spring_strain() <= SPRING_LIMIT, f'{100 * m.spring_strain():.3f} % strain'
        shut = strap ^ short.rotate([0, np.degrees(2.5 / m.JOINT), 0])
        assert shut.volume() > 0.05, 'the peg does not stop a tongue whose spring has let go'
        swing = {d: (hinged(m, strap, d) ^ (box + short)).volume() for d in range(15, 121, 5)}
        assert max(swing.values()) < 1e-3, f'the safety strikes as it opens: {swing}'


def free_arm(m, solid):
    """The part of the spring that moves: all of it above its lower arm, the bend and its root left out."""
    return solid.trim_by_plane((0, 1, 0), 0.0) ^ m.m3d.Manifold.cube([30, 20, 60], True).translate([-4.6 + 15, 0, 20])


SPRING_LIMIT = 0.0042                                       # 18k rose, cast and then age hardened


def spring_gap(m, short) -> float:
    """mm between the free arm and the rest of the short half, clasp's middle at angle 0. Cut through the bend it must be
    two bodies; the arm and the wall were one solid once, and the clasp could not open."""
    a = -6.5 / m.R0                                         # through both arms, before the bend
    knife = m.m3d.Manifold.cube([0.1, 1.9, 9], True).translate([0, 1.05, m.SPRING + 1]).rotate([0, np.degrees(a), 0])
    bodies = sorted((b for b in (short - knife).decompose() if b.volume() > 0.01), key=lambda b: b.volume())
    assert len(bodies) == 2, f'{len(bodies)} bodies: the free arm is one with the wall'
    return free_arm(m, bodies[0]).min_gap(bodies[1], 1.0)


def pin_room(m, metal) -> float:
    """mm round a straight stock wire pushed into the hinge from outside, the clasp open."""
    at, way = m.hinge_line()
    hi = m.pin_span()[0]
    wire = m.m3d.Manifold.cylinder(30, m.PIN_D / 2, m.PIN_D / 2, 96).rotate([0, 90, 0])
    turn = lambda solid: solid.rotate([0, np.degrees(m.HINGE_S / m.R0), 0]).translate(list(at))
    lo = m.AXIS[1] * np.tan((m.pin_span()[1] - m.HINGE_S) / m.R0)
    for out in np.arange(0, 7, 0.25):
        assert (turn(wire.translate([lo + out, 0, 0])) ^ metal).volume() < 1e-6, f'the wire strikes {out} mm before it is in'
    return turn(wire.translate([lo, 0, 0])).min_gap(metal, 1.0)


def test_the_spring_is_free_of_the_wall_except_at_its_root():
    m = module()
    for light in (False, True):
        gap = spring_gap(m, m.clasp_halves(light)[1])
        print(f'  {"light" if light else "standard"}: {gap:.3f} mm between the free arm and the short half')
        assert gap >= 0.2, 'under 0.2 mm the slit fills with metal'


def test_a_straight_pin_goes_into_the_hinge():
    m = module()
    box, _, strap, pin = m.clasp_halves()
    room = pin_room(m, box + strap)
    print(f'  a straight {m.PIN_D} mm wire goes in, {room:.3f} mm free all round')
    assert room > 0.01 and (pin ^ (box + strap)).volume() < 1e-6


def as_drawn(drawn, written):
    """A written casting, which lies in its casting position, turned back onto the drawing it came from."""
    import seats
    from bench import split
    want = seats.trimesh_to_manifold(drawn)
    for normal in (None, *np.vstack([np.eye(3), -np.eye(3)])):
        lies = split.casting_position(drawn, normal)
        if not np.allclose(lies.extents, written.extents, atol=0.03):
            continue
        a, b = lies.vertices - lies.vertices.mean(0), drawn.vertices - drawn.vertices.mean(0)
        u, _, vt = np.linalg.svd(b.T @ a)
        rot = u @ np.diag([1, 1, np.linalg.det(u @ vt)]) @ vt
        shift = drawn.vertices.mean(0) - rot @ (lies.vertices.mean(0) + written.bounds[0] - lies.bounds[0])
        solid = seats.trimesh_to_manifold(written).transform(np.column_stack([rot, shift]))
        if (solid ^ want).volume() > 0.995 * want.volume():
            return solid
    raise AssertionError(f'the written file {written.extents} is not the drawn casting {drawn.extents}')


def run_poses(m) -> list:
    """How each link of a cast run stands against its place in the shut line."""
    from joints.base import rotation_about
    about, pose, out = m.joints(), np.eye(4), [np.eye(4)]
    for k in range(m.RUN_OF - 1):
        pose = pose @ np.vstack([rotation_about(about[k][2], (0, 1, 0), m.CURL), [0, 0, 0, 1]])
        out.append(pose.copy())
    return out


def link_of(m, bodies, k: int, pose):
    """Link k of a run, back at the front of the line with its stone's girdle at z 0."""
    centre = (pose @ np.array([m.GIRDLE * np.sin(m.link_angle(k)), 0, m.GIRDLE * np.cos(m.link_angle(k)), 1]))[:3]
    near = min(bodies, key=lambda b: np.linalg.norm(np.reshape(b.bounding_box(), (2, 3)).mean(0) - centre))
    return near.transform(np.linalg.inv(pose)[:3]).rotate([0, -np.degrees(m.link_angle(k)), 0]).translate([0, 0, -m.GIRDLE])


def test_the_written_files_have_a_free_spring_and_a_straight_hinge():
    """The same two on the STL that goes out, both weights: the joined file and the castings. Nothing signed: skipped, and said."""
    import trimesh
    import seats
    m = module()
    signed = Path(__file__).resolve().parents[3] / 'data/proof/signed/glbr0031'
    back = -np.degrees(m.clasp_angle())
    for light, weight in ((False, 'standard'), (True, 'lightweight')):
        files = sorted((signed / weight).glob('*.stl'))
        if not files:
            print(f'  {weight}: NOT CHECKED, no written files in {signed / weight}')
            continue
        drawn = dict(zip(('clasp_box', 'clasp_tongue', 'safety'), m.clasp_halves(light)[:3]))
        joined = [f for f in files if 'JOINED' in f.name]
        assert len(joined) == 1, files
        shells = [s.rotate([0, back, 0]) for s in seats.trimesh_to_manifold(trimesh.load(joined[0])).decompose()]
        same = lambda s, d: np.allclose(s.bounding_box(), d.bounding_box(), atol=0.05)
        found = {n: [s for s in shells if same(s, d)] for n, d in drawn.items()}
        assert all(len(v) == 1 for v in found.values()), {n: len(v) for n, v in found.items()}
        gap = spring_gap(m, found['clasp_tongue'][0])
        room = pin_room(m, found['clasp_box'][0] + found['safety'][0])
        cast = {n: s for n, s, *_ in m.castings(m.bracelet(light, cast=True))}
        for name in ('clasp_tongue',):                      # its own file, laid at its own origin: moved back onto the drawing
            part = [f for f in files if 'PART' in f.name and name in f.name]
            assert len(part) == 1, (name, [f.name for f in files])
            gap_cast = spring_gap(m, as_drawn(cast[name], trimesh.load(part[0])).rotate([0, back, 0]))
        print(f'  {weight}, written: spring free by {gap:.3f} mm (its casting {gap_cast:.3f}), the 0.80 wire goes in with {room:.3f} mm round it')
        assert min(gap, gap_cast) >= 0.2 and room > 0.01


def hinged(m, strap, deg: float):
    from joints.base import rotation_about
    return strap.transform(rotation_about(*m.hinge_line(), deg))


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
    print(f'  the nib bites {high:.3f} mm as cast; polished to {m.BITE} mm the hook gives way at {100 * strain:.3f} % strain and {force:.1f} N; '
          f'the thumb travel of the spring {100 * m.spring_strain():.3f} %')
    assert low >= m.BITE + 0.1 - 0.01, 'polishing takes 0.1 mm: the bite left is too small'
    assert strain <= SPRING_LIMIT
    as_cast = strain * high / m.BITE * m.PLATE / m.PLATE_DONE
    print(f'  unpolished it gives way at {100 * as_cast:.3f} %')
    assert as_cast <= SPRING_LIMIT, 'as cast, before it is polished, the hook takes a set'
    worn = lambda d: (hinged(m, hook, d).translate([0, -(m.SNAP - m.BITE) - (m.PIN_HOLE - m.PIN_D), 0]) ^ box).volume()
    assert max(worn(d) for d in way) > 1e-3, 'polished and with the play of its pin, the catch lets go by itself'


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


def test_the_claws_as_cast_leave_enough_behind_the_bearing():
    """The setter cuts the stone's corner into the claw: half of it at most (PR-002). No slit under a claw's foot."""
    m = module()
    box, short = m.clasp_halves()[:2]
    gems = [m.stone_at(s, 0.0) for s in m.GEMS]
    gem = m.m3d.CrossSection.square([m.STONE + 0.04] * 2, True)
    for name, solid, stones in (('link', m.one_link(), [m.stone_at(0.0, 0.0)]), ('clasp box', box, gems[:2]), ('short half', short, gems[2:])):
        cast = m.opened(solid, stones)
        for stone in stones:
            turn = np.degrees(np.arctan2(stone.direction[0], stone.direction[2]))
            at = cast.rotate([0, -turn, 0]).translate([0, 0, -m.GIRDLE])
            pads = [c for c in at.slice(0.45).decompose() if c.area() > 0.3 and max(abs(c.bounds()[0]), abs(c.bounds()[2])) < 3.3]
            assert len(pads) == 4, f'{name}: {len(pads)} claws'
            whole = min(c.bounds()[3] - c.bounds()[1] for c in pads)
            left = min((c - gem).bounds()[3] - m.STONE / 2 - 0.02 if c.bounds()[3] > 0 else -(c - gem).bounds()[1] - m.STONE / 2 - 0.02 for c in pads)
            slit = max((at.slice(0.30) ^ m.m3d.CrossSection.square([6.5, 7.2], True) ^ at.slice(-0.40) - at.slice(z)).area() for z in (-0.3, -0.2, -0.1, 0.0, 0.1, 0.2))
            print(f'  {name}: claws {whole:.2f} mm thick as cast, {left:.2f} mm behind the bearing, slit {slit:.4f}')
            assert whole >= 0.8 and left >= 0.40 and left >= 0.49 * whole


def thinnest(m, section) -> float:
    """The widest circle that fits into it, mm."""
    lo, hi = 0.0, 1.6
    while hi - lo > 0.004:
        k = (lo + hi) / 2
        lo, hi = (k, hi) if section.offset(-k / 2, m.m3d.JoinType.Round).area() > 1e-6 else (lo, k)
    return lo


def shafts(m, flat) -> list:
    """The narrowest section of each upright claw round one stone, over its free height. flat: the girdle at z 0."""
    out = [9.0] * 4
    for z in np.arange(-0.45, 0.76, 0.05):
        for c in flat.slice(z).decompose():
            x0, y0, x1, y1 = c.bounds()
            if c.area() > 0.02 and x1 - x0 < 1.6 and min(abs(y0), abs(y1)) > 1.9 and max(abs(x0), abs(x1)) < 3.3:
                k = (x0 + x1 > 0) + 2 * (y0 + y1 > 0)
                out[k] = min(out[k], thinnest(m, c))
    assert max(out) < 9, f'a claw is not found: {out}'
    return out


def pinches(m, solid) -> int:
    import export
    return len(export.pinch_edges(m.seats.manifold_to_trimesh(solid)))


def test_no_cast_part_touches_itself_along_a_bare_edge():
    """On 31 December each link had 72 such edges where the claw's foot ended on the seat's own face: the exporter's repair
    of them took all 16 GB, 23 minutes into the sign-off."""
    m = module()
    gems = [m.stone_at(s, 0.0) for s in m.GEMS]
    for light in (False, True):
        box, short, strap, _ = m.clasp_halves(light)
        parts = {'link': m.opened(m.one_link(light), [m.stone_at(0.0, 0.0)]), 'clasp box': m.opened(box, gems[:2]),
                 'clasp tongue': m.opened(short, gems[2:]), 'safety': strap}
        found = {n: pinches(m, s) for n, s in parts.items()}
        print('  light' if light else '  standard', found)
        assert not any(found.values()), found
    cube = m.m3d.Manifold.cube([1, 1, 1])                        # planted: two cubes that share one edge
    assert pinches(m, m.m3d.Manifold.compose([cube, cube.translate([1, 1, 0])])) > 0


def test_one_claw_cut_down_to_its_old_thickness_is_found():
    """The planted fault: 0.41 mm, as the claws were at 535b58aa, and only over a tenth of a millimetre of their height."""
    m = module()
    good = m.opened(m.one_link(), [m.stone_at(0.0, 0.0)]).translate([0, 0, -m.GIRDLE])
    edge = good.slice(0.2).bounds()[3]
    bad = good - m.m3d.Manifold.cube([3, 3, 0.1]).translate([0.5, edge - 0.41 - 3, 0.162])       # off the heights that shafts reads: on one the slice is a crumb
    fine, cut = shafts(m, good), shafts(m, bad)
    print(f'  drawn {min(fine):.2f} mm; the planted claw {min(cut):.2f}')
    assert min(fine) >= 0.50 and abs(min(cut) - 0.41) < 0.03 and sum(v < 0.5 for v in cut) == 1


def test_the_claws_of_the_written_castings_are_half_a_millimetre_thick():
    """On the files the caster gets, every claw of a run and of both clasp halves, at every height."""
    import trimesh
    import seats
    m = module()
    signed = Path(__file__).resolve().parents[3] / 'data/proof/signed/glbr0031'
    for light, weight in ((False, 'standard'), (True, 'lightweight')):
        files = sorted((signed / weight).glob('*.stl'))
        if not files:
            print(f'  {weight}: NOT CHECKED, no written files in {signed / weight}')
            continue
        cast = {n: s for n, s, *_ in m.castings(m.bracelet(light, cast=True))}
        found = {}
        for name in ('links', 'clasp_box', 'clasp_tongue'):
            part = [f for f in files if 'PART' in f.name and name in f.name]
            assert len(part) == 1, (name, [f.name for f in files])
            solid = as_drawn(cast[name], trimesh.load(part[0]))
            if name == 'links':
                bodies = solid.decompose()
                assert len(bodies) == m.RUN_OF, len(bodies)
                values = [v for k, pose in enumerate(run_poses(m)) for v in shafts(m, link_of(m, bodies, k, pose))]
            else:
                here = m.GEMS[:2] if name == 'clasp_box' else m.GEMS[2:]
                values = [v for g in here for v in shafts(
                    m, solid.rotate([0, -np.degrees(m.clasp_angle() + g / m.R0), 0]).translate([0, 0, -m.GIRDLE]))]
            found[name] = values
        print(f'  {weight}, written, as cast:', {n: f'{len(v)} claws, narrowest {min(v):.2f} mm' for n, v in found.items()})
        assert min(min(v) for v in found.values()) >= 0.50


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


def test_the_castings_with_their_wires_are_the_whole_bracelet():
    """Each body of the bracelet is a casting, or a casting and the wire and weld it names; without the wire it is none."""
    from types import SimpleNamespace

    from bench import split
    m = module()
    for light in (False, True):
        made = m.bracelet(light, cast=True)
        files = m.castings(made)
        found = []
        assert not split._left_out(SimpleNamespace(metal=None, assembly=made, castings=files), found)
        assert len(found) == len(made.parts) == 31
        added = [dict(c[3]) for c in files if len(c) > 3]
        assert [sorted(a) for a in added] == [['its laser weld', 'joint bar wire']] * 2
        assert all(a['its laser weld'].volume < 0.05 < a['joint bar wire'].volume for a in added)
    bare = tuple(c[:3] for c in files)
    assert len(split._left_out(SimpleNamespace(metal=None, assembly=made, castings=bare))) == 3


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
