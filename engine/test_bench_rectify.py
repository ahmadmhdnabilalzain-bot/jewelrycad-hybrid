"""engine/bench/rectify.py on drawn pictures only: a slanted face comes back flat in mm, overlap and distance are right on
known offsets and on a built mesh, and the reader of one sign gets no hint.

    python test_bench_rectify.py           # from engine/, no Blender, no network
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np
import shapely
import trimesh
from PIL import Image, ImageDraw
from skimage import measure

from bench import rectify as R
from bench import relief
from bench.camera import facing
from bench.trace import Finger, Flat

S, V = (-12.0, 12.0), (-6.5, 6.5)
HOOK = np.array([(-4, -3), (3, -3), (3, -1), (-2, -1), (-2, 4), (-4, 4)], float)          # no symmetry: a flip or turn shows
# a strong slant, as a box face photographed from the side: 240 px of depth shown on 150, far edge shorter
SEEN = np.array([(330, 250), (860, 280), (905, 450), (300, 420)], float)
MM_TOLERANCE = 0.03          # the drawn photo has 11 px per mm across the slant: a third of one of its pixels


def raises(word, f, *a, **k) -> None:
    try:
        f(*a, **k)
    except ValueError as e:
        assert word in str(e), e
    else:
        raise AssertionError(f'{word!r} was expected')


def photo_of(outline_px, size=(1200, 700), fine: int = 8) -> Image.Image:
    """A light face with a dark shape, drawn large and made small, so that edges fall between pixels as in a photo."""
    im = Image.new('RGB', (size[0] * fine, size[1] * fine), (225, 200, 130))
    ImageDraw.Draw(im).polygon([tuple((q + .5) * fine) for q in np.asarray(outline_px)], fill=(40, 25, 15))
    return im.resize(size, Image.BOX)


def independent_view(mm) -> np.ndarray:
    """(s, v) -> photo px by crossing lines of the quadrilateral, not by the module's own matrix."""
    out = []
    for s, v in np.asarray(mm, float):
        a, b = _share(s, S, SEEN[0], SEEN[1], SEEN[3], SEEN[2]), _share(v, V, SEEN[3], SEEN[0], SEEN[2], SEEN[1])
        out.append(np.cross(np.cross(*a), np.cross(*b)))
    out = np.array(out)
    return out[:, :2] / out[:, 2:]


def _share(value, ends, p0, p1, q0, q1):
    """The two photo points, on two opposite edges p and q, of the face's line at `value`. On an edge seen in perspective the
    share is set by how far each end is, and that follows from the vanishing point: the edge's middle lies on the line
    through the diagonals' crossing."""
    h = [np.append(p, 1.0) for p in (p0, p1, q0, q1)]
    centre = np.cross(np.cross(h[0], h[3]), np.cross(h[1], h[2]))
    vanish = np.cross(np.cross(h[0], h[2]), np.cross(h[1], h[3]))
    out = []
    for a, b in ((h[0], h[1]), (h[2], h[3])):
        middle = np.cross(np.cross(centre, vanish), np.cross(a, b))
        k = np.linalg.lstsq(np.stack([a, b], 1), middle, rcond=None)[0]       # middle = k0 a + k1 b
        t = (value - ends[0]) / (ends[1] - ends[0])
        out.append((1 - t) * k[0] * a + t * k[1] * b)
    return out


def dark_outline(flat: R.FlatPicture) -> shapely.Polygon:
    grey = np.asarray(flat.image.convert('L'), float)
    ring = max(measure.find_contours(grey, (grey.min() + grey.max()) / 2), key=len)
    return shapely.Polygon(flat.mm(ring[:, ::-1]))


def furthest(a, b) -> float:
    return max(R._furthest(a, b)[0], R._furthest(b, a)[0])


def test_a_slanted_shape_comes_back_flat_in_mm():
    flat = R.flatten(photo_of(independent_view(HOOK)), R.from_corners(SEEN, S, V))
    assert flat.image.size == (2400, 1300) and flat.mm_per_px == .01, (flat.image.size, flat.mm_per_px)
    got = dark_outline(flat)
    worst = furthest(got, shapely.Polygon(HOOK))
    assert worst < MM_TOLERANCE * 2, worst                             # a sharp corner drawn in pixels is a little round
    straight = shapely.Polygon(HOOK).boundary.difference(shapely.MultiPoint(HOOK).buffer(.2))
    at = shapely.get_coordinates(shapely.segmentize(straight, .05))
    off = shapely.distance(shapely.points(at), got.boundary).max()
    assert off < MM_TOLERANCE, off
    print(f'   outline off by {off:.3f} mm at most on its sides, {worst:.3f} mm at its corners')


def test_a_fitted_camera_gives_the_same_face():
    cam = facing((1200, 700), .05, (600, 350), tilt_deg=(50, 12), dist=150)
    chart = Flat(2.5)
    flat = R.flatten(photo_of(cam.project(chart.place(*HOOK.T))[0]), R.from_camera(cam, chart, S, V))
    worst = furthest(dark_outline(flat), shapely.Polygon(HOOK))
    assert worst < MM_TOLERANCE * 2, worst
    inside = np.array([(-7.0, 3.0), (5.5, -4.0)])
    assert np.allclose(flat.face.photo_px(inside), cam.project(chart.place(*inside.T))[0], atol=1e-6)
    assert np.allclose(flat.face.mm(flat.face.photo_px(inside)), inside)
    raises('not a plane', R.from_camera, cam, Finger(9.0), S, V)


def test_corners_are_where_the_edges_meet_and_bad_ones_are_refused():
    top, right, bottom, left = [SEEN[i] + np.outer((.2, .5, .8), SEEN[(i + 1) % 4] - SEEN[i]) for i in range(4)]
    assert np.allclose(R.corners(top, right, bottom, left), SEEN)
    raises('top edge', R.corners, top[:1], right, bottom, left)
    raises('clockwise', R.from_corners, SEEN[::-1], S, V)
    raises('clockwise', R.from_corners, SEEN[[0, 2, 1, 3]], S, V)
    raises('low, high', R.from_corners, SEEN, S[::-1], V)
    raises('runs out of the photo', R.flatten, Image.new('RGB', (800, 700)), R.from_corners(SEEN, S, V))


def test_pixels_and_mm_go_both_ways_and_traces_are_in_chart_mm():
    flat = R.flatten(photo_of(SEEN), R.from_corners(SEEN, S, V), px_per_mm=50)
    assert np.allclose(flat.mm([(0, 0), (600, 325)]), [(-12, 6.5), (0, 0)])
    assert np.allclose(flat.px(flat.mm([(123, 45)])), [(123, 45)])
    sign = flat.sign('bar', outlines=[flat.px(HOOK)], strokes=[([(100, 100), (200, 100)], 25)])
    assert np.allclose(sign.outlines[0], HOOK)
    line, width = sign.strokes[0]
    assert np.allclose(line, [(-10, 4.5), (-8, 4.5)]) and width == .5
    assert abs(sign.region.area - (shapely.Polygon(HOOK).area + 1.0)) < 1e-9
    grid = np.asarray(flat.ruled(1.0)).astype(int) - np.asarray(flat.image)
    assert np.abs(grid[:, 600]).sum(1).all() and not np.abs(grid[340, 610:640]).any()       # a line at s = 0, none beside


def square(name: str, x: float, y: float = 0.0, side: float = 2.0) -> R.Sign:
    return R.Sign(name, outlines=([(x, y), (x + side, y), (x + side, y + side), (x, y + side)],))


def test_overlap_and_distance_on_known_offsets():
    a = square('a', 0)
    cases = ((0.0, 1.0, 0.0), (.5, 3 / 5, .5), (1.0, 1 / 3, 1.0))       # moved by d: (2 - d) / (2 + d), and d
    for moved, iou, worst in cases:
        (fit,), extra = R.compare([a], square('b', moved).region)
        assert abs(fit.iou - iou) < 1e-9 and abs(fit.worst_mm - worst) < 1e-9 and not extra, (moved, fit)
    (fit,), _ = R.compare([a], square('b', -.3, -.3, 2.6).region)      # .3 wider all round: a corner is .3 * sqrt(2) away
    assert abs(fit.iou - 4 / 2.6 ** 2) < 1e-9 and abs(fit.worst_mm - .3 * 2 ** .5) < 1e-9, fit


def test_a_sign_beside_its_trace_a_lost_one_and_an_extra_one_are_told_apart():
    signs = [square('beside', 0), square('lost', 10), square('there', 20)]
    built = shapely.union_all([square('x', 2.5).region, square('y', 20).region, square('z', 30).region])
    (beside, lost, there), extra = R.compare(signs, built)
    assert beside.iou == 0 and abs(beside.worst_mm - 2.5) < 1e-9, beside
    assert lost.iou == 0 and lost.worst_mm is None and there.iou == 1 and len(extra) == 1
    text = R.report([beside, lost, there], extra)
    assert 'NOT BUILT' in text and 'built, not traced: 4.00 mm2 at 31.00, 1.00' in text, text
    # two signs melted into one: the one covered less has run into the other, and does not take the neighbour at 19.5
    joined = shapely.union_all([shapely.box(19.9, 0, 26, 2), shapely.box(19, 0, 19.5, 2)])
    fits, extra = R.compare([square('there', 20), square('next', 23, side=2.9)], joined)
    assert fits[0].runs_into == 'next' and fits[0].worst_mm is None and fits[1].worst_mm > 3 and len(extra) == 1, fits
    assert 'RUNS INTO next' in R.report(fits, extra)
    fits, extra = R.compare([square('a', 0)], shapely.MultiPolygon())
    assert 'NOT BUILT' in R.report(fits, extra) and not extra
    raises('share a name', R.compare, [square('a', 0), square('a', 5)], built)


CHART = Flat(3.0)
RING = R.Sign('ring', outlines=(HOOK,), openings=([(-3.5, -2.5), (-2.8, -2.5), (-2.8, 1), (-3.5, 1)],))


def plate(shift: float = 0.0) -> trimesh.Trimesh:
    """A box whose upper face, at CHART, carries the sign with its opening, moved by `shift` mm along s."""
    block = trimesh.creation.box(bounds=((S[0], V[0], 0), (S[1], V[1], 3.0)))
    to = [shift, 0]
    rim = [(-11.5, -6), (11.5, -6), (11.5, 6), (-11.5, 6)]
    return relief.laid(block, CHART, relief.Motif(levels=(
        relief.Level('field', rim, 0.0), relief.Level('hook', RING.outlines[0] + to, -.4, edge=.05),
        relief.Level('island', RING.openings[0] + np.array(to), 0.0, edge=.05))))


def test_the_built_outline_is_read_from_the_mesh():
    face = R.from_corners(SEEN, S, V)
    region = R.cut_region(plate(), CHART, face)
    assert len(shapely.get_parts(region)) == 1 and len(region.interiors if region.geom_type == 'Polygon' else
                                                       shapely.get_parts(region)[0].interiors) == 1
    (true,), extra = R.compare([RING], region)
    assert true.iou > .98 and true.worst_mm < .04 and not extra, true
    (moved,), _ = R.compare([RING], R.cut_region(plate(.3), CHART, face))
    assert abs(moved.worst_mm - .3) < .04 and moved.iou < .9, moved
    print(f'   built as traced: {true.iou:.3f}, {true.worst_mm:.3f} mm; moved 0.3 mm: {moved.iou:.3f}, {moved.worst_mm:.3f} mm')
    raises('no metal', R.cut_region, plate(), CHART, R.from_corners(SEEN, (-14, 12), V))
    raises('the face itself', R.cut_region, plate(), CHART, face, at=0)


ANSWER = 'WEAK | main | a hook | a hook with a slot | a hook, slot narrower\nWORST: widen the slot'


def test_one_sign_goes_to_one_reader_without_a_hint():
    face = R.from_corners(SEEN, S, V)
    flat = R.flatten(photo_of(independent_view(HOOK)), face)
    with tempfile.TemporaryDirectory() as d:
        sign = R.Sign('crocodile', RING.outlines, openings=RING.openings)
        text = R.sign_pack(flat, sign, plate(), CHART, f'{d}/03')
        assert 'crocodile' not in text.lower() and 'photo.png' in text and 'build.png' in text
        a, b = (Image.open(f'{d}/03/{n}.png') for n in ('photo', 'build'))
        assert a.size == b.size and max(a.size) == R.CHECK_SIDE, (a.size, b.size)
        assert np.asarray(b).std() > 5                                  # the sign's walls show in the light
        assert R.sign_pack(flat, R.Sign('tie', RING.outlines), plate(), CHART, f'{d}/properties')       # no word of its own
        raises('tells the reader', R.sign_pack, flat, sign, plate(), CHART, f'{d}/Crocodile')
        fits, extra = R.compare([sign], R.cut_region(plate(.3), CHART, face))
        drawn = np.asarray(R.over(flat, fits, extra)).reshape(-1, 3)
        assert all((drawn == c).all(1).sum() > 500 for c in (R.TRACED, R.BUILT))


def test_a_readers_answer_is_kept_and_read_by_the_judges_rule():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'signs.json'
        first = R.record_sign(path, 'hook', ANSWER, date='2026-12-22', round=1)
        R.record_sign(path, 'hook', ANSWER.replace('WEAK', 'WRONG'), date='2026-12-22', round=2)
        rows = json.loads(path.read_text(encoding='utf-8'))
        assert rows[0] == first and [q['same_sign'] for q in rows] == [True, False] and rows[0]['reads_as'] == 'a hook'
        raises('one graded line', R.record_sign, path, 'hook', f'{ANSWER}\n{ANSWER}', date='2026-12-22')
        raises('no graded element', R.record_sign, path, 'hook', 'it is a hook', date='2026-12-22')
        assert len(json.loads(path.read_text(encoding='utf-8'))) == 2


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
