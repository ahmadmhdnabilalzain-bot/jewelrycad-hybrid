"""Does the chain melt edges? Known edges (turned 20 degrees off the grid) sent through each step; the radius that comes out, mm.

    ../../.venv/bin/python checks/edges.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from clay import BAND, Clay  # noqa: E402

A = np.radians(20)
U, V = np.array([np.cos(A), np.sin(A), 0]), np.array([-np.sin(A), np.cos(A), 0])


def half(c, n, r=0.):
    """Everything behind a plane through 0 (n outward), or a square corner of two planes with its edge rounded to r."""
    cut, g = c.region(c.lo, c.lo + c.shape * c.step)
    n = np.atleast_2d(n)
    q = g @ n.T + r
    d = q[..., 0] - r if len(n) == 1 else np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    return cut, np.clip(d, -BAND, BAND).astype(np.float32)


def radius(c, blur, hollow=False):
    """From the gap between the ideal sharp corner and the skin along the diagonal: gap = r (sqrt 2 - 1); turn = mm in which 80 % of the turn happens."""
    v, _, n = c.mesh(blur)
    k = (np.abs(v[:, 2]) < .5) & (np.hypot(v @ U, v @ V) < 2)
    v, n = v[k], n[k]
    d = (U + V) / 2 ** .5
    near = np.abs(v @ (U - V)) < .12
    gap = (v[near] @ d).mean() * (1 if hollow else -1)
    a = np.degrees(np.arctan2(n @ V, n @ U))
    s = v @ (V - U) / 2 ** .5 * 2 ** .5                     # along the skin, near enough
    o = np.argsort(s)
    a = np.convolve(a[o], np.ones(15) / 15, 'same')[15:-15]
    s = s[o][15:-15]
    lo, hi = np.percentile(a, 2), np.percentile(a, 98)
    i = s[(np.abs(a - lo) > .1 * (hi - lo)) & (np.abs(a - hi) > .1 * (hi - lo))]
    return gap / (2 ** .5 - 1), np.percentile(i, 97) - np.percentile(i, 3)


def new(step):
    return Clay((-3, -3, -1.5), (3, 3, 1.5), step)


for step in (.1, .05):
    for r in (0., .3):
        for blur in (.001, .05, .07, .14):
            c = new(step)
            c.f[half(c, [U, V], r)[0]] = half(c, [U, V], r)[1]
            print(f'cells {step}  edge laid at {r}  mesh blur {blur}:  comes out radius %.2f, turn over %.2f mm' % radius(c, blur))
for soft in (.05, .15, .3, .5):
    c = new(.1)
    c.f[:] = half(c, U)[1]
    c.cut(half(c, -V), soft)                               # a cut leaves an outer edge
    a = radius(c, .001), radius(c, .14)
    c = new(.1)
    c.f[:] = half(c, U)[1]
    c.add(half(c, V), soft)                                # a join leaves an inner corner
    b = radius(c, .001, True), radius(c, .14, True)
    print(f'soft {soft}:  cut edge radius %.2f, after mesh blur %.2f   joint radius %.2f, after mesh blur %.2f' % (a[0][0], a[1][0], b[0][0], b[1][0]))
