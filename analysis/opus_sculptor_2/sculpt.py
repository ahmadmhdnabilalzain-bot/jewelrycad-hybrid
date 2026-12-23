"""The head as one solid: the frozen skin of masses.py, and on it bodies of their own (mends.py), joined softly. Undercuts are possible.

    ../../.venv/bin/python sculpt.py view1.jpg view2.jpg out.jpg            # all: sheets, misses
    ../../.venv/bin/python sculpt.py view1.jpg view2.jpg out.jpg nose       # that part enlarged beside the photo, and what moved elsewhere

The solid is a distance field (mm, negative inside) on a grid. A form is placed by pixels of a photo: the place on the plain body of
base.py under that pixel, lifted by so many mm along the body's normal there. Lines stay as laid (lines.npz): nothing learns any more.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, zoom
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

import masses

HERE = Path(__file__).parent
STEP, BAND = .06, .7
F32 = np.float32


class Solid(masses.Head):
    def __init__(s, n=420):
        super().__init__(n)
        kept = np.load(HERE / 'lines.npz')
        e = np.linspace(0, 1, 600)
        s.fix = {tuple(k.split('/')): np.stack([np.interp(e, np.linspace(0, 1, len(v)), v[:, i]) for i in (0, 1)], 1) for k, v in kept.items()}
        s.lay()
        skin = s.points()
        du, dv = np.gradient(skin, axis=0), np.roll(skin, -1, 1) - np.roll(skin, 1, 1)
        nrm = np.cross(dv, du)
        nrm *= np.sign((nrm * s.N).sum(-1, keepdims=True))
        nrm /= np.linalg.norm(nrm, axis=2, keepdims=True) + 1e-12
        nrm[-1] = s.N[-1]
        s.lo = skin.reshape(-1, 3).min(0) - 1.2
        s.shape = np.ceil((skin.reshape(-1, 3).max(0) + 1.2 - s.lo) / STEP).astype(int)
        tree, flat = cKDTree(skin.reshape(-1, 3)), nrm.reshape(-1, 3)
        pts = skin.reshape(-1, 3)

        def signed(q):
            d, i = tree.query(q, workers=-1)
            a = ((q - pts[i]) * flat[i]).sum(1)
            return np.where(d < .12, a, np.sign(a) * d)
        g = [s.lo[k] + np.arange(0, s.shape[k] + 8, 4) * STEP for k in range(3)]
        rough = signed(np.stack(np.meshgrid(*g, indexing='ij'), -1).reshape(-1, 3)).reshape([len(x) for x in g])
        f = zoom(rough, [(4 * (len(x) - 1) + 1) / len(x) for x in g], order=1, grid_mode=False)[tuple(slice(0, k) for k in s.shape)].astype(F32)
        at = np.argwhere(np.abs(f) < BAND)
        s.f = np.clip(f, -BAND, BAND)
        s.f[tuple(at.T)] = np.clip(signed(s.lo + at * STEP), -BAND, BAND)
        s.body = cKDTree(s.P.reshape(-1, 3))
        s.flat = {v: s.picture(v, 2, level=0) for v in 'AB'}

    # ---- where
    def at(s, view, px, lift=0.):
        """Places over the plain body under pixels of a photo, and the body's normals there."""
        q = s.read(s.flat[view], view, 2, np.reshape(px, (-1, 2)))
        p, n = (np.stack([map_coordinates(a[..., k], q.T, order=1, mode='grid-wrap') for k in range(3)], 1) for a in (s.P, s.N))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return p + n * np.reshape(lift, (-1, 1)), n

    def region(s, pts, reach):
        a = np.maximum(((pts.min(0) - reach - s.lo) / STEP).astype(int), 0)
        b = np.minimum(((pts.max(0) + reach - s.lo) / STEP).astype(int) + 2, s.shape)
        cut = tuple(slice(i, j) for i, j in zip(a, b))
        g = np.stack(np.meshgrid(*[s.lo[k] + np.arange(a[k], b[k]) * STEP for k in range(3)], indexing='ij'), -1)
        return cut, g

    def seen(s, view, px):
        """Places on the solid as it is now, where the photo's pixels meet it, and its normals."""
        s.skin()
        px = np.asarray(px, float)
        b = (int(px[:, 0].min()) - 12, int(px[:, 1].min()) - 12, int(px[:, 0].max()) + 12, int(px[:, 1].max()) + 12)
        v, F, n = s.mesh[:3]
        q, z = s.cams[view].project(v)
        pic = masses.raster((q - b[:2]) * 4, z, np.column_stack([v, n]).astype(float), F.astype(np.int64), (b[2] - b[0]) * 4, (b[3] - b[1]) * 4)
        a = np.stack([map_coordinates(pic[..., k], ((px - b[:2]) * 4)[:, ::-1].T, order=0, mode='nearest') for k in range(6)], 1)
        a = a[~np.isnan(a[:, 0])]
        del s.mesh
        return a[:, :3], a[:, 3:]

    # ---- forms: each gives (cut, distance)
    def egg(s, middle, long, up, half):
        """An ellipsoid: half axes along `long`, across, and along `up`."""
        z = up / np.linalg.norm(up)
        x = long - z * (long @ z)
        x /= np.linalg.norm(x)
        R = np.stack([x, np.cross(z, x), z])
        half = np.asarray(half, float)
        cut, g = s.region(np.reshape(middle, (1, 3)), half.max() + BAND)
        q = (g - middle) @ R.T
        a, b = np.linalg.norm(q / half, axis=-1), np.linalg.norm(q / half ** 2, axis=-1)
        return cut, a * (a - 1) / np.maximum(b, 1e-6)

    def band(s, pts, ups, wide, high, sharp=2.):
        """A swept form along pts: half width `wide`, half height `high` (each along the line), section |x|^sharp + |y|^sharp = 1."""
        n = 400
        e = np.linspace(0, 1, len(pts))
        w = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        t = np.linspace(0, w[-1], n)
        line = np.stack([np.interp(t, w, pts[:, k]) for k in range(3)], 1)
        up = np.stack([np.interp(t, w, ups[:, k]) for k in range(3)], 1)
        soft = n * .22 / max(w[-1], .5)
        line, up = gaussian_filter1d(line, soft, axis=0, mode='nearest'), gaussian_filter1d(up, soft, axis=0, mode='nearest')
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        W, H = (np.interp(t / w[-1], np.linspace(0, 1, np.size(x)), np.atleast_1d(x)) for x in (wide, high))
        cut, g = s.region(line, max(W.max(), H.max()) + .5)
        q = g.reshape(-1, 3)
        d, i = cKDTree(line).query(q, workers=-1, distance_upper_bound=max(W.max(), H.max()) * 1.5 + .5)
        out = np.full(len(q), 9.)
        k = np.isfinite(d)
        i = i[k]
        v = q[k] - line[i]
        y = np.abs((v * up[i]).sum(1))
        x = np.sqrt(np.maximum((v ** 2).sum(1) - y ** 2, 0))
        r = ((x / W[i]) ** sharp + (y / H[i]) ** sharp) ** (1 / sharp)
        out[k] = np.where(r > 1, np.hypot(x, y) * (1 - 1 / np.maximum(r, 1e-6)), (r - 1) * np.minimum(W[i], H[i]))
        return cut, out.reshape(g.shape[:3])

    # ---- how
    def add(s, form, soft=.2):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 + .5 * (a - d) / soft, 0, 1)
        s.f[cut] = np.clip(a * (1 - h) + d * h - soft * h * (1 - h), -BAND, BAND)

    def cut(s, form, soft=.1):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 - .5 * (a + d) / soft, 0, 1)
        s.f[cut] = np.clip(a * (1 - h) - d * h + soft * h * (1 - h), -BAND, BAND)

    def swell(s, middle, reach, by):
        """Push the skin out (or in) by so many mm at a place, dying away over `reach`."""
        cut, g = s.region(np.reshape(middle, (1, 3)), 2.2 * reach)
        s.f[cut] -= (by * np.exp(-((np.linalg.norm(g - middle, axis=-1) / reach) ** 2))).astype(F32)

    def even(s, middle, reach, blur):
        """Melt what is there: `blur` mm, full within `reach`, gone at 1.5 of it."""
        cut, g = s.region(np.reshape(middle, (1, 3)), 1.6 * reach + 2 * blur)
        w = np.clip(3 - 2 * np.linalg.norm(g - middle, axis=-1) / reach, 0, 1)
        w = w * w * (3 - 2 * w)
        s.f[cut] = (s.f[cut] * (1 - w) + gaussian_filter(s.f[cut], blur / STEP, mode='nearest') * w).astype(F32)

    # ---- the solid's skin, seen as masses.py sees its own
    def skin(s):
        f = gaussian_filter(s.f, .9)                                # the grid's own grain off
        v, F, _, _ = marching_cubes(f, 0)
        k = np.stack(np.gradient(f), 0)
        n = np.stack([map_coordinates(k[a], v.T, order=1) for a in range(3)], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        v = v * STEP + s.lo
        i = s.body.query(v, workers=-1)[1]
        h = ((v - s.P.reshape(-1, 3)[i]) * s.N.reshape(-1, 3)[i]).sum(1)
        row, col = i // s.m, i % s.m
        far, near = s.body.query(v, k=12, workers=-1)
        w = 1 / (far ** 2 + 1e-4)
        inside = (w * (near // s.m - s.rim[near % s.m] - 1)).sum(1) / w.sum(1)
        s.mesh = clip(F, inside, v, n, h, row, col * 2 * np.pi / s.m)
        s._shot = {}

    def picture(s, view, k, extra=(), level=None, box=None):
        if level is not None or not hasattr(s, 'mesh'):
            return super().picture(view, k, extra, level)
        v, F, n, h, row, phi = s.mesh
        b = box or masses.BOX[view]
        px, z = s.cams[view].project(v)
        att = np.column_stack([row, np.cos(phi), np.sin(phi), n, h]).astype(float)
        return masses.raster((px - b[:2]) * k, z, att, F.astype(np.int64), int((b[2] - b[0]) * k), int((b[3] - b[1]) * k))

    def faces(s):
        return s.mesh[1] if hasattr(s, 'mesh') else super().faces()

    def points(s):
        return s.mesh[0] if hasattr(s, 'mesh') else super().points()


def clip(F, inside, *at):
    """The mesh cut clean where `inside` is 0: faces across the edge are divided there. Returns v, F, and the rest of `at`."""
    n = (inside[F] > 0).sum(1)
    out, more, size = [F[n == 3]], [], len(inside)
    for k in 1, 2:                                        # corners inside
        T = F[n == k]
        turn = np.argmax((inside[T] > 0) == (k == 1), 1)  # the corner on its own side first
        a, b, c = (T[np.arange(len(T)), (turn + j) % 3] for j in range(3))
        i, j = np.concatenate([a, a]), np.concatenate([b, c])
        t = inside[i] / (inside[i] - inside[j])
        ab, ac = (size + np.arange(2 * len(T))).reshape(2, -1)
        size += 2 * len(T)
        more.append((i, j, t))
        out += [np.stack([a, ab, ac], 1)] if k == 1 else [np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)]
    i, j, t = (np.concatenate(q) for q in zip(*more))
    v, *rest = (np.concatenate([q, q[i] + (q[j] - q[i]) * t.reshape((-1,) + (1,) * (q.ndim - 1))]) for q in at[:3])
    last = [np.concatenate([q, q[i]]) for q in at[3:]]
    return v, np.concatenate(out), *rest, *last


def shade(s, view, box, k):
    old = masses.BOX[view]
    masses.BOX[view] = box
    try:
        return masses.clay(s, view, k)[0]
    finally:
        masses.BOX[view] = old


def close_up(s, photos, boxes, out, wide=1000):
    cells = []
    for view, box in boxes:
        k = wide / (box[2] - box[0])
        im = Image.open(photos['AB'.index(view)]).convert('RGB').crop(box).resize((wide, int((box[3] - box[1]) * k)), Image.LANCZOS)
        cells.append((im, shade(s, view, box, k).resize(im.size)))
    o = Image.new('RGB', (2 * wide + 10, sum(c[0].height + 10 for c in cells)))
    y = 0
    for a, b in cells:
        o.paste(a, (0, y)), o.paste(b, (wide + 10, y))
        y += a.height + 10
    o.save(out)


def main(p1, p2, out, upto=None):
    import mends
    t = time.time()
    s = Solid()
    names = [m.__name__ for m in mends.ORDER]
    stop = names.index(upto) + 1 if upto else len(names)
    for m in mends.ORDER[:stop]:
        before = s.f.copy()
        m(s)
        moved = np.argwhere((np.abs(s.f - before) > .1) & (np.abs(before) < .3)) * STEP + s.lo
        if len(moved):
            print(f'{m.__name__}: skin moved over .1 mm within x y z {moved.min(0).round(1)} to {moved.max(0).round(1)}')
    s.skin()
    if upto:
        close_up(s, (p1, p2), mends.LOOK[upto], out)
    else:
        masses.sheet(s, (p1, p2), out)
        masses.sheet(s, (p1, p2), out.rsplit('.', 1)[0] + '_plain.jpg', lines=False)
        masses.measure(s)
    print('all', round(time.time() - t, 1), 's')
    return s


if __name__ == '__main__':
    main(*sys.argv[1:])
