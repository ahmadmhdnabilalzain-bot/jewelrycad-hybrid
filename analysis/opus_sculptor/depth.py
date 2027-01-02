"""How deep the heads are, read on view 2: camera and tube radius fitted on the hoop alone, then the heads' edges.

    .venv/bin/python analysis/opus_sculptor/depth.py 15_95_33_2.jpg out/standard.stl
"""
from __future__ import annotations

import sys

import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

import whole

old = whole.old


def main(photo: str, metal: str) -> None:
    a = np.asarray(Image.open(photo).convert('RGB')).astype(float)
    gold = gaussian_filter(a[..., 0] * .5 + a[..., 1] * .5 - a[..., 2], 3)                 # yellowness: a shadow has little
    c = old.view_2()
    s = np.linspace(0, old.hoop().x[-1], 500)
    line = old.hoop_place(s, 0 * s, 0 * s) - old.AT_2

    def seen(points, p):
        x = points @ (Rotation.from_rotvec(p[:3]).as_matrix() @ np.asarray(c.rot)).T
        return np.stack([x[:, 0] + p[3], -(x[:, 1] + p[4]), c.dist + p[5] - x[:, 2]], 1)

    def pixels(points, p):
        x = seen(points, p)
        return c.focal * x[:, :2] / x[:, 2:] + [c.cx, c.cy]

    def off_line(px, p):
        ray = np.concatenate([(px - [c.cx, c.cy]) / c.focal, np.ones((len(px), 1))], 1)
        ray /= np.linalg.norm(ray, axis=1, keepdims=True)
        x = seen(line, p)
        return np.sqrt(np.maximum((x ** 2).sum(1) - (ray @ x.T) ** 2, 0)).min(1)

    def edge(at, way, far):
        r = np.arange(40, far, .5)
        q = at + way * r[:, None]
        v = map_coordinates(gold, [q[:, 1], q[:, 0]], order=1, mode='nearest')
        top, ground = np.percentile(v, 85), np.median(v[-40:])
        over = np.nonzero(v > ground + .4 * (top - ground))[0]
        return at + way * r[over[-1]] if top - ground > 25 and over[-1] < len(r) - 6 else None

    p = np.zeros(6)
    for _ in range(4):
        px = pixels(line, p)
        t = np.gradient(px, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        found = np.array([e for i in range(12, 488, 6) for side in (1, -1)
                          if (e := edge(px[i], side * np.array([-t[i, 1], t[i, 0]]), 220)) is not None])
        fit = least_squares(lambda x: off_line(found, x[:6]) - x[6], np.r_[p, old.TUBE_R], loss='soft_l1', f_scale=.1, x_scale=[.01] * 3 + [.5] * 3 + [.1])
        p = fit.x[:6]
    tube = 2 * fit.x[6]
    print(f'{len(found)} edges of the hoop, median error {np.median(abs(off_line(found, p) - fit.x[6])):.2f} mm; tube {tube:.2f} mm across')
    v = np.asarray(trimesh.load(metal).vertices)
    v = v[(v[:, 1] > 17.5) & (np.linalg.norm(v[:, :2] - old.on_plane(old.CLASP_AT), axis=1) > 2.6)]
    deep = np.ptp(v[:, 2])
    shares = np.array([.8, 1., 1.2, 1.4])
    views = [pixels(v * [1, 1, k] - old.AT_2, p) for k in shares]
    for name, columns in (('left', range(1200, 1501, 25)), ('right', range(2050, 2351, 25))):
        out = []
        for x in columns:
            spans = [np.ptp(q[abs(q[:, 0] - x) < 4, 1]) for q in views]
            q = views[1][abs(views[1][:, 0] - x) < 4, 1]
            up, down = (edge(np.array([x, q.min() / 2 + q.max() / 2]), np.array([0., way]), 420) for way in (-1, 1))
            if up is not None and down is not None:
                out.append(np.polyval(np.polyfit(spans, shares, 1), down[1] - up[1]) * deep)
        lo, mid, hi = np.percentile(out, [25, 50, 75])
        print(f'{name} head: {mid:.1f} mm deep (half of the {len(out)} columns: {lo:.1f} to {hi:.1f}), {mid / tube:.2f} tubes')


if __name__ == '__main__':
    main(*sys.argv[1:3])
