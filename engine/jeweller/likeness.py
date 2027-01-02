"""Numbers that stop a wrong shape: the build's outline against the photo's, and the lighter version's against the
accepted one's. They never replace the readers: the inside of an outline is theirs. The numbers against the photo, and
their floors, are bench.fit_photo's: the live bench shows the agent the same ones.
"""
import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from bench import camera, corrections as declared, look
from bench.camera import photo_mask
from bench.fit_photo import MIN_COVERED, MIN_INSIDE, TOLERANCE, beyond, covered_inside
from bench.piece import Piece, as_photographed

LIGHT_MM, LIGHT_SHARE = .3, .02     # the lighter version: how far an outline may move, and how much of it may move further
AXES = {'front': (0, 2), 'top': (0, 1), 'side': (1, 2)}
PX_PER_MM = 20
MISS_SLACK = .005
PLACE_MM = .5                       # a marked place lies on the model
TURN_DEG = 5.0
TURN_NOISE = .06                    # a flat pendant's 5 degree lean moves .050 even on ideal pictures: too little to trust
OPEN_ERROR = .02                    # a length that decides something is not proven beyond this
HIDDEN_DEG = 12.0                   # a flat piece leaning this far to the lens still passes the outline
GAP_OPEN = .013                     # outline_gap of true cameras on 5 real photos: .0053 to .0117 (rg230 highest)
REFIT_CLOSES = .6                   # a re-fit that brings the gap under this share of itself found a camera fault,
REFIT_SIZE = .03                    # unless it rescaled more than this: a 9 % shrink once hid a lump (2 degrees: .7 %)
INNER_MISS = .015                   # a mark agrees within this share of the piece's size


def _mesh(piece: Piece) -> trimesh.Trimesh:
    return trimesh.util.concatenate([piece.metal, *look.gems(piece.stones), *piece.fills, *(f for _, f in piece.findings)])


def camera_unproven(photo, piece: Piece) -> str | None:
    """Why nothing may be handed over through the build's camera, or None. A camera solved from marks is measured again,
    on the model and the photo. A stored camera's score is still the build's own word: fits record different measures
    (rg230's band fit .97, its whole outline .87), so no limit on one measure of ours holds them all."""
    p = as_photographed(piece.shown())
    cam = p.camera
    if why := cam.unproven():
        return why
    if cam.marks is None:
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


def outline_gap(a: np.ndarray, b: np.ndarray, skip: np.ndarray | None = None) -> float:
    """Mean distance between the two silhouettes' outlines, both ways, against the piece's size in `a`. Overlap would
    mostly read how thin the piece is: rg230's true camera overlaps .875, as low as a 1 degree error."""
    ea, eb = a & ~ndimage.binary_erosion(a), b & ~ndimage.binary_erosion(b)
    to_b, to_a = ndimage.distance_transform_edt(~eb), ndimage.distance_transform_edt(~ea)
    if skip is not None:                # a declared place (bench.corrections): its outline is measured on neither side
        ea, eb = ea & ~skip, eb & ~skip
    away = to_b[ea].mean() + to_a[eb].mean()
    return float(away / 2 / np.sqrt(a.sum()))


def _refitted(a: np.ndarray, cam, mesh, width: int = 400, skip=None) -> tuple[float, float, float]:
    """(outline gap as the camera stands, after the best small turn, size and shift, how far that size is from 1)."""
    if len(mesh.faces) > 20000:
        mesh = mesh.simplify_quadric_decimation(face_count=20000)
    k = width / cam.width
    want = np.asarray(Image.fromarray(a).resize((width, round(cam.height * k)))) > 0
    low = replace(cam, focal=cam.focal * k, cx=cam.cx * k, cy=cam.cy * k, width=width, height=want.shape[0])
    if skip is not None:
        skip = _sized(skip, want.shape)

    def gap(q) -> float:
        moved = replace(low, rot=Rotation.from_rotvec(q[:3]).as_matrix() @ low.rot, focal=low.focal * np.exp(q[3]),
                        cx=low.cx + q[4], cy=low.cy + q[5])
        return outline_gap(want, look.silhouette(moved, mesh, width), skip)
    steps = np.diag([.05, .05, .05, .03, 8.0, 8.0])
    got = minimize(gap, np.zeros(6), method='Nelder-Mead',
                   options={'initial_simplex': np.vstack([np.zeros(6), steps]), 'maxiter': 250, 'xatol': 1e-4, 'fatol': 1e-6})
    return gap(np.zeros(6)), float(got.fun), float(abs(np.expm1(got.x[3])))


def measured_with(photo, piece: Piece) -> list[str]:
    """What the hand-over looked through, for whoever checks it: the photo's hash (a cropped or cleaned copy is another
    photo) and the camera."""
    cam = {k: v for k, v in as_photographed(piece.shown()).camera.to_dict().items()
           if k in ('rot', 'dist', 'focal', 'cx', 'cy', 'width', 'height')}
    cam['rot'] = np.round(cam['rot'], 5).tolist()
    return [f'camera floor {GAP_OPEN:.1%}, from 2 full-size photos',
            f'photo as measured, sha256 {hashlib.sha256(Path(photo).read_bytes()).hexdigest()}',
            f'camera as measured: {json.dumps(cam)}']


def _where(a: np.ndarray, b: np.ndarray, px_per_mm: float, skip: np.ndarray | None = None) -> str:
    """The side of the photo where the two outlines lie furthest apart, and how far there."""
    ea, eb = a & ~ndimage.binary_erosion(a), b & ~ndimage.binary_erosion(b)
    to_b, to_a = ndimage.distance_transform_edt(~eb), ndimage.distance_transform_edt(~ea)
    if skip is not None:
        ea, eb = ea & ~skip, eb & ~skip
    at = np.vstack([np.argwhere(ea), np.argwhere(eb)])
    off = np.r_[to_b[ea], to_a[eb]]
    rows, cols = np.nonzero(a)
    y, x = (at - [(rows.min() + rows.max()) / 2, (cols.min() + cols.max()) / 2]).T
    side = np.where(np.abs(y) >= np.abs(x), np.where(y < 0, 'top', 'bottom'), np.where(x < 0, 'left', 'right'))
    worst = max(np.unique(side), key=lambda s: off[side == s].mean())
    return f'most at the {worst} of the photo, up to {np.percentile(off[side == worst], 95) / px_per_mm:.1f} mm'


def _sized(mask: np.ndarray, shape: tuple) -> np.ndarray:
    return np.asarray(Image.fromarray(mask).resize(shape[::-1])) > 0


def camera_open(photo, piece: Piece, width: int = 900, corrections: tuple = ()) -> list[str]:
    """The open line for a camera that was not solved from marks (camera_unproven measures those): the hand-over's own
    measure of the final build against the customer's photo. No score that the build recorded counts."""
    p = as_photographed(piece.shown())
    if p.camera.marks is not None:
        return []
    mesh = _mesh(p)
    b = look.silhouette(p.camera, mesh, width)
    seen = photo_mask(photo)
    a = np.asarray(Image.fromarray(seen).resize(b.shape[::-1])) > 0
    skip = declared.excused(corrections, b.shape, seen.shape[::-1])
    gap = outline_gap(a, b, skip)
    if gap <= GAP_OPEN:
        return ['camera fits; does not prove the size of single parts']
    cam, k = p.camera, width / p.camera.width
    small = replace(cam, focal=cam.focal * k, cx=cam.cx * k, cy=cam.cy * k, width=width, height=b.shape[0])
    before, after, resized = _refitted(a, small, mesh, skip=skip)
    reads = f"the build's outline is {gap:.1%} of the piece's size from the photo's, {GAP_OPEN:.1%} allowed"
    if after <= max(GAP_OPEN, REFIT_CLOSES * before) and resized <= REFIT_SIZE:
        line = f'OPEN: camera not proven: {reads}, and a small turn of the camera closes it: the camera is off'
    else:
        line = (f'OPEN: the build differs from the photo: {reads}, {_where(a, b, small.px_per_mm, skip)}, and no small turn of '
                'the camera closes it')
    return [line]


def unproven_angles(photo, piece: Piece, width: int = 900) -> list[str]:
    """Lines for the spec sheet: the piece's axes about which a turn of TURN_DEG neither moves the outline's overlap
    with the photo by TURN_NOISE nor is held by three marks. A lean that small shortens a face-on length by .4 %."""
    p = as_photographed(piece.shown())
    cam, mesh = p.camera, _mesh(p)
    b = look.silhouette(cam, mesh, width)
    a = np.asarray(Image.fromarray(photo_mask(photo)).resize(b.shape[::-1])) > 0
    rows = np.asarray(cam.points, float).reshape(-1, 5)
    size = np.sqrt(photo_mask(photo).sum())
    held = rows[np.linalg.norm(cam.project(rows[:, :3])[0] - rows[:, 3:], axis=1) <= INNER_MISS * size]
    centre = mesh.bounds.mean(0)[None]

    def overlap(mask):
        return (a & mask).sum() / (a | mask).sum()

    def middle(mask):
        return np.array([np.nonzero(mask)[1].mean(), np.nonzero(mask)[0].mean()])

    def seen(wrong) -> tuple[bool, bool]:
        """(the outline tells this camera from the build's, the held marks do), each laid back over it as well as a
        shift allows."""
        there = wrong.project(centre)[0][0] - cam.project(centre)[0][0]
        wrong = replace(wrong, cx=wrong.cx - there[0], cy=wrong.cy - there[1])
        shift = (middle(b) - middle(look.silhouette(wrong, mesh, width))) * cam.width / width
        outline = overlap(b) - overlap(look.silhouette(replace(wrong, cx=wrong.cx + shift[0], cy=wrong.cy + shift[1]),
                                                       mesh, width)) > TURN_NOISE
        if len(held) < 3:
            return outline, False
        off = wrong.project(held[:, :3])[0] - held[:, 3:]
        return outline, np.linalg.norm(off - off.mean(0), axis=1).mean() > INNER_MISS * size

    out = []
    for name, axis in zip('xyz', np.eye(3)):
        wrong = [replace(cam, rot=cam.rot @ Rotation.from_rotvec(np.radians(d) * axis).as_matrix())
                 for d in (TURN_DEG, -TURN_DEG)]
        turned = [seen(c) for c in wrong]
        if all(o for o, _ in turned) or all(m for _, m in turned):
            continue
        # how long each of the piece's own directions shows, this camera against the turned ones (end-on ones are not read)
        shown = np.linalg.norm(cam.rot[:2], axis=0)
        error = max(np.abs(np.linalg.norm(c.rot[:2], axis=0) / np.maximum(shown, 1e-9) - 1)[shown > .35].max()
                    for c in wrong)
        hidden = max(np.abs(np.linalg.norm((cam.rot @ Rotation.from_rotvec(np.radians(d) * axis).as_matrix())[:2], axis=0)
                            - shown)[shown > .35].max() for d in (HIDDEN_DEG, -HIDDEN_DEG)) * np.ptp(mesh.bounds, 0).max()
        line = (f"angle about the piece's {name} axis not proven: a turn of {TURN_DEG:.0f} degrees is not visible in the "
                f'outline; a length read off this photo could be off by {error:.1%}, and a turn of {HIDDEN_DEG:.0f} degrees '
                f'would move such a length by {hidden:.1f} mm; a second photo from another angle settles it')
        if error > OPEN_ERROR:
            line = (f'OPEN: {line}, so no stone size, band width, finger size or height read off it is proven: ask the '
                    'customer or use a second known length')
        out.append(line)
    return out


def against_photo(photo, piece: Piece, width: int = 900, corrections: tuple = ()) -> tuple[str | None, Image.Image]:
    """(what is wrong or None, the two outlines laid over each other: red only the photo, blue only the build, green a
    declared place, which is not counted)."""
    p = as_photographed(piece.shown())
    b = look.silhouette(p.camera, _mesh(p), width)
    seen = photo_mask(photo)
    a = np.asarray(Image.fromarray(seen).resize(b.shape[::-1]))
    img = np.full((*b.shape, 3), 255, np.uint8)
    img[a & b], img[a & ~b], img[b & ~a] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
    skip = declared.excused(corrections, b.shape, seen.shape[::-1])
    if skip is not None:
        img[skip & (a ^ b)] = (60, 170, 90)
    covered, inside = covered_inside(a, b, skip)
    own = {}
    for name in {c.element for c in corrections if c.excuses}:
        meshes = [m for n, m in (*p.element_metal, *p.findings) if n == name]
        if meshes:
            own[name] = look.silhouette(p.camera, trimesh.util.concatenate(meshes), width)
    ys, xs = np.nonzero(a)
    px = TOLERANCE * max(np.ptp(ys), np.ptp(xs)) if len(ys) else 0.0
    wrong = '; '.join(declared.strayed(corrections, a, b, seen.shape[::-1], own, px)
                      + declared.astray(corrections, a, b, seen.shape[::-1])) or None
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
