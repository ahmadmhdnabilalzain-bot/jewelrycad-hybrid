"""bench/patches.py: metal that only the photo or only the build has.  python engine/bench/test_patches.py"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import break_through, camera, patches
from bench.checklist import Order
from bench.piece import Piece

PX = 20                                                            # per mm
GOLD, GROUND = (200, 160, 60), (64, 64, 64)
CAM = camera.facing((600, 600), 1 / PX, (300, 300))                # straight on: +X right, +Y up
# the piece, mm: a disc with a notch from its top rim, a 0.8 mm stem under it with a 4 mm charm, a stone on its right rim
NOTCH, CHARM, STONE = (0.0, 6.0), (0.0, -11.8), (8.6, 0.0)


def photo(shift=(0.0, 0.0), zoom: float = 1.0, stone: bool = True) -> Image.Image:
    im = Image.new('RGB', (600, 600), GROUND)
    d = ImageDraw.Draw(im)

    def at(x: float, y: float) -> tuple:
        return (300 + (x * zoom + shift[0]) * PX, 300 - (y * zoom + shift[1]) * PX)

    def disc(x, y, wide, colour=GOLD):
        d.ellipse([*at(x - wide / 2, y + wide / 2), *at(x + wide / 2, y - wide / 2)], fill=colour)

    def bar(left, right, low, high, colour=GOLD):
        d.rectangle([*at(left, high), *at(right, low)], fill=colour)
    disc(0, 0, 16)
    bar(-.8, .8, 4, 9, GROUND)                                     # the notch: 1.6 mm, open at the rim
    bar(-.4, .4, -10.5, -7)                                          # the stem: the thinnest element
    disc(*CHARM, 4)
    if stone:
        disc(*STONE, 2.5)
    return im


def build(notch: bool = True, charm: bool = True, stone: bool = True) -> Piece:
    def cylinder(x, y, wide):
        return trimesh.creation.cylinder(wide / 2, 2, sections=128, transform=trimesh.transformations.translation_matrix((x, y, 0)))

    def box(x, y, wide, high, deep=2.0):
        return trimesh.creation.box((wide, high, deep), transform=trimesh.transformations.translation_matrix((x, y, 0)))
    metal = cylinder(0, 0, 16)
    if notch:
        metal = trimesh.boolean.difference([metal, box(0, 6.5, 1.6, 5, 9)], engine='manifold')
    add = [box(0, -8.75, .8, 3.5)] + ([cylinder(*CHARM, 4)] if charm else []) + ([cylinder(*STONE, 2.5)] if stone else [])
    return Piece(trimesh.boolean.union([metal, *add], engine='manifold'), [], Order('pendant', design='disc'), CAM, [])


def said(piece: Piece, shown: Image.Image) -> list[str]:
    return [n for n in break_through.check(piece, shown)['notes'] if 'only the' in n]


def near(line: str, x: float, y: float, reach_mm: float = 1.5) -> bool:
    u, v = (float(t) for t in line.split(' at (')[1].split(')')[0].split(', '))
    return np.hypot(u - (300 + x * PX), v - (300 - y * PX)) <= reach_mm * PX


def test_the_thinnest_element_is_read_off_the_photo():
    seen = ~break_through.read(photo()).clear
    assert abs(patches.thinnest_mm(seen, PX) - 0.8) <= .15, patches.thinnest_mm(seen, PX)


def test_a_sound_build_is_not_named_even_with_ordinary_camera_error():
    assert said(build(), photo()) == []
    for shift, zoom in (((.2, 0), 1.0), ((0, -.2), 1.0), ((.15, .15), 1.0), ((0, 0), 1.01), ((0, 0), .99)):
        assert said(build(), photo(shift, zoom)) == [], (shift, zoom, said(build(), photo(shift, zoom)))


def test_a_charm_left_out_is_named_with_its_place():
    lines = said(build(charm=False), photo())
    assert len(lines) == 1 and 'only the photo' in lines[0] and near(lines[0], *CHARM), lines


def test_a_gap_closed_up_is_named_with_its_place():
    lines = said(build(notch=False), photo())
    assert len(lines) == 1 and 'only the build' in lines[0] and near(lines[0], *NOTCH, reach_mm=2.5), lines


def test_a_stone_missing_from_the_outline_is_named_and_one_too_many_too():
    lines = said(build(stone=False), photo())
    assert len(lines) == 1 and 'only the photo' in lines[0] and near(lines[0], *STONE), lines
    lines = said(build(), photo(stone=False))
    assert len(lines) == 1 and 'only the build' in lines[0] and near(lines[0], *STONE), lines


def test_a_see_through_is_left_to_the_hole_check():
    metal = build().metal
    drilled = trimesh.boolean.difference([metal, trimesh.creation.cylinder(1.0, 9, sections=48, transform=trimesh.transformations.translation_matrix((-4, -1, 0)))], engine='manifold')
    piece = Piece(drilled, [], Order('pendant', design='disc'), CAM, [])
    assert said(piece, photo()) == [], said(piece, photo())


def test_a_broad_piece_does_not_hide_a_closed_gap():
    """Nothing thin on it: its thinnest element is the 3 mm bar left of the 1.6 mm gap."""
    seen = np.zeros((600, 600), bool)
    seen[200:400, 100:160] = seen[200:400, 192:500] = True
    seen[200:260, 100:500] = True
    built = seen.copy()
    built[260:400, 160:192] = True
    assert patches.thinnest_mm(seen, PX) >= 2.5, patches.thinnest_mm(seen, PX)
    assert [p['side'] for p in patches.apart(seen, built, PX)] == ['build']


def test_it_is_a_note_and_refuses_nothing():
    found = break_through.check(build(charm=False), photo())
    assert found['problems'] == [] and not found.get('remarks'), found
    line, = said(build(charm=False), photo())
    assert line.startswith('look at the photo: look here at (') and 'missing' not in line, line


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
