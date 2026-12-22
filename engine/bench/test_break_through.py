"""bench/break_through.py: a hole through the outside that the photo does not show.  python engine/bench/test_break_through.py"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from export import Stone

from bench import break_through, camera, versions
from bench.checklist import Order
from bench.piece import Piece

PX = 20                                                            # per mm
GOLD, GROUND = (200, 160, 60), (64, 64, 64)
CAM = camera.facing((600, 600), 1 / PX, (300, 300))                # straight on: +X right, +Y up


def photo(*holes, size: int = 600) -> Image.Image:
    """A gold disc of 20 mm on a grey ground, with round holes (x, y, diameter) mm."""
    im = Image.new('RGB', (size, size), GROUND)
    d = ImageDraw.Draw(im)
    for x, y, wide, colour in [(0, 0, 20, GOLD), *((*h, GROUND) for h in holes)]:
        u, v, r = 300 + x * PX, 300 - y * PX, wide / 2 * PX
        d.ellipse([u - r, v - r, u + r, v + r], fill=colour)
    return im


def drill(x: float, y: float, wide: float, deep: float = 9.0, z: float = 0.0) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(wide / 2, deep, sections=48, transform=trimesh.transformations.translation_matrix((x, y, z)))


def piece(*drills, **more) -> Piece:
    disc = trimesh.creation.cylinder(10, 2, sections=192)
    metal = trimesh.boolean.difference([disc, *drills], engine='manifold') if drills else disc
    return Piece(metal, more.pop('stones', []), Order('pendant', design='disc'), CAM, [], **more)


def looks(found: dict) -> list[str]:
    return [n for n in found['notes'] if n.startswith('look at the photo')]


def test_a_sound_piece_passes():
    found = break_through.check(piece(), photo())
    assert found['problems'] == [] and not looks(found) and 'from 0.20 mm' in found['notes'][0], found


def test_a_drill_through_the_outside_is_named_with_its_size_place_and_stone():
    stone = Stone('round', (1.2,), (4.0, 1.0, 1.0))
    found = break_through.check(piece(drill(3, 1, .6), drill(4, 1, .5), stones=[stone]), photo())
    assert len(found['problems']) == 1, found                      # the drill under the stone is covered
    said = found['problems'][0]
    assert '(360, 280) px' in said and '1.0 mm from stone 1 (round 1.20 mm)' in said, said
    assert abs(float(said.split(' mm')[0].split()[-1]) - .6) < .1, said


def test_an_opening_that_the_photo_shows_too_passes():
    found = break_through.check(piece(drill(3, 1, 3)), photo((3, 1, 3)))
    assert found['problems'] == [] and not looks(found), found
    beside = break_through.check(piece(drill(3, 1, 3), drill(-4, 0, .6)), photo((3, 1, 3)))
    assert len(beside['problems']) == 1 and '(220, 300) px' in beside['problems'][0], beside


def test_a_small_opening_that_the_cut_out_closed_is_a_note_and_no_problem():
    im = photo((3, 1, .6))
    assert not break_through.read(im).clear[280, 360]               # the cut-out fills it: its colour is what is left
    found = break_through.check(piece(drill(3, 1, .6)), im)
    assert found['problems'] == [] and len(looks(found)) == 1 and '(360, 280) px' in looks(found)[0], found


def test_the_scale_of_the_photo_sets_the_smallest_hole():
    assert break_through.smallest_mm(100) == break_through.FILLS_MM and break_through.smallest_mm(5) == .8
    assert break_through.check(piece(drill(3, 1, .15)), photo())['problems'] == []
    small = photo().resize((150, 150), Image.LANCZOS)              # 5 px per mm, the camera of the large one
    assert break_through.check(piece(drill(3, 1, .6)), small)['problems'] == []
    assert len(break_through.check(piece(drill(3, 1, 1.2)), small)['problems']) == 1


def test_a_hole_with_metal_behind_it_is_not_seen_and_the_note_says_where_was_looked():
    found = break_through.check(piece(drill(3, 1, .6, deep=1, z=1)), photo())
    assert found['problems'] == [] and 'nowhere else' in found['notes'][0], found


def test_a_photo_that_cannot_be_used_is_reported_as_not_checked():
    noise = Image.fromarray(np.random.default_rng(0).integers(0, 255, (600, 600, 3), np.uint8))
    for bad, why in ((noise, 'preprocess.py'), (photo().crop((0, 0, 600, 560)), '600 x 560 px, the camera of disc')):
        found = break_through.check(piece(drill(3, 1, .6)), bad)
        assert found['problems'] == [] and 'not checked' in found['notes'][0] and why in found['notes'][0], found
    try:
        break_through.check(piece(), Image.new('RGBA', (600, 600)))
    except ValueError as e:
        assert 'no piece' in str(e)
    else:
        raise AssertionError('an empty cut-out was taken')


def drilled_band() -> tuple[Piece, Image.Image]:
    """A plain US 7 band drilled right through, looked at across the finger, and the photo of the same band undrilled."""
    metal = trimesh.creation.annulus(r_min=8.675, r_max=10.2, height=5, sections=192)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    metal = trimesh.boolean.difference([metal, drill(1, 0, .8, deep=30)], engine='manifold')
    im = Image.new('RGB', (600, 600), GROUND)
    ImageDraw.Draw(im).rectangle([300 - 10.2 * PX, 250, 300 + 10.2 * PX, 350], fill=GOLD)
    return Piece(metal, [], Order('ring', inner_diameter_mm=17.35, design='band'), CAM, []), im


def test_only_the_photo_stops_a_drilled_band_and_without_one_the_sign_off_says_so():
    piece, im = drilled_band()
    with tempfile.TemporaryDirectory() as d:
        held = versions.standard(piece, f'{d}/photo', im)
        assert not held['castable'] and len(held['failing']) == 1, held['failing']
        assert held['failing'][0].startswith('holes: hole of 0.') and '(319, 300) px' in held['failing'][0], held['failing']
        alone = versions.standard(piece, f'{d}/no_photo')
        assert alone['castable'], alone['failing']
        assert 'holes through the outside were not checked against a photo' in alone['notes'], alone['notes']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
