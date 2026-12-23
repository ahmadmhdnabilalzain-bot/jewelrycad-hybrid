"""bench.detail on photos made from known lines: what is traced lies where it was drawn, and nothing else is made up.

    uv run python engine/bench/test_detail.py            # no Blender, no network; about a minute

The photos are rendered from a drawing in mm through a camera onto a chart (supersampled, with noise), so every place and
width has a true value.
"""
from __future__ import annotations

import sys
import tempfile
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely
import trimesh
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import detail, rectify, relief
from bench.camera import facing
from bench.trace import Finger, Flat

GOLD, DARK, LIGHT = (212, 170, 90), (60, 42, 20), (250, 228, 170)
S, V = (-5.0, 5.0), (-3.0, 3.0)
TRUTH_PX = 200                                    # px/mm of the drawing the photos are made from
PHOTO = (720, 520)
LINES = {                                         # middle line, width mm
    'bar': (np.array([(-4.0, 1.8), (0.5, 1.8)]), 0.40),
    'arc': (np.array([(-2.5 + 1.5 * np.cos(a), -0.9 + 1.5 * np.sin(a)) for a in np.linspace(0.3, 2.8, 60)]), 0.35),
    'hair': (np.array([(-4.0, -2.3), (0.5, -2.3)]), 0.12),
}
ELL = Polygon([(1.6, 2.2), (2.6, 2.2), (2.6, -0.2), (4.2, -0.2), (4.2, -1.2), (1.6, -1.2)])
ROW_V, ROW_PITCH, ROW = -2.3, 0.6, (1.4, 4.4)     # a milgrain row right of the hair line


def _px(mm):
    p = np.asarray(mm, float)
    return [tuple(q) for q in np.stack([(p[..., 0] - S[0]) * TRUTH_PX, (V[1] - p[..., 1]) * TRUTH_PX], -1)]


def drawing(lines=(), ell=False, row=False) -> np.ndarray:
    im = Image.new('RGB', (int((S[1] - S[0]) * TRUTH_PX), int((V[1] - V[0]) * TRUTH_PX)), GOLD)
    d = ImageDraw.Draw(im)
    for name in lines:
        line, width = LINES[name]
        d.polygon(_px(shapely.get_coordinates(LineString(line).buffer(width / 2, cap_style='flat'))), fill=DARK)
    if ell:
        d.polygon(_px(ELL.exterior.coords), fill=DARK)
    if row:
        d.polygon(_px([(ROW[0] - .4, ROW_V + .4), (ROW[1] + .4, ROW_V + .4), (ROW[1] + .4, ROW_V - .4),
                       (ROW[0] - .4, ROW_V - .4)]), fill=DARK)
        for s in np.arange(ROW[0], ROW[1] + 1e-6, ROW_PITCH):
            d.polygon(_px(shapely.get_coordinates(Point(s, ROW_V).buffer(0.29).exterior)), fill=LIGHT)
    return np.asarray(im, float)


def photograph(art, cam, chart, seed: int = 1, over: int = 3, noise: float = 2.0) -> Image.Image:
    """The drawing on the chart as the camera sees it; transparent beside it."""
    w, h = cam.width, cam.height
    y, x = np.mgrid[0:h * over, 0:w * over]
    o, d = cam.rays(np.stack([(x + .5) / over - .5, (y + .5) / over - .5], -1))
    at = chart.read(chart.hit(o, d))
    col, row = (at[..., 0] - S[0]) * TRUTH_PX, (V[1] - at[..., 1]) * TRUTH_PX
    on = np.isfinite(col) & (col >= 0) & (row >= 0) & (col < art.shape[1] - 1) & (row < art.shape[0] - 1)
    out = np.zeros((h * over, w * over, 4))
    out[on] = np.c_[art[row[on].astype(int), col[on].astype(int)], np.full(on.sum(), 255)]
    out = out.reshape(h, over, w, over, 4).mean((1, 3))
    out[..., :3] += np.random.default_rng(seed).normal(0, noise, out[..., :3].shape)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


def camera(px_per_mm: float = 45, tilt=(25.0, 10.0)):
    size = (int(PHOTO[0] * px_per_mm / 45), int(PHOTO[1] * px_per_mm / 45))
    return facing(size, 1 / px_per_mm, (size[0] / 2, size[1] / 2), tilt, dist=120)


@lru_cache(maxsize=None)
def read_on(chart_name: str, px_per_mm: float = 45, lines=('bar', 'arc', 'hair')):
    chart = {'flat': Flat(0), 'finger': Finger(9.0)}[chart_name]
    cam = camera(px_per_mm)
    photo = photograph(drawing(lines), cam, chart)
    crop = detail.crop(photo, (S[0] + .3, S[1] - .3), (V[0] + .2, V[1] - .2), cam=cam, chart=chart, metal='flat')
    return crop, detail.read_lines(crop)


def near(traces, name) -> tuple[float, float, float]:
    """(share of the drawn line that a trace runs along, mean distance mm of those traces from it, their width mm)."""
    line, width = LINES[name]
    true = LineString(line)
    mine = [t for t in traces if np.median([true.distance(Point(p)) for p in t.points]) < width]
    if not mine:
        return 0.0, np.inf, 0.0
    cover = shapely.union_all([LineString(t.points).buffer(width / 2 + .08) for t in mine])
    off = np.mean([true.distance(Point(p)) for t in mine for p in t.points])
    return true.intersection(cover).length / true.length, float(off), float(np.median([t.width for t in mine]))


def check_lines(chart_name: str):
    _, reading = read_on(chart_name)
    for name in ('bar', 'arc'):
        cover, off, width = near(reading.lines_to_build, name)
        print(f'  {chart_name} {name}: cover {cover:.2f}, off {off:.3f} mm, width {width:.3f} (true {LINES[name][1]})')
        assert cover > .9 and off < .05 and abs(width - LINES[name][1]) < .08, (name, cover, off, width)
    for t in reading.lines:                                  # nothing is invented: every trace lies on a drawn line
        far = min(LineString(l).distance(Point(p)) - w / 2 for l, w in LINES.values() for p in t.points)
        assert far < .1, (t.name, far)


def test_lines_are_traced_in_mm_from_a_slanted_flat_face():
    check_lines('flat')


def test_lines_are_traced_in_mm_from_a_band():
    check_lines('finger')


def test_a_line_under_the_casting_floor_is_hand_engraving_and_is_not_built():
    crop, reading = read_on('flat')
    cover, off, width = near(reading.lines_by_hand, 'hair')
    print(f'  hair: cover {cover:.2f}, off {off:.3f} mm, width {width:.3f} (true 0.12), photo {crop.photo_px_per_mm:.0f} px/mm')
    assert cover > .8 and off < .05 and width < .25
    assert near(reading.lines_to_build, 'hair')[0] == 0
    assert all(s.width >= relief.STROKE_MIN for s in reading.strokes(0.25))
    said = ' | '.join(reading.remarks())
    assert 'hand engrav' in said and 'px/mm' in said, said


def test_a_coarse_photo_says_what_it_cannot_resolve_and_builds_none_of_it():
    crop, reading = read_on('flat', px_per_mm=9)
    assert near(reading.lines_to_build, 'hair')[0] == 0 and near(reading.lines_by_hand, 'hair')[0] == 0
    assert reading.resolved_mm > .2 and f'{reading.resolved_mm:.2f} mm' in reading.report()


def test_bare_gold_gives_no_line():
    _, reading = read_on('flat', lines=())
    assert not reading.lines and not reading.strokes(0.25), [t.name for t in reading.lines]


def test_the_strokes_build_a_closed_relief():
    _, reading = read_on('flat')
    field = relief.Level('field', [(-4.7, -2.8), (4.7, -2.8), (4.7, 2.8), (-4.7, 2.8)], 0)
    body = relief.plaque(Flat(), relief.Motif((field,), tuple(reading.strokes(0.25))))
    assert body.is_watertight
    at = [(-2.0, 1.8), (-2.0, 0.9)]                      # on the drawn bar, and on bare gold
    deep = relief.skin_height(body, Flat(), np.array(at))
    assert deep[0] < -.2 and abs(deep[1]) < .03, deep


def test_crossing_hatch_lines_come_back_whole():
    art = Image.fromarray(drawing().astype(np.uint8))
    d = ImageDraw.Draw(art)
    drawn = [np.array([(x - 1.2, -1.8), (x + 1.2, 1.8)]) for x in (-2.0, -0.8, 0.4, 1.6)]
    drawn += [np.array([(-3.2, y + .7), (3.2, y - .7)]) for y in (-0.6, 0.8)]
    for line in drawn:
        d.line(_px(line), fill=DARK, width=int(.16 * TRUTH_PX))
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(np.asarray(art, float), cam, chart), (-4.5, 4.5), (-2.5, 2.5), cam=cam, chart=chart, metal='flat')
    reading = detail.read_lines(crop)
    for line in drawn:
        true = LineString(line)
        longest = max((true.intersection(LineString(t.points).buffer(.08)).length for t in reading.lines), default=0)
        assert longest > .85 * true.length, (line.tolist(), longest, true.length)


def test_a_busy_surface_is_read_in_seconds():
    rng = np.random.default_rng(3)
    art = Image.fromarray(drawing().astype(np.uint8))
    d = ImageDraw.Draw(art)
    for x, y, a in rng.uniform((-4.8, -2.8, 0), (4.8, 2.8, np.pi), (2500, 3)):
        d.line(_px([(x, y), (x + .4 * np.cos(a), y + .4 * np.sin(a))]), fill=DARK, width=int(.1 * TRUTH_PX))
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(np.asarray(art, float), cam, chart), (-4.7, 4.7), (-2.8, 2.8), cam=cam, chart=chart)
    start = time.monotonic()
    reading = detail.read_lines(crop)
    took = time.monotonic() - start
    print(f'  busy: {len(reading.lines)} traces in {took:.1f} s')
    assert len(reading.lines) > 200 and took < 20


def test_a_soft_line_on_uneven_metal_is_traced_smooth():
    from scipy.ndimage import gaussian_filter
    line, width = LINES['arc']
    art = drawing(('arc',))
    rng = np.random.default_rng(5)
    blotch = gaussian_filter(rng.normal(0, 1, art.shape[:2]), 30)          # hammer marks and reflections, 0.15 mm
    art = gaussian_filter(art, (25, 25, 0)) + (blotch / blotch.std() * 14)[..., None]
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(np.clip(art, 0, 255), cam, chart, noise=5), (-4.5, 1.5), (-1.5, 1.2), cam=cam,
                       chart=chart, metal='flat')
    reading = detail.read_lines(crop)
    true = LineString(line)
    mine = [t for t in reading.lines if np.median([true.distance(Point(p)) for p in t.points]) < width]
    traced = sum(t.length for t in mine)
    print(f'  soft arc: traced {traced:.2f} mm for {true.length:.2f} mm of line')
    assert .8 * true.length < traced < 1.08 * true.length


def test_blotches_are_not_offered_for_building():
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(8)
    art = drawing()
    blotch = gaussian_filter(rng.normal(0, 1, art.shape[:2]), 30)
    art = np.clip(art + (blotch / blotch.std() * 40)[..., None], 0, 255)    # strong uneven light, no line at all
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(art, cam, chart), (-4.5, 4.5), (-2.5, 2.5), cam=cam, chart=chart, metal='flat')
    reading = detail.read_lines(crop)
    built = sum(t.length for t in reading.lines_to_build)
    print(f'  blotches: {len(reading.lines)} traces, {built:.1f} mm offered for building')
    assert built < 3


def test_a_filled_motif_comes_back_as_its_outline():
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(drawing(ell=True), cam, chart), (0.8, 4.7), (-2.0, 2.8), cam=cam, chart=chart, metal='flat')
    reading = detail.read_shapes(crop)
    (shape,) = reading.shapes_to_build
    got = Polygon(shape.outline)
    iou = got.intersection(ELL).area / got.union(ELL).area
    print(f'  ell: overlap {iou:.3f}')
    assert iou > .93 and not shape.openings
    levels = reading.levels(0.3)
    assert [lv.height for lv in levels] == [0.3]


def test_a_letter_with_an_opening_keeps_it():
    art = Image.fromarray(drawing().astype(np.uint8))
    d = ImageDraw.Draw(art)
    d.polygon(_px(shapely.get_coordinates(Point(0, 0).buffer(1.4).exterior)), fill=DARK)
    d.polygon(_px(shapely.get_coordinates(Point(0, 0).buffer(.7).exterior)), fill=GOLD)
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(np.asarray(art, float), cam, chart), (-2, 2), (-2, 2), cam=cam, chart=chart, metal='flat')
    reading = detail.read_shapes(crop)
    (shape,) = reading.shapes_to_build
    assert len(shape.openings) == 1 and abs(Polygon(shape.openings[0]).area - np.pi * .49) < .1
    assert [lv.height for lv in reading.levels(0.3)] == [0.3, 0.0]


def test_blotches_give_no_shape_to_build():
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(8)
    art = drawing()
    blotch = gaussian_filter(rng.normal(0, 1, art.shape[:2]), 60)
    art = np.clip(art + (blotch / blotch.std() * 40)[..., None], 0, 255)
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(art, cam, chart), (-4.5, 4.5), (-2.5, 2.5), cam=cam, chart=chart, metal='flat')
    built = detail.read_shapes(crop).shapes_to_build
    print(f'  blotches: {len(built)} shapes offered for building')
    assert not built


# ---- an engraved face pulled flat from four corners: rings, bars, discs and wide frames, cut where and as drawn

FS, FV = (-5.0, 5.0), (-4.0, 4.0)
RING = [(3 * np.cos(a), 3 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 97)]
BAR = [(-1.8, -1.2), (1.8, 1.2)]
FIELD = [(-4.5, -3.6), (4.5, -3.6), (4.5, 3.6), (-4.5, 3.6)]
DRAWN = shapely.union_all([LineString(RING).buffer(.2), LineString(BAR).buffer(.25), Point(-1.2, 1.2).buffer(.8)])


def face_crop(what=DRAWN, ink: int = 40, light: float = 25, field=FIELD) -> detail.Crop:
    """A square-on face at 100 px/mm, one side lit more than the other, with `what` drawn on it."""
    w, h = int((FS[1] - FS[0]) * 100), int((FV[1] - FV[0]) * 100)
    im = Image.new('L', (w, h), 150)
    d = ImageDraw.Draw(im)
    for part in [p for p in shapely.get_parts(what) if not p.is_empty]:
        for ring, fill in [(part.exterior, ink), *((r, 150) for r in part.interiors)]:
            d.polygon([((x - FS[0]) * 100, (FV[1] - y) * 100) for x, y in ring.coords], fill=fill)
    grey = np.clip(np.asarray(im, float) + np.linspace(-light, light, w)[None, :], 0, 255).astype(np.uint8)
    flat = rectify.from_corners([(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)], FS, FV)
    return detail.crop(Image.fromarray(grey).convert('RGB'), FS, FV, face=flat, field=field, metal='flat')


def cut_of(reading, depth: float = 0.3):
    plate = trimesh.creation.box([10, 8, 2])
    plate.apply_translation([0, 0, -1])
    metal = relief.laid(plate, Flat(), relief.Motif((relief.Level('face', FIELD, 0), *reading.levels(-depth))))
    assert metal.is_watertight and metal.body_count == 1
    return rectify.cut_region(metal, Flat(), rectify.from_corners([(0, 0), (999, 0), (999, 799), (0, 799)], FS, FV))


def test_marks_on_a_face_are_cut_where_they_were_drawn():
    cut = cut_of(detail.read_shapes(face_crop()))
    overlap = cut.intersection(DRAWN).area / cut.union(DRAWN).area
    assert overlap > 0.75, overlap
    assert cut.difference(DRAWN.buffer(.15)).area < .3, 'cut where nothing is drawn'
    assert DRAWN.difference(cut.buffer(.15)).area < .3, 'drawn and not cut'


def test_light_marks_are_raised():
    reading = detail.read_shapes(face_crop(ink=240), dark=False)
    levels = reading.levels(0.25)
    assert levels and max(lv.height for lv in levels) == 0.25 and min(lv.height for lv in levels) == 0


def test_a_wide_frame_is_cut_and_its_middle_stands():
    frame = shapely.box(-4.3, -3.4, 4.3, 3.4).difference(shapely.box(-3.2, -2.3, 3.2, 2.3))
    reading = detail.read_shapes(face_crop(frame))
    assert [len(q.openings) for q in reading.shapes] == [1], 'a speck of the outline taken for an opening'
    cut = cut_of(reading)
    assert cut.intersection(frame).area / cut.union(frame).area > 0.85, (cut.area, frame.area)


def test_marks_are_read_when_the_light_changes_more_than_the_mark_does():
    cut = cut_of(detail.read_shapes(face_crop(ink=60, light=80)))       # lit 70 to 230, the ink 90 under the metal
    assert cut.intersection(DRAWN).area / cut.union(DRAWN).area > 0.7, (cut.area, DRAWN.area)


def test_a_plain_face_has_nothing_to_read_and_says_so():
    bare = face_crop(Polygon())
    for reading in (detail.read_lines(bare), detail.read_shapes(bare)):
        assert not reading.lines and not reading.shapes and 'nothing read' in reading.report(), reading.report()


def test_only_the_field_is_read_and_not_its_openings():
    frame = shapely.box(-4.9, -3.9, 4.9, 3.9).difference(shapely.box(-4.4, -3.5, 4.4, 3.5))     # the form's own rim
    hole = Point(2.5, -1.8).buffer(.6)                                                          # an opening
    line = LineString([(-3, 2), (3, 2)]).buffer(.2, cap_style='flat')
    field = shapely.box(-4.3, -3.4, 4.3, 3.4).difference(hole.buffer(.1))
    crop = face_crop(shapely.union_all([frame, hole, line]), field=field)
    lines, shapes = detail.read_lines(crop), detail.read_shapes(crop)
    for t in lines.lines:
        assert line.buffer(.1).contains(LineString(t.points)), (t.name, t.points[[0, -1]])
    assert len(lines.lines_to_build) == 1 and len(shapes.shapes_to_build) == 1
    assert Polygon(shapes.shapes[0].outline).symmetric_difference(line).area < .3


def test_a_shadow_with_one_soft_side_is_not_offered_for_building():
    art = drawing(('bar',))                                       # a groove: two sharp walls
    row, col = np.mgrid[0:art.shape[0], 0:art.shape[1]]
    s, v = S[0] + col / TRUTH_PX, V[1] - row / TRUTH_PX
    fall = np.clip(1 - (-0.5 - v) / 0.5, 0, 1) * (v <= -0.5) * ((s > -4) & (s < 4))     # a step, then fading away
    art = art + fall[..., None] * (np.array(DARK, float) - GOLD)
    cam, chart = camera(), Flat(0)
    crop = detail.crop(photograph(art, cam, chart), (-4.5, 4.5), (-2.0, 2.5), cam=cam, chart=chart, metal='flat')
    reading = detail.read_lines(crop)
    built = [t for t in reading.lines_to_build if np.median(t.points[:, 1]) < 0]
    assert not built, [(t.name, t.width, t.confidence) for t in built]
    assert near(reading.lines_to_build, 'bar')[0] > .9


def test_a_milgrain_row_gives_pitch_and_count():
    cam, chart = camera(), Flat(0)
    photo = photograph(drawing(row=True), cam, chart)
    crop = detail.crop(photo, (ROW[0] - .5, ROW[1] + .5), (ROW_V - .6, ROW_V + .6), cam=cam, chart=chart)
    row = detail.read_beads(crop, [(ROW[0] - .02, ROW_V), (ROW[1] + .02, ROW_V)])
    print(f'  row: pitch {row.pitch:.3f} mm (true {ROW_PITCH}), {row.count} beads, confidence {row.confidence:.2f}')
    assert abs(row.pitch - ROW_PITCH) < .02 and row.count == 6 and row.confidence > .5
    bare = detail.crop(photograph(drawing(), cam, chart), (ROW[0] - .5, ROW[1] + .5), (ROW_V - .6, ROW_V + .6), cam=cam,
                       chart=chart, metal='flat')
    try:
        detail.read_beads(bare, [(ROW[0], ROW_V), (ROW[1], ROW_V)])
    except ValueError as e:
        assert 'no row of beads' in str(e)
    else:
        raise AssertionError('beads were read off bare gold')


def test_off_a_flat_face_nothing_is_cut_until_the_traces_are_checked():
    cam, chart = camera(), Flat(0)
    photo = photograph(drawing(('bar', 'arc'), ell=True), cam, chart)
    for metal in ('relief', 'pierced', 'unclear'):
        crop = detail.crop(photo, (S[0] + .3, S[1] - .3), (V[0] + .2, V[1] - .2), cam=cam, chart=chart, metal=metal)
        lines, shapes = detail.read_lines(crop), detail.read_shapes(crop)
        assert not lines.lines_to_build and not lines.lines_by_hand and not shapes.shapes_to_build
        said = ' '.join(lines.remarks())
        assert 'NOT CHECKED' in said and 'not in the file' in said and metal in said, said
        assert 'to check' in lines.good_for and lines.good_for in lines.report()
        for cut in (lambda: lines.strokes(0.25), lines.photo_paths, lambda: shapes.levels(0.3)):
            try:
                cut()
            except ValueError as e:
                assert 'not checked' in str(e) and 'checked(..)' in str(e), e
            else:
                raise AssertionError(f'{metal}: cut from an unchecked trace')
    true = LineString(LINES['bar'][0])
    bar = [t.name for t in lines.lines if t.state == 'check' and np.median([true.distance(Point(p)) for p in t.points]) < .4]
    assert bar and [s.name for s in lines.checked(*bar).strokes(0.25)] == bar
    assert 'NOT CHECKED' not in ' '.join(lines.checked(*bar).remarks())


def test_a_reading_is_saved_and_loaded_for_build_py():
    crop, reading = read_on('flat')
    with tempfile.TemporaryDirectory() as out:
        reading.save(Path(out) / 'face.json')
        again = detail.load(Path(out) / 'face.json')
    assert [t.name for t in again.lines] == [t.name for t in reading.lines]
    assert np.allclose(again.lines[0].points, reading.lines[0].points, atol=1e-3)
    assert again.remarks() == reading.remarks()
    kept = again.drop(again.lines[0].name)
    assert len(kept.lines) == len(again.lines) - 1
    assert [t.name for t in again.keep(again.lines[0].name).lines] == [again.lines[0].name]
    assert reading.overlay(crop).size == crop.image.size
    px = reading.photo_paths()
    assert len(px) == len(reading.lines_to_build) + len(reading.lines_by_hand) and px[0].shape[1] == 2


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
