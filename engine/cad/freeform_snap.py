"""Snap step of the general body (engine/cad/freeform.py, brief 01): make hard surfaces exact again.

The general body is a Catmull-Clark surface fitted to a noisy AI mesh, so flat faces, tubes and bands come out wavy.
`snap(body, sketch)` finds the primitives in the SKETCH, then moves VERTICES of the body onto them (topology unchanged):

  plane      a large flat patch (region growing with a least squares plane, checked for bending)
  cylinder, cone, washer, torus, lathe
             surfaces of revolution. The axis comes from the linear line complex of the surface normals (Pottmann &
             Wallner: every normal of a revolved surface meets its axis); the profile is the median over the angle of
             the sketch's signed distance in the meridian half plane, cut at its corners. A straight piece is a
             cylinder (or cone, washer), a circular arc a torus, anything else a free lathe profile.

Where two primitives meet, their edge is the exact intersection curve: straight for two planes, a circle for coaxial
pieces. An edge the sketch itself rounds by more than SHARP_R keeps a rolling-ball round of one constant radius.
Free (organic) surface is never touched: every primitive must pass the thresholds below.

Units mm. Deterministic. Errors: freeform_types.FreeformError with step "snap"; finding no primitive is a normal result.
"""
from __future__ import annotations

import heapq
import math
import time
from dataclasses import dataclass, field

import numba as nb  # a dependency of cadquery, as engine/surface_fit.py
import numpy as np
import scipy.sparse as sp
import trimesh
from scipy import ndimage
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from cad.freeform_types import FreeformError

TOL_MM = 0.12              # a vertex moves this far at most onto a primitive: twice the sketch's own lumps (+-0.05)
WORKERS = 4

# --- reading the sketch
SAMPLES = 150_000          # surface samples: ~0.1 mm apart on a ring (700-1500 mm2), below the 0.3 mm normal radius
SAMPLE_MIN_MM = 0.05       # ... and never closer than this: a small piece needs no more
NORMAL_K = 32              # samples averaged into one normal (radius ~0.3 mm): the sketch's facets and grain vanish,
#                            lumps of 1 mm and more stay
FIT_EPS_MM = 0.10          # a sample belongs to a primitive within this: the lumps (0.05) and their tails
RMS_MAX_MM = 0.032         # the samples of a primitive scatter less than this. Lumps of +-0.05 give 0.025-0.035;
#                            free surface that only crosses a primitive fills +-FIT_EPS_MM evenly: 0.058
FILL = 0.95                # share of the sketch surface over a primitive's own footprint that lies in it (true faces
#                            0.96-1.0): a primitive that only cuts through a bulge or touches a pattern has 0.68-0.91
NORMAL_DEG = 22.0          # ... with a normal this close: a 0.05 mm lump 0.8 mm wide tilts the surface by ~20 deg

# --- planes
PLANE_MIN_MM2 = 4.0        # a 2 x 2 mm face; smaller flats on organic work are chance
PLANE_BEND_MM = 0.09       # the quadric through the patch rises less than this: a cap cut from a curved surface by
#                            +-FIT_EPS_MM bends by nearly 0.2, waves of +-0.05 on a flat 4 x 2 mm face by up to 0.075
PLANE_TILT_DEG = 6.0       # ... and its rim leans less than this, so that a small patch of a dome is not a facet
PLANE_SEEDS = 500          # flattest seeds tried

# --- surfaces of revolution
LATHE_MIN_MM2 = 5.0        # a 0.8 mm wire 2 mm long
THETA_BINS = 36            # 10 degree sectors
ARC_BINS = 9               # a primitive runs at least 90 degrees around its axis without a break
FREE_ARC_BINS = 18         # ... a free profile 180 degrees: it can follow more shapes, so it needs more evidence
CELL_MM = 0.2              # meridian cell in which the sectors must agree: +-0.1 mm, the reach of FIT_EPS_MM
ARC_TURN_DEG = 45.0        # an arc shorter than this, or one bulging across the axis, is as weak as a free profile
SPHERE_RMS = 0.08          # normals that meet a second, crosswise axis this well (sine), or within SPHERE_RATIO as
SPHERE_RATIO = 2.5         # ... well as the best one, are ball-like: organic. A 1 mm wire ring gives a ratio of 7
TWIST_RMS = 0.15           # ... and normals that miss the axis by more than this (sine) do not revolve around it
MAX_LATHES = 24            # axes tried with success, and
MAX_MISSES = 30            # ... without
LINE_RMS_MM = 0.015        # a profile piece is a straight line or an arc when it fits this well: the median over
LINE_MAX_MM = 0.04         # ... >= 9 sectors brings 0.05 mm lumps under 0.02
CORNER_DEG = 40.0          # the profile turns this much within CORNER_MM: an edge
CORNER_MM = 0.4

# --- moving the body
SUPPORT_MM = 0.35          # a body vertex follows a primitive only this close to sketch samples that carry it
BLEND_MM = 0.30            # width over which a move fades out beside free surface that turns away
SLOPE = 0.10               # ... where the surface runs on smoothly instead, the fading move leans less than this
#                            (6 degrees, as the sketch's own lumps): no crease at the end of a primitive
DETAIL_CURV = 0.5          # 1/mm: the surface turns against its primitive faster than this (waves of +-0.05 mm: 97
#                            percent stay under 0.42; milgrain and knurling have a median above it)
DETAIL_SHARE = 0.35        # ... on more than this share of the ~0.5 mm around: detail, it stays
DETAIL_MAX = 0.3           # a primitive this much of which is detail (a faceted stone, a knurled rim) is left alone:
#                            smoothing the rest of it in patches would only spoil it
SPECK_MM2 = 0.3            # unsnapped specks smaller than this inside a face are lumps, not details
EDGE_REACH_MM = 1.0        # two faces that come this close share an edge
EDGE_MIN_DEG = 25.0        # ... if they meet at more than this; below, the two moves are blended
SHARP_R = 0.15             # an edge rounded less than this is made sharp (0.044 mm off the corner at 90 degrees)
ROUND_R_MAX = 0.8          # a larger round is a shape of its own and is left as built
RELAX_ITERS = 30           # tangential smoothing of the mesh next to a sharp edge
REVERT_ROUNDS = 12
POCKET = 40                # triangles: a detour of the mesh border around an edge line, ~0.2 mm


def _fail(message: str, part: str = "body"):
    raise FreeformError("snap", part, message)


def _norm(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-300)


def _query(tree, X, **kw):
    return tree.query(X, workers=WORKERS if len(X) > 20_000 else 1, **kw)      # threads cost more than a small query


def _smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------------------------------------
# Primitives: signed distance (positive outside the metal) and its gradient
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Primitive:
    kind: str
    params: dict
    pts: np.ndarray                 # sketch samples that carry it
    area: float
    rms: float
    normal: np.ndarray | None = None        # plane
    offset: float = 0.0
    axis: np.ndarray | None = None          # revolved: axis direction, a point on it, the profile piece
    centre: np.ndarray | None = None
    profile: "Profile | None" = None
    vertices: int = 0
    _tree: cKDTree | None = field(default=None, repr=False)

    def eval(self, X):
        if self.profile is None:
            return X @ self.normal - self.offset, np.broadcast_to(self.normal, X.shape)
        rho, z, er = _cylindrical(X, self.axis, self.centre)
        d, nr, nz = self.profile.eval(rho, z)
        return d, nr[:, None] * er + nz[:, None] * self.axis

    def near(self, X):
        if self._tree is None:
            self._tree = cKDTree(self.pts)
        d, _ = _query(self._tree, X, distance_upper_bound=SUPPORT_MM)
        return np.isfinite(d)


@dataclass
class Profile:
    """One piece of a meridian curve: 'line' (p, n), 'arc' (centre, r, sign) or 'free' (points and normals)."""
    kind: str
    p: np.ndarray
    n: np.ndarray | None = None
    r: float = 0.0
    sign: float = 1.0
    turn: float = 0.0               # degrees an arc spans
    _tree: cKDTree | None = field(default=None, repr=False)

    def eval(self, rho, z):
        x = np.c_[rho, z]
        if self.kind == "line":
            return (x - self.p) @ self.n, np.full(len(x), self.n[0]), np.full(len(x), self.n[1])
        if self.kind == "arc":
            q = x - self.p
            l = np.maximum(np.linalg.norm(q, axis=1), 1e-9)
            return self.sign * (l - self.r), self.sign * q[:, 0] / l, self.sign * q[:, 1] / l
        if self._tree is None:
            self._tree = cKDTree(self.p)
        _, i = _query(self._tree, x)
        n = self.n[i]
        return ((x - self.p[i]) * n).sum(1), n[:, 0], n[:, 1]


def _cylindrical(X, axis, centre):
    q = X - centre
    z = q @ axis
    r = q - z[:, None] * axis
    rho = np.linalg.norm(r, axis=1)
    return rho, z, r / np.maximum(rho, 1e-9)[:, None]


# ---------------------------------------------------------------------------------------------------------
# Sketch samples
# ---------------------------------------------------------------------------------------------------------

@dataclass
class _Samples:
    P: np.ndarray
    N: np.ndarray
    a: float          # mm2 per sample
    I: np.ndarray     # neighbour graph (edges with agreeing normals)
    J: np.ndarray
    tree: cKDTree


def _read(sketch: trimesh.Trimesh) -> _Samples:
    area = float(sketch.area)
    n = int(np.clip(area / SAMPLE_MIN_MM ** 2, 2000, SAMPLES))
    fa = sketch.area_faces
    u = (np.arange(n) + 0.5) / n * fa.sum()                        # systematic sampling along the face list: even, no seed
    fi = np.minimum(np.searchsorted(np.cumsum(fa), u), len(fa) - 1)
    rng = np.random.default_rng(0)
    b = rng.random((n, 2))
    flip = b.sum(1) > 1
    b[flip] = 1 - b[flip]
    T = sketch.triangles[fi]
    P = T[:, 0] + b[:, :1] * (T[:, 1] - T[:, 0]) + b[:, 1:] * (T[:, 2] - T[:, 0])
    Nf = _norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
    tree = cKDTree(P)
    _, k = _query(tree, P, k=min(NORMAL_K, n))
    w = np.einsum("ijk,ik->ij", Nf[k], Nf) > 0.3                   # not the other side of a thin wall
    N = _norm(np.einsum("ijk,ij->ik", Nf[k], w.astype(float)))
    I = np.repeat(np.arange(n), 8)
    J = k[:, 1:9].ravel()
    ok = np.einsum("ij,ij->i", N[I], N[J]) > 0.7
    return _Samples(P, N, area / n, I[ok], J[ok], tree)


def _components(S: _Samples, mask):
    """Connected components of the masked samples: label per sample (-1 outside), size per label."""
    idx = np.flatnonzero(mask)
    lab = np.full(len(S.P), -1)
    if not len(idx):
        return lab, np.zeros(0, int)
    new = np.full(len(S.P), -1)
    new[idx] = np.arange(len(idx))
    e = mask[S.I] & mask[S.J]
    g = sp.coo_matrix((np.ones(e.sum(), np.int8), (new[S.I[e]], new[S.J[e]])), shape=(len(idx),) * 2)
    k, l = connected_components(g, directed=False)
    lab[idx] = l
    return lab, np.bincount(l, minlength=k)


# ---------------------------------------------------------------------------------------------------------
# Planes
# ---------------------------------------------------------------------------------------------------------

def _plane_fit(P):
    c = P.mean(0)
    _, _, vt = np.linalg.svd((P - c).T @ (P - c))
    return c, vt


def _bending(P, c, vt):
    """(rise mm, rim tilt degrees) of the quadric through the patch."""
    q = (P - c) @ vt.T
    s = max(float(np.sqrt((q[:, :2] ** 2).sum(1).mean())), 1e-6)
    x, y = q[:, 0] / s, q[:, 1] / s
    A = np.c_[np.ones(len(x)), x, y, x * x, x * y, y * y]
    k = np.linalg.lstsq(A, q[:, 2], rcond=None)[0]
    h = A[:, 3:] @ k[3:]
    gx, gy = (2 * k[3] * x + k[4] * y) / s, (k[4] * x + 2 * k[5] * y) / s
    lo, hi = np.percentile(h, [2, 98])
    return float(hi - lo), math.degrees(math.atan(float(np.percentile(np.hypot(gx, gy), 95))))


def _find_planes(S: _Samples):
    """(planes, largest first; mask of the samples in none of them)."""
    step = 8
    T = np.arange(0, len(S.P), step)
    tt = cKDTree(S.P[T])
    _, k = _query(tt, S.P[T], k=min(24, len(T)))
    flat = 1 - np.linalg.norm(S.N[T][k].mean(1), axis=1)
    seed_r = 1.0
    free = np.ones(len(S.P), bool)
    tried = np.zeros(len(T), bool)
    cosn = math.cos(math.radians(NORMAL_DEG))
    need = int(PLANE_MIN_MM2 / S.a)
    found = []
    seeds = 0
    for s in np.argsort(flat, kind="stable"):
        if seeds >= PLANE_SEEDS or flat[s] > 0.02:                 # normals spread by more than ~11 degrees
            break
        if tried[s] or not free[T[s]]:
            continue
        seeds += 1
        ball = np.asarray(S.tree.query_ball_point(S.P[T[s]], seed_r))
        tried[np.asarray(tt.query_ball_point(S.P[T[s]], 0.5 * seed_r))] = True
        n = S.N[T[s]]
        ball = ball[(S.N[ball] @ n > cosn) & free[ball]]
        if len(ball) < 10:
            continue
        size = 0
        for _ in range(15):
            c, vt = _plane_fit(S.P[ball])
            n = vt[2] if vt[2] @ S.N[ball].mean(0) > 0 else -vt[2]
            m = free & (np.abs((S.P - c) @ n) < FIT_EPS_MM) & (S.N @ n > cosn)
            m[T[s]] = True
            lab, _ = _components(S, m)
            ball = np.flatnonzero(lab == lab[T[s]])
            if abs(len(ball) - size) <= 0.002 * len(ball) or len(ball) < 10:
                break
            size = len(ball)
        tried[np.isin(T, ball)] = True
        if len(ball) < need:
            continue
        c, vt = _plane_fit(S.P[ball])
        n = vt[2] if vt[2] @ S.N[ball].mean(0) > 0 else -vt[2]
        rms = float(np.sqrt((((S.P[ball] - c) @ n) ** 2).mean()))
        rise, tilt = _bending(S.P[ball], c, vt)
        if rms > RMS_MAX_MM or rise > PLANE_BEND_MM or tilt > PLANE_TILT_DEG:
            continue
        pr = Primitive("plane", {"normal": [round(float(x), 5) for x in n], "offset": round(float(c @ n), 4)},
                       S.P[ball], len(ball) * S.a, rms, normal=n, offset=float(c @ n))
        if _footprint_share(S, ball, pr) < FILL:
            continue
        free[ball] = False
        found.append(pr)
    return sorted(found, key=lambda p: -p.area), free


def _footprint_share(S, ball, prim):
    """Of the sketch surface over a primitive's footprint (within 0.5 mm of it, facing its way), the share in it."""
    d, g = prim.eval(S.P)
    near = np.flatnonzero((np.abs(d) < 0.5) & (np.einsum("ij,ij->i", S.N, g) > 0.2))
    inside = np.zeros(len(S.P), bool)
    inside[ball] = True
    foot = S.P - d[:, None] * g
    dist, k = _query(cKDTree(foot[ball]), foot[near], k=12)
    aside = np.linalg.norm(foot[ball][k].mean(1) - foot[near], axis=1)
    over = (dist[:, -1] < 0.4) & (aside < 0.5 * dist.mean(1))        # members all around, not the round beside its rim
    return float(inside[near[over]].sum()) / max(int(over.sum()), 1)


# ---------------------------------------------------------------------------------------------------------
# Surfaces of revolution
# ---------------------------------------------------------------------------------------------------------

def _complex_axis(P, N, w=None):
    """Axis (direction, point) whose rotation field is most tangent to the surface, and the sine residual of the
    best axis and of the next one crosswise. min sum w (n . (o x p + v))^2 with |o| = 1; v eliminated."""
    c = P.mean(0)
    Q = P - c
    A = np.c_[np.cross(Q, N), N]
    if w is not None:
        A = A * w[:, None]
    M = A.T @ A
    Vi = np.linalg.pinv(M[3:, 3:], rcond=1e-3, hermitian=True)
    R = M[:3, :3] - M[:3, 3:] @ Vi @ M[3:, :3]
    _, U = np.linalg.eigh(R)
    res = []
    for k in (0, 1):
        o = U[:, k]
        v = -Vi @ M[3:, :3] @ o
        v = v - (v @ o) * o
        f = np.cross(o, Q) + v
        s = np.einsum("ij,ij->i", f, N) / np.maximum(np.linalg.norm(f, axis=1), 1e-6)
        res.append((o, c + np.cross(o, v), float(np.sqrt(np.mean(np.minimum(s * s, 0.25))))))
    return res[0][0], res[0][1], res[0][2], res[1][2]


_ROT = np.uint64(THETA_BINS)
_FULL = np.uint64((1 << THETA_BINS) - 1)


def _rot(x, k):
    k = np.uint64(k % THETA_BINS)
    return ((x << k) | (x >> (_ROT - k))) & _FULL if k else x


def _runs(bits, n):
    """True where the sectors in `bits` hold a run of n (single missing sectors are bridged)."""
    x = bits | (_rot(bits, 1) & _rot(bits, THETA_BINS - 1))
    y = x.copy()
    for k in range(1, n):
        y &= _rot(x, k)
    return y != 0


def _support(P, N, axis, centre, bins=ARC_BINS):
    """Samples whose meridian cell (position and normal) is met by a run of sectors: the revolved part."""
    e1, e2 = _frame(axis)
    q = P - centre
    z = q @ axis
    x, y = q @ e1, q @ e2
    rho = np.hypot(x, y)
    r = np.maximum(rho, 1e-9)
    nr, nt, nz = (N @ e1 * x + N @ e2 * y) / r, (N @ e2 * x - N @ e1 * y) / r, N @ axis
    ok = np.flatnonzero((np.abs(nt) < 0.3) & (rho > 0.1))
    out = np.zeros(len(P), bool)
    if not len(ok):
        return out
    th = np.minimum(((np.arctan2(y[ok], x[ok]) + np.pi) / (2 * np.pi) * THETA_BINS).astype(np.int64), THETA_BINS - 1)
    phi = (np.arctan2(nz[ok], nr[ok]) + np.pi) / (2 * np.pi) * 12
    bit = np.left_shift(np.uint64(1), th.astype(np.uint64))
    for s in (0.0, 0.5):                                             # two shifted grids: no loss at a cell border
        a = np.floor(rho[ok] / CELL_MM + s).astype(np.int64)
        b = np.floor((z[ok] - z[ok].min()) / CELL_MM + s).astype(np.int64)
        c = np.floor(phi + s).astype(np.int64) % 12
        _, inv = np.unique((a * 1_000_003 + b) * 12 + c, return_inverse=True)
        bits = np.zeros(inv.max() + 1, np.uint64)
        np.bitwise_or.at(bits, inv, bit)
        out[ok] |= _runs(bits, bins)[inv]
    return out


def _frame(axis):
    a = np.eye(3)[np.argmin(np.abs(axis))]
    e1 = _norm(np.cross(axis, a))
    return e1, np.cross(axis, e1)


def _candidate_axes(P, N, extra):
    """Axes read from patches of three sizes and the whole, each tightened on the samples it explains."""
    rng = np.random.default_rng(1)
    tree = cKDTree(P)
    picks = _spread(P, 90, rng)
    sets = [np.asarray(tree.query_ball_point(P[i], r)) for r, m in ((1.2, 90), (3.0, 60), (7.0, 20)) for i in picks[:m]]
    out = [(a, c) for a, c in extra]
    for s in sets + [np.arange(len(P))]:
        if len(s) < 40:
            continue
        a, c, r1, r2 = _complex_axis(P[s], N[s])
        if r1 < 0.2:
            out.append((a, c))
    return out


def _spread(P, k, rng):
    """k samples spread over the surface (farthest point order on a random subset)."""
    sub = rng.choice(len(P), min(len(P), 4000), replace=False)
    d = np.full(len(sub), np.inf)
    out = [0]
    for _ in range(min(k, len(sub)) - 1):
        d = np.minimum(d, ((P[sub] - P[sub[out[-1]]]) ** 2).sum(1))
        out.append(int(np.argmax(d)))
    return sub[out]


def _tighten(P, N, axis, centre):
    """Refit the axis on the samples it already explains, as long as it explains about as much."""
    best = _support(P, N, axis, centre)
    for _ in range(4):
        if best.sum() < 40:
            break
        a, c, _, _ = _complex_axis(P[best], N[best], 1 / np.maximum(_cylindrical(P[best], axis, centre)[0], 0.3))
        s = _support(P, N, a, c)
        if s.sum() < 0.97 * best.sum():
            break
        axis, centre, best = a, c, s
    return axis, centre, int(best.sum())


def _find_lathes(S: _Samples, free, extra_axes):
    """Primitives of revolution among the free samples, largest first."""
    out = []
    need = int(LATHE_MIN_MM2 / S.a)
    idx = np.flatnonzero(free)
    if len(idx) < need:
        return out
    thin = idx[:: max(1, len(idx) // 40_000)]
    f = len(idx) / len(thin)
    heap = []
    for i, (a, c) in enumerate(_candidate_axes(S.P[thin], S.N[thin], extra_axes)):
        n = int(_support(S.P[thin], S.N[thin], a, c).sum() * f)
        if n >= 0.4 * need:
            heapq.heappush(heap, (-n, i, a, c, False))
    free = free.copy()
    done, missed = 0, []
    while heap and done < MAX_LATHES and len(missed) < MAX_MISSES:        # lazy greedy: a score only falls as samples go
        n0, i, a, c, tight = heapq.heappop(heap)
        idx = np.flatnonzero(free)
        thin = idx[:: max(1, len(idx) // 40_000)]
        if not len(idx):
            break
        if not tight:
            a, c, n = _tighten(S.P[thin], S.N[thin], a, c)
        else:
            n = int(_support(S.P[thin], S.N[thin], a, c).sum())
        n = int(n * len(idx) / len(thin))
        if n < need:
            continue
        if heap and n < -heap[0][0]:
            heapq.heappush(heap, (-n, i, a, c, True))
            continue
        if any(abs(a @ b) > 0.9995 and np.linalg.norm(np.cross(c - e, b)) < 0.15 for b, e in missed):
            continue
        prims, used = _revolve(S, free, a, c, need)
        if not prims:
            missed.append((a, c))
            continue
        done += 1
        out += prims
        free[used] = False
        heapq.heappush(heap, (-n, i, a, c, True))
    return out


def _revolve(S, free, axis, centre, need):
    """The primitives around one axis: profile of the supported samples, axis refined on distances, pieces fitted."""
    idx = np.flatnonzero(free)
    everything = idx
    idx = idx[:: max(1, len(idx) // 40_000)]                         # the axis is found on a part, the pieces on all
    full, need = need, need * len(idx) / len(everything)
    P, N = S.P[idx], S.N[idx]
    sup = _support(P, N, axis, centre)
    if sup.sum() < need:
        return [], None
    _, _, twist, cross = _complex_axis(P[sup], N[sup])
    if cross < max(SPHERE_RMS, SPHERE_RATIO * twist) or twist > TWIST_RMS:
        return [], None
    pieces = []
    for it in range(4):
        thin = np.flatnonzero(sup)
        thin = thin[:: max(1, len(thin) // (20_000 if it == 3 else 10_000))]
        pieces = _profile(P[thin], N[thin], axis, centre)
        if not pieces:
            return [], None
        if it == 3:
            idx, need = everything, full
            P, N = S.P[idx], S.N[idx]
        rho, z, er = _cylindrical(P, axis, centre)
        n2 = np.c_[np.einsum("ij,ij->i", N, er), N @ axis]
        who, d = _assign(pieces, np.c_[rho, z], n2)
        sup = (who >= 0) & (np.abs(d) < FIT_EPS_MM)
        fits = [(sup & (who == k)).sum() >= need and np.sqrt((d[sup & (who == k)] ** 2).mean()) < 1.4 * RMS_MAX_MM
                for k in range(len(pieces))]
        if not any(fits) and (it > 1 or sup.sum() < need):           # two turns to bring the axis in
            return [], None
        if it == 3:
            break
        # rigid motion of the axis (rotation o about the centre, shift v) that takes the residual away
        g = _gradient(pieces, who[sup], rho[sup], z[sup], er[sup], axis)
        A = np.c_[np.cross(P[sup] - centre, g), g]
        A = A - A[:, :] @ np.outer(np.r_[axis, 0, 0, 0], np.r_[axis, 0, 0, 0])      # spin about the axis: free
        A = A - A[:, :] @ np.outer(np.r_[0, 0, 0, axis], np.r_[0, 0, 0, axis])      # shift along it: free
        x = np.linalg.lstsq(A, d[sup], rcond=1e-6)[0]
        axis, centre = _norm(axis + np.cross(x[:3], axis)), centre + x[3:]
    prims, used = [], []
    e1, e2 = _frame(axis)
    for k, piece in enumerate(pieces):
        if piece.kind == "arc" and abs(piece.p[0]) < 0.05 * piece.r:                   # a ball: organic
            continue
        bins = ARC_BINS if piece.kind == "line" or piece.kind == "arc" and piece.turn >= ARC_TURN_DEG and \
            piece.p[0] > 0 else FREE_ARC_BINS
        m = np.zeros(len(S.P), bool)
        m[idx[sup & (who == k)]] = True
        lab, sizes = _components(S, m)
        keep = []
        for c in np.flatnonzero(sizes * S.a > 1.0):                 # islands under 1 mm2 are chance
            q = S.P[lab == c] - centre
            th = ((np.arctan2(q @ e2, q @ e1) + np.pi) / (2 * np.pi) * THETA_BINS).astype(np.int64) % THETA_BINS
            if _runs(np.array([np.bitwise_or.reduce(np.left_shift(np.uint64(1), th.astype(np.uint64)))]), bins)[0]:
                keep.append(c)
        ball = np.flatnonzero(np.isin(lab, keep) & (lab >= 0)) if keep else np.zeros(0, int)
        if len(ball) < need:
            continue
        pr = _named(piece, axis, centre, S.P[ball], len(ball) * S.a)
        d, _ = pr.eval(S.P[ball])
        pr.rms = float(np.sqrt((d ** 2).mean()))
        if pr.rms > RMS_MAX_MM or _footprint_share(S, ball, pr) < FILL:
            continue
        prims.append(pr)
        used.append(ball)
    return prims, (np.concatenate(used) if used else None)


def _gradient(pieces, who, rho, z, er, axis):
    g = np.zeros((len(rho), 3))
    for k, p in enumerate(pieces):
        m = who == k
        if m.any():
            _, nr, nz = p.eval(rho[m], z[m])
            g[m] = nr[:, None] * er[m] + nz[:, None] * axis
    return g


def _assign(pieces, x, n2):
    """Nearest profile piece with an agreeing normal, near its own points: (piece or -1, signed distance)."""
    who = np.full(len(x), -1)
    best = np.full(len(x), np.inf)
    cosn = math.cos(math.radians(NORMAL_DEG))
    for k, p in enumerate(pieces):
        near, _ = _query(p.span, x, distance_upper_bound=0.2)
        i = np.flatnonzero(np.isfinite(near))
        if not len(i):
            continue
        d, nr, nz = p.eval(x[i, 0], x[i, 1])
        ok = (n2[i, 0] * nr + n2[i, 1] * nz > cosn) & (np.abs(d) < np.abs(best[i]))
        best[i[ok]] = d[ok]
        who[i[ok]] = k
    return who, best


def _profile(P, N, axis, centre):
    """The meridian curve of the samples: zero line of the median over the sectors of the signed distance, cut at
    corners, each piece a line, an arc or a free curve. Pieces carry .span, a tree of their own points."""
    from skimage.measure import find_contours
    e1, e2 = _frame(axis)
    q = P - centre
    rho, z, er = _cylindrical(P, axis, centre)
    X = np.c_[rho, z]
    n2 = _norm(np.c_[np.einsum("ij,ij->i", N, er), N @ axis])
    th = ((np.arctan2(q @ e2, q @ e1) + np.pi) / (2 * np.pi) * THETA_BINS).astype(int) % THETA_BINS
    h = 0.05
    lo = X.min(0) - 6 * h
    shape = tuple(np.ceil((X.max(0) + 6 * h - lo) / h).astype(int) + 1)
    if shape[0] * shape[1] > 40_000_000:
        return []
    occ = np.zeros(shape, bool)
    ij = np.round((X - lo) / h).astype(int)
    occ[ij[:, 0], ij[:, 1]] = True
    cells = np.argwhere(ndimage.binary_dilation(occ, iterations=3))
    G = lo + cells * h
    F = np.full((THETA_BINS, len(G)), np.nan)
    for b in range(THETA_BINS):
        s = np.flatnonzero(th == b)
        if len(s) < 6:
            continue
        d, k = _query(cKDTree(X[s]), G, k=6, distance_upper_bound=0.3)
        ok = np.isfinite(d)
        k = s[np.where(ok, k, 0)]
        v = np.einsum("ijk,ijk->ij", G[:, None] - X[k], n2[k])
        w = np.where(ok, np.exp(-0.5 * (d / 0.12) ** 2), 0.0)
        w[ok.sum(1) < 3] = 0
        with np.errstate(invalid="ignore", divide="ignore"):
            F[b] = (v * w).sum(1) / w.sum(1)
    cnt = np.isfinite(F).sum(0)
    have = cnt >= ARC_BINS
    if not have.any():
        return []
    f = np.full(shape, np.nan)
    c = cells[have]
    f[c[:, 0], c[:, 1]] = np.nanmedian(F[:, have], axis=0)
    pieces = []
    for line in find_contours(f, 0.0, mask=np.isfinite(f)):
        pieces += _cut(lo + line * h, X, n2)
    return pieces


def _cut(L, X, n2):
    """One contour cut into fitted pieces."""
    closed = np.linalg.norm(L[0] - L[-1]) < 1e-6
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    if s[-1] < 0.4:
        return []
    m = max(int(s[-1] / 0.02), 8)
    t = np.linspace(0, s[-1], m, endpoint=not closed)
    L = np.c_[np.interp(t, s, L[:, 0]), np.interp(t, s, L[:, 1])]
    mode = "wrap" if closed else "nearest"
    L = ndimage.gaussian_filter1d(L, 2.0, axis=0, mode=mode)
    whole = _fit_piece(L, X, n2, free=False)
    if whole:
        return [whole]
    T = _norm(np.gradient(np.r_[L[-2:], L, L[:2]], axis=0)[2:-2] if closed else np.gradient(L, axis=0))
    w = max(int(CORNER_MM / 2 / 0.02), 2)
    a = np.arange(m)
    before = T[(a - w) % m] if closed else T[np.maximum(a - w, 0)]
    after = T[(a + w) % m] if closed else T[np.minimum(a + w, m - 1)]
    turn = np.degrees(np.arccos(np.clip((before * after).sum(1), -1, 1)))
    peak = (turn >= CORNER_DEG) & (turn >= 2.0 * np.median(turn)) & (
        turn >= ndimage.maximum_filter1d(turn, 2 * w + 1, mode=mode) - 1e-9)
    cuts = []
    for i in np.flatnonzero(peak):
        if not cuts or i - cuts[-1] > w:
            cuts.append(int(i))
    if closed and cuts:
        L = np.roll(L, -cuts[0], axis=0)
        cuts = [c - cuts[0] for c in cuts] + [m]
    else:
        cuts = [0] + cuts + [m]
    out = []
    for i, j in zip(cuts[:-1], cuts[1:]):
        trim = w // 2 if len(cuts) > 2 or closed and len(cuts) == 2 else 0
        seg = L[i + trim: j - trim]
        if len(seg) * 0.02 >= 0.3:
            out.append(_fit_piece(seg, X, n2, free=True))
    return [p for p in out if p]


def _fit_piece(L, X, n2, free):
    span = cKDTree(L)
    _, near = _query(cKDTree(X), L)
    out_n = n2[near]
    c = L.mean(0)
    _, _, vt = np.linalg.svd(L - c, full_matrices=False)
    n = vt[1] * (1 if (out_n @ vt[1]).mean() > 0 else -1)
    d = (L - c) @ n
    p = None
    if np.sqrt((d ** 2).mean()) < LINE_RMS_MM and np.abs(d).max() < LINE_MAX_MM:
        ang = math.degrees(math.atan2(n[1], n[0])) % 90            # within 1.5 degrees of the axis or across it: exact
        if min(ang, 90 - ang) < 1.5:
            n = np.round(n)
        p = Profile("line", c, n)
    else:
        A = np.c_[2 * (L - c), np.ones(len(L))]
        k = np.linalg.lstsq(A, ((L - c) ** 2).sum(1), rcond=None)[0]
        r = math.sqrt(max(k[2] + k[0] ** 2 + k[1] ** 2, 0))
        o = c + k[:2]
        d = np.linalg.norm(L - o, axis=1) - r
        if r > 0 and np.sqrt((d ** 2).mean()) < LINE_RMS_MM and np.abs(d).max() < LINE_MAX_MM:
            sign = 1.0 if ((L - o) * out_n).sum(1).mean() > 0 else -1.0
            p = Profile("arc", o, r=r, sign=sign, turn=math.degrees(len(L) * 0.02 / r))
        elif free:
            G = ndimage.gaussian_filter1d(L, 6.0, axis=0, mode="nearest")
            t = _norm(np.gradient(G, axis=0))
            nn = np.c_[t[:, 1], -t[:, 0]]
            nn *= 1 if (nn * out_n).sum(1).mean() > 0 else -1
            ext = np.arange(1, 21)[:, None] * 0.02                    # straight on past both ends, for the edges
            G2 = np.r_[G[0] - ext[::-1] * t[0], G, G[-1] + ext * t[-1]]
            p = Profile("free", G2, np.r_[np.repeat(nn[:1], 20, 0), nn, np.repeat(nn[-1:], 20, 0)])
    if p is not None:
        p.span = span
    return p


def _named(piece: Profile, axis, centre, pts, area) -> Primitive:
    r3 = lambda v: [round(float(x), 4) for x in v]                    # noqa: E731
    par = {"axis": r3(axis), "point": r3(centre)}
    if piece.kind == "line":
        nr, nz = piece.n
        kind = "cylinder" if nz == 0 else "washer" if nr == 0 else "cone"
        if kind == "cylinder":
            par |= {"radius": round(float(piece.p[0]), 4), "side": "outside" if nr > 0 else "inside"}
        elif kind == "washer":
            par |= {"height": round(float(piece.p[1]), 4)}
        else:
            par |= {"half_angle_deg": round(math.degrees(math.asin(min(abs(nz), 1))), 3)}
    elif piece.kind == "arc":
        kind = "torus"
        par |= {"centre": r3(centre + piece.p[1] * axis), "ring_radius": round(float(piece.p[0]), 4),
                "tube_radius": round(piece.r, 4)}
    else:
        kind = "lathe"
        par |= {"profile_mm": round(float(np.linalg.norm(np.diff(piece.p[20:-20], axis=0), axis=1).sum()), 3)}
    return Primitive(kind, par, pts, float(area), 0.0, axis=axis, centre=centre, profile=piece)


def find_primitives(sketch: trimesh.Trimesh) -> list[Primitive]:
    """Every plane and surface of revolution the sketch carries (thresholds above)."""
    S = _read(sketch)
    planes, free = _find_planes(S)
    return planes + _find_lathes(S, free, [(p.normal, p.pts.mean(0)) for p in planes])


# ---------------------------------------------------------------------------------------------------------
# The body mesh
# ---------------------------------------------------------------------------------------------------------

class _Mesh:
    """Connectivity of the body and its smoothed normals."""

    def __init__(self, body):
        self.V = np.array(body.vertices, float)
        self.F = np.array(body.faces, np.int64)
        n, F = len(self.V), self.F
        h = np.c_[F[:, [0, 1, 2]].ravel(), F[:, [1, 2, 0]].ravel()]
        lo, hi = h.min(1), h.max(1)
        order = np.argsort(lo * n + hi, kind="stable")
        key = (lo * n + hi)[order]
        if len(key) % 2 or (key[::2] != key[1::2]).any() or (len(key) > 2 and (key[1:-1:2] == key[2::2]).any()):
            _fail("the body is not a closed manifold mesh (an edge does not have exactly two faces)")
        a, b = order[::2], order[1::2]
        if (h[a, 0] == h[b, 0]).any():
            _fail("the body's faces are not wound consistently")
        self.E = np.c_[lo[a], hi[a]]
        self.EF = np.c_[a // 3, b // 3]
        self.h = float(np.median(np.linalg.norm(self.V[self.E[:, 0]] - self.V[self.E[:, 1]], axis=1)))
        one = np.ones(2 * len(self.E), np.float64)
        self.W = sp.csr_matrix((one, (self.E.ravel(), self.E[:, ::-1].ravel())), shape=(n, n))
        self.mean = sp.diags(1 / np.maximum(np.asarray(self.W.sum(1)).ravel(), 1)) @ self.W
        self.fn = self.face_vectors(self.V)
        inc = sp.csr_matrix((np.ones(F.size), (F.ravel(), np.repeat(np.arange(len(F)), 3))), shape=(n, len(F)))
        self.inc = inc
        self.area = inc @ np.linalg.norm(self.fn, axis=1) / 6
        N = _norm(inc @ self.fn)
        turns = [max(1, min(round(2 * (mm / self.h) ** 2), 40)) for mm in (0.12, 0.2)]
        for k in range(turns[1]):                                    # diffusion over 0.12 mm (.fine) and 0.2 mm (.N)
            if k == turns[0]:
                self.fine = _norm(N)
            N = 0.5 * N + 0.5 * (self.mean @ N)
        self.N = _norm(N)
        if turns[0] == turns[1]:
            self.fine = self.N

    def rings(self, mm):
        return int(np.clip(round(mm / self.h), 1, 6))

    def face_vectors(self, X):
        T = X[self.F]
        return np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])

    def grow(self, mask, rings=1):
        for _ in range(rings):
            mask = mask | (self.W @ mask.astype(float) > 0)
        return mask

    def patches(self, label):
        """Connected patches of equal label: (patch per vertex, area per patch, a vertex of each)."""
        e = self.E[label[self.E[:, 0]] == label[self.E[:, 1]]]
        n = len(self.V)
        g = sp.coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), shape=(n, n))
        k, lab = connected_components(g, directed=False)
        first = np.zeros(k, np.int64)
        first[lab[::-1]] = np.arange(n)[::-1]
        return lab, np.bincount(lab, self.area, minlength=k), first


def _label(M: _Mesh, prims, tol):
    """The primitive each vertex follows (-1: none)."""
    label = np.full(len(M.V), -1)
    best = np.full(len(M.V), np.inf)
    cosn = math.cos(math.radians(NORMAL_DEG))
    for k, p in enumerate(prims):
        box = ((M.V > p.pts.min(0) - SUPPORT_MM) & (M.V < p.pts.max(0) + SUPPORT_MM)).all(1)
        i = np.flatnonzero(box)
        d, g = p.eval(M.V[i])
        c = np.einsum("ij,ij->i", M.N[i], g)
        ok = (np.abs(d) <= 2.5 * tol) & (c > 0.2)                    # the whole relief on the primitive
        i, d, c, g = i[ok], d[ok], c[ok], g[ok]
        near = p.near(M.V[i] - d[:, None] * g)
        i, d, c, g = i[near], d[near], c[near], g[near]
        fine = _detailed(M, i, g)
        if fine.mean() > DETAIL_MAX:
            continue
        ok = (np.abs(d) <= tol) & (c > cosn) & (np.abs(d) < best[i]) & ~fine
        label[i[ok]] = k
        best[i[ok]] = np.abs(d[ok])
    lab, area, first = M.patches(label)                              # drop stray specks, then fill the specks inside
    small = (area < SPECK_MM2) & (label[first] >= 0)
    label[small[lab]] = -1
    lab, area, first = M.patches(label)
    hole = (area < SPECK_MM2) & (label[first] < 0)
    a, b = np.r_[M.E[:, 0], M.E[:, 1]], np.r_[M.E[:, 1], M.E[:, 0]]
    rim = hole[lab[a]] & (label[b] >= 0)
    if rim.any():
        votes = sp.coo_matrix((np.ones(rim.sum()), (lab[a[rim]], label[b[rim]])), shape=(len(area), len(prims))).tocsr()
        sure = np.asarray(votes.max(1).todense()).ravel() > 0.9 * np.asarray(votes.sum(1)).ravel()
        to = np.asarray(votes.argmax(1)).ravel()
        fill = np.flatnonzero(hole[lab] & sure[lab] & (np.asarray(votes.sum(1)).ravel()[lab] > 0))
        for k in np.unique(to[lab[fill]]):
            i = fill[to[lab[fill]] == k]
            d, _ = prims[k].eval(M.V[i])
            label[i[np.abs(d) <= tol]] = k
    return label


def _detailed(M: _Mesh, i, g):
    """Which of the vertices i (on or near a primitive with normals g) carry detail finer than its shape."""
    on = np.zeros(len(M.V), bool)
    on[i] = True
    out = np.zeros(len(i), bool)
    rim = ~on & M.grow(on)
    core = np.ones(len(i), bool)                                     # not beside an edge, where the surface turns away
    if rim.any():
        core = ~np.isfinite(_query(cKDTree(M.V[rim]), M.V[i], distance_upper_bound=0.4)[0])
    if core.sum() < 10:
        return out
    v = i[core]
    N = M.fine[v]
    off = N - np.einsum("ij,ij->i", N, g[core])[:, None] * g[core]
    A = sp.triu(M.W[v][:, v]).tocoo()
    turn = np.linalg.norm(off[A.row] - off[A.col], axis=1) / M.h
    ends = np.r_[A.row, A.col]
    fine = np.bincount(ends, np.r_[turn, turn], minlength=len(v)) / np.maximum(np.bincount(ends, minlength=len(v)), 1)
    A = (A + A.T).tocsr() + sp.identity(len(v), format="csr")
    A = sp.diags(1 / np.asarray(A.sum(1)).ravel()) @ A
    share = (fine > DETAIL_CURV).astype(float)
    for _ in range(int(np.clip(3 * (0.35 / M.h) ** 2, 4, 200))):     # a random walk of ~0.35 mm: the share around
        share = A @ share
    d, k = _query(cKDTree(M.V[v]), M.V[i], distance_upper_bound=1.0)
    ok = np.isfinite(d)
    out[ok] = share[k[ok]] > DETAIL_SHARE
    return out


@dataclass
class _Edge:
    i: int
    j: int
    s: float        # +1 convex, -1 concave
    r: float        # 0: sharp
    zone: np.ndarray


def _find_edges(M: _Mesh, prims, label):
    """The edges between neighbouring primitives: convex or concave, sharp or one constant round."""
    border = np.zeros(len(M.V), bool)
    cut = label[M.E[:, 0]] != label[M.E[:, 1]]
    border[M.E[cut].ravel()] = True
    rim = [M.V[border & (label == k)] for k in range(len(prims))]
    tree = [cKDTree(b) if len(b) else None for b in rim]
    out = []
    for i in range(len(prims)):
        for j in range(i + 1, len(prims)):
            if tree[i] is None or tree[j] is None:
                continue
            lo = np.maximum(rim[i].min(0), rim[j].min(0)) - EDGE_REACH_MM
            hi = np.minimum(rim[i].max(0), rim[j].max(0)) + EDGE_REACH_MM
            if (lo > hi).any():
                continue
            z = np.flatnonzero(((M.V > lo) & (M.V < hi)).all(1) & ((label == i) | (label == j) | (label == -1)))
            for t in (tree[i], tree[j]):
                if len(z):
                    z = z[np.isfinite(_query(t, M.V[z], distance_upper_bound=EDGE_REACH_MM)[0])]
            if len(z) < 10:
                continue
            di, gi = prims[i].eval(M.V[z])
            dj, gj = prims[j].eval(M.V[z])
            c = np.einsum("ij,ij->i", gi, gj)
            q = np.sqrt(np.maximum(di ** 2 + dj ** 2 - 2 * c * di * dj, 0) / np.maximum(1 - c * c, 1e-6))
            meet = (np.abs(c) < math.cos(math.radians(EDGE_MIN_DEG))) & (q < EDGE_REACH_MM)
            z, di, dj, c, q = z[meet], di[meet], dj[meet], c[meet], q[meet]
            on_i, on_j = label[z] == i, label[z] == j
            if on_i.sum() < 5 or on_j.sum() < 5:
                continue
            s = -np.sign(np.median(dj[on_i]))
            if s == 0 or s != -np.sign(np.median(di[on_j])):
                continue
            a, b = s * di, s * dj
            mid = np.abs(a - b) < 1.5 * M.h
            if mid.sum() < 5:
                continue
            half = np.arccos(np.clip(c[mid], -1, 1)) / 2
            r = float(np.median(-np.maximum(a, b)[mid] / (1 - np.cos(half))))
            if r > ROUND_R_MAX:
                continue
            r = 0.0 if r <= SHARP_R else r
            out.append(_Edge(i, j, float(s), r, z[q < 0.5 + r]))
    return out


def _corner_coordinates(e: _Edge, prims, X):
    """Coordinates (alpha, beta) of X along the two normals from the round's centre line, and what they need."""
    di, gi = prims[e.i].eval(X)
    dj, gj = prims[e.j].eval(X)
    c = np.einsum("ij,ij->i", gi, gj)
    a, b = e.s * di + e.r, e.s * dj + e.r
    k = np.maximum(1 - c * c, 1e-6)
    return (a - c * b) / k, (b - c * a) / k, gi, gj, a, b


def _share_edges(M: _Mesh, prims, label, edges, tol):
    """Give every vertex near an edge to the face it belongs to, or to the round between them: label, round index."""
    rounded = np.full(len(M.V), -1)
    twice = np.zeros(len(M.V), bool)
    for turn in range(3):                                            # a corner of three faces settles in the later turns
        for n, e in enumerate(edges):
            z = e.zone[np.isin(label[e.zone], (e.i, e.j, -1))]
            al, be, _, _, a, b = _corner_coordinates(e, prims, M.V[z])
            if e.r == 0:
                ok = np.abs(np.maximum(a, b)) <= tol
                label[z[ok]] = np.where(a > b, e.i, e.j)[ok]
                continue
            inside = (al > 0) & (be > 0)
            if turn == 2:
                twice[z[inside & (rounded[z] >= 0) & (rounded[z] != n)]] = True
                rounded[z[inside]] = n
            else:
                on = ~inside & (np.abs(np.maximum(a, b) - e.r) <= tol)
                label[z[on]] = np.where(a > b, e.i, e.j)[on]
    rounded[twice] = -1
    label[(rounded >= 0) | twice] = -1
    return label, rounded


def _face_labels(M: _Mesh, prims, label, sharp):
    """The primitive of each face, so that the border between two faces of a sharp edge runs along mesh edges and no
    triangle has all three corners on it."""
    L = label[M.F]
    fl = np.where((L[:, 0] == L[:, 1]) & (L[:, 1] == L[:, 2]), L[:, 0], -1)
    mixed = np.flatnonzero((fl < 0) & (L >= 0).all(1))
    C = M.V[M.F[mixed]].mean(1)
    for m, x in zip(mixed, C):
        k = int(L[m, 0])
        for o in L[m, 1:]:
            o = int(o)
            if o == k:
                continue
            s = sharp.get((min(k, o), max(k, o)))
            if s is None:
                k = -1
                break
            if s * prims[o].eval(x[None])[0][0] > s * prims[k].eval(x[None])[0][0]:
                k = o
        fl[m] = k
    _straighten(M, fl, sharp)
    return fl


def _straighten(M: _Mesh, fl, sharp):
    """Take the detours out of the border between two faces. Where a mesh edge joins two border vertices directly, the
    pocket (< POCKET triangles) between that chord and the border goes to the other side: on the exact edge line its
    triangles would all be drawn out flat."""
    A, B = M.EF[:, 0], M.EF[:, 1]
    order = np.argsort(M.EF.ravel(), kind="stable")                  # every face has three edges
    other = M.EF[:, ::-1].ravel()[order].reshape(-1, 3)

    def pocket(start, across):
        """Faces of start's side closed off by the chord, and the one label they border on (or None)."""
        seen, todo, beyond = {start}, [start], set()
        while todo:
            f = todo.pop()
            for x in map(int, other[f]):
                if f == start and x == across or x in seen:
                    continue
                if fl[x] != fl[start]:
                    beyond.add(int(fl[x]))
                    continue
                seen.add(x)
                todo.append(x)
                if len(seen) > POCKET or x == across:
                    return None, None
        return list(seen), beyond.pop() if len(beyond) == 1 else None

    for _ in range(20):
        cut = (fl[A] != fl[B]) & (fl[A] >= 0) & (fl[B] >= 0)
        on = np.zeros(len(M.V), bool)
        on[M.E[cut].ravel()] = True
        changed = False
        for e in np.flatnonzero(on[M.E].all(1) & (fl[A] == fl[B]) & (fl[A] >= 0)):
            f, g = int(A[e]), int(B[e])
            if fl[f] != fl[g] or not all((fl[M.inc[v].indices] != fl[f]).any() for v in M.E[e]):
                continue                                             # an earlier turn of this loop has solved it
            for x, y in ((f, g), (g, f)):
                faces, to = pocket(x, y)
                if faces and to is not None and (min(to, fl[f]), max(to, fl[f])) in sharp:
                    fl[faces] = to
                    changed = True
                    break
        if not changed:
            break


def _constraints(M: _Mesh, label, fl):
    """{sorted tuple of primitives: vertices that lie on all of them}."""
    f = np.flatnonzero(fl >= 0)
    n_p = int(max(fl.max(initial=-1), label.max(initial=-1))) + 1
    if n_p <= 0:
        return {}
    on = sp.coo_matrix((np.ones(3 * len(f), bool), (M.F[f].ravel(), np.repeat(fl[f], 3))), shape=(len(M.V), n_p)).tocsr()
    on.sum_duplicates()
    count = np.diff(on.indptr)
    out = {}
    single = label.copy()
    one = np.flatnonzero(count == 1)
    single[one] = on.indices[on.indptr[one]]
    single[count > 1] = -1
    for k in np.unique(single[single >= 0]):
        out[(int(k),)] = np.flatnonzero(single == k)
    many = {}
    for v in np.flatnonzero(count > 1):
        many.setdefault(tuple(sorted(int(x) for x in on.indices[on.indptr[v]:on.indptr[v + 1]])), []).append(v)
    out.update({k: np.array(v) for k, v in many.items()})
    return out


def _onto(prims, key, X, steps=5):
    """The nearest point on all primitives of `key` (their intersection), by Newton steps."""
    X = X.copy()
    if len(key) == 1:
        for _ in range(1 if prims[key[0]].kind == "plane" else 3):
            d, g = prims[key[0]].eval(X)
            X -= d[:, None] * g
        return X
    for _ in range(steps):
        ev = [prims[k].eval(X) for k in key]
        J = np.stack([g for _, g in ev], 1)
        d = np.stack([d for d, _ in ev], 1)
        X -= np.einsum("ijk,ik->ij", np.linalg.pinv(J, rcond=0.05), d)
    return X


def _onto_round(prims, e: _Edge, X):
    for _ in range(3):
        al, be, gi, gj, a, b = _corner_coordinates(e, prims, X)
        rad = np.sqrt(np.maximum(al * a + be * b, 1e-12))
        g = e.s * (al[:, None] * gi + be[:, None] * gj) / rad[:, None]
        X = X - (e.s * (rad - e.r))[:, None] * g
    return X


def _targets(M: _Mesh, prims, tol):
    """Positions on the primitives, constraint sets, vertices held, labels, sharp edges, edges, mesh edges along them."""
    label = _label(M, prims, tol)
    edges = _find_edges(M, prims, label)
    label, rounded = _share_edges(M, prims, label, edges, tol)
    sharp = {(e.i, e.j): e.s for e in edges if e.r == 0}
    fl = _face_labels(M, prims, label, sharp)
    sets = _constraints(M, label, fl)
    path = M.E[(fl[M.EF[:, 0]] != fl[M.EF[:, 1]]) & (fl[M.EF] >= 0).all(1)]
    X = M.V.copy()
    held = np.zeros(len(X), bool)
    for key, v in sets.items():
        Y = _onto(prims, key, X[v])
        off = np.max([np.abs(prims[k].eval(X[v])[0]) for k in key], axis=0)
        ok = (off <= tol) & (np.linalg.norm(Y - X[v], axis=1) <= tol + (M.h if len(key) > 1 else 0))
        X[v[ok]] = Y[ok]
        held[v[ok]] = True
        sets[key] = v[ok]
    for n, e in enumerate(edges):
        v = np.flatnonzero(rounded == n)
        if len(v):
            Y = _onto_round(prims, e, X[v])
            ok = np.linalg.norm(Y - X[v], axis=1) <= tol
            X[v[ok]] = Y[ok]
            held[v[ok]] = True
    return X, sets, held, label, sharp, edges, path


def _blend(M: _Mesh, prims, X, held, label, sharp):
    """Fade the moves out towards free surface, and even them out where two primitives run into each other flat."""
    D = X - M.V
    rim = ~held & M.grow(held)
    v = np.flatnonzero(held)
    w = np.zeros(len(X))
    w[v] = 1.0
    if rim.any():
        d, _ = _query(cKDTree(M.V[rim]), M.V[v], distance_upper_bound=BLEND_MM)
        w[v] = _smoothstep(np.where(np.isfinite(d), d, BLEND_MM) / BLEND_MM)
        G = np.zeros_like(X)                                         # does the free side carry on in the same direction?
        for k in np.unique(label[v][label[v] >= 0]):
            i = v[label[v] == k]
            G[i] = prims[k].eval(X[i])[1]
        g = _norm(M.W[rim] @ G)
        on = np.flatnonzero(rim)[np.einsum("ij,ij->i", g, M.N[rim]) > math.cos(math.radians(NORMAL_DEG))]
        size = np.linalg.norm(D[v], axis=1)
        reach = 2 * size.max(initial=0) / SLOPE + BLEND_MM
        if len(on):
            d, _ = _query(cKDTree(M.V[on]), M.V[v], distance_upper_bound=reach)
            d = np.where(np.isfinite(d), d, reach)
            cap = SLOPE * d * d / (d + BLEND_MM)
            t = np.maximum(size, 1e-12)
            w[v] = np.minimum(w[v], np.where(size <= cap / 2, 1.0, cap / t * (1 - np.minimum(cap / (4 * t), 0.5))))
    D *= w[:, None]
    a, b = label[M.E[:, 0]], label[M.E[:, 1]]
    flat = np.flatnonzero((a >= 0) & (b >= 0) & (a != b))
    flat = [e for e in flat if (min(a[e], b[e]), max(a[e], b[e])) not in sharp]
    soft = np.zeros(len(X), bool)
    if flat:
        soft[M.E[flat].ravel()] = True
        soft = M.grow(soft, M.rings(BLEND_MM)) & held
        around = M.mean[np.flatnonzero(soft)]
        for _ in range(M.rings(BLEND_MM / 2) ** 2):
            D[soft] = 0.5 * D[soft] + 0.5 * (around @ D)
    return M.V + D, (w == 1) & ~soft


def _relax(M: _Mesh, prims, X, sets, path, exact, tol):
    """Even out the triangles beside the sharp edges: vertices slide on their own primitive or edge line only."""
    lines = {k: v[exact[v]] for k, v in sets.items() if len(k) == 2}
    if not sum(map(len, lines.values())):
        return X
    seed = np.zeros(len(X), bool)
    for v in lines.values():
        seed[v] = True
    zone = M.grow(seed, 5)
    along = sp.coo_matrix((np.ones(2 * len(path)), (path.ravel(), path[:, ::-1].ravel())), shape=M.W.shape).tocsr()
    jobs = []
    for key, v in sets.items():
        v = v[exact[v] & zone[v]]
        if len(key) > 2 or not len(v):
            continue
        A = (along if len(key) == 2 else M.W)[v]
        n = np.asarray(A.sum(1)).ravel()
        ok = n == 2 if len(key) == 2 else n > 0
        jobs.append((key, v[ok], sp.diags(1 / n[ok]) @ A[ok]))
    cap = tol + M.h
    for _ in range(RELAX_ITERS):
        for key, v, A in jobs:
            Y = _onto(prims, key, 0.5 * X[v] + 0.5 * (A @ X), steps=2)
            ok = np.linalg.norm(Y - M.V[v], axis=1) <= cap
            X[v[ok]] = Y[ok]
    return X


# ---------------------------------------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------------------------------------

def _inverted(M: _Mesh, X):
    """Faces turned over or flattened to nothing by the move (faces already so in the body do not count)."""
    ref = M.N[M.F].sum(1)
    n = M.face_vectors(X)
    small = 1e-6 * M.h ** 2
    bad = np.einsum("ij,ij->i", n, ref) <= small * np.linalg.norm(ref, axis=1)
    return bad & (np.einsum("ij,ij->i", M.fn, ref) > small * np.linalg.norm(ref, axis=1))


@nb.njit(cache=True)
def _seg_tri(p, q, a, b, c):
    """The open segment pq passes through the triangle abc (touching or lying in its plane does not count)."""
    n = np.cross(b - a, c - a)
    l = math.sqrt((n * n).sum())
    if l < 1e-14:
        return False
    dp, dq = ((p - a) * n).sum() / l, ((q - a) * n).sum() / l
    if not ((dp > 1e-6 and dq < -1e-6) or (dp < -1e-6 and dq > 1e-6)):
        return False
    x = p + dp / (dp - dq) * (q - p)
    return ((np.cross(b - a, x - a) * n).sum() > 0 and (np.cross(c - b, x - b) * n).sum() > 0
            and (np.cross(a - c, x - c) * n).sum() > 0)


@nb.njit(cache=True)
def _cross_pair(X, f, g):
    shared = 0
    for i in range(3):
        for j in range(3):
            shared += f[i] == g[j]
    if shared >= 2:
        return False
    for s, t in ((f, g), (g, f)):
        for i in range(3):
            u, v = s[i], s[(i + 1) % 3]
            if u == t[0] or u == t[1] or u == t[2] or v == t[0] or v == t[1] or v == t[2]:
                continue
            if _seg_tri(X[u], X[v], X[t[0]], X[t[1]], X[t[2]]):
                return True
    return False


@nb.njit(cache=True)
def _cells_of(lo, hi, dims, count_only, cell, face):
    n = 0
    for f in range(len(lo)):
        for x in range(lo[f, 0], hi[f, 0] + 1):
            for y in range(lo[f, 1], hi[f, 1] + 1):
                for z in range(lo[f, 2], hi[f, 2] + 1):
                    if not count_only:
                        cell[n] = (x * dims[1] + y) * dims[2] + z
                        face[n] = f
                    n += 1
    return n


@nb.njit(cache=True, parallel=True)
def _cross_faces(X, F, V0, cell, face, starts, moved):
    """Per face: it crosses another face now and that pair did not cross before the move."""
    bad = np.zeros(len(F), np.uint8)
    for c in nb.prange(len(starts) - 1):
        for i in range(starts[c], starts[c + 1]):
            f = face[i]
            for j in range(i + 1, starts[c + 1]):
                g = face[j]
                if not (moved[f] or moved[g]) or (bad[f] and bad[g]):
                    continue
                skip = False
                for k in range(3):
                    a = max(min(X[F[f, 0], k], X[F[f, 1], k], X[F[f, 2], k]),
                            min(X[F[g, 0], k], X[F[g, 1], k], X[F[g, 2], k]))
                    b = min(max(X[F[f, 0], k], X[F[f, 1], k], X[F[f, 2], k]),
                            max(X[F[g, 0], k], X[F[g, 1], k], X[F[g, 2], k]))
                    if a > b:
                        skip = True
                        break
                if skip:
                    continue
                if _cross_pair(X, F[f], F[g]) and not _cross_pair(V0, F[f], F[g]):
                    bad[f] = 1
                    bad[g] = 1
    return bad


def _crossing(M: _Mesh, X):
    """Faces that cross another face because of the move (exact triangle tests on a grid)."""
    touched = (X != M.V).any(1)
    moved = touched[M.F].any(1)
    out = np.zeros(len(M.F), bool)
    if not moved.any():
        return out
    T = X[M.F]
    lo, hi = T.min(1), T.max(1)
    sub = np.flatnonzero(((hi >= lo[moved].min(0)) & (lo <= hi[moved].max(0))).all(1))
    size = max(3 * M.h, float((hi - lo).max()) / 8)
    o = lo.min(0)
    a, b = ((lo[sub] - o) / size).astype(np.int64), ((hi[sub] - o) / size).astype(np.int64)
    dims = b.max(0) + 1
    n = _cells_of(a, b, dims, True, np.zeros(1, np.int64), np.zeros(1, np.int64))
    cell, face = np.empty(n, np.int64), np.empty(n, np.int64)
    _cells_of(a, b, dims, False, cell, face)
    order = np.argsort(cell, kind="stable")
    cell, face = cell[order], sub[face[order]]
    starts = np.r_[0, np.flatnonzero(np.diff(cell)) + 1, n]
    return _cross_faces(X, M.F, M.V, cell, face, starts, moved).astype(bool)


def _revert(M: _Mesh, X, find):
    """Put the vertices of offending faces back, in growing rings, until none is left."""
    back = np.zeros(len(X), bool)
    for it in range(REVERT_ROUNDS + 1):
        bad = find(M, X)
        if not bad.any():
            break
        v = np.zeros(len(X), bool)
        v[M.F[bad].ravel()] = True
        if it == REVERT_ROUNDS:                                      # the whole move: the body itself is always valid
            v[:] = True
        elif it > 1:
            v = M.grow(v, min(it - 1, 6))
        v &= (X != M.V).any(1)
        X[v] = M.V[v]
        back |= v
    return X, back


# ---------------------------------------------------------------------------------------------------------

def _checked(mesh, part):
    if not isinstance(mesh, trimesh.Trimesh):
        _fail(f"expected a trimesh.Trimesh, got {type(mesh).__name__}", part)
    if len(mesh.faces) < 4:
        _fail(f"the mesh has {len(mesh.faces)} faces", part)
    if not np.isfinite(mesh.vertices).all():
        _fail(f"{int((~np.isfinite(mesh.vertices)).any(1).sum())} vertices are not finite", part)
    if not mesh.area > 0:
        _fail("the mesh has no area", part)


def snap(body: trimesh.Trimesh, sketch: trimesh.Trimesh, tol_mm: float = TOL_MM) -> tuple[trimesh.Trimesh, dict]:
    """Move the body's vertices onto the planes and surfaces of revolution of the sketch (module docstring).

    body: closed fine mesh close to the sketch; sketch: the AI mesh in the same mm frame. Returns the snapped mesh (same
    faces) and {primitives: [{type, params, area_mm2, rms_mm, vertices}], edges, moved_vertices, max_move_mm,
    reverted_vertices, seconds}. rms_mm is the scatter of the sketch around the primitive. vertices counts those
    exactly on it: 0 where the primitive was found but its surface carries detail and was left alone. A move across a face is at
    most tol_mm; a vertex drawn into a sharp edge may also slide along by one mesh edge."""
    t0 = time.time()
    _checked(body, "body")
    _checked(sketch, "sketch")
    if not 0 < tol_mm <= 0.5:
        _fail(f"tol_mm {tol_mm} is outside 0..0.5")
    M = _Mesh(body)
    gap = np.abs(body.bounds - sketch.bounds).max()
    if gap > 0.25 * float(sketch.extents.max()):
        _fail(f"body and sketch are not in one frame: their boxes differ by {gap:.2f} mm")
    prims = find_primitives(sketch)
    X, back, edges = M.V, np.zeros(len(M.V), bool), []
    if prims:
        X, sets, held, label, sharp, edges, path = _targets(M, prims, tol_mm)
        X, exact = _blend(M, prims, X, held, label, sharp)
        X = _relax(M, prims, X, sets, path, exact, tol_mm)
        X, b1 = _revert(M, X, _inverted)
        X, b2 = _revert(M, X, lambda m, x: _crossing(m, x) | _inverted(m, x))
        back = b1 | b2
        for key, v in sets.items():
            for k in key:
                prims[k].vertices += int((exact[v] & ~back[v]).sum())
    out = trimesh.Trimesh(X, M.F, process=False)
    move = np.linalg.norm(X - M.V, axis=1)
    return out, {
        "primitives": [{"type": p.kind, "params": p.params, "area_mm2": round(p.area, 2), "rms_mm": round(p.rms, 4),
                        "vertices": p.vertices} for p in prims],
        "edges": [{"between": [e.i, e.j], "round_mm": round(e.r, 3), "convex": e.s > 0} for e in edges],
        "moved_vertices": int((move > 0).sum()), "max_move_mm": round(float(move.max(initial=0.0)), 4),
        "reverted_vertices": int(back.sum()), "seconds": round(time.time() - t0, 1)}
