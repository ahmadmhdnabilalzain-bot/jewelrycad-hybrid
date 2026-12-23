"""The inner loops of finish_surface, compiled: one point against its neighbours, for hundreds of thousands of points.

The same arithmetic as the numpy lines they replaced (finish_surface.quadric_fit, _spread and the base normal of
heights), point by point, so nothing of n x k x 6 is laid out in memory. They let go of the GIL and share nothing: call
them from as many threads as there are cores, each with its own points. test_finish_kernels.py holds the numpy lines and
compares.
"""
from __future__ import annotations

import numba as nb
import numpy as np

RIDGE = 1e-9            # on the diagonal of the normal equations: a point with too few neighbours still solves
TUKEY = 4.685


@nb.njit(nogil=True, cache=True)
def _solve6(a, b):
    """a x = b by elimination with partial pivoting; both are overwritten, x is left in b."""
    for c in range(6):
        p = c
        for r in range(c + 1, 6):
            if abs(a[r, c]) > abs(a[p, c]):
                p = r
        if p != c:
            for j in range(c, 6):
                a[c, j], a[p, j] = a[p, j], a[c, j]
            b[c], b[p] = b[p], b[c]
        for r in range(c + 1, 6):
            f = a[r, c] / a[c, c]
            for j in range(c + 1, 6):
                a[r, j] -= f * a[c, j]
            b[r] -= f * b[c]
    for c in range(5, -1, -1):
        for j in range(c + 1, 6):
            b[c] -= a[c, j] * b[j]
        b[c] /= a[c, c]


@nb.njit(nogil=True, cache=True)
def fit(q, qn, u, v, P, N, idx, ok, robust, same_side):
    """h = a + bu + cv + du² + euv + fv² round each q, in the frame (u, v, qn), over its neighbours that are ok and
    whose normal agrees (dot > same_side), with `robust` Tukey passes. Returns (coefficients, residuals, weights).
    A pass scales by the median residual only where every neighbour counts, else by 1 mm: the house bounds of
    finish_surface were calibrated with that."""
    n, k = idx.shape
    coef, res, w = np.empty((n, 6)), np.empty((n, k)), np.empty((n, k))
    row, h, ata, atb = np.empty((k, 6)), np.empty(k), np.empty((6, 6)), np.empty(6)
    for i in range(n):
        every = True
        for j in range(k):
            t = idx[i, j]
            dx, dy, dz = P[t, 0] - q[i, 0], P[t, 1] - q[i, 1], P[t, 2] - q[i, 2]
            x = dx * u[i, 0] + dy * u[i, 1] + dz * u[i, 2]
            y = dx * v[i, 0] + dy * v[i, 1] + dz * v[i, 2]
            h[j] = dx * qn[i, 0] + dy * qn[i, 1] + dz * qn[i, 2]
            row[j, 0], row[j, 1], row[j, 2], row[j, 3], row[j, 4], row[j, 5] = 1.0, x, y, x * x, x * y, y * y
            same = N[t, 0] * qn[i, 0] + N[t, 1] * qn[i, 1] + N[t, 2] * qn[i, 2] > same_side
            w[i, j] = 1.0 if ok[i, j] and same else 0.0
            every &= w[i, j] > 0
        for it in range(robust + 1):
            ata[:] = 0.0
            atb[:] = 0.0
            for j in range(k):
                if w[i, j] == 0.0:
                    continue
                for a in range(6):
                    s = w[i, j] * row[j, a]
                    atb[a] += s * h[j]
                    for b in range(a, 6):
                        ata[a, b] += s * row[j, b]
            for a in range(6):
                for b in range(a):
                    ata[a, b] = ata[b, a]
                ata[a, a] += RIDGE
            _solve6(ata, atb)
            coef[i] = atb
            for j in range(k):
                fitted = 0.0
                for a in range(6):
                    fitted += row[j, a] * atb[a]
                res[i, j] = h[j] - fitted
            if it < robust:
                c = TUKEY * ((1.4826 * np.median(np.abs(res[i])) if every else 1.0) + 1e-6)
                for j in range(k):
                    if w[i, j] > 0:
                        w[i, j] = max(1 - (res[i, j] / c) ** 2, 0.0) ** 2
                    every &= w[i, j] > 0
    return coef, res, w


@nb.njit(nogil=True, cache=True)
def mean_normal(qn, N, idx, ok):
    """The mean normal of the neighbours on the point's own side (dot > 0), unit length; the point's own without any."""
    out = np.empty_like(qn)
    for i in range(len(idx)):
        x, y, z = 1e-9 * qn[i, 0], 1e-9 * qn[i, 1], 1e-9 * qn[i, 2]
        for j in range(idx.shape[1]):
            t = idx[i, j]
            if ok[i, j] and N[t, 0] * qn[i, 0] + N[t, 1] * qn[i, 1] + N[t, 2] * qn[i, 2] > 0.0:
                x, y, z = x + N[t, 0], y + N[t, 1], z + N[t, 2]
        size = np.sqrt(x * x + y * y + z * z)
        out[i, 0], out[i, 1], out[i, 2] = x / size, y / size, z / size
    return out


@nb.njit(nogil=True, cache=True)
def least_dot(qn, N, idx, ok):
    """The smallest dot product of each normal with its neighbours on the same skin (dot > -0.5); 1 without any."""
    out = np.ones(len(idx))
    for i in range(len(idx)):
        for j in range(idx.shape[1]):
            t = idx[i, j]
            if ok[i, j]:
                d = N[t, 0] * qn[i, 0] + N[t, 1] * qn[i, 1] + N[t, 2] * qn[i, 2]
                if -0.5 < d < out[i]:
                    out[i] = d
    return out
