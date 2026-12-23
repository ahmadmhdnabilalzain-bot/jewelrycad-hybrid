"""Numbers that stop a wrong shape: the build's outline against the photo's, and the lighter version's against the
accepted one's. They never replace the readers: the inside of an outline is theirs. The numbers against the photo, and
their floors, are bench.fit_photo's: the live bench shows the agent the same ones.
"""
import numpy as np
import trimesh
from PIL import Image, ImageDraw

from bench import look
from bench.camera import photo_mask
from bench.fit_photo import MIN_COVERED, MIN_INSIDE, beyond, covered_inside
from bench.piece import Piece, as_photographed

LIGHT_MM, LIGHT_SHARE = .3, .02     # the lighter version: how far an outline may move, and how much of it may move further
AXES = {'front': (0, 2), 'top': (0, 1), 'side': (1, 2)}
PX_PER_MM = 20


def _mesh(piece: Piece) -> trimesh.Trimesh:
    return trimesh.util.concatenate([piece.metal, *look.gems(piece.stones), *piece.fills, *(f for _, f in piece.findings)])


def against_photo(photo, piece: Piece, width: int = 900) -> tuple[str | None, Image.Image]:
    """(what is wrong or None, the two outlines laid over each other: red only the photo, blue only the build)."""
    p = as_photographed(piece.shown())
    b = look.silhouette(p.camera, _mesh(p), width)
    a = np.asarray(Image.fromarray(photo_mask(photo)).resize(b.shape[::-1]))
    img = np.full((*b.shape, 3), 255, np.uint8)
    img[a & b], img[a & ~b], img[b & ~a] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
    covered, inside = covered_inside(a, b)
    wrong = None
    if covered < MIN_COVERED or inside < MIN_INSIDE:
        wrong = (f'on your camera the build covers only {100 * covered:.0f} % of the piece in the photo (at least '
                 f'{100 * MIN_COVERED:.0f} %) and {100 * inside:.0f} % of the build lies on it (at least {100 * MIN_INSIDE:.0f} %). '
                 'Red on the picture is missing from the build, blue is not in the photo')
    return wrong, Image.fromarray(img)


def _flat(mesh: trimesh.Trimesh, axes, lo, size) -> np.ndarray:
    im = Image.new('1', size)
    d = ImageDraw.Draw(im)
    for t in (mesh.vertices[:, axes] - lo)[mesh.faces] * PX_PER_MM:
        d.polygon([tuple(q) for q in t], fill=1)
    return np.asarray(im)


def other_shape(piece: Piece, lighter: Piece) -> str | None:
    """Where the lighter build's outline, stones and parts drawn, is not the accepted one's: the photo's camera, front, top,
    side. Lighter takes gold from behind; it does not change what is seen."""
    a, b = _mesh(piece), _mesh(lighter)
    mm_px = 900 / piece.camera.width
    views = {'the photo': (look.silhouette(piece.camera, a, 900), look.silhouette(piece.camera, b, 900),
                           LIGHT_MM / _mm_per_px(piece) * mm_px)}
    for name, axes in AXES.items():
        axes = list(axes)
        lo = np.minimum(a.bounds[0], b.bounds[0])[axes] - 1
        size = tuple(int(v) for v in np.ceil((np.maximum(a.bounds[1], b.bounds[1])[axes] - lo + 1) * PX_PER_MM))
        views['the ' + name] = (_flat(a, axes, lo, size), _flat(b, axes, lo, size), LIGHT_MM * PX_PER_MM)
    for name, (was, now, px) in views.items():
        moved = max(beyond(was, now, px), beyond(now, was, px))
        if moved > LIGHT_SHARE:
            return f'it is another shape seen from {name}: {100 * moved:.0f} % of the outline moved more than {LIGHT_MM} mm'
    return None


def _mm_per_px(piece: Piece) -> float:
    """At the middle of the piece, on the photo's camera."""
    mid = piece.metal.bounds.mean(0)
    step = piece.camera.project(np.array([mid, mid + (1, 0, 0), mid + (0, 1, 0), mid + (0, 0, 1)]))[0]
    return 1 / float(np.linalg.norm(step[1:] - step[0], axis=1).max())
