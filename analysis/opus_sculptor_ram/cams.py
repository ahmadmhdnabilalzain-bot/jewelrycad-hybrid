"""The four cameras, fitted together to marks.py; the scale from the recorded width (36 mm, ear tip to ear tip). Writes cams.json.

    ../../.venv/bin/python cams.py          # fit, misses, and each mark's miss when it is left out of the fit
"""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from marks import MARKS, SIZE

HERE = Path(__file__).parent
W = 36.0
V = 'FLRQ'
START = {'F': [0, 0, 0], 'L': [0, -np.pi / 2, 0], 'R': [0, np.pi / 2, 0], 'Q': [0, -.6, 0]}


class Camera:
    """project(points mm) -> pixels, nearness (bigger is nearer); eye in mm."""
    def __init__(s, turn, shift, focal, size):
        s.R, s.t, s.f = Rotation.from_rotvec(turn).as_matrix(), np.asarray(shift, float), focal
        s.c = np.array(size) / 2
        s.eye = -s.R.T @ s.t

    def project(s, p):
        q = np.asarray(p) @ s.R.T + s.t                      # camera looks down -z
        return s.c + s.f * np.stack([q[..., 0], -q[..., 1]], -1) / -q[..., 2:], q[..., 2]

    def ray(s, px):
        d = np.column_stack([(np.asarray(px, float) - s.c) * [1, -1] / s.f, -np.ones(len(px))])
        d = d @ s.R
        return s.eye, d / np.linalg.norm(d, axis=1, keepdims=True)


def load():
    return {v: Camera(d['turn'], d['shift'], d['focal'], SIZE[v]) for v, d in json.loads((HERE / 'cams.json').read_text()).items()}


def fit(marks, x0=None):
    names = [n for n in marks if len(marks[n]) > 1]
    obs = [(i, v, marks[n][v]) for i, n in enumerate(names) for v in marks[n]]

    def unpack(x):
        f = {'F': x[0], 'L': x[0], 'R': x[0], 'Q': x[1]}
        c, k = {}, 2
        for v in V:
            c[v] = Camera(x[k:k + 3] if v != 'F' else x[k:k + 3] * 0, np.r_[x[k + 3:k + 5], -np.exp(x[k + 5])], np.exp(f[v]), SIZE[v])
            k += 6
        return c, x[k:].reshape(-1, 3)

    def miss(x):
        c, p = unpack(x)
        r = [(c[v].project(p[i])[0] - np.array(px)) / (37 if v != 'Q' else 52) for i, v, px in obs]
        a, b = names.index('ear tip +'), names.index('ear tip -')
        far = [.3 * (x[2 + 6 * i + 5] - np.log(500)) * .3 for i in range(4)]        # distance: weakly 500 mm, the marks decide
        return np.r_[np.ravel(r), (np.linalg.norm(p[a] - p[b]) - W) * 10, far, x[2:5], p.mean(0) * .01]
    if x0 is None:
        x0 = [np.log(37 * 500), np.log(52 * 500)]
        for v in V:
            x0 += [*START[v], 0, 0, np.log(500)]
        x0 = np.r_[x0, np.zeros(3 * len(names))]
    o = least_squares(miss, x0, loss='soft_l1', f_scale=.3, x_scale='jac', max_nfev=600)
    c, p = unpack(o.x)
    return c, dict(zip(names, p)), {(names[i], v): np.linalg.norm(c[v].project(p[i])[0] - np.array(px)) / (37 if v != 'Q' else 52) for i, v, px in obs}, o.x


def meet(c, d):
    """Where the sight lines of one mark meet best, and their farthest distance from it (mm)."""
    e, r = zip(*[(lambda a: (a[0], a[1][0]))(c[v].ray([px])) for v, px in d.items()])
    A = [np.eye(3) - np.outer(k, k) for k in r]
    p = np.linalg.solve(sum(A), sum(a @ q for a, q in zip(A, e)))
    return p, max(np.linalg.norm(a @ (p - q)) for a, q in zip(A, e))


if __name__ == '__main__':
    c, p, r, x = fit(MARKS)
    for v in V:
        print(v, 'from', c[v].eye.round(), 'focal px', round(c[v].f), 'px/mm', round(c[v].f / np.linalg.norm(c[v].eye), 1), 'median miss mm', round(np.median([m for (n, w), m in r.items() if w == v]), 2))
    for n in p:
        out = ''
        if n[:7] != 'ear tip':
            c2 = fit({k: m for k, m in MARKS.items() if k != n})[0]
            out = f'   left out: {meet(c2, MARKS[n])[1]:.2f}'
        print(f'{n:14}', p[n].round(1), ' '.join(f'{v} {r[n, v]:.2f}' for v in MARKS[n]), out)
    json.dump({v: {'turn': Rotation.from_matrix(c[v].R).as_rotvec().tolist(), 'shift': c[v].t.tolist(), 'focal': float(c[v].f)} for v in V}, open(HERE / 'cams.json', 'w'), indent=1)
