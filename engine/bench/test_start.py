"""bench.start: from a photo and an order to a first build.py whose solids lie on the outlines.

    uv run --no-sync python engine/bench/test_start.py          # no Blender, under a minute
"""
from __future__ import annotations

import inspect
import json
import re
import sys
import tempfile
from types import SimpleNamespace
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageDraw
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from scipy import ndimage as ndi
from skimage.measure import find_contours

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, fit_photo, start, stones_on_photo  # noqa: E402
from bench.bail import check_bail  # noqa: E402


def job(folder: Path, order: dict) -> Path:
    """A cut-out photo of a flat ring, 400 px across with a 300 px hole, and a round boss above it."""
    im = Image.new('RGBA', (600, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((100, 200, 500, 600), fill=(210, 170, 80, 255))
    d.ellipse((150, 250, 450, 550), fill=(0, 0, 0, 0))
    d.ellipse((240, 130, 360, 250), fill=(210, 170, 80, 255))
    im.save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps({'karat': '18k'} | order))
    return folder


def loaded(folder: Path) -> dict:
    space = {'__file__': str(folder / 'build.py'), '__name__': 'piece_build'}
    exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
    return space


def run_build(folder: Path):
    return loaded(folder)['build'](folder / 'photo.png')


def test_a_first_run_writes_a_build_that_lies_on_the_outline():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        got = start.start(folder)
        assert abs(got['mm_per_px'] - 17.0 / 300) < .001 and 'camera' in got['question'], got   # sized, camera still to mark
        for name in ('build.py', 'start.md', 'start.png', 'elements.yaml', 'cutout.png'):
            assert (folder / name).is_file(), name
        assert got['regions']['overlap'] > .93, got['regions']
        piece = run_build(folder)
        assert piece.metal.is_watertight and np.ptp(piece.metal.bounds, axis=0)[0] - 400 * 17 / 300 < .5 and np.ptp(piece.metal.bounds, axis=0)[0] - 400 * 17 / 300 > -.5


def test_elements_become_named_parts_each_on_its_own_outline():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        ring = [[300 + 175 * np.cos(a), 400 + 175 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 40)]
        boss = [[300 + 60 * np.cos(a), 190 + 60 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 30)]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'band', 'shape': 'wire', 'points': np.round(ring, 1).tolist(), 'width_px': 50},
            {'name': 'boss', 'shape': 'dome', 'points': np.round(boss, 1).tolist(), 'height_mm': 2.0}]}))
        got = start.start(folder)
        assert [p['name'] for p in got['parts']] == ['band', 'boss']
        assert got['regions']['overlap'] > .93 and got['regions']['worst_mm'] < .6, got['regions']
        text = (folder / 'build.py').read_text()
        assert 'def part_band' in text and 'def part_boss' in text and "Part('boss'" in text


def test_without_any_dimension_the_question_comes_first():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        got = start.start(folder)
        assert 'dimension' in got['question']
        assert (folder / 'start.md').read_text().split('\n')[2].startswith('**Ask first')


def test_an_edited_build_is_not_overwritten_and_a_bad_element_is_named():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        start.start(folder)
        (folder / 'build.py').write_text((folder / 'build.py').read_text() + '\n# my work\n')
        got = start.start(folder)
        assert '# my work' in (folder / 'build.py').read_text() and got['build'] == 'build.new.py'
        (folder / 'elements.yaml').write_text('elements:\n  - {name: x, shape: cube, points: [[1, 1], [2, 2], [3, 1]]}\n')
        try:
            start.start(folder)
        except ValueError as e:
            assert 'cube' in str(e) and 'x' in str(e), e
        else:
            raise AssertionError('an unknown shape was taken')


def test_a_field_of_stones_is_asked_about_until_it_is_marked_by_hand():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        im = Image.open(folder / 'photo.png')
        d = ImageDraw.Draw(im)
        centres = [(270 + 30 * i, 175 + 30 * j) for i in range(3) for j in range(2)]
        for x, y in centres:                                  # a round stone: a dark rim, a bright table, a glint
            d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(90, 90, 110, 255))
            for k in range(8):                                # its facets: light and dark in turn
                grey = (245, 135, 215, 100)[k % 4]
                d.pieslice((x - 10, y - 10, x + 10, y + 10), 45 * k, 45 * k + 45, fill=(grey, grey, grey + 8, 255))
        im.save(folder / 'photo.png')
        field = {'name': 'field', 'shape': 'stones', 'points': [[252, 157], [348, 157], [348, 223], [252, 223]]}
        boss = {'name': 'boss', 'shape': 'dome', 'points': [[240, 130], [360, 130], [360, 250], [240, 250]]}
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [field, boss]}))
        assert start.start(folder)['parts'][0]['args']['stones'] == []      # the automatic finder is not trusted: never used
        assert '**Decide and write down: field: polished beads or stones?**' in (folder / 'start.md').read_text()
        marked = [[[x - 13, y], [x + 13, y]] for x, y in centres]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [dict(field, marked=marked), boss]}))
        got = start.start(folder)
        stones = got['parts'][0]['args']['stones']
        assert [(x, y) for x, y, _ in stones] == centres, stones
        assert '6 stones' in (folder / 'start.md').read_text() and "material='white'" in (folder / 'build.py').read_text()
        assert run_build(folder).metal.is_watertight


def test_stones_marked_by_hand_are_taken_as_marked():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        field = [[252, 157], [348, 157], [348, 223], [252, 223]]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'field', 'shape': 'stones', 'points': field, 'marked': [[[260, 190], [290, 190]]]}]}))
        part = start.start(folder)['parts'][0]
        assert 'by hand' in part['read'], part
        assert '**Ask the customer: field: Do you already have the stones? If so, which sizes?**' in (folder / 'start.md').read_text()
        assert "remarks=('field: stones to buy: 1 x " in (folder / 'build.py').read_text()


def test_beads_or_stones_is_asked_by_name_until_it_is_answered():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        im = Image.open(folder / 'photo.png')
        d = ImageDraw.Draw(im)
        for x, y in [(270 + 30 * i, 175 + 30 * j) for i in range(3) for j in range(2)]:     # polished balls
            for k in range(13, 0, -1):
                grey = 100 + 11 * (13 - k)
                d.ellipse((x - k, y - k, x + k, y + k), fill=(grey, grey, grey + 6, 255))
        im.save(folder / 'photo.png')
        boss = {'name': 'boss', 'shape': 'dome', 'points': [[240, 130], [360, 130], [360, 250], [240, 250]]}
        field = {'name': 'halo', 'shape': 'stones', 'points': [[252, 157], [348, 157], [348, 223], [252, 223]]}
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [field, boss]}))
        start.start(folder)
        assert '**Decide and write down: halo: polished beads or stones?**' in (folder / 'start.md').read_text()
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [dict(field, beads=True), boss]}))
        part = start.start(folder)['parts'][0]
        assert 'Decide and write down' not in (folder / 'start.md').read_text() and 'polished beads' in part['read']


def shot(folder: Path, order: dict, cam, solids) -> Path:
    """A cut-out photo of `solids` through `cam`."""
    have = np.logical_or.reduce([fit_photo.shadow(cam, m, cam.width) for m in solids])
    Image.fromarray(np.where(have[..., None], np.uint8([210, 170, 80, 255]), np.uint8(0))).save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps({'karat': '18k'} | order))
    return folder


def test_a_turned_ring_gets_its_camera_and_stands_round_the_finger():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        see = Rotation.from_euler('x', 25, degrees=True).as_matrix() @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
        cam = camera.Camera(see, 200.0, 200.0 * 30, 450, 500, 900, 1000)      # through the hole, leaning 25 degrees
        band = start.hoop([3, 0, 0, 1.5, 0, 0, .3], 8.5)
        head = trimesh.creation.box((8, 4, 3), trimesh.transformations.translation_matrix((0, 0, 11.3)))
        shot(folder, {'kind': 'ring', 'inner_diameter_mm': 17.0}, cam, [band, head])
        px = lambda pts: np.round(cam.project(np.array(pts, float))[0], 1).tolist()
        foot, top = px([[0, 0, 10], [0, 0, 12.8]])
        corners = np.array(px(head.vertices))
        seen = corners[ConvexHull(corners).vertices].tolist()
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'ring': {'head_foot': foot, 'head_top': top, 'ignore': [[*np.min(px(head.vertices), 0).tolist(),
                                                                                *np.max(px(head.vertices), 0).tolist()]]}},
            'elements': [{'name': 'band', 'shape': 'hoop'},
                         {'name': 'head', 'shape': 'plate', 'thick_mm': 3.0,
                          'points': seen}]}))                          # its outline as the photo shows it, walls and all
        got = start.start(folder)
        assert got['question'] is None and got['regions']['overlap'] > .9, (got['question'], got['regions'])
        piece = run_build(folder)
        radius = np.hypot(piece.metal.vertices[:, 0], piece.metal.vertices[:, 2])
        assert abs(radius.min() - 8.5) < .1, radius.min()                     # the ordered finger size
        assert piece.metal.vertices[:, 2].max() > 10.5                        # the head on top, not in the photo's plane
        assert abs(np.ptp(loaded(folder)['part_head'](None).bounds, axis=0)[0] - 8) < 1.0


def test_a_head_inside_the_round_takes_the_band_out_and_holds_it():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        see = Rotation.from_euler('x', 25, degrees=True).as_matrix() @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
        cam = camera.Camera(see, 200.0, 200.0 * 30, 450, 500, 900, 1000)
        band = start.hoop([3, 0, 0, 1.5, 0, 0, .3], 8.5)
        head = trimesh.creation.box((9, 3, 2), trimesh.transformations.translation_matrix((0, 0, 8.3)))   # top at 9.3, band's at 10
        cut = band.difference(trimesh.creation.box((8, 20, 10), trimesh.transformations.translation_matrix((0, 0, 12.5))))
        shot(folder, {'kind': 'ring', 'inner_diameter_mm': 17.0}, cam, [cut, head])
        px = lambda pts: np.round(cam.project(np.array(pts, float))[0], 1).tolist()
        foot, top = px([[0, 0, 8.3], [0, 0, 9.3]])
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'ring': {'head_foot': foot, 'head_top': top, 'ignore': [[*np.min(px(head.vertices), 0).tolist(),
                                                                                *np.max(px(head.vertices), 0).tolist()]]}},
            'elements': [{'name': 'band', 'shape': 'hoop'},
                         {'name': 'head', 'shape': 'plate', 'thick_mm': 3.0,
                          'points': px([[-4.5, 0, 7.3], [4.5, 0, 7.3], [4.5, 0, 9.3], [-4.5, 0, 9.3]])}]}))
        got = start.start(folder)
        piece = run_build(folder)
        v = piece.metal.vertices
        assert v[np.abs(v[:, 0]) < 3, 2].max() < 9.7, v[np.abs(v[:, 0]) < 3, 2].max()      # no band over the head
        assert len(piece.metal.split(only_watertight=False)) == 1 and piece.metal.is_watertight, got


def test_a_turned_brooch_is_measured_through_a_marked_stone():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        cam = camera.facing((900, 900), .05, (450, 450), tilt_deg=(35.0, 0.0))
        plate = trimesh.creation.box((30, 20, 1.2))
        shot(folder, {'kind': 'brooch'}, cam, [plate])
        ring = [[4 * np.cos(a), 4 * np.sin(a), .6] for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
        px = lambda pts: np.round(cam.project(np.array(pts, float))[0], 1).tolist()
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'stone': {'outline': px(ring), 'mm': 8.0, 'nearer': px([[0, -9, .6]])[0]}},
            'elements': [{'name': 'body', 'shape': 'plate',
                          'points': px([[-15, -10, 0], [15, -10, 0], [15, 10, 0], [-15, 10, 0]])}]}))
        got = start.start(folder)
        assert got['question'] is None, got['question']
        size = np.ptp(run_build(folder).metal.bounds, axis=0)
        assert abs(size[0] - 30) < 1 and abs(size[1] - 20) < 1, size          # face-on it would read 20 mm as 16


def test_the_live_bench_builds_a_started_piece():
    from bench import live
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        start.start(folder)
        made = live.build(str(folder / 'build.py'), str(folder / 'cutout.png'), str(folder / 'live'))
        assert made['changed'] == ['body'], made


def test_bases_on_one_plane_join_into_one_closed_body():
    # a boss and a plate of one real reading (Met 451447, CC0): their union doubled a point, and a vertex merge tore it open
    cam = camera.Camera(np.array([[0.9991888454818482, -0.030461239403572524, -0.02633939936007823],
                                  [0.016100482710729613, 0.9017092032775056, -0.4320431543042054],
                                  [0.03691104876771921, 0.431268623503547, 0.9014682184415725]]),
                        148.07417269582706, 1657.3776426621193, 826.5147794631629, 571.0414140711546, 1586, 1270)
    boss = [[767, 946], [763, 974], [752, 999], [736, 1021], [714, 1038], [688, 1048], [661, 1052], [633, 1048], [608, 1038],
            [586, 1021], [569, 999], [559, 974], [555, 946], [559, 919], [569, 893], [586, 872], [608, 855], [633, 844],
            [661, 841], [688, 844], [714, 855], [736, 872], [752, 893], [763, 919]]
    m = start.join([start.solid('dome', boss, cam, ('top', 44.775), height_mm=8),
                    start.solid('plate', [[542, 708], [1057, 708], [1057, 893], [542, 893]], cam, ('top', 44.775), thick_mm=5)])
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1


def test_the_ids_the_template_shows_are_real():
    from bench import vocabulary
    shown = [i for line in re.findall(r'vocabulary: \[([^\]]*)\]', start.TEMPLATE) for i in line.split(', ')]
    assert shown and set(shown) <= set(vocabulary.parts()), shown


def test_on_a_slant_a_deep_plate_stays_inside_the_outline_it_was_traced_from():
    """The traced outline already shows the walls: depth drawn again beyond it was the largest miss on the rings."""
    a = np.radians(45)
    cam = camera.Camera(np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]), 150.0, 1500.0,
                        400.0, 300.0, 800, 600)
    outline = [[300, 220], [500, 220], [500, 380], [300, 380]]
    for plane in (('top', 0.0), ('side', 0.0)):
        shadow = fit_photo.shadow(cam, start.solid('plate', outline, cam, plane, thick_mm=3), 800)
        ys, xs = np.nonzero(shadow)
        assert xs.min() >= 297 and xs.max() <= 503 and ys.min() >= 217 and ys.max() <= 383, (plane, xs.min(), xs.max(), ys.min(), ys.max())
        assert shadow[220:380, 300:500].mean() > .97, plane


def test_parts_that_do_not_touch_are_welded_and_the_weld_is_told():
    a = trimesh.creation.box((4, 4, 1))
    b = trimesh.creation.box((4, 4, 1), trimesh.transformations.translation_matrix((6, 0, .8)))
    gaps = []
    m = start.join([a, b], gaps)
    assert m.is_watertight and len(m.split(only_watertight=False)) == 1
    assert len(gaps) == 1 and 1.9 < gaps[0] < 2.3, gaps
    assert len(start.join([a, b], weld=False).split(only_watertight=False)) == 2          # a pair stays two


def test_a_camera_under_the_gate_is_not_built_on():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        im = Image.new('RGBA', (600, 600))
        d = ImageDraw.Draw(im)
        d.rectangle((100, 150, 500, 450), fill=(210, 170, 80, 255))         # a square frame: no round band fits it
        d.rectangle((160, 210, 440, 390), fill=(0, 0, 0, 0))
        im.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'ring', 'karat': '18k', 'inner_diameter_mm': 17.0}))
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'ring': {'head_foot': [300, 200], 'head_top': [300, 160]}},
            'elements': [{'name': 'band', 'shape': 'hoop'}]}))
        try:
            start.start(folder)
        except ValueError as e:                             # refused with the reason: no flat stand-in is handed over
            assert 'BELOW 0.95' in str(e) and 'camera.png' in str(e), e
            assert all(k in str(e) for k in ('ignore', 'head_foot', 'inner_px', 'outer_px', 'another photo')), e
        else:
            raise AssertionError('built on a camera under its limit')
        assert (folder / 'camera.png').is_file() and not (folder / 'build.py').is_file()


def test_a_plate_takes_its_openings_from_the_photo_and_openwork_is_as_deep_as_its_strokes():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        im = Image.new('RGBA', (600, 600))
        d = ImageDraw.Draw(im)
        d.rectangle((100, 100, 499, 499), fill=(210, 170, 80, 255))
        for x, y in ((120, 120), (310, 120), (120, 310), (310, 310)):
            d.rectangle((x, y, x + 169, y + 169), fill=(0, 0, 0, 0))             # four windows, bars of 20 px
        im.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'brooch', 'karat': '18k'}))
        outline = [[100, 100], [500, 100], [500, 500], [100, 500]]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'scale': {'from': [100, 100], 'to': [500, 100], 'mm': 16},
                                                              'elements': [{'name': 'grid', 'shape': 'plate', 'points': outline}]}))
        got = start.start(folder)                                                 # 20 px = 0.8 mm
        assert got['parts'][0]['read'].startswith('4 openings'), got['parts'][0]
        assert got['regions']['overlap'] > .9, got['regions']
        deep = np.ptp(run_build(folder).metal.bounds, axis=0)[2]
        assert .6 < deep < 1.0, deep                                              # the bars' width, not THICK_MM
        # openings the reader already traced are not cut twice, which would fill them
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [{
            'name': 'grid', 'shape': 'plate', 'points': outline, 'thick_mm': 1.2,
            'holes': [[[x, y], [x + 170, y], [x + 170, y + 170], [x, y + 170]] for x in (120, 310) for y in (120, 310)]}]}))
        again = start.start(folder)
        assert again['regions']['overlap'] > .9 and not again['parts'][0].get('read'), again


def test_marked_stones_get_their_places_on_the_plane_for_the_pitch():
    cut = Image.new('RGBA', (400, 400), (200, 200, 200, 255))
    spec = {'elements': [{'name': 'row', 'shape': 'stones', 'points': [[100, 100], [300, 100], [300, 300], [100, 300]],
                          'marked': [[[180, y], [220, y]] for y in (170, 200, 230)]}]}
    seen = start._parts_of(spec, cut, 20.0, lambda px: px * [1, 2075 / 30000])[0]['args']['stones']
    assert [round(d) for *_, d in seen] == [40, 40, 40], seen


def test_a_pendant_hangs_from_a_library_loop_at_its_top_and_says_where():
    body = {'name': 'body', 'shape': 'plate', 'thick_mm': 1.2,
            'points': [[round(float(300 + 120 * np.cos(a)), 1), round(float(400 + 120 * np.sin(a)), 1)]
                       for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]}
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant', 'chain_width_mm': 1.2})
        im = Image.new('RGBA', (600, 700))                          # a solid disc, not the ring of `job`
        ImageDraw.Draw(im).ellipse((180, 280, 420, 520), fill=(210, 170, 80, 255))
        im.save(folder / 'photo.png')
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [body]}))
        got = start.start(folder)
        assert [p['name'] for p in got['parts']] == ['body', 'bail'], got['parts']
        piece = run_build(folder)
        assert piece.metal.is_watertight and len(piece.metal.split(only_watertight=False)) == 1
        assert check_bail(piece.metal, piece.order.bail) == [], check_bail(piece.metal, piece.order.bail)
        assert piece.order.bail.chain_mm == 1.2
    with tempfile.TemporaryDirectory() as tmp:                      # one drawn by the agent: none is added
        folder = job(Path(tmp), {'kind': 'pendant'})
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'bail': 'none', 'elements': [body]}))
        assert [p['name'] for p in start.start(folder)['parts']] == ['body']


def test_an_oval_bangle_is_swept_at_the_lean_its_middle_line_shows():
    with tempfile.TemporaryDirectory() as tmp:
        cam = camera.facing((900, 500), .1, (450, 250), (14.0, 0.0))
        ring = start.oval([58.0, 58.0 * .85], 6.0)
        have = fit_photo.shadow(cam, ring, 900)
        folder = Path(tmp)
        im = Image.new('RGBA', (900, 500))
        im.paste((210, 170, 80, 255), (0, 0), Image.fromarray((have * 255).astype(np.uint8)))
        im.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'bracelet', 'karat': '18k', 'bangle': True, 'inner_diameter_mm': 58.0}))
        t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        middle = np.stack([32 * np.cos(t), np.zeros_like(t), (58 * .85 / 2 + 3) * np.sin(t)], 1)
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'band', 'shape': 'oval', 'points': np.round(cam.project(middle)[0], 1).tolist(), 'width_px': 60}]}))
        got = start.start(folder)
        assert not got['flat'] and got['regions']['overlap'] > .93, got['regions']
        piece = run_build(folder)
        size = np.ptp(piece.metal.bounds, axis=0)
        assert piece.metal.is_watertight and len(piece.metal.split(only_watertight=False)) == 1
        assert abs(size[0] - 70) < 1.5 and abs(size[1] - 6) < .5 and abs(size[2] - (58 * .85 + 12)) < 1.5, size
        lean = np.degrees(np.arcsin(piece.camera.towards_viewer[1]))
        assert abs(lean - 14) < 3, lean
        assert 'ASSUMED' in (folder / 'start.md').read_text()           # the inner oval's ratio was not given


def test_a_dome_with_windows_is_an_open_shell_and_a_solid_one_says_so():
    circle = lambda x, y, r: [[round(float(x + r * np.cos(a)), 1), round(float(y + r * np.sin(a)), 1)]
                              for a in np.linspace(0, 2 * np.pi, 32, endpoint=False)]
    cam = camera.facing((600, 600), .05, (300, 300))
    solid = start.solid('dome', circle(300, 300, 160), cam, height_mm=3.0)
    open_ = start.solid('dome', circle(300, 300, 160), cam, height_mm=3.0,
                        holes=[circle(240, 300, 40), circle(360, 300, 40)])
    assert open_.is_watertight and len(open_.split(only_watertight=False)) == 1
    assert open_.volume < .5 * solid.volume, (open_.volume, solid.volume)
    have = fit_photo.shadow(cam, open_, 600)
    assert not have[300, 240] and not have[300, 360] and have[300, 300]
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'head', 'shape': 'dome', 'points': circle(300, 400, 150)}]}))
        start.start(folder)
        text = (folder / 'start.md').read_text()
        assert '## Not finished' in text and 'head: a solid dome' in text and 'ASSUMED' in text and '`scale:`' in text, text


def test_an_element_on_the_band_is_seated_where_the_photo_shows_it():
    with tempfile.TemporaryDirectory() as tmp:
        cam = camera.facing((900, 500), .1, (450, 250), (14.0, 0.0))
        band = start.oval([58.0, 58.0 * .85], 6.0)
        at = 58 * .85 / 2 + 6                                    # the front of the tube; a box 8 x 8 mm, 14 mm off middle
        z = at - 6 * (14 / 32) ** 2                              # near enough the oval's surface there
        box = [[14 + dx, dy, z] for dx, dy in ((-4, -4), (4, -4), (4, 4), (-4, 4))]
        have = fit_photo.shadow(cam, band, 900)
        im = Image.new('RGBA', (900, 500))
        im.paste((210, 170, 80, 255), (0, 0), Image.fromarray((have * 255).astype(np.uint8)))
        outline = np.round(cam.project(np.array(box, float))[0], 1).tolist()
        ImageDraw.Draw(im).polygon([tuple(q) for q in outline], fill=(210, 170, 80, 255))
        folder = Path(tmp)
        im.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'bracelet', 'karat': '18k', 'bangle': True, 'inner_diameter_mm': 58.0}))
        t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        middle = np.stack([32 * np.cos(t), np.zeros_like(t), (58 * .85 / 2 + 3) * np.sin(t)], 1)
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'band', 'shape': 'oval', 'points': np.round(cam.project(middle)[0], 1).tolist(), 'width_px': 60},
            {'name': 'box', 'shape': 'plate', 'on': 'band', 'points': outline, 'thick_mm': 2.0}]}))
        got = start.start(folder)
        assert got['regions']['overlap'] > .93, got['regions']
        piece = run_build(folder)
        assert piece.metal.is_watertight and len(piece.metal.split(only_watertight=False)) == 1
        mid = loaded(folder)['part_box'](None).bounds.mean(0)
        assert abs(mid[0] - 14) < 1.5 and 27 < mid[2] < 33, mid          # on the front of the band, not in its middle
        assert 'weld' not in (folder / 'start.md').read_text()


def test_on_band_needs_a_band():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'box', 'shape': 'plate', 'on': 'band', 'points': [[0, 0], [9, 0], [9, 9]]}]}))
        try:
            start.start(folder)
        except ValueError as e:
            assert 'band' in str(e), e
        else:
            raise AssertionError('placed on a band that is not there')


def test_on_a_round_band_an_element_stands_on_its_outside_at_the_angle_seen():
    cam = camera.facing((900, 900), .05, (450, 450))                  # looking down the z axis, the finger axis upright
    a, r = np.radians(35.0), 11.0
    spot = np.array([r * np.sin(a), 1.0, r * np.cos(a)])
    along = np.array([np.cos(a), 0.0, -np.sin(a)])
    box = [spot + along * u + np.array([0.0, v, 0.0]) for u, v in ((-2, -2), (2, -2), (2, 2), (-2, 2))]
    made = start.on_band(cam.project(np.array(box))[0], cam, dict(r_mm=r, width_mm=5.0, deep_mm=2.0), 1.5)
    mid = made.bounds.mean(0)
    assert made.is_watertight and np.linalg.norm(mid - (spot + np.array([np.sin(a), 0, np.cos(a)]) * .25)) < .5, mid
    assert abs(np.ptp(made.vertices @ along) - 4) < .2 and abs(np.ptp(made.vertices[:, 1]) - 4) < .2


def test_the_lean_is_read_from_a_loop_of_wire_seen_in_the_photo():
    from cad.pendants import torus
    for lean in (35.0, -25.0):
        cam = camera.facing((900, 900), .03, (450, 450), (lean, 0.0))
        loop = torus(4.0, 1.2, 'Z', (0.0, 0.0, 0.0))
        m = trimesh.Trimesh(loop.to_mesh().vert_properties[:, :3], loop.to_mesh().tri_verts)
        have = fit_photo.shadow(cam, m, 900)
        rims = [max(find_contours(np.pad(part, 1).astype(float), .5), key=len)[::6, ::-1] - 1
                for part in (ndi.binary_fill_holes(have), ndi.binary_fill_holes(have) & ~have)]
        got = start.lean_from_loop(rims[0], rims[1])
        assert abs(got - abs(lean)) < 5, (lean, got)
    folder_marks = {'loop': {'outer': rims[0].tolist(), 'inner': rims[1].tolist(), 'seen_from': 'below'},
                    'length': {'ends': [[0, 450], [900, 450]], 'mm': 27.0}}
    made, note = start.camera_of_marks({'kind': 'pendant'}, folder_marks, have)
    assert abs(np.degrees(np.arcsin(made.towards_viewer[1])) + 25) < 5 and 'tilted' in note, (made.towards_viewer, note)


def test_a_loop_marked_on_the_photo_gives_the_bail_its_size():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        ell = lambda cx, cy, r: np.stack([cx + r * np.cos(t), cy + r * .8 * np.sin(t)], 1).round(2).tolist()
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'loop': {'outer': ell(300, 150, 80), 'inner': ell(300, 150, 50), 'seen_from': 'above'},
                       'length': {'ends': [[100, 400], [500, 400]], 'mm': 16.0}},          # 25 px a mm
            'elements': [{'name': 'body', 'shape': 'dome', 'height_mm': 2.0,
                          'points': np.stack([300 + 180 * np.cos(t), 400 + 190 * np.sin(t)], 1).round().tolist()}]}))
        start.start(folder)
        piece = run_build(folder)
        loop = loaded(folder)['part_bail'](None)
        assert abs(np.ptp(loop.vertices[:, 0]) - 6.4) < .25, np.ptp(loop.vertices[:, 0])     # 160 px across outside
        assert piece.metal.is_watertight and len(piece.metal.split(only_watertight=False)) == 1


def test_read_stones_become_seats_and_the_ones_not_held_are_counted():
    import manifold3d as m3d
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 6, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    px = lambda at, d: [*cam.project(np.array([at], float))[0][0].tolist(), d / .025]
    at = [[x, 0.0, 1.25] for x in (-3.0, -1.5, 0.0, 1.5, 3.0)]
    metal, stones, missed, loose = start.seated(body, cam, [px(q, 1.3) for q in at] + [[20.0, 20.0, 60.0]], 18)    # the last: off it
    assert len(stones) == 5 and missed == [[20.0, 20.0]] and loose == [], (len(stones), missed, loose)
    for st, q in zip(stones, at):
        assert np.linalg.norm(np.array(st.position) - q) < .2 and abs(st.size_mm[0] - 1.3) < .05, (st.position, st.size_mm)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1 and metal.volume < body.volume


def test_a_cup_rises_under_a_stone_seen_just_past_the_body():
    import manifold3d as m3d
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 6, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    px = lambda at: [*cam.project(np.array([at], float))[0][0].tolist(), 1.3 / .025]
    near, far = [0.0, 3.6, 1.25], [4.0, 6.0, 1.25]                                   # 0.6 and 3 mm past the edge
    metal, stones, missed, loose = start.seated(body, cam, [px(near), px(far)], 18)
    assert len(stones) == 1 and len(missed) == 1 and np.allclose(missed[0], px(far)[:2], atol=.1) and loose == [], (len(stones), missed, loose)
    seen = cam.project(np.array([stones[0].position]))[0][0]
    assert np.linalg.norm(seen - px(near)[:2]) < 6, (seen, px(near)[:2])                    # where the photo shows it
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1


def test_a_stone_too_small_for_a_bead_seat_is_set_at_the_smallest_one_and_held():
    import manifold3d as m3d
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 6, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    seen = [[*cam.project(np.array([[x, 0.0, 1.25]]))[0][0].tolist(), .5 / .025] for x in (-2.0, 2.0)]
    metal, stones, missed, loose = start.seated(body, cam, seen, 18)
    assert [s.size_mm[0] for s in stones] == [start.BEAD_STONE_MIN_MM] * 2 and missed == [] and loose == [], (stones, missed, loose)


def test_stones_too_small_to_be_set_by_hand_are_named_as_a_doubtful_reading():
    parts = [{'name': 'cluster', 'shape': 'stones', 'args': {'stones': [[0, 0, 1], [9, 9, 1], [5, 5, 1]]}}]
    sized = lambda *mm: [SimpleNamespace(size_mm=(m,)) for m in mm]
    said = '\n'.join(start.unfinished(parts, 'ring', setting=(sized(.6, .7, 1.1), [], [])))
    assert '2 of them are under 0.8 mm' in said and 'beads' in said, said
    assert 'under 0.8 mm' not in '\n'.join(start.unfinished(parts, 'ring', setting=(sized(1.0, 1.1, 1.1), [], [])))


def test_crowded_stones_move_apart_at_most_a_tenth_each_and_none_is_dropped():
    import manifold3d as m3d
    cam = camera.facing((800, 400), .025, (400, 200), (0.0, 0.0))
    slab = m3d.Manifold.cube((16, 6, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    at = lambda x: [*cam.project(np.array([[x, -3.0, 0.0]]))[0][0].tolist(), 1.0 / .025]     # the face toward the lens
    _, stones, missed, _ = start.seated(body, cam, [at(-.43), at(.43), at(4.0), at(4.4)], 18)
    x = [s.position[0] for s in stones]
    assert len(stones) == 4 and missed == []
    assert abs((x[1] - x[0]) - 1.0) < .02, x                                     # .86 apart: each gives way .07
    assert abs((x[3] - x[2]) - .6) < .02, x                                      # .4 apart: .1 each, no more


def test_marked_stones_are_checked_against_the_marked_beads():
    stones = [[100, 100, 60], [200, 100, 60]]
    beads = [[60, 100], [100, 60], [100, 140], [150, 100], [240, 100]]              # the right one has only two
    said = start.beads_of(stones, beads)
    assert said == '2 stones and 5 beads marked; fewer than 3 beads round the stone at [200, 100]: a bead taken for a stone, or a bead not marked'
    assert start.beads_of(stones[:1], beads) == '1 stones and 5 beads marked, 3 or more beads round each'


def test_stones_the_finder_reads_too_small_to_set_are_not_placed_and_are_asked_to_be_marked():
    parts = [{'name': 'cluster', 'shape': 'stones', 'args': {'stones': [[10, 10, 20], [40, 10, 22], [70, 10, 40]]}, 'found': True},
             {'name': 'marked', 'shape': 'stones', 'args': {'stones': [[10, 90, 20]]}},
             {'name': 'row', 'shape': 'stones', 'args': {'stones': [[10, 50, 40], [60, 50, 42]]}, 'found': True}]
    start.doubt_the_finder(parts, px_per_mm=40.0)                                  # 0.55 mm; marked stands; 1.0 mm
    assert parts[0]['args']['stones'] == [] and parts[0]['read'].startswith('doubtful, mark by hand'), parts[0]
    assert 'beads' in parts[0]['read'] and len(parts[1]['args']['stones']) == 1 and len(parts[2]['args']['stones']) == 2


def test_small_stones_marked_on_the_photo_are_never_taken_for_the_finders():
    """The finder is no longer called, so every read stone was marked by hand and none is dropped as doubtful. A small one is
    raised to the smallest sold size, 0.8 mm, and its width rounded to 0.1 px can then read a hair under it."""
    spec = {'elements': [{'name': 'field', 'shape': 'stones', 'points': [[100, 100], [300, 100], [300, 300], [100, 300]],
                          'marked': [[[x, 200], [x + 10, 200]] for x in (180, 200, 220)]}]}
    cut = Image.new('RGBA', (400, 400), (200, 200, 200, 255))
    parts = start._parts_of(spec, cut, 17.53, lambda px: px)          # 0.8 mm is 14.02 px here, kept as 14.0
    start.doubt_the_finder(parts, 17.53)
    assert len(parts[0]['args']['stones']) == 3 and 'doubtful' not in parts[0]['read'], parts[0]


def test_start_seats_nothing_the_finder_would_read():
    """An unmarked field is asked about, never read by the automatic finder: a call to it fails the draft."""
    def finder(photo, points):
        raise AssertionError('the draft called the automatic finder')
    found, stones_on_photo.find_stones = stones_on_photo.find_stones, finder
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
            ring = [[300 + 175 * np.cos(a), 400 + 175 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 40)]
            (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
                {'name': 'band', 'shape': 'wire', 'points': np.round(ring, 1).tolist(), 'width_px': 50},
                {'name': 'gems', 'shape': 'stones', 'points': [[260, 170], [340, 170], [340, 210], [260, 210]]}]}))
            start.start(folder)
            said = (folder / 'start.md').read_text()
            assert 'gems: seen in the photo, not placed: not marked yet: mark them by hand' in said and 'start.seated(' not in (folder / 'build.py').read_text(), said
    finally:
        stones_on_photo.find_stones = found


def test_a_draft_claims_no_stone_count_of_the_photo():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        start.start(folder)
        assert run_build(folder).photo_stones is None                       # nobody counted: not "none seen"
        assert 'photo_stones' in (folder / 'start.md').read_text()


def test_a_rings_head_stands_where_its_girdle_was_traced_and_reaches_the_band():
    tilt = Rotation.from_euler('xy', (55, 20), degrees=True).as_matrix()
    cam = camera.Camera(tilt, 250.0, 250.0 * 40, 750.0, 750.0, 1500, 1500)
    lean, rho, r_top = 0.15, 12.5, 10.0
    n = np.array([np.sin(lean), 0.0, np.cos(lean)])
    across = np.array([0.0, 1.0, 0.0])
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    girdle = rho * n + 3.0 * (np.outer(np.cos(a), across) + np.outer(np.sin(a), np.cross(n, across)))
    element = dict(name='head', shape='head', points=cam.project(girdle)[0].tolist(), claws=4)
    metal, stones = start.ring_head(element, cam, r_top, 18)
    assert len(stones) == 1
    assert np.linalg.norm(np.array(stones[0].position) - rho * n) < 0.15
    assert abs(float(np.atleast_1d(stones[0].size_mm)[0]) / 6.0 - 1) < 0.02
    reach = metal.vertices @ n
    assert reach.min() < r_top and reach.max() > rho                     # the basket sinks into the band, the claws pass


def test_a_ring_with_a_head_builds_its_stone_and_one_body():
    from bench import test_camera
    bore, width, thick, dist = 17.0, 2.6, 1.6, 250
    mask, true, foot, top = test_camera.drawn_band(bore, width, thick, 0.0, dist)
    r_top = bore / 2 + thick
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    girdle = true.project(np.stack([3.0 * np.cos(a), 3.0 * np.sin(a), np.full_like(a, r_top + 2.0)], 1))[0]
    pts = np.concatenate([girdle, true.project(np.stack([1.5 * np.cos(a), 1.5 * np.sin(a), np.full_like(a, r_top - .3)], 1))[0]])
    im = Image.fromarray(np.where(mask, 255, 0).astype(np.uint8))
    ImageDraw.Draw(im).polygon([tuple(q) for q in pts[ConvexHull(pts).vertices]], fill=255)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        photo = Image.new('RGBA', im.size, (210, 170, 80, 255))
        photo.putalpha(im)
        photo.save(folder / 'photo.png')
        (folder / 'order.json').write_text(json.dumps({'kind': 'ring', 'karat': '18k', 'inner_diameter_mm': bore}))
        box = [*(pts.min(0) - 8).tolist(), *(pts.max(0) + 8).tolist()]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({
            'camera': {'ring': {'head_foot': foot.tolist(), 'head_top': top.tolist(), 'ignore': [box], 'thickness_mm': thick}},
            'elements': [{'name': 'band', 'shape': 'hoop'},
                         {'name': 'head', 'shape': 'head', 'points': girdle.tolist(), 'claws': 4}]}))
        start.start(folder)
        piece = run_build(folder)
        assert len(piece.stones) == 1 and piece.metal.is_watertight and len(piece.metal.split(only_watertight=False)) == 1
        assert abs(float(np.atleast_1d(piece.stones[0].size_mm)[0]) / 6.0 - 1) < 0.04
        assert 'ring head' in (folder / 'start.md').read_text()


def test_a_traced_bezel_is_drafted_as_a_bezel_that_reaches_the_band_and_the_post():
    from bench import pair
    cam = camera.Camera(Rotation.from_euler('x', 55, degrees=True).as_matrix(), 250.0, 250.0 * 40, 750.0, 750.0, 1500, 1500)
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    ring = lambda z: cam.project(np.stack([3.0 * np.cos(a), 3.0 * np.sin(a), np.full_like(a, z)], 1))[0].tolist()   # noqa: E731
    element = dict(name='head', shape='head', points=ring(14.0), setting='bezel')
    metal, stones = start.ring_head(element, cam, 10.0, 18)
    assert len(stones) == 1 and metal.is_watertight and metal.vertices[:, 2].min() < 10.0
    assert np.abs(metal.vertices[:, 2] - stones[0].position[2]).min() < .2                 # a wall at the girdle,
    ang = np.degrees(np.arctan2(metal.vertices[:, 1], metal.vertices[:, 0]))
    top = metal.vertices[:, 2] > metal.vertices[:, 2].max() - .2
    assert (np.histogram(ang[top], bins=12, range=(-180, 180))[0] > 0).all()                # all round: not claws
    flat = camera.facing((900, 900), .03, (450, 450))
    t = np.stack([450 + 100 * np.cos(a), 450 + 100 * np.sin(a)], 1).tolist()
    made, its = pair._head(dict(name='head', shape='head', points=t, setting='bezel'), flat, .03, karat=18)
    assert len(its) == 1 and made.is_watertight
    try:
        start.ring_head(dict(element, setting='tension'), cam, 10.0, 18)
    except ValueError as e:
        assert 'claws' in str(e) and 'bezel' in str(e)
    else:
        raise AssertionError('took a setting it has no head for')


def test_a_drafted_band_leaves_its_sizes_to_the_builder_inside_the_range_the_view_allows():
    band = [{'name': 'band', 'shape': 'hoop', 'args': {}}]
    said = lambda **k: '\n'.join(start.unfinished(band, 'the camera', band=dict(width=2.2, thick=1.2, given=False) | k))   # noqa: E731
    mid = said(angle=55)
    assert 'DECIDE' in mid and 'customer' not in mid.split('DECIDE')[1].split('\n')[0].replace('not a question to the customer', '')
    assert 'thickness chosen, not read' in mid and '1.0 mm' in mid
    assert '1.00 to 1.52' in mid and '2.00 to 2.44' in mid                           # thickness under its floor is cut off
    low = said(angle=20)
    assert '1.18 to 1.29' in low and '2.20 to 2.97' in low                           # looking down the finger
    assert 'not to be trusted' in said(angle=75)
    given = said(angle=55, given=True)
    assert 'DECIDE** the band\'s thickness' not in given and 'thickness 1.20 mm was given' in given and 'DECIDE** the band\'s width' in given
    assert 'DECIDE' not in '\n'.join(start.unfinished([], 'the camera'))


def test_a_second_known_length_on_a_ring_reports_how_far_the_camera_misses_it():
    cam = camera.Camera(np.eye(3), 1000.0, 1000.0 * 40, 750.0, 750.0, 1500, 1500)          # 40 px per mm at the origin
    at_head = 1000.0 * 40 / (1000.0 - 10)                                                  # the head stands 10 mm nearer
    stone = {'from': [700, 700], 'to': [700 + 5 * at_head, 700], 'mm': 5.0}
    assert '+0.0 %' in start.length_check(cam, 10.0, stone)
    assert 'do not trust' in start.length_check(cam, 10.0, dict(stone, mm=5.125))           # 2.4 % off: over the 2 % line
    line = start.length_check(cam, 10.0, dict(stone, mm=5.5))
    assert '-9.1 %' in line and 'do not trust' in line


def test_a_stone_above_bead_size_stands_in_the_librarys_claws():
    import manifold3d as m3d
    from cad import quality as Q
    cam = camera.facing((800, 400), .025, (400, 200), (12.0, 0.0))
    slab = m3d.Manifold.cube((16, 8, 2.5), True)
    body = trimesh.Trimesh(slab.to_mesh().vert_properties[:, :3], slab.to_mesh().tri_verts)
    seen = [[*cam.project(np.array([[x, 0.0, 1.25]]))[0][0].tolist(), 3.0 / .025] for x in (-4.0, 4.0)]
    metal, stones, missed, loose = start.seated(body, cam, seen, 18)
    assert len(stones) == 2 and missed == [] and loose == [], (len(stones), missed, loose)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    assert metal.bounds[1][2] > 2.0 and metal.volume > body.volume - 6, (metal.bounds, metal.volume)    # claws stand on it
    checked = Q.stone_checks(m3d.Manifold(m3d.Mesh(np.float32(metal.vertices), np.uint32(metal.faces))), stones)
    assert checked['pass'], checked['problems']
    for st, x in zip(stones, (-4.0, 4.0)):                 # it stands over the surface, and is still seen where it was read
        assert st.position[2] > 1.6 and np.linalg.norm(cam.project(np.array([st.position]))[0][0]
                                                       - cam.project(np.array([[x, 0.0, 1.25]]))[0][0]) < 8, st.position


def _four_stones(tmp: str, **row) -> tuple[Path, object]:
    """A bar with four faceted stones on the photo; `row` adds to the stones element."""
    folder = job(Path(tmp), {'kind': 'pendant'})
    im = Image.new('RGBA', (600, 600))
    d = ImageDraw.Draw(im)
    d.rectangle((100, 200, 500, 360), fill=(200, 160, 80, 255))
    for x in (200, 260, 320, 380):
        d.ellipse((x - 22, 258, x + 22, 302), fill=(90, 90, 110, 255))
        for k in range(8):                                # facets, light and dark in turn
            grey = (245, 135, 215, 100)[k % 4]
            d.pieslice((x - 18, 262, x + 18, 298), 45 * k, 45 * k + 45, fill=(grey, grey, grey + 8, 255))
    im.save(folder / 'photo.png')
    (folder / 'elements.yaml').write_text(yaml.safe_dump({'scale': {'from': [100, 280], 'to': [500, 280], 'mm': 10.0},
        'bail': 'none', 'elements': [{'name': 'bar', 'shape': 'plate', 'thick_mm': 2.5,
                                      'points': [[100, 200], [500, 200], [500, 360], [100, 360]]},
                                     {'name': 'row', 'shape': 'stones', 'points': [[165, 245], [415, 245], [415, 315], [165, 315]], **row}]}))
    start.start(folder)
    return folder, run_build(folder)


def test_the_draft_seats_no_stone_nobody_marked_and_asks():
    with tempfile.TemporaryDirectory() as tmp:
        folder, piece = _four_stones(tmp)
        assert len(piece.stones) == 0, [s.size_mm for s in piece.stones]
        text = (folder / 'start.md').read_text()
        assert 'mark them by hand' in text and 'polished beads or stones?' in text, text


def test_the_draft_seats_the_stones_marked_by_hand():
    marks = [[[x - 22, 280], [x + 22, 280]] for x in (200, 260, 320, 380)]        # both ends of each stone
    with tempfile.TemporaryDirectory() as tmp:
        folder, piece = _four_stones(tmp, marked=marks)
        assert len(piece.stones) == 4, [s.size_mm for s in piece.stones]
        text = (folder / 'start.md').read_text()
        assert '4 set in the body' in text, text


def test_a_field_the_finder_does_not_read_is_named_seen_not_placed():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'bail': 'none', 'elements': [
            {'name': 'bar', 'shape': 'plate', 'points': [[200, 200], [400, 200], [400, 300], [200, 300]]},
            {'name': 'pair', 'shape': 'stones', 'points': [[220, 220], [260, 220], [260, 260], [220, 260]]},
            {'name': 'row', 'shape': 'stones', 'points': [[300, 220], [380, 220], [380, 260], [300, 260]]}]}))
        start.start(folder)
        text = (folder / 'start.md').read_text()
        for name in ('pair', 'row'):
            assert f'- {name}: seen in the photo, not placed' in text, text


def test_a_domes_back_is_hollowed_when_asked_and_the_wall_stays_castable():
    volumes = {}
    for back in ({}, {'back': 'hollow'}):
        with tempfile.TemporaryDirectory() as tmp:
            folder = job(Path(tmp), {'kind': 'pendant'})
            t = np.linspace(0, 2 * np.pi, 36, endpoint=False)
            (folder / 'elements.yaml').write_text(yaml.safe_dump({
                'scale': {'from': [100, 0], 'to': [500, 0], 'mm': 16.0},
                'elements': [{'name': 'body', 'shape': 'dome', 'height_mm': 3.0, **back,
                              'points': np.stack([300 + 180 * np.cos(t), 300 + 200 * np.sin(t)], 1).round().tolist()}]}))
            start.start(folder)
            metal = run_build(folder).metal
            assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
            volumes[bool(back)] = metal.volume
            if not back:
                solid = metal
            else:
                assert 'back hollowed to 0.8 mm' in (folder / 'start.md').read_text()
                new = metal.vertices[trimesh.proximity.closest_point(solid, metal.vertices)[1] > .05]     # the inner face
                new = new[new[:, 2] > new[:, 2].min() + 1.0]                  # the back is open: not a wall
                thinnest = trimesh.proximity.closest_point(solid, new)[1].min()
                assert thinnest > .75, thinnest
    assert volumes[True] < .55 * volumes[False], volumes


def test_shoulders_take_their_thickness_from_the_outline_and_their_width_from_two_marks():
    cam = camera.facing((900, 900), .03, (450, 450), (-58.0, 0.0))
    r_in, shape = 8.6, [2.2, 0, 0, 1.3, 0, 0, 0.3]
    flare = lambda d: np.exp(-(d / np.radians(45)) ** 2)                        # d: angle from the head  # noqa: E731
    at = lambda d, t, y: [(r_in + t) * np.sin(d), y, (r_in + t) * np.cos(d)]    # noqa: E731
    outline = []
    for d in np.radians([-75, -55, -35, -15, 0, 15, 35, 55, 75]):
        both = cam.project(np.array([at(d, 1.3 + flare(d), y * (2.2 + 3 * flare(d)) / 2) for y in (-1, 1)]))[0]
        outline.append(max(both, key=lambda q: np.linalg.norm(q - (450, 450))).tolist())
    d = np.radians(35)
    w, t = 2.2 + 3 * flare(d), 1.3 + flare(d)
    across = cam.project(np.array([at(d, t, -w / 2), at(d, t, w / 2)]))[0].tolist()
    m = start.hoop(shape, r_in, cam, shoulders={'outside': outline, 'across': across})
    assert m.is_watertight
    v = m.vertices
    ang = np.arctan2(v[:, 0], v[:, 2])
    for deg in (0, 35, -55, 180):
        near = np.abs(np.angle(np.exp(1j * (ang - np.radians(deg))))) < np.radians(1.6)     # sections are 3 degrees apart
        f = flare(np.angle(np.exp(1j * np.radians(deg))))
        thick = np.linalg.norm(v[near][:, [0, 2]], axis=1).max() - r_in
        assert abs(thick - (1.3 + f)) < .2, (deg, thick, 1.3 + f)
        assert abs(np.ptp(v[near, 1]) - (2.2 + 3 * f)) < .5, (deg, np.ptp(v[near, 1]), 2.2 + 3 * f)


def test_on_a_tilted_ring_a_head_stands_where_its_outline_was_drawn():
    cam = camera.facing((900, 900), .03, (450, 450), (-55.0, 0.0))
    t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    round_ = np.stack([450 + 120 * np.cos(t), 200 + 90 * np.sin(t)], 1)
    for shape, points, args, edge in (('dome', round_, {'height_mm': 2.0}, 0.0), ('plate', round_, {'thick_mm': 2.0}, 0.0),
                                      ('wire', [[350, 200], [550, 200]], {'width_px': 60}, 30.0)):
        m = start.solid(shape, points, cam, ('side', 0.0), **args)
        px = cam.project(m.vertices)[0]
        want = np.asarray(points, float)
        mid, got = (want.min(0) + want.max(0)) / 2, (px.min(0) + px.max(0)) / 2
        assert np.abs(got - mid).max() < 4, (shape, got, mid)                   # no shift off the drawing
        assert px[:, 1].min() < want[:, 1].min() - edge + 4, (shape, px[:, 1].min())        # and not short of it


def test_an_order_says_its_karat_once_at_the_door():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'order.json').write_text(json.dumps({'kind': 'ring'}))
        try:
            start.read_order(folder)
        except ValueError as e:
            assert 'karat' in str(e)
        else:
            raise AssertionError('an order with no karat was built as 18k')
    assert start.karat_of({'karat': '22k'}) == 22 and start.karat_of({'metal': '21k'}) == 21
    for name in ('seated', 'headed', 'ring_head'):
        assert inspect.signature(getattr(start, name)).parameters['karat'].default is inspect.Parameter.empty, name


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
