"""An opening of the photo that the build shut, where metal behind it hides that from the masks.

    found = check(piece, traced(reading.elements), photo)            # versions.standard and .lightweight do it
    found['problems']      # ['opening traced at (1322, 631) px: the build is closed there: ..', ..]
    found['notes']         # what could not be told, or is no deeper than a pocket

bench.break_through and bench.openings compare what one sees THROUGH. Where a photo's opening has the band, a wall or the
other side of the piece behind it, both masks are closed, and a solid plate passes (rg193: a judge found it, no gate). No
mask can find such an opening on the photo either, so the reading traces it, in photo pixels, on the element it is cut in:

    - {name: openwork.pierced_sheet, .., openings: [[[1322, 612], [1359, 612], [1384, 643], [1346, 654]], ..]}

Trace what shows of the opening: its edge, and where a claw or a stone stands before it, that one's outline.

The build is drawn as depth from the photo's camera. Metal that runs from the face round the outline into it with no edge
and no step is the face itself: shut. What lies behind an edge, deeper than the face beside it, is open. Depth alone does
not tell: looked at aslant, an opening may show nothing but its own wall, 0.3 mm down (rg193).
Measured on rg193, share open: the solid plate 0.00; the same place cut, narrower than the photo's, 0.27; its other
openings 0.80 and more. The plate stayed at 0.00 with every drawing scale from 50 to 100 px and edge from 20 to 35 degrees.

NOT seen: an opening nobody traced (an openwork element without any is named in a note); one filled with a pattern of
edges deeper than the face; a wrong size or outline, as long as OPEN_SHARE of the trace is open. A blind pocket is told by a
note only: from one side it can look as deep as an opening whose wall alone shows.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import preprocess

from . import break_through, corrections as declared
from .piece import Piece, as_photographed

PX = 80.0            # per mm, the drawing; fewer where the opening would be wider than WIDEST px
WIDEST = 1500
STEP_MM = 0.03       # a jump in depth between neighbours, or a floor this far down, is no longer the same face
EDGE_DEG = 25.0      # a turn of the face by this much within EDGE_MM is an edge; a rounding from about 0.23 mm up is not
EDGE_MM = 0.1
RIM_MM = (0.2, 0.6)  # the face round the opening: from the nearest a fitted camera may miss by (break_through.NEAR_MM)
OPEN_SHARE = 0.1     # of the trace. Our judgement between the shut 0.00 and the open 0.27 of rg193
DEEP_MM = 0.4        # under it an opening cannot be told from a pocket. Our judgement: a sheet is hardly cast thinner
NARROW_MM = 0.3      # a narrower trace is all edge: nothing to tell


def traced(elements) -> tuple[list, list[str]]:
    """([outline, ..], [the openwork elements without one])."""
    outlines, bare = [], []
    for e in elements or ():
        get = e.get if isinstance(e, dict) else lambda k, d=None, e=e: getattr(e, k, d)
        own = get('openings') or ()
        outlines += own
        if not own and str(get('name', '')).startswith('openwork.'):
            bare.append(get('name'))
    return outlines, bare


def check(piece: Piece, given: tuple, photo, corrections: tuple = ()) -> dict:
    """given: traced(..). corrections: held ones; an opening they declare closed is not asked about. A camera that
    cannot be true is break_through's to refuse: nothing is said here."""
    outlines, bare = given
    problems = []
    notes = [f'{name}: no opening of it is traced in the reading: one that shows metal behind it was not checked' for name in bare]
    if not outlines:
        return {'problems': problems, 'notes': notes}
    size = preprocess.open_photo(photo).size
    if break_through._camera_problems(piece, size, 'the photo'):
        return {'problems': problems, 'notes': notes}
    laid = as_photographed(piece.shown())
    scale = break_through._px_per_mm(piece, laid, size[0])
    if break_through._aim_problems(piece, laid, scale, 'the photo'):
        return {'problems': problems, 'notes': notes}
    for outline in outlines:
        at = np.asarray(outline, float)
        where = f'opening traced at ({at[:, 0].mean():.0f}, {at[:, 1].mean():.0f}) px'
        if at.min() < 0 or (at.max(0) > size).any():
            problems.append(f'{where}: its outline reaches outside the photo ({size[0]} x {size[1]})')
            continue
        im = Image.new('1', size)
        ImageDraw.Draw(im).polygon([tuple(p) for p in at], fill=1)
        ys, xs = np.nonzero(np.asarray(im))
        if len(ys) and declared.listed(corrections, size[::-1], size, ys, xs, 'closes'):
            continue
        wide, share, deep = _look(laid, at, size, scale)
        if wide < NARROW_MM:
            notes.append(f'{where}: {wide:.2f} mm wide, too narrow to tell open from shut (from {NARROW_MM} mm)')
        elif share < OPEN_SHARE:
            problems.append(f'{where}: the photo shows an opening, the build is closed there: {share:.0%} of it lies behind an edge, '
                            f'{OPEN_SHARE:.0%} at least. Metal behind it hides this from the see-through check')
        elif deep < DEEP_MM:
            notes.append(f'{where}: only {deep:.2f} mm deep as the photo looks into it: a blind pocket, or an opening whose wall '
                         'alone shows. Look from the other side')
    return {'problems': problems, 'notes': notes}


def _look(laid: Piece, outline: np.ndarray, size, scale: float) -> tuple[float, float, float]:
    """(width of the trace mm, share of it that is open, how deep under the face beside it)."""
    cam = laid.camera
    box_mm = np.ptp(outline, 0).max() / scale + 2 * RIM_MM[1]
    px = min(PX, WIDEST / box_mm)
    k = px / scale * size[0] / cam.width                         # camera pixels to the drawing's
    cam = replace(cam, focal=cam.focal * k, cx=cam.cx * k, cy=cam.cy * k)
    at, edge = outline * px / scale, int(np.ceil(RIM_MM[1] * px))
    low, high = np.floor(at.min(0)).astype(int) - edge, np.ceil(at.max(0)).astype(int) + edge
    z = depth(cam, laid.metal, low, high)
    im = Image.new('1', z.shape[::-1])
    ImageDraw.Draw(im).polygon([tuple(p) for p in at - low], fill=1)
    inside = np.asarray(im)
    wide = 2 * ndimage.distance_transform_edt(np.pad(inside, 1)).max() / px
    if wide < NARROW_MM:
        return wide, 0.0, 0.0

    hit = np.isfinite(z)
    back = z[hit].min() - 10 if hit.any() else 0.0
    zz = np.where(hit, z, back)
    y, x = np.mgrid[:z.shape[0], :z.shape[1]]
    along = (cam.dist - zz) / cam.focal
    points = np.stack([(x + low[0] - cam.cx) * along, (cam.cy - y - low[1]) * along, zz], -1)
    normal = np.cross(np.gradient(points, axis=0), np.gradient(points, axis=1))
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True) + 1e-12
    normal *= np.where(normal[..., 2:] < 0, -1, 1)                                # towards the viewer

    edges, reach = ~hit, max(1, round(EDGE_MM * px / 2))
    for axis in (0, 1):
        turn = (_moved(normal, reach, axis) * _moved(normal, -reach, axis)).sum(-1)
        edges |= turn < np.cos(np.radians(EDGE_DEG))
        edges |= np.abs(_moved(zz, 1, axis) + _moved(zz, -1, axis) - 2 * zz) > STEP_MM
    away = ndimage.distance_transform_edt(~inside) / px
    parts, _ = ndimage.label(~edges)
    rim = np.unique(parts[(away > RIM_MM[0]) & (away <= RIM_MM[1]) & (parts > 0)])
    face = np.isin(parts, rim) & ~edges
    if not face.any():
        return wide, 1.0, np.inf                                 # nothing round it to be the same face with
    iy, ix = ndimage.distance_transform_edt(~face, return_distances=False, return_indices=True)
    down = ((points[iy, ix] - points) * normal[iy, ix]).sum(-1)
    down[~hit] = np.inf
    behind = inside & ~face & (~edges | ~hit) & (down > STEP_MM)
    if not behind.any():
        return wide, 0.0, 0.0
    settled = face | behind | (~edges & ~face)                   # an edge pixel goes with what is nearest to it
    ny, nx = ndimage.distance_transform_edt(~settled, return_distances=False, return_indices=True)
    share = float((behind[ny, nx] & inside).sum() / inside.sum())
    return wide, share, float(np.percentile(down[behind], 95, method='lower'))


def _moved(a: np.ndarray, by: int, axis: int) -> np.ndarray:
    """a shifted by some pixels; the border repeats, it does not wrap round."""
    n = a.shape[axis]
    return np.take(a, np.clip(np.arange(n) - by, 0, n - 1), axis)


def depth(cam, mesh, low, high) -> np.ndarray:
    """The nearest metal in each pixel of the window low..high of the camera's picture, as Camera.project gives depth
    (larger is nearer), -inf where there is none. A window only, so a million faces take half a second."""
    wide, tall = high - low
    at, z = cam.project(mesh.vertices)
    tri, inv = (at - low)[mesh.faces], (1 / (cam.dist - z))[mesh.faces]             # 1/distance is linear in the picture
    first = np.maximum(np.ceil(tri.min(1)), 0).astype(int)
    last = np.minimum(np.floor(tri.max(1)), (wide - 1, tall - 1)).astype(int)
    seen = (last >= first).all(1)
    tri, inv, first, last = tri[seen], inv[seen], first[seen], last[seen]
    span = last - first + 1
    ends, best, i = np.r_[0, np.cumsum(span.prod(1))], np.zeros(wide * tall), 0
    while i < len(tri):
        j = max(i + 1, int(np.searchsorted(ends, ends[i] + 2_000_000, 'right')) - 1)
        f = np.repeat(np.arange(i, j), span[i:j].prod(1))
        n = np.arange(len(f)) - (ends[f] - ends[i])
        x, y = first[f, 0] + n % span[f, 0], first[f, 1] + n // span[f, 0]
        a, u, v = tri[f, 0], tri[f, 1] - tri[f, 0], tri[f, 2] - tri[f, 0]
        dx, dy = x - a[:, 0], y - a[:, 1]
        with np.errstate(divide='ignore', invalid='ignore'):
            area = u[:, 0] * v[:, 1] - v[:, 0] * u[:, 1]
            s, t = (dx * v[:, 1] - v[:, 0] * dy) / area, (u[:, 0] * dy - dx * u[:, 1]) / area
        on = (s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6)
        near = inv[f, 0] * (1 - s - t) + inv[f, 1] * s + inv[f, 2] * t
        np.maximum.at(best, (y * wide + x)[on], near[on])
        i = j
    with np.errstate(divide='ignore'):
        return np.where(best > 0, cam.dist - 1 / best, -np.inf).reshape(tall, wide)
