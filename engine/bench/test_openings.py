"""bench/openings.py: what shows through the build against the photo.  python engine/bench/test_openings.py"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, openings  # noqa: E402

CAM = camera.facing((200, 200), .05, (100, 100))                 # 20 px per mm, straight on


def photo(outer_px: int, hole_px: int) -> Image.Image:
    """A gold ring on a grey ground, as a shop photographs it."""
    im = Image.new('RGB', (200, 200), (64, 64, 64))
    d = ImageDraw.Draw(im)
    d.ellipse([100 - outer_px, 100 - outer_px, 100 + outer_px, 100 + outer_px], fill=(200, 160, 60))
    if hole_px:
        d.ellipse([100 - hole_px, 100 - hole_px, 100 + hole_px, 100 + hole_px], fill=(64, 64, 64))
    return im


def hoop(hole_mm: float) -> trimesh.Trimesh:
    return trimesh.creation.annulus(hole_mm, 4.0, height=1.0, sections=96)


def test_cut_plain_keeps_the_metal_and_the_hole():
    alpha = np.asarray(openings.cut_plain(photo(80, 40)))[..., 3]
    assert alpha[100, 40] == 255 and alpha[100, 100] == 0 and alpha[5, 5] == 0


def test_the_same_opening_is_no_problem():
    assert openings.compare(openings.cut_plain(photo(80, 40)), CAM, hoop(2.0))['problems'] == []


def test_a_narrow_opening_under_a_true_outline_is_named():
    problems = openings.compare(openings.cut_plain(photo(80, 40)), CAM, hoop(1.1))['problems']
    assert len(problems) == 1 and 'of the photo' in problems[0]


def test_a_closed_and_an_extra_opening_are_named():
    closed = openings.compare(openings.cut_plain(photo(80, 40)), CAM, trimesh.creation.cylinder(4.0, 1.0, sections=96))
    assert 'the build does not' in closed['problems'][0]
    extra = openings.compare(openings.cut_plain(photo(80, 0)), CAM, hoop(2.0))
    assert 'the photo does not' in extra['problems'][0]


def test_a_narrow_opening_in_one_of_a_pair_is_still_counted():
    im = Image.new('RGB', (400, 200), (64, 64, 64))
    d = ImageDraw.Draw(im)
    for x in (100, 300):
        d.ellipse([x - 90, 10, x + 90, 190], fill=(200, 160, 60))
    d.ellipse([60, 60, 140, 140], fill=(64, 64, 64))
    d.ellipse([295, 70, 307, 130], fill=(64, 64, 64))              # 12 px wide, as the far earring of a three-quarter pair
    cut = openings.cut_plain(im)
    assert len(openings.openings(np.asarray(cut)[..., 3] > 128)) == 2


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
