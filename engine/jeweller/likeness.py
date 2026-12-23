"""A number that stops a wrong shape: the build's outline against the photo's. It never replaces the readers: the inside
of an outline is theirs.

The floors against the photo were set on the 13 finished public pieces whose sheet.jpg shows a photo that can be cut out
(photo panel against build panel, TOLERANCE as below): the least covered 0.864 (N5's two chain strands hang apart) and the
least inside 0.920. rg230 itself covers 1.000; a bare band on rg230's camera covers 0.771.
"""
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage

from bench import look
from bench.camera import photo_mask
from bench.piece import Piece, as_photographed

TOLERANCE = .015                    # of the photo piece's longer side: camera and tracing slack
MIN_COVERED, MIN_INSIDE = .82, .87


def _mesh(piece: Piece) -> trimesh.Trimesh:
    return trimesh.util.concatenate([piece.metal, *look.gems(piece.stones), *piece.fills, *(f for _, f in piece.findings)])


def _beyond(a: np.ndarray, b: np.ndarray, px: float) -> float:
    """The share of `a` that lies more than `px` from `b`."""
    return float((a & (ndimage.distance_transform_edt(~b) > px)).sum() / max(a.sum(), 1))


def against_photo(photo, piece: Piece, width: int = 900) -> tuple[str | None, Image.Image]:
    """(what is wrong or None, the two outlines laid over each other: red only the photo, blue only the build)."""
    p = as_photographed(piece.shown())
    b = look.silhouette(p.camera, _mesh(p), width)
    a = np.asarray(Image.fromarray(photo_mask(photo)).resize(b.shape[::-1]))
    img = np.full((*b.shape, 3), 255, np.uint8)
    img[a & b], img[a & ~b], img[b & ~a] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
    ys, xs = np.nonzero(a)
    px = TOLERANCE * max(np.ptp(ys), np.ptp(xs))
    covered, inside = 1 - _beyond(a, b, px), 1 - _beyond(b, a, px)
    wrong = None
    if covered < MIN_COVERED or inside < MIN_INSIDE:
        wrong = (f'on your camera the build covers only {100 * covered:.0f} % of the piece in the photo (at least '
                 f'{100 * MIN_COVERED:.0f} %) and {100 * inside:.0f} % of the build lies on it (at least {100 * MIN_INSIDE:.0f} %). '
                 'Red on the picture is missing from the build, blue is not in the photo')
    return wrong, Image.fromarray(img)
