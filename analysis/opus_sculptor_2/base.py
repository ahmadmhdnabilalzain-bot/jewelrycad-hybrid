"""The head's plain envelope: a body whose outline lies on the traced outline in both photos. Folds are cut down from it.

    ../../.venv/bin/python base.py      # writes base.json (some 30 s)
"""
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

import cams
import traces

KEPT = Path(__file__).with_name('base.json')
AXIS_PX = [(508, 602), (600, 530), (680, 480), (770, 448), (880, 425), (960, 412), (1026, 402)]        # view 1, collar's rim to the snout's end
KNOTS = np.array([0, .1, .25, .42, .6, .76, .88, .96])
Z_MID = 1.3
CAP = .26                                                    # share of the length over which the end closes


def head_cams():
    """The two cameras, view 2's turned and moved a little so that the left head's own places meet."""
    a, b = cams.cameras()
    pairs = [v for k, v in cams.PAIRS.items() if 'ball' not in k]
    pa, pb = (np.array([v[i] for v in pairs], float) for i in (0, 1))

    def moved(x):
        R = Rotation.from_rotvec(x[:3]).as_matrix()
        c = b.R @ [-10, 30, 1.3] + b.t
        return cams.Cam(R @ b.R, R @ (b.t - c) + c + x[3:], b.f, b.c)

    def off(x):
        (oa, da), (ob, db) = a.rays(pa), moved(x).rays(pb)
        n = np.cross(da, db)
        return np.r_[((ob - oa) * n).sum(1) / np.linalg.norm(n, axis=1) / .08, x[:3] / .02, x[3:] / .3]
    return a, moved(least_squares(off, np.zeros(6)).x)


def axis(a):
    o, d = a.rays(np.array(AXIS_PX, float))
    p = o + d * ((Z_MID - o[2]) / d[:, 2])[:, None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return CubicSpline(s / s[-1], p[:, :2]), s[-1]


def body(line, x, n=80, m=96, us=None, phis=None):
    """x: up, down, +Z, -Z half widths at KNOTS and two section exponents. Returns points (n, m, 3)."""
    k = len(KNOTS)
    q = np.linspace(0, 1, n) if us is None else us
    s = 1 - (1 - q) ** 1.5                                   # closer rings at the round end
    phi = np.linspace(0, 2 * np.pi, m, endpoint=False) if phis is None else phis
    fine = np.linspace(0, KNOTS[-1], 200)
    up, down, plus, minus = (np.interp(np.minimum(s, KNOTS[-1]), fine, gaussian_filter1d(PchipInterpolator(KNOTS, x[i * k:(i + 1) * k])(fine), 9, mode='nearest'))
                             for i in range(4))
    e = np.clip((s - 1 + CAP) / CAP, 0, 1)
    close = (1 - e ** 2.3) ** (1 / 2.3)
    c, t = line(s), line(s, 1)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    out = np.stack([-t[:, 1], t[:, 0]], 1)
    ca, sa = np.cos(phi)[None], np.sin(phi)[None]
    A = np.where(ca > 0, up[:, None], down[:, None])
    B = np.where(sa > 0, plus[:, None], minus[:, None])
    p = np.where(ca > 0, x[4 * k], x[4 * k + 1])
    r = (np.abs(ca / A) ** p + np.abs(sa / B) ** p) ** (-1 / p) * close[:, None]
    return np.concatenate([c[:, None] + out[:, None] * (r * ca)[..., None], Z_MID + (r * sa)[..., None]], -1)


def contour(points):
    p = np.asarray(points, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    e = np.linspace(0, s[-1], int(s[-1] / 12))
    q = np.stack([np.interp(e, s, p[:, i]) for i in (0, 1)], 1)
    t = np.gradient(q, axis=0)
    return q, np.stack([t[:, 1], -t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)


def outlines():
    """(view, places, ways out). Tops run left to right: out is up; the lower ones are turned."""
    out = []
    for v, o, w in (('A', traces.OUTLINE_A, 1), ('A', traces.JAW_A, -1), ('B', traces.OUTLINE_B, 1), ('B', traces.UNDER_B[::-1], -1)):
        q, n = contour(o)
        out.append((v, q, n * w))
    return out


def reach(px, q, n, near=7.):
    """How far the body's picture reaches past each place of the outline, px."""
    d = px[None] - q[:, None]
    along = np.abs(d[..., 0] * n[:, None, 1] - d[..., 1] * n[:, None, 0])
    r = (d * n[:, None]).sum(-1) - (along / near) ** 2 * 1.5
    return np.where(along < 4 * near, r, -300).max(1)


def fit():
    a, b = head_cams()
    line, long = axis(a)
    outs = outlines()
    k = len(KNOTS)
    x0 = np.r_[[4.4, 4.6, 5.2, 5.6, 5.6, 4.8, 4.3, 4.], [4.4, 4.5, 4.8, 5., 5., 5., 5., 5.], np.full(k, 5.5), np.full(k, 5.5), 2.3, 2.3]
    mm = {'A': 1 / 25.5, 'B': 1 / 28.}

    def off(x, raw=False):
        p = body(line, x, 60, 72).reshape(-1, 3)
        res = [reach(c.project(p)[0], q, n) * mm[v] for v, q, n in outs for c in [a if v == 'A' else b]]
        if raw:
            return res
        rough = [np.diff(x[i * k:(i + 1) * k], 2) * .12 for i in range(4)]
        return np.concatenate(res + rough + [(x[4 * k:] - 2.35) * 3])
    got = least_squares(off, x0, loss='soft_l1', f_scale=.3, diff_step=1e-3, max_nfev=16)
    for (v, q, _), r in zip(outs, off(got.x, True)):
        print(v, len(q), 'outline places: median', np.median(abs(r)).round(3), 'worst', abs(r).max().round(2), 'mm at', q[abs(r).argmax()].round())
    print('length', long.round(2)); print(got.x[:-2].reshape(4, k).round(2), got.x[-2:].round(2))
    KEPT.write_text(json.dumps(got.x.tolist()))


if __name__ == '__main__':
    a, b = head_cams()
    cams.miss(a, b)
    fit()
