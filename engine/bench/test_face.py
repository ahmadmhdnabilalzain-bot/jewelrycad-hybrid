"""bench.face: a landmark, a crease and a plane are measured where they are.

    uv run --no-sync python engine/bench/test_face.py          # no Blender, seconds
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, face, figure  # noqa: E402

PX_MM = 0.05
CAM = camera.facing((200, 200), PX_MM, (100.0, 100.0))


def world(points) -> np.ndarray:
    """Camera coordinates (x right, y up, z towards the lens, mm) as piece coordinates."""
    return np.asarray(points, float) @ CAM.rot


def relief(height, half: float = 4.0, step: float = 0.04) -> trimesh.Trimesh:
    """A sheet z = height(x, y) facing the lens."""
    s = np.arange(-half, half + step / 2, step)
    n = len(s)
    x, y = np.meshgrid(s, s)
    v = world(np.stack([x, y, height(x, y)], -1).reshape(-1, 3))
    i = np.arange(n * n).reshape(n, n)
    a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
    faces = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)])
    return trimesh.Trimesh(v, faces, process=False)


def pixel(x: float, y: float, z: float = 0.0) -> np.ndarray:
    return CAM.project(world((x, y, z)))[0]


def groove(x, y):
    """A sharp V, 0.6 mm wide and 0.3 deep, along y at x = 0."""
    return -0.3 * np.clip(1 - np.abs(x) / 0.3, 0, None)


def swell(x, y):
    """The same depth as a soft hollow: no line in it."""
    return -0.3 * np.exp(-(x / 1.2) ** 2)


def line(x: float):
    return [pixel(x, -2.0), pixel(x, 2.0)]


GROOVED = figure.see(CAM, relief(groove))


def crease(seen, x: float, **kw) -> dict:
    return face.check(CAM, seen, creases={'c': face.Crease(line(x), **kw)})['creases']['c']


def test_a_sharp_groove_traced_on_itself_is_found():
    c = crease(GROOVED, 0.0)
    assert c['ok'] and c['found'] > 0.95 and c['p90_mm'] < 0.1 and c['chance'] < 0.05, c


def test_a_groove_beside_its_trace_is_measured():
    c = crease(GROOVED, 0.7)
    assert not c['ok'] and c['found'] > 0.95 and abs(c['p50_mm'] - 0.55) < 0.25, c


def test_a_soft_hollow_is_not_a_crease():
    c = crease(figure.see(CAM, relief(swell)), 0.0)
    assert not c['ok'] and c['found'] < 0.05, c


def test_a_steep_flank_is_no_step():
    c = crease(figure.see(CAM, relief(lambda x, y: 1.4 * x)), 0.0)
    assert c['found'] < 0.05, c


def test_a_step_is_found():
    c = crease(figure.see(CAM, relief(lambda x, y: np.where(x > 0, 0.4, 0.0))), 0.0)
    assert c['ok'] and c['found'] > 0.95, c


def test_a_landmark_is_measured_and_a_hidden_one_is_refused():
    marks = dict(near=face.Mark(tuple(pixel(1.0, 1.0)), tuple(world((1.0, 1.0, 0.0)))),
                 far=face.Mark(tuple(pixel(2.0, 1.0)), tuple(world((1.0, 1.0, 0.0)))),
                 under=face.Mark(tuple(pixel(1.0, -1.0)), tuple(world((1.0, -1.0, -1.0)))),
                 over=face.Mark(tuple(pixel(-1.0, -1.0)), tuple(world((-1.0, -1.0, 1.0)))))
    r = face.check(CAM, GROOVED, marks=marks)
    m = r['marks']
    assert m['near']['ok'] and m['near']['miss_mm'] < 0.01, m
    assert not m['far']['ok'] and abs(m['far']['miss_mm'] - 1.0) < 0.05, m
    assert not m['under']['ok'] and not m['under']['visible'], m
    assert not m['over']['ok'] and not m['over']['visible'], m
    assert r['failing'] == ['mark far', 'mark under', 'mark over'], r['failing']


def test_a_plane_is_flat_and_a_dome_is_not():
    square = [pixel(-2, -2), pixel(2, -2), pixel(2, 2), pixel(-2, 2)]
    flat = face.check(CAM, figure.see(CAM, relief(lambda x, y: 0.2 * x)), planes={'p': square})['planes']['p']
    dome = face.check(CAM, figure.see(CAM, relief(lambda x, y: -0.1 * (x * x + y * y))), planes={'p': square})
    assert flat['ok'] and flat['rms_mm'] < 0.03, flat
    assert not dome['planes']['p']['ok'], dome


def test_the_report_reads_and_draws():
    r = face.check(CAM, GROOVED, creases={'mouth': face.Crease(line(0.0))})
    assert 'mouth' in face.table(r)
    from PIL import Image
    assert face.overlay(Image.new('RGB', (200, 200), 'white'), r).size == (400, 400)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
