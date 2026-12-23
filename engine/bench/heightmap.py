"""A piece that is one relief with a hollow back (a cameo, a plaque, a flat figure), modelled as height maps over the photo.

    f = Frame(px_per_mm=23.2, middle=(865, 752), x0=250, y0=195)                       # photo pixels <-> mm, +Z towards the lens
    skin = belly(region, seam_heights, round_=.8, px_per_mm=f.px_per_mm)               # a round lock, limb or fold over a traced region
    leaf, cell = scales(light, hair, width_px=20)                                      # every pale petal or scale of the photo, as a form
    back = under(front, wall_mm, f.px_per_mm)                                          # the hollow back: an even wall, true on slopes
    metal = solid(outline_mm, front, back, f, step=.055)                               # one closed skin for even_skin.even
    enamel = tiles(kind, top, floor, f)                                                # {number: body} between two heights: Piece.fills

All maps are arrays on the photo's own pixels: heights in mm over the back plane, places as traced. Nothing can be undercut.
One photo from the front gives places, never heights: `seam_heights` and `round_` are decisions, write them in NOTES.
Relief drawn in mm and laid on a band, dome or plate is `bench.heights`.
Run `even_skin.even` on the skin, then add wires, rings and stone seats as exact CAD.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from scipy import ndimage as nd

ROUND_BACK = .16             # mm: the edge between back plane and side is rounded over this, no knife edge


@dataclass(frozen=True)
class Frame:
    px_per_mm: float
    middle: tuple[float, float]              # the photo pixel over x = y = 0
    x0: int = 0                              # the maps' first column and row on the photo
    y0: int = 0

    def mm(self, pixels) -> np.ndarray:
        """Photo pixels -> (x, y) mm."""
        p = np.atleast_2d(np.asarray(pixels, float))
        return np.stack([(p[:, 0] - self.middle[0]) / self.px_per_mm, (self.middle[1] - p[:, 1]) / self.px_per_mm], 1)


def belly(region: np.ndarray, seam: np.ndarray, round_: float, px_per_mm: float) -> np.ndarray:
    """A skin over `region` (mask): just outside it `seam` gives the heights it starts from (mm), carried in smoothly; over
    them stands a belly. round_ 1: a strip becomes a half round as high as half its width; less: flatter."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    if not region.any() or region[0].any() or region[-1].any() or region[:, 0].any() or region[:, -1].any():
        raise ValueError('the region is empty or runs over the edge of the map: leave a free pixel all round')
    n = int(region.sum())
    idx = -np.ones(region.shape, int)
    idx[region] = np.arange(n)
    me, rows, cols, rim = idx[region], [], [], np.zeros(n)
    for axis, by in ((0, 1), (0, -1), (1, 1), (1, -1)):
        beside, z = np.roll(idx, by, axis)[region], np.roll(seam, by, axis)[region]
        inner = beside >= 0
        rows.append(me[inner])
        cols.append(beside[inner])
        rim[me[~inner]] += z[~inner]
    r, c = np.concatenate(rows), np.concatenate(cols)
    laplace = coo_matrix((np.r_[-np.ones(len(r)), np.full(n, 4.)], (np.r_[r, me], np.r_[c, me])), shape=(n, n)).tocsc()
    base, high = spsolve(laplace, np.stack([rim, np.ones(n)], 1)).T
    out = np.zeros(region.shape)
    out[region] = base + round_ * np.sqrt(np.maximum(2 * high, 0)) / px_per_mm
    return out


def scales(light: np.ndarray, where: np.ndarray, hearts=(), *, width_px: float, small: float = 2.8, large: float = 17.0,
           least_px: int = 110, longest: float = 34.0, widest: float = 20.0, reach: float = 46.0) -> tuple[np.ndarray, np.ndarray]:
    """(height of petals, scales or leaves over the skin, 0 to about 1.3; which one a pixel belongs to). light: the photo's
    brightness. A raised scale is paler than the lines round it, so each pale patch between dark lines is one scale: its
    place, size and direction are read, its form is a clean dome. hearts: the middles of open flowers (map pixels); petals
    within `reach` stand higher and dip to them. Dark ground gets no scale. small, large: blur (px) that takes out the
    photo's grain and its slow shading; about a tenth and two thirds of a scale's width. width_px: how wide one scale is on
    this photo, measured; the other sizes are given for a scale 20 px wide and follow it."""
    from skimage.morphology import h_maxima
    from skimage.segmentation import watershed
    if not width_px >= 8:
        raise ValueError(f'width_px {width_px}: a scale under 8 px wide cannot be read, use a larger photo')
    k = width_px / 20.0
    small, large, longest, widest, reach, least_px = small * k, large * k, longest * k, widest * k, reach * k, least_px * k * k
    near = nd.distance_transform_edt(~where, return_distances=False, return_indices=True)
    full = light[tuple(near)]
    fine, broad = nd.gaussian_filter(full, small) - nd.gaussian_filter(full, large), nd.gaussian_filter(full, 1.8 * large)
    mark, _ = nd.label(h_maxima(fine, 1.2) & where)
    cell = watershed(-fine, mark, mask=where)
    yy, xx = np.indices(light.shape).astype(float)
    hearts, out = np.asarray(hearts, float).reshape(-1, 2), np.zeros(light.shape)
    pad = round(14 * k)
    for i, box in enumerate(nd.find_objects(cell), 1):
        if box is None:
            continue
        s = tuple(slice(max(q.start - pad, 0), q.stop + pad) for q in box)
        me, x, y = cell[s] == i, xx[s], yy[s]
        if me.sum() < least_px:
            continue
        pale = me & (fine[s] > 0)
        if pale.sum() < 12 * k * k:
            continue
        w = np.where(pale, fine[s], 0)
        cx, cy = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
        top = np.unravel_index(np.where(me, fine[s], -np.inf).argmax(), me.shape)                            # its palest place
        palest = full[s][top]
        tone = palest / max(broad[s][top], 1)
        if palest < 62 or tone < .72:
            continue
        spread, axes = np.linalg.eigh(np.cov(np.stack([x[pale] - cx, y[pale] - cy])))
        grown = min(np.sqrt(me.sum() / pale.sum()), 1.3)                                                     # out to the dark line
        minor, major = 2.02 * grown * np.sqrt(np.maximum(spread, 6 * k * k))
        major, minor = 1.05 * min(major, 2.4 * minor, longest), 1.05 * min(minor, widest)
        along = ((x - cx) * axes[0, 1] + (y - cy) * axes[1, 1]) / major
        across = ((x - cx) * axes[0, 0] + (y - cy) * axes[1, 0]) / minor
        t = np.sqrt(np.abs(along) ** 2.2 + np.abs(across) ** 2.2)
        lit = np.clip(.45 + .55 * (tone - .85) / .25, .45, 1.15)
        h = np.clip(minor / (13 * k), .55, 1.15) * lit * np.clip(1 - t ** 2.4, 0, 1) ** .7
        inside = nd.gaussian_filter(nd.distance_transform_edt(me) - nd.distance_transform_edt(~me), 1.2 * k)
        h = h * np.sqrt(np.clip((inside + 1.5 * k) / (7 * k), 0, 1))                                         # down to the line between two
        far = np.hypot(hearts[:, 0] - cx, hearts[:, 1] - cy)
        if len(far) and far.min() < reach:
            q = hearts[far.argmin()]
            h = h * (.35 + .65 * np.clip(np.hypot(x - q[0], y - q[1]) / (26 * k), 0, 1)) + .30 * (h > 0)
        else:                                                                                                # it lies over the next one
            h = h * (.72 + .28 * np.clip(along, -1, 1))
        out[s] = np.maximum(out[s], np.where(where[s], h, 0))
    return out, cell


def under(front: np.ndarray, wall, px_per_mm: float, levels: int = 6) -> np.ndarray:
    """The height of a hollow back that leaves `wall` mm (one number, or a map) of metal under `front`, measured square to
    the skin: a ball of that size fits under every point. Not cut off at 0 and with no rim: that is the piece's own."""
    wall = np.broadcast_to(np.asarray(wall, float), front.shape)
    steps = np.unique(np.linspace(wall.min(), wall.max(), levels))
    small, pitch = nd.gaussian_filter(front, 1)[::2, ::2], 2 / px_per_mm
    layers = []
    for t in steps:
        r = int(np.ceil(t / pitch))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1] * pitch
        ball = xx ** 2 + yy ** 2 <= t * t
        rise = np.sqrt(np.maximum(t * t - xx ** 2 - yy ** 2, 0))
        low = nd.grey_erosion(small, footprint=ball, structure=np.where(ball, rise, 0), mode='nearest')
        layers.append(nd.zoom(low, 2, order=1, grid_mode=True, mode='nearest')[:front.shape[0], :front.shape[1]])
    if len(steps) == 1:
        return layers[0]
    layers, at = np.stack(layers), np.interp(wall, steps, np.arange(len(steps)))
    k = np.clip(at.astype(int), 0, len(steps) - 2)
    low, high = (np.take_along_axis(layers, q[None], 0)[0] for q in (k, k + 1))
    return low * (1 - at + k) + high * (at - k)


def _smooth_max(a, b, r: float):
    return np.maximum(a, b) + np.maximum(r - np.abs(a - b), 0) ** 2 / (4 * r)


def solid(outline: np.ndarray, front: np.ndarray, back: np.ndarray, frame: Frame, step: float = .055) -> trimesh.Trimesh:
    """The closed skin between two height maps, inside `outline` (mm to the edge, + on the metal). Give it to
    `even_skin.even`; facets are about `step` mm."""
    from .wires import skin
    s = frame.px_per_mm
    ny, nx = front.shape
    lo = np.array([(frame.x0 - frame.middle[0]) / s, (frame.middle[1] - frame.y0 - ny) / s,
                   back[outline > 0].min() - 4 * step])
    shape = (int(nx / s / step), int(ny / s / step), int((front[outline > 0].max() - lo[2]) / step) + 5)
    x, y = (lo[k] + np.arange(shape[k]) * step for k in (0, 1))
    at = np.meshgrid(frame.middle[1] - y * s - frame.y0, x * s + frame.middle[0] - frame.x0, indexing='ij')
    d, top, low = (nd.map_coordinates(q, at, order=1, mode='nearest').T for q in (outline, front, back))
    slope_top, slope_low = (np.sqrt(1 + sum(g ** 2 for g in np.gradient(q, step))) for q in (top, low))
    field = np.empty(shape, np.float32)
    for k in range(shape[2]):
        z = lo[2] + k * step
        field[..., k] = _smooth_max(np.maximum((z - top) / slope_top, (low - z) / slope_low), -d, ROUND_BACK)
    return skin(nd.gaussian_filter(field, .7), lo, step)


def tiles(kind: np.ndarray, top: np.ndarray, floor: np.ndarray, frame: Frame, step: float = .07,
          least_mm: float = .07) -> dict[int, trimesh.Trimesh]:
    """{number: closed mesh} between two height maps, one for each number >= 0 of `kind`: enamel colours laid side by side in
    a relief, or the skin that is patinated. Left out where it is thinner than `least_mm`, and specks of under 25 cells."""
    s, (h, w) = step * frame.px_per_mm, kind.shape
    ny, nx = int((h - 2) / s), int((w - 2) / s)
    gy, gx = np.mgrid[0:ny + 1, 0:nx + 1] * s
    up, low = (nd.map_coordinates(q, [gy, gx], order=1, mode='nearest') for q in (top, floor))
    k = nd.map_coordinates(kind, [gy[:-1, :-1] + s / 2, gx[:-1, :-1] + s / 2], order=0)
    deep = up - low
    k = np.where(np.min([deep[:-1, :-1], deep[1:, :-1], deep[:-1, 1:], deep[1:, 1:]], 0) > least_mm, k, -1)
    k = _without_corner_joints(_without_specks(k))
    x, y = (gx + frame.x0 - frame.middle[0]) / frame.px_per_mm, (frame.middle[1] - gy - frame.y0) / frame.px_per_mm
    points = np.vstack([np.stack([x, y, z], -1).reshape(-1, 3) for z in (up, low)])
    return {int(i): _tile(k == i, points) for i in np.unique(k) if i >= 0}


def _without_specks(k: np.ndarray, least: int = 25) -> np.ndarray:
    for i in range(k.max() + 1):
        lab, n = nd.label(k == i)
        speck = np.isin(lab, 1 + np.flatnonzero(nd.sum(k == i, lab, range(1, n + 1)) < least))
        near = nd.distance_transform_edt(speck | (k < 0), return_distances=False, return_indices=True)
        k = np.where(speck, k[tuple(near)] if (~speck & (k >= 0)).any() else -1, k)
    return k


def _without_corner_joints(k: np.ndarray) -> np.ndarray:
    """No two cells of one number that meet in a corner only: that is not a solid."""
    for _ in range(60):
        a, b, c, d = k[:-1, :-1], k[:-1, 1:], k[1:, :-1], k[1:, 1:]
        falling, rising = (a == d) & (a != b) & (a != c), (b == c) & (b != a) & (b != d)
        if not (falling | rising).any():
            return k
        k = k.copy()
        y, x = np.nonzero(falling)
        k[y + 1, x + 1] = k[y + 1, x]
        y, x = np.nonzero(rising & ~falling)
        k[y + 1, x] = k[y, x]
    raise ValueError('the fields do not come apart cleanly: smooth their outlines')


def _tile(on: np.ndarray, points: np.ndarray) -> trimesh.Trimesh:
    wide, n = on.shape[1] + 1, len(points) // 2
    y, x = np.nonzero(on)
    a, b, c, d = y * wide + x, y * wide + x + 1, (y + 1) * wide + x, (y + 1) * wide + x + 1
    faces = [np.stack(q, 1) for q in ((a, c, b), (b, c, d), (n + a, n + b, n + c), (n + b, n + d, n + c))]
    pad = np.pad(on, 1)
    for dy, dx, p, q in ((-1, 0, b, a), (1, 0, c, d), (0, -1, a, c), (0, 1, d, b)):
        open_ = ~pad[y + 1 + dy, x + 1 + dx]
        p, q = p[open_], q[open_]
        faces += [np.stack([p, n + q, q], 1), np.stack([p, n + p, n + q], 1)]
    m = trimesh.Trimesh(points, np.concatenate(faces), process=False)
    m.remove_unreferenced_vertices()
    return m
