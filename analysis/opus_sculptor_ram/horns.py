"""Each horn as a body in space: a curve with an oval section, fitted to both its edges in three photos at once. Writes horns.json.

    ../../.venv/bin/python horns.py folder_of_photos
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

import cams
import traces

HERE = Path(__file__).parent
K, N = 10, 160
FIRST = [(5.3, 6, -2), (8, 6.3, -4.5), (11, 4, -7.5), (12.2, 0, -9.5), (12.2, -4, -9), (11.7, -8, -6.5), (10.8, -10, -2), (9.8, -12, 4), (9.7, -13.4, 9.2)]


def dense(p, step):
    p = np.asarray(p, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    q = CubicSpline(t, p)(np.linspace(0, t[-1], max(int(t[-1] / step), 3)))
    return q


def body(x):
    """Centre line, two section axes and half widths at N places."""
    x = x.reshape(K, 6)
    e, t = np.linspace(0, 1, K), np.linspace(0, 1, N)
    c, w = CubicSpline(e, x[:, :3])(t), CubicSpline(e, x[:, 3:])(t)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.cross(d, [1., 0, 0])                        # the horn winds round the x axis: one axis of the section lies along x
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    out = np.cross(side, d)
    a = w[:, 2:]
    n1, n2 = np.cos(a) * out + np.sin(a) * side, -np.sin(a) * out + np.cos(a) * side
    return c, d, n1, n2, np.exp(w[:, 0]), np.exp(w[:, 1])


def edges(x, cam):
    c, d, n1, n2, a, b = body(x)
    see = c - cam.eye
    u = np.cross(d, see)
    u /= np.linalg.norm(u, axis=1, keepdims=True)         # across the horn, seen from this camera
    r = np.sqrt((a * (u * n1).sum(1)) ** 2 + (b * (u * n2).sum(1)) ** 2)[:, None]
    return cam.project(c + u * r)[0], cam.project(c - u * r)[0]


def fit(sign, folder, c, x0=None):
    seen = []
    for v, (outer, inner) in traces.HORN[sign].items():
        m = traces.mask(v, folder)
        rim = np.argwhere(m ^ nd.binary_erosion(m))[:, ::-1]
        tree, k = cKDTree(rim), 1.107 if v == 'Q' else 1.
        for s, part in enumerate((outer, inner)):
            for p in part:
                q = dense(traces.full(v, p), 14 * k)
                far, i = tree.query(q)
                near = far < 14 * k
                q[near] = rim[i[near]]                      # read by eye, laid exactly by the gold's own edge
                seen.append((v, s, q, 57. if v == 'Q' else 39.))
    p = dense(np.array(FIRST) * ([1, 1, 1] if sign == '+' else [-1, 1, 1]), .1)
    p = p[np.linspace(0, len(p) - 1, K).astype(int)]
    w = np.interp(np.linspace(0, 1, K), [0, .3, .7, 1], [2.4, 2.4, 2.0, .6])
    if x0 is None:
        x0 = np.column_stack([p, np.log(w), np.log(w), np.zeros(K)]).ravel()
    flip = {}
    for v in 'F' + ('L' if sign == '+' else 'R') + 'Q':
        e = edges(x0, c[v])
        q = [z for z in seen if z[0] == v and z[1] == 0][0][2]
        mid = [np.min(np.linalg.norm(q[len(q) // 2] - a, axis=1)) for a in e]
        flip[v] = int(mid[1] < mid[0])                   # which of the two edges is the outer one

    def miss(x, whole=False):
        r = []
        for v, s, q, k in seen:
            e = edges(x, c[v])[s ^ flip[v]]
            a, b = e[:-1], np.diff(e, axis=0)
            t = np.clip(((q[:, None] - a) * b).sum(-1) / np.maximum((b * b).sum(-1), 1e-9), 0, 1)
            g = np.linalg.norm(q[:, None] - a - t[..., None] * b, axis=-1)
            r.append(g.min(1) / k)
        if whole:
            return [(v, 'inner' if s else 'outer', g) for (v, s, *_), g in zip(seen, r)]
        y = x.reshape(K, 6)
        bend = np.diff(y, 2, axis=0) * [.09, .09, .09, 2., 2., 1.2]
        return np.r_[np.concatenate(r), bend.ravel(), (y[:, 3] - y[:, 4]) * 2., ((y[:-2, 3:5] - np.log([[2.8], [2.8], [2.8], [2.6], [2.45], [2.4], [2.4], [2.3]])) * [[2.5], [1.5], [1.], [4.], [4.], [2.], [.5], [.1]]).ravel(), y[:, 5] * .4, (y[0, :3] - np.array([4.9, 3., .6]) * [1 if sign == '+' else -1, 1, 1]) * .5, (np.linalg.norm(np.diff(y[:, :3], axis=0), axis=1) - np.linalg.norm(np.diff(y[:, :3], axis=0), axis=1).mean()) * .4]
    o = least_squares(miss, x0, loss='soft_l1', f_scale=.15, max_nfev=80)
    return o.x, miss(o.x, True)


if __name__ == '__main__':
    c, out = cams.load(), {}
    for sign in '+-':
        start = None if sign == '+' else (np.array(out['+']).reshape(K, 6) * [-1, 1, 1, 1, 1, -1]).ravel()
        x, r = fit(sign, sys.argv[1], c, start)
        out[sign] = x.tolist()
        for v, s, g in r:
            print(sign, v, s, f'median {np.median(g):.2f}  worst {g.max():.2f} mm')
        y = x.reshape(K, 6).copy()
        y[:, 3:5] = np.exp(y[:, 3:5])
        print(np.round(y, 1))
    (HERE / 'horns.json').write_text(json.dumps(out))
