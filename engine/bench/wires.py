"""Scrolls, vines, openwork and bands as one closed solid with a fillet at every joint.

    curves = [Wire('A', points, width=.70, height=.92), ...]            # points: (s, v) mm on the chart
    metal = solid(Finger(9.66), curves, base=RingBand(17.35, width=1.1, thickness=1.0), fillet=.12, step=.04)

Everything is one distance field, so wires that meet flow into each other as cast metal does: no seams, no needles, no
edge that a caster has to clean. Where the photo shows a sharp line (a carved midrib, a blade's spine) that softness is
wrong: use `crest`, a section with a ridge along its top. Exact parts (bore, seats, bails, posts) are cut or added afterwards by CAD.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from . import facets

SAMPLES = 400                # points along a wire, at least
SAMPLE_MM = 0.025            # and never further apart than this: a wire is as round as its samples are close
SHAPE = 2.2                  # section: 2 = ellipse, higher = squarer, 1 = a V
CREST = 1.05                 # `crest`: still an edge, and passes the surface bar at step .04 where a true V (1) does not
BAND_CORNER = 0.38           # mm, corner radius of the band's outside edges
BORE_SPARE = 0.4             # mm of metal inside the finger hole, so that the exact cut leaves no skin
BLOCK = 32                   # the grid is worked in cubes of this many cells, only where metal has a surface
PINHOLE = 0.005              # mm3: a sealed hollow under this (a ball of 0.2 mm) is where two surfaces nearly
                             # touched on the grid; it is filled, a larger one is the design's and is refused
ARM_DEG = 90.0               # a wire is read in stretches that turn at most this much, the closest one counting
STEADY = 0.08                # mm of half width a mm: where a wire swells faster to its end no stretch ends (it would stand out 1 um)
SHIFT_DEG = 40.0             # ... its end moves at most this far round the turn: under half of ARM_DEG, so none meet
BENT_DEG = 25.0              # `_mend` moves a point onto a crease where its faces turn more than this
NICK_MM = 0.015              # a face this far off the true surface by a sharp line is split (the grid left a nick)
MEND_PULL = 0.2              # how much `_mend` holds a point where it is, against its faces' tangent planes
MAX_CELLS = 120_000_000      # cells in those cubes: about four minutes on four cores
SLAB = 40                    # grid layers worked at once by a dense field (bench.rods)


@dataclass(frozen=True, eq=False)
class Path:
    """The middle of a wire in space, one row per sample: its place, the direction its height is measured in, half its
    width and half its height (mm). `fillet` caps the solid's own fillet where this wire meets the ones before it."""
    xyz: np.ndarray
    up: np.ndarray
    half_width: np.ndarray
    half_height: np.ndarray
    shape: float = SHAPE
    fillet: float = np.inf
    tree: cKDTree = field(init=False, repr=False)
    arms: tuple = field(init=False, repr=False)      # (first sample, tree) of each stretch that turns at most ARM_DEG
    radius: float = field(init=False)        # no metal of this wire is further from its middle
    tapers: bool = field(init=False)         # its width or height changes along it

    def __post_init__(self):
        object.__setattr__(self, 'tree', cKDTree(self.xyz))
        object.__setattr__(self, 'radius', float(np.hypot(self.half_width, self.half_height).max()))
        object.__setattr__(self, 'tapers', bool(np.ptp(self.half_width) or np.ptp(self.half_height)))
        if len(self.xyz) == 1:                           # a ball: one place, and no way to turn
            object.__setattr__(self, 'arms', ((0, self.tree),))
            return
        along = np.diff(self.xyz, axis=0)
        along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-12)
        turned = np.r_[0, 0, np.cumsum(np.degrees(np.arccos(np.clip((along[1:] * along[:-1]).sum(1), -1, 1))))]
        cuts = np.searchsorted(turned, np.arange(ARM_DEG, turned[-1], ARM_DEG))
        if self.tapers:
            cuts = self._steady(cuts, turned)
        ends = np.unique(np.r_[0, cuts, len(self.xyz) - 1])
        object.__setattr__(self, 'arms', tuple((a, cKDTree(self.xyz[a:b + 1])) for a, b in zip(ends[:-1], ends[1:])))


    def _steady(self, cuts: np.ndarray, turned: np.ndarray) -> np.ndarray:
        """The cuts moved off an end that swells into a ball: a stretch ends round, and there that end stands out as a
        line in the polish. Each goes to the closest steady width within SHIFT_DEG of its turn. A wire that thins to its
        tip keeps its cuts: it shows no line, and in a tight curl they say which side of it a place is read from."""
        along = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(self.xyz, axis=0), axis=1), 1e-9))]
        to_end = np.where(along > along[-1] / 2, 1, -1)
        slope = np.maximum(*(to_end * np.gradient(half, along) for half in (self.half_width, self.half_height)))
        out = cuts.copy()
        for k, cut in enumerate(cuts):
            if slope[cut] > STEADY:
                near = np.flatnonzero(np.abs(turned - turned[cut]) <= SHIFT_DEG)
                near = near[slope[near] <= max(STEADY, slope[near].min())]
                out[k] = near[np.abs(near - cut).argmin()]
        return out


@dataclass(frozen=True)
class Wire:
    """points: (s, v) of the wire's middle on the chart; width along the chart, height across it: one number, or one per
    point (a tapering tendril); lift: height of the middle above the chart, the same way (a wire crossing over another)."""
    name: str
    points: object
    width: object = 0.70
    height: object = 0.92
    lift: object = 0.0
    smooth: float | None = 0.004  # mm^2 that the curve may leave the traced points by, in all; 0 = exactly through
    #                               them, None = straight from point to point
    shape: float = SHAPE          # the section (SHAPE above)
    fillet: float = np.inf        # caps the solid's fillet where this wire meets the ones before it

    def curve(self) -> np.ndarray:
        """Rows of s, v, half width, half height, lift."""
        from scipy.interpolate import splev, splprep
        p = np.asarray(self.points, float)
        if len(p) < 2 or p.shape[1] != 2:
            raise ValueError(f'wire {self.name}: at least two (s, v) points')
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        fine = int(np.ceil(along[-1] / SAMPLE_MM)) + 1
        if self.smooth is None:
            t, u = np.linspace(0, along[-1], fine), along
            middle = [np.interp(t, u, q) for q in p.T]
        else:
            tck, u = splprep(p.T, s=self.smooth, k=min(3, len(p) - 1))
            t = np.linspace(0, 1, max(SAMPLES, fine))
            middle = splev(t, tck)
        rest = [np.interp(t, u, np.broadcast_to(np.asarray(q, float), len(p))) for q in (self.width, self.height, self.lift)]
        return np.stack([*middle, rest[0] / 2, rest[1] / 2, rest[2]], 1)

    def paths(self, chart) -> list[Path]:
        c = self.curve()
        xyz = chart.place(c[:, 0], c[:, 1], c[:, 4])
        return [Path(xyz, _square_to(xyz, chart.normal(c[:, 0], c[:, 1]), self.name), c[:, 2], c[:, 3], self.shape, self.fillet)]


def _square_to(xyz: np.ndarray, normal: np.ndarray, name: str) -> np.ndarray:
    """The chart's normals turned square to the wire, so that a wire that rises keeps its height."""
    t = np.gradient(xyz, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    up = normal - (normal * t).sum(1, keepdims=True) * t
    size = np.linalg.norm(up, axis=1, keepdims=True)
    if size.min() < 0.1:
        raise ValueError(f'wire {name}: it runs straight up from the chart at {xyz[size.argmin()].round(2).tolist()}')
    return up / size


def crest(name: str, points, width, height, lift=0.0, smooth: float | None = 0.004) -> Wire:
    """A carved line: a wire with a ridge along its top. Lay it on a blade; where forms flow into each other, use a
    plain Wire. Build at step .04 or finer. Its joints take the solid's own fillet: under .04 mm the grid steps along
    them and the surface fails the sign-off."""
    return Wire(name, points, width, height, lift, smooth, shape=CREST)


def layered(name: str, corners, width: float, height: float, over: float, crown: float, closed: bool = False,
            drop: float = 0.0) -> list[Wire]:
    """A rounded wire (width x height) with a narrower one, `over` wide, lying on it: its round top stands `crown` over the
    wire below, so a line of shadow runs along both sides. The highest point lies `drop` under the chart. Each side
    between two corners is a wire of its own: a lattice keeps its corners, one long wire would round them."""
    p = np.asarray(corners, float)
    ends = np.vstack([p, p[:1]]) if closed else p
    tall = 2 * crown + 0.1                       # the upper wire's middle lies just inside the lower one
    return [Wire(f'{name} {i} {part}', (a, b), w, h, lift - drop, 0.0)
            for i, (a, b) in enumerate(zip(ends[:-1], ends[1:]))
            for part, w, h, lift in (('under', width, height, -crown - height / 2), ('over', over, tall, -tall / 2))]


@dataclass(frozen=True)
class RingBand:
    """A plain band: width and thickness at the head and at the back (mm), rounded outside edges."""
    bore_mm: float
    width: float
    thickness: float
    back_width: float | None = None
    back_thickness: float | None = None
    corner: float = BAND_CORNER   # radius of the outside edges; small = faces that meet in a crisp edge

    @property
    def bounds(self) -> np.ndarray:
        r = self.bore_mm / 2 + max(self.thickness, self.back_thickness or 0) + 0.2
        w = max(self.width, self.back_width or 0) / 2 + 0.2
        return np.array([[-r, -w, -r], [r, w, r]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        rr, r_in = np.hypot(p[..., 0], p[..., 2]), self.bore_mm / 2
        f = (1 + p[..., 2] / np.maximum(rr, 1e-6)) / 2
        w = (self.back_width or self.width) * (1 - f) + self.width * f
        t = (self.back_thickness or self.thickness) * (1 - f) + self.thickness * f
        c = min(self.corner, 0.45 * min(self.width, self.back_width or self.width))
        half = (t + BORE_SPARE) / 2
        a, b = np.abs(p[..., 1]) - (w / 2 - c), np.abs(rr - (r_in - BORE_SPARE + half)) - (half - c)
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - c


PLAIN_LEAST_DEG = 20.0     # less plain band than this each side of the bottom is not declared


def plain_band(band: RingBand, paths: list, around=(), fillet: float = 0.12) -> dict:
    """The plain, polished part of `band` once `paths` (the wires and dots laid on it: `curve.paths(chart)`) and
    `around` (((x, y, z), radius) of settings and other metal) are on it, as `bench.checklist.Order(..., **said)`:
    plain_arc_deg each side of the bottom and plain_section (degrees from the bottom, thickness). Read from what is
    built on the band, never from the finished mesh: a ripple cannot shorten its own declaration. {} where less than
    PLAIN_LEAST_DEG stays plain. `fillet`: the one given to `solid`."""
    bore_r = band.bore_mm / 2
    back = band.back_thickness or band.thickness
    deg = np.arange(0.0, 181.0, 15.0)
    thick = back + (band.thickness - back) * (1 - np.cos(np.radians(deg))) / 2
    half = max(band.width, band.back_width or 0.0) / 2
    arc = 180.0
    things = [(path.xyz, path.radius + min(fillet, path.fillet)) for path in paths]
    things += [(np.asarray([centre], float), radius + fillet) for centre, radius in around]
    for xyz, reach in things:
        r = np.hypot(xyz[:, 0], xyz[:, 2])
        from_bottom = np.abs(np.degrees(np.arctan2(xyz[:, 0], -xyz[:, 2])))
        outer = bore_r + np.interp(from_bottom, deg, thick)
        on = (r - reach <= outer) & (r + reach >= bore_r) & (np.abs(xyz[:, 1]) - reach <= half)
        if on.any():
            arc = min(arc, float((from_bottom[on] - np.degrees(reach / bore_r)).min()))
    if arc < PLAIN_LEAST_DEG:
        return {}
    return {'plain_arc_deg': round(arc, 1),
            'plain_section': tuple((float(d), round(float(t), 4)) for d, t in zip(deg, thick))}


def blend(a, b, k: float):
    """The union of two distances with a fillet of about `k` mm where they meet."""
    return np.minimum(a, b) - np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


def _wire_distance(p: np.ndarray, path: Path, reach: float) -> tuple[np.ndarray, np.ndarray]:
    """First-order distance to a wire of superellipse section: (rows of p within reach, their distance). The closest of
    its arms counts: a wire that curls back would else jump from one width to the other halfway between."""
    best = np.full(len(p), np.inf, np.float32)
    for first, tree in path.arms:
        d, i = tree.query(p, distance_upper_bound=reach)
        rows = np.flatnonzero(np.isfinite(d))
        best[rows] = np.minimum(best[rows], _section(p[rows], path, d[rows], i[rows] + first))
    ok = np.isfinite(best)
    return ok, best[ok]


def _between(p: np.ndarray, path: Path, i: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Half the width and height at the places p, read between sample i and its neighbours: the closest sample's own would
    make a tapering end a stair of 5 to 10 microns, a comb in the polish."""
    w, h, rel = path.half_width[i], path.half_height[i], p - path.xyz[i]
    out_w, out_h = w.astype(float), h.astype(float)
    for step in (-1, 1):
        j = np.clip(i + step, 0, len(path.xyz) - 1)
        way = path.xyz[j] - path.xyz[i]
        t = np.clip((rel * way).sum(1) / np.maximum((way * way).sum(1), 1e-18), 0, 1)
        out_w += t * (path.half_width[j] - w)
        out_h += t * (path.half_height[j] - h)
    return out_w, out_h


def _section(p: np.ndarray, path: Path, d: np.ndarray, i: np.ndarray) -> np.ndarray:
    """The distance to the wire's section at sample i, d the distance to that sample."""
    w, h = _between(p, path, i) if path.tapers else (path.half_width[i], path.half_height[i])
    dh = np.abs(((p - path.xyz[i]) * path.up[i]).sum(1))
    d = np.sqrt(np.maximum(d * d - dh * dh, 0))
    g = ((d / w) ** path.shape + (dh / h) ** path.shape) ** (1 / path.shape)
    k1 = np.sqrt((d / w) ** 2 + (dh / h) ** 2) + 1e-6
    k2 = np.sqrt((d / w ** 2) ** 2 + (dh / h ** 2) ** 2) + 1e-6
    return ((g - 1) * k1 / k2).astype(np.float32)


def _box(paths: list[Path], base, pad: float) -> tuple[np.ndarray, np.ndarray]:
    low = [p.xyz.min(0) - p.radius for p in paths] + ([base.bounds[0]] if base is not None else [])
    high = [p.xyz.max(0) + p.radius for p in paths] + ([base.bounds[1]] if base is not None else [])
    if not low:
        raise ValueError('nothing to build: no wire and no base')
    return np.min(low, 0) - pad, np.max(high, 0) + pad


def _wire_blocks(path: Path, lo: np.ndarray, shape: np.ndarray, side: float, reach: float) -> np.ndarray:
    """(n, 3) indices of the blocks that hold a place within reach of the wire."""
    n = int(np.ceil(reach / side))
    around = np.stack(np.meshgrid(*[np.arange(-n, n + 1)] * 3, indexing='ij'), -1).reshape(-1, 3)
    own = np.unique(((path.xyz - lo) // side).astype(int), axis=0)
    near = np.unique((own[:, None] + around).reshape(-1, 3), axis=0)
    near = near[((near >= 0) & (near < shape)).all(1)]
    d, _ = path.tree.query(lo + (near + 0.5) * side, distance_upper_bound=reach + side * np.sqrt(3) / 2)
    return near[np.isfinite(d)]


def _base_blocks(base, lo: np.ndarray, shape: np.ndarray, side: float) -> np.ndarray:
    """(n, 3) indices of the blocks that the base's surface may run through: a corner lies near it."""
    axes = [a + side * np.arange(n + 1) for a, n in zip(lo, shape)]
    d = np.abs(base.distance(np.stack(np.meshgrid(*axes, indexing='ij'), -1)))
    for k in range(3):
        d = np.minimum(np.take(d, range(shape[k]), k), np.take(d, range(1, shape[k] + 1), k))
    return np.argwhere(d < 1.5 * side * np.sqrt(3) / 2)


def _tiles(p: np.ndarray, side: float) -> tuple[np.ndarray, np.ndarray, float]:
    """The places p sorted into cubes: (cube of each place, the cubes' middles, half a cube's diagonal)."""
    lo = p.min(0)
    index = ((p - lo) / side).astype(int)
    shape = index.max(0) + 1
    middles = lo + (np.stack(np.unravel_index(np.arange(shape.prod()), shape), 1) + 0.5) * side
    return np.ravel_multi_index(tuple(index.T), shape), middles, side * np.sqrt(3) / 2


def _field(p: np.ndarray, paths: list[Path], base, fillet: float, step: float) -> np.ndarray:
    """The distance to the piece at the places p (n, 3), exact where it is under 2 steps."""
    w = np.full(len(p), 9.0, np.float32)
    tile, middles, half_diagonal = _tiles(p, 4 * step)
    for path in paths:
        reach = path.radius + fillet + 2 * step
        # only cubes inside the wire's own box can be within reach: the answer is the same, far sooner
        far = reach + half_diagonal
        near = ((middles >= path.xyz.min(0) - far) & (middles <= path.xyz.max(0) + far)).all(1)
        near[near] = np.isfinite(path.tree.query(middles[near], distance_upper_bound=far)[0])
        rows = np.flatnonzero(near[tile])
        ok, dw = _wire_distance(p[rows], path, reach)
        rows = rows[ok]
        w[rows] = blend(w[rows], dw, min(fillet, path.fillet))
    d = w if base is None else blend(base.distance(p).astype(np.float32), w, fillet)
    tiny = 1e-3 * step
    d[np.abs(d) < tiny] = tiny        # a surface through a grid point makes slivers that weld into bare edges
    return d


def _block_field(p: np.ndarray, distance, step: float) -> np.ndarray | None:
    """The distance on a block's grid: at every second point first, then at all points of the double cells that the
    surface can reach. Elsewhere only the sign counts. None: no surface in this block."""
    coarse = distance(p[::2, ::2, ::2].reshape(-1, 3)).reshape((BLOCK // 2 + 1,) * 3)
    fine = np.abs(coarse) < 3 * step          # a surface point has a corner of its double cell within 1.8 steps
    for k in range(3):
        fine = np.repeat(np.take(fine, range(BLOCK // 2), k) | np.take(fine, range(1, BLOCK // 2 + 1), k), 2, k)
    if not fine.any():
        return None
    for k in range(3):
        fine = np.insert(fine, BLOCK, False, k) | np.insert(fine, 0, False, k)
    half = np.arange(BLOCK + 1) // 2
    d = coarse[np.ix_(half, half, half)]
    d[fine] = distance(p[fine])
    return d if d.min() < 0 < d.max() else None


def _block_surface(job, lo, step: float, paths, base, fillet: float):
    """Marching cubes in one block: (vertices, faces, a number per vertex that the next block gives it too)."""
    from skimage.measure import marching_cubes
    block, near = job
    first = np.array(block) * BLOCK
    axes = [a + step * np.arange(i, i + BLOCK + 1) for a, i in zip(lo, first)]
    distance = partial(_field, paths=[paths[i] for i in near], base=base, fillet=fillet, step=step)
    d = _block_field(np.stack(np.meshgrid(*axes, indexing='ij'), -1), distance, step)
    if d is None:
        return None
    v, f, _, _ = marching_cubes(d, 0)
    whole = np.round(v)
    on_grid = np.abs(v - whole) < 1e-4       # a vertex lies on one grid edge, which numbers it: no tolerance needed
    edge = 2 * first + np.where(on_grid, 2 * whole, 2 * np.floor(v) + 1).astype(np.int64)
    return lo + (first + v) * step, f, edge @ np.array([1, 1 << 20, 1 << 40])


def _joined(pieces) -> trimesh.Trimesh:
    """The blocks' surfaces as one mesh, each shared vertex once."""
    _, first, same = np.unique(np.concatenate([k for _, _, k in pieces]), return_index=True, return_inverse=True)
    start = np.cumsum([0] + [len(k) for _, _, k in pieces])
    faces = same[np.concatenate([f + a for (_, f, _), a in zip(pieces, start)])]
    return trimesh.Trimesh(np.concatenate([v for v, _, _ in pieces])[first], faces, process=False)


def _near(p: np.ndarray, blocks: dict, lo, step: float, paths, base, fillet: float) -> np.ndarray:
    """`_field` at places spread over the whole piece: each against the wires of its own block only."""
    keys = ((p - lo) // (BLOCK * step)).astype(int)
    order = np.lexsort(keys.T)
    starts = np.r_[0, np.flatnonzero((np.diff(keys[order], axis=0) != 0).any(1)) + 1, len(p)]

    def one(k):
        rows = order[starts[k]:starts[k + 1]]
        near = blocks.get(tuple(keys[rows[0]]), ())
        return rows, _field(p[rows], [paths[i] for i in near], base, fillet, step)

    d = np.empty(len(p), np.float32)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for rows, got in pool.map(one, range(len(starts) - 1)):
            d[rows] = got
    return d


def _mend(m: trimesh.Trimesh, distance, step: float, rounds: int = 2) -> trimesh.Trimesh:
    """The mesh without the saw teeth that the grid leaves along a sharp line: each point of a face that turns sharply
    moves to where its faces' tangent planes on the true surface meet, which on a crease is the crease itself. Nothing
    moves more than half a step."""
    V, F, h = m.vertices.copy(), m.faces, step / 10
    for _ in range(rounds):
        shape = trimesh.Trimesh(V, F, process=False)
        bent = np.zeros(len(V), bool)
        bent[shape.face_adjacency_edges[shape.face_adjacency_angles > np.radians(BENT_DEG)]] = True
        del shape                                                    # its cached tables are large
        if not bent.any():                                           # smooth all over
            return trimesh.Trimesh(V, F, process=False)
        faces = F[bent[F].any(1)]
        at = V[faces].mean(1)
        g = np.stack([distance(at + e) - distance(at - e) for e in np.eye(3) * h], 1)
        n = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)   # the true surface's normal by each face
        onto = (n * at).sum(1) - distance(at)                                 # and its tangent plane there: n . x
        A, r = np.zeros((len(V), 3, 3)), np.zeros((len(V), 3))
        for k in range(3):
            np.add.at(A, faces[:, k], n[:, :, None] * n[:, None, :])
            np.add.at(r, faces[:, k], onto[:, None] * n)
        move = np.linalg.solve(A[bent] + MEND_PULL * np.eye(3), (r[bent] + MEND_PULL * V[bent])[..., None])[..., 0] - V[bent]
        V[bent] += move * np.minimum(1, step / 2 / np.maximum(np.linalg.norm(move, axis=1, keepdims=True), 1e-12))
    return trimesh.Trimesh(*_split_nicks(V, np.array(F), np.flatnonzero(bent[F].any(1)), distance, h), process=False)


def _onto(p: np.ndarray, distance, h: float) -> np.ndarray:
    """The places moved onto the true surface."""
    g = np.stack([distance(p + e) - distance(p - e) for e in np.eye(3) * h], 1)
    return p - distance(p)[:, None] * g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def _split_nicks(V: np.ndarray, F: np.ndarray, look: np.ndarray, distance, h: float, rounds: int = 3) -> tuple:
    """(V, F): where a face of `look` still stands NICK_MM off the true surface, its longest edge is split, with the face
    on the other side, at a point put on that surface."""
    for _ in range(rounds):
        T = V[F[look]]
        at = np.stack([T.mean(1)] + [(T[:, i] + T[:, (i + 1) % 3]) / 2 for i in range(3)], 1)
        bad = look[np.abs(distance(at.reshape(-1, 3))).reshape(-1, 4).max(1) > NICK_MM]
        if not len(bad):
            break
        longest = np.linalg.norm(V[F[bad]] - V[np.roll(F[bad], -1, 1)], axis=2).argmax(1)
        u, v = F[bad, longest], F[bad, (longest + 1) % 3]
        side = F[:, [0, 1, 2]] * len(V) + F[:, [1, 2, 0]]                       # every face's three edges, directed
        rows = np.flatnonzero(np.isin(side, v * len(V) + u).ravel())
        other = dict(zip(side.ravel()[rows].tolist(), (rows // 3).tolist()))
        used, pairs = set(), []
        for f, a, b in zip(bad.tolist(), u.tolist(), v.tolist()):
            g = other.get(b * len(V) + a)
            if g is not None and f not in used and g not in used:
                used |= {f, g}
                pairs.append((f, g, a, b))
        f, g, a, b = np.array(pairs).T
        mid = _onto((V[a] + V[b]) / 2, distance, h)
        m = len(V) + np.arange(len(mid))
        c, d = F[f].sum(1) - a - b, F[g].sum(1) - a - b                         # the far corner of each face
        F[f], F[g] = np.stack([a, m, c], 1), np.stack([b, m, d], 1)
        more = np.r_[np.stack([m, b, c], 1), np.stack([m, a, d], 1)]
        look = np.r_[look, len(F) + np.arange(len(more))]
        V, F = np.r_[V, mid], np.r_[F, more]
    return V, F


@dataclass(frozen=True)
class _Skin:
    """The piece's true surface, as `facets.even` asks for it."""
    distance: object
    step: float

    def normal(self, p: np.ndarray) -> np.ndarray:
        h = self.step / 10
        g = np.stack([self.distance(p + e) - self.distance(p - e) for e in np.eye(3) * h], 1)
        return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def solid(chart, wires, base=None, fillet: float = 0.12, step: float = 0.05) -> trimesh.Trimesh:
    """One closed mesh of the wires and the base, facets about `step` mm. Raises when it is not one closed body: a wire
    that touches nothing falls off in the flask. Only the blocks of the grid that hold a surface are worked out, so time
    and memory follow the metal, not the size of the piece."""
    paths = [p for w in wires for p in w.paths(chart)]
    lo, hi = _box(paths, base, 3 * step + fillet)
    side = BLOCK * step
    shape = np.ceil((hi - lo) / side).astype(int)
    blocks = {tuple(b): [] for b in (_base_blocks(base, lo, shape, side) if base is not None else ())}
    for i, path in enumerate(paths):
        for b in _wire_blocks(path, lo, shape, side, path.radius + fillet + 2 * step):
            blocks.setdefault(tuple(b), []).append(i)
    if len(blocks) * BLOCK ** 3 > MAX_CELLS:
        raise ValueError(f'{len(blocks) * BLOCK ** 3:,} grid cells: use a larger step than {step} mm')
    work = partial(_block_surface, lo=lo, step=step, paths=paths, base=base, fillet=fillet)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        pieces = [q for q in pool.map(work, sorted(blocks.items())) if q is not None]
    mesh = _without_pinholes(_joined(pieces))
    if any(p.shape < SHAPE for p in paths):          # a crest: its ridge and creases are lines the grid saws
        mesh = _mend(mesh, partial(_near, blocks=blocks, lo=lo, step=step, paths=paths, base=base, fillet=fillet), step)
    # The skin evening (facets.even with _Skin) is held back: it turns bench/test_camera red until fit_ring is mended.
    return one_body(mesh, [w.name for w in wires])


def surface(field: np.ndarray, lo, step: float, names=()) -> trimesh.Trimesh:
    """The skin of a distance field as ONE closed body, or it raises."""
    return one_body(skin(field, lo, step), names)


def skin(field: np.ndarray, lo, step: float) -> trimesh.Trimesh:
    """The closed skin where a distance field is zero; `lo` is the place of its first grid point."""
    from skimage.measure import marching_cubes
    tiny = 1e-3 * step
    field[np.abs(field) < tiny] = tiny        # a surface through a grid point makes slivers that weld into bare edges
    v, f, _, _ = marching_cubes(field, 0, spacing=(step,) * 3)
    m = trimesh.Trimesh(v + lo, f[:, ::-1], process=False)
    if m.volume < 0:
        m.invert()
    return m


def _bodies(m: trimesh.Trimesh) -> list[tuple[float, np.ndarray]]:
    """Volume (negative: a hollow) and middle of each separate closed surface, the largest first."""
    a, b, c = m.faces.T
    links = coo_matrix((np.ones(2 * len(a), bool), (np.r_[a, b], np.r_[b, c])), shape=(len(m.vertices),) * 2)
    n, of_vertex = connected_components(links, directed=False)
    xyz, of_face = m.vertices, of_vertex[a]
    volume = np.bincount(of_face, (xyz[a] * np.cross(xyz[b], xyz[c])).sum(1), n) / 6
    middle = np.stack([np.bincount(of_vertex, q, n) for q in xyz.T], 1) / np.bincount(of_vertex, minlength=n)[:, None]
    return [(volume[i], middle[i]) for i in np.argsort(-np.abs(volume))]


def _without_pinholes(m: trimesh.Trimesh) -> trimesh.Trimesh:
    """The mesh without the sealed hollows and loose specks too small to be anything but the grid's own (PINHOLE)."""
    a, b, c = m.faces.T
    links = coo_matrix((np.ones(2 * len(a), bool), (np.r_[a, b], np.r_[b, c])), shape=(len(m.vertices),) * 2)
    n, of_vertex = connected_components(links, directed=False)
    of_face = of_vertex[a]
    volume = np.bincount(of_face, (m.vertices[a] * np.cross(m.vertices[b], m.vertices[c])).sum(1), n) / 6
    drop = ((np.abs(volume) < PINHOLE) & (np.abs(volume) < np.abs(volume).max()))[of_face]
    if not drop.any():
        return m
    out = trimesh.Trimesh(m.vertices, m.faces[~drop], process=False)
    out.remove_unreferenced_vertices()
    return out


def _closed(faces: np.ndarray) -> bool:
    """Every edge belongs to exactly two faces."""
    edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), 1)
    number = np.sort(edges[:, 0].astype(np.int64) * (int(faces.max()) + 1) + edges[:, 1])
    first, second = number[::2], number[1::2]
    return len(first) == len(second) and bool((first == second).all() and (first[1:] != second[:-1]).all())


def one_body(m: trimesh.Trimesh, names=()) -> trimesh.Trimesh:
    if not _closed(m.faces):
        raise ValueError('the solid is not closed')
    bodies = _bodies(m)
    say = lambda some: '; '.join(f'{abs(v):.2f} mm3 at {c.round(1).tolist()}' for v, c in some[:5])
    if hollow := [q for q in bodies if q[0] < 0]:
        raise ValueError(f'{len(hollow)} sealed hollows, open a drain into each: {say(hollow)}')
    if len(bodies) > 1:
        raise ValueError(f'{len(bodies)} separate bodies: joint missing at {say(bodies[1:])} (wires {", ".join(names)})')
    return m


# what each pattern's two numbers are; a star's step runs from 2 (1 is the plain polygon) to under half its points
CLOSING = {'plait': ('strands', 'bights'), 'rope': ('strands', 'steps'), 'star': ('points', 'step')}


def closes(pattern: str, fixed: int, count: int, cords: int = 1, around_mm: float | None = None) -> int:
    """`count`, when the pattern closes into `cords` separate cords: gcd(fixed, count) == cords. A plait (or Turk's
    head) of `fixed` strands and `count` bights an edge; a rope of `fixed` strands turned `count`/`fixed` of a turn once
    round; a star {fixed/count}. Otherwise refused, with the nearest counts that do (and, given the length the pattern
    runs round, what each then measures). agent/skills/patterns_exact.md has the rules."""
    if pattern not in CLOSING:
        raise ValueError(f'no pattern {pattern!r}: {", ".join(CLOSING)}')
    first, second = CLOSING[pattern]
    if min(fixed, count, cords) < 1:
        raise ValueError(f'{pattern}: {first}, {second} and cords are each at least 1')
    if fixed % cords:
        raise ValueError(f'{pattern}: {fixed} {first} cannot make {cords} cords')
    least, most = (2, (fixed - 1) // 2) if pattern == 'star' else (1, count + fixed)
    if math.gcd(fixed, count) == cords and least <= count <= most:
        return count
    fit = [n for n in range(least, most + 1) if math.gcd(fixed, n) == cords]
    near = [n for n in (max((n for n in fit if n < count), default=None), min((n for n in fit if n > count), default=None))
            if n is not None]
    named = ', '.join(f'{n} ({around_mm / n:.2f} mm each)' if around_mm else str(n) for n in near) or 'none'
    on = f', on {around_mm:g} mm' if around_mm else ''
    raise ValueError(f'{pattern}: {fixed} {first} and {count} {second} make {math.gcd(fixed, count)} cords, '
                     f'not {cords}{on}; nearest that close: {named}')


def finger_hole(bore_mm: float, length: float = 60.0):
    """The exact finger hole to cut last (a manifold3d cylinder along Y, 360 facets)."""
    import manifold3d
    return manifold3d.Manifold.cylinder(length, bore_mm / 2, bore_mm / 2, 360, True).rotate((90, 0, 0))
