"""SurfaceRegion.project for every vertex of a patch, compiled (numba, parallel; #361).

The same fit as surface_pave.SurfaceRegion.project, step by step: the samples within `smooth` of the centre (those
whose normals agree with the hint), their mean normal as the local frame, a weighted quadric z = f(x, y) fitted by
4 Tukey-reweighted least squares, the foot point and normal, then a second pass centred on the foot. The only
numerical differences are the summation order and solving the 6 x 6 normal equations instead of lstsq, a rounding
difference of ~1e-9 um on the 1.35 M-face CB04 patch (engine/test_surface_pave_batch.py). An item whose normal
matrix is ill conditioned (cond >= 1e8, where the two solutions could differ) is flagged and re-projected by
SurfaceRegion.project itself.

Neighbour search: a uniform grid of cell `smooth` / 2 over the region samples (5^3 cells per query), so a 600 k-vertex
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
    def _select(a, k):
        """The k-th smallest value of a (reordered in place; Hoare quickselect)."""
        lo, hi = 0, len(a) - 1
        while lo < hi:
            piv = a[(lo + hi) // 2]
            i, j = lo, hi
            while i <= j:
                while a[i] < piv:
                    i += 1
                while a[j] > piv:
                    j -= 1
                if i <= j:
                    a[i], a[j] = a[j], a[i]
                    i += 1
                    j -= 1
            if k <= j:
                hi = j
            elif k >= i:
                lo = i
            else:
                break
        return a[k]

    @nb.njit(cache=True, fastmath=False)
    def _median_inplace(a):
        """np.median of a, exactly (a is reordered)."""
        n = len(a)
        hi = _select(a, n // 2)
        if n % 2:
            return hi
        lo = a[0]
        for i in range(n // 2):  # after the select, a[:n // 2] holds the n // 2 smallest values
            if a[i] > lo:
                lo = a[i]
        return 0.5 * (lo + hi)

    @nb.njit(cache=True, fastmath=False)
    def _fit_one(q, h, hinted, pts, nrm, lo, dims, order, starts, cell, smooth, out):  # noqa: C901
        """One pass of SurfaceRegion.project at centre q. out = [foot(3), normal(3)]. Returns 0 ok, 1 off the
        region (project returns None), 2 ill conditioned (re-done by project)."""
        r2 = smooth * smooth
        ci = np.empty(3, np.int64)
        for k in range(3):
            ci[k] = int(math.floor((q[k] - lo[k]) / cell))
        reach = int(math.ceil(smooth / cell))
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
            for dx in range(-reach, reach + 1):
                ix = ci[0] + dx
                if ix < 0 or ix >= dims[0]:
                    continue
                for dy in range(-reach, reach + 1):
                    iy = ci[1] + dy
                    if iy < 0 or iy >= dims[1]:
                        continue
                    for dz in range(-reach, reach + 1):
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
        M = np.empty((6, 6))
        b = np.empty(6)
        coef = np.zeros(6)
        r = np.empty(n)
        buf = np.empty(n)
        for _it in range(4):
            # the 15 weighted moments sum w x^i y^j (i + j <= 4) and the 6 right-hand sums: the normal matrix of
            # the basis 1, x, y, x², xy, y²
            m00 = m10 = m01 = m20 = m11 = m02 = m30 = m21 = m12 = m03 = m40 = m31 = m22 = m13 = m04 = 0.0
            b0 = b1 = b2 = b3 = b4 = b5 = 0.0
            for i in range(n):
                wi, xi, yi, zi = w[i], x[i], y[i], z[i]
                xx, xy, yy = xi * xi, xi * yi, yi * yi
                wx, wy, wxx, wxy, wyy = wi * xi, wi * yi, wi * xx, wi * xy, wi * yy
                m00 += wi
                m10 += wx
                m01 += wy
                m20 += wxx
                m11 += wxy
                m02 += wyy
                m30 += wxx * xi
                m21 += wxx * yi
                m12 += wyy * xi
                m03 += wyy * yi
                m40 += wxx * xx
                m31 += wxx * xy
                m22 += wxx * yy
                m13 += wyy * xy
                m04 += wyy * yy
                b0 += wi * zi
                b1 += wx * zi
                b2 += wy * zi
                b3 += wxx * zi
                b4 += wxy * zi
                b5 += wyy * zi
            M[0, 0], M[0, 1], M[0, 2], M[0, 3], M[0, 4], M[0, 5] = m00, m10, m01, m20, m11, m02
            M[1, 1], M[1, 2], M[1, 3], M[1, 4], M[1, 5] = m20, m11, m30, m21, m12
            M[2, 2], M[2, 3], M[2, 4], M[2, 5] = m02, m21, m12, m03
            M[3, 3], M[3, 4], M[3, 5] = m40, m31, m22
            M[4, 4], M[4, 5] = m22, m13
            M[5, 5] = m04
            for k in range(6):
                for mm in range(k):
                    M[k, mm] = M[mm, k]
            b[0], b[1], b[2], b[3], b[4], b[5] = b0, b1, b2, b3, b4, b5
            if not np.isfinite(M).all() or np.linalg.cond(M) >= COND_MAX:
                return 2
            coef = np.linalg.solve(M, b)
            c0, c1, c2, c3, c4, c5 = coef[0], coef[1], coef[2], coef[3], coef[4], coef[5]
            for i in range(n):
                xi, yi = x[i], y[i]
                r[i] = z[i] - (c0 + c1 * xi + c2 * yi + c3 * xi * xi + c4 * xi * yi + c5 * yi * yi)
            buf[:] = r
            med = _median_inplace(buf)
            for i in range(n):
                buf[i] = abs(r[i] - med)
            mad = _median_inplace(buf)
            sc = max(0.04, 1.4826 * mad)
            inv = 1.0 / (4.0 * sc)
            for i in range(n):
                u = min(1.0, max(-1.0, r[i] * inv))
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

    @nb.njit(cache=True, fastmath=False)
    def _project_pt(q0, h0, hinted, pts, nrm, lo, dims, order, starts, cell, smooth, res):
        """SurfaceRegion.project at q0, both passes, into res = [foot, normal]: 0 ok, 1 None, 2 re-do."""
        q = q0.copy()
        h = h0.copy()
        hint = hinted
        out = np.empty(6)
        for pas in range(2):
            code = _fit_one(q, h, hint, pts, nrm, lo, dims, order, starts, cell, smooth, out)
            if code != 0:
                return code
            d = math.sqrt((out[0] - q[0]) ** 2 + (out[1] - q[1]) ** 2 + (out[2] - q[2]) ** 2)
            if d < 1e-4 or pas == 1:
                res[:] = out
                return 0
            q = out[:3].copy()
            h = out[3:].copy()
            hint = True
        return 1

    @nb.njit(parallel=True, cache=True, fastmath=False)
    def _project_all(Q, H, hinted, pts, nrm, lo, dims, order, starts, cell, smooth):
        """SurfaceRegion.project (both passes) for every row of Q. → (P, N, status): status 0 ok, 1 None,
        2 re-do with project."""
        n = len(Q)
        P = Q.copy()
        Nout = np.zeros((n, 3))
        st = np.zeros(n, np.int64)
        for i in nb.prange(n):
            res = np.empty(6)
            st[i] = _project_pt(Q[i], H[i], hinted, pts, nrm, lo, dims, order, starts, cell, smooth, res)
            if st[i] == 0:
                P[i] = res[:3]
                Nout[i] = res[3:]
        return P, Nout, st


def _grid_of(region):
    cell = region.smooth / 2
    g = getattr(region, "_grid", None)
    if g is None:
        g = region._grid = grid(region.rpts, cell)
        region._rpts_c, region._rnrm_c = np.ascontiguousarray(region.rpts), np.ascontiguousarray(region.rnrm)
    return g, cell


def project_one(region, q, hint=None):
    """region.project(q, hint) compiled: (foot, normal), None (off the region), or False when the reference must
    decide (numba missing, or an ill-conditioned fit)."""
    if nb is None:
        return False
    (lo, dims, order, starts), cell = _grid_of(region)
    q = np.asarray(q, float).reshape(3)
    hinted = hint is not None
    h = np.asarray(hint, float).reshape(3) if hinted else np.zeros(3)
    res = np.empty(6)
    code = _project_pt(q, h, hinted, region._rpts_c, region._rnrm_c, lo, dims, order, starts, float(cell),
                       float(region.smooth), res)
    if code == 0:
        return res[:3].copy(), res[3:].copy()
    return None if code == 1 else False


def project_all(region, Q, hints=None):
    """(feet, normals, ok) of region.project for every row of Q; None when numba is missing."""
    if nb is None:
        return None
    Q = np.ascontiguousarray(Q, float).reshape(-1, 3)
    hinted = hints is not None
    H = np.ascontiguousarray(hints, float).reshape(-1, 3) if hinted else np.zeros_like(Q)
    (lo, dims, order, starts), cell = _grid_of(region)
    # prange gives each thread one contiguous block: shuffled (fixed seed), neighbouring vertices of similar cost
    # spread over all threads instead of leaving the ones with the cheap blocks idle
    perm = np.random.default_rng(0).permutation(len(Q))
    P, N, st = _project_all(Q[perm], H[perm], hinted, region._rpts_c, region._rnrm_c, lo, dims, order, starts,
                            float(cell), float(region.smooth))
    inv = np.empty_like(perm)
    inv[perm] = np.arange(len(perm))
    P, N, st = P[inv], N[inv], st[inv]
    ok = st == 0
    for i in np.nonzero(st == 2)[0]:  # ill conditioned: the reference itself
        pr = region._project_py(Q[i], H[i] if hinted else None)
        if pr is not None:
            P[i], N[i], ok[i] = pr[0], pr[1], True
    return P, N, ok
