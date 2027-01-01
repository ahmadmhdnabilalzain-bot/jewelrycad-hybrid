"""bench/break_through.py: a hole through the outside that the photo does not show.  python engine/bench/test_break_through.py"""
import sys
import tempfile
from dataclasses import replace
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


def test_a_window_half_shut_or_missing_is_named_with_its_place():
    """rg230: the outline lay on the photo's and two see-through openings were 60 and 80 % shut; nothing asked."""
    shut = break_through.check(piece(drill(3, 1, 1.8)), photo((3, 1, 3)))['problems']
    assert len(shut) == 1 and '(360, 280) px' in shut[0] and "0.34 of the photo's" in shut[0], shut
    gone = break_through.check(piece(), photo((3, 1, 3)))['problems']
    assert len(gone) == 1 and '(360, 280) px' in gone[0] and 'the build does not' in gone[0], gone


def test_a_band_of_the_grounds_colour_on_an_opaque_stone_is_a_note_and_nothing_else_is():
    """met238030: the pale band of an agate has the grey of the museum's paper, and was read as an opening."""
    def agate(wide, material='banded_agate'):
        return piece(stones=[Stone('cabochon', (wide, wide), (3.0, 1.0, 1.0), (0, 0, 1), 'bezel', (1, 0, 0), material=material)])
    band = photo((3, 1, 3))
    found = break_through.check(agate(5), band)
    assert found['problems'] == [] and '(360, 280) px' in looks(found)[0] and 'opaque stone' in looks(found)[0], found
    for wrong in (agate(2.8), agate(5, 'diamond'), piece()):                    # past its edge; clear; no stone
        said = break_through.check(wrong, band)['problems']
        assert len(said) == 1 and 'the build does not' in said[0], said
    two = break_through.check(agate(5), photo((3, 1, 3), (-5, 0, 3)))['problems']
    assert len(two) == 1 and '(200, 300) px' in two[0], two                       # the stone excuses no opening elsewhere


def test_a_small_window_and_a_nearly_shut_one_are_told_by_their_share():
    """rg230's second window was 0.23 % of the piece's pixels, under bench.openings' 0.3 %; a window nearly shut is not
    'missing'."""
    small = break_through.check(piece(drill(3, 1, .5)), photo((3, 1, 1.05)))['problems']
    assert len(small) == 1 and "of the photo's" in small[0], small
    nearly = break_through.check(piece(drill(3, 1, .5)), photo((3, 1, 3)))['problems']
    assert len(nearly) == 1 and "of the photo's" in nearly[0], nearly


def test_painted_black_is_an_opening_and_a_black_reflection_is_metal_and_is_said():
    """rg230's cut-out paints its openings pure black; ring008's polished rails mirror pure black, fading into the gold."""
    painted = photo().convert('RGB')
    ImageDraw.Draw(painted).ellipse([330, 250, 390, 310], fill=(0, 0, 0))
    gone = break_through.check(piece(), painted)
    assert len(gone['problems']) == 1 and 'the build does not' in gone['problems'][0] and not looks(gone), gone
    assert not break_through.check(piece(drill(3, 1, 3)), painted)['problems']
    mirror = photo().convert('RGB')
    d = ImageDraw.Draw(mirror)
    for k in range(20, -1, -1):                                    # gold to black over 20 px
        d.ellipse([330 - k, 250 - k, 390 + k, 310 + k], fill=tuple(int(c * k / 20) for c in GOLD))
    kept = break_through.check(piece(), mirror)
    assert not kept['problems'] and len(looks(kept)) == 1 and '(360, 280) px' in looks(kept)[0], kept
    asked = [n for n in kept['notes'] if n.startswith('ask the customer')]                   # 6.1 mm of black on metal
    assert len(asked) == 1 and '(360, 280) px' in asked[0], kept
    drilled = break_through.check(piece(drill(3, 1, 3)), mirror)       # a hole there is still asked about
    assert not any(n.startswith('ask the customer') for n in drilled['notes']), drilled
    assert drilled['problems'] or any('The build sees through' in n for n in looks(drilled)), drilled


def test_a_slot_narrower_than_casting_keeps_open_is_refused_by_that_name():
    """A 0.3 mm slot on the photo cannot be cast (0.4 mm, cast.hole.min_stuller): a build at 0.6 is still refused, and
    says why the photo's size is out of reach. A wide window that is merely too wide does not say it."""
    im = photo()
    ImageDraw.Draw(im).rectangle([270, 297, 329, 302], fill=GROUND)                 # 3 x 0.3 mm in the middle
    cut = trimesh.creation.box((3.0, 0.6, 9.0))
    said = break_through.check(piece(cut), im)['problems']
    assert len(said) == 1 and '0.30 mm wide' in said[0] and 'cast.hole.min_stuller' in said[0], said
    wide = break_through.check(piece(drill(3, 1, 3.6)), photo((3, 1, 3)))['problems']
    assert wide and not any('cast.hole' in line for line in wide), wide


def test_a_declared_widening_passes_at_the_floor_only_and_tells_the_customer():
    """The same 0.3 mm slot: declared widened in the reading, a build at 0.4 mm passes and the sheet says it; a build
    wider than the floor, a longer one, a shut one and one nobody declared are refused."""
    im = photo()
    ImageDraw.Draw(im).rectangle([270, 297, 329, 302], fill=GROUND)

    def cut(long: float, wide: float):
        return piece(trimesh.creation.box((long, wide, 9.0)))
    found = break_through.check(cut(3.0, .45), im, widened=True)
    assert found['problems'] == [] and len(found['remarks']) == 1 and 'widened to 0.4 mm' in found['remarks'][0], found
    assert break_through.check(cut(3.0, .45), im)['problems'], 'undeclared stays refused'
    for wrong in (cut(3.0, .8), cut(6.0, .45), piece()):
        assert break_through.check(wrong, im, widened=True)['problems']
    assert not break_through.check(piece(), photo(), widened=True).get('remarks'), 'nothing widened, nothing told'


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


def test_a_photo_that_cannot_be_used_fails_the_piece_and_names_the_tool():
    noise = Image.fromarray(np.random.default_rng(0).integers(0, 255, (600, 600, 3), np.uint8))
    found = break_through.check(piece(drill(3, 1, .6)), noise)
    assert len(found['problems']) == 1 and 'not checked' in found['problems'][0] and 'preprocess.py' in found['problems'][0], found
    try:
        break_through.check(piece(), Image.new('RGBA', (600, 600)))
    except ValueError as e:
        assert 'no piece' in str(e)
    else:
        raise AssertionError('an empty cut-out was taken')


def forged(**camera_fields) -> list[str]:
    """What is said of a drilled disc whose build brings a false camera."""
    return break_through.check(replace(piece(drill(3, 1, .6)), camera=replace(CAM, **camera_fields)), photo())['problems']


def test_a_forged_camera_is_a_problem_and_never_silences_the_check():
    for name in ('focal', 'dist', 'width', 'height'):
        for value in (0, -5.0, float('nan'), float('inf')):
            assert any(f'camera {name} is' in p for p in forged(**{name: value})), (name, value)
    for name in ('cx', 'cy'):
        for value in (float('nan'), float('inf'), 1e20, -1e20):
            assert f'camera {name} is' in forged(**{name: value})[0], (name, value)
    for rot in (np.diag((1., 1, -1)), np.eye(3) * .01, np.zeros((3, 3)), np.full((3, 3), np.nan), np.eye(2)):
        assert 'not a rotation' in forged(rot=rot)[0], rot
    assert '600 x 600 px, the camera of disc was fitted on 600 x 500' in forged(height=500)[0]
    assert 'inside the piece' in forged(dist=.5)[0]
    # finite numbers that make every hole too small to judge, or look past the piece
    for fields in ({'focal': CAM.focal / 50}, {'dist': CAM.dist * 50}, {'width': 60000, 'height': 60000}):
        assert 'only holes over' in forged(**fields)[0], fields
    for fields in ({'focal': CAM.focal / 4}, {'focal': CAM.focal * 50}, {'dist': 40.0}, {'cx': 480.0}, {'cx': 5000.0}):
        assert 'does not show the piece where' in forged(**fields)[0], fields


def with_strays(mesh: trimesh.Trimesh, at) -> trimesh.Trimesh:
    """The same metal with ten times as many vertices that no face uses, all at one place."""
    strays = np.tile(np.array(at, float), (10 * len(mesh.vertices), 1))
    return trimesh.Trimesh(np.vstack([mesh.vertices, strays]), mesh.faces, process=False)


def test_vertices_that_no_face_uses_move_neither_scale_nor_frame():
    true = piece(drill(3, 1, .6))
    said = break_through.check(true, photo())['problems']
    assert len(said) == 1, said
    for at in ((0, 0, -1e6), (0, 0, 1999), (0, 0, 1e6), (1e6, 0, 0)):
        assert break_through.check(replace(true, metal=with_strays(true.metal, at)), photo())['problems'] == said, at


def test_nan_and_nothing_are_never_an_overlap():
    true = piece(drill(3, 1, .6))
    for at in (np.nan, np.inf, 1e200):
        away = true.metal.copy()
        away.vertices = away.vertices + [at, 0, 0]
        assert not break_through._in_frame(replace(true, metal=away)) >= break_through.MIN_OVERLAP, at
    kept = break_through._overlap
    try:
        break_through._overlap = lambda *_: float('nan')
        assert 'does not show the piece where' in break_through.check(true, photo())['problems'][0]
    finally:
        break_through._overlap = kept


def test_a_scale_that_judges_no_real_hole_is_a_problem():
    tiny = photo().resize((60, 60), Image.LANCZOS)                 # 2 px per mm: 2 mm is the smallest hole
    said = break_through.check(piece(drill(3, 1, .6)), tiny)['problems']
    assert len(said) == 1 and 'only holes over 2.00 mm' in said[0], said


def test_a_pose_that_shrinks_the_casting_in_the_picture_shrinks_no_hole():
    small = replace(piece(drill(3, 1, .6)), poses=(np.diag((.1, .1, .1, 1.)),), camera=replace(CAM, focal=CAM.focal * 10))
    said = break_through.check(small, photo())['problems']
    assert len(said) == 1 and abs(float(said[0].split(' mm')[0].split()[-1]) - .6) < .1, said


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
