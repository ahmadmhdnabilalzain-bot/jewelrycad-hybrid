"""Closed bodies in space as one distance field (mm, negative inside), joined and cut softly. Undercuts and openings are natural here."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator, RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates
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
        q = rest - .15                                       # past the end it closes without a jump in the field
        out[k] = np.where(q > 0, np.hypot(np.maximum(d, 0), np.maximum(q, 0)) + np.minimum(d, 0) * np.clip(1 - q / .2, 0, 1), d)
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
        tree = cKDTree(p)

        def reach(q):
            far, i = tree.query(q, k=5, workers=-1)
            side = ((q[:, None] - p[i]) * nrm[i]).sum(-1)
            w = 1 / (far + .02) ** 2
            flat = (side * w).sum(1) / w.sum(1)
            return np.where(far[:, 0] < .25, flat, np.sign(flat) * far[:, 0])
        k = max(int(.5 / s.step), 1)                         # coarse first, fine only near the skin
        axes = [np.unique(np.r_[np.arange(0, m, k), m - 1]) for m in g.shape[:3]]
        c = g[np.ix_(*axes)]
        rough = RegularGridInterpolator(axes, reach(c.reshape(-1, 3)).reshape(c.shape[:3]))
        d = rough(np.stack(np.meshgrid(*[np.arange(m) for m in g.shape[:3]], indexing='ij'), -1).reshape(-1, 3)).reshape(g.shape[:3])
        near = np.abs(d) < BAND + .4
        d[near] = reach(g[near])
        return cut, d

    def plate(s, outline, faces, round_=.5):
        """An outline in the y z plane made thick along x: faces(y, z, mm inside the outline) gives its two x faces."""
        from matplotlib.path import Path as Shape
        o = np.asarray(outline, float)
        o = np.vstack([o, o[:1]])
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]
        o = CubicSpline(t, o, bc_type='periodic')(np.linspace(0, t[-1], 1200, endpoint=False))
        cut, g = s.region(np.r_[-6, o.min(0) - 1.6], np.r_[6, o.max(0) + 1.6])
        yz = g[0, :, :, 1:].reshape(-1, 2)
        d = cKDTree(o).query(yz)[0] * np.where(Shape(o).contains_points(yz), -1, 1)
        d = d.reshape(g.shape[1:3])[None]
        lo, hi = (gaussian_filter(np.broadcast_to(q, d.shape), (0, .12 / s.step, .12 / s.step)) for q in faces(g[:1, :, :, 1], g[:1, :, :, 2], -d))
        # a sloping face is nearer than it looks along x
        true = lambda q: gaussian_filter(1 / np.sqrt(1 + sum(k ** 2 for k in np.gradient(np.broadcast_to(q, d.shape)[0], s.step))), .3 / s.step)[None]
        e = np.maximum((lo - g[..., 0]) * true(lo), (g[..., 0] - hi) * true(hi))
        a, b = d + round_, e + round_
        return cut, np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - round_

    # ---- how
    def add(s, form, soft=.3):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 + .5 * (a - d) / soft, 0, 1)
        near = np.clip((BAND - np.minimum(a, d)) / .3, 0, 1)             # far from both nothing is blended: `weld` reads the distance there
        s.f[cut] = np.clip(a * (1 - h) + d * h - soft * h * (1 - h) * near, -BAND, BAND)

    def cut(s, form, soft=.15):
        cut, d = form
        a = s.f[cut]
        h = np.clip(.5 - .5 * (a + d) / soft, 0, 1)
        s.f[cut] = np.clip(a * (1 - h) - d * h + soft * h * (1 - h), -BAND, BAND)

    def pocket(s, cam, outline, deep, side, soft=.08, slope=.5):
        """Cut straight in along the sight lines of a photo: inside `outline` (its pixels) down to `deep` mm under the skin; walls steep, floor
        reached over `slope` mm. `side`: +-1 along x or z, e.g. ('x', 1): only the clay on that side."""
        from matplotlib.path import Path as Shape
        o = np.asarray(outline, float)
        n = len(o)
        o = PchipInterpolator(np.arange(n + 1), np.vstack([o, o[:1]]))(np.linspace(0, n, 600, endpoint=False))
        k = 'xyz'.index(side[0])
        g = np.argwhere(np.abs(s.f) < BAND)
        p = g * s.step + s.lo
        ok = p[:, k] * side[1] > 0
        g, p = g[ok], p[ok]
        px, z = cam.project(p)
        mm = -np.asarray(z).ravel() / cam.f                 # mm per pixel at that distance
        near = np.all((px > o.min(0) - 40) & (px < o.max(0) + 40), 1)
        g, px, mm, z = g[near], px[near], mm[near], np.asarray(z).ravel()[near]
        cell = tuple(((px - px.min(0)) // (2.5 * s.step / mm.mean())).astype(int).T)        # only the first skin the camera meets
        first = np.full([k.max() + 1 for k in cell], -np.inf)
        full = s.f[tuple(g.T)] < 0
        np.maximum.at(first, tuple(k[full] for k in cell), z[full])
        near = z > first[cell] - deep - 1.
        g, px, mm = g[near], px[near], mm[near]
        d = cKDTree(o).query(px, workers=-1)[0] * mm * np.where(Shape(o).contains_points(px), -1, 1)
        i = tuple(g.T)
        a = s.f[i]
        floor = deep * np.sqrt(np.clip(-d / slope, 0, 1))
        b = np.maximum(d, -a - floor)
        h = np.clip(.5 - .5 * (a + b) / soft, 0, 1)
        s.f[i] = np.clip(a * (1 - h) - b * h + soft * h * (1 - h), -BAND, BAND)

    def hollow(s, cam, outline, inner, middle):
        """What to take out of a shell: inside a photo's `outline`, as deep as the `inner` body goes; open to the front of its `middle` (x -> z)."""
        from matplotlib.path import Path as Shape
        cut, d = inner
        g = np.stack(np.meshgrid(*[s.lo[k] + np.arange(cut[k].start, cut[k].start + d.shape[k]) * s.step for k in range(3)], indexing='ij'), -1)
        o = np.asarray(outline, float)
        n = len(o)
        o = PchipInterpolator(np.arange(n + 1), np.vstack([o, o[:1]]))(np.linspace(0, n, 600, endpoint=False))
        px, z = cam.project(g.reshape(-1, 3))
        e = cKDTree(o).query(px, workers=-1)[0] * -np.asarray(z).ravel() / cam.f * np.where(Shape(o).contains_points(px), -1, 1)
        return cut, np.maximum(e.reshape(d.shape), np.minimum(d, middle(g[..., 0]) - g[..., 2]))

    def bowl(s, cam, upper, lower, deep, soft, under=0.):
        """A leaf sunk into the front of a form, its mouth drawn in a photo by two lines from one corner to the other: steep and deepest right under the `upper` one, which overhangs it by
        `under` mm, running out to a thin `lower` edge. At the first corner it starts in a fold: the wall there turns into the floor along the first third of the lower line."""
        def dense(q):
            t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            return PchipInterpolator(t, q)(np.linspace(0, t[-1], 300))
        from matplotlib.path import Path as Shape
        up, low = dense(np.asarray(upper, float)), dense(np.asarray(lower, float))
        skin = [s.hit(*cam.ray(q[4:-4:6]))[0] for q in (up, low)]
        every = np.vstack(skin)
        cut, g = s.region(every.min(0) - [.6, .6, deep + 1.], every.max(0) + [.6, .6, 1.])
        p = g.reshape(-1, 3)
        px, _ = cam.project(p)
        one = np.linalg.norm(cam.project(skin[0][8:9] + [1., 0, 0])[0] - cam.project(skin[0][8:9])[0])          # px to a mm
        # the end wall at the head belongs to the steep side
        a, b = cKDTree(up).query(px)[0] / one, cKDTree(low[70:]).query(px)[0] / one
        fold = np.min([np.linalg.norm(px - q, axis=1) / one + .9 * (i / 90) ** 1.5 for i, q in zip(range(0, 91, 3), low[0:91:3])], axis=0)
        edge = np.minimum(np.minimum(a, b), cKDTree(low[:90]).query(px)[0] / one)
        a = np.minimum(a, fold)
        inside = Shape(np.vstack([up, low[::-1]])).contains_points(px)
        rim = edge * np.where(inside, -1, 1)
        share = a / np.maximum(a + b, 1e-6)
        hold = []                                            # how far forward the form stands at the two lips, across the photo
        for q in skin:
            x = cam.project(q)[0][:, 0]
            o = np.argsort(x)
            hold.append(np.interp(px[:, 0], x[o], gaussian_filter1d(q[o, 2], 3, mode='nearest')))
        front = hold[0] * (1 - share) + hold[1] * share
        step = np.clip(a / .7, 0, 1)
        room = np.clip((a + b) / 1.5, 0, 1)
        floor = front - deep * room * step * (2 - step) * (1 - share) ** .75
        above = np.clip((cKDTree(low).query(px)[0] / one - cKDTree(up).query(px)[0] / one) / .5, 0, 1)
        rim = rim - under * above * np.clip((front - p[:, 2] - .12) / .3, 0, 1)
        e = np.maximum(rim, (floor - p[:, 2]) * .75)
        s.cut((cut, gaussian_filter(np.clip(e, -BAND, BAND).reshape(g.shape[:3]), .1 / s.step)), soft)

    def facet(s, tip, n, off=0, r=1.6, soft=.08, within=None):
        """A small flat face: what lies more than -`off` mm along n past `tip` is filed away, within r mm of it; `within`: only that far round it, so that nothing standing before the face is cut too."""
        tip, n = np.asarray(tip, float), np.asarray(n, float) / np.linalg.norm(n)
        cut, g = s.region(tip - r, tip + r)
        f = -off - (g - tip) @ n
        if within:
            f = np.maximum(f, np.linalg.norm(g - tip, axis=-1) - within)
        s.cut((cut, np.clip(f, -BAND, BAND)), soft)

    def weld(s, middle, half, ball, fade=.8):
        """Solder run into a joint: inside the box (its last `fade` mm run out) every place a ball of this radius cannot reach from outside is filled. Leaves all skin the ball touches where it is (a fill under .08 mm is the field's own noise)."""
        middle, half = np.asarray(middle, float), np.asarray(half, float)
        cut, g = s.region(middle - half - 2 * ball, middle + half + 2 * ball)
        f = s.f[cut]
        far, i = distance_transform_edt(f < ball, sampling=s.step, return_indices=True)
        full = ball - (far - (f[tuple(i)] - ball))
        w = np.clip((half - np.abs(g - middle)) / fade, 0, 1).min(-1)
        w = w * w * (3 - 2 * w)
        s.f[cut] = (f + gaussian_filter(w * np.minimum(np.where(f < ball, full, f) - f + .08, 0), .16 / s.step)).astype(F32)

    def iron(s, middle, r, blur):
        """Even the bare skin inside a ball (radius r mm, fading over its outer half) by `blur` mm: only before forms are laid on it. Several places close together: one pass along their line (one after the other leaves a chain of dents)."""
        middle = np.atleast_2d(np.asarray(middle, float))
        cut, g = s.region(middle.min(0) - r, middle.max(0) + r)
        w = np.clip(2 - 2 * (cKDTree(middle).query(g.reshape(-1, 3), workers=-1)[0].reshape(g.shape[:-1]) if len(middle) > 1 else np.linalg.norm(g - middle[0], axis=-1)) / r, 0, 1)
        w = w * w * (3 - 2 * w)
        s.f[cut] += (w * (gaussian_filter(s.f[cut], blur / s.step) - s.f[cut])).astype(F32)

    def soften(s, form, middle, r, blur):
        """The same on a form that is not laid yet, round one place or many: what lies near it on the piece does not run into it."""
        cut, d = form
        g = np.stack(np.meshgrid(*[s.lo[k] + np.arange(cut[k].start, cut[k].start + d.shape[k]) * s.step for k in range(3)], indexing='ij'), -1)
        w = np.clip(2 - 2 * cKDTree(np.atleast_2d(middle)).query(g.reshape(-1, 3), workers=-1)[0].reshape(d.shape) / r, 0, 1)
        w = w * w * (3 - 2 * w)
        even = gaussian_filter(d, blur / s.step)
        return cut, d + w * (2 * even - gaussian_filter(even, blur / s.step) - d)      # evened twice against itself: the small wrinkles go, the bulk stays

    def meet(s, line, wide, even=0):
        """Bring the skin to a line lying near it, fading out over `wide` mm and towards the line's ends. even: mm over which
        the shift is evened, for a line with a corner in it."""
        cut, g = s.region(line.min(0) - 2.5 * wide, line.max(0) + 2.5 * wide)
        far, i = cKDTree(line).query(g.reshape(-1, 3), workers=-1)
        t = np.linspace(0, 1, len(line))
        off = gaussian_filter1d(map_coordinates(s.f, ((line - s.lo) / s.step).T, order=1), len(line) / 12, mode='nearest')
        off = (np.clip(off, -.6, .3) * np.clip(4 * np.minimum(t, 1 - t), 0, 1))[i] * np.exp(-(far / wide) ** 2)
        f, off = s.f[cut], off.reshape(g.shape[:3])
        if even:
            off = gaussian_filter(off, even / s.step)
        s.f[cut] = np.where(np.abs(f) < BAND, np.clip(f - off.reshape(f.shape), -BAND, BAND), f)

    def score(s, line, deep, wide):
        """A fine even line pressed into the skin."""
        t = np.linspace(0, 1, len(line))
        line = CubicSpline(t, line)(np.linspace(0, 1, 600))
        cut, g = s.region(line.min(0) - 1, line.max(0) + 1)
        far, i = (q.reshape(g.shape[:3]) for q in cKDTree(line).query(g.reshape(-1, 3), workers=-1))
        s.f[cut] += (deep * np.clip(8 * np.minimum(i / 599, 1 - i / 599), 0, 1) * np.exp(-(far / wide) ** 2)).astype(F32)          # runs out at both ends

    def plane(s, edge, foot, out, hollow=.0):
        """A plane cut in between two lines, from an edge on the skin down to its foot under it: takes off what stands outside. `out`: roughly outward; `hollow`: mm it sinks in the middle."""
        edge, foot = np.asarray(edge, float), np.asarray(foot, float)
        n, m = 160, 60
        on = lambda q: np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(q)), a) for a in q.T], 1)
        a, b, u = on(edge), on(foot), np.linspace(0, 1, m)[:, None, None]
        q = a * (1 - u) + b * u
        nrm = np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1))
        nrm /= np.linalg.norm(nrm, axis=2, keepdims=True) + 1e-9
        nrm *= np.sign((nrm @ np.asarray(out, float)).sum())
        nrm = gaussian_filter(nrm, (0, 6, 0))
        nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
        q = q - nrm * hollow * 4 * u * (1 - u)
        rim = np.zeros((m, n), bool)
        rim[:, [0, -1]] = rim[[0, -1]] = True
        way = q[:, -1] - q[:, -2], q[:, 0] - q[:, 1]
        cut, g = s.region(q.min((0, 1)) - 1.6, q.max((0, 1)) + 1.6)
        p = g.reshape(-1, 3)
        far, i = cKDTree(q.reshape(-1, 3)).query(p, distance_upper_bound=1.6, workers=-1)
        k = np.isfinite(far)
        i, o = i[k], np.full(len(p), BAND)
        v = p[k] - q.reshape(-1, 3)[i]
        h = (v * nrm.reshape(-1, 3)[i]).sum(1)               # over the plane
        past = np.linalg.norm(v - h[:, None] * nrm.reshape(-1, 3)[i], axis=1) * rim.ravel()[i]
        o[k] = np.maximum(-h, 2 * past - .05 - .5 * h.clip(0))
        return cut, np.clip(o, -BAND, BAND).reshape(g.shape[:3])

    def swell(s, p, half, long, n, high):
        """Raise the skin round a place by `high` mm at most, softly: `half` mm along `long` and across it (there it is down to a third)."""
        x = np.asarray(long, float) - np.asarray(n) * (np.asarray(long) @ n)
        x /= np.linalg.norm(x)
        r = 2.6 * max(half)
        cut, g = s.region(np.asarray(p) - r, np.asarray(p) + r)
        d = g - p
        u = ((d @ x) / half[0]) ** 2 + ((d @ np.cross(n, x)) / half[1]) ** 2 + ((d @ n) / max(half)) ** 2
        f = s.f[cut]
        s.f[cut] = np.where(np.abs(f) < BAND, np.clip(f - high * np.exp(-1.1 * u), -BAND, BAND), f).astype(F32)

    def fall(s, line, out, n, deep, wide, edge=.25, flat=False):
        """Let the skin fall away on one side (`out`) of a line on it: steepest at the line, `deep` mm (one per point) at `wide` mm, then running out.
        flat: past `wide` it stays down, a plane beside the edge, and comes back only slowly."""
        g = np.argwhere(np.abs(s.f) < BAND)
        q = g * s.step + s.lo
        e = np.linspace(0, len(line) - 1, 20 * len(line))    # nearest on the line itself, not on its few points: else the edge is scalloped
        far = cKDTree(np.stack([np.interp(e, np.arange(len(line)), line[:, j]) for j in range(3)], 1)).query(q, workers=-1)[0]
        k = far < 5 * wide
        g, q, far = g[k], q[k], far[k]
        w = np.exp(-(((q[:, None] - line) ** 2).sum(-1) - far[:, None] ** 2) / .8 ** 2)      # neighbours along the line share: no jump inside its bend
        w /= w.sum(1, keepdims=True)
        side = np.einsum('ij,ijk,jk->i', w, q[:, None] - line, out)
        away = np.einsum('ij,ijk,jk->i', w, q[:, None] - line, n)
        u = np.sqrt(np.clip(far ** 2 - away ** 2, 0, None)) * np.tanh(side / np.maximum(far, .05) * 4)
        u = edge * np.logaddexp(0, u / edge) / wide          # the edge itself stays a little round
        i = tuple(g.T)
        fade = (1 - (far / (5 * wide)) ** 2) ** 2
        for end, d in ((line[0], line[0] - line[2]), (line[-1], line[-1] - line[-3])):      # past its ends
            fade *= np.exp(-(np.clip((q - end) @ d / np.linalg.norm(d), 0, None) / 1.6) ** 2)
        s.f[i] = np.clip(s.f[i] + w @ deep * (np.tanh(1.3 * u) if flat else u * np.exp(1 - u)) * fade, -BAND, BAND)

    def crease(s, line, out, deep, roll, run, bend=2.):
        """One form rolls under and meets a flat in a sharp valley: before the line the skin turns down over `roll` mm to `deep`, steepest at the
        line; on its `out` side it lies flat and comes back up over `run` mm. deep, roll, run: one per point; deep 0 at an end lets it run out. bend: 2 a round roll, towards 1 a plane with an edge above it."""
        g = np.argwhere(np.abs(s.f) < BAND)
        q = g * s.step + s.lo
        e, m = np.linspace(0, len(line) - 1, 30 * len(line)), np.arange(len(line))
        fine = lambda a: np.stack([np.interp(e, m, k) for k in np.asarray(a).T], 1)
        line, out = fine(line), fine(out)
        far, i = cKDTree(line).query(q, workers=-1, distance_upper_bound=1.5 * max(np.max(roll), np.max(run)))
        k = np.isfinite(far)
        g, q, i = g[k], q[k], i[k]
        deep, roll, run = (np.interp(e, m, a)[i] for a in (deep, roll, run))
        d = q - line[i]
        u = (d * out[i]).sum(1)
        way = np.gradient(line, axis=0)
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        past = np.abs((d * way[i]).sum(1)) * ((i == 0) | (i == len(line) - 1))
        if bend < 1.5:                                       # a plane that falls to the line from an edge a little round
            x = np.where(u < 0, np.minimum(.07 * np.logaddexp(0, (1 + u / roll) / .07), 1) * np.clip(1.5 + u / roll, 0, .5) * 2, np.clip(1 - u / run, 0, 1) ** 2.2)
        else:
            x = np.where(u < 0, np.clip(1 + u / roll, 0, 1) ** bend, np.clip(1 - u / run, 0, 1) ** 1.25)
        i = tuple(g.T)
        move = deep * x * np.exp(-(past / .8) ** 2)
        if bend < 1.5:                                       # inside a bend of the line neighbours answer to far apart places of it: even that out, away from the line itself
            lo = g.min(0)
            m, on = (np.zeros(g.max(0) - lo + 1, F32) for _ in range(2))
            j = tuple((g - lo).T)
            m[j], on[j] = move, 1
            soft = (gaussian_filter(m, .35 / s.step) / np.maximum(gaussian_filter(on, .35 / s.step), 1e-3))[j]
            w = np.clip((np.linalg.norm(d, axis=1) - .25) / .8, 0, 1)
            move = move * (1 - w) + soft * w
        s.f[i] = np.clip(s.f[i] + move, -BAND, BAND)

    def swept(s, line, n1, n2, reach, face=None, end=.4, run_out=0):
        """A swept convex section given by its tangents: reach[i, k] = how far the section at place i goes in direction k of an even fan from n1 to n2.
        `face` cuts a plane in with true edges: (one edge, the other, share there 0..1, depth(share across, mm across)). The last end is cut square, its edge rounded by `end`."""
        r = np.abs(reach).max() + 1
        cut, g = s.region(line.min(0) - r, line.max(0) + r)
        q = g.reshape(-1, 3)
        out = np.full(len(q), BAND)
        far, i = cKDTree(line).query(q, distance_upper_bound=r + .5, workers=-1)
        k = np.isfinite(far)
        i, v = i[k], q[k] - line[i[k]]
        along = np.cross(n1, n2)
        along = along * np.sign((along * np.gradient(line, axis=0)).sum(1, keepdims=True))
        x, y, z = ((v * n[i]).sum(1) for n in (n1, n2, along))
        m = reach.shape[1]
        d = np.full(len(x), -9.)
        for j in range(m):
            t = 2 * np.pi * j / m
            np.maximum(d, x * np.cos(t) + y * np.sin(t) - reach[i, j], out=d)
        if face is not None:
            one, two, there, deep = face
            e = [np.stack([((w - line) * n).sum(1) for n in (n1, n2)], 1) for w in (one, two)]
            over = e[1] - e[0]
            wide = np.maximum(np.linalg.norm(over, axis=1), 1e-3)
            over = over / wide[:, None]
            up = np.stack([-over[:, 1], over[:, 0]], 1)
            up *= np.sign((up * (e[0] + e[1])).sum(1, keepdims=True))
            u = np.stack([x, y], 1) - e[0][i]
            a = (u * over[i]).sum(1)
            d = np.maximum(d, (u * up[i]).sum(1) + deep(a / wide[i], a) * there[i] * np.clip((len(line) - 1 - i) * np.linalg.norm(line[-1] - line[-2]) / max(run_out, 1e-6) - .4, 0, 1) - np.where(there[i] > 0, 2.2 * (1 - there[i]) ** 1.5, 9))
        near = i > len(line) * .9
        rest = np.where(i == 0, np.abs(z), np.where(near, (q[k] - line[-1]) @ along[-1], -9.))
        a, b = d + end, rest + end
        out[k] = np.where(near, np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - end, np.maximum(d, np.where(i == 0, rest, -9)))
        return cut, np.clip(out, -BAND, BAND).reshape(g.shape[:3])

    def behind(s, form, line, ahead, wide):
        """The part of a form on the `ahead` side of a line drawn on the skin, cut straight in; the form's own skin comes to the line over `wide` mm."""
        cut, d = form
        g = np.stack(np.meshgrid(*[s.lo[k] + np.arange(cut[k].start, cut[k].start + d.shape[k]) * s.step for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
        n = s.onto(line)[1].mean(0)
        n /= np.linalg.norm(n)
        a, b = np.array([0, .4, -.9]), line[-1] - line[-2]      # past its start it goes back over the top
        t = np.linspace(8, .1, 40)[:, None]
        long = np.vstack([line[0] + a / np.linalg.norm(a) * t, line, line[-1] + b / np.linalg.norm(b) * t[::-1]])
        long[:60] = gaussian_filter1d(long, 6, axis=0, mode='nearest')[:60]        # no kink where the line starts
        flat = lambda q: q - (q @ n)[:, None] * n
        along = np.gradient(flat(long), axis=0)
        side = np.cross(along, n)
        side *= np.sign((side @ ahead).sum())
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        i0 = i = cKDTree(flat(long)).query(flat(g), workers=-1)[1]
        past = ((flat(g) - flat(long)[i]) * side[i]).sum(1)
        far, i = cKDTree(line).query(g, workers=-1)
        past += 2 * np.clip((g - line.mean(0)) @ ahead - 2, 0, None) + 20 * np.clip(far - 7, 0, None)       # cut only beside the line itself
        at = ((line - s.lo) / s.step - [k.start for k in cut]).T
        off = gaussian_filter1d(np.clip(map_coordinates(d, at, order=1, mode='nearest'), -.6, .6), len(line) / 12, mode='nearest')
        off *= np.clip(np.linspace(0, 5, len(line)), 0, 1)
        d = d - (off[i] * np.exp(-(far / wide) ** 2)).reshape(d.shape)
        past = past.reshape(d.shape)                        # past the line's start no cut face: the form rounds down into the skull
        soft = np.maximum(np.interp(i0, [15, 42], [3., .02]) * np.clip((6 - far) / 3, 0, 1), .02).reshape(d.shape)
        h = np.clip(.5 + .5 * (-past - d) / soft, 0, 1)
        return cut, d * (1 - h) - past * h + soft * h * (1 - h)

    def onto(s, p):
        """Places near the skin, moved onto it, with the outward direction."""
        f, p = gaussian_filter(s.f, .15 / s.step), np.array(p, float)
        slope = np.gradient(f, s.step)
        at = lambda a: map_coordinates(a, ((p - s.lo) / s.step).T, order=1, mode='nearest')
        for _ in range(20):
            n = np.stack([at(g) for g in slope], 1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            p -= n * np.clip(at(s.f), -.3, .3)[:, None]
        if np.abs(at(s.f)).max() > .05:
            raise ValueError(f'not on the skin: {at(s.f).round(2)}')
        return p, n

    def hit(s, eye, rays, some=False):
        """Where sight lines meet the clay, and the outward direction there. `some`: only those that do."""
        at = lambda p, f: map_coordinates(f, ((p - s.lo) / s.step).T, order=1, mode='nearest')
        t = np.full(len(rays), np.linalg.norm(eye - (s.lo + s.shape * s.step / 2)) - 32.)
        for i in range(220):
            t = t + np.clip(at(eye + rays * t[:, None], s.f), -.3, BAND) * (.8 if i < 160 else .2)         # small steps at the end: a weld leaves the field steep
        p = eye + rays * t[:, None]
        if some:
            p = p[np.abs(at(p, s.f)) < .05]
        elif np.abs(at(p, s.f)).max() > .1:
            raise ValueError(f'sight lines miss the clay: {np.abs(at(p, s.f)).round(1)}')
        f = gaussian_filter(s.f, .4 / s.step)
        e = np.eye(3) * .2
        n = np.stack([at(p + k, f) - at(p - k, f) for k in e], 1)
        return p, n / np.linalg.norm(n, axis=1, keepdims=True)

    def mesh(s, blur=.07):
        f = gaussian_filter(s.f, blur / s.step)              # mm: the same skin on any grid
        v, F, _, _ = marching_cubes(f, 0)
        n = np.stack([map_coordinates(np.gradient(f, axis=a), v.T, order=1) for a in range(3)], 1)
        return v * s.step + s.lo, F, n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
