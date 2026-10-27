"""SurfaceRegion.project for every vertex of a patch, compiled (numba, parallel; #361).

The same fit as surface_pave.SurfaceRegion.project, step by step: the samples within `smooth` of the centre (those
whose normals agree with the hint), their mean normal as the local frame, a weighted quadric z = f(x, y) fitted by
4 Tukey-reweighted least squares, the foot point and normal, then a second pass centred on the foot. The only
numerical differences are the summation order and solving the 6 x 6 normal equations instead of lstsq, a rounding
difference of ~1e-9 um on the 1.35 M-face CB04 patch (engine/test_surface_pave_batch.py). An item whose normal
matrix is ill conditioned (cond >= 1e8, where the two solutions could differ) is flagged and re-projected by
SurfaceRegion.project itself.

Neighbour search: a uniform grid of cell `smooth` over the region samples (27 cells per query), so a 600 k-vertex
patch needs no Python lists. numba is a dependency of cadquery; without it surface_pave falls back to its numpy
batch.
"""
from __future__ import annotations

import math

import numpy as np

try:
    import numba as nb
except ImportError:  # pragma: no cover - cadquery brings numba
    nb = None

COND_MAX = 1e8


def available() -> bool:
    return nb is not None


def grid(pts: np.ndarray, cell: float):
    """Samples bucketed into cubic cells: (origin, dims, order, starts) with the samples of cell c at
    order[starts[c]:starts[c + 1]]."""
    lo = pts.min(0) - 1e-9
    ijk = np.floor((pts - lo) / cell).astype(np.int64)
    dims = ijk.max(0) + 1
    key = (ijk[:, 0] * dims[1] + ijk[:, 1]) * dims[2] + ijk[:, 2]
    order = np.argsort(key, kind="stable")
    starts = np.searchsorted(key[order], np.arange(dims.prod() + 1))
    return lo, dims, order.astype(np.int64), starts.astype(np.int64)


if nb is not None:
    @nb.njit(cache=True, fastmath=False)
    def _median(a):
        return np.median(a)

    @nb.njit(cache=True, fastmath=False)
    def _fit_one(q, h, hinted, pts, nrm, lo, dims, order, starts, cell, smooth, out):
        """One pass of SurfaceRegion.project at centre q. out = [foot(3), normal(3)]. Returns 0 ok, 1 off the
        region (project returns None), 2 ill conditioned (re-done by project)."""
        r2 = smooth * smooth
        ci = np.empty(3, np.int64)
        for k in range(3):
            ci[k] = int(math.floor((q[k] - lo[k]) / cell))
        # the ball, in one pass for the count, one to fill
        n_ball = 0
        n_keep = 0
        for pass_ in range(2):
            if pass_ == 1:
                if n_ball < 12 or n_keep < 12:
                    return 1
                X = np.empty((n_keep, 3))
                N = np.empty((n_keep, 3))
                n_keep = 0
            for dx in range(-1, 2):
                ix = ci[0] + dx
                if ix < 0 or ix >= dims[0]:
                    continue
                for dy in range(-1, 2):
                    iy = ci[1] + dy
                    if iy < 0 or iy >= dims[1]:
                        continue
                    for dz in range(-1, 2):
                        iz = ci[2] + dz
                        if iz < 0 or iz >= dims[2]:
                            continue
                        c = (ix * dims[1] + iy) * dims[2] + iz
                        for t in range(starts[c], starts[c + 1]):
                            s = order[t]
                            d0 = pts[s, 0] - q[0]
                            d1 = pts[s, 1] - q[1]
                            d2 = pts[s, 2] - q[2]
                            if d0 * d0 + d1 * d1 + d2 * d2 > r2:
                                continue
                            if pass_ == 0:
                                n_ball += 1
                            if hinted and nrm[s, 0] * h[0] + nrm[s, 1] * h[1] + nrm[s, 2] * h[2] <= 0.35:
                                continue
                            if pass_ == 1:
                                X[n_keep] = pts[s]
                                N[n_keep] = nrm[s]
                            n_keep += 1
        n = n_keep
        n0 = np.zeros(3)
        for i in range(n):
            n0 += N[i]
        n0 /= n
        ln = math.sqrt(n0[0] ** 2 + n0[1] ** 2 + n0[2] ** 2)
        if ln < 1e-6:
            return 1
        n0 /= ln
        ref = np.array([1.0, 0.0, 0.0]) if abs(n0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        e1 = np.cross(n0, ref)
        e1 /= math.sqrt(e1[0] ** 2 + e1[1] ** 2 + e1[2] ** 2)
        e2 = np.cross(n0, e1)
        x = np.empty(n)
        y = np.empty(n)
        z = np.empty(n)
        g = np.empty(n)
        s2 = (0.5 * smooth) ** 2
        for i in range(n):
            r0, r1, rr = X[i, 0] - q[0], X[i, 1] - q[1], X[i, 2] - q[2]
            x[i] = r0 * e1[0] + r1 * e1[1] + rr * e1[2]
            y[i] = r0 * e2[0] + r1 * e2[1] + rr * e2[2]
            z[i] = r0 * n0[0] + r1 * n0[1] + rr * n0[2]
            g[i] = math.exp(-(x[i] * x[i] + y[i] * y[i]) / s2)
        w = g.copy()
        a = np.empty(6)
        M = np.empty((6, 6))
        b = np.empty(6)
        coef = np.zeros(6)
        r = np.empty(n)
        for _it in range(4):
            M[:] = 0.0
            b[:] = 0.0
            for i in range(n):
                a[0] = 1.0
                a[1] = x[i]
                a[2] = y[i]
                a[3] = x[i] * x[i]
                a[4] = x[i] * y[i]
                a[5] = y[i] * y[i]
                wi = w[i]
                for k in range(6):
                    wa = wi * a[k]
                    b[k] += wa * z[i]
                    for m in range(k, 6):
                        M[k, m] += wa * a[m]
            for k in range(6):
                for m in range(k):
                    M[k, m] = M[m, k]
            if not np.isfinite(M).all() or np.linalg.cond(M) >= COND_MAX:
                return 2
            coef = np.linalg.solve(M, b)
            for i in range(n):
                r[i] = z[i] - (coef[0] + coef[1] * x[i] + coef[2] * y[i] + coef[3] * x[i] * x[i]
                               + coef[4] * x[i] * y[i] + coef[5] * y[i] * y[i])
            med = _median(r)
            mad = _median(np.abs(r - med))
            sc = max(0.04, 1.4826 * mad)
            for i in range(n):
                u = min(1.0, max(-1.0, r[i] / (4.0 * sc)))
                w[i] = g[i] * (1 - u * u) ** 2
        for k in range(3):
            out[k] = q[k] + coef[0] * n0[k]
            out[3 + k] = n0[k] - coef[1] * e1[k] - coef[2] * e2[k]
        ln = math.sqrt(out[3] ** 2 + out[4] ** 2 + out[5] ** 2)
        for k in range(3):
            out[3 + k] /= ln
        if out[3] * n0[0] + out[4] * n0[1] + out[5] * n0[2] < math.cos(math.radians(20)):
            for k in range(3):
                out[3 + k] = n0[k]
        return 0

    @nb.njit(parallel=True, cache=True, fastmath=False)
    def _project_all(Q, H, hinted, pts, nrm, lo, dims, order, starts, cell, smooth):
        """SurfaceRegion.project (both passes) for every row of Q. → (P, N, status): status 0 ok, 1 None,
        2 re-do with project."""
        n = len(Q)
        P = Q.copy()
        Nout = np.zeros((n, 3))
        st = np.zeros(n, np.int64)
        for i in nb.prange(n):
            q = Q[i].copy()
            h = H[i].copy()
            hint = hinted
            out = np.empty(6)
            for pas in range(2):
                code = _fit_one(q, h, hint, pts, nrm, lo, dims, order, starts, cell, smooth, out)
                if code != 0:
                    st[i] = code
                    break
                d = math.sqrt((out[0] - q[0]) ** 2 + (out[1] - q[1]) ** 2 + (out[2] - q[2]) ** 2)
                if d < 1e-4 or pas == 1:
                    P[i] = out[:3]
                    Nout[i] = out[3:]
                    break
                q = out[:3].copy()
                h = out[3:].copy()
                hint = True
        return P, Nout, st


def project_all(region, Q, hints=None):
    """(feet, normals, ok) of region.project for every row of Q; None when numba is missing."""
    if nb is None:
        return None
    Q = np.ascontiguousarray(Q, float).reshape(-1, 3)
    hinted = hints is not None
    H = np.ascontiguousarray(hints, float).reshape(-1, 3) if hinted else np.zeros_like(Q)
    g = getattr(region, "_grid", None)
    if g is None:
        g = region._grid = grid(region.rpts, region.smooth)
    lo, dims, order, starts = g
    P, N, st = _project_all(Q, H, hinted, np.ascontiguousarray(region.rpts), np.ascontiguousarray(region.rnrm),
                            lo, dims, order, starts, float(region.smooth), float(region.smooth))
    ok = st == 0
    for i in np.nonzero(st == 2)[0]:  # ill conditioned: the reference itself
        pr = region.project(Q[i], H[i] if hinted else None)
        if pr is not None:
            P[i], N[i], ok[i] = pr[0], pr[1], True
    return P, N, ok
