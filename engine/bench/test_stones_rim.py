"""Run from engine/: PYTHONPATH=. uv run --no-sync python bench/test_stones_rim.py"""
import numpy as np
from scipy import ndimage

from bench.stones_rim import rim_ratios

AT = [(80.0, 100.0), (220.0, 100.0)]
TURN = np.linspace(0, 2 * np.pi, 90, endpoint=False)
CIRCLE = np.stack([np.cos(TURN), np.sin(TURN)], 1)


def _picture(radius, shift=(0.0, 0.0), claws=False, blur=1.0, noise=2.0, seed=0, ink=80):
    y, x = np.mgrid[0:200, 0:300].astype(float)
    grey = np.full(x.shape, 215.0)
    for cx, cy in AT:
        r = np.hypot(x - cx - shift[0], y - cy - shift[1])
        grey[r < radius] = ink
        grey[r < .55 * radius] = ink + 60                       # a table inside the rim
        if claws:
            for a in (0, np.pi / 2, np.pi, 3 * np.pi / 2):     # balls over the rim, the same size whatever the stone
                grey[np.hypot(x - cx - 46 * np.cos(a), y - cy - 46 * np.sin(a)) < 13] = 240
    grey = ndimage.gaussian_filter(grey, blur) + np.random.default_rng(seed).normal(0, noise, x.shape)
    rgb = np.repeat(np.clip(grey, 0, 255).astype(np.uint8)[..., None], 3, 2)
    return np.dstack([rgb, np.full(x.shape, 255, np.uint8)])


def _girdles(radius):
    return [np.add(c, radius * CIRCLE) for c in AT]


def test_the_same_stones_read_as_the_same_size():
    got = rim_ratios(_picture(50, seed=1), _picture(50, seed=2, blur=.5, ink=110), _girdles(50))
    assert np.allclose(got, 1, atol=.01), got


def test_a_build_with_small_stones_is_told_by_how_much():
    for small in (.97, .95, .92, .88):
        got = rim_ratios(_picture(50, seed=1, claws=True), _picture(50 * small, seed=2, claws=True), _girdles(50 * small))
        assert np.allclose(got, 1 / small, atol=.012), (small, got)


def test_a_camera_a_few_pixels_off_does_not_change_the_size():
    got = rim_ratios(_picture(50, shift=(4, -3), seed=1), _picture(50, seed=2), _girdles(50))
    assert np.allclose(got, 1, atol=.012), got


def test_a_stone_with_no_rim_in_the_photo_reads_nan():
    blank = np.full((200, 300, 4), 215, np.uint8)
    assert np.isnan(rim_ratios(blank, _picture(50), _girdles(50))).all()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
