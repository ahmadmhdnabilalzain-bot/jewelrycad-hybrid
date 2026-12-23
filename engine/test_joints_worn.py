"""The worn parts: clasps that open and close in steps, hold when shut, and refuse a size they are not proven at.

    PYTHONPATH=engine uv run --no-sync python engine/test_joints_worn.py
"""
import sys
import time
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joints as J  # noqa: E402
from bench import pearls  # noqa: E402
from joints import catches, worn  # noqa: E402
from joints.base import box  # noqa: E402
from joints.check import closed_failures, motion_failures, release_failures, sound_failures  # noqa: E402


def refused(make, *words):
    try:
        make()
    except (J.JointError, ValueError) as e:
        assert all(w in str(e) for w in words), e
    else:
        raise AssertionError(f'a size outside the proven range was built: {words}')


def with_body(joint, name, solid):
    return replace(joint, bodies=tuple(replace(b, solid=solid) if b.name == name else b for b in joint.bodies))


def test_toggle_holds_under_pull_only_because_the_bar_is_longer_than_the_ring():
    for ring_id in (6.0, 9.0, 14.0):
        j = catches.toggle(ring_id)
        assert catches.failures(j) == [], (ring_id, catches.failures(j))
    j = catches.toggle(9.0)
    short = catches.toggle(9.0).release.shapes['bar']          # the bar turned along the stem goes through
    assert any('pulls through' in s for s in catches.failures(with_body(j, 'bar', short)))
    refused(lambda: catches.toggle(5.0), '6', '14')
    refused(lambda: catches.toggle(9.0, bar=10.0), 'bar', 'longer')


def test_hook_and_s_hold_by_the_pull_and_nothing_cast_has_to_bend():
    """Cast gold springs back from about half a percent of strain: a snap mouth would stay bent. The eye goes in through
    a mouth wider than its wire, and the pull holds it."""
    for wire in (1.2, 1.6, 2.2):
        for make in (catches.hook_clasp, catches.s_clasp):
            j = make(wire)
            assert catches.failures(j) == [], (make.__name__, wire, catches.failures(j))
            assert j.dims['mouth'] >= j.dims['wire'] + 0.1 and not j.release.shapes, (make.__name__, j.dims)
    j = catches.hook_clasp(1.6)
    no_bend = j.body('hook').solid - box((-9, 9), (-99, 99), (-9, 0.7))          # the lower half of the bend gone
    assert any('pulls out' in s for s in catches.failures(with_body(j, 'hook', no_bend))), 'a hook with no bend held'
    refused(lambda: catches.hook_clasp(0.8), '1.2', '2.2')


def test_magnetic_clasp_names_its_magnets_and_cannot_slide_apart():
    for magnet in catches.MAGNETS:
        j = catches.magnetic_clasp(magnet)
        assert catches.failures(j) == [], (magnet, catches.failures(j))
        assert all('K&J' in b['spec'] and 'kg' in b['spec'] for b in j.bought if b['item'] == 'magnet')
    j = catches.magnetic_clasp('D41-N52')
    no_skirt = j.body('cup_b').solid - box((-9, 9), (-9, 0.0), (-9, 9))
    assert any('slide apart' in s for s in catches.failures(with_body(j, 'cup_b', no_skirt)))
    refused(lambda: catches.magnetic_clasp('D11'), 'D41-N52')


def test_clip_on_swings_on_a_riveted_pin_and_keeps_the_lobe_gap():
    earring = box((-5, 5), (-5, 9), (0, 2))
    for lobe in (1.5, 2.5, 3.5):
        j = worn.clip_back(lobe)
        assert J.failures(j) == [], (lobe, J.failures(j))
        assert abs(j.body('paddle').solid.min_gap(earring, 6.0) - lobe) < 0.05, lobe
        opened = j.body('paddle').solid.transform(j.motion.matrix(j.motion.hi))
        over_the_lobe = opened ^ box((-9, 9), (-9, 3.0), (-30, 9))       # the pad's end, not the hinge
        assert over_the_lobe.min_gap(earring, 20.0) > lobe + 2.0, 'the paddle does not open'
    refused(lambda: worn.clip_back(6.0), '1.5', '3.5')


def test_slide_loop_stays_on_its_chain_and_runs_along_it():
    for w, t in ((1.0, 0.8), (4.0, 1.5), (8.0, 4.0)):
        j = worn.slide_loop(w, t)
        assert worn.slide_failures(j) == [], (w, t, worn.slide_failures(j))
    j = worn.slide_loop(4.0, 1.5)
    cut = j.body('loop').solid - box((-9, 9), (-9, 9), (-9, 0.0))
    assert any('comes off' in s for s in worn.slide_failures(with_body(j, 'loop', cut)))
    refused(lambda: worn.slide_loop(12.0, 2.0), 'width', '8')


def test_charm_and_stopper_beads_clear_their_core_and_the_insert_stays_in():
    for bore in (4.0, 4.5, 5.5):
        bead = worn.charm_bead(bore=bore, od=bore + 5.5)
        core = m3d.Manifold.cylinder(20, bore / 2 - 0.05, bore / 2 - 0.05, 96, True).rotate([90, 0, 0])
        assert (bead.solid ^ core).volume() < 1e-6 and len(bead.solid.decompose()) == 1, bore
    j = worn.stopper_bead(chain_d=3.0)
    assert sound_failures(j) == [] and worn.insert_failures(j) == [], worn.insert_failures(j)
    assert 'silicone' in j.bought[0]['item'] and j.dims['grip'] > 0
    refused(lambda: worn.charm_bead(bore=4.5, od=5.5), 'wall', 'od')
    refused(lambda: worn.charm_bead(bore=7.0), '4.0', '5.5')


def test_ring_guard_takes_the_hole_down_by_whole_sizes():
    for bore, sizes in ((16.5, 0.75), (17.35, 2.0), (21.0, 3.0)):
        g = worn.ring_guard(bore, sizes, band_width=2.5)
        new = bore - sizes * 0.8128
        assert abs(g.dims['bore_after'] - new) < 0.01
        band = (m3d.Manifold.cylinder(2.5, bore / 2 + 1.2, bore / 2 + 1.2, 360, True)
                - m3d.Manifold.cylinder(4, bore / 2, bore / 2, 360, True)).rotate([90, 0, 0])

        def finger(d):
            return m3d.Manifold.cylinder(6, d / 2, d / 2, 360, True).rotate([90, 0, 0]).translate([0, 0, (bore - new) / 2])
        assert ((band + g.solid) ^ finger(new - 0.03)).volume() < 1e-5, 'the finger does not pass'
        assert (g.solid ^ finger(new + 0.1)).volume() > 1e-4, 'the guard takes nothing'
        assert len((band + g.solid).decompose()) == 1, 'the guard is not soldered to the shank'
    refused(lambda: worn.ring_guard(17.35, 5.0, 2.5), '0.75', '3')


def test_half_drilled_pearl_cup_holds_the_peg_and_leaves_the_pearl_clear():
    for d in (4.0, 8.0, 14.0):
        p = pearls.drilled_pearl(d, at=(0, 0, 0), axis=(0, 0, 1))
        cup = pearls.cup(p)
        peg = pearls.seats.trimesh_to_manifold(p.peg)
        metal = cup + peg
        pearl = pearls.seats.trimesh_to_manifold(p.pearl)
        assert len(metal.decompose()) == 1, d
        assert (cup ^ pearl).volume() < 1e-4, (d, (cup ^ pearl).volume())
        assert cup.min_gap(pearl, 1.0) <= 0.06, 'the cup does not reach the pearl'
    refused(lambda: pearls.cup(pearls.drilled_pearl(8.0, (0, 0, 0)), diameter=7.9), 'diameter')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            t = time.monotonic()
            test()
            print(f'ok {name} ({time.monotonic() - t:.0f} s)', flush=True)
