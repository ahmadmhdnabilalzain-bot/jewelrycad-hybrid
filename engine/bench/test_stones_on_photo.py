"""The stone finder on fields drawn here, so every place and size is known.

    uv run python engine/bench/test_stones_on_photo.py      # no Blender, no network; about a minute
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clay as C
from bench import stones_on_photo as S
from bench.camera import facing
from bench.pave import Field

GOLD, WHITE = np.array([205., 150, 75]), np.array([95., 95, 97])
SIDE, PITCH, EDGE = 400, 50, 35
OUTLINE = [(EDGE, EDGE), (SIDE - EDGE, EDGE), (SIDE - EDGE, SIDE - EDGE), (EDGE, SIDE - EDGE)]
CAM = facing((SIDE, SIDE), 0.025, (SIDE / 2, SIDE / 2))       # 40 px per mm


def _grid(fine: int = 2) -> tuple[np.ndarray, np.ndarray]:
    q = (np.arange(SIDE * fine) + .5) / fine
    return np.meshgrid(q, q)


def _stone(img, x, y, at, across, rng, tilt=1.0):
    """A brilliant: eight wedges in two rings and a table, each its own grey. tilt: short over long axis, long one level."""
    u, v = (x - at[0]) / (across / 2), (y - at[1]) / (across / 2 * tilt)
    r, wedge = np.hypot(u, v), ((np.arctan2(v, u) / (2 * np.pi) % 1) * 16).astype(int)
    greys = rng.uniform(130, 255, (3, 16))
    here = r < 1
    img[here] = greys[np.digitize(r[here], (.35, .7)), wedge[here]][:, None] * [.97, .99, 1.0]


def _bead(img, x, y, at, across, metal):
    """A polished ball: dark at its rim, one soft light on it."""
    r = np.hypot(x - at[0], y - at[1]) / (across / 2)
    glint = np.exp(-((x - at[0] + across * .12) ** 2 + (y - at[1] + across * .12) ** 2) / (2 * (across * .16) ** 2))
    here = r < 1
    img[here] = np.clip(metal * (1.25 - .7 * r[here] ** 2)[:, None] + 120 * glint[here][:, None], 0, 255)


def _photo(img) -> np.ndarray:
    small = img.reshape(SIDE, 2, SIDE, 2, 3).mean((1, 3))
    noise = np.random.default_rng(5).normal(0, 3, small.shape)
    return np.clip(ndimage.gaussian_filter(small, (.6, .6, 0)) + noise, 0, 255).astype(np.uint8)


def field(metal, tilt=1.0) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(photo, stones' places, their sizes, the places left bare). Rows in honeycomb, 36 px at the left to 46 at the
    right, a bead in every three-cornered gap, two places without a stone."""
    rng = np.random.default_rng(3)
    x, y = _grid()
    img = np.empty((*x.shape, 3))
    img[:] = metal * .8
    places = np.array([(65 + PITCH * i + PITCH / 2 * (j % 2), 65 + PITCH * .87 * j) for j in range(7) for i in range(6)
                       if 65 + PITCH * i + PITCH / 2 * (j % 2) < SIDE - 60])
    bare = np.zeros(len(places), bool)
    bare[[14, 27]] = True
    size = 36 + 10 * (places[:, 0] - 65) / (SIDE - 130)
    for (a, b) in places:
        for down in (-1, 1):
            _bead(img, x, y, (a, b + down * PITCH * .577), 13, metal)
    for at, across in zip(places[~bare], size[~bare]):
        _stone(img, x, y, at, across, rng, tilt)
    return _photo(img), places[~bare], size[~bare], places[bare]


def _matched(found, places) -> tuple[np.ndarray, np.ndarray]:
    return cKDTree(found.pixels).query(places)


def test_every_stone_and_no_bead():
    for name, metal in (('gold', GOLD), ('white metal', WHITE)):
        photo, places, size, bare = field(metal)
        found = S.find_stones(photo, OUTLINE)
        far, i = _matched(found, places)
        assert len(found.pixels) == len(places), f'{name}: {found.why}, {len(places)} were drawn'
        assert far.max() < 3, f'{name}: a centre is {far.max():.1f} px off'
        off = found.seen_px[i] / size - 1
        assert np.abs(off).max() < .12, f'{name}: a size is {np.abs(off).max():.0%} off'
        assert _matched(found, bare)[0].min() > 30, f'{name}: a stone in a bare place'
        assert found.confidence.min() > .6 and found.confidence.max() <= 1, f'{name}: {found.confidence.min():.2f}'


def test_a_tilted_stone_keeps_its_diameter():
    photo, places, size, _ = field(GOLD, tilt=.7)
    found = S.find_stones(photo, OUTLINE)
    far, i = _matched(found, places)
    assert len(found.pixels) == len(places) and far.max() < 4, found.why
    assert abs(np.median(found.seen_px[i] / size) - 1) < .08, 'the long axis is the diameter'


def test_polished_balls_are_no_stones():
    x, y = _grid()
    img = np.empty((*x.shape, 3))
    img[:] = WHITE * .5
    for a in range(65, SIDE - 40, 45):
        for b in range(65, SIDE - 40, 45):
            _bead(img, x, y, (a, b), 40, WHITE * 1.6)
    found = S.find_stones(_photo(img), OUTLINE)
    assert not len(found.pixels) and 'polished' in found.why, found.why


def test_too_few_pixels_says_the_number():
    for metal in (GOLD, WHITE):
        photo, *_ = field(metal)
        for smaller in (3, 5):                 # 8 px stones run together into discs that could pass for larger stones
            side = SIDE // smaller
            small = np.asarray(Image.fromarray(photo).resize((side, side), Image.LANCZOS))
            found = S.find_stones(small, np.array(OUTLINE) / smaller)
            assert not len(found.pixels) and not len(found.seen_px) and not len(found.confidence), found.why
            assert f'{S.LEAST_PX:.0f} are needed' in found.why, found.why


def test_plain_metal_and_fretwork_give_nothing():
    x, y = _grid()
    plain = np.empty((*x.shape, 3))
    plain[:] = GOLD
    plain *= (.8 + .3 * np.sin(x / 60 + y / 90))[..., None]
    photo = _photo(plain)
    assert not len(S.find_stones(photo, OUTLINE).pixels)
    holes = (np.arange(SIDE) // 14 % 3 == 0)[:, None] & (np.arange(SIDE) // 14 % 3 == 0)
    cut = np.dstack([np.where(holes[..., None], 255, photo), np.where(holes, 0, 255)]).astype(np.uint8)
    assert not len(S.find_stones(cut, OUTLINE).pixels), 'the ground seen through a hole is no stone'


def test_it_feeds_a_pave_field():
    photo, places, size, _ = field(GOLD)
    found = S.find_stones(photo, OUTLINE)
    clay = C._from_mesh(trimesh.creation.box((10, 10, 2)), .1, None)
    at = C.pick(clay, CAM, found.pixels)
    seen = found.seen_mm(CAM, at)
    coat = Field('coat', (C.patch(clay, CAM, OUTLINE),), (1.2, 1.1, 1.0), lay='centres', at=at, seen_mm=seen)
    _, i = _matched(found, places)
    assert np.abs(CAM.project(coat.at)[0] - found.pixels).max() < .1
    assert np.abs(coat.seen_mm[i] / (size / CAM.px_per_mm) - 1).max() < .13
    assert S.over_photo(photo, found, OUTLINE).size == (2 * (SIDE - 2 * EDGE),) * 2


def _refuses(text, call):
    try:
        call()
    except ValueError as e:
        assert text in str(e), e
    else:
        raise AssertionError(f'no error that says {text!r}')


def test_wrong_input_raises():
    photo = np.zeros((SIDE, SIDE, 3), np.uint8)
    _refuses('crosses itself', lambda: S.find_stones(photo, [(50, 50), (200, 200), (200, 50), (50, 200)]))
    _refuses('outside the photo', lambda: S.find_stones(photo, [(50, 50), (500, 50), (500, 200)]))
    _refuses('3 or more', lambda: S.find_stones(photo, [(50, 50), (90, 50)]))
    _refuses('uint8', lambda: S.find_stones(photo / 255., OUTLINE))
    _refuses('too few for one stone', lambda: S.find_stones(photo, [(50, 50), (56, 50), (56, 56)]))
    _refuses('0 stones', lambda: S.find_stones(photo, OUTLINE).seen_mm(CAM, np.zeros((0, 3))))


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
