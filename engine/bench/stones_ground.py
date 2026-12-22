"""The metal between the stones of one field: how much of it lies bare, and how large its beads are.

    on_photo = bare_on_photo(rgba, outline, stones, px_per_mm)      # stones: the photo's, as stones_seen.Stones
    ours = built_ground(outline, metal, built_stones, cam)          # .bare and .beads_mm, from the solid itself

`stones_compare.compare` calls both. Bare is a share of the whole outline: metal that is neither under a stone nor beaded.

On the photo it is a matter of texture. A bead throws a light and a dark side within its own width, smooth metal does not: a
place is bare where the lightness inside a circle one bead wide changes by less than SMOOTH of what it changes inside the
field's own stones, whose facets show how much contrast this photo and its light give. Our build is not searched for in a
picture: bare is metal that lies within FLAT_DEG of the skin its nearest stone sits in, seen through the photo's camera.
SMOOTH is where the photo's rule, on a render of one build, gives what the solid itself gives: 14 outlines, 0.01 of the
outline too much on the mean, 0.04 off (rms), 0.07 at most.

The photo is not read, and `why` says so, where a bead has too few pixels, where the stones themselves have no contrast
(blurred, washed out) and where the ground is burnt out: smooth white can be metal or light.

The size of the beads cannot be read from a photo here: a bead mirrors the room as a dark spot in a light ring, and neither
the disc finder nor the texture's own scale gave the size that a person measures. So a person measures them, rim to rim.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
from scipy.signal import fftconvolve
from scipy.spatial import cKDTree
from skimage import color

from .camera import Camera
from .look import on_white
from .stones_seen import Stones, laid_over, nearest, px_per_mm, visible

BEAD_MM = 0.25               # the smallest bead the pave tool sets: the width of the circle that texture is judged in
LEAST_BEAD_PX = 6.0
SMOOTH = 0.65                # of the contrast inside the stones
LEAST_CONTRAST = 5.0         # Lab units inside the stones: washed-out photos show 4, the others 9 and more
STONE_CORE = 0.8             # of a stone's diameter: found stones are drawn a little wide, their rims are metal
WINDOW_SEEN = 0.8            # least share of a circle that is ground
BURNT = 97.0                 # Lab lightness
MOST_BURNT = 0.25            # share of the ground
FLAT_DEG = 25.0
FINE_MM = 0.01               # at most this wide are the pixels our metal is looked at in
RAISED_MM = (0.08, 0.6)      # over the girdle's plane: a bead's width is read at the first, above the second is a wall
BEAD_SIZES_MM = (0.18, 0.7)  # narrower are the slivers a stone or the outline cuts off a bead


@dataclass(frozen=True)
class Bare:
    """share: of the outline, None where the photo cannot tell. why: what was not good enough then."""
    share: float | None
    why: str = ''


@dataclass(frozen=True)
class Ground:
    """Of our build. bare: share of the outline. beads_mm: the width of every bead seen."""
    bare: float
    beads_mm: np.ndarray


def _contrast(light: np.ndarray, where: np.ndarray, across: float) -> tuple[np.ndarray, np.ndarray]:
    """Standard deviation of the light in a circle round every pixel, over `where` alone, and the circle's share of it."""
    n = int(np.ceil(across / 2))
    x, y = np.ogrid[-n:n + 1, -n:n + 1]
    circle = (np.hypot(x, y) <= across / 2).astype(float)
    here = fftconvolve(where.astype(float), circle, 'same')
    n_here = np.maximum(here, 1)
    level, square = (fftconvolve(np.where(where, light ** k, 0), circle, 'same') / n_here for k in (1, 2))
    return np.sqrt(np.maximum(square - level ** 2, 0)), here / circle.sum()


def bare_on_photo(rgba: np.ndarray, outline_px, stones: Stones, scale: float) -> Bare:
    """scale: px per mm at the field."""
    across = BEAD_MM * scale
    if across < LEAST_BEAD_PX:
        return Bare(None, f'{across:.1f} px per bead, {LEAST_BEAD_PX:.0f} are needed')
    (left, top), inside, laid = laid_over(outline_px, stones)
    core = laid_over(outline_px, Stones(stones.at, STONE_CORE * stones.long_px, stones.short, stones.turn))[2] & inside
    h, w = inside.shape
    crop = on_white(Image.fromarray(rgba)).crop((int(left), int(top), int(left) + w, int(top) + h))
    light = color.rgb2lab(np.asarray(crop))[..., 0]
    facets, seen = _contrast(light, core, across)
    whole = core & (seen > WINDOW_SEEN)
    if not whole.any():
        return Bare(None, f'no stone is wider than a bead of {BEAD_MM} mm')
    usual = float(np.median(facets[whole]))
    if usual < LEAST_CONTRAST:
        return Bare(None, f'the light inside the stones changes by {usual:.1f} Lab units, {LEAST_CONTRAST:.0f} are needed: '
                          'blurred or washed out')
    ground = inside & ~laid
    burnt = float((light[ground] > BURNT).mean()) if ground.any() else 0.0
    if burnt > MOST_BURNT:
        return Bare(None, f'{burnt:.0%} of the ground is burnt out')
    jumps, seen = _contrast(light, ground, across)
    middles = ground & (seen > WINDOW_SEEN) & (jumps < SMOOTH * usual)
    smooth = ndimage.distance_transform_edt(~middles) <= across / 2 if middles.any() else middles
    return Bare(float((smooth & ground).sum() / inside.sum()))


def built_ground(outline_px, metal: trimesh.Trimesh, stones, cam: Camera) -> Ground:
    """Bare metal and beads of the build, from its solid through the photo's camera. Metal that something in front of the
    field hides, or that turns away from the lens, is not seen and does not count, as on the photo."""
    s, plane = visible(outline_px, metal, stones, cam)
    scale = px_per_mm(plane, cam)
    fine = int(np.ceil(1 / (FINE_MM * scale)))
    mm = 1 / (fine * scale)                                                        # of one fine pixel
    s, plane = Stones(fine * s.at, fine * s.long_px, s.short, s.turn), plane / [1, fine, fine]
    corner, inside, laid = laid_over(fine * np.asarray(outline_px, float), s)
    h, w = inside.shape
    uv, z = cam.project(metal.vertices)
    skin = nearest(np.column_stack([fine * uv, z]), np.asarray(metal.faces), *corner, w, h)
    skin[~np.isfinite(skin)] = np.nan
    y, x = np.mgrid[:h, :w]
    at = np.stack([x, y], -1) + corner + .5
    near = cKDTree(s.at).query(at)[1]
    lean = plane[near][..., 1:]                                                    # depth per px of the stone's plane
    upright = 1 / np.sqrt(1 + (lean ** 2).sum(-1) / mm ** 2)
    down, right = np.gradient(skin)
    turned = (1 + (right * lean[..., 0] + down * lean[..., 1]) / mm ** 2) * upright / np.sqrt(
        1 + (right ** 2 + down ** 2) / mm ** 2)
    flat = inside & ~laid & (turned > np.cos(np.radians(FLAT_DEG)))
    height = (skin - plane[near][..., 0] - (lean * (at - s.at[near])).sum(-1)) * upright
    raised = inside & (height > RAISED_MM[0]) & (height < RAISED_MM[1])
    return Ground(float(flat.sum() / inside.sum()), _beads(raised, mm))


def _beads(raised: np.ndarray, mm: float) -> np.ndarray:
    """The widest circle in every bead, mm: beads that touch have a neck between them. mm: of one pixel."""
    reach = ndimage.distance_transform_edt(raised) * mm
    least, most = BEAD_SIZES_MM
    top = (reach == ndimage.maximum_filter(reach, int(least / mm))) & (2 * reach >= least) & (2 * reach <= most)
    label, n = ndimage.label(top, np.ones((3, 3)))
    return 2 * ndimage.maximum(reach, label, np.arange(1, n + 1)) if n else np.zeros(0)
