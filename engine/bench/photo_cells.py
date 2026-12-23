"""Enamel cells taken straight from the photo, and rows of struck beads: what a generated form melts.

    stripes = stripe_mask(rgba)                                        # dark enamel on gold, or draw your own mask
    masks = colour_masks(rgb, ENAMEL_HUES, within=piece_mask)          # coloured enamel on gold, one mask per colour
    mm = signed_mm(stripes, cam, wall=0.45, least=0.35)                # cells no thinner than `least`, walls of `wall`
    clay, fill = cut_cells(clay, cam, mm, depth=0.5, keep=in_shank)    # flat-floored cells, and what fills them
    metal, fill = exact_cells(metal, solid, cam, mm, depth=0.35, spare=(liner,))   # crisp edges, on the finished mesh
    clay = beads(clay, line, diameter=0.45, pitch=0.5)                 # a milled row along a traced line

The photo's pixels are carried through the piece along the camera's rays. A camera that looks along the finger thus runs a
stripe across the band's width and gives the far side of a head the mirror image of the near one, as an animal has it.
On a skin seen edge-on a stripe is stretched, never narrowed, so walls stay at least as wide as asked.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import repair
import trimesh
from scipy import ndimage
from skimage import color, measure

from .camera import Camera
from .clay import Clay, Line, _from_mesh, _moved, _near_surface, _unit
from .even_skin import smooth

LEAVE_MM = 0.6           # metal under a cell's floor (bench.clay.LEFT_MM)
LEAST_WEB = 0.45         # mm: a cell that leaves less metal than this somewhere is not cut there
WEB_STEP = 0.1           # mm: the grid the webs are looked for on
WEB_PASSES = 3
FILL_GAP = 0.01          # mm the fill stays off its cell, so that the two meshes never share skin
BEAD_SINK = 0.35         # share of a bead's diameter below the skin: it stands proud and casts as one with the metal
# name: ((hue from, hue to) in turns, least saturation). Read on ONE Met museum photo of an enamelled pendant: check them
# over your own photo. Yellow enamel is not here: it cannot be told from gold by hue.
ENAMEL_HUES: dict[str, tuple[tuple[float, float], float]] = {
    'enamel_green': ((0.18, 0.48), 0.30),
    'enamel_red': ((0.90, 0.035), 0.32),       # wraps round 0
    'enamel_blue': ((0.52, 0.75), 0.10),
}


def stripe_mask(rgba: np.ndarray, value: int = 85, grey_value: int = 120, grey_spread: int = 35,
                least_px: int = 60) -> np.ndarray:
    """Black enamel on a gold piece in a cut-out photo. value: brightest channel of plain black; grey_value and
    grey_spread: black with a sheen, lighter but without gold's warmth. Look at the result over the photo."""
    a = np.asarray(rgba, float)
    rgb, alpha = ndimage.gaussian_filter(a[..., :3], (0.8, 0.8, 0)), a[..., 3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    top = rgb.max(-1)
    dark = (alpha > 200) & ((top < value) | ((top < grey_value) & (r - b < grey_spread) & (g < r + 8)))
    lab, _ = ndimage.label(ndimage.binary_opening(dark))
    big = np.flatnonzero(np.bincount(lab.ravel()) >= least_px)
    return np.isin(lab, big[big > 0])


def colour_masks(rgb: np.ndarray, colours: dict[str, tuple[tuple[float, float], float]],
                 within: np.ndarray | None = None) -> dict[str, np.ndarray]:
    """Coloured enamel on a gold piece, one mask per name of `colours` (as ENAMEL_HUES; a hue range whose start is above
    its end wraps round 0). rgb: (h, w, 3) uint8. within: where the piece is. Look at the result over the photo."""
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError(f'colour masks: the picture must be (h, w, 3) uint8, got {rgb.shape} {rgb.dtype}')
    if within is not None and within.shape != rgb.shape[:2]:
        raise ValueError(f'colour masks: `within` is {within.shape}, the picture is {rgb.shape[:2]}')
    hsv = color.rgb2hsv(ndimage.gaussian_filter(rgb / 255.0, (1, 1, 0)))
    hue, saturation = hsv[..., 0], hsv[..., 1]
    out = {}
    for name, ((start, end), least) in colours.items():
        if not all(0 <= v <= 1 for v in (start, end, least)):
            raise ValueError(f'colour masks: {name}: hues {start}, {end} and least saturation {least} must lie in 0 to 1')
        in_range = (hue >= start) & (hue <= end) if start <= end else (hue >= start) | (hue <= end)
        found = ndimage.binary_opening(in_range & (saturation >= least))
        out[name] = found if within is None else found & within.astype(bool)
    return out


def _disk(radius_px: float) -> np.ndarray:
    n = int(np.ceil(radius_px))
    y, x = np.mgrid[-n:n + 1, -n:n + 1]
    return x * x + y * y <= radius_px * radius_px


def signed_mm(mask: np.ndarray, cam: Camera, wall: float = 0.45, least: float = 0.35) -> np.ndarray:
    """mm from each photo pixel to the edge of its cell, positive inside. Parts of the mask thinner than `least` are
    dropped; two cells nearer than `wall` are eaten back until the metal between them is that wide."""
    px = cam.px_per_mm
    cells = ndimage.binary_opening(np.asarray(mask, bool), _disk(least * px / 2))
    lab, n = ndimage.label(cells)
    if not n:
        raise ValueError(f'no part of the mask is {least} mm wide: nothing to cut')
    if n > 1:
        nearest = np.full(cells.shape, np.inf)
        second = np.full(cells.shape, np.inf)
        for k, box in enumerate(ndimage.find_objects(lab), 1):     # each cell only reaches `wall` past its box
            pad = int(wall * px) + 2
            win = tuple(slice(max(s.start - pad, 0), s.stop + pad) for s in box)
            d = ndimage.distance_transform_edt(lab[win] != k)
            a, b = nearest[win], second[win]
            second[win] = np.minimum(b, np.maximum(a, d))
            nearest[win] = np.minimum(a, d)
        cells &= nearest + second >= wall * px
    inside = ndimage.distance_transform_edt(cells)
    outside = ndimage.distance_transform_edt(~cells)
    return np.where(cells, inside - 0.5, 0.5 - outside) / px


def cut_cells(clay: Clay, cam: Camera, mm: np.ndarray, depth: float, keep=None,
              leave: float = LEAVE_MM) -> tuple[Clay, trimesh.Trimesh]:
    """(clay with flat-floored cells `depth` mm deep where `mm` (signed_mm) is positive, the fill that lies flush in them).
    keep(points) -> bool: where False nothing is cut (a finger hole, an eye's setting). Metal thinner than depth + leave
    is not cut, so a cell never goes through an ear."""
    at, p = _near_surface(clay, clay.bounds, depth + 2 * clay.step)
    px, _ = cam.project(p)
    inside = ndimage.map_coordinates(mm, [px[:, 1] - 0.5, px[:, 0] - 0.5], order=1, mode='constant', cval=-1.0)
    if keep is not None:
        inside = np.where(keep(p), inside, -1.0)
    hit = inside > -2 * clay.step
    at, p, inside = tuple(k[hit] for k in at), p[hit], inside[hit]
    n = clay.normal(p)
    foot = p - n * (clay.field[at] + depth + leave)[:, None]        # that far under the cell's floor
    inside = np.where(clay.distance(foot) < 0, inside, -1.0).astype(np.float32)
    old = clay.field[at]
    carved = _moved(clay, at, np.maximum(old, np.minimum(inside, old + depth)).astype(np.float32))

    fill = np.full(clay.field.shape, 1.0, np.float32)
    fill[at] = np.maximum.reduce([old, FILL_GAP - inside, FILL_GAP - (old + depth)])
    if fill.min() >= 0:
        raise ValueError('no cell was cut: the mask does not lie on the clay, or the metal is too thin everywhere')
    return carved, Clay(fill, clay.lo, clay.step).mesh()


def outlines(mm: np.ndarray, px_per_mm: float, smooth_mm: float = 0.06, pitch_mm: float = 0.08) -> list[np.ndarray]:
    """Each cell's border in photo pixels as one smooth closed curve, points about `pitch_mm` apart."""
    out = []
    for line in measure.find_contours(np.pad(ndimage.gaussian_filter(mm, smooth_mm * px_per_mm), 1, constant_values=-1.0), 0):
        uv = line[:-1, ::-1] - 0.5                                  # (row, col) of the padded array -> pixel centres
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(uv, axis=0, append=uv[:1]), axis=1))]
        n = int(along[-1] / (pitch_mm * px_per_mm))
        if n < 8:
            continue
        closed = np.vstack([uv, uv[:1]])
        at = np.linspace(0, along[-1], n, endpoint=False)
        uv = np.stack([np.interp(at, along, closed[:, k]) for k in range(2)], 1)
        out.append(ndimage.gaussian_filter1d(uv, 1.0, axis=0, mode='wrap'))
    return out


def prisms(curves: list[np.ndarray], cam: Camera, near: float, far: float) -> m3d.Manifold:
    """The curves carried along the camera's rays, between `near` and `far` mm from the lens."""
    flat = m3d.CrossSection([c.tolist() for c in curves], m3d.FillRule.EvenOdd)

    def to_piece(u):
        x, y, w = u
        k = w / cam.focal
        return tuple(np.array([(x - cam.cx) * k, (cam.cy - y) * k, cam.dist - w]) @ cam.rot)

    return m3d.Manifold.extrude(flat, far - near).translate([0, 0, near]).warp(to_piece)


def _thin(solid: Clay, least: float) -> np.ndarray:
    """Voxels of metal that no ball `least` mm across, lying inside the metal, reaches."""
    core = solid.field < -least / 2
    return (solid.field < -solid.step / 2) & (ndimage.distance_transform_edt(~core) * solid.step > least / 2 + 2 * solid.step)


def webs(before: trimesh.Trimesh, after: trimesh.Trimesh,
         least: float = LEAST_WEB) -> tuple[list[np.ndarray], trimesh.Trimesh | None]:
    """Where a cut made metal thinner than `least` that was not thin before: (the middle of each such place, one solid
    that holds everything within `least` of them, or None)."""
    pad = 2 * least
    box = np.array([before.bounds[0] - pad, before.bounds[1] + pad])
    a, b = (_from_mesh(m, WEB_STEP, box) for m in (before, after))
    new = _thin(b, least) & ~ndimage.binary_dilation(_thin(a, least), iterations=2)
    lab, n = ndimage.label(new, np.ones((3, 3, 3)))
    size = np.bincount(lab.ravel())
    real = size >= 12                         # a few voxels at a sharp corner are no web
    real[0] = False
    if not real.any():
        return [], None
    found = [b.lo + np.array(c) * b.step for c in ndimage.center_of_mass(new, lab, np.flatnonzero(real))]
    reach = ndimage.gaussian_filter(ndimage.distance_transform_edt(~real[lab]) * b.step, 2.0) - least   # no grid steps
    return found, smooth(Clay(reach.astype(np.float32), b.lo, b.step).mesh())


def exact_cells(metal: trimesh.Trimesh, clay: Clay, cam: Camera, mm: np.ndarray, depth: float, spare=(),
                leave: float = LEAVE_MM, least_web: float = LEAST_WEB) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    """(metal with the cells cut as exact solids, the fill that lies flush in them). Walls are the cells' spline outlines
    carried along the camera's rays and the floor is the skin offset `depth` inwards, so both meet the skin in true
    creases; `cut_cells` rounds them at the clay's grid. `clay`: the SOLID form the metal was made from (before any
    hollowing), which gives the floor. `spare`: solids where nothing is cut. Metal thinner than depth + leave is not cut,
    and where a cell would leave a web under `least_web` (a wall grazing skin seen edge-on) that place is spared."""
    curves = outlines(mm, cam.px_per_mm)
    if not curves:
        raise ValueError('no cell outline in the mask: nothing to cut')
    axis = -cam.rot[2]                                          # from the lens into the scene
    lo, hi = clay.bounds
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    along = (corners - cam.dist * cam.rot[2]) @ axis
    pockets = prisms(curves, cam, float(along.min()) - 1.0, float(along.max()) + 1.0)

    half = (depth + leave) / 2
    thick = ndimage.distance_transform_edt(clay.field >= -half) * clay.step - half - 3 * clay.step
    level = ndimage.gaussian_filter(clay.field, 2.0)            # the field is rougher inside than on the skin
    floor = Clay((level + depth).astype(np.float32), clay.lo, clay.step).mesh()
    allowed = Clay(thick.astype(np.float32), clay.lo, clay.step).mesh()
    pockets = (pockets ^ repair.to_manifold(allowed)) - repair.to_manifold(floor)
    for solid in spare:
        pockets = pockets - solid
    body = repair.to_manifold(metal)
    for attempt in range(WEB_PASSES + 1):
        fill = body ^ pockets
        if fill.is_empty():
            raise ValueError('no cell was cut: the mask does not lie on the metal, or all of it is spared')
        cut = repair.from_manifold(body - pockets)
        thin, around = webs(metal, cut, least_web)
        if not thin or attempt == WEB_PASSES:
            break
        pockets = pockets - repair.to_manifold(around)
    if thin:
        where = '; '.join(np.array2string(c, precision=1) for c in thin[:5])
        raise ValueError(f'{len(thin)} webs under {least_web} mm are left after {WEB_PASSES} passes, at {where}')
    return cut, repair.from_manifold(fill)


def beads(clay: Clay, line: Line, diameter: float, pitch: float) -> Clay:
    """A row of round beads along a traced line, one every `pitch` mm, each sunk BEAD_SINK of its diameter."""
    if pitch < 0.5 * diameter or diameter < 3 * clay.step:
        raise ValueError(f'beads of {diameter} mm every {pitch} mm on a {clay.step} mm grid: pitch at least half the '
                         'diameter, and three grid steps across a bead')
    s = line.at_mm
    at_s = np.arange(diameter / 2, s[-1] - diameter / 2 + 1e-9, pitch)
    if not len(at_s):
        raise ValueError(f'the line is {s[-1]:.2f} mm long, shorter than one bead')
    mid = np.stack([np.interp(at_s, s, line.points[:, k]) for k in range(3)], 1)
    out = _unit(np.stack([np.interp(at_s, s, line.normals[:, k]) for k in range(3)], 1))
    centres = mid + out * diameter * (0.5 - BEAD_SINK)
    r = diameter / 2
    near, p = _near_surface(clay, np.stack([centres.min(0) - diameter, centres.max(0) + diameter]), diameter)
    d = np.full(len(p), np.inf)
    for c in centres:
        d = np.minimum(d, np.linalg.norm(p - c, axis=1) - r)
    return _moved(clay, near, np.minimum(clay.field[near], d).astype(np.float32))
