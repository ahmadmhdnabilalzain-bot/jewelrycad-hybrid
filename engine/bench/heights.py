"""Relief drawn as a height picture: mm over a ground, on a grid of (s, v) mm, as on a bench chart.

    sheet = Sheet((-5, -5, 5, 5), cell=0.05)
    plump(sheet, [(-3, -2), (3, -2), (3, 2), (-3, 2)], height=0.5, rise=1.2)     # a cushion
    ribbon(sheet, [(-4, 0), (4, 0)], width=0.6, height=0.2, on_top=True)         # a round bar laid across it
    shade(sheet).save('look.png')                                                # look at it before building
    body = solid(sheet, Flat(10), outline, ground=0.1)                           # one closed body on the chart
    ring = seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal) + seats.trimesh_to_manifold(body))

Forms grow into each other and ride over each other here, which a `bench.relief.Motif` (flat levels, strokes on a level
ground) does not do. For flat levels and crisp strokes use `bench.relief`: its walls and ridges are true edges, while a
height picture is only as sharp as its cell.

Onto a ring: `solid` takes any bench chart (`trace.Finger`, `Flat`, `Lifted`, `patterns.Dome`) whose height 0 is the
face of the metal. The body reaches `relief.SINK` into that metal and stands `ground + picture` over it, so nothing is
cleared first; grooves and hollows are cut into the ground, which must be thick enough for them. Union it with the
metal, cut the finger hole after that, and check places on the written file with `relief.skin_height`.

A height is one number per place: no undercuts, no vertical walls. For a whole piece that is one relief with a hollow back,
read off the photo's own pixels (cameo, plaque, flat figure), take `bench.heightmap`.
"""
from __future__ import annotations

import numpy as np
import shapely
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon

import seats

from . import relief
from .wires import one_body

CELL = 0.05                  # mm between the picture's points
MAX_POINTS = 4_000_000       # a 100 x 100 mm picture at CELL: more is a wrong unit


class Sheet:
    """`h[row, column]`: mm over the ground at (s, v) = (s0 + column * cell, v0 + row * cell); box: (s0, v0, s1, v1)."""

    def __init__(self, box, cell: float = CELL):
        s0, v0, s1, v1 = (float(q) for q in box)
        _positive('cell', cell)
        if s1 <= s0 or v1 <= v0:
            raise ValueError(f'box {tuple(box)}: give (s0, v0, s1, v1) with s1 > s0 and v1 > v0')
        columns, rows = (int(np.ceil((b - a) / cell - 1e-9)) + 1 for a, b in ((s0, s1), (v0, v1)))
        if columns * rows > MAX_POINTS:
            raise ValueError(f'{columns} x {rows} points: a larger cell than {cell} mm, or is the box not in mm?')
        self.cell = float(cell)
        self.s = s0 + cell * np.arange(columns)
        self.v = v0 + cell * np.arange(rows)
        self.h = np.zeros((rows, columns))

    def window(self, points, reach: float = 0.0) -> tuple[slice, slice]:
        """The part of the grid within `reach` mm of the points' bounding box."""
        p = np.asarray(points, float)
        lo, hi = p.min(0) - reach, p.max(0) + reach
        columns = slice(*np.searchsorted(self.s, [lo[0], hi[0] + 1e-9]))
        rows = slice(*np.searchsorted(self.v, [lo[1], hi[1] + 1e-9]))
        if rows.start >= rows.stop or columns.start >= columns.stop:
            raise ValueError(f'the form from {p.min(0).round(2).tolist()} to {p.max(0).round(2).tolist()} lies off the sheet')
        return rows, columns

    def places(self, win=(slice(None), slice(None))) -> np.ndarray:
        """(rows, columns, 2): the (s, v) of every point in the window."""
        return np.stack(np.meshgrid(self.s[win[1]], self.v[win[0]]), -1)

    def over(self, win, z: np.ndarray, blend: float = 0.0) -> None:
        """The higher of the picture and z (z <= 0 is no form). blend: mm of height difference within which the two run
        into each other; where they are equal the result stands blend / 4 higher."""
        here = self.h[win]
        high = -relief.chart_space.smooth_union(-here, -z, blend) if blend > 0 else np.maximum(here, z)
        self.h[win] = np.where(z > 0, high, here)

    def add(self, win, z: np.ndarray) -> None:
        """z laid on what is there; z < 0 is cut into it."""
        self.h[win] += z

    def height(self, places) -> np.ndarray:
        """The picture at (n, 2) places, between the grid points by straight lines."""
        p = np.asarray(places, float)
        at = [(p[..., 1] - self.v[0]) / self.cell, (p[..., 0] - self.s[0]) / self.cell]
        return map_coordinates(self.h, at, order=1, mode='nearest')


def _positive(what: str, value) -> None:
    if not np.all(np.asarray(value, float) > 0):
        raise ValueError(f'{what} {value}: must be over 0 mm')


def _inside(sheet: Sheet, outline, win) -> np.ndarray:
    """mm from each point of the window inwards to the outline; 0 outside it."""
    poly = Polygon(outline)
    if not poly.is_valid or poly.is_empty:
        raise ValueError('the outline crosses itself or encloses nothing')
    p = sheet.places(win)
    d = shapely.distance(shapely.points(p[..., 0], p[..., 1]), poly.exterior)
    return np.where(shapely.contains_xy(poly, p[..., 0], p[..., 1]), d, 0.0)


def _line(points, width, height, smooth) -> np.ndarray:
    """Rows of s, v, width, height, closer together than the grid can tell. The curve is relief's own."""
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1:] != (2,) or len(p) < 2:
        raise ValueError(f'a line needs at least two (s, v) points, got shape {p.shape}')
    if (np.linalg.norm(np.diff(p, axis=0), axis=1) < 1e-9).any():
        raise ValueError('a line holds the same point twice in a row')
    return relief._curve(relief.Stroke('line', p, width, height, smooth=smooth))


def _near(sheet: Sheet, line: np.ndarray, reach: float):
    """The window round a line, and for its points: distance to the line, mm along it, and the line's own rows there."""
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1))]
    fine = np.linspace(0, run[-1], int(np.ceil(run[-1] / (sheet.cell / 4))) + 1)
    rows = np.stack([np.interp(fine, run, q) for q in line.T], 1)
    win = sheet.window(line[:, :2], reach)
    d, i = cKDTree(rows[:, :2]).query(sheet.places(win))
    return win, d, fine[i], rows[i]


def _dome(t: np.ndarray, power: float) -> np.ndarray:
    """1 at t = 0, 0 from t = 1 on: (1 - t^2)^power. power 0.5: round with a clear edge; more: it runs out softly."""
    return np.clip(1 - t ** 2, 0, 1) ** power


def _lay(sheet: Sheet, win, z: np.ndarray, sunk: bool, on_top: bool, blend: float) -> None:
    if sunk or on_top:
        sheet.add(win, z)
    else:
        sheet.over(win, z, blend)


def plump(sheet: Sheet, outline, height: float, rise: float, blend: float = 0.0, power: float = 0.5,
          smooth: float | None = None, soften: float = 0.0) -> None:
    """A cushion: 0 on the outline, `height` from `rise` mm inside it (a narrower form stays lower).
    smooth: None keeps the corners, a small number (mm^2, 4 points or more) draws a curve through them. soften: mm of
    blur that takes out the creases where two sides are equally far."""
    _positive('height', height)
    _positive('rise', rise)
    p = np.asarray(outline, float)
    if p.ndim != 2 or p.shape[1:] != (2,) or len(p) < 3:
        raise ValueError(f'an outline needs at least three (s, v) points, got shape {p.shape}')
    if smooth is not None:
        if len(p) < 4:
            raise ValueError('a smoothed outline needs at least four points')
        p = _line(np.vstack([p, p[:1]]), 1, 1, smooth)[:, :2]
    win = sheet.window(p)
    d = _inside(sheet, p, win)
    if soften > 0:
        d = gaussian_filter(d, soften / sheet.cell) * (d > 0)
    z = height * np.clip(1 - (1 - np.clip(d / rise, 0, 1)) ** 2, 0, 1) ** power
    sheet.over(win, z, blend)


def ribbon(sheet: Sheet, points, width, height, on_top: bool = False, blend: float = 0.0, power: float = 0.5,
           smooth: float | None = 0.004) -> None:
    """A round bar along a line, with round ends. width, height (mm): one number or one per point; height < 0 cuts a
    groove. on_top: it rides over what is there; otherwise the higher of the two shows."""
    _positive('width', width)
    high = np.asarray(height, float)
    if not (high.min() > 0 or high.max() < 0):
        raise ValueError(f'height {height}: all raised (> 0) or all sunk (< 0)')
    line = _line(points, width, height, smooth)
    win, d, _, at = _near(sheet, line, float(np.max(width)) / 2)
    z = at[..., 3] * _dome(d / (at[..., 2] / 2), power)
    _lay(sheet, win, z, high.max() < 0, on_top, blend)


def button(sheet: Sheet, centre, half_long: float, half_short: float, height: float, angle: float = 0.0,
           on_top: bool = False, blend: float = 0.0, power: float = 0.5) -> None:
    """An oval boss, or with height < 0 a hollow. angle: degrees from +s towards +v of the long half axis."""
    _positive('half axes', (half_long, half_short))
    if height == 0:
        raise ValueError('a button of height 0 shows nothing')
    c, q = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    reach = max(half_long, half_short)
    win = sheet.window([centre], reach)
    p = sheet.places(win) - np.asarray(centre, float)
    t = np.hypot((p @ [c, q]) / half_long, (p @ [-q, c]) / half_short)
    _lay(sheet, win, height * _dome(t, power), height < 0, on_top, blend)


def ribbed_groove(sheet: Sheet, points, width: float, depth: float, pitch: float, wall: float,
                  smooth: float | None = 0.004) -> None:
    """A channel along a line, crossed by round-topped ribs that come up to the level beside it. depth: between the ribs.
    pitch: from rib to rib, evened out so that a rib closes each end. wall: mm in which each side falls to the floor."""
    for what, value in (('width', width), ('depth', depth), ('pitch', pitch), ('wall', wall)):
        _positive(what, value)
    if wall > width / 2:
        raise ValueError(f'wall {wall} mm: at most half the width {width} mm')
    line = _line(points, width, depth, smooth)
    win, d, along, _ = _near(sheet, line, width / 2)
    length = np.linalg.norm(np.diff(line[:, :2], axis=0), axis=1).sum()
    ribs = max(round(length / pitch), 1)
    side = np.clip((width / 2 - d) / wall, 0, 1)
    sheet.add(win, -depth * side * np.sin(np.pi * ribs * along / length) ** 2)


def scales(sheet: Sheet, outline, row: float, width: float, height: float, angle: float = 90.0, origin=(0, 0),
           fade: float = 0.0) -> None:
    """Overlapping round-ended scales in straight rows, laid on what is inside the outline; every second row is shifted by
    half a scale. row: from row to row. width: of one scale. height: at its tip, falling to 0 two rows back, under the
    scales behind it. angle: degrees from +s that the tips point. origin: the tip of one scale. fade: mm inside the
    outline in which the pattern comes up from nothing."""
    for what, value in (('row', row), ('width', width), ('height', height)):
        _positive(what, value)
    win = sheet.window(np.asarray(outline, float))
    inside = _inside(sheet, outline, win)
    c, q = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    p = sheet.places(win) - np.asarray(origin, float)
    u, x = p @ [c, q], p @ [-q, c]
    length, nose = 2 * row, width / 2
    z = np.zeros_like(u)
    first, last = int(np.floor(u.min() / row)), int(np.ceil((u.max() + length + nose) / row))
    for j in range(last, first - 1, -1):                    # towards the tips' tail: each row covers the one before it
        across = x - (j % 2) * width / 2
        across = across - np.round(across / width) * width
        tip = j * row - nose * (1 - np.sqrt(np.clip(1 - (across / nose) ** 2, 0, 1)))
        back = tip - u
        covers = (back > -1e-9) & (back < length)
        z = np.where(covers, height * np.clip(1 - back / length, 0, 1), z)
    soft = np.clip(inside / fade, 0, 1) if fade > 0 else inside > 0
    sheet.add(win, z * soft)


def ruling(sheet: Sheet, outline, pitch: float, depth: float, angle: float = 0.0, bare_only: bool = True) -> None:
    """Straight, even grooves inside the outline. angle: degrees from +s that the lines run. A line goes through
    (0, 0). bare_only: only where nothing is drawn yet, so draw the forms first."""
    _positive('pitch', pitch)
    _positive('depth', depth)
    win = sheet.window(np.asarray(outline, float))
    where = _inside(sheet, outline, win) > 0
    if bare_only:
        where &= np.abs(sheet.h[win]) < 1e-9
    c, q = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    across = sheet.places(win) @ [-q, c]
    sheet.add(win, -depth * where * (0.5 + 0.5 * np.cos(2 * np.pi * across / pitch)))


def shade(sheet: Sheet, clock: float = 10.5, above_deg: float = 40.0, black_under: float | None = None) -> Image.Image:
    """The picture as matt-bright metal under one lamp, +v up, one pixel per cell. clock: where the lamp stands (12 = +v,
    3 = +s); above_deg: over the face. black_under: heights below this look oxidised. No cast shadows: a sketch to hold
    beside the photo, not the build (`bench.look` renders that)."""
    gv, gs = np.gradient(sheet.h, sheet.cell)
    normal = np.stack([-gs, -gv, np.ones_like(sheet.h)], -1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    a, e = np.radians(clock * 30), np.radians(above_deg)
    lamp = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)])
    half = lamp + [0, 0, 1]
    value = 0.2 + 0.6 * np.clip(normal @ lamp, 0, 1) + 0.3 * np.clip(normal @ (half / np.linalg.norm(half)), 0, 1) ** 30
    if black_under is not None:
        value = np.where(sheet.h < black_under, 0.35 * value, value)
    return Image.fromarray((np.clip(value[::-1], 0, 1) * 255).astype(np.uint8))


def solid(sheet: Sheet, chart, outline, ground: float = 0.0, sink: float = relief.SINK,
          step: float = relief.STEP) -> trimesh.Trimesh:
    """The picture inside the outline as one closed body on a bench chart: from `sink` under the chart to
    `ground + height` over it. ground: mm of plain metal under the picture's 0, at least as deep as its deepest groove."""
    _positive('sink', sink)
    _positive('step', step)
    area = Polygon(outline)
    if not area.is_valid or area.is_empty:
        raise ValueError('the outline crosses itself or encloses nothing')
    s0, v0, s1, v1 = area.bounds
    if s0 < sheet.s[0] - 1e-9 or v0 < sheet.v[0] - 1e-9 or s1 > sheet.s[-1] + 1e-9 or v1 > sheet.v[-1] + 1e-9:
        raise ValueError(f'the outline ({s0:.2f}, {v0:.2f}) to ({s1:.2f}, {v1:.2f}) runs off the sheet')
    used = sheet.h[sheet.window(np.asarray(outline, float))]
    deepest = -min(float(used.min()), 0.0)
    if ground < deepest - 1e-9:
        raise ValueError(f'the picture goes {deepest:.2f} mm under its 0: ground {ground} mm must be at least that')
    box = area.buffer(step).bounds
    s, v = relief._grid(box, step)
    ss, vv = np.meshgrid(s, v, indexing='ij')
    side = relief._signed(outline, ss, vv)
    top = ground + sheet.height(np.stack([ss, vv], -1))

    def field(_s, _v, w, sl):
        return np.maximum(np.maximum(side[sl][..., None], w - top[sl][..., None]), -sink - w)

    body = relief._solid(chart, field, box, -sink, ground + max(float(used.max()), 0.0), step)
    return one_body(seats.manifold_to_trimesh(body))
