"""Chasing: the dark cut lines of a photo's metal, laid on clay or a finished solid as engraver's lines.

    paths = dark_lines(photo, gold_mask(photo))               # pixel polylines along the photo's own grooves
    lines = on_clay(clay, cam, paths)                         # clay.Line, split where a path falls to another surface
    metal = clay.engrave(metal, lines, width=.28, depth=.18)  # or clay.carve(...) for lines wide enough for the grid

Hand-traced lines are right where one line matters (a lip, an eyelid). A mane or fur is dozens of short cuts whose places
matter and whose order does not: they are read from the photo. Stones, plates and eyes must be left out of the mask, or
their facets become lines. A path that falls to a surface behind (a lock over the next one) is cut there, never bridged.
Always lay `overlay` on the photo and look before cutting.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from .camera import Camera
from .clay import JUMP_MM, Clay, Line, _hits, _unit

LUMA = (.299, .587, .114)
RIDGE_SIGMAS_PX = (1.2, 1.8, 2.4)     # groove half-widths looked for
STRONGEST = 80                        # percentile of the ridge response inside the mask above which a pixel is a groove
MIN_PX = 14                           # a shorter run is noise, not a cut
YELLOW_SHARE = .2                     # less of the cut-out than this is yellow or rose: the metal is white
FIT_PX = 1.0                          # how far the simplified polyline may leave the skeleton
NORMAL_SMOOTH_MM = .15


def _rgba(photo) -> np.ndarray:
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    return np.asarray(im.convert('RGBA'), float) / 255


def gold_mask(photo, erode_px: int = 3) -> np.ndarray:
    """The metal of a cut-out photo, without the rim of the outline. Yellow and rose metal: saturated, red over blue, not
    green. White metal (hardly any of the piece is yellow): everything without a colour of its own, so a colourless stone
    is taken for metal there: take those out of the mask yourself."""
    rgba = _rgba(photo)
    r, g, b = rgba[..., 0], rgba[..., 1], rgba[..., 2]
    top, low = rgba[..., :3].max(-1), rgba[..., :3].min(-1)
    opaque, strong = rgba[..., 3] > .5, (top - low) / np.maximum(top, 1e-3) > .35
    metal = opaque & strong & (r > b) & (g <= r * 1.05)
    if metal.sum() < YELLOW_SHARE * opaque.sum():
        metal = opaque & ~strong
    metal = ndimage.binary_opening(metal)
    return ndimage.binary_erosion(metal, iterations=erode_px) if erode_px else metal


def dark_lines(photo, mask: np.ndarray, strongest: float = STRONGEST) -> list[np.ndarray]:
    """Polylines (n, 2) in photo pixels along the dark grooves inside `mask`, longest first. strongest: percentile of the ridge
    response above which a pixel is a groove; higher gives fewer, surer cuts."""
    from skimage.filters import sato
    from skimage.measure import approximate_polygon
    from skimage.morphology import remove_small_objects, skeletonize
    mask = np.asarray(mask, bool)
    if not mask.any():
        raise ValueError('the mask holds no metal: check `gold_mask` against the photo')
    lum = _rgba(photo)[..., :3] @ LUMA
    ridge = sato(lum, sigmas=RIDGE_SIGMAS_PX, black_ridges=True)
    groove = (ridge > np.percentile(ridge[mask], strongest)) & mask
    groove = remove_small_objects(groove, max_size=MIN_PX)
    paths = [approximate_polygon(p, FIT_PX) for p in paths_of(skeletonize(groove), MIN_PX)]
    return sorted(paths, key=lambda p: -np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def paths_of(bones: np.ndarray, least_px: int) -> list[np.ndarray]:
    """A skeleton as simple pixel paths (x, y), cut at its forks."""
    from skimage.measure import label
    beside = ndimage.convolve(bones.astype(int), np.ones((3, 3), int), mode='constant') - bones
    bones = bones & ~(bones & (beside > 2))
    lab = label(bones, connectivity=2)
    paths = []
    for k, at in enumerate(ndimage.find_objects(lab), 1):
        pts = np.argwhere(lab[at] == k)[:, ::-1] + [at[1].start, at[0].start]
        if len(pts) >= least_px:
            paths.append(_in_order(pts))
    return paths


def _in_order(pts: np.ndarray) -> np.ndarray:
    """A one-pixel-wide path's pixels, walked from one end."""
    todo = {(int(x), int(y)) for x, y in pts}

    def near(p):
        return [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (q := (p[0] + dx, p[1] + dy)) != p and q in todo]
    start = next((p for p in sorted(todo) if len(near(p)) == 1), min(todo))
    path = [start]
    todo.remove(start)
    while step := near(path[-1]):
        q = min(step, key=lambda q: abs(q[0] - path[-1][0]) + abs(q[1] - path[-1][1]))
        path.append(q)
        todo.remove(q)
    return np.array(path, float)


def on_clay(clay: Clay, cam: Camera, paths, min_mm: float = .4) -> list[Line]:
    """Each path on the clay, split where it misses the clay or falls more than clay.JUMP_MM to a surface behind.
    Pieces shorter than `min_mm` are dropped."""
    out = []
    for px in paths:
        px = np.asarray(px, float)
        s = np.append(0, np.cumsum(np.linalg.norm(np.diff(px, axis=0), axis=1)))
        dense = max(int(4 * s[-1] / cam.px_per_mm / clay.step), 8)
        t = np.linspace(0, s[-1], dense)
        p = _hits(clay, cam, np.stack([np.interp(t, s, px[:, k]) for k in (0, 1)], 1))
        gap = np.linalg.norm(np.diff(p, axis=0), axis=1)
        cuts = np.flatnonzero(~(gap <= JUMP_MM)) + 1              # NaN (a miss) cuts too
        for run in np.split(np.arange(len(p)), cuts):
            q = p[run][np.isfinite(p[run]).all(1)]
            if len(q) < 4:
                continue
            at = np.append(0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1)))
            if at[-1] < min_mm:
                continue
            even = np.linspace(0, at[-1], max(int(at[-1] / (.5 * clay.step)), 8))
            q = np.stack([np.interp(even, at, q[:, k]) for k in range(3)], 1)
            n = ndimage.gaussian_filter1d(clay.normal(q), NORMAL_SMOOTH_MM / (.5 * clay.step), axis=0, mode='nearest')
            out.append(Line(q, _unit(n)))
    return out


def overlay(photo, paths) -> Image.Image:
    im = (photo if isinstance(photo, Image.Image) else Image.open(photo)).convert('RGB')
    d = ImageDraw.Draw(im)
    for p in paths:
        d.line([tuple(q) for q in np.asarray(p)], fill=(0, 0, 255), width=max(2, im.width // 420))
    return im
