"""The shape maps: their checks, the call to Google (never made here), and the measure against a build.

    PYTHONPATH=engine python engine/bench/test_shape_map.py
"""
import base64
import io
import json
import logging
import sys
import tempfile
import urllib.error
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, shape_map  # noqa: E402
from bench.know import ROOT  # noqa: E402

STORED = ROOT / 'analysis/audit_2026-12-23/nano_banana'
N = 256


# ---- a ball with known truth ----

def ball(radius=90, n=N):
    """(mask, normals, height) of a half ball in the middle of the picture, height in px towards the viewer."""
    y, x = np.mgrid[:n, :n] - n / 2 + .5
    r2 = x * x + y * y
    mask = r2 < radius ** 2
    h = np.sqrt(np.maximum(radius ** 2 - r2, 0))
    v = np.stack([x, -y, h], -1) / radius          # +x right, +y up, +z to the viewer
    return mask, np.where(mask[..., None], v, 0), np.where(mask, h, 0)


def normal_picture(mask, v):
    g = np.stack([(1 - v[..., 0]) / 2, (1 + v[..., 1]) / 2, (1 + v[..., 2]) / 2], -1) * 255
    return Image.fromarray(np.where(mask[..., None], g, 0).round().astype(np.uint8))


def depth_picture(mask, h):
    lo, hi = h[mask].min(), h[mask].max()
    return Image.fromarray(np.where(mask, 40 + 215 * (h - lo) / (hi - lo), 0).round().astype(np.uint8))


def checked(v=None, h=None, mask=None):
    m, nv, nh = ball()
    mask = m if mask is None else mask
    return shape_map.check(normal_picture(mask, nv if v is None else v), depth_picture(mask, nh if h is None else h), m)


# ---- the checks ----

def test_a_true_pair_is_taken_as_it_is():
    got = checked()
    assert got.report['normals']['use'] and got.report['normals']['unmirrored'] == []
    assert got.depth_ok.sum() > .85 * got.fg.sum(), got.report
    m, v, _ = ball()
    ang = np.degrees(np.arccos(np.clip((got.normals[got.fg] * v[got.fg]).sum(-1), -1, 1)))
    assert np.median(ang) < 2


def test_a_mirrored_map_is_turned_back():
    m, v, h = ball()
    for axis, name in ((0, 'left-right'), (1, 'up-down')):
        flipped = v.copy()
        flipped[..., axis] *= -1
        got = checked(v=flipped)
        assert got.report['normals']['unmirrored'] == [name], got.report
        assert np.median((got.normals[got.fg] * v[got.fg]).sum(-1)) > .99


def test_a_map_that_faces_neither_way_is_refused():
    m, v, h = ball()
    flat = np.where(m[..., None], np.array([0., 0., 1.]), 0)
    got = checked(v=flat)
    assert not got.report['normals']['use'] and 'left-right' in got.report['normals']['why']
    assert not got.depth_ok.any(), 'depth that nothing could check must not be used'


def test_a_map_off_the_photos_outline_is_refused():
    m, v, h = ball()
    off = np.roll(m, 40, 1)
    got = shape_map.check(normal_picture(off, np.roll(v, 40, 1)), depth_picture(off, np.roll(h, 40, 1)), m)
    assert not got.report['normals']['use'] and 'outline' in got.report['normals']['why']
    assert not got.depth_ok.any()


def test_a_depth_off_the_outline_alone_keeps_the_normals():
    m, v, h = ball()
    off = np.roll(m, 40, 1)
    got = shape_map.check(normal_picture(m, v), depth_picture(off, np.roll(h, 40, 1)), m)
    assert got.report['normals']['use'] and not got.report['depth']['use'] and not got.depth_ok.any()


def test_a_region_whose_depth_disagrees_with_the_normals_is_marked():
    m, v, h = ball()
    wrong = h.copy()
    wrong[N // 2 + 20:, :] = 90 - h[N // 2 + 20:, :]            # the lower part reads near where it is far
    got = checked(h=wrong)
    low = np.zeros_like(m)
    low[N // 2 + 40:, :] = True
    assert got.depth_ok[low & m].mean() < .2, got.report['regions']
    assert got.depth_ok[:N // 2 - 20][m[:N // 2 - 20]].mean() > .6, got.report['regions']
    assert any('not to be used' in r['depth'] for r in got.report['regions'])


def test_a_line_that_became_a_hole_is_marked():
    m, v, h = ball()
    holed = h.copy()
    holed[60:66, 90:170] = 0                                    # an engraved line, read as a slot right through
    got = checked(h=holed)
    assert not got.depth_ok[62, 100:160].any(), got.report['regions']


def test_the_stored_maps_of_two_real_rings():
    """rg193's normal map is really mirrored; rg230's band depth is really wrong (measured against the designer's STL)."""
    got = {}
    for name in ('rg193', 'rg230'):
        normal = Image.open(STORED / f'normal_{name}.png').convert('RGB')
        depth = Image.open(STORED / f'depth_{name}.png').convert('L')
        mask = np.asarray(normal).max(-1) > 60                  # the photos are not in git: the map's own outline
        got[name] = shape_map.check(normal, depth, mask)
    assert got['rg193'].report['normals']['unmirrored'] == ['left-right']
    assert got['rg230'].report['normals']['unmirrored'] == []
    # its depth is right (97 % front/back order); two regions are flagged though right: the price of catching rg230's
    assert got['rg193'].depth_ok.sum() > .7 * got['rg193'].fg.sum(), got['rg193'].report['regions']
    g = got['rg230']
    rows = np.arange(g.fg.shape[0])[:, None] / g.fg.shape[0]
    low = g.fg & (rows > .7)
    head = g.fg & (rows < .3)
    assert g.depth_ok[low].mean() < .1, g.report['regions']
    assert g.depth_ok[head].mean() > .5, g.report['regions']


# ---- the call ----

def a_photo(folder, size=(300, 200)):
    m, v, h = ball(80, 256)
    alpha = Image.fromarray((m * 255).astype(np.uint8)).resize((size[1], size[1]))
    im = Image.new('RGBA', size, (200, 170, 60, 0))
    mask = Image.new('L', size, 0)
    mask.paste(alpha, ((size[0] - size[1]) // 2, 0))
    im.putalpha(mask)
    path = Path(folder) / 'photo.png'
    im.save(path)
    return path


class Google:
    """Stands where urlopen stands."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request, timeout):
        self.requests.append((request, timeout))
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return io.BytesIO(json.dumps(answer).encode())


def answer(picture):
    buf = io.BytesIO()
    picture.save(buf, 'PNG')
    return {'candidates': [{'content': {'parts': [{'inlineData': {'mimeType': 'image/png',
                                                                 'data': base64.b64encode(buf.getvalue()).decode()}}]},
                            'finishReason': 'STOP'}],
            'usageMetadata': {'promptTokenCount': 1000, 'thoughtsTokenCount': 2000, 'candidatesTokenCount': 3000}}


def true_answers():
    m, v, h = ball(80 * 200 / 300, 256)          # the photo is sent padded to a 300 px square
    return answer(normal_picture(m, v)), answer(depth_picture(m, h))


def on(fn):
    def run():
        import os
        os.environ['JEWELLER_SHAPE_MAP'] = '1'
        try:
            fn()
        finally:
            del os.environ['JEWELLER_SHAPE_MAP']
    run.__name__ = fn.__name__
    return run


def test_off_by_default_and_nothing_is_sent():
    with tempfile.TemporaryDirectory() as tmp:
        google = Google()
        got = shape_map.get(a_photo(tmp), Path(tmp) / 'shape', opener=google)
        assert got['status'] == 'off' and not google.requests


@on
def test_maps_come_at_the_photos_pixels_and_are_paid_once():
    with tempfile.TemporaryDirectory() as tmp:
        photo, store = a_photo(tmp), Path(tmp) / 'shape'
        google = Google(*true_answers())
        got = shape_map.get(photo, store, opener=google)
        assert got['status'] == 'maps', got
        for name in ('normal.png', 'depth.png', 'unusable.png'):
            assert Image.open(store / name).size == (300, 200), name
        assert 0.1 < got['dollars'] < .25 and len(google.requests) == 2
        again = shape_map.get(photo, store, opener=Google())
        assert again['status'] == 'maps' and again['dollars'] == got['dollars']
        request = google.requests[0][0]
        assert not any('key' in k.lower() or 'auth' in k.lower() for k in request.headers) and 'key=' not in request.full_url


@on
def test_the_key_of_the_runner_goes_in_a_header_and_is_never_said():
    import os
    os.environ['GEMINI_API_KEY'] = 'sk-very-secret'
    try:
        with tempfile.TemporaryDirectory() as tmp:
            err = urllib.error.HTTPError('u', 403, 'no', {}, io.BytesIO(b'key sk-very-secret is bad'))
            google = Google(err)
            said = io.StringIO()
            handler = logging.StreamHandler(said)
            logging.getLogger('bench.shape_map').addHandler(handler)
            got = shape_map.get(a_photo(tmp), Path(tmp) / 'shape', opener=google)
            logging.getLogger('bench.shape_map').removeHandler(handler)
            assert 'sk-very-secret' in google.requests[0][0].headers.values()
            assert 'sk-very-secret' not in said.getvalue() + json.dumps(got) and '403' in got['why']
    finally:
        del os.environ['GEMINI_API_KEY']


@on
def test_a_timeout_is_tried_once_more_and_the_job_goes_on():
    with tempfile.TemporaryDirectory() as tmp:
        google = Google(TimeoutError(), TimeoutError())
        got = shape_map.get(a_photo(tmp), Path(tmp) / 'shape', opener=google, sleep=lambda s: None)
        assert got['status'] == 'no_map' and 'timed out' in got['why'] and len(google.requests) == 2
        assert all(0 < timeout <= 200 for _, timeout in google.requests)
        assert json.loads((Path(tmp) / 'shape/report.json').read_text())['status'] == 'no_map'


@on
def test_a_refused_answer_is_not_asked_again():
    for refusal in (urllib.error.HTTPError('u', 400, 'bad', {}, io.BytesIO(b'bad')),
                    {'candidates': [{'finishReason': 'SAFETY'}], 'usageMetadata': {}},
                    {'promptFeedback': {'blockReason': 'OTHER'}}):
        with tempfile.TemporaryDirectory() as tmp:
            google = Google(refusal)
            got = shape_map.get(a_photo(tmp), Path(tmp) / 'shape', opener=google, sleep=lambda s: None)
            assert got['status'] == 'no_map' and len(google.requests) == 1, got


@on
def test_a_job_stops_asking():
    with tempfile.TemporaryDirectory() as tmp:
        photo, store = a_photo(tmp), Path(tmp) / 'shape'
        google = Google(*[TimeoutError()] * 20)
        for _ in range(8):
            got = shape_map.get(photo, store, opener=google, sleep=lambda s: None)
        assert len(google.requests) == shape_map.MOST_REQUESTS and got['status'] == 'no_map'


# ---- the measure ----

def a_build(squash=1.0):
    """A ball of 5 mm seen flat on; `squash`: how much of its depth the part under the middle keeps."""
    mesh = trimesh.creation.icosphere(5, 5.0)
    v = mesh.vertices.copy()
    v[v[:, 1] < 0, 2] *= squash
    mesh.vertices = v
    return mesh, camera.facing((256, 256), 10 / 180, (128, 128))


def maps_of(mesh, cam):
    z, n, _ = shape_map.raster([mesh], cam, N)
    mask = np.isfinite(z)
    return shape_map.check(normal_picture(mask, np.where(mask[..., None], n, 0)),
                           depth_picture(mask, np.where(mask, z, 0)), mask)


def test_a_build_that_is_the_map_measures_zero():
    mesh, cam = a_build()
    got = shape_map.compare(maps_of(mesh, cam), cam, mesh)
    assert got['whole']['angle_deg'] < 4 and got['whole']['depth_mm'] < .15, got['whole']


def test_the_worst_place_is_the_wrong_one_and_nothing_passes_or_fails():
    mesh, cam = a_build()
    flat, _ = a_build(.2)
    with tempfile.TemporaryDirectory() as tmp:
        got = shape_map.compare(maps_of(mesh, cam), cam, flat, picture=Path(tmp) / 'shape.png')
        assert Image.open(Path(tmp) / 'shape.png').width > 500
    worst = got['worst'][0]
    assert worst['box'][3] > 128 and worst['angle_deg'] > 15, got['worst']
    said = json.dumps(got).lower()
    assert not any(word in said for word in ('pass', 'fail', 'accept', 'refus', 'verdict'))


def test_a_sliver_is_not_ranked_as_a_worst_place():
    mesh, cam = a_build()
    bead = trimesh.creation.icosphere(3, .2).apply_translation((6.5, -6.5, 0))
    flat = bead.copy()
    flat.vertices = flat.vertices * (1, 1, .05)
    got = shape_map.compare(maps_of(trimesh.util.concatenate([mesh, bead]), cam), cam,
                            trimesh.util.concatenate([mesh, flat]))
    assert not any(r['box'][0] > 190 and r['box'][1] > 190 and r['angle_deg'] > 20 for r in got['worst']), got['worst']


def test_no_gate_of_the_workshop_reads_the_measure():
    for gate in ('jeweller/handover.py', 'jeweller/judge.py', 'bench/checklist.py', 'bench/quick_check.py', 'bench/judging.py'):
        assert 'shape_map' not in (ROOT / 'engine' / gate).read_text(encoding='utf-8'), gate


def test_the_tool_is_offered_only_when_switched_on():
    from jeweller import workshop
    assert 'shape_map' not in [t['name'] for t in workshop.TOOLS]
    assert workshop.check_input('shape_map', {}) == {}


@on
def test_in_a_job_the_maps_land_on_the_bench_and_are_counted():
    from jeweller import loop, model
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / 'job'
        (job / 'bench').mkdir(parents=True)
        a_photo(job)
        google, real = Google(*true_answers()), shape_map.get
        shape_map.get = lambda photo, store: real(photo, store, opener=google)
        try:
            running = loop.Job(job, {'kind': 'ring'}, model.Model(client=object()), sandbox=False)
            said = running.shop.use('shape_map', {})[0]['text']
        finally:
            shape_map.get = real
        assert 'normal.png' in said and (job / 'bench/shape_map/normal.png').is_file(), said
        assert 'shape_map' in [t['name'] for t in running.tools] and running.spent() > .1


# ---- the mass under a traced outline, for sculpting (bench.clay.Mass) ----

def ridge(height_px=20, slope=0.0, a=100, b=40):
    """A long dome of known height along the middle row, on skin that rises `slope` px per px to the right."""
    y, x = np.mgrid[:N, :N] - N / 2 + .5
    r2 = (x / a) ** 2 + (y / b) ** 2
    dome = height_px * np.clip(1 - r2, 0, None)
    gy, gx = np.gradient(dome + slope * x)
    v = np.stack([-gx, gy, np.ones_like(x)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    fg = np.ones((N, N), bool)
    maps = shape_map.Checked(v, fg, np.zeros((N, N)), fg, {})
    t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    outline = np.stack([N / 2 + a * np.cos(t), N / 2 + b * np.sin(t)], 1)
    cam = camera.Camera(np.eye(3), 1000.0, 10000.0, N / 2, N / 2, N, N)            # 10 px a mm
    return maps, cam, outline


def test_a_traced_mass_gives_its_height_and_crest():
    got = shape_map.mass_of(*ridge())
    assert abs(got['height'] - 2.0) < .25, got
    crest = np.array(got['crest'])
    assert np.abs(crest[:, 1] - N / 2).max() < 6 and np.ptp(crest[:, 0]) > 120, got['crest']
    assert got['flank'] == 'full' and all(20 < d < 50 for d in got['flank_deg']), got
    assert set(got) == {'outline', 'height', 'crest', 'flank', 'flank_deg'}


def test_the_slope_of_the_skin_under_a_mass_is_not_its_height():
    got = shape_map.mass_of(*ridge(slope=.3))
    assert abs(got['height'] - 2.0) < .25, got


def test_a_hollow_is_not_handed_over_as_a_mass():
    try:
        shape_map.mass_of(*ridge(height_px=-20))
    except ValueError as e:
        assert 'hollow' in str(e)
    else:
        raise AssertionError('a hollow came out as a mass')


def test_an_outline_the_map_cannot_read_is_refused():
    maps, cam, outline = ridge()
    maps.fg[:, N // 2:] = False
    try:
        shape_map.mass_of(maps, cam, outline)
    except ValueError as e:
        assert 'map' in str(e)
    else:
        raise AssertionError('half the outline has no map')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
