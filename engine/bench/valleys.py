"""Closes crevices too narrow to print, mould or polish to a round floor.

    from bench import valleys
    man += valleys.fillings(seats.manifold_to_trimesh(man), 0.16)     # nothing narrower than 0.16 stays open

A ball of that diameter is rolled over the outside; the metal is what it cannot reach (a morphological closing, on a grid). Only the
fillings come from the grid. They are added to the drawn body and lie just under its skin everywhere else, so exact spheres, wires and
plates stay exact: a whole piece meshed again from a grid shows facets in the polish. Open corners (over 76 degrees)
stay as drawn: `floors` gives the narrow ones among them a round floor, drawn exactly.
Where the form is known, draw it instead (two balls: a waist of revolution; two wires: a groove) and keep this for the rest.
It takes 3 minutes and 8 GB on a ring of 3 million faces; the time grows with the inverse square of `h`, the memory with the cube.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh
from numba import njit, prange
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

import seats
from bench import cuts, facets

EVEN = 3                   # rounds in which the fillings' points are spread evenly over them
BAND = 2.6                 # cells beyond the ball in which the distance is worked out


@njit(cache=True, error_model="numpy")
def _near(px, py, pz, a, ab, ac):
    ax, ay, az = px - a[0], py - a[1], pz - a[2]
    d1 = ab[0]*ax + ab[1]*ay + ab[2]*az; d2 = ac[0]*ax + ac[1]*ay + ac[2]*az
    bx, by, bz = ax - ab[0], ay - ab[1], az - ab[2]
    d3 = ab[0]*bx + ab[1]*by + ab[2]*bz; d4 = ac[0]*bx + ac[1]*by + ac[2]*bz
    cx, cy, cz = ax - ac[0], ay - ac[1], az - ac[2]
    d5 = ab[0]*cx + ab[1]*cy + ab[2]*cz; d6 = ac[0]*cx + ac[1]*cy + ac[2]*cz
    va = d3*d6 - d5*d4; vb = d5*d2 - d1*d6; vc = d1*d4 - d3*d2
    if d1 <= 0 and d2 <= 0: v = w = 0.0
    elif d3 >= 0 and d4 <= d3: v, w = 1.0, 0.0
    elif d6 >= 0 and d5 <= d6: v, w = 0.0, 1.0
    elif vc <= 0 and d1 >= 0 and d3 <= 0: v, w = d1/(d1-d3), 0.0
    elif vb <= 0 and d2 >= 0 and d6 <= 0: v, w = 0.0, d2/(d2-d6)
    elif va <= 0 and d4-d3 >= 0 and d5-d6 >= 0:
        w = (d4-d3)/((d4-d3)+(d5-d6)); v = 1-w
    else:
        s = 1/(va+vb+vc); v, w = vb*s, vc*s
    x, y, z = ax - v*ab[0] - w*ac[0], ay - v*ab[1] - w*ac[1], az - v*ab[2] - w*ac[2]
    return x*x + y*y + z*z


@njit(parallel=True, cache=True, error_model="numpy")
def _distances(tri, order, start, lo, h, reach, out):
    """Squared distance to the triangles, in slabs of x so that no two threads write one cell."""
    nx, ny, nz = out.shape
    for i in prange(nx):
        x = lo[0] + i*h
        for k in range(start[i], start[i+1]):
            t = tri[order[k]]
            a = t[0]; ab = t[1]-a; ac = t[2]-a
            y0 = min(t[0,1], t[1,1], t[2,1]) - reach; y1 = max(t[0,1], t[1,1], t[2,1]) + reach
            z0 = min(t[0,2], t[1,2], t[2,2]) - reach; z1 = max(t[0,2], t[1,2], t[2,2]) + reach
            for j in range(max(int(np.ceil((y0-lo[1])/h)), 0), min(int(np.floor((y1-lo[1])/h))+1, ny)):
                for m in range(max(int(np.ceil((z0-lo[2])/h)), 0), min(int(np.floor((z1-lo[2])/h))+1, nz)):
                    d = _near(x, lo[1]+j*h, lo[2]+m*h, a, ab, ac)
                    if d < out[i, j, m]: out[i, j, m] = d


@njit(parallel=True, cache=True, error_model="numpy")
def _signs(tri, order, start, lo, h, out):
    """Turns the field negative inside: the winding along z, counted from the crossings of every column."""
    nx, ny, nz = out.shape
    for i in prange(nx):
        x = lo[0] + i*h
        turn = np.zeros((ny, nz+1), np.int8)
        for k in range(start[i], start[i+1]):
            t = tri[order[k]]
            det = (t[1,0]-t[0,0])*(t[2,1]-t[0,1]) - (t[2,0]-t[0,0])*(t[1,1]-t[0,1])
            if det == 0: continue
            y0 = min(t[0,1], t[1,1], t[2,1]); y1 = max(t[0,1], t[1,1], t[2,1])
            for j in range(max(int(np.ceil((y0-lo[1])/h)), 0), min(int(np.floor((y1-lo[1])/h))+1, ny)):
                y = lo[1] + j*h
                u = ((x-t[0,0])*(t[2,1]-t[0,1]) - (t[2,0]-t[0,0])*(y-t[0,1]))/det
                v = ((t[1,0]-t[0,0])*(y-t[0,1]) - (x-t[0,0])*(t[1,1]-t[0,1]))/det
                if u < 0 or v < 0 or u+v > 1: continue
                z = t[0,2] + u*(t[1,2]-t[0,2]) + v*(t[2,2]-t[0,2])
                turn[j, min(max(int(np.ceil((z-lo[2])/h)), 0), nz)] += 1 if det < 0 else -1
        for j in range(ny):
            w = 0
            for m in range(nz):
                w += turn[j, m]
                if w > 0: out[i, j, m] = -out[i, j, m]


def _by_slab(tri, lo, h, nx, reach):
    a = np.clip(np.ceil((tri[:, :, 0].min(1) - reach - lo[0])/h).astype(np.int64), 0, nx)
    b = np.clip(np.floor((tri[:, :, 0].max(1) + reach - lo[0])/h).astype(np.int64) + 1, 0, nx)
    n = np.maximum(b - a, 0)
    who = np.repeat(np.arange(len(tri)), n)
    slab = np.repeat(a, n) + np.arange(n.sum()) - np.repeat(np.r_[0, np.cumsum(n)[:-1]], n)
    order = np.argsort(slab, kind='stable')
    return who[order], np.searchsorted(slab[order], np.arange(nx + 1))


def field(tri, lo, h, shape, reach, inside=None):
    """Signed distance (negative inside) within reach of the skin, +-reach beyond."""
    tri = np.asarray(tri, float)
    out = np.full(shape, reach*reach, np.float32)
    _distances(tri, *_by_slab(tri, lo, h, shape[0], reach), lo, h, reach, out)
    np.sqrt(out, out)
    if inside is None:
        _signs(tri, *_by_slab(tri, lo, h, shape[0], 0.0), lo, h, out)
    else:
        np.negative(out, out, where=inside)
    return out


def _skin(f, level, lo, h):
    """The surface f = level. No cell stands exactly on it, so no triangle comes out without an area."""
    f = np.where(np.abs(f - level) < 1e-3*h, np.float32(level + 1e-3*h), f)
    v, t, _, _ = marching_cubes(f, level)
    return v.astype(float)*h + lo, t


@njit(parallel=True, cache=True, error_model="numpy")
def _steep(f, h):
    """The slope of the distance: 1 beside a wall, the sine of half the corner on a corner's middle, 0 in the middle of a slot."""
    out = np.ones(f.shape, np.float32)
    for i in prange(1, f.shape[0]-1):
        for j in range(1, f.shape[1]-1):
            for k in range(1, f.shape[2]-1):
                x, y, z = f[i+1, j, k]-f[i-1, j, k], f[i, j+1, k]-f[i, j-1, k], f[i, j, k+1]-f[i, j, k-1]
                out[i, j, k] = np.sqrt(x*x + y*y + z*z)/(2*h)
    return out


def _offset_back(f, r, lo, h):
    """The field of the set {f < r}, moved back in by r: what a ball of radius r rolling outside cannot reach is filled."""
    if not f.min() < r < f.max():
        return f
    v, t = _skin(f, r, lo, h)
    tri = v[t]
    return field(tri, lo, h, f.shape, r + BAND*h, f < r) + np.float32(r)


SOFT = 0.9                 # cells: takes the grid's steps out of the valley floors
ACUTE = 0.62               # the distance's slope on the middle of a corner of 76 degrees: wider ones stay as they are drawn
CORE, RAMP = 2.0, 3.0      # cells round a crevice in which the filling stands whole, and those in which it runs out
AT = 5                     # cells round a given point in which its corner counts as a crevice
CHUNK = 40                 # planes of the grid worked on at a time: memory goes with it, the result does not (sunflower: 9.9 GB at 110)


@dataclass
class Form:
    """The field as a form for facets.even."""
    field: np.ndarray
    lo: np.ndarray
    step: float

    def distance(self, p):
        return _read(self.field, (np.asarray(p, float) - self.lo)/self.step)

    def normal(self, p):
        e = .5*self.step
        g = np.stack([self.distance(p + e*q) - self.distance(p - e*q) for q in np.eye(3)], 1)
        return g/np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)


@njit(parallel=True, cache=True, error_model="numpy")
def _read(f, q):
    out = np.empty(len(q))
    for n in prange(len(q)):
        i, j, k = int(q[n, 0]), int(q[n, 1]), int(q[n, 2])
        x, y, z = q[n, 0] - i, q[n, 1] - j, q[n, 2] - k
        s = 0.0
        for a in range(2):
            for b in range(2):
                for c in range(2):
                    s += (x if a else 1-x)*(y if b else 1-y)*(z if c else 1-z)*f[i+a, j+b, k+c]
        out[n] = s
    return out


def _thin(solid, r):
    """Where a ball of r cells does not fit into the metal."""
    core = distance_transform_edt(solid) > r
    return solid & (distance_transform_edt(~core) > r)


def fillings(mesh, valley, h=0.03, under=0.004, crust=0.05, least=0.012, thin=0.13, at=None):
    """The metal a ball of that diameter leaves out of the gaps, with a crust into the solid so that it joins: what is drawn keeps its
    own skin when this is added. under: how deep it lies where nothing is to fill; least: shallower fillings are left out;
    at: points whose corner is filled however open it is;
    thin: a bridge thinner than this is laid with a ball of twice the size, as far as the gap is narrower than that, for a thread of metal prints and casts worse than the gap."""
    reach = valley + BAND*h
    lo = mesh.bounds[0] - reach - 3*h + np.array([.0137, .0071, .0113])*h
    shape = tuple(np.ceil((mesh.bounds[1] + reach + 3*h - lo)/h).astype(int))
    pad = int(np.ceil(valley/h + 4*BAND)) + 4 + int(np.ceil(valley/h))
    tri, out = mesh.triangles.view(np.ndarray), np.empty(shape, np.float32)
    x0, x1 = tri[:, :, 0].min(1), tri[:, :, 0].max(1)
    for a in range(0, shape[0], CHUNK):
        b = min(a + CHUNK, shape[0])
        p, q = max(a - pad, 0), min(b + pad, shape[0])
        base = lo + [p*h, 0, 0]
        here = tri[(x1 > base[0] - reach) & (x0 < lo[0] + q*h + reach)]
        f = field(here, base, h, (q - p, *shape[1:]), reach)
        c = _offset_back(f, valley/2, base, h)
        c = gaussian_filter(c, SOFT)
        acute = (f > least) & (_steep(f, h) < ACUTE)
        seed = acute & (c < -.3*least)
        for spot in () if at is None else (np.atleast_2d(at) - base)/h:
            n = [np.arange(k) - x for k, x in zip(f.shape, spot)]
            seed |= (n[0][:, None, None]**2 + n[1][:, None]**2 + n[2]**2 < AT**2) & (f > 0) & (c < 0)
        weak = seed & _thin(np.minimum(f, c) < 0, thin/2/h + .5)
        if weak.any():
            wide = _offset_back(f, valley, base, h)
            wide = gaussian_filter(np.maximum(wide, f - np.float32(thin/2)), SOFT)        # only between walls too near each other: no window shuts
            grown = gaussian_filter(binary_dilation(weak, iterations=int(np.ceil(1.2*valley/h)) + 3).astype(np.float32), 2.0)
            c = np.minimum(c, wide + np.float32(.2)*(1 - grown))
            seed |= acute & (grown > .5) & (wide < 0)
            del wide, grown
        fade = np.clip(1 - (distance_transform_edt(~seed) - CORE)/RAMP, 0, 1).astype(np.float32) if seed.any() else np.zeros_like(f)   # away from the crevices it sinks under the drawn skin, without an end
        g = np.maximum(c + np.float32(under) + np.float32(.1)*(1 - fade), -(f + np.float32(crust)))
        near = fade > 0
        g[~near] = np.maximum(g[~near], np.float32(.3*h))
        out[a:b] = g[a - p:b - p]
        del f, c, g, near, seed, acute, fade, here
    if out.min() >= 0:
        return m3d.Manifold()
    v, t = _skin(out, 0.0, lo, h)
    return seats.trimesh_to_manifold(facets.even(trimesh.Trimesh(v, t, process=False), Form(out, lo, h), rounds=EVEN))


BOX, KEEP = 0.7, 0.45       # mm round a notch that are looked at, and that are filled


def mended(solid: m3d.Manifold, limit: float = 0.13, valley: float = 0.2, rounds: int = 4) -> tuple[m3d.Manifold, list[dict]]:
    """solid without the short notches that bench.cuts still finds narrower than limit, and those that stayed. They lie where three
    parts meet, so no floor runs along them: each is closed by a ball rolled there alone, on a finer grid, a larger one each round."""
    for turn in range(rounds + 1):
        left = [c for c in cuts.find(seats.manifold_to_trimesh(solid))[0] if c['mm'] < limit - .004]
        if not left or turn == rounds:
            break
        laid = []
        for c in left:
            p = np.array(c['at'], float)
            near = solid ^ m3d.Manifold.cube((2*BOX,)*3, True).translate(tuple(p))
            mesh = seats.manifold_to_trimesh(near)
            m = cuts._connected(mesh)
            seeds = cuts._seeds(m)
            every = seeds.P[_narrow(cuts._sections(m, seeds), limit)]                       # all arms of it, not its middle alone
            every = np.vstack([trimesh.proximity.closest_point(mesh, p[None])[0], every[np.linalg.norm(every - p, axis=1) < KEEP]])
            laid.append(fillings(mesh, valley + .04*turn, h=.02, least=.004, at=every) ^ m3d.Manifold.sphere(KEEP, 48).translate(tuple(p)))
        solid = m3d.Manifold.batch_boolean([solid, *laid], m3d.OpType.Add)
        solid = seats.trimesh_to_manifold(seats.manifold_to_trimesh(solid))
    return solid, left


# ---------------------------------------------------------------------------------------------------- open grooves

ARC = 16                   # points across a floor: at most 7 degrees each, and under 10 no edge of it is a sharp floor again
STEP = 0.035               # mm between the sections of a floor: finer than anything a printer shows
ROOT, SINK = 0.04, 0.0005  # how deep a floor reaches into the metal, and how far its edges lie under the skin
TURNS = 3                  # a floor laid may leave a short groove at its end


def floors(solid: m3d.Manifold, limit: float = 0.13, ball: float = 0.14) -> m3d.Manifold:
    """solid with a round floor in every open V groove (56 to 123 degrees) that is narrower than limit at half its depth, the figure
    bench.cuts holds against a printer. A curve that leaves both walls as they run, as round as a ball of radius `ball` where the
    walls are long enough for it, drawn in each section of the groove and carried along it. Exact, no grid."""
    for _ in range(TURNS):
        laid = _floors(cuts._connected(seats.manifold_to_trimesh(solid)), limit, ball)
        if not laid:
            break
        solid = m3d.Manifold.batch_boolean([solid, m3d.Manifold.batch_boolean(laid, m3d.OpType.Add)], m3d.OpType.Add)
    return solid


def _narrow(s: cuts.Sections, limit: float) -> np.ndarray:
    """The sections of an open V that is narrower than limit, or nearly so."""
    return np.flatnonzero(s.lips & (s.depth >= .9 * cuts.MIN_DEPTH_MM) & (s.mm < 1.15 * limit) & (s.mm <= 1.03 * cuts.V_SHAPE * s.surface)
                          & (s.open_deg > cuts.OPEN_DEG[0] - 3) & (s.open_deg < cuts.OPEN_DEG[1] + 3))


def _floors(mesh, limit: float, ball: float) -> list[m3d.Manifold]:
    seeds = cuts._seeds(mesh)
    s = cuts._sections(mesh, seeds)
    row = _narrow(s, limit)
    if not len(cuts._joined(seeds.P, seeds.length, s, np.isin(np.arange(len(s.mm)), row), cuts.castability.MIN_PATCH_AREA)):
        return []
    every = seeds.P
    seeds, s = cuts.Seeds(*(x[row] for x in seeds)), cuts.Sections(*(x[row] for x in s))
    right, up, left_wall, right_wall = cuts.walls(mesh, seeds)
    floor = cKDTree(every)
    flat = _arcs(left_wall, right_wall, s, ball)
    good = np.isfinite(flat).all((1, 2)) & (flat[:, 2:-1, 1].min(1) > -.002)
    out = []
    for chain, turned in _chains(seeds, up, good, s.surface):
        if len(chain) < 2:
            continue                                                # a chance notch: no direction to carry a floor along
        out += _swept(seeds.P[chain], flat[chain], right[chain], up[chain], seeds.axis[chain], turned, floor)
    return out


def _arcs(left, right, s, ball: float) -> np.ndarray:
    """Each section's outline (n, ARC + 3, 2) in its (right, up): a point in the metal under the floor, then from wall to wall."""
    n, row = len(left), np.arange(len(left))
    half = np.radians(s.open_deg) / 2
    far = np.minimum(ball * np.minimum(1 / np.tan(half), 1.6), .95 * np.hypot(s.surface / 2, s.depth))
    k = np.clip((far / cuts.STEP_MM).round().astype(int), 3, left.shape[1] - 1)
    ends, along, into = [], [], []
    for wall in (left, right):
        run = wall[row, k] - wall[row, k - 2]
        run = run / np.linalg.norm(run, axis=1)[:, None]
        down = np.stack([-run[:, 1], run[:, 0]], 1)
        ends.append(wall[row, k])
        along.append(run)
        into.append(down * np.where(down[:, 1:] < 0, 1, -1))
    turn = np.arccos(np.clip(-(along[0] * along[1]).sum(1), -1, 1))
    hold = (2 / 3 * np.tan(turn / 4) * np.linalg.norm(ends[1] - ends[0], axis=1) / np.maximum(np.sin(turn / 2), .05))[:, None]
    a, b = ends[0] + SINK * into[0], ends[1] + SINK * into[1]
    t = np.linspace(0, 1, ARC)[None, :, None]
    curve = (a[:, None] * (1 - t) ** 3 + 3 * (a - along[0] * hold)[:, None] * t * (1 - t) ** 2
             + 3 * (b - along[1] * hold)[:, None] * t ** 2 * (1 - t) + b[:, None] * t ** 3)
    under = np.tile([[[0., -ROOT]]], (n, 1, 1))
    return np.concatenate([under, (a + ROOT * into[0])[:, None], curve, (b + ROOT * into[1])[:, None]], 1)


def _chains(seeds, up, good, wide) -> list[tuple[np.ndarray, np.ndarray]]:
    """The sections one after another along each groove, and which of them look the other way."""
    P, axis = seeds.P, seeds.axis
    tree, link = cKDTree(P), {}
    for i in np.flatnonzero(good):
        near = np.array([j for j in tree.query_ball_point(P[i], .25) if j != i and good[j] and up[i] @ up[j] > .85
                         and abs(axis[i] @ axis[j]) > .85 and abs(wide[i] - wide[j]) < .45 * max(wide[i], wide[j])], int)
        gap = P[near] - P[i]
        size, ahead = np.linalg.norm(gap, axis=1), gap @ axis[i]
        for way in (1, -1):
            on = np.flatnonzero(way * ahead > .85 * size)
            link[i, way] = near[on[size[on].argmin()]] if len(on) else -1
    out, done = [], set()

    def follow(i, way):
        found = []
        while True:
            j = link[i, way]
            if j < 0 or j in done:
                return found
            same = 1 if axis[i] @ axis[j] > 0 else -1
            back = link[j, -way * same]
            if back != i:
                return found
            done.add(j)
            way *= same
            found.append((j, way))
            i = j
    for i in np.flatnonzero(good):
        if i in done:
            continue
        done.add(i)
        ahead = follow(i, 1)
        behind = [(j, -way) for j, way in follow(i, -1)]
        chain = behind[::-1] + [(i, 1)] + ahead
        out.append((np.array([j for j, _ in chain]), np.array([way for _, way in chain]) < 0))
    return out


def _swept(P, flat, right, up, axis, turned, floor) -> list[m3d.Manifold]:
    axis = np.where(turned[:, None], -axis, axis)
    flat = np.where(turned[:, None, None], np.concatenate([flat[:, :1], flat[:, :0:-1]], 1) * [-1, 1], flat)
    right = np.where(turned[:, None], -right, right)
    for _ in range(2):                                             # neighbouring sections alike: a seed's own place is chance
        flat = np.concatenate([flat[:1], (flat[:-2] + 2 * flat[1:-1] + flat[2:]) / 4, flat[-1:]]) if len(flat) > 2 else flat
    R = P[:, None] + flat[..., :1] * right[:, None] + flat[..., 1:] * up[:, None]
    ends = []
    for k, way in ((0, -1), (-1, 1)):
        gap = floor.data[floor.query_ball_point(P[k], .17)] - P[k]
        ahead = way * gap @ axis[k]
        on = (ahead > .06) & (np.linalg.norm(gap - np.outer(way * ahead, axis[k]), axis=1) < .05)
        # where the groove goes on, the floor sinks into it; at a free edge it stops, or it would stand out of the metal
        ends.append(P[k] + .35 * (R[k] - P[k]) - .03 * up[k] + way * .07 * axis[k] if on.any() else None)
    R = np.concatenate([e[None] if e is not None else R[:0] for e in ends[:1]] + [R] + [e[None] if e is not None else R[:0] for e in ends[1:]])
    at = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(R.mean(1), axis=0), axis=1), 1e-4))]
    R = PchipInterpolator(at, R)(np.linspace(0, at[-1], max(int(np.ceil(at[-1] / STEP)), 3) + 1))
    n, m = R.shape[:2]
    i = (np.arange(n - 1)[:, None] * m + np.arange(m)).ravel()
    j = (np.arange(n - 1)[:, None] * m + (np.arange(m) + 1) % m).ravel()
    c = np.arange(1, m - 1)
    F = np.concatenate([np.stack([i, j, j + m], 1), np.stack([i, j + m, i + m], 1), np.stack([0 * c, c + 1, c], 1),
                        (n - 1) * m + np.stack([0 * c, c, c + 1], 1)])
    V = R.reshape(-1, 3)
    a, b, d = (V[F[:, k]] for k in range(3))
    if np.einsum('ij,ij->i', a, np.cross(b, d)).sum() < 0:
        F = F[:, ::-1]
    body = m3d.Manifold(m3d.Mesh(V.astype(np.float32), F.astype(np.uint32)))
    return [body] if body.status() == m3d.Error.NoError else []
