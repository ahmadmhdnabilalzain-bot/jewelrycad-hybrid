"""Planted faults of what opens and closes, each beside its healthy twin (bench.closures).
Run: PYTHONPATH=engine .venv/bin/python -P engine/bench/test_closures.py"""
from __future__ import annotations

import sys
from contextlib import contextmanager
import dataclasses
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np
import seats
import trimesh
from bench import checklist, closures as C, rods
from cad import bracelets as K
from cad.bracelets import model
from joints.base import Motion, rivet


def box(x, y, z) -> m3d.Manifold:
    return m3d.Manifold.cube([x[1] - x[0], y[1] - y[0], z[1] - z[0]]).translate([x[0], y[0], z[0]])


def rod_x(x0, x1, r) -> m3d.Manifold:
    return m3d.Manifold.cylinder(x1 - x0, r, r, 64).rotate([0, 90, 0]).translate([x0, 0, 0])


def run(parts, hardware=(), closures=(), pins=(), kind='bracelet', metal=None, findings=(), shape='tennis'):
    """A slip-on: nothing needs to open unless a body or a closure says so."""
    return both(parts, hardware, closures, pins, kind, metal, findings, shape)[0]


def both(parts, hardware=(), closures=(), pins=(), kind='bracelet', metal=None, findings=(), shape='tennis', karat='18k',
         colour='yellow', hinges=()):
    """(refusals, what the sheet says)."""
    asm = model.Piece(shape, list(parts), 60.0, 60.0, hardware=list(hardware), closures=list(closures), pins=list(pins),
                      hinges=list(hinges))
    order = checklist.Order(kind, karat, colour, bodies=len(parts), bangle=True)
    sent = seats.manifold_to_trimesh(metal if metal is not None else asm.metal())
    return C.check(sent, order, asm, [(n, seats.manifold_to_trimesh(s)) for n, s in findings])


def refused(bad, *words):
    assert bad, 'passed a planted fault'
    assert any(all(w in line for w in words) for line in bad), bad


# ---- a clasp pin through knuckles ---------------------------------------------------------------------------------
# two halves, each a knuckle on the X axis with a bore of 0.65

def knuckles():
    def one(x0, x1, side):
        arm = box((x0, x1), (side * 1.9 - .9, side * 1.9 + .9), (-.8, .8))
        return rod_x(x0, x1, 1.9) + arm - rod_x(-9, 9, .65)
    return [('left half', one(-3, -.2, -1)), ('right half', one(.2, 3, 1))]


def headed_pin(far=None) -> m3d.Manifold:
    pin = rod_x(-3.5, 3.5, .54) + rod_x(3.05, 3.6, .9)          # its own head at +X
    return pin if far is None else pin + far


SMALL_HEAD = rod_x(-3.5, -3.05, .9)                              # what peening the wire's end makes
BALL = m3d.Manifold.sphere(1.6, 64).translate([-4.8, 0, 0]) + rod_x(-4.8, -3.4, .54)
PIN = C.Pin('clasp pin', (1.0, 0, 0))
OPENS = C.Closure('clasp', ('clasp pin',), path=(Motion('slide', (1, 0, 0), 0, 8.0),), holds='pin')


def test_a_pin_measured_with_no_way_in_is_refused_declared_or_not():
    far_ball = m3d.Manifold.sphere(1.6, 64).translate([4.8, 0, 0]) + rod_x(3.4, 4.8, .54)
    refused(run(knuckles(), [('clasp pin', headed_pin(BALL + far_ball))]), 'clasp pin', 'cannot be put in')


def bayonet(keyway: bool):
    """A headed pin with a lug past the far end of its knuckle, turned a quarter off the keyway: locked as delivered."""
    knuckle = rod_x(0, 3, 1.9) - rod_x(-9, 9, .65)
    if keyway:
        knuckle -= box((-1, 4), (0, 1.25), (-.2, .2))
    pin = rod_x(-.6, 3.6, .54) + rod_x(-1.2, -.05, 1.4) + box((3.1, 3.5), (-.15, .15), (0, 1.15))
    return run([('knuckle', knuckle)], [('clasp pin', pin)])


def test_a_bayonet_pin_delivered_locked_has_a_way_in():
    assert not bayonet(True), bayonet(True)


def test_the_same_pin_with_no_keyway_has_none():
    refused(bayonet(False), 'clasp pin', 'cannot be put in')


def test_a_pin_known_by_two_names_is_one_body():
    bad = run(knuckles(), [('hinge_pin', headed_pin())], [], [], findings=[('hinge pin', headed_pin())])
    assert not bad, bad


def test_a_pin_with_a_head_and_a_ball_has_no_way_in():
    refused(run(knuckles(), [('clasp pin', headed_pin(BALL))], [OPENS], [PIN]), 'clasp pin', 'cannot be put in')


def test_the_twin_peened_at_the_far_end_passes():
    bad = run(knuckles(), [('hinge pin', headed_pin(SMALL_HEAD))], [], [C.Pin('hinge pin', (1.0, 0, 0), 'in')])
    assert not bad, bad


def test_a_ball_is_not_a_peened_head():
    refused(run(knuckles(), [('hinge pin', headed_pin(BALL))], [], [C.Pin('hinge pin', (1.0, 0, 0), 'in')]),
            'hinge pin', 'peen')


def test_pin_and_ball_one_solid_with_the_bangle():
    halves = knuckles()
    whole = halves[0][1] + halves[1][1] + rod_x(-4, 4, .66) + BALL
    refused(run([('bangle', whole)], [], [OPENS], [PIN]), 'clasp cannot be opened', 'one solid')


def test_a_loose_pin_that_nothing_names_is_still_looked_at():
    with refusing():
        refused(run(knuckles(), [('clasp pin', headed_pin(BALL))]), 'clasp pin', 'no answer')


def test_a_hinge_pin_in_a_blind_bore_has_no_way_in():
    a, b = knuckles()
    plugs = [('left half', a[1] + rod_x(-3.6, -3.0, 1.9)), ('right half', b[1] + rod_x(3.0, 3.6, 1.9))]
    refused(run(plugs, [('hinge pin', rod_x(-2.9, 2.9, .54))], [], [C.Pin('hinge pin', (1.0, 0, 0))]),
            'hinge pin', 'cannot be put in')


def test_a_hinge_pin_in_a_through_bore_passes():
    pin = rod_x(-3.05, 3.05, .54) + rod_x(3.05, 3.5, .9)
    bad = run(knuckles(), [('hinge pin', pin)], [], [C.Pin('hinge pin', (1.0, 0, 0))])
    assert not bad, bad


def lipped():
    """The knuckles with a lip beyond each end of the pin: the wire passes it, a head does not."""
    lip = rod_x(3.9, 4.3, 1.9) - rod_x(3.8, 4.4, .7)
    (l, left), (r, right) = knuckles()
    return [(l, left + lip.translate([-8.2, 0, 0]) + box((-4.3, -2.9), (-2.8, -1.7), (-.8, .8))),
            (r, right + lip + box((2.9, 4.3), (1.7, 2.8), (-.8, .8)))]


def test_a_wire_peened_at_both_ends_passes():
    bad = run(lipped(), [('hinge pin', rivet(3.0, 1.3, 1.08))])
    assert not bad, bad


def test_a_ball_beside_a_peened_head_is_still_refused():
    with refusing():
        refused(run(lipped(), [('hinge pin', headed_pin(BALL))]), 'hinge pin', 'cannot be put in')


def test_the_axis_of_a_short_riveted_pin_is_exact():
    import numpy as np
    for turn in ((0, 6.1, 0), (17, 6, 31), (80, 45, 10)):
        pin = rivet(0.9, 1.01, 0.8).rotate(list(turn))
        true = _turned((1, 0, 0), turn)
        off = np.degrees(np.arccos(min(1.0, abs(float(C._axis(pin) @ true)))))
        assert off < 0.2, f'{off:.2f} deg off at {turn}'


def _turned(v, turn):
    import numpy as np
    at = m3d.Manifold.cube([.01, .01, .01], True).translate(list(v)).rotate(list(turn))
    return np.reshape(at.bounding_box(), (2, 3)).mean(0)


def bowed(sag: float):
    """Knuckles and rivet bent together, as a part wrapped round a wrist is: the bore bows `sag` over 6 mm."""
    def bend(p):
        import numpy as np
        q = np.array(p)
        q[:, 1] += sag * (1 - (q[:, 0] / 3.0) ** 2)
        return q
    parts = [(n, m.refine_to_length(.3).warp_batch(bend)) for n, m in knuckles()]
    pin = rivet(3.0, 1.3, 1.08).refine_to_length(.3).warp_batch(bend)
    return run(parts, [('hinge pin', pin)])


def test_a_pin_drawn_bent_with_its_bore_is_refused():
    refused(bowed(.04), 'hinge pin', 'straight stock')
    refused(bowed(.15), 'hinge pin', 'straight stock')


def test_the_same_pin_drawn_straight_passes():
    assert not bowed(0.0), bowed(0.0)


def test_a_bore_bowed_more_than_its_play_takes_no_straight_wire():
    with refusing():
        refused(bowed(.6), 'hinge pin', 'cannot be put in')


def test_a_cast_pin_in_a_blind_bore_is_asked_too():
    with refusing():
        a, b = knuckles()
        plugs = [('left half', a[1] + rod_x(-3.6, -3.0, 1.9)), ('right half', b[1] + rod_x(3.0, 3.6, 1.9))]
        refused(run(plugs + [('pin rear', rod_x(-2.9, 2.9, .54))]), 'pin rear', 'cannot be put in')


def test_a_cast_pin_with_a_way_in_passes():
    pin = rod_x(-3.05, 3.05, .54) + rod_x(3.05, 3.5, .9)
    bad = run(knuckles() + [('pin rear', pin)])
    assert not bad, bad


# ---- a box clasp with a spring tongue ------------------------------------------------------------------------------
# the box opens to +X, a lip at its mouth. The tongue is a V: a base leaf from the end plate to the fold, the sprung
# leaf coming back with a barb behind the lip and a button that stands out through a slot in the side

END = 12.1                  # the sprung leaf's free end, x
Y1 = .93                    # its outer face


def box_half(covered=False):
    shell = box((0, 13), (-2, 2), (0, 2.6))
    inside = box((.6, 12.2), (-1.4, 1.4), (.5, 2.1)) + box((12.19, 13.1), (-1.4, .95), (.5, 2.1))
    slot = box((6.9, 13.1), (.9, 2.1), (1.0, 1.6))
    out = shell - inside - slot
    return out + box((5.5, 10), (2.5, 3.0), (0, 2.6)) + box((5.5, 6.5), (1.9, 2.6), (0, .9)) if covered else out


def tongue(press=0.0, barb=0.37, thick=0.35, length=10.0, fill=False):
    """Pressed: the sprung leaf bent towards -Y by `press` at its free end."""
    fold = END - length
    leaf = box((fold, END), (Y1 - thick, Y1), (.6, 2.0))
    if barb:
        leaf += box((11.0, END), (Y1 - .01, Y1 + barb), (.6, 2.0))
    leaf += box((7.0, 7.8), (Y1 - .01, 2.4), (1.1, 1.5))
    if press:
        def bend(P):
            import numpy as np
            P = np.array(P)
            s = np.clip((P[:, 0] - fold) / length, 0, None)
            P[:, 1] -= press * np.where(s <= 1, (3 * s ** 2 - s ** 3) / 2, 1.5 * s - .5)
            return P
        leaf = leaf.refine_to_length(.2).warp_batch(bend)
    base = box((fold, 13.4), (-1.25, -.85), (.6, 2.0)) + box((fold, fold + .5), (-1.25, Y1 - thick + .01), (.6, 2.0))
    if fill:
        base += box((fold, 11.0), (-1.0, Y1 - thick - .05), (.6, 2.0))
    return leaf + base + box((13.3, 14.6), (-2, 2), (0, 2.6))


HARDEN = ('solder', 'harden', 'polish')


def clasp(press, path=14.0, state='hardened', steps=HARDEN, **leaf):
    length, thick = leaf.get('length', 10.0), leaf.get('thick', .35)
    mid = Y1 - thick / 2
    return C.Closure('box clasp', ('tongue',), path=(Motion('slide', (1, 0, 0), 0, path),),
                     pressed=(('tongue', tongue(press, **leaf)),), holds='undercut',
                     spring=C.Spring('tongue', (END - length + .5, mid, 1.3), (END, mid, 1.3), (0, -1.0, 0), state, steps),
                     touch=((7.4, 2.42, 1.3), (0, 1.0, 0)))


def shift(x=0.0, y=0.0, z=0.0, scale=1.0, mirror=1.0):
    return ((scale * mirror, 0, 0, x), (0, scale, 0, y), (0, 0, scale, z), (0, 0, 0, 1))


def flat(pose=None, press=.42):
    """A line clasp as a flat strip has it: the tongue written 40 mm from its box, the shut shape given as a pose."""
    shut = clasp(press)
    away = lambda m: m.translate([40.0, 0, 0])
    shut = dataclasses.replace(shut, pressed=(('tongue', away(shut.pressed[0][1])),),
                               pose=() if pose is None else (('tongue', pose),))
    return run([('box', box_half()), ('tongue', away(tongue()))], [], [shut])


def test_a_clasp_written_flat_is_read_shut_by_its_pose():
    assert not flat(shift(-40)), flat(shift(-40))


def test_the_same_clasp_without_its_pose_is_not_shut():
    refused(flat(), 'box clasp', 'nothing keeps it shut')


def test_a_pose_may_move_and_turn_but_not_scale_or_mirror():
    refused(flat(shift(-40, scale=1.02)), 'box clasp', 'rigid')
    refused(flat(shift(-40, mirror=-1.0)), 'box clasp', 'rigid')


def test_a_pose_that_runs_into_metal_is_refused():
    refused(flat(shift(-40, y=.6)), 'box clasp', 'runs into', 'box')


def test_a_pose_of_a_body_that_is_not_there_is_refused():
    said = run([('box', box_half()), ('tongue', tongue())], [], [dataclasses.replace(clasp(.42), pose=(('lid', shift(1)),))])
    refused(said, 'box clasp', 'lid')


def test_a_tongue_with_no_undercut_is_not_held():
    refused(run([('box', box_half()), ('tongue', tongue(barb=0))], [], [clasp(.42, barb=0)]),
            'box clasp', 'keeps it shut')


def test_a_tongue_whose_spring_has_no_travel():
    refused(run([('box', box_half()), ('tongue', tongue(fill=True))], [], [clasp(.42, fill=True)]),
            'box clasp', 'spring')


@contextmanager
def refusing():
    before, C.REFUSE_UNDECLARED = C.REFUSE_UNDECLARED, True
    try:
        yield
    finally:
        C.REFUSE_UNDECLARED = before


def test_a_clasp_without_an_answer_is_refused():
    with refusing():
        refused(run([('box', box_half()), ('tongue', tongue())]), 'no answer')


def test_until_the_table_is_seen_an_undeclared_clasp_is_a_remark():
    bad, said = both([('box', box_half()), ('tongue', tongue())])
    assert not bad, bad
    asked = [line for line in said if 'no answer' in line]
    assert asked and all(word in asked[0] for word in ('model.Piece.closures', 'Closure(', 'path=', 'Spring(', 'state=', 'Pin(')), said


def test_the_box_clasp_that_works_passes():
    bad = run([('box', box_half()), ('tongue', tongue())], [], [clasp(.42)])
    assert not bad, bad


def test_a_button_the_finger_cannot_reach():
    refused(run([('box', box_half(covered=True)), ('tongue', tongue())], [], [clasp(.42)]), 'box clasp', 'finger')


def test_a_short_stiff_leaf_takes_a_set():
    leaf = dict(length=7.0, thick=.6)          # 0.9 % at the travel it needs
    refused(run([('box', box_half()), ('tongue', tongue(**leaf))], [], [clasp(.45, **leaf)]), 'box clasp', 'yield')


# ---- a lever back and the hoop it must not hit ----------------------------------------------------------------------

def lever_case(hoop_at):
    hoop = box((-1, 1), (hoop_at, hoop_at + 1), (-12, -2))
    body = hoop + box((.7, 1), (.8, hoop_at + 1), (-2.2, 1)) + box((-1, 1), (-1, 1), (-.4, 1))
    arm = box((-.4, .4), (-.5, .5), (-10, -1.0))
    closure = C.Closure('lever back', ('lever',), path=(Motion('rotate', (1, 0, 0), 0, 45.0, (0, 0, -1.0)),),
                        holds='bought')
    return run([('hoop', body)], [], [closure], [], 'earrings', findings=[('lever', arm)])


def test_a_lever_that_hits_the_hoop_does_not_open():
    refused(lever_case(3.0), 'lever back', 'in the way')


def test_a_lever_clear_of_the_hoop_opens():
    bad = lever_case(9.0)
    assert not bad, bad


# ---- a screw post and its back --------------------------------------------------------------------------------------

def screw(left: bool = False, play: float = .04, female_left: bool | None = None, back: str = 'nut'):
    male = rods.threaded_post(1.0, 0.0, 9.0, plain=1.0)
    hole = rods.threaded_post(1.0 + 2 * play, 0.0, 11.0, plain=1.0)
    for mesh, mirrored in ((male, left), (hole, left if female_left is None else female_left)):
        if mirrored:
            mesh.apply_scale([-1, 1, 1])
    male, hole = (seats.trimesh_to_manifold(m) for m in (male, hole))
    nut = m3d.Manifold.cylinder(3.0, 2.2, 2.2, 64).translate([0, 0, 4.0]) - hole
    plate = box((-3, 3), (-3, 3), (-1, .6)) - m3d.Manifold.cylinder(3, .52, .52, 48).translate([0, 0, -1.5])
    closure = C.Closure('screw back', (back,), holds='thread', thread=C.Thread('post', back, .25, (0, 0, 0), (0, 0, 1)))
    return run([('plate', plate)], [('post', male)], [closure], [C.Pin('post', (0, 0, -1.0))], 'earrings',
               findings=[(back, nut)])


def fine_thread(left: bool):
    """A rolled thread as fine as a stud's: pitch 0.206, 0.05 deep."""
    around, pitch, length = 72, .206, 9.0
    z = np.arange(0, length + 1e-9, pitch / 14)
    phi = np.arange(around) * 2 * np.pi / around
    a, f = np.meshgrid(z, phi, indexing='ij')
    r = .45 - .05 * (.5 + .5 * np.cos(2 * np.pi * a / pitch - (-1 if left else 1) * f))
    v = np.stack([r * np.cos(f), r * np.sin(f), a], -1).reshape(-1, 3)
    n, j = len(z), np.arange(around)
    q = (np.arange(n - 1)[:, None] * around + j).ravel()
    w = (np.arange(n - 1)[:, None] * around + (j + 1) % around).ravel()
    last = (n - 1) * around
    faces = np.vstack([np.c_[q, w, q + around], np.c_[w, w + around, q + around],
                       np.c_[np.full(around, len(v)), (j + 1) % around, j],
                       np.c_[np.full(around, len(v) + 1), last + j, last + (j + 1) % around]])
    return trimesh.Trimesh(np.vstack([v, [[0, 0, 0], [0, 0, z[-1]]]]), faces, process=False)


def test_the_hand_of_a_fine_thread_is_read_whatever_its_pitch():
    for left, hand in ((False, 'right'), (True, 'left')):
        mesh = fine_thread(left)
        trimesh.repair.fix_normals(mesh)
        post = seats.trimesh_to_manifold(mesh)
        got = C.hand_at_any_pitch(post, np.zeros(3), np.array([0, 0, 1.0]))
        assert got == hand, (got, hand)
    assert C.hand_at_any_pitch(m3d.Manifold.cylinder(9.0, .45, .45, 72), np.zeros(3), np.array([0, 0, 1.0])) is None


def capped_pin(left=False):
    """A long pin with a button, its last 2 mm turned down, threaded M1 and slotted: the kada's clasp pin (met446732)."""
    post = rods.threaded_post(1.0, 0.0, 2.3, depth=.10, plain=.5)
    if left:
        post.apply_scale([-1, 1, 1])
    screwed = seats.trimesh_to_manifold(post).rotate([180, 0, 0])            # turned end for end keeps its hand
    button = m3d.Manifold.sphere(.88, 96).translate([0, 0, 8.6])
    shaft = m3d.Manifold.cylinder(8.6, .6, .6, 48)
    return shaft + button + screwed - box((-2, 2), (-.1, .1), (-3, -1.1))


def test_a_short_thread_at_the_end_of_a_long_pin_is_read():
    origin, axis = np.array([0, 0, 0.0]), np.array([0, 0, -1.0])
    for left, hand in ((False, 'right'), (True, 'left')):
        got = C.thread_hand(capped_pin(left), origin, axis, .25)
        assert got == hand, (got, hand)
    plain = m3d.Manifold.cylinder(8.6, .6, .6, 48) + m3d.Manifold.sphere(.88, 96).translate([0, 0, 8.6])
    assert C.thread_hand(plain, origin, axis, .25) is None


def test_a_turned_down_slotted_tip_is_no_bend():
    bend, d = C._bend(capped_pin(), np.array([0, 0, 1.0]))
    assert bend < C.BENT, (bend, d)


def test_a_right_hand_screw_with_room_passes():
    bad = screw()
    assert not bad, bad


def test_a_left_hand_thread_is_refused():
    refused(screw(left=True), 'screw back', 'hand')


def test_a_nut_of_the_other_hand_does_not_go_on():
    refused(screw(female_left=True), 'screw back')


def flowered(threaded: bool = True):
    """A stud with a flower fixed on its end, screwed into a nut: the head is most of the body (rehearsal_r5)."""
    male = seats.trimesh_to_manifold(rods.threaded_post(1.0, 0.0, 4.0, plain=1.0))
    if not threaded:
        male = m3d.Manifold.cylinder(4.0, .45, .45, 48)                        # the teeth filed off
    hole = seats.trimesh_to_manifold(rods.threaded_post(1.08, 0.0, 6.0, plain=1.0))
    flower = m3d.Manifold.cylinder(.8, 3.0, 3.0, 96)
    for k in range(7):
        flower += m3d.Manifold.sphere(1.7, 64).scale([1, .7, .5]).translate([3.4, 0, .4]).rotate([0, 0, 360 * k / 7])
    male += flower.translate([0, 0, -.7])
    nut = m3d.Manifold.cylinder(2.0, 2.2, 2.2, 64).translate([0, 0, 1.6]) - hole
    closure = C.Closure('screw back', ('nut',), holds='thread', thread=C.Thread('post', 'nut', .25, (0, 0, 0), (0, 0, 1)))
    plate = box((7, 9), (-1, 1), (0, 1))                                  # the rest of the piece, out of the way
    return run([('plate', plate)], [('post', male)], [closure], [C.Pin('post', (0, 0, -1.0))], 'earrings',
               findings=[('nut', nut)])


def test_a_thread_behind_a_big_flower_head_is_read_in_the_hole_it_screws_into():
    bad = flowered()
    assert not [line for line in bad if 'thread' in line], bad


def test_the_same_flower_pin_with_its_thread_filed_off_is_refused():
    refused(flowered(False), 'screw back', 'no thread')


def test_a_screwed_ball_of_the_pin_goes_on_by_its_thread():
    bad = screw(back='ball of the clasp pin')
    assert not bad, bad                  # named for the pin it screws on, it is still no pin to slide in


def test_a_thread_with_too_little_play_says_how_much():
    refused(screw(play=.008), 'screw back', 'mm of play')


def test_a_thread_with_no_clearance_is_refused():
    refused(screw(play=0.0), 'screw back', 'clearance')


def test_a_bought_nut_reads_the_hand_off_the_post():
    def one(left):
        male = rods.threaded_post(1.0, 0.0, 9.0, plain=1.0)
        if left:
            male.apply_scale([-1, 1, 1])
        closure = C.Closure('screw back', ('post',), holds='thread',
                            thread=C.Thread('post', None, .25, (0, 0, 0), (0, 0, 1)))
        plate = box((-3, 3), (-3, 3), (-1, .6)) - m3d.Manifold.cylinder(3, .52, .52, 48).translate([0, 0, -1.5])
        return run([('plate', plate)], [('post', seats.trimesh_to_manifold(male))], [closure],
                   [C.Pin('post', (0, 0, -1.0))], 'earrings')
    assert not one(False), one(False)
    refused(one(True), 'screw back', 'left')


def test_two_mm_of_thread_on_a_long_pin_are_read_where_the_ball_sits():
    """The kada met446732: a plain shaft 10 mm long and 2 thick outweighed its M1 end, and the pin read as unthreaded."""
    def one(left):
        end, hole = rods.threaded_post(1.0, .3, -2.0, plain=.5), rods.threaded_post(1.08, .3, -2.1, plain=.5)
        for mesh in (end, hole) if left else ():
            mesh.apply_scale([-1, 1, 1])
        pin = seats.trimesh_to_manifold(end) + m3d.Manifold.cylinder(10, 1, 1, 64)
        ball = box((-1.6, 1.6), (-1.6, 1.6), (-3, -.02)) - seats.trimesh_to_manifold(hole)
        closure = C.Closure('clasp', ('ball',), holds='thread', thread=C.Thread('clasp pin', 'ball', .25, (0, 0, 0), (0, 0, -1)))
        tube = box((-3, 3), (-3, 3), (1, 9)) - m3d.Manifold.cylinder(12, 1.1, 1.1, 64)
        return run([('tube', tube)], [('clasp pin', pin)], [closure], [C.Pin('clasp pin', (0, 0, 1.0))], findings=[('ball', ball)])
    assert not one(False), one(False)
    refused(one(True), 'clasp', 'left')


def test_a_cast_bayonet_pin_is_no_closed_loop():
    """The armlet met451447: its pins, castings linked to both halves, go in turned as their closures say."""
    def one(keyway):
        knuckle = rod_x(0, 3, 1.9) - rod_x(-9, 9, .65)
        if keyway:
            knuckle -= box((-1, 4), (0, 1.25), (-.2, .2))
        pin = rod_x(-.6, 3.6, .54) + rod_x(-1.2, -.05, 1.4) + box((3.1, 3.5), (-.15, .15), (0, 1.15))
        parts = [('knuckle', knuckle), ('clasp_pin', pin)]
        turn = Motion('rotate', (-1.0, 0, 0), 0.0, 90.0)
        lock = C.Closure('clasp', ('clasp_pin',), (turn, Motion('slide', (-1.0, 0, 0), 0.0, 6.0)), holds='undercut')
        assembly = model.Piece('bangle_hinged', parts, (60, 50), 60, links=[('knuckle', 'clasp_pin')], closures=[lock])
        castings = [(n, seats.manifold_to_trimesh(m)) for n, m in parts]
        metal = seats.manifold_to_trimesh(knuckle + pin)
        return C.check(metal, checklist.Order('bracelet', bangle=True), assembly, (), castings)[0]
    assert not one(True), one(True)
    refused(one(False), 'cannot be opened')


# ---- two loops threaded through each other ---------------------------------------------------------------------------

def loops(together: bool, opens: bool = False):
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(.4, 32).translate([2.0, 0]), 64)
    a, b = ring, ring.rotate([90, 0, 0]).translate([2.0, 0, 0])
    cut = a - box((1, 3), (-.7, .7), (-1, 1))             # its snap pressed: a gap the other loop passes
    hinge = model.Hinge(Motion('rotate', (0, 0, 1), 0, 1.0), ('loop one',), pressed=(('loop one', cut),))
    asm = model.Piece('tennis', [('loop one', a), ('loop two', b)], 60.0, 60.0, links=[('loop one', 'loop two')],
                      hinges=[hinge] if opens else [])
    mesh = seats.manifold_to_trimesh
    files = [('both', mesh(asm.metal()))] if together else [('one', mesh(a)), ('two', mesh(b))]
    order = checklist.Order('bracelet', '18k', bodies=2, bangle=True)
    return C.check(mesh(asm.metal()), order, asm, [], files)[0]


def test_threaded_loops_cast_apart_cannot_be_put_together():
    refused(loops(False), 'loop one', 'put together')


def test_halves_a_pressed_snap_lets_apart_are_not_threaded():
    assert not [line for line in loops(False, True) if 'put together' in line], loops(False, True)


def test_a_ball_caught_in_a_socket_is_not_two_loops_but_is_asked_about():
    socket = (box((-5, 5), (-5, 5), (-3, 3)) - box((-3, 3), (-3, 3), (-2, 2))
              - m3d.Manifold.cylinder(3.0, 1.0, 1.0, 48).translate([0, 0, 1.5]))
    ball = m3d.Manifold.sphere(1.6, 48) + m3d.Manifold.cylinder(5.0, .7, .7, 48)
    parts = [('socket', socket), ('ball', ball)]
    asm = model.Piece('tennis', parts, 60.0, 60.0, links=[('socket', 'ball')])
    mesh = seats.manifold_to_trimesh
    order = checklist.Order('bracelet', '18k', bodies=2, bangle=True)
    bad, said = C.check(mesh(asm.metal()), order, asm, [], [(n, mesh(m)) for n, m in parts])
    assert not bad, bad
    assert any('socket and ball' in line and 'how they go together' in line and 'pressed' in line for line in said), said
    with refusing():
        refused(C.check(mesh(asm.metal()), order, asm, [], [(n, mesh(m)) for n, m in parts])[0], 'how they go together')


def bangle(ring: bool):
    """The engine's default hinged bangle, its halves cast apart; `ring`: one more loop, round the bottom half's tube."""
    built = K.build(K.Design('bangle_hinged', K.Order()))
    parts = list(built.parts)
    if ring:
        torus = m3d.Manifold.revolve(m3d.CrossSection.circle(.4, 32).translate([4.8, 0]), 96)
        parts.append(('ring', torus.rotate([0, 90, 0]).translate([0, 0, -26.9])))
        built = dataclasses.replace(built, parts=parts, links=[*built.links, ('bangle_bottom', 'ring')])
    bad, asked = C._loop_failures(built, tuple((n, seats.manifold_to_trimesh(m)) for n, m in parts))
    assert not asked, asked
    return bad


def test_the_halves_of_a_shut_bangle_are_held_by_their_catch_not_threaded():
    assert bangle(False) == [], bangle(False)


def test_a_ring_really_threaded_on_the_same_bangle_cannot_be_put_together():
    said = bangle(True)
    refused(said, 'bangle_bottom and ring', 'put together')
    assert len(said) == 1, said


def hooked(opens: bool):
    """A hook round one bar of a narrow frame, its throat turned outwards-in while shut: held. Turned a quarter on the bar
    (its declared path) it lifts off, past a lip it must first step 0.1 aside for (glbr0031's safety strap on its box)."""
    frame = box((-1, 4), (-4, 4), (-.5, .5)) - box((0, 3), (-3, 3), (-1, 1))        # bars: x -1..0 and x 3..4
    bar = box((-1, 0), (-3, 3), (-.5, .5))
    throat = box((-1.02, .2), (-9, 9), (-.52, 9))                                  # open along +Z once turned
    lip = box((-1.02, -.95), (-9, 9), (1.0, 1.2))
    turned = box((-1.6, .8), (-2, 2), (-1.1, 1.2)) - throat + lip
    shut = turned.translate([.5, 0, 0]).rotate([0, -90, 0]).translate([-.5, 0, 0])      # about the bar's axis, along Y
    assert C._meet(frame, shut) < C.TOUCH_MM3, C._meet(frame, shut)
    latch = C.Closure('safety', ('hook',), path=(Motion('rotate', (0, 1, 0), 0, 90.0, (-.5, 0, 0)),), holds='friction')
    parts = [('frame', frame), ('hook', shut)]
    asm = model.Piece('tennis', parts, 60.0, 60.0, links=[('frame', 'hook')], closures=[latch] if opens else [])
    mesh = seats.manifold_to_trimesh
    return C._loop_failures(asm, tuple((n, mesh(m)) for n, m in parts))


def test_a_hook_that_lifts_off_once_turned_open_is_not_threaded():
    assert hooked(True) == ([], []), hooked(True)


def test_the_same_hook_with_no_way_to_turn_it_cannot_be_put_together():
    said = hooked(False)[0]
    refused(said, 'frame and hook', 'put together')
    refused(said, 'frame and hook', 'Closure.pressed')


def test_threaded_loops_cast_together_pass():
    assert not loops(True), loops(True)


# ---- an ear post and the back that goes on it -------------------------------------------------------------------------

def stud(wall_top: float):
    """A post sunk 1.5 into a plate (face z = 0), a rim 1.5 off its axis standing wall_top over the face."""
    plate = box((-6, 6), (-6, 6), (-2, 0)) + box((1.5, 2.2), (-6, 6), (-.1, wall_top))
    post = m3d.Manifold.cylinder(11.0, .45, .45, 48).translate([0, 0, -1.5])
    order = checklist.Order('earrings', '18k')
    return C.check(seats.manifold_to_trimesh(plate), order, None, [('ear post', seats.manifold_to_trimesh(post))])


def test_the_lobe_is_counted_from_where_the_post_leaves_the_metal():
    bad, said = stud(1.5)                     # the back sits 2 past the face, over the low rim
    assert not bad and not any('lobe' in line for line in said), (bad, said)


def test_a_wall_beside_a_post_says_how_thick_the_lobe_has_to_be():
    bad, said = stud(3.0)                     # no source for a lobe's thickness: the room measured, not a refusal
    assert not bad, bad
    assert any('the back goes on when the lobe is over 3.0 mm' in line for line in said), said


def test_a_wall_as_long_as_the_post_stops_its_back():
    refused(stud(12.0)[0], 'ear post', 'back cannot be put on')


def test_a_hoop_post_that_ends_in_a_catch_is_a_closure_not_a_stud():
    with refusing():
        frame = box((-6, -5), (-2, 2), (-2, 2)) + box((5, 6), (-2, 2), (-2, 2)) + box((-6, 6), (-2, 2), (-6, -5)) \
            + box((-6, -5), (-2, 2), (-6, -1)) + box((5, 6), (-2, 2), (-6, -1))
        post = rod_x(-5.3, 5.3, .45)
        bad = C.check(seats.manifold_to_trimesh(frame), checklist.Order('earrings', '18k'), None,
                      [('post l', seats.manifold_to_trimesh(post))])[0]
        refused(bad, 'post l', 'no answer to what keeps it shut')
        assert not any('its back' in line for line in bad), bad


# ---- the state the spring is delivered in --------------------------------------------------------------------------
# the same leaf: 0.25 % of strain. As cast it yields at 0.11 %, cold worked at 0.35 %, cast and hardened at 0.42 %

def working(karat='18k', colour='yellow', press=.42, cast=True, **how):
    parts = [('box', box_half())] + ([('tongue', tongue())] if cast else [])
    hardware = [] if cast else [('tongue', tongue())]
    return both(parts, hardware, [clasp(press, **how)], karat=karat, colour=colour)


def test_the_leaf_that_passes_hardened_fails_as_cast():
    assert not working()[0], working()[0]
    refused(working(state='cast', steps=())[0], 'box clasp', 'yield', 'cast')


def test_a_spring_that_says_nothing_of_its_state_is_as_cast():
    refused(working(state='', steps=())[0], 'box clasp', 'yield', 'cast')


def test_hardened_and_soldered_afterwards_is_soft_again():
    refused(working(steps=('harden', 'solder', 'polish'))[0], 'box clasp', 'after')


def test_hardened_with_no_hardening_step_is_refused():
    refused(working(steps=('solder', 'polish'))[0], 'box clasp', 'harden')


def test_only_an_alloy_that_hardens_is_hardened():
    refused(working(karat='22k')[0], 'box clasp', 'age harden')
    refused(working(colour='white')[0], 'box clasp', 'age harden')


def test_a_casting_is_not_cold_worked():
    refused(working(state='cold worked')[0], 'box clasp', 'casting')
    assert not working(state='cold worked', cast=False)[0], working(state='cold worked', cast=False)[0]


def test_a_laser_weld_after_hardening_is_allowed():
    bad, _ = working(steps=('solder', 'harden', 'laser', 'polish'))
    assert not bad, bad


def test_over_a_quarter_per_cent_is_said_as_wear_and_passes():
    bad, said = working(press=.52)                       # about 0.31 %
    assert not bad, bad
    assert any('wear' in line for line in said), said


def test_the_sheet_says_the_state_and_the_workshop_step():
    asm = model.Piece('tennis', [], 60.0, 60.0, closures=[clasp(.42)])
    lines = C.sheet(checklist.Order('bracelet', '18k'), asm)
    assert any('hardened' in line and 'after the last soldering' in line and 'laser' in line for line in lines), lines


def test_the_sheet_says_to_try_a_bought_tie_clip():
    lines = C.sheet(checklist.Order('tie_bar', '18k'), None)
    assert any('fit not measured: try it before setting stones' in line for line in lines), lines


def stopped(stop: bool):
    """A lug on the leaf, and a tab of the box just under it: the pressed lug lands on the tab, the unpressed one not."""
    lug = box((9.0, 9.4), (.5, .9), (1.95, 2.08))
    tab = box((8.95, 9.05), (.3, .45), (1.9, 2.3))
    shut = clasp(.42)
    shut = dataclasses.replace(shut, pressed=(('tongue', tongue(.42) + lug.translate([0, -.24, 0])),))
    return run([('box', box_half() + tab if stop else box_half()), ('tongue', tongue() + lug)], [], [shut])


def test_a_press_that_lands_on_something_before_the_catch_is_free():
    refused(stopped(True), 'box clasp', 'pressed', 'runs into')
    assert not stopped(False), stopped(False)


# ---- a leaf has to be free of its own casting (lead, on glbr0031) -----------------------------------------------------

def joined(gap: float):
    """A post from the tongue's base up to the middle of the leaf, `gap` short of it; 0: solid with it."""
    under = Y1 - .35
    return tongue(.42 if False else 0.0) + box((9.8, 10.4), (-1.0, under - gap if gap else under + .02), (.6, .95))


def freed(gap: float):
    shut = clasp(.42)
    shut = dataclasses.replace(shut, pressed=(('tongue', tongue(.42) + (joined(gap) - tongue())),))
    return run([('box', box_half()), ('tongue', joined(gap))], [], [shut])


def test_a_leaf_solid_with_its_casting_along_its_length_is_no_spring():
    refused(freed(0.0), 'box clasp', 'does not come free')


def test_a_slit_narrower_than_casting_keeps_open_counts_as_closed():
    refused(freed(.1), 'box clasp', 'does not come free')


def test_what_keeps_the_leaf_is_said_joined_or_how_narrow_the_slit():
    assert any('still joined' in line for line in freed(0.0)), freed(0.0)
    assert any('slit of 0.10 mm' in line for line in freed(.1)), freed(.1)


def test_a_slit_wide_enough_to_cast_is_open():
    assert not [line for line in freed(.5) if 'come free' in line], freed(.5)


def sized(gap: float, root=True):
    """The same, the leaf declared by its size, as a U or a hook is."""
    shut = clasp(.42)
    leaf = dataclasses.replace(shut.spring, size=(9.5, .35), **({} if root else {'root': (), 'tip': ()}))
    shut = dataclasses.replace(shut, spring=leaf, pressed=(('tongue', tongue(.42) + (joined(gap) - tongue())),))
    return both([('box', box_half()), ('tongue', joined(gap))], [], [shut])


def test_a_leaf_declared_by_its_size_has_to_come_free_too():
    refused(sized(0.0)[0], 'box clasp', 'does not come free')
    assert not [line for line in sized(.5)[0] if 'come free' in line], sized(.5)[0]


def test_a_leaf_with_no_root_declared_is_asked_for_it():
    said = sized(.5, root=False)[1]
    assert any('freedom' in line and 'root' in line for line in said), said


def u_spring(neck: bool):
    """A U: the lower arm fixed in the end wall, a bend at the far end, the upper arm free beside the wall (or not)."""
    wall = box((0, 1.5), (-2.5, 2.0), (0, 1))
    u = box((1.4, 8), (-2, -1), (0, 1)) + box((7, 8), (-2, 1.2), (0, 1)) + box((2.2, 8), (.2, 1.2), (0, 1))
    body = wall + u + (box((1.4, 2.3), (.3, 1.1), (0, 1)) if neck else m3d.Manifold())
    spring = C.Spring('spring', (1.8, -1.5, .5), (2.6, .7, .5), (0, -1.0, 0), size=(9.0, 1.0))
    return C._free_failure(spring, body, .4)


def test_a_u_spring_whose_free_arm_is_solid_with_the_wall_is_no_spring():
    assert 'does not come free' in u_spring(True), u_spring(True)


def test_a_free_u_spring_comes_off_at_its_root():
    assert u_spring(False) == '', u_spring(False)


# ---- a line bracelet shut into a ring, pins put in open or into cement (lead, from piece-4's pieces) ------------------

SAFETY = C.Closure('safety', ('safety',), path=(Motion('slide', (0, 0, 1), 0, 4.0),), holds='friction')


def line(closures, extra=(), links=()):
    safety = box((2, 4), (-4, -2.1), (.5, 2.0))                 # each body clear of the next in the file
    parts = [('clasp_box', box_half()), ('clasp_tongue', tongue()), ('safety', safety), *extra]
    asm = model.Piece('tennis', parts, 60.0, 60.0, closures=list(closures), links=list(links))
    order = checklist.Order('bracelet', '18k', bodies=len(parts), bangle=True)
    return C.check(seats.manifold_to_trimesh(asm.metal()), order, asm)


def test_a_declared_safety_does_not_answer_for_the_clasp():
    said = line([SAFETY])[1]
    assert any(line_.startswith('clasp: no answer') for line_ in said), said
    with refusing():
        refused(line([SAFETY])[0], 'clasp: no answer')


BESIDE = (('link_13', box((14.7, 16), (.2, 1.0), (.6, 1.6))), ('link_14', box((17.0, 18), (.2, 1.0), (.6, 1.6))))
RING = (('link_13', 'link_14'),)


def ringed(free=()):
    """The tongue draws out only while the two links beside it bend: link_13 goes with it, into link_14 if rigid."""
    shut = clasp(.42)
    shut = dataclasses.replace(shut, moves=('clasp_tongue', 'link_13'),
                               path=(Motion('slide', (1, 0, 0), 0, 14.0),), free=free,
                               pressed=(('clasp_tongue', shut.pressed[0][1]),),
                               spring=dataclasses.replace(shut.spring, body='clasp_tongue'))
    return line([shut], BESIDE, RING)[0]


def test_one_stiff_group_cannot_open_a_shut_ring():
    refused(ringed(), 'clasp', 'cannot be opened')


def test_the_pair_of_links_left_free_lets_it_open():
    assert not ringed(RING), ringed(RING)


def test_only_a_linked_pair_of_links_can_be_left_free():
    refused(ringed((('clasp_box', 'clasp_tongue'),)), 'clasp', 'left free')
    refused(ringed((('link_13', 'safety'),)), 'clasp', 'left free')


def flapped(pin: C.Pin, flap_moves=True):
    """A pin in a through bore, a flap of the clasp across its way out until the clasp is opened."""
    flap = box((3.9, 4.5), (-1, 1), (-1, 1))
    wall = box((-4.5, -3.9), (-1, 1), (-1, 1))
    shut = C.Closure('clasp', ('flap',), path=(Motion('slide', (0, 0, 1), 0, 9.0),), holds='friction')
    moves = [('flap', flap + box((2.9, 3.95), (1.85, 2.3), (-.5, .5)))]
    parts = [*knuckles(), *(moves if flap_moves else []), ('wall', wall + box((-4.5, -2.9), (-2.3, -1.85), (-.5, .5)))]
    if not flap_moves:
        parts.append(('flap', flap))
    return run(parts, [('hinge pin', rod_x(-3.5, 3.5, .54))], [shut], [pin])


def test_a_pin_that_goes_in_with_the_clasp_open_passes_when_said():
    bad = flapped(C.Pin('hinge pin', (1.0, 0, 0), with_open='clasp'))
    assert not [line_ for line_ in bad if 'hinge pin' in line_], bad


def test_the_same_pin_without_saying_so_is_stopped():
    refused(flapped(C.Pin('hinge pin', (1.0, 0, 0))), 'hinge pin', 'cannot be put in')


def test_a_pin_walled_in_even_with_the_clasp_open_is_refused():
    refused(flapped(C.Pin('hinge pin', (-1.0, 0, 0), with_open='clasp')), 'hinge pin', 'cannot be put in')
    refused(flapped(C.Pin('hinge pin', (1.0, 0, 0), with_open='lever')), 'hinge pin', 'no closure')


def pearl_pin(cement='pearl', name='eye pin', barb=False, carried=False):
    """A pin with an eye hooked through a ring, its other end cemented into a blind hole in a pearl."""
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(.25, 24).translate([1.0, 0]), 48)
    eye = m3d.Manifold.revolve(m3d.CrossSection.circle(.25, 24).translate([1.0, 0]), 48).rotate([90, 0, 0])
    stem = m3d.Manifold.cylinder(4.0, .4, .4, 32).translate([0, 0, -4.9])
    pin = eye + stem + (m3d.Manifold.sphere(.7, 32).translate([0, 0, -4.4]) if barb else m3d.Manifold())
    pearl = m3d.Manifold.sphere(2.6, 48).translate([0, 0, -4.6]) - m3d.Manifold.cylinder(3.0, .45, .45, 32).translate([0, 0, -4.95])
    if barb:
        pearl -= m3d.Manifold.sphere(.75, 32).translate([0, 0, -4.4])
    hung = ring.translate([1.0, 0, 0])
    closures = [C.Closure('clasp', ('pearl',), path=(Motion('slide', (0, 0, 1), 0, 1.0),), holds='pin',
                          pin=(name, (0, 0, 1.0)))] if carried else []
    said = C.Pin(name, (0, 0, 1.0), cement=cement)
    return run([('hung', hung)], [(name, pin), ('pearl', pearl)], closures, [said], 'pendant')


def test_a_pin_cemented_into_a_pearl_is_put_in_there_and_hooked_after():
    bad = pearl_pin()
    assert not [line_ for line_ in bad if 'eye pin' in line_], bad


def test_cement_does_not_excuse_a_pin_walled_in_or_a_cast_part():
    refused(pearl_pin(barb=True), 'eye pin', 'cannot be put in')
    refused(pearl_pin(cement='hung'), 'eye pin', 'bought')
    refused(pearl_pin(cement=''), 'eye pin', 'cannot be put in')
    refused(pearl_pin(carried=True), 'eye pin', 'carries a clasp')


# ---- a nib that snaps behind a window (the checks session's cases) ---------------------------------------------------

def socket():
    return box((0, 10), (-3, 3), (-2, 2)) - box((-.5, 8.5), (-2, 2), (-1, 1)) - box((4, 6), (-1, 1), (.5, 2.5))


def nibbed(nib):
    bar = box((-2, 6), (-1.9, 1.9), (-.9, -.1))
    return bar + box((4.2, 5.8), (-.8, .8), (-.15, 1.0 + nib)) if nib else bar


def snap(nib=.3, size=(8.0, .4), filed=0.0):
    return C.Closure('clasp', ('tongue',), path=(Motion('slide', (-1, 0, 0), 0, 9.0),), holds='undercut',
                     catch=((4.0, -1.0, -.15), (6.0, 1.0, 2.0)), filed=filed,
                     spring=C.Spring('tongue', bend=(0, 0, -1.0), size=size, state='hardened', steps=HARDEN))


def snapped(nib, **kw):
    return both([('socket', socket()), ('tongue', nibbed(nib))], [], [snap(nib, **kw)])


def test_a_nib_behind_a_window_passes():
    assert not snapped(.3)[0], snapped(.3)[0]


def test_a_nib_that_polishing_takes_is_refused():
    refused(snapped(.08)[0], 'clasp', 'polishing')


def test_a_nib_filed_at_the_bench_is_judged_as_filed():
    assert not snapped(.3, filed=.12)[0], snapped(.3, filed=.12)[0]
    refused(snapped(.3, filed=.25)[0], 'clasp', 'polishing')


def test_no_nib_holds_nothing():
    refused(snapped(0)[0], 'clasp', 'keeps it shut')


def test_a_catch_far_from_its_hinge_is_not_stepped_over():
    """A locket's lid: 20 mm out, one coarse step of a turn is 1 mm, and the whole catch is passed within it."""
    nib = box((19.8, 20.2), (-1, 1), (-.2, .2))
    bump = box((20.0, 20.4), (-1, 1), (.3, .7))               # met only between 0.3 and 2.6 degrees of the swing
    swing = (Motion('rotate', (0, -1, 0), 0.0, 90.0),)
    assert C._first_hit(nib, swing, bump) is not None
    assert C._bite(nib, swing, bump, np.array([0, 0, 1.0])) > .1


def test_a_short_spring_cannot_give_the_nib():
    refused(snapped(.3, size=(2.0, .4))[0], 'clasp', 'yield')
    refused(snapped(.3, size=(2.0, .4))[0], 'clasp', 'by the sizes declared, not measured')


# ---- a pin drawn out to open ---------------------------------------------------------------------------------------

def pinned(pin, way=(1.0, 0, 0), holds_it=True):
    halves = knuckles()
    if not holds_it:                                  # the right half no longer goes round the pin
        halves[1] = ('right half', box((5, 7), (1, 3), (-.8, .8)))
    shut = C.Closure('clasp', ('right half',), path=(Motion('slide', (0, 0, 1), 0, 9.0),), pin=('clasp pin', way))
    return run(halves, [('clasp pin', pin)], [shut])


def test_a_pin_that_holds_and_draws_out_passes():
    bad = pinned(rod_x(-3.05, 3.05, .54) + rod_x(3.05, 3.5, .9))
    assert not bad, bad


def test_a_pin_with_a_ball_each_end_is_not_drawn_out():
    refused(pinned(headed_pin(BALL)), 'clasp pin', 'drawn out')


def test_a_pin_that_holds_nothing():
    refused(pinned(rod_x(-3.05, 3.05, .54), holds_it=False), 'clasp pin', 'holds nothing')


# ---- what a hinge says is taken out ----------------------------------------------------------------------------------

def hinged(parts, hardware, removed):
    swing = model.Hinge(Motion('rotate', (1, 0, 0), 0, 30.0), ('right half',), removed=removed)
    return both(parts, hardware, hinges=[swing])[0]


def test_a_name_in_removed_that_is_no_body_is_a_lie():
    halves = knuckles()
    refused(hinged(halves, [], ('clasp pin',)), 'clasp pin', 'not a body')


def test_a_removed_pin_with_a_ball_each_end_cannot_be_taken_out():
    refused(hinged(knuckles(), [('clasp pin', headed_pin(BALL))], ('clasp pin',)), 'clasp pin', 'cannot be taken out')


def test_what_comes_out_after_another_has_left_is_not_stuck():
    """A wedge in front of the pin: taken out first, the pin then draws out."""
    cup = box((-2, 8), (-2, 2), (-2, 2)) - box((0, 9), (-.5, .5), (-.5, .5)) - box((5, 6), (-.5, .5), (0, 3))
    pin, wedge = box((.1, 4.9), (-.45, .45), (-.45, .45)), box((5.05, 5.95), (-.45, .45), (-.45, 1.9))
    hinge = model.Hinge(Motion('rotate', (0, 0, 1), 0, 30.0), ('cup',), removed=('a pin', 'wedge'))
    bad = both([('cup', cup)], [('a pin', pin), ('wedge', wedge)], hinges=[hinge])[0]
    assert not [line for line in bad if 'taken out' in line], bad


def test_a_removed_pin_that_comes_out_passes():
    bad = hinged(knuckles(), [('clasp pin', rod_x(-3.05, 3.05, .54) + rod_x(3.05, 3.5, .9))], ('clasp pin',))
    assert not bad, bad


# ---- real pieces, their meshes frozen (engine/testdata): a builder's later change does not move these -----------------

def frozen(file, *names):
    held = np.load(Path(__file__).resolve().parents[1] / 'testdata' / file)
    return {n: seats.trimesh_to_manifold(trimesh.Trimesh(held[f'{n}.v'].astype(float), held[f'{n}.f'])) for n in names}, held


def glbr0031_safety(which):
    bodies, held = frozen(f'glbr0031_{which}.npz', 'box', 'short', 'safety')
    y, r, filed, length, thick = map(float, held['facts'])
    lo, hi = np.reshape(bodies['safety'].bounding_box(), (2, 3))
    shut = C.Closure('safety', ('safety',), path=(Motion('rotate', (1, 0, 0), 0.0, 15.0, (0.0, y, r)),), holds='undercut',
                     catch=(tuple(lo - .1), (hi[0] + .1, 0.0, hi[2] + .1)), filed=filed,
                     spring=C.Spring('safety', bend=(0, -1.0, 0), size=(length, thick), state='hardened', steps=HARDEN))
    return both([(n, bodies[n]) for n in ('box', 'short', 'safety')], closures=[shut])


def test_the_safety_of_glbr0031_as_first_signed_is_refused():
    refused(glbr0031_safety('g_old')[0], 'safety', 'bites 0.08', 'polishing')      # its builder measured 0.077


def test_the_safety_of_glbr0031_as_mended_passes():
    bad, said = glbr0031_safety('g_new')
    assert not bad, bad
    assert any('0.18 mm' in line for line in said), said


def test_the_u_spring_of_glbr0031_is_fused_to_its_end_wall_at_the_neck():
    tongue = frozen('glbr0031_tongue_535b58aa.npz', 'clasp_tongue')[0]['clasp_tongue']
    spring = C.Spring('clasp_tongue', (-2.6, -1.5, -26.0), (4.5, 1.2, -26.0), (0, -1.0, 0), size=(7.0, .4))
    assert 'still joined' in C._free_failure(spring, tongue, .4)
    sawn = tongue - box((-3.12, -2.82), (.15, 1.45), (-26.5, -25.5))       # the neck alone taken out: the control
    said = C._free_failure(spring, sawn, .4)
    assert 'still joined' not in said and 'slit of 0.16 mm' in said, said   # a second place, too narrow to cast open


def test_the_pin_of_the_kada_met446732_cannot_be_drawn_out():
    held = np.load(Path(__file__).resolve().parents[1] / 'testdata' / 'met446732_clasp.npz')
    names = [str(n) for n in held['names']]
    bodies, _ = frozen('met446732_clasp.npz', *names)
    halves = [n for n in names if n != 'clasp_pin']
    shut = C.Closure('clasp', tuple(halves[:1]), path=(Motion('slide', (1, 0, 0), 0, 9.0),),
                     pin=('clasp_pin', tuple(float(v) for v in held['way'])))
    refused(both([(n, bodies[n]) for n in halves], [('clasp_pin', bodies['clasp_pin'])], [shut])[0], 'clasp_pin', 'drawn out')


# ---- what is bought and not in the file -------------------------------------------------------------------------------

def test_a_tie_bar_says_its_bought_clip_is_not_measured():
    metal = seats.manifold_to_trimesh(box((-25, 25), (-3, 3), (-1, 1)))
    bad, said = C.check(metal, checklist.Order('tie_bar', '18k', length_mm=50.0))
    assert not bad, bad
    assert any('clip' in line and 'not measured' in line for line in said), said



def rod_y(y0, y1, r) -> m3d.Manifold:
    return m3d.Manifold.cylinder(y1 - y0, r, r, 64).rotate([-90, 0, 0]).translate([0, y0, 0])


# ---- a bought click catch soldered into a cast seat: the maker's spring, the seat ours ------------------------------

def seated_catch(size=(2.0, 2.0, 2.0), metal_of='18k yellow gold', kind_of='hoop click catch', cast=False, seat=1.0,
                 lid=False, lip=False, catch_wide=1.0, thin=.2):
    """A post that lifts out of a bought catch, which sits in a seat open at the top of a cast block."""
    body = box((-3, 3), (-3, 3), (0, 3)) - box((-seat, seat), (-seat, seat), (1, 3.01)) - box((-.5, .5), (-4, 4), (1.5, 3.01))
    if lid:
        body += box((-1.2, 1.2), (.7, 1.2), (3.0, 3.4))                            # over the seat: nothing goes in
    if lip:
        body += box((-1.2, 1.2), (1.4, 1.8), (3.2, 3.6))                           # over the post: it cannot lift
    pocket = rod_y(-4, 4, .41).translate([0, 0, 2.2]) + box((-.25, .25), (-4, 4), (2.2, 3.5))
    w = catch_wide
    catch = box((-w, w), (-w, w), (1, 3)) - pocket
    post = rod_y(-2.5, 3.6, .4).translate([0, 0, 2.2])
    shut = C.Closure('catch', ('post',), path=(Motion('slide', (0, 0, 1.0), 0.0, 4.0),), holds='bought',
                     pressed=(('post', rod_y(-2.5, 3.6, thin).translate([0, 0, 2.2])),),
                     fitting=C.Fitting('click', kind_of, size, metal_of, (0, 0, 1.0)),
                     touch=((0, 3.6, 2.2), (0, 1.0, 0)))
    parts, hard = [('body', body)], [('post', post)]
    (parts if cast else hard).append(('click', catch))
    return both(parts, hard, [shut])


def test_a_bought_catch_in_its_seat_passes_on_its_makers_word():
    bad, said = seated_catch()
    assert not bad, bad
    assert any('maker\'s word, not measured by us' in line for line in said), said
    assert any('buy the fitting first' in line for line in said), said


def test_a_cast_part_called_bought_is_refused():
    refused(seated_catch(cast=True)[0], 'catch', 'cast')


def test_a_silver_catch_on_a_gold_piece_is_refused():
    refused(seated_catch(metal_of='sterling silver')[0], 'catch', 'silver')
    refused(seated_catch(metal_of='14k yellow gold')[0], 'catch', '18k')


def test_a_bought_catch_with_no_kind_or_a_size_that_is_not_its_own_is_refused():
    refused(seated_catch(kind_of='')[0], 'catch', 'kind and size')
    refused(seated_catch(size=(3.0, 2.0, 2.0))[0], 'catch', 'size')


def test_a_seat_that_does_not_fit_hold_or_let_the_catch_in_is_refused():
    refused(seated_catch(catch_wide=1.1, size=(2.2, 2.2, 2.0))[0], 'catch', 'does not fit')
    refused(seated_catch(seat=1.5)[0], 'catch', 'holds it')
    refused(seated_catch(lid=True)[0], 'catch', 'put into its seat')


def test_a_post_that_cannot_walk_its_path_past_the_cast_metal_is_refused():
    refused(seated_catch(lip=True)[0], 'catch', 'cannot be opened')


def test_a_post_that_never_meets_the_bought_catch_is_refused():
    keep = rod_y(-2.5, 2.5, .2).translate([0, 0, 2.2])
    body = box((-3, 3), (-3, 3), (0, 1))
    catch = box((-1, 1), (-1, 1), (1, 1.5))                                        # under the post, never round it
    shut = C.Closure('catch', ('post',), path=(Motion('slide', (0, 0, 1.0), 0.0, 4.0),), holds='bought',
                     fitting=C.Fitting('click', 'hoop click catch', (2.0, 2.0, .5), '18k yellow gold', (0, 0, 1.0)))
    well = body - box((-1, 1), (-1, 1), (.5, 1.01))
    bad, _ = both([('body', well)], [('click', catch.translate([0, 0, -.5])), ('post', keep)], [shut])
    refused(bad, 'catch', 'never meets')

if __name__ == '__main__':
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            try:
                test()
                print('ok  ', name)
            except Exception as e:      # every case is run, so that the red list is whole
                failed += 1
                print('FAIL', name, type(e).__name__, str(e)[:200])
    print(f'{failed} failed')
    sys.exit(1 if failed else 0)
