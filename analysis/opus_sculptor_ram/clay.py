"""Closed bodies in space as one distance field (mm, negative inside), joined and cut softly. Undercuts and openings are natural here."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

F32 = np.float32
BAND = 1.5


class Clay:
    def __init__(s, lo, hi, step=.1):
        s.lo, s.step = np.asarray(lo, float), step
        s.shape = np.ceil((np.asarray(hi) - s.lo) / step).astype(int)
        s.f = np.full(s.shape, BAND, F32)

    def region(s, lo, hi):
        a = np.clip(((np.asarray(lo) - s.lo) / s.step).astype(int), 0, s.shape - 1)
        b = np.clip(((np.asarray(hi) - s.lo) / s.step).astype(int) + 2, 1, s.shape)
        g = [s.lo[k] + np.arange(a[k], b[k]) * s.step for k in range(3)]
        return tuple(slice(i, j) for i, j in zip(a, b)), np.stack(np.meshgrid(*g, indexing='ij'), -1)

    # ---- forms: each gives (cut, distance)
    def egg(s, middle, half, long=(1, 0, 0), up=(0, 1, 0)):
        """Ellipsoid: half axes along `long`, across, along `up`."""
        z = np.asarray(up, float) / np.linalg.norm(up)
        x = np.asarray(long, float) - z * (np.asarray(long, float) @ z)
        x /= np.linalg.norm(x)
        half = np.asarray(half, float)
        cut, g = s.region(np.asarray(middle) - half.max() - 1, np.asarray(middle) + half.max() + 1)
        q = (g - middle) @ np.stack([x, np.cross(z, x), z]).T
        a, b = np.linalg.norm(q / half, axis=-1), np.linalg.norm(q / half ** 2, axis=-1)
        return cut, a * (a - 1) / np.maximum(b, 1e-6)

    def tube(s, line, n1, n2, a, b, sharp=2.):
        """Swept section |x/a|^sharp + |y/b|^sharp = 1 along a dense line; a along n1, b along n2."""
        r = max(np.max(a), np.max(b)) + 1
        cut, g = s.region(line.min(0) - r, line.max(0) + r)
        q = g.reshape(-1, 3)
        out = np.full(len(q), BAND)
        far, i = cKDTree(line).query(q, distance_upper_bound=r + .5, workers=-1)
        k = np.isfinite(far)
        i, v = i[k], q[k] - line[i[k]]
        x, y = np.abs((v * n1[i]).sum(1)), np.abs((v * n2[i]).sum(1))
        rest = np.sqrt(np.maximum((v ** 2).sum(1) - x ** 2 - y ** 2, 0))         # beyond the ends
        A, B = np.broadcast_to(a, len(line))[i], np.broadcast_to(b, len(line))[i]
        m = ((x / A) ** sharp + (y / B) ** sharp) ** (1 / sharp)
        d = np.where(m > 1, np.hypot(x, y) * (1 - 1 / np.maximum(m, 1e-6)), (m - 1) * np.minimum(A, B))
        out[k] = np.where(rest > .3, np.hypot(np.maximum(d, 0), rest), d)
        return cut, out.reshape(g.shape[:3])

    def strip(s, pts, up, wide, high, sharp=2.):
        """A swept form through a few points: `wide` across, `high` along `up` (one, or one per point)."""
        pts = np.asarray(pts, float)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        e = np.linspace(0, t[-1], max(int(t[-1] / .08), 30))
        line = CubicSpline(t, pts)(e) if len(pts) > 2 else np.stack([np.interp(e, t, pts[:, k]) for k in range(3)], 1)
        up = np.broadcast_to(np.asarray(up, float), pts.shape)
        u = np.stack([np.interp(e, t, up[:, k]) for k in range(3)], 1)
        d = np.gradient(line, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        u = u - d * (u * d).sum(1, keepdims=True)
        u = gaussian_filter1d(u, 4, axis=0, mode='nearest')
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        w, h = (PchipInterpolator(t, np.broadcast_to(np.asarray(x, float), len(t)))(e) for x in (wide, high))
        return s.tube(line, np.cross(u, d), u, w, h, sharp)

    def loft(s, rings):
        """A closed body through rings of points (n rings, m points each, first and last closing to a point)."""
        rings = np.asarray(rings, float)
        n, m, _ = rings.shape
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(1))]
        fine = PchipInterpolator(t, rings, axis=0)(np.linspace(0, t[-1], 320))
        loop = np.concatenate([fine, fine[:, :1]], 1)
        fine = CubicSpline(np.arange(m + 1), loop, axis=1, bc_type='periodic')(np.linspace(0, m, 360, endpoint=False))
        fine = gaussian_filter1d(fine, 5, axis=0, mode='nearest')
        a = np.gradient(fine, axis=0)
        b = np.roll(fine, -1, 1) - np.roll(fine, 1, 1)
        nrm = np.cross(a, b)
        mid = fine.mean(1, keepdims=True)
        nrm *= np.sign(np.nansum(nrm * (fine - mid)))
        size = np.linalg.norm(nrm, axis=2)
        ok = size > 1e-7
        p, nrm = fine[ok], nrm[ok] / size[ok][:, None]
        cut, g = s.region(p.min(0) - 1.6, p.max(0) + 1.6)
        q = g.reshape(-1, 3)
        far, i = cKDTree(p).query(q, k=5, workers=-1)
        side = ((q[:, None] - p[i]) * nrm[i]).sum(-1)
        w = 1 / (far + .02) ** 2
        flat = (side * w).sum(1) / w.sum(1)
        return cut, np.where(far[:, 0] < .25, flat, np.sign(flat) * far[:, 0]).reshape(g.shape[:3])

    def plate(s, outline, faces, round_=.5):
        """An outline in the y z plane made thick along x: faces(y, z, mm inside the outline) gives its two x faces."""
        from matplotlib.path import Path as Shape
        o = np.asarray(outline, float)
        n = len(o)
        o = CubicSpline(np.arange(n + 1), np.vstack([o, o[:1]]), bc_type='periodic')(np.linspace(0, n, 900, endpoint=False))
        cut, g = s.region(np.r_[-6, o.min(0) - 1.6], np.r_[6, o.max(0) + 1.6])
        yz = g[0, :, :, 1:].reshape(-1, 2)
        d = cKDTree(o).query(yz)[0] * np.where(Shape(o).contains_points(yz), -1, 1)
        d = d.reshape(g.shape[1:3])[None]
        lo, hi = faces(g[:1, :, :, 1], g[:1, :, :, 2], -d)
        e = np.maximum(lo - g[..., 0], g[..., 0] - hi)
        a, b = d + round_, e + round_
        return cut, np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - round_

    # ---- how
    def add(s, form, soft=.3):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 + .5 * (a - d) / soft, 0, 1)
        s.f[cut] = np.clip(a * (1 - h) + d * h - soft * h * (1 - h), -BAND, BAND)

    def cut(s, form, soft=.15):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 - .5 * (a + d) / soft, 0, 1)
        s.f[cut] = np.clip(a * (1 - h) - d * h + soft * h * (1 - h), -BAND, BAND)

    def hit(s, eye, rays):
        """Where sight lines meet the clay, and the outward direction there."""
        at = lambda p, f: map_coordinates(f, ((p - s.lo) / s.step).T, order=1, mode='nearest')
        t = np.full(len(rays), np.linalg.norm(eye - (s.lo + s.shape * s.step / 2)) - 32.)
        for _ in range(160):
            t = t + np.clip(at(eye + rays * t[:, None], s.f), -.3, BAND) * .8
        p = eye + rays * t[:, None]
        if np.abs(at(p, s.f)).max() > .1:
            raise ValueError(f'sight lines miss the clay: {np.abs(at(p, s.f)).round(1)}')
        f = gaussian_filter(s.f, .4 / s.step)
        e = np.eye(3) * .2
        n = np.stack([at(p + k, f) - at(p - k, f) for k in e], 1)
        return p, n / np.linalg.norm(n, axis=1, keepdims=True)

    def mesh(s, blur=.14):
        f = gaussian_filter(s.f, blur / s.step)              # mm: the same skin on any grid
        v, F, _, _ = marching_cubes(f, 0)
        n = np.stack([map_coordinates(np.gradient(f, axis=a), v.T, order=1) for a in range(3)], 1)
        return v * s.step + s.lo, F, n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
