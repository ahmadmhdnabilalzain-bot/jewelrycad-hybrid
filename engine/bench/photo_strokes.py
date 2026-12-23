"""The fine detail of a face, read off the photo as a relief.Motif: grooves or raised lines, and filled areas.

    flat = rectify.flatten(photo, rectify.from_corners(px, s=(-6, 6), v=(-5, 5)))      # the face pulled flat
    motif = photo_strokes.read(flat, field, depth=0.3)            # field: (s, v) mm ring round the detail
    photo_strokes.overlay(flat, motif).save('read.png')           # look: every line in red over the photo
    metal = relief.laid(metal, Flat(z), motif)                    # the same chart as the face

dark=True: lines darker than the metal round them are cuts (engraving); dark=False: lighter ones stand up. It reads
contrast, not meaning: a shadow, a stone or a reflection inside the field is read too, so draw the field round the
detail only and look at the overlay. Words are not read here (`bench.words` sets them). The depth is yours: one photo
does not hold it. Lines finer than the casting floor come out at the floor.
"""
from __future__ import annotations

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import Polygon
from skimage.measure import approximate_polygon, find_contours, label
from skimage.morphology import skeletonize

import surface_detail as SD

from . import chase, rectify, relief

BACKGROUND_MM = 0.8         # the metal's own light is this blur: wider than a line, narrower than the face
CONTRAST = 25               # grey levels (of 255) a line stands off the metal round it
BLOB_MM = 1.0               # wider than this is a filled area with an outline of its own, not a line
SHORT_MM = 0.4              # a shorter piece of line is a speck
FIT_MM = 0.02               # how far the traced line may leave the skeleton


def _ink(flat: rectify.FlatPicture, field, dark: bool) -> np.ndarray:
    grey = np.asarray(flat.image.convert('L'), float)
    inside = Image.new('1', flat.image.size, 0)
    ImageDraw.Draw(inside).polygon([tuple(p) for p in flat.px(field)], fill=1)
    inside = np.asarray(inside, bool)
    sigma, use = BACKGROUND_MM * flat.px_per_mm, inside.copy()
    for _ in range(3):                     # the background without the lines, so a wide one stays dark in its middle
        weight = ndimage.gaussian_filter(use.astype(float), sigma) + 1e-9
        off = grey - ndimage.gaussian_filter(np.where(use, grey, 0.0), sigma) / weight
        ink = inside & ((off < -CONTRAST) if dark else (off > CONTRAST))
        use = inside & ~ink
    return ndimage.binary_opening(ink, iterations=2)


def _paths(ink: np.ndarray) -> list[np.ndarray]:
    """One-pixel middle lines (n, 2) in (x, y), cut at forks; a ring's line ends where it began."""
    bones = skeletonize(ink)
    beside = ndimage.convolve(bones.astype(int), np.ones((3, 3), int), mode='constant') - bones
    bones &= ~(bones & (beside > 2))
    lab = label(bones, connectivity=2)
    out = []
    for k, at in enumerate(ndimage.find_objects(lab), 1):
        pts = np.argwhere(lab[at] == k)[:, ::-1] + [at[1].start, at[0].start]
        path = chase._in_order(pts)
        if len(path) > 8 and np.abs(path[0] - path[-1]).max() <= 2:
            path = np.vstack([path, path[:1]])
        out.append(path)
    return out


def read(flat: rectify.FlatPicture, field, dark: bool = True, depth: float = 0.3) -> relief.Motif:
    """The detail inside `field` as a Motif: its first level is the field, flush with the metal."""
    ink = _ink(flat, field, dark)
    ppm, sign = flat.px_per_mm, -1.0 if dark else 1.0
    half = ndimage.distance_transform_edt(ink)
    core = half > BLOB_MM / 2 * ppm
    blobs = ink & (ndimage.distance_transform_edt(~core) <= BLOB_MM / 2 * ppm) if core.any() else core
    near_blob = ndimage.distance_transform_edt(~blobs) <= 3 if blobs.any() else blobs

    rings = []
    for ring in find_contours(np.pad(blobs, 1).astype(float), 0.5):
        mm = flat.mm(approximate_polygon(ring[:, ::-1] - 1, FIT_MM * ppm))
        if len(mm) >= 4:
            rings.append((Polygon(mm), mm[:-1]))
    rings.sort(key=lambda r: -r[0].area)           # a later level is laid over an earlier one
    levels = [relief.Level('field', [tuple(p) for p in np.asarray(field, float)], 0.0)]
    for n, (shape, mm) in enumerate(rings):
        opening = sum(outer.contains(shape) for outer, _ in rings[:n]) % 2      # metal left standing inside an area
        levels.append(relief.Level(f'area{n}', [tuple(p) for p in mm], 0.0 if opening else sign * depth, edge=0.05))

    strokes = []
    for path in _paths(ink & ~near_blob):
        px = approximate_polygon(path, FIT_MM * ppm)
        if np.linalg.norm(np.diff(px, axis=0), axis=1).sum() < SHORT_MM * ppm:
            continue
        x, y = px.astype(int).T
        width = np.maximum(2 * half[y, x] / ppm, relief.STROKE_MIN)
        strokes.append(relief.Stroke(f'line{len(strokes)}', [tuple(p) for p in flat.mm(px)], width.tolist(),
                                     (sign * np.minimum(depth, width)).tolist(), section='flat', ends='round',
                                     smooth=None))
    if not strokes and len(levels) == 1:
        raise ValueError(f'no line {"darker" if dark else "lighter"} than the metal inside the field: check the '
                         'corners of the face, the field, and dark=')
    return relief.Motif(levels=tuple(levels), strokes=tuple(strokes))


def overlay(flat: rectify.FlatPicture, motif: relief.Motif) -> Image.Image:
    im = flat.image.convert('RGB')
    d = ImageDraw.Draw(im)
    for stroke in motif.strokes:
        d.line([tuple(p) for p in flat.px(stroke.points)], fill=(255, 30, 30), width=3)
    for level in motif.levels[1:]:
        d.polygon([tuple(p) for p in flat.px(level.outline)], outline=(255, 0, 255))
    return im
