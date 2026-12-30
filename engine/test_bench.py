"""engine/bench: the photo's camera, the flattened photo, the wire solids, the comparison and the sign-off.

    python test_bench.py            # from engine/, no Blender, no network
"""
from __future__ import annotations

import sys
import tempfile
from dataclasses import replace

import manifold3d
import numpy as np
import trimesh
from PIL import Image

import export
import seats
from bench import camera, checklist, look, plates, rods, strands, straps, trace, wires
from render_normals import corner_normals
from cad import pendant_hang

BORE = 17.35
BAND = wires.RingBand(BORE, width=1.6, thickness=1.3)
CHART = trace.Finger(10.4)
LOOP = wires.Wire('loop', [(0, 0), (.9, 1.2), (.4, 2.4), (-.6, 2.4), (-1, 1.2), (0, 0)], width=.7, height=.8)
_shared: dict = {}


def ring():
    if 'ring' not in _shared:
        man = seats.trimesh_to_manifold(wires.solid(CHART, [LOOP], BAND, step=.1)) - wires.finger_hole(BORE)
        _shared['ring'] = seats.manifold_to_trimesh(max(man.decompose(), key=lambda m: m.volume()))
    return _shared['ring']


def seen(tilt=0.95, az=1.9, phase=0.6, size=900):
    """A camera we know, and the photo it takes: the ring's outline as a cut-out."""
    cam = camera.Camera(camera._rotation(tilt, az, phase), 260.0, 260 * 36.0, 460.0, 440.0, size, size)
    mask = look.silhouette(cam, ring(), size)
    rgba = np.zeros((size, size, 4), np.uint8)
    rgba[mask] = (220, 170, 90, 255)
    return cam, Image.fromarray(rgba)


def test_pixel_and_place_are_inverse():
    cam, _ = seen()
    p = CHART.place([-1.0, 0.3, 1.2], [0.2, 1.0, -0.4])
    px, depth = cam.project(p)
    o, d = cam.rays(px)
    assert np.abs(np.linalg.norm(np.cross(p - o, d), axis=1)).max() < 1e-9, 'the ray of a pixel misses its place'
    assert np.allclose(depth, cam.dist - (p - o) @ -cam.towards_viewer), 'depth is not the distance along the view'
    for chart in (CHART, trace.Flat(1.0)):
        s, v = np.array([.4, -.8]), np.array([.5, 1.1])
        back = trace.to_chart(cam, chart, cam.project(chart.place(s, v))[0])
        assert np.allclose(back, np.stack([s, v], 1), atol=1e-6), (chart, back)


def test_the_ring_camera_is_found_and_not_its_mirror():
    cam, photo = seen()
    foot, top = cam.project(np.array([[0, 0, 10.0], [0, 0, 13.0]]))[0]
    q = cam.project(CHART.place(*np.meshgrid(np.linspace(-2, 2, 9), np.linspace(-1, 3.2, 9))))[0].reshape(-1, 2)
    box = (*q.min(0), *q.max(0))
    first, second = camera.fit_ring(camera.photo_mask(photo), BORE, foot, top, ignore=[box])
    assert first.overlap > 0.98, first.overlap
    assert first.band['head_lean_deg'] < 10 < camera.MAX_LEAN_DEG < second.band['head_lean_deg'], (first.band, second.band)
    # the finger axis has no front of its own: +Y may come out as -Y, and then X turns with it
    turn = np.sign(first.rot[:, 1] @ cam.rot[:, 1])
    off = [np.degrees(np.arccos(np.clip(first.rot[:, k] @ cam.rot[:, k] * s, -1, 1))) for k, s in ((1, turn), (2, 1))]
    assert max(off) < 3, f'camera off by {off} degrees'
    mm = np.linalg.norm(first.project(np.array([[0, 0, 10.0]]))[0] - foot) / cam.px_per_mm
    assert mm < 0.2, f'the head lands {mm:.2f} mm from where it is'


def test_a_photo_with_a_background_is_refused():
    try:
        camera.photo_mask(Image.new('RGB', (10, 10)))
    except ValueError as e:
        assert 'preprocess' in str(e)
    else:
        raise AssertionError('a photo without a cut-out was read as a piece')


def test_a_pixel_that_misses_the_surface_is_refused():
    cam, _ = seen()
    middle, along = cam.project(np.array([[0, 0, 0], [0, 1.0, 0]]))[0]
    beside = middle + (along - middle)[::-1] * (1, -1) * 12 / np.linalg.norm(along - middle) * cam.px_per_mm
    try:
        trace.to_chart(cam, CHART, [beside])
    except ValueError as e:
        assert 'miss the surface' in str(e)
    else:
        raise AssertionError('a pixel beside the ring got a place on it')


def test_a_plate_keeps_its_outline_its_thickness_and_its_point():
    arrow = plates.Plate('arrow', [(-2, -1), (2, -1), (3.5, 0), (2, 1), (-2, 1)], inner=-.5, thickness=1.0, edge=.2,
                         sharp=(0, 1, 2, 3, 4))
    m = wires.solid(trace.Flat(), [], plates.Plates(trace.Flat(), [arrow]), step=.05)
    size = np.ptp(m.bounds, 0)
    assert np.allclose(size, (5.5, 2.0, 1.0), atol=.12), f'{size} mm, outline 5.5 x 2 and 1 thick'
    assert m.bounds[1][0] > 3.3, 'the point was rounded away'


def test_a_band_of_plates_runs_round_the_back_of_the_ring_without_a_ridge():
    turn = 2 * np.pi * CHART.r
    round_it = [(s, -.8) for s in np.linspace(2, turn + 4, 40)] + [(s, .8) for s in np.linspace(turn + 4, 2, 40)]
    band = plates.Plates(CHART, [plates.Plate('band', round_it, -1.0, 1.0, .2, (0, 39, 40, 79))])
    m = wires.solid(CHART, [], band, step=.1)
    assert m.body_count == 1 and m.euler_number == 0, 'not a closed ring'
    r = np.hypot(m.vertices[:, 0], m.vertices[:, 2])
    assert abs(r.max() - CHART.r) < .02 and abs(r.min() - (CHART.r - 1)) < .02, (r.min(), r.max())


def test_refine_brings_a_shifted_camera_back_onto_the_build():
    cam, photo = seen()
    off = camera.Camera(cam.rot, cam.dist, cam.focal * 1.01, cam.cx + 8, cam.cy - 6, cam.width, cam.height)
    mask = camera.photo_mask(photo)
    got = camera.refine(off, mask, ring(), width=450)
    was = look.outline(photo, off, ring(), 450)['overlap']
    assert was < .95 and got.overlap > .98, (was, got.overlap)


def test_refine_finds_how_far_away_the_lens_was():
    cam, photo = seen()
    far = camera.Camera(cam.rot, 3 * cam.dist, 3 * cam.focal, cam.cx, cam.cy, cam.width, cam.height)
    got = camera.refine(far, camera.photo_mask(photo), ring(), width=450)
    was = look.outline(photo, far, ring(), 450)['overlap']
    assert got.overlap > max(.985, was) and got.dist < .6 * far.dist, (was, got.overlap, got.dist / cam.dist)


def test_unwrapped_photo_shows_the_mark_where_it_is():
    cam, photo = seen()
    q = cam.project(CHART.place(0.5, 1.0))[0].round().astype(int)
    a = np.asarray(photo).copy()
    a[q[1] - 3:q[1] + 4, q[0] - 3:q[0] + 4] = (0, 0, 0, 255)
    im = np.asarray(trace.unwrap(Image.fromarray(a), cam, CHART, (-1, 2), (-1, 2), 100, grid_mm=9))
    yy, xx = np.nonzero((im < 40).all(-1))
    assert len(yy) and abs(xx.mean() / 100 - 1 - 0.5) < .06 and abs(2 - yy.mean() / 100 - 1.0) < .06, (xx.mean(), yy.mean())


def test_wires_keep_their_gauge_and_the_joint_is_filleted():
    line = [wires.Wire('bar', [(-4, 0), (0, 0), (4, 0)], width=.8, height=1.0)]
    m = wires.solid(trace.Flat(), line, step=.05)
    size = np.ptp(m.section([1, 0, 0], [0, 0, 0]).bounds, 0)
    assert np.allclose(size[1:], (.8, 1.0), atol=.02), f'section {size[1:]} mm, asked .8 x 1.0'
    cross = [*line, wires.Wire('post', [(0, 0), (0, 3)], width=.8, height=1.0)]
    sharp, soft = (wires.solid(trace.Flat(), cross, fillet=f, step=.05) for f in (.01, .3))
    assert soft.body_count == 1 and soft.volume > sharp.volume + .01, 'no metal was added in the corner'


def _shaded(metal, chart, some, fillet=.12, apart=0.0):
    """Against the wires' own sweep, sampled 16 times finer: (degrees p95, p99 that the render's normals lean off it,
    mm that the furthest vertex or face middle lies off it). apart: read only the corners this far from a second wire."""
    paths = []
    for p in (q for w in some for q in w.paths(chart)):
        t, at = np.arange(len(p.xyz)), np.linspace(0, len(p.xyz) - 1, 16 * len(p.xyz) - 15)
        fine = lambda a: np.stack([np.interp(at, t, c) for c in np.atleast_2d(a.T)], 1)
        paths.append(replace(p, xyz=fine(p.xyz), up=fine(p.up), half_width=fine(p.half_width).ravel(),
                             half_height=fine(p.half_height).ravel()))

    def off(x):
        return wires._field(x, paths, None, fillet, .04).astype(float)
    normal = np.stack([off(metal.vertices + e) - off(metal.vertices - e) for e in np.eye(3) * .004], 1)
    normal = (normal / np.linalg.norm(normal, axis=1, keepdims=True))[metal.faces.ravel()]
    lean = np.degrees(np.arccos(np.clip((corner_normals(metal.vertices, metal.faces) * normal).sum(1), -1, 1)))
    if apart:                                        # in a groove two skins meet and no one normal is the true one
        each = np.sort([wires._field(metal.vertices, [p], None, fillet, .04) for p in paths], 0)
        lean = lean[each[1][metal.faces.ravel()] > apart]
    return (*np.percentile(lean, [95, 99]), np.abs(off(np.r_[metal.vertices, metal.triangles_center])).max())


def test_a_polished_wire_shows_no_zigzag():
    """The grid's slivers tilt the render's normals to and fro: every highlight on polished gold came out ragged."""
    a = [(-.56, -.53), (.43, -1.34), (1.66, -1.67), (2.91, -1.49), (3.73, -.52), (3.6, .74), (2.48, 1.2), (1.73, .23), (2.48, -.33)]
    c = [(.07, -1.12), (.41, -1.49), (.56, -2.03), (.39, -2.51), (-.07, -2.7), (-.6, -2.56), (-1.02, -2.2), (-1.16, -1.74), (-.85, -1.3)]
    coil = [(r * np.cos(t), r * np.sin(t)) for t, r in zip(np.linspace(0, 11, 40), np.linspace(1.6, .35, 40))]
    pieces = {'a plain bent wire': (trace.Flat(), [wires.Wire('bent', [(-3, 0), (0, 0), (2, 1.5), (2, 4)], .7, .9)]),
              'a scroll ring': (trace.Finger(9.66), [wires.Wire('A', a, .62, .86), wires.Wire('C', c, .62, .86)]),
              'a filigree coil': (trace.Flat(), [wires.Wire('coil', coil, .34, .5)]),
              'a rope border': (trace.Flat(), [strands.Twisted('rope', [(-3, 0), (0, .8), (3, 0)], .9)])}
    said = {name: _shaded(wires.solid(chart, some, step=.04), chart, some, apart=.06 if 'rope' in name else 0)
            for name, (chart, some) in pieces.items()}
    assert all(p95 < 1.2 and p99 < 2 and off < .006 for p95, p99, off in said.values()), \
        {k: np.round(v, 4).tolist() for k, v in said.items()}


def test_evening_the_skin_closes_no_opening_and_keeps_wires_and_granules():
    """Two wires .15 apart, joined at one end, and a row of granules on a bed, the closest a flask takes."""
    pair = [wires.Wire('left', [(-3, 0), (3, 0)], .6, .8), wires.Wire('right', [(-3, .75), (3, .75)], .6, .8),
            wires.Wire('end', [(-3, 0), (-3, .75)], .6, .8)]
    row = [wires.Wire('bed', [(-3, 0), (3, 0)], .7, .7), strands.granules('row', [(x, 0) for x in range(-2, 3)], .7, .9)]
    a, b = (wires.solid(trace.Flat(), some, fillet=.05, step=.04) for some in (pair, row))
    loops = sorted(a.section([1, 0, 0], [1, 0, 0]).discrete, key=lambda q: q[:, 1].mean())
    size = [np.ptp(q, 0)[1:] for q in loops]
    assert len(loops) == 2 and np.allclose(size, (.6, .8), atol=.02), size
    gap = loops[1][:, 1].min() - loops[0][:, 1].max()
    assert abs(gap - .15) < .02, gap
    top = lambda x: b.section([1, 0, 0], [x, 0, 0]).vertices[:, 2].max()
    heads, waists = [top(x) for x in (-2, -1, 0, 1, 2)], [top(x) for x in (-1.5, -.5, .5, 1.5)]
    assert np.ptp(heads) < .02 and min(heads) - max(waists) > .15, (heads, waists)   # five balls, not one bar


def test_a_carved_crest_stays_crisp_where_a_round_wire_blurs():
    """Degrees the surface turns from 0.05 mm on one side of the top line to 0.05 mm on the other: an edge is over 45."""
    line, turns = [(-4, 0), (4, 0)], []
    for wire in (wires.Wire('soft', line, width=.6, height=.8, lift=.4), wires.crest('crest', line, .6, .8, lift=.4)):
        metal = wires.solid(trace.Flat(), [wires.Wire('bed', line, width=1.6, height=.8), wire], fillet=.1, step=.03)
        top = (np.abs(metal.triangles_center[:, 0]) < 1) & (metal.face_normals[:, 2] > 0)
        at, normal = metal.triangles_center[top], metal.face_normals[top]
        side = [normal[(np.abs(at[:, 1] - y) < .012) & (at[:, 2] > .6)].mean(0) for y in (-.05, .05)]
        side = [v / np.linalg.norm(v) for v in side]
        turns.append(float(np.degrees(np.arccos(side[0] @ side[1]))))
    assert turns[0] < 30 and turns[1] > 45, turns


def test_a_tapering_wire_that_curls_back_has_no_step_in_it():
    """Two arms of one wire, of different width: the surface between them may not jump from one arm to the other."""
    curl = wires.Wire('curl', [(0, 0), (1.2, 0), (2, .35), (2, .9), (1.2, 1.0), (.4, .8)],
                      width=list(np.linspace(.8, .4, 6)), height=.6)
    paths = curl.paths(trace.Flat())
    at = np.stack(np.meshgrid(np.arange(0, 2.5, .01), np.arange(-.4, 1.4, .01), [0.0, .15], indexing='ij'), -1)
    d = wires._field(at.reshape(-1, 3), paths, None, .04, .04).reshape(at.shape[:3])
    by = np.abs(d[:-1, :-1]) < .05
    slope = max(np.abs(np.diff(d, axis=0))[:, :-1][by].max(), np.abs(np.diff(d, axis=1))[:-1][by].max()) / .01
    assert slope < 2, slope


def test_a_grain_is_built():
    """A ball is a wire of one point: it stands in the metal like any other, alone and beside a wire."""
    grain = strands.granules('grain', [(0, 0)], 1.0, 1.0)
    ball = wires.solid(trace.Flat(), [grain], step=.05)
    assert np.abs(ball.extents - 1.0).max() < .03 and abs(ball.volume - np.pi / 6) < .02, (ball.extents, ball.volume)
    wire = wires.Wire('wire', [(0, 0), (4, 0)], width=.5, height=.5)
    both = wires.solid(trace.Flat(), [wire, strands.granules('grain', [(0, 0)], .5, 1.0)], step=.05)
    assert abs(both.extents[2] - (.5 + 1.0 - strands.SINK)) < .03, both.extents


def test_a_ridge_askew_to_the_grid_has_no_saw_teeth():
    """A straight crest at 27 degrees to the grid: its top is one line, so it stands as high in every cut across it."""
    way = np.array([np.cos(np.radians(27)), np.sin(np.radians(27))])
    line = [tuple(-3 * way), tuple(3 * way)]
    metal = wires.solid(trace.Flat(), [wires.Wire('bed', line, width=1.6, height=.8),
                                       wires.crest('crest', line, .6, .8, lift=.4)], fillet=.04, step=.04)
    tops = [trimesh.intersections.mesh_plane(metal, (*way, 0), (*(t * way), 0))[:, :, 2].max()
            for t in np.linspace(-2, 2, 81)]
    assert np.ptp(tops) < .008, np.ptp(tops)             # .020 as the grid leaves it


def test_a_speck_the_grid_leaves_is_dropped_and_a_real_piece_is_not():
    ball, speck, stud = (trimesh.creation.icosphere(2, r) for r in (2.0, .05, .3))
    speck.apply_translation((3, 0, 0))
    stud.apply_translation((0, 3, 0))
    assert len(wires.one_body(wires._without_pinholes(trimesh.util.concatenate([ball, speck]))).faces) == len(ball.faces)
    try:
        wires.one_body(wires._without_pinholes(trimesh.util.concatenate([ball, stud])))
    except ValueError as e:
        assert '2 separate bodies' in str(e), e
    else:
        raise AssertionError('a loose stud passed')


def test_a_wire_that_touches_nothing_is_refused_by_place():
    far = wires.Wire('loose', [(4, 6), (5, 7)])
    try:
        wires.solid(CHART, [LOOP, far], BAND, step=.12)
    except ValueError as e:
        assert '2 separate bodies' in str(e) and 'mm3 at' in str(e), e
    else:
        raise AssertionError('a wire floating beside the ring was accepted')


def test_a_long_scroll_is_never_cut_by_the_grid():
    m = wires.solid(CHART, [wires.Wire('tall', [(0, 0), (.3, 4), (0, 9)])], BAND, step=.12)
    assert m.is_watertight and m.bounds[1][1] > 9.2, m.bounds


def test_bars_in_space_keep_their_gauge_and_join():
    claws = [rods.Rod(f'claw {i}', [(2 * c, 2 * s, -3), (3 * c, 3 * s, -1), (2.8 * c, 2.8 * s, 1)], [.9, 1.0, 1.1])
             for i, (c, s) in enumerate([(1, 0), (0, 1), (-1, 0), (0, -1)])]
    m = rods.solid([*claws, rods.ring('rail', 2.95, -1, .8)], step=.05)
    side = m.section([1, 1, 0], [0, 0, 0]).vertices          # between the claws only the rail is cut
    assert abs(np.ptp(side[:, 2]) - .8) < .03, f'rail {np.ptp(side[:, 2]):.3f} mm, asked .8'
    top = m.vertices[m.vertices[:, 2] > 1]
    assert abs(top[:, 2].max() - 1.55) < .02, 'a claw does not end in a round tip of its own size'
    try:
        rods.solid([*claws], step=.08)
    except ValueError as e:
        assert '4 separate bodies' in str(e), e
    else:
        raise AssertionError('claws that hold on to nothing were accepted')


def test_bars_that_run_into_each_other_do_not_swell():
    line = [(0, 0, -3), (0, 0, 0), (0, 0, 3)]
    alone = rods.solid([rods.Rod('bar', line, 1.0)], step=.05)
    stack = rods.solid([rods.Rod('bar', line, 1.0), rods.Rod('half', line[1:], 1.0), rods.Rod('ball', line[1:2], 1.0),
                        rods.Rod('again', line[:2], 1.0)], fillet=.3, step=.05)
    assert abs(np.ptp(stack.bounds, 0)[0] - np.ptp(alone.bounds, 0)[0]) < .01, np.ptp(stack.bounds, 0)
    cross = rods.solid([rods.Rod('bar', line, 1.0), rods.Rod('arm', [(0, 0, 0), (3, 0, 0)], 1.0)], fillet=.3, step=.05)
    corner = np.linalg.norm(cross.vertices - (.5, 0, .5), axis=1).min()      # the corner itself is filled by 0.06 to 0.12
    assert .05 < corner < .15, corner


def test_a_screw_post_is_a_closed_part_with_a_thread():
    post = rods.threaded_post(.9, -4, -14, pitch=.25)
    assert post.is_watertight and post.volume > 0
    assert np.allclose(post.bounds[:, 2], [-14, -4]) and abs(np.ptp(post.bounds[:, 0]) - .9) < .01
    r = np.hypot(post.vertices[:, 0], post.vertices[:, 1])
    z = post.vertices[:, 2]
    assert r[(z > -12) & (z < -6) & (r > .1)].min() < .40, 'no thread'
    assert r[(z > -4.9) & (z < -4.1)].min() > .44, 'the end that is soldered in must be smooth'


def test_outline_names_missing_and_extra_metal():
    cam, photo = seen()
    same = look.outline(photo, cam, ring())
    assert same['overlap'] > .99, same['overlap']
    bare = look.outline(photo, cam, wires.solid(CHART, [], BAND, step=.12))
    red = (np.asarray(bare['image']) == (230, 40, 40)).all(-1).sum()
    assert bare['overlap'] < same['overlap'] and red > 500, 'the missing scroll is not shown'


def _finished(width=1.6):
    band = wires.RingBand(BORE, width=width, thickness=1.3)
    metal = wires.solid(CHART, [], band, step=.06)
    foot = trace.Finger(BORE / 2 - .12)
    st = seats.collet_setting(1.5, seats.frame_at(foot.place(0, 0), foot.normal(0, 0)), height=2.2, sink=0., host_depth=1.0)
    man = seats.apply_settings(seats.trimesh_to_manifold(metal), [st], max_faces=None) - wires.finger_hole(BORE)
    seat = st.stones[0][1]
    gem = export.Stone('round', (1.5,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(1.5, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    return seats.manifold_to_trimesh(max(man.decompose(), key=lambda q: q.volume())), [gem]


def test_sign_off_passes_a_sound_ring_and_stops_a_thin_or_wrong_one():
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='bench')
    metal, gems = _finished()
    seen = checklist.read_stones(gems)      # the synthetic ring is its own photo
    with tempfile.TemporaryDirectory() as d:
        good = checklist.sign_off(metal, gems, order, f'{d}/good', photo_stones=seen)
        assert good['castable'], good['failing']
        assert good['stone_plan']['stone_type'] == 'cz' and not good['stone_plan']['problems'], good['stone_plan']
        assert '18R' in good['files']['stl'], good['files']['stl']
        assert good['machines']['measures']['size_mm'], good['machines']
        assert good['machines']['printers']['asiga_max_x27']['answer'] in ('yes', 'no')
        assert set(good['machines']['casting_process']) == {'resin', 'wax'} and good['machines']['casters']
        small = checklist.sign_off(metal, gems, checklist.Order('ring', inner_diameter_mm=18.2), f'{d}/size',
                                   photo_stones=seen)
        assert not small['castable'] and any('ring.size' in f for f in small['failing']), small['failing']
        from final_check import ReadStones
        two = checklist.sign_off(metal, gems, order, f'{d}/two', photo_stones=[ReadStones('centre', 'round', 2, 1.5)])
        assert not two['castable'] and any('stones.count' in f for f in two['failing']), two['failing']
        thin, stones = _finished(width=.55)
        weak = checklist.sign_off(thin, stones, order, f'{d}/thin', photo_stones=checklist.read_stones(stones))
        assert not weak['castable'] and any('band.width' in f for f in weak['failing']), weak['failing']


def _two_rings(apart_mm: float):
    import manifold3d as m3d

    from cad.bracelets.model import Piece
    section = m3d.CrossSection.circle(0.6, 24).translate((1.8, 0))  # tight links: the escape search reaches 2.5 mm
    ring_a = m3d.Manifold.revolve(section, 72)
    ring_b = ring_a.rotate((90, 0, 0)).translate((apart_mm, 0, 0))
    return Piece('chain', [('a', ring_a), ('b', ring_b)], 180.0, 180.0, links=[('a', 'b')])


def test_a_bracelet_is_signed_off_only_with_links_that_hold():
    order = checklist.Order('bracelet', bodies=2, length_mm=180.0)
    assert checklist.assembly_failures(order, _two_rings(1.8)) == [], 'two interlinked rings were refused'
    loose = checklist.assembly_failures(order, _two_rings(12.0))
    assert any('comes away' in f for f in loose), loose
    assert 'not measured' in checklist.assembly_failures(order, None)[0]
    assert checklist.assembly_failures(checklist.Order('bracelet', bangle=True), None) == []


def pendant(x: float = 0.0):
    """A plain plate with a loop, its weight `x` mm beside the loop."""
    hung = pendant_hang.hang(manifold3d.Manifold.cube([10, 12, 1.5], True), 'fixed', plane='face', chain_width=1.0)
    more = manifold3d.Manifold.cube([4, 4, 6], True).translate([x, -3, 0])
    return hung.metal + more, tuple(hung.dims['centre'])


def test_a_pendant_that_hangs_askew_or_takes_no_chain_is_stopped():
    metal, at = pendant()
    mesh = seats.manifold_to_trimesh
    with tempfile.TemporaryDirectory() as d:
        order = {'kind': 'pendant', 'design': 'plate', 'length_mm': 12.0}
        good = checklist.sign_off(mesh(metal), [], checklist.Order(**order, bail=checklist.Bail(at, 'Z', 1.0)), f'{d}/good', photo_stones=[])
        assert good['castable'], good['failing']
        unknown = checklist.sign_off(mesh(metal), [], checklist.Order(**order), f'{d}/unknown', photo_stones=[])
        assert not unknown['castable'] and any('not measured' in f for f in unknown['failing']), unknown['failing']
        askew, at = pendant(4.0)
        tilted = checklist.sign_off(mesh(askew), [], checklist.Order(**order, bail=checklist.Bail(at, 'Z', 1.0)), f'{d}/askew', photo_stones=[])
        assert not tilted['castable'] and any('pendant.tilt' in f for f in tilted['failing']), tilted['failing']
    thick = checklist.check_bail(mesh(metal), checklist.Bail(at, 'Z', 2.6))
    assert any('pendant.chain' in f for f in thick), thick
    cut = metal - manifold3d.Manifold.cube([9, 1.2, 9]).translate([0, at[1] - .6, -4])
    assert any('falls out' in f for f in checklist.check_bail(mesh(cut), checklist.Bail(at, 'Z', 1.0)))


def test_a_strap_keeps_its_corners_and_its_section():
    side, w, h = 6.0, .8, 1.2
    square = [(-side / 2, -side / 2), (side / 2, -side / 2), (side / 2, side / 2), (-side / 2, side / 2)]
    ring = straps.strap(square, straps.bevelled(w, h, bevel=.15), closed=True)
    assert ring.genus() == 1 and np.allclose(np.ptp(np.reshape(ring.bounding_box(), (2, 3)), 0), (side + w, side + w, h), atol=1e-5)
    assert abs(ring.volume() - 4 * side * (w * h - .15 ** 2)) < 1e-3, ring.volume()
    bar = straps.strap([(0, 0), (3, 0)], straps.bevelled(w, h, bevel=.15))
    assert abs(bar.volume() - 3 * (w * h - .15 ** 2)) < 1e-3, bar.volume()
    domed = straps.lift(ring, straps.dome(5, 1.0))
    assert domed.status() == manifold3d.Error.NoError and domed.bounding_box()[5] > .6


def test_layered_wires_on_a_dome_keep_their_height_and_their_shadow_line():
    side, rise, over, crown = 3.0, .6, .5, .22
    square = [(-side, -side), (side, -side), (side, side), (-side, side)]
    laid = wires.layered('square', square, .95, .9, over, crown, closed=True)
    got = wires.solid(trace.Lifted(1.0, straps.dome(6, rise)), laid, fillet=.04, step=.05)
    x = np.array([0, .19, .30, -.30])                      # across the middle of one side, whose top is 1 + rise * (1 - 9/36)
    down = np.tile([0.0, 0, -1], (len(x), 1))
    at, ray, _ = got.ray.intersects_location(np.column_stack([x + side, 0 * x, 0 * x + 9]), down, multiple_hits=False)
    z = at[np.argsort(ray), 2]
    assert abs(z[0] - (1 + rise * .75)) < .03, f'the top lies at {z[0]:.3f}'
    assert z[0] - z[2] > crown and z[0] - z[3] > .8 * crown, f'no step beside the upper wire: {z.round(3)}'
    assert z[0] - z[1] < crown, f'the upper wire is not {over} wide: {z.round(3)}'


def test_a_turned_stem_is_read_back_from_its_photo_without_pixel_rings():
    y = np.linspace(-10, 10, 400)
    r = 1.2 + .004 * y ** 2 + .35 * np.exp(-((y - 4) / .5) ** 2)
    cam = camera.facing((900, 900), .044, (450, 450), (3.0, 12.0), 200.0)
    fine = look.silhouette(cam, seats.manifold_to_trimesh(straps.turned(np.stack([y, r], 1))), 7200)
    photo = np.zeros((900, 900, 4), np.uint8)
    photo[fine.reshape(900, 8, 900, 8).mean((1, 3)) > .5] = 255
    got = straps.read_profile(Image.fromarray(photo), cam, (9, -9), 'left')
    off = got[:, 1] - np.interp(got[:, 0], y, r)
    assert np.abs(off).max() < .03, f'{np.abs(off).max():.3f} mm off'
    sweep = got[got[:, 0] < 1, 1]
    turns = np.sum(np.diff(np.sign(np.diff(sweep))) != 0)
    assert turns <= 3, f'{turns} rings on a plain sweep'


def test_a_near_lens_sees_a_long_piece_upright():
    cam = camera.facing((900, 900), .05, (450, 450), (5.0, 13.0), 150.0)
    px = cam.project(np.array([[0, 0, 0], [0, 12.0, 0], [0, -12.0, 0], [0, 0, 2.0]]))[0]
    assert np.allclose(px[:3, 0], 450) and px[3, 0] > 455 and px[3, 1] > 452, px


if __name__ == '__main__':
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f)]
    for name, fn in tests:
        fn()
        print('ok', name, flush=True)
    print(f'{len(tests)} tests passed')
    sys.exit(0)
