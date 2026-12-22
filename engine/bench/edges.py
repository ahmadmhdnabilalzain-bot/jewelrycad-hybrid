"""Which line of the photo has no counterpart in the build, and the other way round: inner edges, not only the outline.

    rep = compare(photo, cam, metal, gems)          # gems: trimeshes in place, as look.render takes them
    rep.score, rep.photo_found, rep.build_found     # 1 = every line has its partner
    rep.missing[0].at, rep.extra[0].at              # photo pixels, the longest first
    rep.image.save('edges.png')                     # green: found; red: only in the photo; blue: only in the build

Build edges come from geometry seen by the camera (depth jumps and creases of a z-buffer), photo edges from the cut-out's
alpha (outline and see-through holes) and from strong luminance steps inside it (a hole the cut-out painted over, a gap
in shadow). Faint steps only vouch for a build edge; they never ask for one, so shading, highlights and grain do not. A
line counts as found where the other side has an edge within `tol_mm` that runs the same way. LOOK at the picture: on
polished metal a hard dark reflection is a strong step too, and shows red although nothing is missing there.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage.feature import canny
from skimage.morphology import skeletonize

from .camera import Camera, photo_mask

PX_PER_MM = 40.0             # working resolution (never finer than the photo's own)
TOL_MM = 0.15                # two edges this close, running the same way, are the same line
SAME_WAY_DEG = 35.0
CREASE_DEG = 45.0            # normals this far apart across CREASE_SPAN_PX each side: a crease
CREASE_SPAN_PX = 2
DEPTH_JUMP_MM = 0.12         # second difference of depth between neighbouring pixels: one surface in front of another
SMOOTH_PX = 1.5              # blur of the photo before its steps are read
SURE_STEP = (0.25, 0.50)         # luminance steps (0..1, hysteresis low and high) that the build must explain
FAINT_STEP = (0.03, 0.06)    # steps that are enough to support a build edge: gold against gold is faint
MIN_PHOTO_LINE_MM = 0.5      # shorter luminance edges are grain or a spot of light
MIN_REPORT_MM = 0.5          # shorter unmatched pieces are not listed
METAL, GEM = 1, 2


@dataclass(frozen=True)
class Line:
    at: tuple[int, int]              # a pixel of the photo in the middle of the line
    box: tuple[int, int, int, int]   # x0, y0, x1, y1 in photo pixels
    length_mm: float                 # as seen from the camera


@dataclass(frozen=True)
class EdgeReport:
    score: float                     # harmonic mean of the two below
    photo_found: float               # part of the photo's lines that the build has
    build_found: float               # part of the build's lines that the photo has
    missing: list[Line]              # in the photo, not in the build; longest first
    extra: list[Line]                # in the build, not in the photo; longest first
    image: Image.Image


def raster(cam: Camera, meshes, shape: tuple[int, int], k: float):
    """Z-buffer of (mesh, id) pairs at k photo scale → (id per pixel, 0 = nothing; depth mm; unit normals)."""
    h, w = shape
    ids, near, normal = np.zeros(h * w, np.uint8), np.zeros(h * w), np.zeros((h * w, 3))
    for mesh, ident in meshes:
        px, z = cam.project(mesh.vertices)
        if (z >= cam.dist).any():
            raise ValueError('part of the build is behind the lens: the mesh is not in the camera\'s mm frame')
        tri, inv = (px * k - 0.5)[mesh.faces], (1.0 / (cam.dist - z))[mesh.faces]   # 1/depth is linear on screen
        lo = np.maximum(np.ceil(tri.min(1)), 0).astype(int)
        hi = np.minimum(np.floor(tri.max(1)), [w - 1, h - 1]).astype(int)
        size = (hi - lo + 1).max(1)
        span = 1
        while (size > span // 2).any():
            pick = np.nonzero((size > span // 2) & (size <= span) & (hi >= lo).all(1))[0]
            oy, ox = (q.ravel() for q in np.mgrid[:span, :span])
            step = max(1, 2_000_000 // (span * span))
            for i in range(0, len(pick), step):
                f = pick[i:i + step]
                x, y = lo[f, 0, None] + ox, lo[f, 1, None] + oy
                a, b, c = tri[f, 0, None], tri[f, 1, None], tri[f, 2, None]
                area = ((b - a)[..., 0] * (c - a)[..., 1] - (b - a)[..., 1] * (c - a)[..., 0])
                area = np.where(np.abs(area) < 1e-9, np.nan, area)
                wb = ((x - a[..., 0]) * (c - a)[..., 1] - (y - a[..., 1]) * (c - a)[..., 0]) / area
                wc = ((b - a)[..., 0] * (y - a[..., 1]) - (b - a)[..., 1] * (x - a[..., 0])) / area
                wa = 1 - wb - wc
                hit = (wa >= -1e-9) & (wb >= -1e-9) & (wc >= -1e-9) & (x <= hi[f, 0, None]) & (y <= hi[f, 1, None])
                t = np.nonzero(hit)[0]
                at = y[hit] * w + x[hit]
                d = wa[hit] * inv[f[t], 0] + wb[hit] * inv[f[t], 1] + wc[hit] * inv[f[t], 2]
                np.maximum.at(near, at, d)
                front = d >= near[at]
                ids[at[front]], normal[at[front]] = ident, mesh.face_normals[f[t[front]]]
            span *= 2
    with np.errstate(divide='ignore'):
        depth = np.where(ids, 1.0 / np.where(near > 0, near, 1), np.inf)
    return ids.reshape(shape), depth.reshape(shape), normal.reshape(*shape, 3)


def build_edges(ids: np.ndarray, depth: np.ndarray, normal: np.ndarray) -> np.ndarray:
    """One-pixel lines where the seen surface ends, jumps in depth or folds."""
    edge = np.zeros(ids.shape, bool)
    flat = np.where(ids, depth, 0.0)
    for axis in (0, 1):
        def at(a, n, axis=axis):
            return np.roll(a, n, axis)
        edge |= ids != at(ids, 1)
        solid = (ids > 0) & (at(ids, 1) > 0) & (at(ids, -1) > 0)
        edge |= solid & (np.abs(at(flat, 1) + at(flat, -1) - 2 * flat) > DEPTH_JUMP_MM)
        a, b = at(normal, CREASE_SPAN_PX), at(normal, -CREASE_SPAN_PX)
        both = (at(ids, CREASE_SPAN_PX) > 0) & (at(ids, -CREASE_SPAN_PX) > 0) & (ids > 0)
        edge |= both & ((a * b).sum(-1) < np.cos(np.radians(CREASE_DEG)))
    return skeletonize(edge)


def _long_enough(edge: np.ndarray, min_px: float) -> np.ndarray:
    lab, _ = ndi.label(edge, np.ones((3, 3)))
    keep = np.bincount(lab.ravel()) >= min_px
    keep[0] = False
    return keep[lab]


def photo_edges(photo: Image.Image, mask: np.ndarray, px_per_mm: float):
    """(outline of the alpha, sure luminance edges, faint luminance edges), at the size of `mask`."""
    rgba = photo.convert('RGBA').resize(mask.shape[::-1], Image.BOX)
    lum = np.asarray(rgba.convert('RGB').convert('L'), float) / 255
    outline = skeletonize(mask & ~ndi.binary_erosion(mask))
    inside = ndi.binary_erosion(mask, iterations=3)
    # outside the piece the photo's colour is whatever the cut-out left there: fill it from the nearest metal
    near = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    lum = ndi.median_filter(lum[near[0], near[1]], 3)
    gain = 3.2 / SMOOTH_PX                       # canny's Sobel magnitude for a unit step after the blur
    sure, faint = (canny(lum, SMOOTH_PX, lo * gain, hi * gain, mask=inside) for lo, hi in (SURE_STEP, FAINT_STEP))
    sure = _long_enough(sure, MIN_PHOTO_LINE_MM * px_per_mm)
    return outline, sure, faint | outline


def _ways(edge: np.ndarray) -> np.ndarray:
    """The direction each edge pixel runs, radians mod pi, from the edge pixels round it."""
    e = edge.astype(float)
    soft = ndi.gaussian_filter(e, 1.0)
    gy, gx = ndi.sobel(soft, 0), ndi.sobel(soft, 1)
    xx, yy, xy = (ndi.gaussian_filter(q, 2.5) for q in (gx * gx, gy * gy, gx * gy))
    return (0.5 * np.arctan2(2 * xy, xx - yy) + np.pi / 2) % np.pi


def matched(edge: np.ndarray, other: np.ndarray, tol_px: float) -> np.ndarray:
    """The pixels of `edge` that have a pixel of `other` within tol_px running the same way."""
    found = np.zeros_like(edge)
    mine, theirs = _ways(edge), _ways(other)
    bins = 12
    half = np.radians(SAME_WAY_DEG)
    for i in range(bins):
        mid = (i + 0.5) * np.pi / bins
        here = edge & (np.floor(mine / np.pi * bins).astype(int) % bins == i)
        there = other & (np.abs((theirs - mid + np.pi / 2) % np.pi - np.pi / 2) <= half)
        if here.any() and there.any():
            found |= here & (ndi.distance_transform_edt(~there) <= tol_px)
    return found


def _lines(lost: np.ndarray, k: float, px_per_mm: float) -> list[Line]:
    lab, n = ndi.label(ndi.binary_dilation(lost, iterations=2), np.ones((3, 3)))
    lab = np.where(lost, lab, 0)
    out = []
    for i, box in enumerate(ndi.find_objects(lab, n), 1):
        yy, xx = np.nonzero(lab[box] == i)
        yy, xx = yy + box[0].start, xx + box[1].start
        length = len(xx) / px_per_mm
        if length < MIN_REPORT_MM:
            continue
        mid = np.argmin((xx - xx.mean()) ** 2 + (yy - yy.mean()) ** 2)
        out.append(Line((round(xx[mid] / k), round(yy[mid] / k)),
                        (round(box[1].start / k), round(box[0].start / k), round(box[1].stop / k), round(box[0].stop / k)),
                        round(length, 2)))
    return sorted(out, key=lambda q: -q.length_mm)


def _picture(photo: Image.Image, shape, found, missing, extra, lines, k: float) -> Image.Image:
    bg = Image.new('RGBA', photo.size, (255, 255, 255, 255))
    bg.alpha_composite(photo.convert('RGBA'))
    grey = np.asarray(bg.convert('L').resize(shape[::-1], Image.BOX), float)
    img = np.repeat((150 + grey * 0.41)[..., None], 3, -1).astype(np.uint8)
    for edge, colour in ((found, (0, 140, 0)), (missing, (230, 0, 0)), (extra, (0, 60, 255))):
        img[ndi.binary_dilation(edge)] = colour
    out = Image.fromarray(img)
    d = ImageDraw.Draw(out)
    for tag, group, colour in lines:
        for n, q in enumerate(group[:5], 1):
            box = [v * k for v in q.box]
            d.rectangle([box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4], outline=colour)
            d.text((box[0] - 4, box[1] - 18), f'{tag}{n} {q.length_mm:.1f}mm', fill=colour, font_size=14)
    return out


def compare(photo, cam: Camera, metal: trimesh.Trimesh, gems=(), tol_mm: float = TOL_MM) -> EdgeReport:
    """photo: the cut-out the camera was found on (path or image). Inside a seen stone nothing is compared: a photo's
    facets and fire are not geometry that a build can be held to."""
    photo = photo if isinstance(photo, Image.Image) else Image.open(photo)
    if photo.size != (cam.width, cam.height):
        raise ValueError(f'the photo is {photo.size[0]}x{photo.size[1]} px but the camera was found on '
                         f'{cam.width}x{cam.height}: pass that photo, or find the camera on this one')
    k = min(1.0, PX_PER_MM / cam.px_per_mm)
    shape = (round(cam.height * k), round(cam.width * k))
    scale = cam.px_per_mm * k
    ids, depth, normal = raster(cam, [(metal, METAL), *((g, GEM) for g in gems)], shape, k)
    if not ids.any():
        raise ValueError('the build is nowhere in the picture: check that the camera and the mesh belong together (mm)')
    mask = np.asarray(Image.fromarray(photo_mask(photo)).resize(shape[::-1]))
    judged = ~ndi.binary_erosion(ids == GEM, iterations=3)
    built = build_edges(ids, depth, normal) & judged
    outline, sure, faint = (e & judged for e in photo_edges(photo, mask, scale))
    seen = outline | sure
    if not seen.any():
        raise ValueError('the photo shows no edges: check that its alpha cuts out the piece')
    tol = tol_mm * scale
    has, had = matched(seen, built, tol), matched(built, faint, tol)
    missing, extra = seen & ~has, built & ~had
    photo_found = float(has.sum() / seen.sum())
    build_found = float(had.sum() / built.sum())
    lost = _lines(missing, k, scale)
    added = _lines(extra, k, scale)
    image = _picture(photo, shape, has | had, missing, extra, (('M', lost, (200, 0, 0)), ('X', added, (0, 40, 220))), k)
    score = 2 * photo_found * build_found / max(photo_found + build_found, 1e-9)
    return EdgeReport(round(score, 4), round(photo_found, 4), round(build_found, 4), lost, added, image)
