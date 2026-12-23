"""bench.fit_photo: a form is brought under the photo with no clicks, and wrong proportions are refused in mm.

    uv run --no-sync python engine/bench/test_fit_photo.py          # no Blender, under a minute
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, fit_photo as F, forms, heads  # noqa: E402

SIZE, MM_PX = 600, 0.05


def form() -> trimesh.Trimesh:
    """No symmetry: a long body, a ball at one end, a peg standing off it."""
    body = trimesh.creation.icosphere(3, 1.0).apply_scale((8, 4, 3))
    ball = trimesh.creation.icosphere(3, 3.0).apply_translation((7, 3, 0))
    peg = trimesh.creation.cylinder(1.0, 8.0).apply_translation((-4, 2, 4))
    return trimesh.util.concatenate([body, ball, peg])


def seen(turn=(20, 35, 10)) -> camera.Camera:
    rot = Rotation.from_euler('xyz', turn, degrees=True).as_matrix()
    return camera.Camera(rot, 2000.0, 2000.0 / MM_PX, 300.0, 300.0, SIZE, SIZE)


def test_the_camera_is_found_with_no_clicks():
    cam = seen((60, -40, 100))
    mask = F.shadow(cam, form())
    got = F.auto_camera(form(), mask)
    assert got.overlap > .96, got.overlap
    assert F.miss(got, form(), mask)['worst_mm'] < .25


def test_a_form_that_is_not_the_photos_shape_gets_no_camera():
    mask = F.shadow(seen((60, -40, 100)), form())
    other = form().apply_scale((1.0, 2.0, 1.0))
    try:
        F.auto_camera(other, mask, marks=[((0, 0, 0), (300, 300))])
    except ValueError as e:
        assert 'no camera found' in str(e) and 'by hand' in str(e), e
    else:
        raise AssertionError('a camera was handed out for a form of another shape')
    assert F.auto_camera(other, mask, marks=[((0, 0, 0), (300, 300))], accept_low=True).overlap < .95


def test_six_marks_vouch_for_a_camera_on_an_unfinished_form():
    cam = seen((60, -40, 100))
    mask = F.shadow(cam, form())
    body, ball = sorted(form().split(only_watertight=False), key=lambda p: -p.extents.max())[:2]
    draft = trimesh.util.concatenate([body, ball])                       # the peg (the smallest part) is not made yet
    front = body.vertices[body.vertex_normals @ cam.rot[2] > .5]
    places = front[np.linspace(0, len(front) - 1, 6).astype(int)]
    marks = [(p, tuple(cam.project(p)[0])) for p in places]
    got = F.auto_camera(draft, mask, marks=marks)
    assert got.overlap < camera.MIN_OVERLAP, got.overlap
    assert np.linalg.norm(got.project(places)[0] - cam.project(places)[0], axis=1).max() * MM_PX < .3
    wrong = [(p, q) for p, (_, q) in zip(places, marks[::-1])]           # each mark on another's pixel
    try:
        F.auto_camera(draft, mask, marks=wrong)
    except ValueError as e:
        assert 'marks' in str(e), e
    else:
        raise AssertionError('a camera was handed out against its marks')


def test_a_piece_that_looks_the_same_from_behind_is_refused_without_marks():
    plate = trimesh.creation.box((16.0, 10.0, 2.0))
    bump = trimesh.creation.icosphere(3, 1.5).apply_translation((4.0, 2.0, 1.0))
    mesh = trimesh.util.concatenate([plate, bump])
    mask = F.shadow(seen((40, 0, 0)), mesh)              # half turned it fits to the pixel
    try:
        F.auto_camera(mesh, mask)
    except ValueError as e:
        assert 'two views' in str(e), e
    else:
        raise AssertionError('a side was chosen that the outline cannot see')


def test_the_right_form_passes_and_a_stretched_one_is_refused_in_mm():
    cam, mask = seen(), F.shadow(seen(), form())
    assert F.refuse(cam, form(), mask, .3)['worst_mm'] < .1
    wrong = form().apply_scale((1.3, 1, 1))
    r = F.miss(cam, wrong, mask)
    assert r['worst_mm'] > 1.0 and r['regions'][r['worst']]['wider_mm'] > 1.0, r
    try:
        F.refuse(cam, wrong, mask, .5)
    except ValueError as e:
        assert 'mm' in str(e) and r['worst'] in str(e), e
    else:
        raise AssertionError('a form 1.3 times too long was accepted')


def test_a_form_of_wrong_proportions_is_stretched_back():
    cam, mask = seen((0, 0, 0)), F.shadow(seen((0, 0, 0)), form())
    wrong = form().apply_scale((1.3, .8, 1))
    got, (wide, tall) = F.stretch(cam, wrong, mask)
    assert abs(wide * 1.3 - 1) < .04 and abs(tall * .8 - 1) < .04, (wide, tall)
    assert F.miss(cam, got, mask)['worst_mm'] < .25 < F.miss(cam, wrong, mask)['worst_mm']


def test_a_head_of_other_proportions_than_its_photo_is_refused():
    panther = heads.species('panther')
    truth = heads.stand(panther, (0, 0, 0), (1, 0, 0), (0, 0, 1), 3 * panther.length)
    cam = camera.facing((800, 800), 0.03, (400, 400), tilt_deg=(70.0, 0.0))
    mask = F.shadow(cam, forms.mesh(heads.head(truth), .09))
    pixels = {n: tuple(cam.project(truth.place(np.asarray(p, float)))[0]) for n, p in panther.landmarks.items()}
    good = heads.fit(panther, cam, pixels, near=(0, 0, 0), outline=mask)
    assert F.head_miss(good, mask)['worst_mm'] < .6
    six = ('brow', 'browL', 'browR', 'nose', 'earL', 'jawL')          # as many as a builder clicks
    squat = {n: (400 + (pixels[n][0] - 400) * 1.5, pixels[n][1]) for n in six}
    big = F.shadow(cam, forms.mesh(heads.head(truth), .09).apply_scale((1.5, 1, 1)))
    try:
        heads.fit(panther, cam, squat, near=(0, 0, 0), outline=big)      # fit refuses it by itself
    except ValueError as e:
        assert 'mm' in str(e), e
    else:
        raise AssertionError('a head 1.5 times as long as the panther was accepted')


def test_inner_landmarks_settle_which_side_is_seen():
    """A long box with one small knob well inside its face: from the front and from the back the outline is one."""
    body = trimesh.creation.box((12, 6, 4))
    knob = trimesh.creation.icosphere(3, 1.0).apply_translation((3, 1, 2))
    mesh = trimesh.util.concatenate([body, knob])
    cam = seen((0, 0, 0))
    mask = F.shadow(cam, mesh)
    inner = np.array([(3, 1, 3), (-4, -2, 2), (-4, 2, 2)], float)
    got = F.auto_camera(mesh, mask, marks=[(p, tuple(cam.project(p)[0])) for p in inner])
    off = np.linalg.norm(got.project(inner)[0] - cam.project(inner)[0], axis=1)
    assert got.overlap > .97 and off.max() * MM_PX < .15, (got.overlap, off * MM_PX)


def test_a_view_the_outline_cannot_settle_is_refused_without_marks():
    body = trimesh.creation.box((12, 6, 4))
    knob = trimesh.creation.icosphere(3, 1.0).apply_translation((3, 1, 2))
    mesh = trimesh.util.concatenate([body, knob])
    mask = F.shadow(seen((0, 0, 0)), mesh)
    try:
        F.auto_camera(mesh, mask)
    except ValueError as e:
        assert 'marks' in str(e), e
    else:
        raise AssertionError('a box seen face on was placed from its outline alone')


def test_a_filled_hole_and_a_missing_middle_are_errors():
    ring = np.zeros((200, 200), bool)
    y, x = np.mgrid[:200, :200]
    r = np.hypot(x - 100, y - 100)
    disc, ring = r < 80, (r < 80) & (r > 50)
    filled = F.regions(ring, disc, .1)
    assert filled['regions']['middle']['wider_mm'] > 3.0 and filled['worst_mm'] > 3.0, filled
    holed = F.regions(disc, ring, .1)
    assert holed['regions']['middle']['narrower_mm'] > 3.0, holed


def test_covered_and_inside_are_the_checkers_two_numbers():
    photo, build = np.zeros((200, 200), bool), np.zeros((200, 200), bool)
    photo[50:151, 50:151] = True
    build[50:151, 51:152] = True                      # one pixel off: within 1.5 % of the photo piece's 100 pixels
    assert F.covered_inside(photo, build) == (1.0, 1.0)
    half = photo.copy()
    half[:, 101:] = False
    covered, inside = F.covered_inside(photo, half)
    assert .4 < covered < .6 and inside == 1.0, (covered, inside)
    got = F.regions(photo, half, .1)
    assert (got['covered'], got['inside']) == (round(covered, 4), 1.0), got


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
