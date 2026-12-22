"""bench.chase: the photo's grooves come back as lines, and they are cut where they lie on the solid.

    uv run python engine/bench/test_chase.py            # no Blender, no network; some seconds
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import chase, clay
from bench.camera import facing

PX = 20                                   # photo px per mm
SIZE = 240                                # a 12 mm square seen flat
GOLD, DARK, WHITE, GREEN = (215, 160, 60), (110, 70, 20), (235, 235, 235), (20, 120, 60)


def _photo() -> Image.Image:
    """A gold plate with two cuts, a white plate and a green stone with lines of their own."""
    im = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 219, 219], fill=GOLD + (255,))
    d.line([(40, 60), (200, 60)], fill=DARK + (255,), width=3)
    d.line([(60, 100), (60, 190)], fill=DARK + (255,), width=3)
    d.rectangle([100, 100, 200, 200], fill=WHITE + (255,))
    d.line([(110, 150), (190, 150)], fill=DARK + (255,), width=3)
    d.ellipse([30, 30, 50, 50], fill=GREEN + (255,))
    return im


def _plate() -> clay.Clay:
    """Flat metal, top face at z = 1, over the same 10 mm square."""
    step = .08
    g = clay._grid(np.array([[-6, -6, -1], [6, 6, 1]]), step)
    p = np.stack(np.meshgrid(*(g.lo[k] + np.arange(g.shape[k]) * step for k in range(3)), indexing='ij'), -1)
    d = np.maximum.reduce([np.abs(p[..., 0]) - 5, np.abs(p[..., 1]) - 5, np.abs(p[..., 2]) - 1])
    return clay.Clay(d.astype(np.float32), g.lo, step)


def test_gold_mask_leaves_white_metal_and_stones_out():
    mask = chase.gold_mask(_photo())
    assert mask[60, 120] and mask[150, 40]
    assert not mask[130, 150], 'the white plate'
    assert not mask[40, 40], 'the green stone'


def test_dark_lines_finds_the_two_cuts_and_nothing_on_the_white_plate():
    paths = chase.dark_lines(_photo(), chase.gold_mask(_photo()))
    pts = np.vstack(paths)
    assert np.abs(pts[:, 1] - 60).min() < 3 and np.abs(pts[:, 0] - 60).min() < 3
    assert not ((pts[:, 0] > 110) & (pts[:, 0] < 190) & (np.abs(pts[:, 1] - 150) < 4)).any()


def test_an_empty_mask_names_the_problem():
    try:
        chase.dark_lines(_photo(), np.zeros((SIZE, SIZE), bool))
    except ValueError as e:
        assert 'no metal' in str(e)
    else:
        raise AssertionError('an empty mask was accepted')


def test_lines_cut_the_solid_under_the_photo_pixels():
    cam = facing((SIZE, SIZE), 1 / PX, (SIZE / 2, SIZE / 2))
    block = _plate()
    paths = chase.dark_lines(_photo(), chase.gold_mask(_photo()))
    lines = chase.on_clay(block, cam, paths)
    assert lines, 'the cuts lie on the plate'
    metal, _ = clay.finish(block)
    cut = clay.engrave(metal, lines, width=.3, depth=.2)
    assert cut.is_watertight and len(cut.split()) == 1
    # the groove along y = +3 mm (photo row 60) is now deeper than the plate's face, and the plate beside it is not
    at = lambda y: cut.ray.intersects_location([[0, y, 5]], [[0, 0, -1]])[0][:, 2].max()
    assert at(3.0) < 1 - .1
    assert at(2.3) > 1 - .02


def test_a_path_is_split_where_the_surface_falls_away():
    cam = facing((SIZE, SIZE), 1 / PX, (SIZE / 2, SIZE / 2))
    block = _plate()
    across = [np.array([[10, 120], [230, 120]])]          # starts and ends off the plate
    lines = chase.on_clay(block, cam, across)
    assert len(lines) == 1
    assert np.ptp(lines[0].points[:, 0]) < 10.2


if __name__ == '__main__':
    for name, test in [(n, f) for n, f in list(globals().items()) if n.startswith('test_')]:
        test()
        print('ok', name)
