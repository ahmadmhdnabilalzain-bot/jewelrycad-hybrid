"""The first part of each horn again, as one even curve from inside the skull into the fitted arc: held to the traced edges in every photo and to
the horn's border on the skull, with the least change of bend. Writes roots.json (centre, section axis, half widths).

    ../../.venv/bin/python roots.py folder_of_photos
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
import form
import horns
import traces

HERE = Path(__file__).parent
SIZE = {'+': (7, 104, 24.5), '-': (9, 130, 31.)}      # control places, places laid, length in mm up to the join


def carry(d, n):
    """The section axis carried back from the join without twist."""
    out = [n]
    for k in range(len(d) - 2, -1, -1):
        v = out[-1] - d[k] * (out[-1] @ d[k])
        out.append(v / np.linalg.norm(v))
    return np.array(out[::-1])


def fit(sign, folder, c):
    (K, N, long), JOIN = SIZE[sign], form.ROOTS_JOIN[sign]
    p, d, n1, n2, a, b = horns.body(np.array(json.loads((HERE / 'horns.json').read_text())[sign]))
    step = np.linalg.norm(np.diff(p, axis=0), axis=1).mean()
    seen = []
    for v, sides in traces.HORN[sign].items():
        m = traces.mask(v, folder)
        rim = np.argwhere(m ^ nd.binary_erosion(m))[:, ::-1]
        tree, k = cKDTree(rim), 1.107 if v == 'Q' else 1.
        for s, part in enumerate(sides):
            q = np.vstack([horns.dense(traces.full(v, o), 14 * k) for o in part])
            far, i = tree.query(q)
            q[far < 14 * k] = rim[i[far < 14 * k]]
            seen.append((v, s, q, 57. if v == 'Q' else 39.))
    border = CubicSpline(np.arange(6), np.array(form.START[sign], float))(np.linspace(0, 5, 24))
    e, t = np.linspace(0, 1, K + 1), np.linspace(0, 1, N)

    def body(x):
        x = x.reshape(K, 6)
        y = np.vstack([x, np.r_[p[JOIN], np.log([a[JOIN], b[JOIN]]), 0]])
        slope = np.r_[d[JOIN] * long, (np.log([a[JOIN + 1], b[JOIN + 1]]) - np.log([a[JOIN - 1], b[JOIN - 1]])) / 2 / step * long, 0]
        s = CubicSpline(e, y, bc_type=('natural', (1, slope)))
        y = s(t)
        g = np.gradient(y[:, :3], axis=0)
        g /= np.linalg.norm(g, axis=1, keepdims=True)
        g[-1] = d[JOIN]
        m1 = carry(g, n1[JOIN])
        m2 = np.cross(g, m1) * np.sign(np.cross(d[JOIN], n1[JOIN]) @ n2[JOIN])
        w = y[:, 5:]
        return (np.vstack([y[:, :3], p[JOIN + 1:]]), np.vstack([g, d[JOIN + 1:]]), np.vstack([np.cos(w) * m1 + np.sin(w) * m2, n1[JOIN + 1:]]),
                np.vstack([-np.sin(w) * m1 + np.cos(w) * m2, n2[JOIN + 1:]]), np.r_[np.exp(y[:, 3]), a[JOIN + 1:]], np.r_[np.exp(y[:, 4]), b[JOIN + 1:]])

    def edges(z, cam):
        c0, g, m1, m2, w1, w2 = z
        u = np.cross(g, c0 - cam.eye)
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        r = np.sqrt((w1 * (u * m1).sum(1)) ** 2 + (w2 * (u * m2).sum(1)) ** 2)[:, None]
        return cam.project(c0 + u * r)[0], cam.project(c0 - u * r)[0]

    at = np.linspace(0, JOIN, K + 1).astype(int)[:-1]
    x0 = np.column_stack([p[at], np.log(a[at]), np.log(b[at]), np.zeros(K)])
    mid = border.mean(0) + (0, -.6, -1.6)
    into = np.array([-.55 if sign == '+' else .55, -.45, .6])
    for i, f in enumerate((-6., -2.)):
        x0[i, :3] = mid - into / np.linalg.norm(into) * f
    x0[0, :3], x0[1, :3] = mid + into * 6, mid + into * 2
    flip = {}
    for v, s, q, k in seen:
        if s == 0:
            g = [np.median(cKDTree(z).query(q)[0]) for z in edges(body(x0.ravel()), c[v])]
            flip[v] = int(g[1] < g[0])

    def miss(x, whole=False):
        z = body(x)
        r = []
        for v, s, q, k in seen:
            w = edges(z, c[v])[s ^ flip[v]]
            i, v1 = w[:-1], np.diff(w, axis=0)
            u = np.clip(((q[:, None] - i) * v1).sum(-1) / np.maximum((v1 * v1).sum(-1), 1e-9), 0, 1)
            r.append(np.linalg.norm(q[:, None] - i - u[..., None] * v1, axis=-1).min(1) / k)
        i = cKDTree(z[0]).query(border)[1]
        o = border - z[0][i]
        m = np.hypot((o * z[2][i]).sum(1) / z[4][i], (o * z[3][i]).sum(1) / z[5][i])
        skin = np.linalg.norm(o, axis=1) * (1 - 1 / m)
        if whole:
            return [(v, 'inner' if s else 'outer', g) for (v, s, *_), g in zip(seen, r)] + [('border', '', np.abs(skin))]
        g = z[1][:N + 12:3]
        bend = np.diff(g, axis=0)                           # change of direction along the horn, and how unevenly it comes
        y = x.reshape(K, 6)
        w = np.vstack([y[:, 3:5], np.log([a[JOIN], b[JOIN]])])
        r = [g * (2.5 if v == 'F' else 1.) for (v, *_), g in zip(seen, r)]     # only the front photo sees how far out the horn stands
        return np.r_[np.concatenate(r), 1.5 * skin, 6. * np.diff(bend, axis=0).ravel(), 3. * np.diff(w, 2, axis=0).ravel(), .7 * np.diff(w, axis=0).ravel(), .5 * (w[:, 0] - w[:, 1]), .25 * y[:, 5],
                     .25 * (np.linalg.norm(np.diff(z[0][:N], axis=0), axis=1) * (N - 1) / long - 1)]
    o = least_squares(miss, x0.ravel(), loss='soft_l1', f_scale=.15, max_nfev=120)
    return body(o.x), miss(o.x, True)


if __name__ == '__main__':
    c, out = cams.load(), {}
    for sign in '+-':
        z, r = fit(sign, sys.argv[1], c)
        for v, s, g in r:
            print(sign, v, s, f'median {np.median(g):.2f}  90 % {np.percentile(g, 90):.2f}  worst {g.max():.2f} mm')
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(z[0], axis=0), axis=1))]
        turn = np.degrees(np.linalg.norm(np.gradient(z[1], s, axis=0), axis=1))
        for q in range(0, len(turn), 8):
            print('   %5.1f mm  place %s  bend %5.1f deg/mm  half widths %.2f %.2f' % (s[q], z[0][q].round(1), turn[q], z[4][q], z[5][q]))
        out[sign] = [np.round(k, 4).tolist() for k in z]
    (HERE / 'roots.json').write_text(json.dumps(out))
