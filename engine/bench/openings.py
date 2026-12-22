"""What shows THROUGH a piece: the build's openings against the photo's, from the photo's camera.

    cut = cut_plain(photo)                      # coloured metal on a grey ground, no alpha: RGBA, the piece opaque
    report = compare(cut, camera, mesh)         # mesh: as it lies in the photo (piece.as_photographed(..).metal)
    report['problems']                          # ['opening at (312, 375) px: the build shows 0.31 of the photo's', ..]

An outline can lie exactly on the photo while the hole through a hoop is a third as wide: how deep the section is along
the sight line decides it, and a camera fitted on ornament does not see that (rehearsal_r3: three readers of three).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

from . import look
from .camera import photo_mask

COLOUR_OVER = 32          # max - min channel of a pixel that is gold and not a grey ground
MIN_SHARE = 0.003         # an opening under this share of all the piece's pixels (a pair: of both) is a glint or a chink
ALIKE = (0.75, 1.33)      # build / photo area: outside this a reader sees another shape


def cut_plain(photo, colour_over: int = COLOUR_OVER) -> Image.Image:
    """The photo with alpha: opaque where the pixel has colour. For coloured metal on a plain grey, white or black ground;
    look at the result, silver and white stones have no colour to find."""
    im = np.asarray((photo if isinstance(photo, Image.Image) else Image.open(Path(photo))).convert('RGB')).astype(int)
    mask = (im.max(-1) - im.min(-1)) > colour_over
    mask = ndimage.binary_opening(ndimage.binary_closing(mask))             # one pixel: more would close narrow openings
    parts, n = ndimage.label(mask)
    if not n:
        raise ValueError(f'no pixel has more colour than {colour_over}: this ground or metal cannot be cut by colour')
    sizes = np.bincount(parts.ravel())[1:]
    mask = np.isin(parts, 1 + np.flatnonzero(sizes >= 0.05 * sizes.max()))      # specks of the ground go
    return Image.fromarray(np.dstack([im, mask * 255]).astype(np.uint8))


def openings(mask: np.ndarray) -> list[dict]:
    """The closed openings of a mask, largest first: {'px': area, 'centre': (x, y), 'box': (w, h), 'where': bool array}."""
    holes = ndimage.binary_fill_holes(mask) & ~mask
    parts, n = ndimage.label(holes)
    out = []
    for i in range(1, n + 1):
        where = parts == i
        ys, xs = np.nonzero(where)
        if len(xs) >= MIN_SHARE * mask.sum():
            out.append({'px': len(xs), 'centre': (float(xs.mean()), float(ys.mean())),
                        'box': (int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1), 'where': where})
    return sorted(out, key=lambda o: -o['px'])


def compare(photo, cam, mesh: trimesh.Trimesh) -> dict:
    """Each opening of the photo with the build's in the same place. {'photo', 'build', 'problems'}; no problem = alike."""
    seen = photo_mask(photo)
    built = look.silhouette(cam, mesh, width=seen.shape[1])
    want, got = openings(seen), openings(built)
    problems, left = [], list(got)
    for w in want:
        same = [g for g in left if (g['where'] & w['where']).any()]
        at = f"opening at ({w['centre'][0]:.0f}, {w['centre'][1]:.0f}) px"
        if not same:
            problems.append(f"{at}: the photo sees through here, the build does not")
            continue
        for g in same:
            left.remove(g)
        ratio = sum(g['px'] for g in same) / w['px']
        if not ALIKE[0] <= ratio <= ALIKE[1]:
            problems.append(f"{at}: the build shows {ratio:.2f} of the photo's ({same[0]['box']} against {w['box']} px)")
    problems += [f"opening at ({g['centre'][0]:.0f}, {g['centre'][1]:.0f}) px: the build sees through, the photo does not"
                 for g in left]
    return {'photo': [o['px'] for o in want], 'build': [o['px'] for o in got], 'problems': problems}
