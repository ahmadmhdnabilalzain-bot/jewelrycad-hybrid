"""Clay for figures: muscles, limbs, fur ridges and carved lines as one closed solid.

    work = [Stroke(Limb([(0, 0, 0), (4, 1, 0)], [.9, .6])), Stroke(Ball((4, 1, 0), (1, .8, .7)), blend=.3),
            Stroke(Limb(eye_line, .08), 'cut', .10)]
    metal = solid(work, step=.05)

A sculptor adds masses and then cuts lines, in that order, and so does this: strokes are applied one after another, each
with its own blend. A wide blend (0.3 mm and more) is flesh over bone, a narrow one (twice the step) is a crisp edge: a
figure whose strokes all have the same blend reads as melted. A tuple of strokes is itself a form, so a head is finished on
its own and then joined to the neck without the neck softening it.

Muscles are `Ball` and `Limb`; polished planes are `Facets`, a cell between a few planes whose edges have a radius of
their own. A figure made of balls and limbs alone reads as inflated:

    muzzle = Facets.around([(1, .5, 0), (1, -.5, 0), ...], edge=.10)                # from its corners, read on the photo
    cheek = Facets([((0, 2, 0), (0, 1, 0)), ((1, 0, 0), (1, .4, 0)), ...], .10, box)     # from its planes
    head = [Stroke(skull), Stroke(muzzle, blend=.25), Stroke(cheek, blend=.05), Stroke(Half(brow, up, box), 'cut', .15)]

Everything is a distance field in mm (metal is negative). Exact parts (finger hole, seats, posts) are cut afterwards by CAD.
"""
from __future__ import annotations

import sys
import tempfile

from dataclasses import dataclass
from functools import cached_property
from itertools import combinations

import numpy as np
import trimesh

from . import side_by_side
from .wires import MAX_CELLS, one_body, skin

FAR = 9.0                    # mm: "no metal near" in a field
REACH = 1.5                  # mm round a form in which its distance is worked out
SAMPLES = 400                # points along a limb
BLOCK = 12                   # cells along a side of the blocks that are worked out or skipped as a whole
SKIP = 1.6                   # a block whose middle is this many half diagonals from the surface holds none of it
WORKERS = 3
PLANES = (3, 16)             # planes of one faceted cell: more cost time and read as a ball again
SOFTEN = 0.7                 # grid cells the field is evened out over: without it every sharp crease has saw teeth


def _radial(p: np.ndarray, half: np.ndarray, power: float) -> np.ndarray:
    """First-order distance to the superellipsoid |x/a|^n + |y/b|^n + |z/c|^n = 1."""
    q = np.abs(p) / half
    g = (q ** power).sum(-1) ** (1 / power)
    slope = np.sqrt(((q ** (power - 1) / half) ** 2).sum(-1)) / np.maximum(g, 1e-6) ** (power - 1)
    return np.where(g > 1e-3, (g - 1) / np.maximum(slope, 1e-6), -np.min(np.broadcast_to(half, p.shape), -1))


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


@dataclass(frozen=True)
class Ball:
    """A mass: half sizes along its three `axes` (rows, piece coordinates); power 2 = ellipsoid, higher = boxier."""
    centre: tuple
    half: tuple
    axes: object = None
    power: float = 2.0

    @cached_property
    def _rows(self) -> np.ndarray:
        return np.eye(3) if self.axes is None else _unit(self.axes)

    @cached_property
    def box(self) -> np.ndarray:
        r = np.abs(self._rows.T) @ np.asarray(self.half, float)
        return np.stack([np.asarray(self.centre) - r, np.asarray(self.centre) + r])

    def distance(self, p: np.ndarray) -> np.ndarray:
        return _radial((p - np.asarray(self.centre)) @ self._rows.T, np.asarray(self.half, float), self.power)


@dataclass(frozen=True)
class Limb:
    """A tapering limb along a spline through `points`. half: half thickness, one number, one per point, or (along
    `side`, across it) per point. side: the direction of the first of these, one or one per point. Ends are round."""
    points: object
    half: object
    side: object = (0.0, 1.0, 0.0)
    power: float = 2.0

    @cached_property
    def _line(self) -> dict:
        from scipy.interpolate import PchipInterpolator, splev, splprep
        from scipy.spatial import cKDTree
        p = np.asarray(self.points, float)
        if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2:
            raise ValueError(f'a limb needs at least two (x, y, z) points, got {p.shape}')
        h = np.asarray(self.half, float)
        h = np.broadcast_to(h[..., None] if h.ndim < 2 else h, (len(p), 2))
        if h.min() <= 0:
            raise ValueError(f'a limb is {h.min():.3f} mm thick at point {int(h.min(1).argmin())}')
        tck, u = splprep(p.T, s=0, k=min(3, len(p) - 1))
        t = np.linspace(0, 1, SAMPLES)
        c, d = np.stack(splev(t, tck), 1), _unit(np.stack(splev(t, tck, der=1), 1))
        half = PchipInterpolator(u, h)(t)           # smooth: straight steps between two widths show as facets on the metal
        side = np.broadcast_to(np.asarray(self.side, float), p.shape)
        side = np.stack([np.interp(t, u, side[:, k]) for k in range(3)], 1)
        side = side - (side * d).sum(1, keepdims=True) * d
        if np.linalg.norm(side, axis=1).min() < 1e-6:
            raise ValueError('a limb runs along its own `side` direction: give another one there')
        side, s = _unit(side), np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        return dict(c=c, d=d, half=half, side=side, across=np.cross(d, side), tree=cKDTree(c), s=s,
                    bend=np.gradient(d, s, axis=0))

    @property
    def middle(self) -> np.ndarray:
        """The points of the limb's own middle line."""
        return self._line['c']

    @cached_property
    def box(self) -> np.ndarray:
        q = self._line
        r = q['half'].max(1, keepdims=True)
        return np.stack([(q['c'] - r).min(0), (q['c'] + r).max(0)])

    def distance(self, p: np.ndarray) -> np.ndarray:
        q = self._line
        _, i = q['tree'].query(p)
        v = p - q['c'][i]
        along = (v * q['d'][i]).sum(-1)
        # the foot of p on the curve, between two samples (a bent limb: sooner on the inside), or the surface has steps
        s = q['s'][i] + along / np.maximum(1 - (v * q['bend'][i]).sum(-1), 0.2)
        half = np.stack([np.interp(s, q['s'], q['half'][:, k]) for k in (0, 1)], -1)
        past = np.where((i == 0) | (i == SAMPLES - 1), along, 0.0)
        local = np.stack([(v * q['side'][i]).sum(-1), (v * q['across'][i]).sum(-1), past], -1)
        return _radial(local, np.concatenate([half, half.min(-1, keepdims=True)], -1), self.power)


@dataclass(frozen=True)
class Half:
    """Everything on the side of a plane that `out` points away from. box: where it is used."""
    point: tuple
    out: tuple
    box: object

    def distance(self, p: np.ndarray) -> np.ndarray:
        return (p - np.asarray(self.point)) @ _unit(self.out)


def _deepest(normals: np.ndarray, offsets: np.ndarray) -> tuple[np.ndarray, float]:
    """The middle and the radius of the largest ball inside the planes n.x <= d (a radius below 0: they enclose nothing)."""
    from scipy.optimize import linprog
    far = 1e3
    s = linprog([0, 0, 0, -1], np.c_[normals, np.ones(len(normals))], offsets, bounds=[(-far, far)] * 3 + [(-far, far)])
    if s.status != 0:
        raise ValueError(f'the planes of a faceted form cannot be used: {s.message}')
    return s.x[:3], float(s.x[3])


@dataclass(frozen=True)
class Facets:
    """A faceted form: the space behind 3 to 16 planes, flat to the grid's precision, its edges rounded to the radius
    `edge` whatever angle the planes meet at. planes: (a point on it, the direction that points out of the metal) each.
    box: where it is used; planes that leave the form open on a side are closed by the box (sharp, meant to lie in metal)."""
    planes: object
    edge: float
    box: object

    @classmethod
    def around(cls, corners, edge: float) -> 'Facets':
        """The cell between corner points (at least 4); four corners that should share a plane are left as two if they do
        not. The edge radius is taken off the corners, so the metal ends a little inside them."""
        from scipy.spatial import ConvexHull, QhullError
        p = np.asarray(corners, float)
        try:
            hull = ConvexHull(p)
        except (QhullError, ValueError) as e:
            raise ValueError(f'{len(p)} corners enclose no faceted form: {str(e).splitlines()[0]}') from e
        flat = np.unique(hull.equations.round(4), axis=0)
        return cls([(-q[3] * q[:3], q[:3]) for q in flat], edge, np.stack([p.min(0), p.max(0)]))

    @cached_property
    def _inset(self) -> tuple[np.ndarray, np.ndarray]:
        """(normals, offsets) of the planes moved in by the edge radius: the form is everything within `edge` of them."""
        n = len(self.planes)
        if not PLANES[0] <= n <= PLANES[1]:
            raise ValueError(f'a faceted form has {PLANES[0]} to {PLANES[1]} planes, got {n}')
        if self.edge <= 0:
            raise ValueError(f'the edge radius of a faceted form is {self.edge} mm: it must be above 0')
        out = np.array([q for _, q in self.planes], float)
        if (np.linalg.norm(out, axis=1) < 1e-9).any():
            raise ValueError(f'plane {int(np.linalg.norm(out, axis=1).argmin())} of a faceted form has no direction')
        out = _unit(out)
        offsets = (np.array([q for q, _ in self.planes], float) * out).sum(1)
        middle, room = _deepest(out, offsets)
        if room <= self.edge:
            raise ValueError(f'the faceted form at {middle.round(2).tolist()} holds a ball of radius {room:.3f} mm: '
                             f'no room for edges of {self.edge} mm')
        return out, offsets - self.edge

    @cached_property
    def _corners(self) -> list[tuple[np.ndarray, np.ndarray]]:
        """The faces, edges and corners: (planes that meet there, inverse of their normals' products)."""
        normals, _ = self._inset
        sets = [np.array(c) for k in (1, 2, 3) for c in combinations(range(len(normals)), k)]
        gram = [normals[c] @ normals[c].T for c in sets]
        return [(c, np.linalg.inv(g)) for c, g in zip(sets, gram) if np.linalg.det(g) > 1e-6]

    def distance(self, p: np.ndarray) -> np.ndarray:
        """Exact outside. The nearest point of a convex cell lies on a face, an edge or a corner whose planes all push
        (weights >= 0); any other such set gives less, so the largest is the distance."""
        normals, offsets = self._inset
        d = p @ normals.T - offsets
        out = d.max(1)
        beyond = np.flatnonzero(out > 0)
        far = d[beyond]
        best = out[beyond]
        for planes, inverse in self._corners[len(normals):]:
            q = far[:, planes]
            weights = q @ inverse
            best = np.where((weights >= 0).all(1), np.maximum(best, np.sqrt(np.maximum((weights * q).sum(1), 0))), best)
        out[beyond] = best
        lo, hi = np.asarray(self.box, float)
        return np.maximum(out - self.edge, np.maximum(lo - p, p - hi).max(1))


@dataclass(frozen=True)
class Shape:
    """Any other form: a function from (n, 3) points to their distance, and the box it lives in."""
    of: object
    box: object

    def distance(self, p: np.ndarray) -> np.ndarray:
        return self.of(p)


@dataclass(frozen=True)
class Stroke:
    """One step of the work: a form added to the metal ('add'), cut out of it ('cut') or the only place where metal may
    stay ('keep'). blend: mm of fillet along the join."""
    form: object                     # Ball, Limb, Half, Facets, Shape or a tuple of Strokes
    op: str = 'add'
    blend: float = 0.1

    @cached_property
    def box(self) -> np.ndarray:
        if not isinstance(self.form, tuple):
            return np.asarray(self.form.box, float)
        return bounds(self.form)


def bounds(work) -> np.ndarray:
    b = [s.box for s in work if s.op == 'add']
    if not b:
        raise ValueError('nothing is added: a piece starts with a stroke that adds metal')
    return np.stack([np.min([q[0] for q in b], 0), np.max([q[1] for q in b], 0)])


def _join(a, b, blend: float):
    return np.minimum(a, b) - np.maximum(blend - np.abs(a - b), 0) ** 2 / (4 * max(blend, 1e-6))


def distance(work, p: np.ndarray) -> np.ndarray:
    """The field of all strokes, in order, at (n, 3) points."""
    out = np.full(len(p), FAR)
    lo, hi = p.min(0), p.max(0)
    for s in work:
        pad = REACH + s.blend
        a, b = s.box[0] - pad, s.box[1] + pad
        if s.op != 'keep' and ((a > hi) | (b < lo)).any():
            continue
        near = slice(None) if s.op == 'keep' else ((p >= a) & (p <= b)).all(1)
        q = p[near]
        if not len(q):
            continue
        d = distance(s.form, q) if isinstance(s.form, tuple) else s.form.distance(q)
        if s.op == 'add':
            out[near] = _join(out[near], d, s.blend)
        elif s.op in ('cut', 'keep'):
            out[near] = -_join(-out[near], d if s.op == 'cut' else -d, s.blend)
        else:
            raise ValueError(f"a stroke is 'add', 'cut' or 'keep', not {s.op!r}")
    return out


_job: tuple = ()             # (work, lo, shape, step) of the field being filled; the worker processes inherit it


def _fill(c: np.ndarray) -> np.ndarray:
    work, lo, shape, step = _job
    grid = np.meshgrid(*(np.arange(a, min(a + BLOCK, n)) * step + o for a, n, o in zip(c, shape, lo)), indexing='ij')
    p = np.stack(grid, -1)
    return distance(work, p.reshape(-1, 3)).reshape(p.shape[:3]).astype(np.float32)


def field(work, lo, shape, step: float) -> np.ndarray:
    """The distance on a grid. A block far from the surface keeps the distance of its middle."""
    import multiprocessing
    global _job
    half = (BLOCK - 1) / 2 * step
    far = SKIP * np.sqrt(3) * half
    if far > REACH:
        raise ValueError(f'a step of {step} mm is too coarse: at most {REACH / (SKIP * np.sqrt(3) * (BLOCK - 1) / 2):.3f} mm')
    corners = np.stack(np.meshgrid(*(np.arange(0, n, BLOCK) for n in shape), indexing='ij'), -1).reshape(-1, 3)
    middle = np.concatenate([distance(work, lo + c * step + half) for c in np.array_split(corners, len(corners) // 4096 + 1)])
    out = np.repeat(np.repeat(np.repeat(middle.reshape([len(range(0, n, BLOCK)) for n in shape]).astype(np.float32),
                    BLOCK, 0), BLOCK, 1), BLOCK, 2)[tuple(slice(n) for n in shape)]
    near = corners[np.abs(middle) <= far]
    _job = (work, np.asarray(lo, float), shape, step)
    fork = multiprocessing.get_context('fork')
    with tempfile.TemporaryFile('w+') as trace, fork.Pool(WORKERS, side_by_side.listen, (trace,)) as pool:
        try:
            filled = pool.map_async(_fill, near, chunksize=32).get(side_by_side.LIMIT_S)
        except multiprocessing.TimeoutError:          # a forked worker stuck on a library thread's lock (side_by_side)
            where = '; '.join(side_by_side.stood(w.pid, trace) for w in pool._pool)    # Pool has no public list
            print(f'forms: the workers gave no grid in {side_by_side.LIMIT_S:g} s: they are killed and it is filled '
                  f'in this process. Workers: {where}', file=sys.stderr, flush=True)
            filled = None
    for c, d in zip(near, filled if filled is not None else map(_fill, near)):
        out[tuple(slice(a, a + n) for a, n in zip(c, d.shape))] = d
    _job = ()
    return out


def mesh(work, step: float = 0.05, box=None) -> trimesh.Trimesh:
    """The surface of the work, facets about `step` mm; `box`: only that part of it, closed at the cut (for a look)."""
    from scipy.ndimage import gaussian_filter
    b = bounds(work) if box is None else np.asarray(box, float)
    lo, hi = b[0] - 3 * step, b[1] + 3 * step
    shape = np.ceil((hi - lo) / step).astype(int) + 1
    if np.prod(shape.astype(float)) > MAX_CELLS:
        raise ValueError(f'{np.prod(shape.astype(float)):,.0f} grid cells: use a larger step than {step} mm')
    f = gaussian_filter(field(work, lo, tuple(shape), step), SOFTEN)
    if box is not None:
        for ax in range(3):
            for end in (0, -1):
                np.moveaxis(f, ax, 0)[end] = step
    if not (f < 0).any():
        raise ValueError(f'no metal between {b[0].round(2).tolist()} and {b[1].round(2).tolist()}')
    return skin(f, lo, step)


def solid(work, step: float = 0.05) -> trimesh.Trimesh:
    """One closed body; raises and names the place when a part floats or a hollow is shut in."""
    return one_body(mesh(work, step))
