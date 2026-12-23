"""bench.photo_strokes on drawn faces only: what is drawn on the face is cut into the metal, where and as wide as drawn.

    python test_bench_photo_strokes.py          # from engine/, no Blender, no network
"""
from __future__ import annotations

import numpy as np
import shapely
import trimesh
from PIL import Image, ImageDraw
from shapely.geometry import LineString, Point, Polygon

from bench import photo_strokes, rectify, relief
from bench.trace import Flat

S, V, PPM = (-5.0, 5.0), (-4.0, 4.0), 100
RING = [(3 * np.cos(a), 3 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 97)]
BAR = [(-1.8, -1.2), (1.8, 1.2)]
DISC_AT, DISC_R = (-1.2, 1.2), 0.8
FIELD = [(-4.5, -3.6), (4.5, -3.6), (4.5, 3.6), (-4.5, 3.6)]
DRAWN = shapely.union_all([LineString(RING).buffer(.2), LineString(BAR).buffer(.25), Point(DISC_AT).buffer(DISC_R)])


def px(p):
    return ((p[0] - S[0]) * PPM, (V[1] - p[1]) * PPM)


def face(draw: bool = True, dark: bool = True) -> rectify.FlatPicture:
    """A gold face under uneven light with a ring, a bar and a filled disc, darker (engraved) or lighter (raised)."""
    w, h = int((S[1] - S[0]) * PPM), int((V[1] - V[0]) * PPM)
    im = Image.new('L', (w, h), 150)
    if draw:
        d, ink = ImageDraw.Draw(im), 40 if dark else 240
        d.line([px(p) for p in RING], fill=ink, width=40, joint='curve')
        d.line([px(p) for p in BAR], fill=ink, width=50)
        for end in BAR:
            d.ellipse([*px((end[0] - .25, end[1] + .25)), *px((end[0] + .25, end[1] - .25))], fill=ink)
        d.ellipse([*px((DISC_AT[0] - DISC_R, DISC_AT[1] + DISC_R)), *px((DISC_AT[0] + DISC_R, DISC_AT[1] - DISC_R))],
                  fill=ink)
    light = np.linspace(-25, 25, w)[None, :]                    # one side of the face lit more than the other
    grey = np.clip(np.asarray(im, float) + light, 0, 255).astype(np.uint8)
    corners = [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)]
    return rectify.FlatPicture(Image.fromarray(grey).convert('RGB'), rectify.from_corners(corners, S, V), PPM)


def refused(call, needle: str) -> None:
    try:
        call()
    except ValueError as e:
        assert needle in str(e), e
        return
    raise AssertionError(f'not refused; wanted {needle!r}')


def test_the_drawing_is_cut_where_it_was_drawn():
    motif = photo_strokes.read(face(), FIELD, depth=0.3)
    plate = trimesh.creation.box([10, 8, 2])
    plate.apply_translation([0, 0, -1])
    metal = relief.laid(plate, Flat(0.0), motif)
    assert metal.is_watertight and metal.body_count == 1
    cut = rectify.cut_region(metal, Flat(0.0), face().face)
    overlap = cut.intersection(DRAWN).area / cut.union(DRAWN).area
    assert overlap > 0.75, overlap
    assert cut.difference(DRAWN.buffer(.15)).area < .3, 'cut where nothing is drawn'
    assert DRAWN.difference(cut.buffer(.15)).area < .3, 'drawn and not cut'


def test_light_lines_are_raised():
    motif = photo_strokes.read(face(dark=False), FIELD, dark=False, depth=0.25)
    assert motif.strokes and all(np.min(s.height) > 0 for s in motif.strokes)
    assert all(lv.height > 0 for lv in motif.levels[1:2])


def test_a_wide_frame_is_cut_and_its_middle_stands():
    flat = face(draw=False)
    d = ImageDraw.Draw(flat.image)
    d.rectangle([*px((-4.3, 3.4)), *px((4.3, -3.4))], fill=(40, 40, 40))       # 1.1 mm wide: under half its outline
    d.rectangle([*px((-3.2, 2.3)), *px((3.2, -2.3))], fill=(150, 150, 150))
    motif = photo_strokes.read(flat, FIELD, depth=0.3)
    plate = trimesh.creation.box([10, 8, 2])
    plate.apply_translation([0, 0, -1])
    cut = rectify.cut_region(relief.laid(plate, Flat(0.0), motif), Flat(0.0), flat.face)
    frame = shapely.box(-4.3, -3.4, 4.3, 3.4).difference(shapely.box(-3.2, -2.3, 3.2, 2.3))
    assert cut.intersection(frame).area / cut.union(frame).area > 0.85, (cut.area, frame.area)


def test_a_plain_face_has_nothing_to_read():
    refused(lambda: photo_strokes.read(face(draw=False), FIELD), 'no line')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
