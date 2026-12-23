"""Numbers that stop a wrong shape: the build's outline against the photo's, and the lighter version's against the
accepted one's. They never replace the readers: the inside of an outline is theirs.

The floors against the photo were set on the 13 finished public pieces whose sheet.jpg shows a photo that can be cut out
(photo panel against build panel, TOLERANCE as below): the least covered 0.864 (N5's two chain strands hang apart) and the
least inside 0.920. rg230 itself covers 1.000; a bare band on rg230's camera covers 0.771.
"""
import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage

from bench import camera, look
from bench.camera import photo_mask
from bench.piece import Piece, as_photographed

TOLERANCE = .015                    # of the photo piece's longer side: camera and tracing slack
MIN_COVERED, MIN_INSIDE = .82, .87
LIGHT_MM, LIGHT_SHARE = .3, .02     # the lighter version: how far an outline may move, and how much of it may move further
AXES = {'front': (0, 2), 'top': (0, 1), 'side': (1, 2)}
PX_PER_MM = 20
SCORE_SLACK = .025                  # the measure's own error: one true camera read .979 to 1.0 at widths 500 to 1200
MISS_SLACK = .005
PLACE_MM = .5                       # a marked place lies on the model


def _mesh(piece: Piece) -> trimesh.Trimesh:
    return trimesh.util.concatenate([piece.metal, *look.gems(piece.stones), *piece.fills, *(f for _, f in piece.findings)])


def _beyond(a: np.ndarray, b: np.ndarray, px: float) -> float:
    """The share of `a` that lies more than `px` from `b`."""
    return float((a & (ndimage.distance_transform_edt(~b) > px)).sum() / max(a.sum(), 1))


def overlap(photo, piece: Piece, width: int = 900) -> float:
    """The score a stored camera records, and the one the hand-over measures again: metal, stones and parts."""
    p = as_photographed(piece.shown())
    return look.outline(photo, p.camera, _mesh(p), width)['overlap']


def camera_unproven(photo, piece: Piece) -> str | None:
    """Why nothing may be handed over through the build's camera, or None. What the build recorded is measured again
    from the camera, the model and the photo. A turn about a ring's finger hole hardly moves its outline, so this does
    not see it; and marks are the build's own reading of the photo."""
    p = as_photographed(piece.shown())
    cam = p.camera
    if why := cam.unproven():
        return why
    if cam.marks is None:
        got = overlap(photo, piece)
        if got < camera.MIN_OVERLAP:
            return f'the camera overlaps the photo {got}, measured here; {camera.MIN_OVERLAP} is needed'
        if cam.overlap is not None and abs(got - cam.overlap) > SCORE_SLACK:
            return f'the camera has {cam.overlap} recorded and {got} measured here: record what the measure gives'
        return None
    if len(cam.points) != cam.marks:
        return f'the camera says {cam.marks} marks and carries no marks to measure again'
    rows = np.asarray(cam.points, float)
    away = trimesh.proximity.closest_point(_mesh(p), rows[:, :3])[1].max()
    if away > PLACE_MM:
        return f'a marked place is {away:.1f} mm off, not on the model'
    miss = float(np.linalg.norm(cam.project(rows[:, :3])[0] - rows[:, 3:], axis=1).mean() / np.sqrt(photo_mask(photo).sum()))
    if miss > camera.MARK_MISS:
        return f"the camera misses its marks by {miss:.3f} of the piece's size, measured here; {camera.MARK_MISS} allowed"
    if cam.miss is not None and abs(miss - cam.miss) > MISS_SLACK:
        return f'the camera has a miss of {cam.miss} recorded and {miss:.4f} measured here'
    return None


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
        moved = max(_beyond(was, now, px), _beyond(now, was, px))
        if moved > LIGHT_SHARE:
            return f'it is another shape seen from {name}: {100 * moved:.0f} % of the outline moved more than {LIGHT_MM} mm'
    return None


def _mm_per_px(piece: Piece) -> float:
    """At the middle of the piece, on the photo's camera."""
    mid = piece.metal.bounds.mean(0)
    step = piece.camera.project(np.array([mid, mid + (1, 0, 0), mid + (0, 1, 0), mid + (0, 0, 1)]))[0]
    return 1 / float(np.linalg.norm(step[1:] - step[0], axis=1).max())
