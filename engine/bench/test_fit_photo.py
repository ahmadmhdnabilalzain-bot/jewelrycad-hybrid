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
from bench import camera, fit_photo as F  # noqa: E402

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


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
