"""engine/bench/chase.py on drawn pictures: a groove is found in yellow and in white metal, and a coloured stone is not metal.

    python test_bench_chase.py           # from engine/, no Blender, no network
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from bench import chase


def disc(metal: tuple, groove: tuple, stone: tuple | None = None) -> Image.Image:
    im = Image.new('RGBA', (400, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([40, 40, 360, 360], fill=metal + (255,))
    d.line([(80, 200), (320, 200)], fill=groove + (255,), width=6)
    if stone:
        d.ellipse([170, 80, 230, 140], fill=stone + (255,))
    return im


def longest(photo) -> np.ndarray:
    return chase.dark_lines(photo, chase.gold_mask(photo))[0]


def test_a_groove_is_found_in_every_metal_colour():
    for metal, groove in [((212, 170, 90), (40, 30, 20)), ((216, 160, 135), (45, 28, 22)), ((196, 198, 202), (38, 38, 40))]:
        line = longest(disc(metal, groove))
        assert np.ptp(line[:, 0]) > 220 and abs(np.median(line[:, 1]) - 200) < 4, (metal, line)


def test_a_coloured_stone_on_white_metal_is_not_metal():
    mask = chase.gold_mask(disc((196, 198, 202), (38, 38, 40), stone=(30, 60, 180)))
    assert not mask[110, 200] and mask[300, 200]


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
