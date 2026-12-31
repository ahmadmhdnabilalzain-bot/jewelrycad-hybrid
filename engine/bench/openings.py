"""What shows THROUGH a piece: the build's openings against the photo's, from the photo's camera.

    cut = cutout.cut(photo).image               # bench.cutout: RGBA, the piece opaque, openings clear
    report = compare(cut, camera, mesh)         # mesh: as it lies in the photo (piece.as_photographed(..).metal)
    report['problems']                          # ['opening at (312, 375) px: the build shows 0.31 of the photo's', ..]

An outline can lie exactly on the photo while the hole through a hoop is a third as wide: how deep the section is along
the sight line decides it, and a camera fitted on ornament does not see that (rehearsal_r3: three readers of three).
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import ndimage

from . import corrections, look
from .camera import photo_mask

MIN_SHARE = 0.003         # an opening under this share of all the piece's pixels (a pair: of both) is a glint or a chink
ALIKE = (0.75, 1.33)      # build / photo area. Passed by judges 1.00-1.02, refused 0.09-0.72 (handover/night/checks.md)


def enclosed(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """(labels, count) of all that a mask closes round, down to a single pixel."""
    return ndimage.label(ndimage.binary_fill_holes(mask) & ~mask)


def openings(mask: np.ndarray, least: float | None = None) -> list[dict]:
    """The closed openings of a mask, largest first: {'px': area, 'centre': (x, y), 'box': (w, h), 'where': bool array}."""
    parts, n = enclosed(mask)
    out = []
    for i in range(1, n + 1):
        where = parts == i
        ys, xs = np.nonzero(where)
        if len(xs) >= (MIN_SHARE * mask.sum() if least is None else least):
            out.append({'px': len(xs), 'centre': (float(xs.mean()), float(ys.mean())),
                        'box': (int(np.ptp(xs)) + 1, int(np.ptp(ys)) + 1), 'where': where})
    return sorted(out, key=lambda o: -o['px'])


def compare(photo, cam, mesh: trimesh.Trimesh) -> dict:
    """Each opening of the photo with the build's in the same place. {'photo', 'build', 'problems'}; no problem = alike."""
    seen = photo_mask(photo)
    return compare_masks(seen, look.silhouette(cam, mesh, width=seen.shape[1]))


def compare_masks(seen: np.ndarray, built: np.ndarray, least: float | None = None, why=lambda where, ratio: '',
                  skip: np.ndarray | None = None) -> dict:
    """compare() of two masks of one size: the photo's piece and the build's silhouette. least: the photo's openings of
    this many pixels and up are compared (None: MIN_SHARE), each with all the build sees through in its place. why: what
    else to say of a problem, from the photo's opening and build / photo area; None: it is no problem. skip: declared
    places (bench.corrections): an opening that lies all but wholly inside them, with all it is matched to, is not
    compared."""
    want, got = openings(seen, least), openings(built, 1)
    problems, left = [], list(got)
    def declared(o) -> bool:
        return skip is not None and skip[o['where']].mean() >= corrections.WHOLE
    for w in want:
        same = [g for g in left if (g['where'] & w['where']).any()]
        if declared(w) and all(map(declared, same)):
            for g in same:
                left.remove(g)
            continue
        at = f"opening at ({w['centre'][0]:.0f}, {w['centre'][1]:.0f}) px"
        if not same:
            if (more := why(w['where'], 0.0)) is not None:
                problems.append(f"{at}: the photo sees through here, the build does not{more}")
            continue
        for g in same:
            left.remove(g)
        ratio = sum(g['px'] for g in same) / w['px']
        if not ALIKE[0] <= ratio <= ALIKE[1] and (more := why(w['where'], ratio)) is not None:
            problems.append(f"{at}: the build shows {ratio:.2f} of the photo's ({same[0]['box']} against {w['box']} px){more}")
    problems += [f"opening at ({g['centre'][0]:.0f}, {g['centre'][1]:.0f}) px: the build sees through, the photo does not"
                 for g in left if g['px'] >= MIN_SHARE * built.sum() and not declared(g)]
    return {'photo': [o['px'] for o in want], 'build': [o['px'] for o in got if o['px'] >= MIN_SHARE * built.sum()],
            'problems': problems}
