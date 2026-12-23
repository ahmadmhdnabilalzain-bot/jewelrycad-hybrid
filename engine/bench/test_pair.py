"""Checks of bench.pair, the earring side of bench.start. Run from the repository root:

    PYTHONPATH=engine uv run --no-sync python engine/bench/test_pair.py
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import camera, pair, start  # noqa: E402
from cad import heads as H  # noqa: E402
import seats  # noqa: E402
from bench.piece import as_photographed  # noqa: E402

GOLD = (210, 170, 80, 255)


def job(folder: Path, shapes, spec=None) -> Path:
    im = Image.new('RGBA', (900, 500))
    d = ImageDraw.Draw(im)
    for kind, data in shapes:
        getattr(d, kind)(data, fill=GOLD)
    im.save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps({'kind': 'earrings'}))
    if spec is not None:
        (folder / 'elements.yaml').write_text(yaml.safe_dump(spec))
    return folder


def built(folder: Path):
    space = {'__file__': str(folder / 'build.py'), '__name__': 'piece_build'}
    exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
    return space['build'](folder / 'photo.png')


def ring(x, y, rx, ry, n=32):
    return [[round(float(x + rx * np.cos(a)), 1), round(float(y + ry * np.sin(a)), 1)] for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]


SCALE = {'from': [0, 0], 'to': [100, 0], 'mm': 4}                       # 25 px per mm


def studs(extra=()):
    return [{'name': n, 'shape': 'dome', 'points': ring(x, 250, 120, 120), 'height_mm': 3.0} for n, x in (('a', 250), ('b', 650))] + list(extra)


def test_a_pair_is_two_castings_each_with_its_post_and_laid_as_photographed():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [('ellipse', (130, 130, 370, 370)), ('ellipse', (530, 130, 770, 370))],
                     {'scale': SCALE, 'elements': studs()})
        got = start.start(folder)
        assert not got['flat'] and got['regions']['overlap'] > .95, got['regions']
        piece = built(folder)
        bodies = piece.metal.split(only_watertight=False)
        assert piece.order.bodies == 2 and len(bodies) == 2 and all(b.is_watertight for b in bodies)
        assert [n for n, _ in piece.findings] == ['ear post a', 'ear post b'], piece.findings
        for (_, post), body in zip(piece.findings, sorted(bodies, key=lambda b: b.centroid[0])):
            assert post.bounds[0][2] < body.bounds[0][2] - 5                     # the post runs back into the ear
        shown = as_photographed(piece)
        xs = sorted(b.centroid[0] for b in shown.metal.split(only_watertight=False))
        assert abs((xs[1] - xs[0]) - 16) < .5, xs                                # 400 px apart in the photo


def test_the_second_is_a_mirror_only_when_the_photo_shows_a_mirror_pair():
    drop = lambda x, tip: ('polygon', [(x - 80, 120), (x + 80, 120), (x + tip, 400)])
    with tempfile.TemporaryDirectory() as tmp:
        mirrored = start.start(job(Path(tmp), [drop(250, 80), drop(650, -80)], {'scale': SCALE, 'elements': [
            {'name': 'a', 'shape': 'plate', 'thick_mm': 1.5, 'points': [[170, 120], [330, 120], [330, 400]]}]}))
        assert mirrored['mirrored'] and mirrored['regions']['overlap'] > .9, mirrored['regions']
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [drop(250, 80), ('ellipse', (570, 170, 730, 330))])
        got = start.start(folder)
        assert not got['mirrored'] and got['flat']
        text = (folder / 'start.md').read_text()
        assert 'flat draft, no depth' in text and 'overlap' not in text, text


def test_each_earring_has_its_own_tilt():
    with tempfile.TemporaryDirectory() as tmp:                                  # one face on, one turned 60 degrees
        post = ('rectangle', (410, 205, 650, 224))                              # a turned stud shows its post
        folder = job(Path(tmp), [('ellipse', (130, 130, 370, 370)), post, ('ellipse', (581, 130, 719, 370))], {
            'scale': SCALE, 'camera': {'right': {'round': ring(650, 250, 60, 120), 'nearer': [590, 250]}},
            'elements': [{'name': 'a', 'shape': 'plate', 'thick_mm': .8, 'points': ring(250, 250, 120, 120)},
                         {'name': 'b', 'shape': 'plate', 'thick_mm': .8, 'points': ring(650, 250, 69, 120)}]})      # face and wall
        got = start.start(folder)
        assert not got['mirrored'] and got['regions']['overlap'] > .9, got['regions']
        wide = [np.ptp(b.bounds, axis=0)[0] for b in built(folder).metal.split(only_watertight=False)]
        assert min(wide) > 9.1, wide                     # both are 9.6 mm discs: the narrow one is only seen turned


def test_a_lean_and_a_turn_can_be_given_and_nothing_else_is_guessed():
    from bench import pair
    assert pair._tilt({'tilt_deg': [20, -44]}, (900, 500)) == (20.0, -44.0)
    try:
        pair._tilt({'ring': []}, (900, 500))
    except ValueError as e:
        assert 'round' in str(e) and 'tilt_deg' in str(e), e
    else:
        raise AssertionError('an unknown camera mark passed')


def test_stones_seen_are_never_cast_as_metal():
    from bench import pair, stones_on_photo
    found = stones_on_photo.find_stones
    stones_on_photo.find_stones = lambda photo, points: stones_on_photo.Found(
        np.asarray([(250, 250), (650, 250)], float).reshape(-1, 2), np.asarray([30, 30], float), np.ones(2), 'read')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), [('ellipse', (130, 130, 370, 370)), ('ellipse', (530, 130, 770, 370))], {
                'scale': SCALE, 'elements': studs() + [{'name': 'gem', 'shape': 'stones', 'points': ring(250, 250, 60, 60)}]})
            start.start(folder)
            piece = built(folder)
            assert len(piece.metal.split(only_watertight=False)) == 2 and piece.stones
            bead = seats.bead_diameter(piece.stones[0].size_mm[0])              # pave: beads are all that may bite
            for st in piece.stones:
                below, above = bites(piece.metal, st, pair._gem(st))
                assert below <= .02 and above <= .25 * bead + .01, (below, above, bead)
            text = (folder / 'start.md').read_text()
            assert '## Not finished' in text and '2 stones seen' in text, text
    finally:
        stones_on_photo.find_stones = found


def test_a_stone_field_that_reads_nothing_is_reported_not_a_crash():
    from bench import stones_on_photo
    found = stones_on_photo.find_stones
    stones_on_photo.find_stones = lambda photo, points: stones_on_photo.Found(
        np.asarray([], float).reshape(-1, 2), np.asarray([], float), np.ones(0), 'too few edges')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), [('ellipse', (130, 130, 370, 370)), ('ellipse', (530, 130, 770, 370))], {
                'scale': SCALE, 'elements': studs() + [{'name': 'gem', 'shape': 'stones', 'points': ring(250, 250, 60, 60)}]})
            start.start(folder)
            assert 'too few edges' in (folder / 'start.md').read_text()
    finally:
        stones_on_photo.find_stones = found


def test_a_stud_with_a_head_is_the_librarys_claw_setting_not_a_slab():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [('ellipse', (150, 150, 350, 350)), ('ellipse', (550, 150, 750, 350))], {
            'scale': SCALE, 'elements': [{'name': 'gem', 'shape': 'head', 'claws': 4, 'points': ring(250, 250, 89.25, 89.25)},
                                         {'name': 'gem2', 'shape': 'head', 'claws': 4, 'points': ring(650, 250, 89.25, 89.25)}]})
        got = start.start(folder)
        piece = built(folder)
        bodies = piece.metal.split(only_watertight=False)
        assert len(bodies) == 2 and all(b.is_watertight for b in bodies)
        assert [round(st.size_mm[0], 1) for st in piece.stones] == [7.1, 7.1], piece.stones      # 178.5 px at 25 px a mm
        for st in piece.stones:                                             # each stone sits in its own casting
            assert any(np.all(b.bounds[0][:2] < st.position[:2]) and np.all(st.position[:2] < b.bounds[1][:2]) for b in bodies)
        assert bodies[0].volume < .4 * np.prod(np.ptp(bodies[0].bounds, axis=0)), 'open claw work, not a block'
        assert got['regions']['overlap'] > .9, got['regions']                  # the stones are part of what is seen
        assert not got['flat'] and '2 stones set in library claw heads' in (folder / 'start.md').read_text()


def test_a_stud_marked_as_a_bezel_builds_one_casting_each_with_its_post():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [('ellipse', (150, 150, 350, 350)), ('ellipse', (550, 150, 750, 350))], {
            'scale': SCALE, 'elements': [{'name': n, 'shape': 'head', 'setting': 'bezel', 'points': ring(x, 250, 89.25, 89.25)}
                                         for n, x in (('gem', 250), ('gem2', 650))]})
        start.start(folder)
        piece = built(folder)
        bodies = piece.metal.split(only_watertight=False)
        assert len(bodies) == 2 and all(b.is_watertight for b in bodies)
        assert [round(st.size_mm[0], 1) for st in piece.stones] == [7.1, 7.1]
        assert 'basket depth' not in (folder / 'start.md').read_text()


def test_an_unnamed_basket_is_the_one_whose_width_fits_the_drawn_outline():
    for r, basket in ((100, 'deep'), (93, 'open')):                   # between the claws: deep 4.11 mm, open 3.72 mm
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), [('ellipse', (250 - r, 250 - r, 250 + r, 250 + r)), ('ellipse', (650 - r, 250 - r, 650 + r, 250 + r))], {
                'scale': SCALE, 'elements': [{'name': n, 'shape': 'head', 'claws': 4, 'points': ring(x, 250, 89.25, 89.25)}
                                             for n, x in (('gem', 250), ('gem2', 650))]})
            got = start.start(folder)
            assert got['regions']['overlap'] > .9, (r, got['regions'])
            said = (folder / 'start.md').read_text()
            assert f'{basket} basket, the one whose width fits the photo' in said or basket == 'open', (r, said)
            assert ('ASSUMED: an open basket' in said) == (basket == 'open'), (r, said)


def test_claw_count_and_angle_are_read_from_the_tips_marked():
    with tempfile.TemporaryDirectory() as tmp:
        tips = lambda x: [[round(x + 75 * np.cos(a)), round(250 + 75 * np.sin(a))] for a in np.radians([-90, 30, 150])]
        folder = job(Path(tmp), [('ellipse', (170, 170, 330, 330)), ('ellipse', (570, 170, 730, 330))], {
            'scale': SCALE, 'elements': [{'name': 'gem', 'shape': 'head', 'claw_tips': tips(250), 'points': ring(250, 250, 70, 70)},
                                         {'name': 'gem2', 'shape': 'head', 'claw_tips': tips(650), 'points': ring(650, 250, 70, 70)}]})
        start.start(folder)
        piece = built(folder)
        for body, stone in zip(sorted(piece.metal.split(only_watertight=False), key=lambda b: b.bounds[0][0]),
                               sorted(piece.stones, key=lambda s: s.position[0])):
            v = body.vertices - np.array(stone.position)
            top = v[v[:, 2] > v[:, 2].max() - .05]
            got = np.degrees(np.arctan2(top[:, 1], top[:, 0]))
            assert np.all(np.abs((got - 90 + 60) % 120 - 60) < 8), sorted(got.round())      # one claw up, 120 apart


def test_tips_that_are_not_evenly_round_the_stone_are_refused_not_fitted():
    with tempfile.TemporaryDirectory() as tmp:
        tips = lambda x: [[round(x + 75 * np.cos(a)), round(250 + 75 * np.sin(a))] for a in np.radians([-90, -40, 20, 150])]
        folder = job(Path(tmp), [('ellipse', (170, 170, 330, 330)), ('ellipse', (570, 170, 730, 330))], {
            'scale': SCALE, 'elements': [{'name': 'gem', 'shape': 'head', 'claw_tips': tips(250), 'points': ring(250, 250, 70, 70)},
                                         {'name': 'gem2', 'shape': 'head', 'claw_tips': tips(650), 'points': ring(650, 250, 70, 70)}]})
        try:
            start.start(folder)
        except ValueError as e:
            assert 'evenly' in str(e) and 'nearer' in str(e), e
        else:
            raise AssertionError('uneven tips were fitted with even claws')


def test_claw_width_is_read_from_the_photo():
    wide = []
    for px in (20, 40):                                                     # 0.8 and 1.6 mm at 25 px a mm
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), [('ellipse', (150, 150, 350, 350)), ('ellipse', (550, 150, 750, 350))], {
                'scale': SCALE, 'elements': [
                    {'name': f'gem{i}', 'shape': 'head', 'claws': 4, 'claw_px': px, 'points': ring(x, 250, 89, 89)}
                    for i, x in enumerate((250, 650))]})
            start.start(folder)
            body = built(folder).metal.split(only_watertight=False)[0]
            wide.append((float(np.ptp(body.vertices[:, 0])), float(body.volume)))
    assert .15 < wide[1][0] - wide[0][0] < .9 and wide[1][1] > 1.3 * wide[0][1], wide      # diagonal claws: wider and heavier


def test_a_pairs_stone_fields_are_seated_in_both_castings():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        im = Image.new('RGBA', (900, 500))
        d = ImageDraw.Draw(im)
        for left in (150, 550):
            d.rectangle((left, 150, left + 200, 350), fill=(210, 170, 80, 255))
            for x in (left + 50, left + 100, left + 150):
                d.ellipse((x - 16, 234, x + 16, 266), fill=(90, 90, 110, 255))
                for k in range(8):                                # facets, light and dark in turn
                    grey = (245, 135, 215, 100)[k % 4]
                    d.pieslice((x - 13, 237, x + 13, 263), 45 * k, 45 * k + 45, fill=(grey, grey, grey + 8, 255))
        im.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'earrings'}))
        square = lambda x: [[x, 150], [x + 200, 150], [x + 200, 350], [x, 350]]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'scale': SCALE, 'elements': [
            {'name': f'{side}_{what}', 'shape': shape, 'points': pts, **more}
            for side, x in (('l', 150), ('r', 550)) for what, shape, pts, more in (
                ('tile', 'plate', square(x), {'thick_mm': 2.0}),
                ('field', 'stones', [[x + 30, 220], [x + 170, 220], [x + 170, 280], [x + 30, 280]], {}))]}))
        start.start(folder)
        piece = built(folder)
        bodies = sorted(piece.metal.split(only_watertight=False), key=lambda b: b.bounds[0][0])
        assert len(bodies) == 2 and len(piece.stones) == 6, (len(bodies), len(piece.stones))
        for st in piece.stones:                                   # each in the face of its own casting
            body = bodies[int(st.position[0] > 0)]
            assert np.all(st.position[:2] > body.bounds[0][:2]) and np.all(st.position[:2] < body.bounds[1][:2])
            assert abs(st.position[2] - body.bounds[1][2]) < .6, (st.position, body.bounds)
        assert 'set in the body' in (folder / 'start.md').read_text()


def test_basket_depth_is_read_when_marked_and_named_unseen_when_not():
    from bench import camera
    from cad import heads as H
    size, mm = 7.12, .04                                                     # a stone of 178 px at 25 px a mm
    for depth, lean, seen in ((1.6, 50.0, True), (3.2, 50.0, True), (2.4, 25.0, False)):
        with tempfile.TemporaryDirectory() as tmp:
            r = max(np.hypot(*v[:2]) for v in np.asarray(H.claw_head('round', size, size, n_claws=4, base_mm=depth).shape.to_mesh()
                    .vert_properties)[:, :3] if v[2] < -depth + .1)
            elements = []
            for i, x in enumerate((250, 650)):
                cam = camera.facing((900, 500), .04, (x, 250), (lean, 0.0))
                both = cam.project(np.array([[0, r, -depth], [0, -r, -depth]]))[0]
                low = max(both, key=lambda q: np.linalg.norm(q - (x, 250)))
                elements.append({'name': f'gem{i}', 'shape': 'head', 'claws': 4, 'points': ring(x, 250, 89, 89 * np.cos(np.radians(lean))),
                                 'basket_low': low.round(1).tolist()})
            folder = job(Path(tmp), [('ellipse', (150, 150, 350, 350)), ('ellipse', (550, 150, 750, 350))], {
                'scale': SCALE, 'camera': {'left': {'tilt_deg': [lean, 0]}, 'right': {'tilt_deg': [lean, 0]}}, 'elements': elements})
            start.start(folder)
            assert built(folder).metal.is_watertight
            text = (folder / 'start.md').read_text()
            got = [float(t) for t in re.findall(r'basket depth read ([0-9.]+) mm', text)]
            if seen:
                assert len(got) == 2 and max(abs(g - depth) for g in got) < .25, (depth, got)
            else:                                  # too straight on: a small error in the foot's radius doubles
                assert not got and 'basket depth not seen' in text, (got, text)
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), [('ellipse', (170, 170, 330, 330)), ('ellipse', (570, 170, 730, 330))], {
            'scale': SCALE, 'elements': [{'name': f'gem{i}', 'shape': 'head', 'points': ring(x, 250, 70, 70)}
                                         for i, x in enumerate((250, 650))]})
        start.start(folder)
        assert 'basket depth not seen' in (folder / 'start.md').read_text()


def bites(metal: trimesh.Trimesh, stone, gem: trimesh.Trimesh) -> tuple[float, float]:
    """(deepest metal inside the stone below its girdle, deepest above it) in mm; the gem is convex."""
    near = np.linalg.norm(metal.triangles_center - stone.position, axis=1) < stone.size_mm[0]
    pts = np.concatenate([trimesh.sample.sample_surface(metal.submesh([np.flatnonzero(near)], append=True), 120_000,
                                                        seed=0)[0], metal.vertices])
    depth = -np.max(pts @ gem.face_normals.T - np.sum(gem.face_normals * gem.triangles[:, 0], 1), axis=1)
    h = (pts - stone.position) @ stone.direction
    girdle = .5 * .03 * stone.size_mm[0]                                        # half the girdle's own height
    return tuple(float(depth[m].max(initial=0.0)) for m in (h <= girdle, h > girdle))


def test_no_claw_or_bead_stands_above_the_stones_table():
    import manifold3d as m3d
    from bench import camera
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 8, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    for size in (1.0, 1.2, 1.4, 2.0, 4.0):
        seen = [[*cam.project(np.array([[x, 0.0, 1.25]]))[0][0].tolist(), size / .025] for x in (-4.0, 4.0)]
        metal, stones, _, loose = start.seated(body, cam, seen)
        assert not loose and max(start.proud(metal, stones)) <= .01, (size, loose, start.proud(metal, stones))
    st = stones[0]                                                                  # plant the two defects
    top = np.asarray(st.position) + np.asarray(st.direction) * H.gem_solid('round', 4.0, 4.0).bounding_box()[5]
    tip = trimesh.creation.icosphere(2, .2)
    tip.apply_translation(top + [2.0, 0, 0] + np.asarray(st.direction) * .1)                    # 0.3 mm over the table
    assert start.proud(trimesh.util.concatenate([metal, tip]), stones)[0] > .28
    ball = trimesh.creation.icosphere(3, .6)                                        # a 1.2 mm stone cast as metal
    face = trimesh.creation.box((4, 4, 1))
    face.apply_translation((0, 0, -.5))
    pave = dict(shape='round', size_mm=[1.2], position=[0, 0, 0], direction=[0, 0, 1])
    from cad.types import StonePlacement
    one = StonePlacement.__new__(StonePlacement)
    one.__dict__.update(pave)
    assert start.proud(trimesh.util.concatenate([face, ball]), [one])[0] > .3


def test_nothing_is_inside_a_clawed_stone_but_the_tips_bite():
    import manifold3d as m3d
    from bench import camera, pair
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 8, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    for size in (2.0, 4.0):
        seen = [[*cam.project(np.array([[x, 0.0, 1.25]]))[0][0].tolist(), size / .025] for x in (-4.0, 4.0)]
        metal, stones, _, _ = start.seated(body, cam, seen)
        claw = H.claw_head('round', size, size).meta['prong_d']
        for st in stones:
            below, above = bites(metal, st, pair._gem(st))
            assert below <= .02 and above <= .25 * claw + .01, (size, below, above, claw)


def test_camera_marks_the_pair_does_not_read_are_refused_not_ignored():
    for marks in ({'length': {'ends': [[0, 0], [100, 0]], 'mm': 5}}, {'ring': {}}, {'Left': {'tilt_deg': [20, 0]}}):
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), [('ellipse', (170, 170, 330, 330)), ('ellipse', (570, 170, 730, 330))],
                         {'scale': SCALE, 'camera': marks, 'elements': studs()})
            try:
                start.start(folder)
            except ValueError as e:
                assert '`camera:`' in str(e) and 'left' in str(e), e
            else:
                raise AssertionError(marks)


def test_a_studs_basket_is_open_round_the_pavilion_and_its_post_stays_on_the_centre_line():
    from cad import quality
    for width in (3.0, 4.7, 5.5, 7.14):                                  # the blind studs' stones and the drawn ones
        scale = width / 220
        cam = camera.facing((600, 600), scale, (300, 300), (0.0, 0.0))
        ring_ = [[300 + 110 * np.cos(a), 300 + 110 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 24, endpoint=False)]
        metal, stones = pair._head({'name': 'head', 'points': ring_}, cam, scale)
        stone = stones[0]
        pavilion = H.proportions('round', stone.size_mm[0])['pavilion']
        under = stone.position[2] - metal.bounds[0][2]
        assert under < pavilion, (width, under, pavilion)                              # the culet hangs free below the rails
        cast, post = pair._posted(metal, 18, stones)
        assert cast.is_watertight and len(cast.split(only_watertight=False)) == 1, width
        axis = post.vertices[:, :2].max(0) / 2 + post.vertices[:, :2].min(0) / 2
        assert np.abs(axis - stone.position[:2]).max() < .1, (width, axis)
        culet = np.array(stone.position) - (0, 0, pavilion)
        clear = np.linalg.norm(trimesh.sample.sample_surface(cast, 60000, seed=1)[0] - culet, axis=1).min()
        assert clear >= .2 - .02, (width, clear)
        rows = quality.stone_checks(pair._manifold(cast), stones)['rows']
        assert not rows[0]['problems'], (width, rows[0]['problems'])
        deep, _ = pair._head({'name': 'head', 'points': ring_, 'basket': 'deep'}, cam, scale)
        assert stone.position[2] - deep.bounds[0][2] > pavilion + .2, width
    try:
        pair._head({'name': 'head', 'points': ring_, 'basket': 'cup'}, cam, scale)
    except ValueError as e:
        assert 'open' in str(e) and 'deep' in str(e), e
    else:
        raise AssertionError('an unknown basket was taken')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
