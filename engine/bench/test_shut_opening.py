"""bench/shut_opening.py: an opening the build shut, with metal behind it.  python engine/bench/test_shut_opening.py"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import break_through, camera, reading, shut_opening, versions
from bench.checklist import Order
from bench.piece import Piece

PX, SIZE = 40, (800, 800)
GOLD, GROUND = (200, 160, 60), (64, 64, 64)
WINDOW = (2.0, 1.4)                                                # mm, in the middle of the front plate


def cam(tilt: float = 0.0) -> camera.Camera:
    return camera.facing(SIZE, 1 / PX, (400, 400), tilt_deg=(tilt, 0.0))


def box(size, at=(0, 0, 0)) -> trimesh.Trimesh:
    return trimesh.creation.box(size, transform=trimesh.transformations.translation_matrix(at))


def piece(*cut, add=(), tilt: float = 0.0, thick: float = 0.6, back: float = -3.0) -> Piece:
    """A plate of 12 x 12 mm, its face at z = 0, a post, and a larger plate behind it that hides any opening."""
    front = box((12, 12, thick), (0, 0, -thick / 2))
    if cut:
        front = trimesh.boolean.difference([front, *cut], engine='manifold')
    metal = trimesh.boolean.union([front, box((2, 2, -back), (4.5, 4.5, back / 2)), box((16, 16, 1), (0, 0, back - .5)), *add],
                                  engine='manifold')
    return Piece(metal, [], Order('pendant', design='two plates'), cam(tilt), [])


def hole(x: float = 0, y: float = 0, deep: float = 2.0, share: float = 1.0) -> trimesh.Trimesh:
    return box((WINDOW[0] * share, WINDOW[1], 2 * deep), (x, y, 0))


def photo(of: Piece) -> Image.Image:
    from bench import look
    seen = look.silhouette(of.camera, of.metal, width=SIZE[0])
    return Image.fromarray(np.where(seen[..., None], np.uint8(GOLD), np.uint8(GROUND)))


def outline(tilt: float = 0.0, x: float = 0, y: float = 0) -> list:
    w, h = WINDOW
    corners = [(x + a * w / 2, y + b * h / 2, 0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return np.round(cam(tilt).project(corners)[0]).astype(int).tolist()


def said(of: Piece, traced=None, tilt: float = 0.0, **more) -> dict:
    return shut_opening.check(of, ([traced or outline(tilt)], []), photo(of), **more)


def test_a_solid_plate_before_metal_passes_every_mask_and_is_refused_here():
    """The planted fault, as rg193 had it: the photo's opening has metal behind it, the build is a solid plate."""
    seen = photo(piece(hole()))
    assert break_through.check(piece(), seen)['problems'] == [], 'or this check is not needed'
    found = shut_opening.check(piece(), ([outline()], []), seen)
    assert len(found['problems']) == 1 and '(400, 400) px' in found['problems'][0] and 'closed there: 0%' in found['problems'][0], found


def test_the_same_place_cut_through_passes_without_a_word():
    assert said(piece(hole())) == {'problems': [], 'notes': []}


def test_an_opening_seen_aslant_that_shows_only_its_own_wall_is_open():
    """rg193's own case: nothing behind it is seen, only the wall of the cut."""
    for tilt in (55.0, -55.0):
        thick = piece(hole(deep=2.0), tilt=tilt, thick=1.6)
        assert said(thick, tilt=tilt)['problems'] == [], tilt
        assert said(piece(tilt=tilt, thick=1.6), tilt=tilt)['problems'], tilt


def test_a_claw_before_a_solid_plate_opens_nothing():
    """What stands on the face hides part of it, and its edge is no edge of an opening."""
    claw = trimesh.creation.cylinder(.35, 3, sections=64, transform=trimesh.transformations.translation_matrix((-.8, .5, 1)))
    assert said(piece(add=[claw]))['problems']
    assert said(piece(add=[claw], tilt=40.0), tilt=40.0)['problems']
    assert said(piece(hole(), add=[box((.6, 6, .6), (-.7, 0, 1))]))['problems'] == []


def test_a_lump_on_the_plate_is_not_taken_for_an_opening():
    assert said(piece(add=[box((1.6, 1.0, 1.0), (0, 0, .2))]))['problems']


def test_a_shallow_pocket_is_said_and_not_refused():
    shallow = said(piece(hole(deep=.25)))
    assert shallow['problems'] == [] and len(shallow['notes']) == 1 and '0.25 mm deep' in shallow['notes'][0], shallow
    assert 'blind pocket' in shallow['notes'][0]


def test_a_camera_a_little_off_changes_neither_answer():
    for x, y in ((.12, 0), (-.12, .1), (0, -.15)):
        assert said(piece(hole(x, y)))['problems'] == [], (x, y)
        assert said(piece(), outline(x=x, y=y))['problems'], (x, y)


def test_the_opening_in_the_wrong_place_is_refused():
    assert said(piece(hole(3.2, 0)))['problems']


def test_a_trace_too_narrow_or_outside_the_photo_is_said():
    thin = said(piece(), [[380, 398], [420, 398], [420, 404], [380, 404]])
    assert thin['problems'] == [] and 'too narrow to tell' in thin['notes'][0], thin
    assert 'outside the photo' in said(piece(), [[700, 700], [900, 700], [900, 780]])['problems'][0]


def test_a_domed_plate_is_one_face():
    dome = trimesh.creation.icosphere(subdivisions=6, radius=8)
    dome.apply_translation((0, 0, -8))
    shut = replace(piece(), metal=dome)
    cut = replace(shut, metal=trimesh.boolean.difference([dome, hole(deep=1.0)], engine='manifold'))
    assert said(shut)['problems'] and said(cut)['problems'] == []


def test_a_false_camera_is_left_to_break_through():
    for wrong in ({'focal': float('nan')}, {'dist': -5.0}, {'width': 0}, {'cx': 5000.0}):
        bad = replace(piece(), camera=replace(cam(), **wrong))
        assert shut_opening.check(bad, ([outline()], []), photo(piece())) == {'problems': [], 'notes': []}, wrong
        assert break_through.check(bad, photo(piece()))['problems'], wrong


ROW = {'name': 'openwork.pierced_sheet', 'count': 1, 'technique': 'plain', 'role': 'main'}


def read(**more):
    return reading.parse({'kind': 'pendant', 'worn': 'on a chain', 'metal': '18k yellow', 'size': 'not given',
                          'elements': [{**ROW, **more}]}, 'reading.yaml').elements


def test_the_reading_carries_the_outlines_and_refuses_others():
    outlines, bare = shut_opening.traced(read(openings=[outline()]))
    assert outlines == [tuple(map(tuple, outline()))] and bare == []
    assert shut_opening.traced([{**ROW, 'openings': [outline()]}])[0] == [outline()]         # a plain mapping, as versions takes it
    for wrong in ('x', [[[1, 2], [3, 4]]], [[[1, 2], [3, 4], [5, 6.5]]], [[[1, 1], [2, 2], [3, 3]]], [[[-1, 2], [3, 4], [9, 1]]]):
        try:
            read(openings=wrong)
        except reading.ReadingError as e:
            assert 'opening' in str(e)
        else:
            raise AssertionError(wrong)


def test_openwork_without_a_trace_is_named():
    outlines, bare = shut_opening.traced(read())
    found = shut_opening.check(piece(), (outlines, bare), photo(piece()))
    assert found['problems'] == [] and 'openwork.pierced_sheet: no opening of it is traced' in found['notes'][0], found


def test_the_sign_off_refuses_the_shut_one_and_takes_the_cut_one():
    seen = photo(piece(hole()))
    with tempfile.TemporaryDirectory() as d:
        for name, of, refused in (('shut', piece(), True), ('cut', piece(hole()), False)):
            report = versions.standard(of, f'{d}/{name}', seen, elements=read(openings=[outline()]))
            assert any(f.startswith('holes: opening traced at') for f in report['failing']) == refused, (name, report['failing'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
