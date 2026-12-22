"""Many small repeated shapes rebuilt exactly on a rough form's skin, where the clay has them melted: spikes, pyramids, granules,
leaves.

    base = units.skin(clay, part, radius=.6, sink=.2)                  # the skin the units stand on, the relief ironed out
    seen = units.from_photo(base, cam, tip_px, aspect=.6)              # one unit under every tip clicked on the photo
    hidden = units.row(base, path_mm, first=1.6, last=.8, aspect=.6, fade=2)   # where the photo does not show them
    all_ = units.mirrored(base, seen + hidden, plane)
    cells = units.cells(base, all_, sides=4)                           # valleys half way to the neighbours
    clay, report = units.build(clay, base, cells)                      # then clay.finish(clay, bore) as always

A unit is a foot on the base skin, a height along the skin's normal there, the width it takes, and the way its row runs.
Its cell is the polygon between it and its neighbours; a pyramid's facets are exact planes through its tip and two
neighbouring cell corners, so they come out of `clay.finish` flat. A dome (`build(..., profile='dome')`) is half an
ellipsoid, a leaf (`'leaf'`) a pointed blade with a raised midrib that runs the unit's `along` (`pointing`); both are
fitted into the cell and stand apart. All lengths mm, piece frame. Page: agent/skills/units.md.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull, cKDTree

import symmetry

from . import clay as C
from .camera import Camera
from .wires import blend

PROFILES = ('pyramid', 'dome', 'leaf')
CAST_GAP_MM = 0.13       # no slit between two units is narrower: twice the finest printer pixel that says no (crevices)
REACH = 0.62             # of its size: how far a cell runs where no neighbour stops it (0.5 = half way on a square grid)
NEIGHBOUR = 2.0          # sizes: a unit further off does not shape a cell
MIN_APART_MM = 0.4       # feet nearer than this are one unit clicked twice
MIN_HEIGHT_MM = 0.12     # lower than this a unit does not read and is left out (the field's faded end)
MAX_ASPECT = 1.2         # height / width: taller pins do not cast
ROOT_MM = 0.25           # a unit runs this far under its cell's corners, into the base
MELT_MM = 0.8            # how deep under the base the melted relief is replaced
CLEAR_MM = 1.0           # and how far over the tips
FULL_ROUND_MM = 0.7      # units this high or higher get `edge` and `tip` in full
EDGE_OF_FIELD = 0.3      # of a unit's size: over this the rebuilt skin runs back into the clay round the field
ON_SKIN_STEPS = 6
FITTED_MIN_MM = 0.15     # half width: a dome or leaf that its cell holds only smaller does not read
LEAF_RIM = 0.5           # of the blade's middle height: what its edge still stands
LEAF_RIB = 0.3           # share of the height that is the midrib, over the blade
LEAF_RIB_WIDE = 0.18     # the midrib's half width, of the blade's
LEAF_TIP_MM = 0.08       # half width left at a leaf's two points: sharper prints short


@dataclass(frozen=True, eq=False)
class Unit:
    foot: np.ndarray           # on the base skin
    up: np.ndarray             # the base skin's outward normal there
    size: float                # width of its cell
    height: float              # tip over the foot, along `up`
    along: np.ndarray          # in the skin: the way its row runs

    @property
    def tip(self) -> np.ndarray:
        return self.foot + self.height * self.up


@dataclass(frozen=True, eq=False)
class Cell:
    unit: Unit
    corners: np.ndarray        # (n, 3) on the base skin, in order anticlockwise seen from over the tip


# ---------------------------------------------------------------- the skin the units stand on

def skin(clay: C.Clay, part, radius: float = 0.6, sink: float = 0.2, room: float = 2.0) -> C.Clay:
    """The clay with everything smaller than about 2 x `radius` mm ironed out inside `part.bounds`, then moved in by
    `sink` mm to the level of the valleys between the units. room: how far over the clay the tips may stand."""
    if radius < 2 * clay.step or not 0 <= sink <= 1:
        raise ValueError(f'units.skin: radius {radius} mm (2 grid steps or more), sink {sink} mm (0 to 1)')
    base = _room(clay, part.bounds + room * np.array([[-1], [1]]))
    win = C._window(base, part.bounds + room * np.array([[-1], [1]]))
    field = base.field.copy()
    field[win] = ndimage.gaussian_filter(base.field[win], radius / base.step) + np.float32(sink)
    return replace(base, field=field)


def _room(clay: C.Clay, bounds) -> C.Clay:
    """The same clay on a grid that also holds `bounds`, the new cells counting on outwards from its edge so that a ray
    of `clay.pick` cannot leap over the skin."""
    before = np.maximum(np.ceil((clay.lo - bounds[0]) / clay.step).astype(int), 0)
    after = np.maximum(np.ceil((bounds[1] - clay.bounds[1]) / clay.step).astype(int), 0)
    if not (before.any() or after.any()):
        return clay
    field = np.pad(clay.field, list(zip(before, after)), mode='edge')
    for axis in range(3):
        n = field.shape[axis]
        i = np.arange(n)
        out = np.maximum(before[axis] - i, 0) + np.maximum(i - (n - 1 - after[axis]), 0)
        field += (out * clay.step).astype(np.float32).reshape([-1 if k == axis else 1 for k in range(3)])
    return C.Clay(field, clay.lo - before * clay.step, clay.step)


def _on_skin(base: C.Clay, points, way=None) -> np.ndarray:
    """Points moved on to the base skin: along its normal, or along `way` (one direction per point)."""
    p = np.array(points, float).reshape(-1, 3)
    for _ in range(ON_SKIN_STEPS):
        n = base.normal(p)
        d = base.distance(p)
        if way is None:
            p -= d[:, None] * n
        else:
            p -= (d / np.maximum((n * way).sum(1), 0.5))[:, None] * way
    off = np.abs(base.distance(p))
    if off.max() > 2 * base.step:
        i = int(off.argmax())
        raise ValueError(f'units: no base skin under {p[i].round(2).tolist()} ({off[i]:.2f} mm off): give `skin` a larger '
                         'part, or keep the unit on the metal')
    return p


def _flat_to(v: np.ndarray, up: np.ndarray) -> np.ndarray:
    """v laid into the skin with normal up, as a unit vector; any direction of the skin where v runs along up."""
    v = v - (v @ up) * up
    if np.linalg.norm(v) < 1e-6:
        v = np.cross(up, np.eye(3)[np.abs(up).argmin()])
    return v / np.linalg.norm(v)


def _units(base: C.Clay, feet: np.ndarray, sizes, heights, alongs=None) -> list[Unit]:
    ups = base.normal(feet)
    if alongs is None:                                          # no row: towards the nearest neighbour
        near = cKDTree(feet).query(feet, k=min(2, len(feet)))[1].reshape(len(feet), -1)[:, -1]
        alongs = feet[near] - feet
    return [Unit(f, u, float(s), float(h), _flat_to(a, u)) for f, u, s, h, a in zip(feet, ups, sizes, heights, alongs)]


# ---------------------------------------------------------------- where the units are

def _sizes(feet: np.ndarray, size) -> np.ndarray:
    """One width per unit: as given, or the distance to its nearest neighbour."""
    if size is not None:
        return np.broadcast_to(np.asarray(size, float), len(feet)).copy()
    if len(feet) < 2:
        raise ValueError('units: one unit has no neighbour to take its width from: give `size`')
    return cKDTree(feet).query(feet, k=2)[0][:, 1]


def on_skin(base: C.Clay, points_mm, height=None, aspect: float = 0.6, size=None) -> list[Unit]:
    """Units with their feet at (the nearest places of the base skin to) points of the piece. height, size: mm, one or one
    per point; without them the size is the distance to the nearest neighbour and the height `aspect` of it."""
    feet = _on_skin(base, points_mm)
    sizes = _sizes(feet, size)
    heights = aspect * sizes if height is None else np.broadcast_to(np.asarray(height, float), len(feet))
    return _units(base, feet, sizes, heights)


def from_photo(base: C.Clay, cam: Camera, tip_px, height=None, aspect: float = 0.6, size=None) -> list[Unit]:
    """One unit for every tip clicked on the photo: its tip comes to lie under its pixel. height and size as `on_skin`."""
    px = np.asarray(tip_px, float).reshape(-1, 2)
    feet = _on_skin(base, C.pick(base, cam, px))                 # first guess: the skin seen under the tip
    for _ in range(3):
        sizes = _sizes(feet, size)
        heights = aspect * sizes if height is None else np.broadcast_to(np.asarray(height, float), len(px))
        # where the pixel's ray comes down to the tip's height over the base
        tips = np.vstack([C.pick(C.Clay(base.field - np.float32(h), base.lo, base.step), cam, q) for q, h in zip(px, heights)])
        feet = _on_skin(base, tips - heights[:, None] * base.normal(tips))
    return _units(base, feet, sizes, heights)


def row(base: C.Clay, path_mm, first: float, last: float, aspect: float = 0.6, fade: int = 0,
        shift: float = 0.0) -> list[Unit]:
    """Units side by side along a path over the skin (2 or more places, mm), their width shrinking evenly in ratio from
    `first` at its start to `last` at its end. fade: how many at the end also sink away into the plain skin. shift: the
    row starts this share of a width later, 0.5 for every other row of a field."""
    pts = np.asarray(path_mm, float).reshape(-1, 3)
    if len(pts) < 2 or min(first, last) < MIN_APART_MM or not 0 <= shift < 1:
        raise ValueError(f'units.row: 2 places or more, widths {first} and {last} mm of at least {MIN_APART_MM}, shift {shift} in 0..1')
    dense = np.vstack([np.linspace(a, b, max(int(np.linalg.norm(b - a) / base.step), 2)) for a, b in zip(pts[:-1], pts[1:])])
    dense = _on_skin(base, dense)
    s = np.append(0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1)))
    length = s[-1] - shift * first
    mean = first if np.isclose(first, last) else (first - last) / np.log(first / last)
    n = int(round(length / mean))
    if n < 1:
        raise ValueError(f'units.row: a path of {s[-1]:.2f} mm holds no unit {first} to {last} mm wide')
    sizes = first * (last / first) ** (np.arange(n) / max(n - 1, 1))
    at = shift * first + (np.cumsum(sizes) - sizes / 2) * length / sizes.sum()
    feet = _on_skin(base, np.stack([np.interp(at, s, dense[:, k]) for k in range(3)], 1))
    ahead = np.stack([np.interp(at + 0.3, s, dense[:, k]) - np.interp(at - 0.3, s, dense[:, k]) for k in range(3)], 1)
    heights = aspect * sizes
    if fade:
        m = min(fade, n)
        heights[-m:] *= np.arange(m, 0, -1) / (m + 1)
    return _units(base, feet, sizes * length / sizes.sum() if n > 1 else sizes, heights, ahead)


def mirrored(base: C.Clay, units: list[Unit], plane: symmetry.Plane) -> list[Unit]:
    """The units and their mirror images. A unit whose image falls on itself is moved on to the plane; an image that falls
    on a unit already there (clicked on both halves) is left out."""
    n = np.asarray(plane.normal, float)
    out = []
    for u in units:
        off = u.foot @ n - plane.offset
        if abs(off) < 0.35 * u.size:
            foot = _on_skin(base, u.foot - off * n)[0]
            up = base.normal(foot[None])[0]
            out.append(replace(u, foot=foot, up=up, along=_flat_to(u.along, up)))
        else:
            out.append(u)
    tree = cKDTree([u.foot for u in out])
    images = []
    for u in out:
        foot = symmetry.reflect(u.foot[None], n, plane.offset)[0]
        if tree.query(foot)[0] < 0.5 * u.size:
            continue
        foot = _on_skin(base, foot)[0]
        up = base.normal(foot[None])[0]
        images.append(replace(u, foot=foot, up=up, along=_flat_to(symmetry.reflect(u.along[None], n, 0)[0], up)))
    return out + images


def pointing(units: list[Unit], way) -> list[Unit]:
    """The units turned in the skin so that they run `way` (a direction in the piece, such as down the shoulder): where a
    leaf's point goes. Before `cells`."""
    way = np.asarray(way, float)
    if way.shape != (3,) or np.linalg.norm(way) < 1e-9:
        raise ValueError(f'units.pointing: a direction of 3 numbers, not {way.tolist()}')
    return [replace(u, along=_flat_to(way, u.up)) for u in units]


# ---------------------------------------------------------------- their cells

def cells(base: C.Clay, units: list[Unit], sides: int | None = None, valleys_mm=None) -> list[Cell]:
    """Each unit's own polygon. Its edges lie half way to its neighbours (in proportion to their sizes); where 3 or more of
    the clicked valley points (`clay.pick`) are its own, they are its corners instead. sides: the corners a cell is brought
    down to, 4 for four-sided spikes (the shortest edges are closed by running their neighbours on). Units lower than
    MIN_HEIGHT_MM are left out."""
    units = [u for u in units if u.height >= MIN_HEIGHT_MM]
    if not units:
        raise ValueError(f'units.cells: no unit is {MIN_HEIGHT_MM} mm high or more')
    if sides is not None and sides < 3:
        raise ValueError(f'units.cells: {sides} sides; a cell has 3 or more')
    feet = np.array([u.foot for u in units])
    tree = cKDTree(feet)
    if pairs := sorted(tree.query_pairs(MIN_APART_MM)):
        i, j = pairs[0]
        raise ValueError(f'units.cells: two units {np.linalg.norm(feet[i] - feet[j]):.2f} mm apart at '
                         f'{feet[i].round(2).tolist()}: one of them was clicked twice')
    own = _own_valleys(tree, valleys_mm, len(units))
    return [_cell(base, units, tree, i, sides, own[i]) for i in range(len(units))]


def _own_valleys(tree: cKDTree, valleys_mm, n: int) -> list[list]:
    """The clicked valley points of each unit: those not much further from it than from their nearest unit."""
    own = [[] for _ in range(n)]
    for v in np.asarray([] if valleys_mm is None else valleys_mm, float).reshape(-1, 3):
        d, i = tree.query(v, k=min(8, n))
        for dist, j in zip(np.atleast_1d(d), np.atleast_1d(i)):
            if dist <= 1.25 * np.atleast_1d(d)[0]:
                own[j].append(v)
    return own


def _cell(base: C.Clay, units: list[Unit], tree: cKDTree, i: int, sides: int | None, valleys: list) -> Cell:
    u = units[i]
    x, y = u.along, np.cross(u.up, u.along)

    def flat(p):
        return np.stack([(p - u.foot) @ x, (p - u.foot) @ y], -1)
    if len(valleys) >= 3:
        pts = flat(np.array(valleys))
        poly = pts[ConvexHull(pts).vertices]
    else:
        r = REACH * u.size
        poly = np.array([[r, -r], [r, r], [-r, r], [-r, -r]])
        for j in tree.query_ball_point(u.foot, NEIGHBOUR * u.size):
            other = units[j]
            if j == i or other.up @ u.up < 0.2:
                continue
            d = flat(other.foot)
            far = np.linalg.norm(d)
            apart = np.linalg.norm(other.foot - u.foot)
            poly = _clip(poly, d / far, apart * u.size / (u.size + other.size))
        if sides is not None:
            poly = _fewer(poly, sides, 1.2 * u.size)
    if len(poly) < 3 or not _holds(poly, np.zeros(2)):
        raise ValueError(f'units.cells: the tip at {u.tip.round(2).tolist()} has no cell round it (size {u.size:.2f} mm): its '
                         'neighbours or valley points leave it outside; move or drop one')
    corners = u.foot + poly[:, :1] * x + poly[:, 1:] * y
    return Cell(u, _on_skin(base, corners, np.broadcast_to(u.up, corners.shape)))


def _clip(poly: np.ndarray, normal: np.ndarray, offset: float) -> np.ndarray:
    """The part of a convex polygon with p . normal <= offset."""
    side = poly @ normal - offset
    out = []
    for p, q, a, b in zip(poly, np.roll(poly, -1, 0), side, np.roll(side, -1)):
        if a <= 0:
            out.append(p)
        if a * b < 0:
            out.append(p + (q - p) * a / (a - b))
    out = np.array(out).reshape(-1, 2)
    if len(out) < 2:
        return out
    return out[np.linalg.norm(out - np.roll(out, 1, 0), axis=1) > 1e-6]


def _cross2(a: np.ndarray, b: np.ndarray) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def _fewer(poly: np.ndarray, sides: int, reach: float) -> np.ndarray:
    """Edges closed one by one, the one that adds least first, by running its two neighbours on until they meet."""
    while len(poly) > sides:
        best = None
        n = len(poly)
        for i in range(n):
            a, b, c, d = (poly[(i + k - 1) % n] for k in range(4))
            r, s = b - a, c - d
            den = _cross2(r, s)
            if abs(den) < 1e-9:
                continue
            t = _cross2(d - a, s) / den
            meet = a + t * r
            if t < 1 or np.linalg.norm(meet) > reach or _cross2(meet - b, c - b) < 0:
                continue
            added = abs(_cross2(meet - b, c - b))
            if best is None or added < best[0]:
                best = (added, i, meet)
        if best is None:
            break
        _, i, meet = best
        poly = np.roll(poly, -i, 0)
        poly = np.vstack([meet, poly[2:]])
    return poly


def _holds(poly: np.ndarray, p: np.ndarray) -> bool:
    return all(_cross2(b - a, p - a) > 1e-9 for a, b in zip(poly, np.roll(poly, -1, 0)))


# ---------------------------------------------------------------- profiles: a unit's own distance field

def _smax(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    """The overlap of two solids with their common edge rounded over about k mm."""
    return -blend(-a, -b, k) if k > 0 else np.maximum(a, b)


def facets(cell: Cell) -> tuple[np.ndarray, np.ndarray]:
    """A pyramid's flat faces: (outward normals, one per cell edge; the tip they all pass through)."""
    tip = cell.unit.tip
    a, b = cell.corners - tip, np.roll(cell.corners, -1, 0) - tip
    n = np.cross(a, b)
    return n / np.linalg.norm(n, axis=1)[:, None], tip


def _face_bump(p: np.ndarray, tip, a, b) -> np.ndarray:
    """1 over the middle of the triangle tip-a-b, 0 on its edges and outside it."""
    v0, v1, w = a - tip, b - tip, p - tip
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    d20, d21 = w @ v0, w @ v1
    den = d00 * d11 - d01 * d01
    l1, l2 = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    return 27 * np.clip(1 - l1 - l2, 0, 1) * np.clip(l1, 0, 1) * np.clip(l2, 0, 1)


def _pyramid(cell: Cell, p: np.ndarray, edge: float, tip_mm: float, hollow: float) -> np.ndarray:
    normals, tip = facets(cell)
    small = min(1.0, cell.unit.height / FULL_ROUND_MM)         # a small unit is rounded less, or nothing of it is left
    edge, tip_mm = edge * small, tip_mm * small
    out = None
    for n, a, b in zip(normals, cell.corners, np.roll(cell.corners, -1, 0)):
        face = (p - tip) @ n
        if hollow:
            face = face + hollow * _face_bump(p, tip, a, b)
        out = face if out is None else _smax(out, face, edge)
    up = cell.unit.up
    if tip_mm:
        out = _smax(out, (p - tip) @ up + tip_mm, 2 * tip_mm)
    return np.maximum(out, (cell.corners.mean(0) - p) @ up - ROOT_MM)


def _frame(cell: Cell) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The cell seen from over the unit, origin at its foot, x along it: (x, y, corners as (n, 2))."""
    u = cell.unit
    x, y = u.along, np.cross(u.up, u.along)
    return x, y, np.stack([(cell.corners - u.foot) @ x, (cell.corners - u.foot) @ y], 1)


def _edges(poly: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Outward unit normal and distance from the origin of every edge of a polygon that goes anticlockwise."""
    e = np.roll(poly, -1, 0) - poly
    m = np.stack([e[:, 1], -e[:, 0]], 1) / np.linalg.norm(e, axis=1)[:, None]
    return m, (m * poly).sum(1)


def _reach(poly: np.ndarray, way) -> float:
    """From the origin to the polygon's edge in direction `way`."""
    m, d = _edges(poly)
    run = m @ way
    return float((d[run > 1e-9] / run[run > 1e-9]).min())


def _fits(poly: np.ndarray, outline: np.ndarray, inset: float) -> float:
    """By how much (1 at most) an outline round the foot must shrink to stay `inset` inside every edge."""
    m, d = _edges(poly)
    out = outline @ m.T
    room = np.broadcast_to(np.maximum(d - inset, 0), out.shape)
    return float(min(1.0, (room[out > 1e-9] / out[out > 1e-9]).min()))


def _too_small(cell: Cell, half: float) -> None:
    if half < FITTED_MIN_MM:
        raise ValueError(f'units: the cell of the unit at {cell.unit.tip.round(2).tolist()} holds it only {2 * half:.2f} mm '
                         f'wide, {2 * FITTED_MIN_MM} mm is the least: make it wider, or drop it')


def dome_axes(cell: Cell, inset: float) -> tuple[float, float]:
    """A dome's half widths along and across the unit: the largest ellipse round its foot that keeps `inset` mm off the
    cell's edges, so that two neighbours stand 2 x inset apart."""
    _, _, poly = _frame(cell)
    a, b = (min(_reach(poly, w), _reach(poly, -np.array(w))) for w in ((1.0, 0.0), (0.0, 1.0)))
    turn = np.linspace(0, 2 * np.pi, 73)
    k = _fits(poly, np.stack([a * np.cos(turn), b * np.sin(turn)], 1), inset)
    _too_small(cell, k * min(a, b))
    return k * a, k * b


def _leaf_half(s: np.ndarray, wide: float) -> np.ndarray:
    """A leaf's half width at share s of its length: pointed at both ends, widest a little before the middle."""
    return np.maximum(wide * np.sin(np.pi * np.clip(s, 0, 1) ** 0.8) ** 0.8, LEAF_TIP_MM)


def leaf_axes(cell: Cell, inset: float) -> tuple[float, float, float]:
    """(where the leaf starts and ends along the unit, from its foot; its largest half width), inside the cell."""
    _, _, poly = _frame(cell)
    x0, x1 = -_reach(poly, np.array((-1.0, 0.0))), _reach(poly, np.array((1.0, 0.0)))
    wide = min(_reach(poly, np.array((0.0, 1.0))), _reach(poly, np.array((0.0, -1.0))))
    s = np.linspace(0, 1, 41)
    x, half = x0 + s * (x1 - x0), _leaf_half(s, wide)
    k = _fits(poly, np.vstack([np.stack([x, half], 1), np.stack([x, -half], 1)]), inset)
    _too_small(cell, k * wide)
    return k * x0, k * x1, k * wide


def _local(cell: Cell, p: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    u = cell.unit
    x, y, _ = _frame(cell)
    q = p - u.foot
    return q @ x, q @ y, q @ u.up


def _rooted(cell: Cell, p: np.ndarray, d: np.ndarray) -> np.ndarray:
    return np.maximum(d, (cell.corners.mean(0) - p) @ cell.unit.up - ROOT_MM)


def _dome(cell: Cell, p: np.ndarray, inset: float) -> np.ndarray:
    a, b = dome_axes(cell, inset)
    x, y, z = _local(cell, p)
    r = np.array([a, b, cell.unit.height])
    q = np.stack([x, y, np.maximum(z, 0)], -1)                   # upright under the foot's level, into the base
    k0, k1 = np.linalg.norm(q / r, axis=-1), np.linalg.norm(q / r ** 2, axis=-1)
    d = np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -r.min())
    return _rooted(cell, p, d)


def _leaf(cell: Cell, p: np.ndarray, inset: float, edge: float) -> np.ndarray:
    x0, x1, wide = leaf_axes(cell, inset)
    x, y, z = _local(cell, p)
    high = cell.unit.height

    def arch(s):
        return 0.5 + 0.5 * np.sqrt(np.sin(np.pi * np.clip(s, 0, 1)))

    def surface(x, y):
        s = (x - x0) / (x1 - x0)
        half = _leaf_half(s, wide)
        blade = LEAF_RIM + (1 - LEAF_RIM) * (1 - np.clip(y / half, -1, 1) ** 2)
        rib = np.exp(-(y / (LEAF_RIB_WIDE * wide)) ** 2)
        return high * arch(s) / arch(-x0 / (x1 - x0)) * ((1 - LEAF_RIB) * blade + LEAF_RIB * rib)
    h, e = surface(x, y), 0.02
    gx, gy = (surface(x + e, y) - h) / e, (surface(x, y + e) - h) / e
    top = (z - h) / np.sqrt(1 + np.minimum(gx ** 2 + gy ** 2, 8))
    s = (x - x0) / (x1 - x0)
    outline = np.maximum(np.abs(y) - _leaf_half(s, wide), np.maximum(x0 - x, x - x1))
    return _rooted(cell, p, _smax(top, outline, edge * min(1.0, high / FULL_ROUND_MM)))


# ---------------------------------------------------------------- into the clay

def _box(clay: C.Clay, cell: Cell, margin: float) -> tuple:
    """(window of the grid that holds the unit and what it replaces, the places of its cells)."""
    u = cell.unit
    base = np.vstack([cell.corners, u.foot])
    pts = np.vstack([base - MELT_MM * u.up, base + (u.height + CLEAR_MM) * u.up])
    pad = margin + 3 * clay.step
    win = C._window(clay, np.stack([pts.min(0) - pad, pts.max(0) + pad]))
    return win, C._places(clay, win)


def _replaced(cell: Cell, p: np.ndarray, margin: float) -> np.ndarray:
    """How much of the clay at p gives way to the rebuilt skin: 1 over the unit's cell, fading out `margin` round it."""
    u = cell.unit
    out = np.full(p.shape[:-1], -np.inf)
    middle = cell.corners.mean(0)
    for a, b in zip(cell.corners, np.roll(cell.corners, -1, 0)):
        side = np.cross(b - a, u.up)
        side /= np.linalg.norm(side)
        out = np.maximum(out, (p - a) @ (side if (a - middle) @ side > 0 else -side))
    z = (p - u.foot) @ u.up
    return (C._fade((1.5 * margin - out) / margin) * C._fade((z + MELT_MM) / 0.2)
            * C._fade((u.height + CLEAR_MM - z) / 0.2)).astype(np.float32)


def _check(cells_: list[Cell], profile: str, edge: float, tip: float, hollow: float, valley: float) -> None:
    if profile not in PROFILES:
        raise ValueError(f'units.build: profile {profile!r} is one of {PROFILES}')
    if hollow and profile != 'pyramid':
        raise ValueError(f'units.build: `hollow` dishes a pyramid\'s faces; a {profile} has none')
    if not (0 <= edge <= 0.3 and 0 <= tip <= 0.3 and 0 <= hollow <= 0.2 and 0 <= valley <= 0.6):
        raise ValueError(f'units.build: edge {edge} and tip {tip} from 0 to 0.3 mm, hollow {hollow} from 0 to 0.2, valley '
                         f'{valley} from 0 to 0.6')
    for c in cells_:
        u = c.unit
        if u.height > MAX_ASPECT * u.size:
            raise ValueError(f'units.build: the unit at {u.tip.round(2).tolist()} is {u.height:.2f} mm high on {u.size:.2f} mm: '
                             f'over {MAX_ASPECT} x its width does not cast')


def build(clay: C.Clay, base: C.Clay, cells_: list[Cell], profile: str = 'pyramid', edge: float = 0.08,
          tip: float = 0.08, hollow: float = 0.0, valley: float = CAST_GAP_MM, leave: float = C.LEFT_MM) -> tuple[C.Clay, dict]:
    """The clay with its melted relief over the cells taken off down to the base skin and the exact units set on it, as one
    field. profile: 'pyramid', 'dome' or 'leaf'. edge: mm of rounding on a pyramid's edges and a leaf's rim, tip: on a
    pyramid's tip, as a polisher leaves them. hollow: mm that a pyramid's faces dish in at their middle. valley: mm of
    fillet where units meet each other and the base, so that no slit is left; domes and leaves stand that far apart (never
    under CAST_GAP_MM). leave: metal that must stay under the base."""
    _check(cells_, profile, edge, tip, hollow, valley)
    on = np.vstack([np.vstack([c.corners, c.unit.foot]) for c in cells_])
    C._wall_under(base, C.Line(on, base.normal(on)), np.zeros(len(on)), leave)
    tips = np.array([c.unit.tip for c in cells_])
    clay = _room(clay, np.stack([tips.min(0), tips.max(0)]) + CLEAR_MM * np.array([[-1], [1]]))
    shift = np.rint((base.lo - clay.lo) / clay.step).astype(int)
    if not np.allclose(clay.lo + shift * clay.step, base.lo, atol=1e-6):
        raise ValueError('units.build: `base` is not the skin of this clay: make it with units.skin(clay, ...)')
    inset = max(valley, CAST_GAP_MM) / 2 + 0.02                 # of a dome or leaf from its cell's edge
    shape = {'pyramid': lambda c, p: _pyramid(c, p, edge, tip, hollow), 'dome': lambda c, p: _dome(c, p, inset),
             'leaf': lambda c, p: _leaf(c, p, inset, edge)}[profile]
    stood = np.full(clay.field.shape, np.float32(10.0))          # the units' own field
    weight = np.zeros(clay.field.shape, np.float32)
    for c in cells_:
        margin = EDGE_OF_FIELD * c.unit.size
        win, p = _box(clay, c, margin)
        weight[win] = np.maximum(weight[win], _replaced(c, p, margin))
        stood[win] = blend(stood[win], shape(c, p).astype(np.float32), max(valley, 1e-6))
    at = np.nonzero((weight > 0) | (stood < 3 * clay.step))
    places = clay.lo + np.stack(at, -1) * clay.step
    floor = blend(base.distance(places).astype(np.float32), stood[at], max(valley, 1e-6))
    old = clay.field[at]
    field = clay.field.copy()
    field[at] = np.minimum(old + weight[at] * (floor - old), stood[at])
    heights = np.array([c.unit.height for c in cells_])
    report = {'units': len(cells_), 'height_mm': [round(float(heights.min()), 2), round(float(heights.max()), 2)],
              'sides': sorted({len(c.corners) for c in cells_})}
    return replace(clay, field=field), report
