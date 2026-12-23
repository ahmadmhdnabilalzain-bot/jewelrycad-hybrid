"""Step 2 of the general body (engine/cad/freeform.py): any triangle soup → one closed volume with no thin section.

`solidify(mesh, min_wall_mm, bodies, plane, pitch)` works on a voxel signed-distance field, because a raw 3D sketch
has open edges, crossing shells, loose specks and sheets thinner than a voxel:

1. **Solid** (`_solid_field`): six axis rays per voxel vote on the winding number, so a shell with an opening still has
   an inside; exact triangle distances next to the surface. Cavities with no way out are filled: they cannot be cast.
2. **Specks** (`_drop_specks`): loose bits that fit in the sphere of castability's debris volume go.
3. **Thin places** (`thin_places`): surface samples whose opposite wall is nearer than the floor, or that belong to a
   sheet with no inside at all. A ball of the target radius at the middle of each such section thickens it; nothing is
   taken away, and the thickened places are smoothed. Relief on a body that has the full wall under it (scrolls,
   scales, milgrain: `_is_relief`) is not a wall and holds RELIEF_MM, the finest feature that casts, instead.
   Convex corners wider than 60 degrees are not thin.
4. **Mirror** (`_mirror_average`): the thickened field is averaged with its mirror image; a feature the average would
   erase is put back on both sides.
5. **Mesh, join, measure** (`solidify`): marching cubes; parts beyond `bodies` are joined by round struts at their
   closest points; the *finished mesh* is measured again with the same rule, and repaired, until it passes. More than
   castability.MIN_PATCH_AREA still thin after MAX_ROUNDS raises FreeformError; less is reported (`thin_left_mm2`).

Units mm. numba comes with cadquery (as in engine/surface_fit.py).
"""
from __future__ import annotations

import gc
import math
import time

import numba as nb
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

import castability
import repair
import symmetry
from cad.freeform_types import FreeformError
from surface_fit import grid

MAX_VOXELS = 60_000_000   # as cad/sculpt.py and symmetry.py: one float32 field is 240 MB
PITCH_PER_WALL = 0.5      # a pitch above this share of the wall cannot hold the wall at all
SAMPLE_PER_PITCH = 0.6    # surface sample spacing / pitch
NORMAL_PITCHES = 2.0      # the sketch's normals are averaged over this many pitches before thin places are read
NORMAL_SAME = 0.3         # ... with the neighbours this much on their side (cosine): never across a section
OPPOSITE = -0.5           # normals more than 120 degrees apart face each other across a section
SURFACE_REACH = 0.5       # castability.local_thickness: a ball speaks for the surface within half its radius
RELIEF_MM = castability.THRESHOLDS['wire']['warn']   # 0.25, CONVENTIONS §4: designers ship and cast this
RELIEF_HEIGHT = 1.0       # relief stands at most this many walls high on its body; anything taller is a wall or a wire
SMOOTH_PITCHES = 1.5      # blur of the thickened places: melts the ball marks (`_ball_radius` makes up for it)
SPECK_MM = (6 * castability.THRESHOLDS['island_volume_mm3'] / math.pi) ** (1 / 3)   # Ø of the debris sphere, 0.83
MAX_ROUNDS = 8
INSIDE_VOTES = 5          # of 6 rays: an open box (one ray escapes) is solid, an open tube (two escape) is a sheet
SLABS = 32                # the grid is worked on in this many slabs, shared between the cores
PART = "body"


# ---------------------------------------------------------------------------------------------------------------
# compiled kernels

@nb.njit(cache=True)
def _count_crossings(tri, lo, p, shape, axis, count):
    """Signed surface crossings of the grid lines along `axis`, booked on the first voxel past each crossing."""
    u, v = (axis + 1) % 3, (axis + 2) % 3
    for t in range(len(tri)):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        det = (b[u] - a[u]) * (c[v] - a[v]) - (c[u] - a[u]) * (b[v] - a[v])
        if abs(det) < 1e-18:
            continue
        iu0 = math.ceil((min(a[u], b[u], c[u]) - lo[u]) / p)
        iu1 = math.floor((max(a[u], b[u], c[u]) - lo[u]) / p)
        iv0 = math.ceil((min(a[v], b[v], c[v]) - lo[v]) / p)
        iv1 = math.floor((max(a[v], b[v], c[v]) - lo[v]) / p)
        for iu in range(iu0, iu1 + 1):
            x = lo[u] + iu * p - a[u]
            for iv in range(iv0, iv1 + 1):
                y = lo[v] + iv * p - a[v]
                w1 = (x * (c[v] - a[v]) - (c[u] - a[u]) * y) / det
                w2 = ((b[u] - a[u]) * y - x * (b[v] - a[v])) / det
                if w1 < 0 or w2 < 0 or w1 + w2 > 1:
                    continue
                h = a[axis] + w1 * (b[axis] - a[axis]) + w2 * (c[axis] - a[axis])
                k = min(max(math.ceil((h - lo[axis]) / p), 0), shape[axis] - 1)
                at = (k, iu, iv) if axis == 0 else ((iv, k, iu) if axis == 1 else (iu, iv, k))
                count[at] += 1 if det > 0 else -1


@nb.njit(cache=True, parallel=True)
def _add_votes(count, votes):
    """Each grid line along axis 0 of `count` votes twice per voxel: from its start and from its end."""
    nx, ny, nz = count.shape
    for j in nb.prange(ny):
        total = np.zeros(nz, np.int32)
        run = np.zeros(nz, np.int32)
        for i in range(nx):
            for k in range(nz):
                total[k] += count[i, j, k]
        for i in range(nx):
            for k in range(nz):
                run[k] += count[i, j, k]
                votes[i, j, k] += (run[k] != 0) + (run[k] != total[k])


@nb.njit(cache=True)
def _dist2_triangle(p, a, b, c):
    """Squared distance from a point to a triangle (Ericson, Real-Time Collision Detection 5.1.5)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = ab @ ap, ac @ ap
    if d1 <= 0 and d2 <= 0:
        return ap @ ap
    bp = p - b
    d3, d4 = ab @ bp, ac @ bp
    if d3 >= 0 and d4 <= d3:
        return bp @ bp
    cp = p - c
    d5, d6 = ab @ cp, ac @ cp
    if d6 >= 0 and d5 <= d6:
        return cp @ cp
    vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        q = ap - ab * (d1 / (d1 - d3))
    elif vb <= 0 and d2 >= 0 and d6 <= 0:
        q = ap - ac * (d2 / (d2 - d6))
    elif va <= 0 and d4 >= d3 and d5 >= d6:
        q = bp - (c - b) * ((d4 - d3) / ((d4 - d3) + (d5 - d6)))
    else:
        s = va + vb + vc
        if s <= 0:
            return min(ap @ ap, bp @ bp, cp @ cp)
        q = ap - ab * (vb / s) - ac * (vc / s)
    return q @ q


@nb.njit(cache=True, parallel=True)
def _near_distance(tri, normals, lo, p, shape, reach):
    """Exact distance to the nearest triangle on every voxel within `reach` of the surface, inf elsewhere."""
    out = np.full(shape, np.float32(np.inf), np.float32)
    for s in nb.prange(SLABS):
        first, last = shape[0] * s // SLABS, shape[0] * (s + 1) // SLABS - 1
        x = np.empty(3)
        i0, i1 = np.empty(3, np.int64), np.empty(3, np.int64)
        for t in range(len(tri)):
            a, n = tri[t, 0], normals[t]
            for d in range(3):
                i0[d] = max(math.ceil((min(tri[t, 0, d], tri[t, 1, d], tri[t, 2, d]) - reach - lo[d]) / p), 0)
                i1[d] = min(math.floor((max(tri[t, 0, d], tri[t, 1, d], tri[t, 2, d]) + reach - lo[d]) / p),
                            shape[d] - 1)
            for i in range(max(i0[0], first), min(i1[0], last) + 1):
                x[0] = lo[0] + i * p
                for j in range(i0[1], i1[1] + 1):
                    x[1] = lo[1] + j * p
                    for k in range(i0[2], i1[2] + 1):
                        x[2] = lo[2] + k * p
                        if abs((x[0] - a[0]) * n[0] + (x[1] - a[1]) * n[1] + (x[2] - a[2]) * n[2]) > reach:
                            continue
                        d2 = _dist2_triangle(x, tri[t, 0], tri[t, 1], tri[t, 2])
                        if d2 <= reach * reach:
                            out[i, j, k] = min(out[i, j, k], math.sqrt(d2))
    return out


@nb.njit(cache=True)
def _edt_line(f, out, v, z):
    """Lower envelope of parabolas on one line (Felzenszwalb & Huttenlocher 2012)."""
    n, k = len(f), -1
    for q in range(n):
        if f[q] == np.inf:
            continue
        s = -np.inf
        while k >= 0:
            s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2.0 * (q - v[k]))
            if s > z[k]:
                break
            k -= 1
        k += 1
        v[k], z[k] = q, (s if k else -np.inf)
    if k < 0:
        out[:] = np.inf
        return
    last, k = k, 0
    for q in range(n):
        while k < last and z[k + 1] < q:
            k += 1
        out[q] = (q - v[k]) ** 2 + f[v[k]]


@nb.njit(cache=True, parallel=True)
def _edt(target):
    """Distance (voxels) from every voxel to the nearest True one: scipy's transform at a tenth of its memory."""
    nx, ny, nz = target.shape
    g = np.empty(target.shape, np.float32)
    for i in nb.prange(nx):
        n = max(ny, nz)
        f, o, v, z = np.empty(n), np.empty(n), np.empty(n, np.int64), np.empty(n)
        for j in range(ny):
            for k in range(nz):
                f[k] = 0.0 if target[i, j, k] else np.inf
            _edt_line(f[:nz], o[:nz], v, z)
            for k in range(nz):
                g[i, j, k] = o[k]
        for k in range(nz):
            for j in range(ny):
                f[j] = g[i, j, k]
            _edt_line(f[:ny], o[:ny], v, z)
            for j in range(ny):
                g[i, j, k] = o[j]
    for j in nb.prange(ny):
        f, o, v, z = np.empty(nx), np.empty(nx), np.empty(nx, np.int64), np.empty(nx)
        for k in range(nz):
            for i in range(nx):
                f[i] = g[i, j, k]
            _edt_line(f, o, v, z)
            for i in range(nx):
                g[i, j, k] = math.sqrt(o[i])
    return g


@nb.njit(cache=True, parallel=True)
def _add_balls(field, lo, p, centres, radii):
    """field = min(field, distance to each ball), within two voxels outside the ball."""
    shape = field.shape
    for s in nb.prange(SLABS):
        first, last = shape[0] * s // SLABS, shape[0] * (s + 1) // SLABS - 1
        for b in range(len(centres)):
            c, r = centres[b], radii[b]
            reach = r + 2 * p
            i0 = max(math.ceil((c[0] - reach - lo[0]) / p), first)
            i1 = min(math.floor((c[0] + reach - lo[0]) / p), last)
            j0 = max(math.ceil((c[1] - reach - lo[1]) / p), 0)
            j1 = min(math.floor((c[1] + reach - lo[1]) / p), shape[1] - 1)
            k0 = max(math.ceil((c[2] - reach - lo[2]) / p), 0)
            k1 = min(math.floor((c[2] + reach - lo[2]) / p), shape[2] - 1)
            for i in range(i0, i1 + 1):
                dx = (lo[0] + i * p - c[0]) ** 2
                for j in range(j0, j1 + 1):
                    dxy = dx + (lo[1] + j * p - c[1]) ** 2
                    for k in range(k0, k1 + 1):
                        d2 = dxy + (lo[2] + k * p - c[2]) ** 2
                        if d2 < reach * reach:
                            field[i, j, k] = min(field[i, j, k], math.sqrt(d2) - r)


@nb.njit(cache=True, parallel=True)
def _half_thickness(ask, P, N, r_max, lo, dims, order, starts):
    """For the samples `ask`: the radius of the smallest ball tangent at the sample from inside that touches a wall
    facing it (OPPOSITE); inf when that radius is not under r_max. Only facing walls count, so surface noise and
    corners do not read as thin. The samples are bucketed in cells of 2 r_max (surface_fit.grid)."""
    out = np.full(len(ask), np.inf)
    for m in nb.prange(len(ask)):
        i = ask[m]
        c0 = int((P[i, 0] - lo[0]) / (2 * r_max))
        c1 = int((P[i, 1] - lo[1]) / (2 * r_max))
        c2 = int((P[i, 2] - lo[2]) / (2 * r_max))
        best = r_max
        for x in range(max(c0 - 1, 0), min(c0 + 2, dims[0])):
            for y in range(max(c1 - 1, 0), min(c1 + 2, dims[1])):
                for z in range(max(c2 - 1, 0), min(c2 + 2, dims[2])):
                    cell = (x * dims[1] + y) * dims[2] + z
                    for h in range(starts[cell], starts[cell + 1]):
                        j = order[h]
                        if N[i, 0] * N[j, 0] + N[i, 1] * N[j, 1] + N[i, 2] * N[j, 2] > OPPOSITE:
                            continue
                        wx, wy, wz = P[i, 0] - P[j, 0], P[i, 1] - P[j, 1], P[i, 2] - P[j, 2]
                        behind = N[i, 0] * wx + N[i, 1] * wy + N[i, 2] * wz
                        facing = N[j, 0] * wx + N[j, 1] * wy + N[j, 2] * wz
                        if behind <= 0 or facing >= 0:
                            continue
                        r = (wx * wx + wy * wy + wz * wz) / (2 * behind)
                        if r < best:
                            best = r
                            out[m] = r
    return out


# ---------------------------------------------------------------------------------------------------------------
# the field

class Grid:
    """Voxel positions of one job: x is symmetric about 0, so flipping axis 0 mirrors the piece."""

    def __init__(self, bounds: np.ndarray, pitch: float, margin: float):
        half = np.abs(bounds[:, 0]).max() + margin
        size = np.array([2 * half, *(np.ptp(bounds, axis=0)[1:] + 2 * margin)])
        self.pitch = max(pitch, float((size.prod() / MAX_VOXELS) ** (1 / 3)))
        n = np.ceil(size / self.pitch).astype(int) + 1
        self.shape = tuple(int(v) for v in n)
        jitter = self.pitch * np.array([0.0, 0.000123457, 0.000234568])   # grid lines off the mesh edges
        self.lo = np.array([-(n[0] - 1) / 2 * self.pitch, *(bounds[0, 1:] - margin)]) + jitter

    def index(self, pts: np.ndarray) -> tuple:
        """The nearest voxel of each point."""
        ijk = np.rint((pts - self.lo) / self.pitch).astype(np.int64)
        return tuple(np.clip(ijk, 0, np.array(self.shape) - 1).T)

    def points(self, where: np.ndarray) -> np.ndarray:
        return self.lo + np.argwhere(where) * self.pitch


def _inside(tri: np.ndarray, g: Grid) -> np.ndarray:
    votes = np.zeros(g.shape, np.uint8)
    for axis in range(3):
        count = np.zeros(g.shape, np.int8)
        _count_crossings(tri, g.lo, g.pitch, g.shape, axis, count)
        # the kernel walks axis 0; the other axes go through a swapped copy
        lines = np.zeros(count.swapaxes(0, axis).shape, np.uint8)
        _add_votes(np.ascontiguousarray(count.swapaxes(0, axis)), lines)
        votes += lines.swapaxes(0, axis)
    return votes >= INSIDE_VOTES


def _fill_voids(inside: np.ndarray) -> int:
    """Fill every cavity the outside cannot reach. Returns the number of voxels filled."""
    label, n = ndimage.label(~inside)
    if n <= 1:
        return 0
    void = (label != label[0, 0, 0]) & (label > 0)   # the margin makes voxel (0, 0, 0) outside
    inside |= void
    return int(void.sum())


def _signed(inside: np.ndarray, near: np.ndarray, pitch: float) -> np.ndarray:
    """Signed distance, mm, negative in metal: `near` where it holds an exact value at the boundary of `inside`, the
    voxel distance elsewhere (also across an opening of the sketch, where there is no surface to measure to)."""
    field = (_edt(inside) - _edt(~inside)) * np.float32(pitch)      # one of the two is 0 everywhere
    field -= np.sign(field) * np.float32(0.5 * pitch)
    exact = (np.abs(field) < 2 * pitch) & (near < 1.5 * pitch)
    field[exact] = np.where(inside[exact], -near[exact], near[exact])
    return field


def _volume(field: np.ndarray, pitch: float) -> float:
    return float(np.clip(0.5 - field / pitch, 0, 1).sum(dtype=np.float64)) * pitch ** 3


def _ball_radius(r_min: float, pitch: float) -> float:
    """The ball that leaves a wire half a voxel over r_min after `_thicken` smoothed it: a blur of width s moves a
    surface of curvature 1 / r inwards by s^2 / 2r."""
    return r_min + 0.5 * pitch + (SMOOTH_PITCHES * pitch) ** 2 / (2 * r_min)


def _thicken(field: np.ndarray, g: Grid, centres: np.ndarray, radii: np.ndarray, mirrored: bool = False) -> None:
    """Unite the balls with the field in place, on both sides of x = 0 if `mirrored`, and smooth where they changed
    it."""
    if not len(centres):
        return
    if mirrored:
        centres, radii = np.r_[centres, centres * [-1, 1, 1]], np.r_[radii, radii]
    # one ball per voxel and radius: a union this dense is flat to a few microns
    first = castability._unique_rows_first(np.floor(np.c_[centres, radii * 1000] / g.pitch).astype(np.int64))
    before = field.copy()
    _add_balls(field, g.lo, g.pitch, centres[first], radii[first])
    sigma = SMOOTH_PITCHES
    share = ndimage.gaussian_filter((field < before).astype(np.float32), sigma, truncate=2)
    near = share > 0.01
    # smooth the clipped field: only the values next to the surface matter, and they are true distances there
    limit = np.float32(4 * g.pitch)
    smooth = ndimage.gaussian_filter(np.clip(field, -limit, limit), sigma, truncate=2)
    w = np.minimum(1, 2 * share[near])
    field[near] += w * (smooth[near] - np.clip(field[near], -limit, limit))


def _mirror_average(field: np.ndarray, g: Grid, r_min: float) -> np.ndarray:
    """The average of the field and its mirror image. Where the average leaves no metal in the core of a feature (a
    wire or motif whose partner is missing or far off), the feature is put back, on both sides."""
    field = _signed(field < 0, np.abs(field), g.pitch)
    average = 0.5 * (field + field[::-1])
    lost = (field <= g.pitch - r_min) & (average > 0)     # the grid reads a core up to one voxel too shallow
    if lost.any():
        c = g.points(lost)
        r = -field[lost].astype(float)
        _add_balls(average, g.lo, g.pitch, np.r_[c, c * [-1, 1, 1]], np.r_[r, r])
    return average


# ---------------------------------------------------------------------------------------------------------------
# thin places

def _sample(mesh: trimesh.Trimesh, spacing: float) -> tuple[np.ndarray, np.ndarray]:
    pts, normals, _ = castability._sample_mesh(mesh, np.full(len(mesh.faces), spacing), np.random.default_rng(0))
    return pts, np.array(normals)


def _label_extreme(values: np.ndarray, labels: np.ndarray, n: int, pick: np.ufunc, start) -> np.ndarray:
    """`pick` (np.maximum or np.minimum) of `values` over each label 1..n: scipy.ndimage's answer without sorting the
    whole grid, which took 20 s of the walls step."""
    out = np.full(n + 1, start, values.dtype)
    on = labels > 0
    pick.at(out, labels[on], values[on])
    return out[1:]


def _is_relief(pts: np.ndarray, inside: np.ndarray, core: np.ndarray, g: Grid, r_min: float) -> np.ndarray:
    """Which surface points are low relief: on metal that stands out of the full-wall body, no part of it higher than
    RELIEF_HEIGHT walls, on one body only (what joins two bodies is a neck, not relief). `core`: the voxels at least
    r_min deep. A core shorter than the relief may be high is a bead of the relief, not a body."""
    any_touch = np.ones((3, 3, 3))
    height_max = RELIEF_HEIGHT * 2 * r_min
    label, n = ndimage.label(core, any_touch)
    if not n:
        return np.zeros(len(pts), bool)
    long = [max(s.stop - s.start for s in box) * g.pitch > height_max for box in ndimage.find_objects(label)]
    reach = _edt(np.r_[False, long][label]) * np.float32(g.pitch)
    body = inside & (reach <= (1 + SURFACE_REACH) * r_min + 0.5 * g.pitch)
    rest, n = ndimage.label(inside & ~body, any_touch)
    height = _label_extreme(reach, rest, n, np.maximum, -np.inf) - r_min
    label, _ = ndimage.label(body, any_touch)
    # the bodies a piece touches: when the largest and the smallest label next to it agree, it is one
    high = _label_extreme(ndimage.maximum_filter(label, 3), rest, n, np.maximum, 0)
    label[label == 0] = np.iinfo(label.dtype).max
    low = _label_extreme(ndimage.minimum_filter(label, 3), rest, n, np.minimum, np.iinfo(label.dtype).max)
    standing = np.r_[False, (height > height_max) | (high != low)][rest]
    at = g.index(pts)                             # two voxels: how far a sample may be from the metal it belongs to
    return (_edt(standing)[at] > 2) & (_edt(inside)[at] <= 2) & (reach[at] - r_min <= height_max)


def thin_places(P: np.ndarray, N: np.ndarray, inside: np.ndarray, g: Grid, r_min: float, r_relief: float,
                sheet: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The sections thinner than 2 r_min (2 r_relief on relief), one per surface sample on them: middle points, half
    thicknesses, and which are relief. `sheet` marks samples of surfaces with no resolved inside."""
    p = g.pitch
    depth = _edt(~inside) * np.float32(p) - np.float32(0.5 * p)
    edge = np.abs(depth - r_min) < p              # voxel depth is good to half a voxel: measure these exactly
    if edge.any():
        depth[edge] = cKDTree(P).query(g.points(edge), workers=-1)[0]
    core = depth >= r_min
    del depth, edge
    ask = np.flatnonzero(_edt(core)[g.index(P)] * p > (1 + SURFACE_REACH) * r_min + 0.5 * p)
    if not len(ask):
        return np.empty((0, 3)), np.empty(0), np.empty(0, bool)
    r = _half_thickness(ask, P, N, r_min, *grid(P, 2 * r_min))
    if sheet is not None:                         # a sheet whose other side is not next to it is its own middle
        r[sheet[ask] & ~(r < 1.5 * p)] = 0.0
    thin = np.isfinite(r)
    ask, r = ask[thin], r[thin]
    relief = _is_relief(P[ask], inside, core, g, r_min) if len(ask) else np.empty(0, bool)
    thin = r < np.where(relief, r_relief, r_min)
    ask, r = ask[thin], r[thin]
    return P[ask] - N[ask] * r[:, None], r, relief[thin]


def _face_out(P: np.ndarray, N: np.ndarray, inside: np.ndarray, g: Grid):
    """Turn the sample normals out of the metal. Returns (keep, sheet): samples with metal on both sides are internal
    junk or line a crack the grid does not resolve (not kept: the finished mesh is measured anyway); samples with no
    metal within two voxels lie on a sheet thinner than the grid resolves."""
    steps = g.pitch * np.array([0.5, 1.0, 1.5])
    behind = np.stack([inside[g.index(P - N * s)] for s in steps])
    ahead = np.stack([inside[g.index(P + N * s)] for s in steps])
    N[ahead.any(0) & ~behind.any(0)] *= -1
    return ~(behind.any(0) & ahead.any(0)), _edt(inside)[g.index(P)] > 2


def _averaged_normals(P: np.ndarray, N: np.ndarray, radius: float) -> np.ndarray:
    """Each sample's normal averaged with its side of the surface around it. A voxel sketch's facets point along the
    stairs: at a corner of 70 degrees some pair of them faces each other, and the corner reads as a thin section and
    grows a bead (rg112: 716 of them along the edges of the bore)."""
    tree = cKDTree(P)
    _, near = tree.query(P, k=48, distance_upper_bound=radius, workers=-1)
    used = near < len(P)
    near = np.where(used, near, 0)
    out = np.empty_like(N)
    for i in range(0, len(P), 100_000):
        around = N[near[i:i + 100_000]]
        same = used[i:i + 100_000] & (np.einsum("nkj,nj->nk", around, N[i:i + 100_000]) > NORMAL_SAME)
        total = np.einsum("nkj,nk->nj", around, same.astype(float)) + 1e-9 * N[i:i + 100_000]
        out[i:i + 100_000] = total / np.linalg.norm(total, axis=1, keepdims=True)
    return out


# ---------------------------------------------------------------------------------------------------------------
# parts

def _drop_specks(inside: np.ndarray, near: np.ndarray, g: Grid):
    """Remove the loose bits smaller than SPECK_MM from the field. Returns (specks mask or None, specks, parts)."""
    label, n = ndimage.label(inside | (near < 0.9 * g.pitch), np.ones((3, 3, 3)))
    if n == 0:
        raise FreeformError("walls", PART, "the sketch has no surface (0 metal voxels)")
    size = np.array([max(s.stop - s.start for s in box) for box in ndimage.find_objects(label)]) * g.pitch
    speck = size - 2 * g.pitch < SPECK_MM         # the label reaches one voxel past the surface on each side
    if speck.all():
        raise FreeformError("walls", PART, f"every part is a speck: the largest of {n} is {size.max():.2f} mm, "
                                           f"debris is under {SPECK_MM:.2f} mm")
    if not speck.any():
        return None, 0, n
    mask = np.r_[False, speck][label]
    inside[mask] = False
    near[mask] = np.inf
    return mask, int(speck.sum()), int(n - speck.sum())


def _mesh(field: np.ndarray, g: Grid) -> tuple[list[trimesh.Trimesh], int]:
    """The solid parts of the zero level, each one closed manifold body, largest first, and the slivers dropped."""
    f = np.where(np.abs(field) < 1e-4 * g.pitch, np.float32(1e-4 * g.pitch), field)
    v, tri, _, _ = marching_cubes(f, 0.0, spacing=(g.pitch,) * 3)
    man = repair.to_manifold(trimesh.Trimesh(v + g.lo, tri, process=False))
    if not repair._ok(man):
        raise FreeformError("walls", PART, f"marching cubes at {g.pitch:.3f} mm gave no closed manifold "
                                           f"({len(tri)} faces, {man.status().name})")
    parts = sorted(man.decompose(), key=lambda m: -m.volume())
    solid = [m for m in parts if m.volume() >= castability.THRESHOLDS['island_volume_mm3']]
    if not solid:
        raise FreeformError("walls", PART, f"no part reaches {castability.THRESHOLDS['island_volume_mm3']} mm3")
    return [repair.from_manifold(m) for m in solid], sum(m.volume() > 0 for m in parts) - len(solid)


def _closest_pairs(clouds: list[np.ndarray], bodies: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """The shortest links that leave `bodies` groups of parts (Kruskal): the closest points of each linked pair."""
    trees = [cKDTree(c) for c in clouds]
    links = []
    for i in range(len(clouds)):
        for j in range(i + 1, len(clouds)):
            few, many = (i, j) if len(clouds[i]) < len(clouds[j]) else (j, i)
            d, _ = trees[many].query(clouds[few][:: len(clouds[few]) // 5000 + 1], workers=-1)
            links.append((float(d.min()), few, many))
    group = list(range(len(clouds)))
    out = []
    for _, a, b in sorted(links):
        if len(set(group)) <= bodies:
            break
        if group[a] == group[b]:
            continue
        group = [group[a] if v == group[b] else v for v in group]
        d, k = trees[b].query(clouds[a], workers=-1)
        out.append((clouds[a][d.argmin()], clouds[b][k[d.argmin()]]))
    return out


def _strut(a: np.ndarray, b: np.ndarray, radius: float, step: float) -> np.ndarray:
    """Ball centres of a round strut from a to b, rooted one radius deep in the metal at both ends."""
    length = float(np.linalg.norm(b - a))
    axis = (b - a) / max(length, 1e-9)
    t = np.linspace(-radius, length + radius, int((length + 2 * radius) / step) + 2)
    return a + t[:, None] * axis


# ---------------------------------------------------------------------------------------------------------------

def _load(mesh: trimesh.Trimesh, frame: np.ndarray) -> trimesh.Trimesh:
    """The usable triangles in the working frame: finite, with an area."""
    v = trimesh.transform_points(np.asarray(mesh.vertices, float), frame)
    f = np.asarray(mesh.faces)
    f = f[np.isfinite(v).all(1)[f].all(1)]
    m = trimesh.Trimesh(v, f, process=False)
    m.update_faces(m.area_faces > 1e-12)
    m.remove_unreferenced_vertices()
    if not len(m.faces):
        raise FreeformError("walls", PART, f"none of the {len(mesh.faces)} triangles has an area")
    return m


def _in_spheres(points: np.ndarray, spheres: list) -> np.ndarray:
    return np.any([np.linalg.norm(points - c, axis=1) <= r for c, r in spheres], axis=0)


def solidify(mesh: trimesh.Trimesh, min_wall_mm: float, bodies: int = 1, plane=None,
             pitch: float = 0.06, hold=()) -> tuple[trimesh.Trimesh, dict]:
    """Any mesh in mm → `bodies` closed manifold bodies with no section under `min_wall_mm`, and what was done.
    `plane`: a symmetry.Plane to mirror-average across.
    `hold`: ((x, y, z), radius) spheres, mm, round a named element (a hole, a wire, a claw) that stays as the sketch has
    it: nothing is thickened or closed inside, however thin its neighbour. The finished piece is judged as ever."""
    t0 = time.time()
    frame = np.eye(4) if plane is None else symmetry._frame(plane)
    m = _load(mesh, frame)
    r_min = 0.5 * min_wall_mm
    g = Grid(np.asarray(m.bounds), pitch, margin=min_wall_mm + 4 * pitch)
    if g.pitch > PITCH_PER_WALL * min_wall_mm:
        raise FreeformError("walls", PART, f"a piece of {m.extents.max():.0f} mm needs a {g.pitch:.2f} mm grid "
                                           f"({MAX_VOXELS} voxels), too coarse for a {min_wall_mm} mm wall")
    # built half a voxel over the floor and repaired from a quarter over it, so that a repair does not sit on the
    # limit it is judged by; the same three radii for relief
    r_repair, radius = r_min + 0.25 * g.pitch, _ball_radius(r_min, g.pitch)
    relief_min = min(0.5 * RELIEF_MM, r_min)
    relief_repair, relief_radius = relief_min + 0.25 * g.pitch, _ball_radius(relief_min, g.pitch)
    spacing = SAMPLE_PER_PITCH * g.pitch

    tri = np.ascontiguousarray(m.triangles, dtype=float)
    inside = _inside(tri, g)
    near = _near_distance(tri, np.array(m.face_normals), g.lo, g.pitch, g.shape, 1.5 * g.pitch)
    P, N = _sample(m, spacing)
    del tri, m
    voids = _fill_voids(inside)
    specks, n_specks, parts_in = _drop_specks(inside, near, g)
    keep, sheet = _face_out(P, N, inside, g)
    if specks is not None:
        keep &= ~specks[g.index(P)]
    P, N, sheet = P[keep], N[keep], sheet[keep]
    N = _averaged_normals(P, N, NORMAL_PITCHES * g.pitch)
    field = _signed(inside, near, g.pitch)
    spheres = [(trimesh.transform_points([c], frame)[0], float(r)) for c, r in hold]
    held, as_drawn = None, None
    if spheres:
        ball = np.full(g.shape, np.inf, np.float32)
        _add_balls(ball, g.lo, g.pitch, np.array([c for c, _ in spheres]), np.array([r for _, r in spheres]))
        held = ball < 0
        as_drawn = field[held]
        free = ~_in_spheres(P, spheres)
        P, N, sheet = P[free], N[free], sheet[free]
    del near, specks
    volume_in = _volume(field, g.pitch)

    centres, half, relief = thin_places(P, N, inside, g, r_repair, relief_repair, sheet)
    thickened_at = None
    if len(centres):                              # the middle of the 2 mm cube that holds most thin places
        cube = np.floor(centres / 2.0).astype(np.int64)
        _, which, count = np.unique(cube, axis=0, return_inverse=True, return_counts=True)
        worst = centres[which.ravel() == count.argmax()].mean(0)
        thickened_at = trimesh.transform_points(worst[None], np.linalg.inv(frame))[0].round(2).tolist()
    thin_fraction = (half < np.where(relief, relief_min, r_min)).sum() / max(len(P), 1)
    _thicken(field, g, centres, np.where(relief, relief_radius, radius))
    if plane is not None:
        field = _mirror_average(field, g, r_min)
    if held is not None:
        field[held] = as_drawn

    bridges: list[dict] = []
    for _ in range(MAX_ROUNDS):
        gc.collect()                              # trimesh caches hold cycles: 0.3 GB a round otherwise
        inside = field < 0
        filled = _fill_voids(inside)
        if filled:
            field[inside & (field >= 0)] = -0.5 * g.pitch
            voids += filled
        parts, slivers = _mesh(field, g)
        if len(parts) < bodies:
            raise FreeformError("walls", PART, f"{len(parts)} separate bodies, {bodies} asked for "
                                               f"(the sketch has {parts_in} loose parts)")
        links = _closest_pairs([p.vertices for p in parts], bodies) if len(parts) > bodies else []
        for a, b in links:
            balls = _strut(a, b, radius, 0.5 * g.pitch)
            _thicken(field, g, balls, np.full(len(balls), radius), plane is not None)
            ends = trimesh.transform_points(np.stack([a, b]), np.linalg.inv(frame))
            bridges.append({"length_mm": round(float(np.linalg.norm(b - a)), 3),
                            "diameter_mm": round(2 * r_min + g.pitch, 3), "points": ends.round(3).tolist()})
        out = trimesh.util.concatenate(parts)
        # the vertices, a voxel apart, with their averaged normals: facet normals would read a round wire 5 % thin
        P, N = np.asarray(out.vertices), np.asarray(out.vertex_normals)
        if held is not None:
            free = ~_in_spheres(P, spheres)
            P, N = P[free], N[free]
        centres, half, relief = thin_places(P, N, inside, g, r_repair, relief_repair)
        thin_left = float((half < np.where(relief, relief_min, r_min)).sum() * out.area / len(P))
        if not links and not thin_left:
            break
        _thicken(field, g, centres, np.where(relief, relief_radius, radius), plane is not None)
        if held is not None:
            field[held] = as_drawn
    if links or thin_left > castability.MIN_PATCH_AREA:
        raise FreeformError("walls", PART, f"after {MAX_ROUNDS} rounds {thin_left:.3f} mm2 is still under "
                                           f"{min_wall_mm} mm and {len(parts)} bodies stand for {bodies}")

    out.apply_transform(np.linalg.inv(frame))
    status = repair.to_manifold(out)
    if not repair._ok(status):
        raise FreeformError("walls", PART, f"the finished mesh is not a manifold: {status.status().name}")
    return out, {"pitch": round(g.pitch, 4), "thickened_mm3": round(_volume(field, g.pitch) - volume_in, 3),
                 "volume_in_mm3": round(volume_in, 3), "thickened_at": thickened_at,
                 "thin_fraction_before": round(float(thin_fraction), 4), "thin_left_mm2": round(thin_left, 4),
                 "bodies_in": parts_in, "bridges": bridges,
                 "specks_dropped": n_specks + slivers, "voids_filled_mm3": round(voids * g.pitch ** 3, 3),
                 "seconds": round(time.time() - t0, 1)}
