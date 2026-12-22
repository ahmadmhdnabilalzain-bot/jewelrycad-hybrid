"""Enamel cells taken straight from the photo, and rows of struck beads: what a generated form melts.

    stripes = stripe_mask(rgba)                                        # dark enamel on gold, or draw your own mask
    mm = signed_mm(stripes, cam, wall=0.45, least=0.35)                # cells no thinner than `least`, walls of `wall`
    clay, fill = cut_cells(clay, cam, mm, depth=0.5, keep=in_shank)    # flat-floored cells, and what fills them
    clay = beads(clay, line, diameter=0.45, pitch=0.5)                 # a milled row along a traced line

The photo's pixels are carried through the piece along the camera's rays. A camera that looks along the finger thus runs a
stripe across the band's width and gives the far side of a head the mirror image of the near one, as an animal has it.
On a skin seen edge-on a stripe is stretched, never narrowed, so walls stay at least as wide as asked.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import ndimage

from .camera import Camera
from .clay import Clay, Line, _near_surface, _unit, _moved

LEAVE_MM = 0.6           # metal under a cell's floor (bench.clay.LEFT_MM)
FILL_GAP = 0.01          # mm the fill stays off its cell, so that the two meshes never share skin
BEAD_SINK = 0.35         # share of a bead's diameter below the skin: it stands proud and casts as one with the metal


def stripe_mask(rgba: np.ndarray, value: int = 85, grey_value: int = 120, grey_spread: int = 35,
                least_px: int = 60) -> np.ndarray:
    """Black enamel on a gold piece in a cut-out photo. value: brightest channel of plain black; grey_value and
    grey_spread: black with a sheen, lighter but without gold's warmth. Look at the result over the photo."""
    a = np.asarray(rgba, float)
    rgb, alpha = ndimage.gaussian_filter(a[..., :3], (0.8, 0.8, 0)), a[..., 3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    top = rgb.max(-1)
    dark = (alpha > 200) & ((top < value) | ((top < grey_value) & (r - b < grey_spread) & (g < r + 8)))
    lab, _ = ndimage.label(ndimage.binary_opening(dark))
    big = np.flatnonzero(np.bincount(lab.ravel()) >= least_px)
    return np.isin(lab, big[big > 0])


def _disk(radius_px: float) -> np.ndarray:
    n = int(np.ceil(radius_px))
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    return x * x + y * y <= radius_px * radius_px


def signed_mm(mask: np.ndarray, cam: Camera, wall: float = 0.45, least: float = 0.35) -> np.ndarray:
    """mm from each photo pixel to the edge of its cell, positive inside. Parts of the mask thinner than `least` are
    dropped; two cells nearer than `wall` are eaten back until the metal between them is that wide."""
    px = cam.px_per_mm
    cells = ndimage.binary_opening(np.asarray(mask, bool), _disk(least * px / 2))
    lab, n = ndimage.label(cells)
    if not n:
        raise ValueError(f'no part of the mask is {least} mm wide: nothing to cut')
    if n > 1:
        nearest = np.full(cells.shape, np.inf)
        second = np.full(cells.shape, np.inf)
        for k, box in enumerate(ndimage.find_objects(lab), 1):     # each cell only reaches `wall` past its box
            pad = int(wall * px) + 2
            win = tuple(slice(max(s.start - pad, 0), s.stop + pad) for s in box)
            d = ndimage.distance_transform_edt(lab[win] != k)
            a, b = nearest[win], second[win]
            second[win] = np.minimum(b, np.maximum(a, d))
            nearest[win] = np.minimum(a, d)
        cells &= nearest + second >= wall * px
    inside = ndimage.distance_transform_edt(cells)
    outside = ndimage.distance_transform_edt(~cells)
    return np.where(cells, inside - 0.5, 0.5 - outside) / px


def cut_cells(clay: Clay, cam: Camera, mm: np.ndarray, depth: float, keep=None,
              leave: float = LEAVE_MM) -> tuple[Clay, trimesh.Trimesh]:
    """(clay with flat-floored cells `depth` mm deep where `mm` (signed_mm) is positive, the fill that lies flush in them).
    keep(points) -> bool: where False nothing is cut (a finger hole, an eye's setting). Metal thinner than depth + leave
    is not cut, so a cell never goes through an ear."""
    at, p = _near_surface(clay, clay.bounds, depth + 2 * clay.step)
    px, _ = cam.project(p)
    inside = ndimage.map_coordinates(mm, [px[:, 1] - 0.5, px[:, 0] - 0.5], order=1, mode='constant', cval=-1.0)
    if keep is not None:
        inside = np.where(keep(p), inside, -1.0)
    hit = inside > -2 * clay.step
    at, p, inside = tuple(k[hit] for k in at), p[hit], inside[hit]
    n = clay.normal(p)
    foot = p - n * (clay.field[at] + depth + leave)[:, None]        # that far under the cell's floor
    inside = np.where(clay.distance(foot) < 0, inside, -1.0).astype(np.float32)
    old = clay.field[at]
    carved = _moved(clay, at, np.maximum(old, np.minimum(inside, old + depth)).astype(np.float32))

    fill = np.full(clay.field.shape, 1.0, np.float32)
    fill[at] = np.maximum.reduce([old, FILL_GAP - inside, FILL_GAP - (old + depth)])
    if fill.min() >= 0:
        raise ValueError('no cell was cut: the mask does not lie on the clay, or the metal is too thin everywhere')
    return carved, Clay(fill, clay.lo, clay.step).mesh()


def beads(clay: Clay, line: Line, diameter: float, pitch: float) -> Clay:
    """A row of round beads along a traced line, one every `pitch` mm, each sunk BEAD_SINK of its diameter."""
    if pitch < 0.5 * diameter or diameter < 3 * clay.step:
        raise ValueError(f'beads of {diameter} mm every {pitch} mm on a {clay.step} mm grid: pitch at least half the '
                         'diameter, and three grid steps across a bead')
    s = line.at_mm
    at_s = np.arange(diameter / 2, s[-1] - diameter / 2 + 1e-9, pitch)
    if not len(at_s):
        raise ValueError(f'the line is {s[-1]:.2f} mm long, shorter than one bead')
    mid = np.stack([np.interp(at_s, s, line.points[:, k]) for k in range(3)], 1)
    out = _unit(np.stack([np.interp(at_s, s, line.normals[:, k]) for k in range(3)], 1))
    centres = mid + out * diameter * (0.5 - BEAD_SINK)
    r = diameter / 2
    near, p = _near_surface(clay, np.stack([centres.min(0) - diameter, centres.max(0) + diameter]), diameter)
    d = np.full(len(p), np.inf)
    for c in centres:
        d = np.minimum(d, np.linalg.norm(p - c, axis=1) - r)
    return _moved(clay, near, np.minimum(clay.field[near], d).astype(np.float32))
