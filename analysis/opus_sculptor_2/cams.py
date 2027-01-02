"""The two photos' cameras, fitted together on the hoop's edges in both and on places of the heads seen in both.

    ../../.venv/bin/python cams.py view1.jpg view2.jpg       # writes cams.json (kept in git; the other scripts read it)

View 1 is no straight-down view: its EXIF gives an iPhone 6 at 1.5 times zoom (focal 4249 px, so some 17 cm away) and the file is a crop,
so its middle is not the lens's. Reading it as straight-down put places of the heads up to 3 mm apart between the two photos.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

sys.path[:0] = [str(Path(__file__).parents[1] / 'opus_sculptor'), str(Path(__file__).parents[2] / 'engine')]
KEPT = Path(__file__).with_name('cams.json')
PAIR_MM = .08                # mm; the head's own places lead, the hoop only steadies them
F_A, F_B = 2822 * 1.50554, 2822.
# the same place in both photos, px: (view 1, view 2)
PAIRS = {'nose tongue, left': ((888, 306), (1590, 1890)), 'palmette tip, left': ((597, 362), (1208, 2019)),
         'curl, left': ((626, 338), (1234, 1987)), 'far leaf, end': ((866, 296), (1538, 1826)),
         'near leaf, end': ((868, 388), (1561, 2010)), 'ball of the pin': ((1038, 490), (1770, 1996))}


class Cam:
    """x = R p + t in the camera's frame (x right, y up, z to the viewer); px = c + f (x, -y) / -z."""
    def __init__(s, R, t, f, c):
        s.R, s.t, s.f, s.c = np.asarray(R, float), np.asarray(t, float), f, np.asarray(c, float)

    def project(s, p):
        q = np.asarray(p) @ s.R.T + s.t
        k = -s.f / q[..., 2]
        return np.stack([s.c[0] + q[..., 0] * k, s.c[1] - q[..., 1] * k], -1), q[..., 2]

    @property
    def eye(s):
        return -s.t @ s.R

    def rays(s, px):
        px = np.asarray(px, float)
        d = np.stack([(px[..., 0] - s.c[0]) / s.f, -(px[..., 1] - s.c[1]) / s.f, -np.ones(px.shape[:-1])], -1) @ s.R
        return s.eye, d / np.linalg.norm(d, axis=-1, keepdims=True)


def cameras(p=None):
    p = np.array(json.loads(KEPT.read_text())['p']) if p is None else p
    a = Cam(Rotation.from_rotvec([p[0], p[1], 0]).as_matrix(), p[2:5], F_A * p[14], p[5:7])
    b = Cam(Rotation.from_rotvec(p[7:10]).as_matrix(), p[10:13], F_B * p[15], (1632, 1224))
    return a, b


def _line(p, th):
    h = p[20:]
    lift = sum(p[16 + i] * w((k) * th) for i, (k, w) in enumerate(((2, np.cos), (2, np.sin), (3, np.cos), (3, np.sin))))
    r = h[0] + sum(h[2 * k - 1] * np.cos((k + 1) * th) + h[2 * k] * np.sin((k + 1) * th) for k in range(1, (len(h) + 1) // 2))
    return np.stack([r * np.cos(th), r * np.sin(th), lift], 1)


def _gap(cam, px, line):
    o, ray = cam.rays(px)
    x = line - o
    return np.sqrt(np.maximum((x ** 2).sum(1) - (ray @ x.T) ** 2, 1e-12)).min(1)


def _edges(gold, px, near, far):
    t = np.gradient(px, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    out = []
    for i in range(2, len(px) - 2):
        for w in (1, -1):
            way = w * np.array([-t[i, 1], t[i, 0]])
            r = np.arange(near, far, .5)
            q = px[i] + way * r[:, None]
            v = map_coordinates(gold, [q[:, 1], q[:, 0]], order=1, mode='nearest')
            top, ground = np.percentile(v, 85), np.median(v[-40:])
            over = np.nonzero(v > ground + .45 * (top - ground))[0]
            if top - ground > 10 and len(over) and over[-1] < len(r) - 6:
                out.append(px[i] + way * r[over[-1]])
    return np.array(out)


def fit(photos, cy=1300., lean=15., keep=True):
    golds = [gaussian_filter((a := np.asarray(Image.open(f).convert('RGB')).astype(float))[..., 0] * .5 + a[..., 1] * .5 - a[..., 2], 3) for f in photos]
    from bench.camera import Camera  # noqa: F401  (the engine must be importable here: view 2's first pose is the old build's)
    import whole
    c = whole.old.view_2()
    Rb = np.asarray(c.rot)
    p = np.r_[np.radians(lean), 0, 0, (cy - 1070) / 25 * -1 * -1, -170, 1110, cy, Rotation.from_matrix(Rb).as_rotvec(), -Rb @ whole.old.AT_2 - [0, 0, c.dist], 3.9, 1, 1, 0, 0, 0, 0, 31., np.zeros(8)]
    th = np.radians(np.linspace(146, 398, 400))
    prior = lambda x: np.r_[(x[5] - 1110) / 60, max(abs(x[5] - 1110) - 114, 0) / 5, 20 * max(x[6] - 1632, 509 - x[6], 0) / 100]
    for turn in range(5):
        cams = cameras(p)
        e = [_edges(g, k.project(_line(p, th))[0][::5], n, f) for g, k, n, f in zip(golds, cams, (55, 40), (185, 220))]

        def off(x):
            a, b = cameras(x)
            line = _line(x, th)
            rows = [(_gap(k, q, line) - x[13]) / .12 / np.sqrt(len(q) / 40) for k, q in zip((a, b), e)]
            pa, pb = (np.array([v[i] for v in PAIRS.values()], float) for i in (0, 1))
            (oa, da), (ob, db) = a.rays(pa), b.rays(pb)
            n = np.cross(da, db)
            rows.append(((ob - oa) * n).sum(1) / np.linalg.norm(n, axis=1) / PAIR_MM)
            wide = np.ptp(line[:, 0]) + 2 * x[13] - 70
            return np.r_[np.concatenate(rows), prior(x), wide / .1, x[21:] / 2, (x[14:16] - 1.02) / .02 * 10, x[16:20] / .3]
        got = least_squares(off, p, loss='soft_l1', x_scale=np.r_[.02, .02, 1, 1, 5, 20, 50, [.02] * 3, 1, 1, 5, .1, .01, .01, [.3] * 4, 1, [.3] * 8])
        p = got.x
    a, b = cameras(p)
    line = _line(p, th)
    for n, k, q in zip('AB', (a, b), e):
        g = _gap(k, q, line) - p[13]
        print(f'view {n}: {len(q)} hoop edges, median miss {np.median(abs(g)):.2f} mm, 80 % under {np.percentile(abs(g), 80):.2f}')
    print('tube radius', p[13].round(2), 'view 1 middle', p[5:7].round(0), 'lean', np.degrees(p[:2]).round(1), 'away', p[4].round(0))
    miss(a, b)
    print('cost', got.cost.round(1), p[13:].round(2))
    if keep:
        KEPT.write_text(json.dumps({'p': p.tolist(), 'tube_r': p[13]}))


def meet(a, b, pa, pb):
    (oa, da), (ob, db) = a.rays(np.array(pa, float)), b.rays(np.array(pb, float))
    t = np.linalg.lstsq(np.stack([da, -db], 1), ob - oa, rcond=None)[0]
    return oa + t[0] * da, ob + t[1] * db


def miss(a, b):
    for n, (pa, pb) in PAIRS.items():
        x, y = meet(a, b, pa, pb)
        print(f'{n:20} {((x + y) / 2).round(2)} rays pass {np.linalg.norm(x - y):.2f} mm apart')


if __name__ == '__main__':
    fit(sys.argv[1:3])
