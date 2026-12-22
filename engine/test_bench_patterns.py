"""engine/bench patterns and strands: filigree panels, twisted and beaded wire, granules and openings, on the solid.

    python test_bench_patterns.py            # from engine/, no Blender, no network
"""
from __future__ import annotations

import sys
from dataclasses import replace

import numpy as np
import trimesh
from bench import camera, patterns, trace, wires
from bench.patterns import (
    Dome,
    Panel,
    check_openings,
    drain,
    lattice,
    openings,
    round_wall,
)
from bench.strands import Beaded, Twisted, granules

STEP = .07
FLAT = trace.Flat()
_shared: dict = {}


def plate() -> Panel:
    return Panel('plate', FLAT, drain(0, 0, 12), (drain(0, 0, 3),))


def dome() -> Panel:
    return Panel('dome', Dome(6), drain(0, 0, 15))


def wall() -> Panel:
    return round_wall('wall', trace.Finger(9), -3, 3)


CASES = {'plate': (plate, 2.8, 'flower_of_life'), 'dome': (dome, 1.8, 'diamond'), 'wall': (wall, 2.0, 'diamond')}


def built(name: str) -> tuple[Panel, trimesh.Trimesh]:
    if name not in _shared:
        make, cell, pattern = CASES[name]
        panel = make()
        _shared[name] = panel, wires.solid(panel.chart, [*panel.frame_wires(), *lattice(panel, cell, pattern)], step=STEP)
    return _shared[name]


def refused(fn, *words: str) -> None:
    try:
        fn()
    except ValueError as e:
        assert all(w in str(e) for w in words), f'the error does not say {words}: {e}'
    else:
        raise AssertionError(f'accepted, expected an error with {words}')


def size_across(mesh: trimesh.Trimesh, at, along, up) -> tuple[float, float]:
    """Width and height of the piece of metal at `at`, cut square to `along`."""
    at, along, up = (np.asarray(q, float) for q in (at, along, up))
    loops = mesh.section(along, at).discrete
    loop = min(loops, key=lambda q: np.linalg.norm(q.mean(0) - at)) - at
    return float(np.ptp(loop @ np.cross(along, up))), float(np.ptp(loop @ up))


def holes(mesh: trimesh.Trimesh) -> int:
    return 1 - mesh.euler_number // 2


def test_the_dome_chart_reads_what_it_places():
    chart = Dome(8, z=2)
    s, v, h = np.array([0, 3, -9.0]), np.array([0, -4, 6.0]), np.array([0, .5, -.3])
    p = chart.place(s, v, h)
    assert np.allclose(p[0], (0, 0, 2)) and np.allclose(chart.read(p), np.stack([s, v, h], 1)), chart.read(p)
    assert np.allclose(p - chart.place(s, v), h[:, None] * chart.normal(s, v)), 'the height does not run along the normal'
    cam = camera.Camera(camera._rotation(.3, .4, .1), 60.0, 60 * 36.0, 450.0, 450.0, 900, 900)
    back = trace.to_chart(cam, chart, cam.project(chart.place([1, -2.0], [.5, 1.5]))[0])
    assert np.allclose(back, [(1, .5), (-2, 1.5)], atol=1e-6), back


def test_a_wire_keeps_its_gauge_in_true_mm_far_down_a_dome():
    chart = Dome(8)
    a = np.linspace(-.3, .3, 40)
    arc = 11 * np.stack([np.cos(a), np.sin(a)], 1)
    m = wires.solid(chart, [wires.Wire('spoke', [(9, 0), (13, 0)], .6, .6), wires.Wire('arc', arc, .5, .5)], step=.04)
    at, up = chart.place(9.8, 0), chart.normal(9.8, 0)
    w, h = size_across(m, at, np.cross([0, 1, 0], up), up)
    assert abs(w - .6) < .02 and abs(h - .6) < .02, f'{w:.3f} x {h:.3f} mm, asked .6 x .6'


def test_every_panel_is_one_closed_solid_and_all_its_openings_drain():
    for name in CASES:
        panel, m = built(name)
        found = check_openings(m, panel.chart)
        assert m.is_watertight and m.body_count == 1, name
        round_the_finger = 1 if panel.whole_turn else 0
        assert len(found) > 20 and len(found) == holes(m) - round_the_finger, (name, len(found), holes(m))


def test_frame_and_infill_have_their_gauge():
    panel, m = built('dome')
    chart, at = panel.chart, panel.rings[0][0]
    w, h = size_across(m, chart.place(*at), (0, 1, 0), chart.normal(*at))
    assert abs(h - patterns.FRAME) < .03, f'frame {h:.3f} mm'
    cross = patterns.CROSS / 2
    middle = np.array([np.cos(cross), np.sin(cross)]) * CASES['dome'][1] / 1.732     # half way to the next crossing
    p, n = chart.place(*middle), chart.normal(*middle)
    along = chart.place(*middle * 1.001) - p
    w, h = size_across(m, p, along / np.linalg.norm(along), n)
    assert .25 <= min(w, h) and max(w, h) < patterns.INFILL + .03, f'infill {w:.3f} x {h:.3f} mm'


def test_the_wall_has_no_seam():
    _, m = built('wall')
    turn = trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0])
    n = round(2 * np.pi * 9 / (2.0 * patterns.REPEAT['diamond']))
    assert n % 2 == 0, 'the test needs an even number of repeats, so that half a turn maps the wall on itself'
    here = m.vertices[(m.vertices[:, 2] < 0) & (np.abs(m.vertices[:, 0]) < 1.5)]
    _, off, _ = trimesh.proximity.closest_point(m, trimesh.transform_points(here, turn))
    assert off.max() < .012, f'the back differs from the front by {off.max():.3f} mm'


def test_openings_too_small_are_webbed_at_the_frame_and_refused_in_the_pattern():
    panel = plate()
    filled = lattice(panel, 2.8)
    assert filled[-1].name == 'plate web'
    bare = wires.solid(FLAT, [*panel.frame_wires(), *filled[:-1]], step=STEP)
    refused(lambda: check_openings(bare, FLAT), 'under 0.4 mm', ' at s ')
    refused(lambda: lattice(panel, 2.4), 'plate', 'larger cell')


def test_every_pattern_comes_round_even_and_whole():
    for pattern, per_cell in patterns.REPEAT.items():
        panel = wall()
        m = wires.solid(panel.chart, [*panel.frame_wires(), *lattice(panel, 2.8, pattern)], step=STEP)
        found = openings(m, panel.chart)
        n, repeats = len(found), round(2 * np.pi * 9 / (2.8 * per_cell))
        assert n == holes(m) - 1, f'{pattern}: {n} openings seen, {holes(m) - 1} holes in the metal'
        assert n and n % repeats == 0, f'{pattern}: {n} openings in {repeats} equal repeats'
        if pattern != 'scales':        # scales have an up and a down
            assert abs(np.mean([o.v for o in found])) < .02, f'{pattern}: not centred between the rims'


def test_an_opening_is_measured_and_placed():
    m = wires.solid(FLAT, Panel('ring', FLAT, drain(0, 0, 8), (drain(1, .5, 1.3),)).frame_wires()
                    + [wires.Wire('bar', [(-4, y), (4, y)], .5, .5, smooth=None) for y in (.5,)], step=.05)
    # the bar runs through the small hole: two half moons, each half of 1.3 less half the bar
    small = openings(m, FLAT)[0]
    assert abs(small.d_mm - .4) < .03 and abs(small.s - 1) < .1, small


def test_a_twisted_wire_turns_and_closes():
    rope = Twisted('rope', [(-3, 0), (3, 0)], diameter=.8, smooth=None)
    m = wires.solid(FLAT, [rope], step=.03)
    flat, turned = (size_across(m, (x, 0, 0), (1, 0, 0), (0, 0, 1)) for x in (-3 + 2.4, -3 + 2.4 + .6))
    assert flat[1] > .75 and flat[0] < .55 and turned[0] > .75 and turned[1] < .55, (flat, turned)
    ring = Twisted('ring', drain(0, 0, 7), diameter=.6, smooth=None)
    for strand in ring.paths(FLAT):
        assert np.linalg.norm(strand.xyz[0] - strand.xyz[-1]) < .01, 'the strands do not meet where the ring closes'
    assert holes(wires.solid(FLAT, [ring], step=.06)) == 1
    refused(lambda: Twisted('hair', [(0, 0), (1, 0)], diameter=.4), 'hair', 'too thin')


def test_a_beaded_wire_has_its_beads_on_a_core():
    m = wires.solid(FLAT, [Beaded('beads', [(0, 0), (5.5, 0)], diameter=.6, smooth=None)], step=.04)
    bead, neck = (size_across(m, (x, 0, 0), (1, 0, 0), (0, 0, 1))[0] for x in (.55, .825))
    assert abs(bead - .6) < .03 and .25 <= neck < .4, (bead, neck)
    ring, = [Beaded('ring', drain(0, 0, 7), diameter=.6, smooth=None).paths(FLAT)[1]]
    gap = np.linalg.norm(ring.xyz - np.roll(ring.xyz, 1, 0), axis=1)
    assert np.ptp(gap) < .06, f'beads {gap.min():.2f} to {gap.max():.2f} mm apart'
    refused(lambda: Beaded('dust', [(0, 0), (1, 0)], diameter=.3), 'dust', 'too thin')


def test_granules_stand_joined_and_a_loose_one_is_refused():
    bar = wires.Wire('bar', [(-2, 0), (2, 0)], .62, .62)
    m = wires.solid(FLAT, [bar, granules('grain', [(-1, 0), (0, 0), (1, 0)], on=.62)], step=.04)
    assert m.body_count == 1 and abs(m.bounds[1][2] - (.31 + .5)) < .02, m.bounds
    necks = m.section([0, 0, 1], [0, 0, .33]).discrete
    assert len(necks) == 3 and min(np.ptp(q[:, :2], 0).min() for q in necks) > .25, len(necks)
    refused(lambda: wires.solid(FLAT, [bar, granules('grain', [(0, 0), (0, 2)], on=.62)], step=.06),
            '2 separate bodies', '2.0, 0.5]')
    refused(lambda: granules('dust', [(0, 0)], on=.62, diameter=.3), 'dust', '0.4')


class Shell:
    """A hollow ball, open at the top when it has a mouth."""
    bounds = np.array([[-3.2] * 3, [3.2] * 3])

    def __init__(self, mouth: float):
        self.mouth = mouth

    def distance(self, p: np.ndarray) -> np.ndarray:
        shell = np.abs(np.linalg.norm(p, axis=-1) - 2.6) - .4
        bore = np.maximum(np.hypot(p[..., 0], p[..., 1]) - self.mouth, -p[..., 2])
        return np.maximum(shell, -bore) if self.mouth else shell


def test_a_sealed_hollow_is_refused_and_a_drained_one_is_not():
    refused(lambda: wires.solid(FLAT, [], Shell(0), step=.1), 'sealed hollow', 'drain')
    assert holes(wires.solid(FLAT, [], Shell(.5), step=.1)) == 0
    refused(lambda: drain(0, 0, .3), '0.3 mm', '0.4')


def test_too_thin_too_narrow_and_unknown_are_refused():
    panel = plate()
    refused(lambda: lattice(panel, 2.8, wire=.2), 'plate', '0.25')
    refused(lambda: lattice(panel, 2.8, 'paisley'), 'paisley', 'known')
    refused(lambda: replace(panel, frame=.4), 'plate', '0.6')
    refused(lambda: replace(panel, holes=(drain(5, 0, 1),)), 'plate', 'hole 0')
    refused(lambda: Panel('thread', FLAT, [(0, 0), (9, 0), (9, .5), (0, .5)]), 'thread', 'too narrow')


def test_a_bangle_wire_is_built_fine_although_its_box_is_huge():
    r = 31
    s = np.linspace(-np.pi * r, np.pi * r, 721)
    wave = wires.Wire('wave', np.stack([s, 5 * np.cos(2 * s / r)], 1), .62, .62, smooth=None)
    m = wires.solid(trace.Finger(r), [wave], step=.05)
    assert holes(m) == 1 and np.prod(np.ptp(m.bounds, 0) / .05) > 2 * wires.MAX_CELLS, np.ptp(m.bounds, 0)
    w, h = size_across(m, (0, 5, -r), (1, 0, 0), (0, 0, 1))       # where its two ends meet
    assert abs(w - .62) < .02 and abs(h - .62) < .02, f'{w:.3f} x {h:.3f} mm at the joint'


def test_a_grid_pinhole_is_filled_and_a_real_hollow_is_not():
    ball = lambda r: trimesh.creation.icosphere(2, r)
    outer, pinhole, hollow = ball(2.0), ball(0.08), ball(0.4)
    pinhole.invert()
    hollow.invert()
    filled = wires._without_pinholes(trimesh.util.concatenate([outer, pinhole]))
    assert len(filled.faces) == len(outer.faces), 'the pinhole is still there'
    kept = wires._without_pinholes(trimesh.util.concatenate([outer, hollow]))
    assert len(kept.faces) == len(outer.faces) + len(hollow.faces), 'a real hollow was filled without a word'


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed')
    sys.exit(0)
