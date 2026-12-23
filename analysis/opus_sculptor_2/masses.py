"""The head's masses in clay: every traced valley and crest is laid on the envelope of base.py, the skin between them is round.

    ../../.venv/bin/python masses.py view1.jpg view2.jpg out.png [grid]     # the look, the misses in mm; out.npz: the head's points

Between a valley and the crests beside it the skin rises by a share t that solves the plain heat equation (0 on every valley, 1 on
every crest), so forms swell and thin with the space the lines leave them, run into each other, and have no edge of their own.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numba as nb
import numpy as np
import scipy.sparse as sp
from PIL import Image, ImageDraw
from scipy.interpolate import splev, splprep
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

import base
import traces
from form import BALLS, BESIDE_A_BALL, FULL, MOUTH_B, MOUTH_SIZE, SOFT, STROKES, SWELL, WIDE, DEPTH, EXTRA, HALVES, HIDDEN, JOINED, MEASURED_ONLY, MOUTH, RINGS, ROUND, ROUND_THE_END

BOX = {'A': (440, 225, 1060, 705), 'B': (960, 1520, 1810, 2110)}


@nb.njit(cache=True)
def raster(px, z, att, faces, w, h):
    zb = np.full((h, w), -1e30)
    out = np.full((h, w, att.shape[1]), np.nan)
    for f in range(len(faces)):
        i, j, k = faces[f]
        x0, y0, x1, y1, x2, y2 = px[i, 0], px[i, 1], px[j, 0], px[j, 1], px[k, 0], px[k, 1]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        for y in range(max(0, int(np.ceil(min(y0, y1, y2)))), min(h - 1, int(max(y0, y1, y2))) + 1):
            for x in range(max(0, int(np.ceil(min(x0, x1, x2)))), min(w - 1, int(max(x0, x1, x2))) + 1):
                a = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / den
                b = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / den
                c = 1 - a - b
                if a < -1e-9 or b < -1e-9 or c < -1e-9:
                    continue
                d = a * z[i] + b * z[j] + c * z[k]
                if d > zb[y, x]:
                    zb[y, x] = d
                    for q in range(att.shape[1]):
                        out[y, x, q] = a * att[i, q] + b * att[j, q] + c * att[k, q]
    return out


def smooth(points, n=600):
    p = np.asarray(points, float)
    if len(p) < 4:
        e = np.linspace(0, len(p) - 1, n)
        return np.stack([np.interp(e, np.arange(len(p)), p[:, i]) for i in (0, 1)], 1)
    return np.stack(splev(np.linspace(0, 1, n), splprep(p.T, s=len(p) * .4)[0]), 1)


def tidy(q, m, soft):
    """A line on the grid, its joints evened over `soft` cells."""
    w = q.copy()
    w[:, 1] = q[0, 1] + np.r_[0, np.cumsum((np.diff(q[:, 1]) + m / 2) % m - m / 2)]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(w, axis=0), axis=1))]
    w = np.stack([np.interp(np.arange(0, s[-1], .5), s, w[:, i]) for i in (0, 1)], 1)
    e = gaussian_filter1d(w, soft * 2, axis=0, mode='nearest')
    e[0], e[-1] = w[0], w[-1]
    e[:, 1] %= m
    return e


READ = {'A': .45, 'B': .45}    # mm per mm: a valley's line in the photo is where the form in front hides it: this share of the way down


class Head:
    fix, moved = {}, {}

    def __init__(s, n):
        import json
        s.n, s.m = n, int(n * 1.75)
        s.cams = dict(zip('AB', base.head_cams()))
        line, _ = base.axis(s.cams['A'])
        x = np.array(json.loads(base.KEPT.read_text()))
        s.P = base.body(line, x, s.n, s.m)
        du = np.gradient(s.P, axis=0)
        dv = np.roll(s.P, -1, 1) - np.roll(s.P, 1, 1)
        nrm = np.cross(dv, du)
        nrm[-1] = nrm[-2].mean(0)
        nrm /= np.linalg.norm(nrm, axis=2, keepdims=True) + 1e-12
        if (nrm * (s.P - s.P.mean(1, keepdims=True))).sum(-1).mean() < 0:
            nrm = -nrm
        s.N = gaussian_filter(nrm, (2, 2, 0), mode=('nearest', 'wrap', 'nearest'))
        s.N /= np.linalg.norm(s.N, axis=2, keepdims=True)
        i, j = np.meshgrid(np.arange(s.n - 1), np.arange(s.m), indexing='ij')
        k = (j + 1) % s.m
        q = lambda a, b: (a * s.m + b).ravel()
        s.F = np.vstack([np.stack([q(i, j), q(i + 1, j), q(i, k)], 1), np.stack([q(i, k), q(i + 1, j), q(i + 1, k)], 1)])
        s.hu = np.linalg.norm(du, axis=2)
        s.hv = np.linalg.norm(dv, axis=2) / 2
        s.H = np.zeros((s.n, s.m))

    def faces(s):
        i, j = s.F // s.m, s.F % s.m
        return s.F[(i > s.rim[j]).any(1)] if hasattr(s, 'rim') else s.F

    def points(s):
        p = s.P + s.N * s.H[..., None]
        if hasattr(s, 'rim'):                                         # the rows before the rim lie on it: a clean edge
            i, j = np.meshgrid(np.arange(s.n), np.arange(s.m), indexing='ij')
            i = np.maximum(i, s.rim[None])
            p = np.stack([map_coordinates(p[..., k], [i, j], order=1, mode='nearest') for k in range(3)], -1)
        return p

    def picture(s, view, k, extra=(), level=None):
        """u, cos phi, sin phi, normal, height and any extra fields at every pixel of the view's box, k px to a photo px."""
        b = BOX[view]
        p = s.points() if level is None else s.P + s.N * level
        du, dv = np.gradient(p, axis=0), np.roll(p, -1, 1) - np.roll(p, 1, 1)
        n = np.cross(dv, du)
        n *= np.sign((n * s.N).sum(-1, keepdims=True))
        n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-12
        u, v = np.meshgrid(np.arange(s.n, dtype=float), np.arange(s.m) * 2 * np.pi / s.m, indexing='ij')
        att = np.concatenate([np.stack([u, np.cos(v), np.sin(v)], -1), n, s.H[..., None], *(e[..., None] for e in extra)], -1)
        px, z = s.cams[view].project(p.reshape(-1, 3))
        return raster((px - b[:2]) * k, z, att.reshape(len(px), -1), s.faces() if level is None else s.F, int((b[2] - b[0]) * k), int((b[3] - b[1]) * k))

    def read(s, pic, view, k, px):
        """Pixels of a view to grid places (u, v); one just off the head goes to the head's nearest pixel."""
        b = BOX[view]
        q = np.round((np.asarray(px, float) - b[:2]) * k).astype(int)
        q = np.clip(q, 0, np.array(pic.shape[1::-1]) - 1)
        miss = np.isnan(pic[..., 0])
        if not hasattr(s, '_near'):
            s._near = {}
        if id(pic) not in s._near:
            s._near[id(pic)] = distance_transform_edt(miss, return_distances=False, return_indices=True)
        y, x = s._near[id(pic)][:, q[:, 1], q[:, 0]]
        a = pic[y, x]
        return np.stack([a[:, 0], np.arctan2(a[:, 2], a[:, 1]) % (2 * np.pi) / (2 * np.pi) * s.m], 1)

    def solve(s, fixed, value, leak=0.):
        """The heat equation over the head's skin, held to `value` where `fixed`."""
        n, m = s.n, s.m
        ids = np.arange(n * m).reshape(n, m)
        cu = ((s.hv[1:] + s.hv[:-1]) / (s.hu[1:] + s.hu[:-1])).ravel()
        cv = ((s.hu + np.roll(s.hu, -1, 1)) / (s.hv + np.roll(s.hv, -1, 1) + 1e-6)).ravel()
        cu, cv = np.clip(cu, 1e-4, 1e4), np.clip(cv, 1e-4, 1e4)
        a = np.r_[ids[:-1].ravel(), ids.ravel()]
        b = np.r_[ids[1:].ravel(), np.roll(ids, -1, 1).ravel()]
        w = np.r_[cu, cv]
        L = sp.coo_matrix((np.r_[w, w], (np.r_[a, b], np.r_[b, a])), (n * m, n * m)).tocsr()
        d = np.asarray(L.sum(1)).ravel()
        A = sp.diags(d + leak * (s.hu * s.hv).ravel()) - L
        free = ~fixed.ravel()
        x = np.where(fixed, value, 0).ravel().astype(float)
        rhs = -(A[free][:, ~free] @ x[~free])
        x[free] = splu(A[free][:, free].tocsc(), permc_spec='MMD_AT_PLUS_A', options=dict(SymmetricMode=True, DiagPivotThresh=0)).solve(rhs)
        return x.reshape(n, m)

    def lay(s):
        """Lines from the photos onto the grid, then the heights."""
        if not hasattr(s, 'kept'):
            s.kept = {}                                          # the envelope never changes: its pictures are kept
        kept = s.kept

        def pic(v, level):
            key = v, round(level * 5) / 5
            if key not in kept:
                kept[key] = s.picture(v, 2, level=key[1])
            return kept[key]
        got = {}
        m = s.m
        wrap = lambda d: (d + m / 2) % m - m / 2
        for name, v, kind, p in traces.LINES + EXTRA:
            if (name, v) in MEASURED_ONLY or kind == 'M':
                continue
            if v == 'B' and name in HALVES:
                p = p[:HALVES[name]]
            q = smooth(p) + s.fix.get((name, v), 0)
            on = ~np.isnan(pic(v, 0)[..., 0])
            c = np.round((q - BOX[v][:2]) * 2).astype(int)
            c = np.clip(c, 0, np.array(on.shape[::-1]) - 1)
            keep = on[c[:, 1], c[:, 0]]
            got[name, v] = kind, s.read(pic(v, READ[v] * float(np.mean(DEPTH.get((name, v), DEPTH[name]))) if kind == 'V' else float(np.mean(DEPTH.get((name, v), DEPTH[name]))) if kind == 'C' else 0), v, 2, q[keep] if keep.sum() > 20 else q)
        mid = s.read(pic('B', 0), 'B', 2, np.array([(1168, 1905)]))[0, 1]
        for name in HALVES:
            kind, q = got[name, 'B']
            q = q[:max(int(np.argmax(np.abs(wrap(q[:, 1] - mid)) < 2)) or len(q), 20)]                  # up to the middle, not past it
            o = np.stack([q[::-1, 0], (2 * mid - q[::-1, 1]) % m], 1)
            got[name, 'B'] = kind, tidy(np.vstack([q, o]), m, 3)
        runs = []
        q, own, look = [], [], []
        for k, name in enumerate(RINGS):                             # four parallel rings of one common shape
            for v in 'AB':
                x = got[name, v][1]
                q.append(x[::6])
                own.append(np.full(len(x[::6]), k))
                at = np.clip(x[::6, 0].astype(int), 0, s.n - 1), x[::6, 1].astype(int) % m
                d = s.cams[v].eye - s.P[at]
                look.append(np.clip((s.N[at] * d).sum(-1) / np.linalg.norm(d, axis=-1), .02, 1))       # read worse the more it turns away
        q, own = np.vstack(q), np.concatenate(own)
        form = lambda a: np.stack([np.cos(a), np.sin(a), np.cos(2 * a), np.sin(2 * a), np.cos(3 * a), np.sin(3 * a)], 1)
        look = np.concatenate(look)
        turn = form(q[:, 1] * 2 * np.pi / m)
        full = np.hstack([np.eye(len(RINGS))[own], turn] + [turn[:, :2] * (own == k)[:, None] for k in range(len(RINGS))])
        w = look
        stiff = np.diag([0] * (len(RINGS) + 2) + [2, 2, 4, 4] + [1] * 2 * len(RINGS)).astype(float)       # nothing is seen under the jaw: no waves there
        for _ in range(8):
            c = np.linalg.lstsq(np.vstack([full * w[:, None], stiff]), np.r_[q[:, 0] * w, np.zeros(len(stiff))], rcond=None)[0]
            w = look / np.sqrt(1 + ((full @ c - q[:, 0]) / 6) ** 2)
        e = np.linspace(0, 2 * np.pi, 2 * m)
        ring = lambda k, a: c[k] + form(a) @ c[len(RINGS):][:6] + form(a)[:, :2] @ c[len(RINGS) + 6 + 2 * k:][:2]
        runs.append(('collar 0', 'V', np.stack([np.maximum(ring(0, e) - .35 * s.n / 19.6, 0), e * m / 2 / np.pi], 1)))      # the first ring's outer foot
        for k, name in enumerate(RINGS):
            runs.append((name, got.pop((name, 'A'))[0], np.stack([ring(k, e), e * m / 2 / np.pi], 1)))
            got.pop((name, 'B'))
        edge = ring(3, np.arange(m) * 2 * np.pi / m)
        s.knot(got)
        for (name, v), (kind, x) in got.items():                      # nothing of the head runs into the collar
            x[:, 0] = np.maximum(x[:, 0], ring(3, x[:, 1] * 2 * np.pi / m) + (.35 if kind == 'C' else .15) * s.n / 19.6)
        facing = (s.N * (s.cams['B'].eye - s.P)).sum(-1) / np.linalg.norm(s.cams['B'].eye - s.P, axis=-1)
        jaw = lambda q: abs(wrap(q[1] - m / 2))
        for name in HIDDEN:                                        # the +Z line, on under the jaw, up the -Z cheek out of sight, then view 2's
            kind, a = got.pop((name, 'A'))
            if jaw(a[0]) < jaw(a[-1]):
                a = a[::-1]
            a = a[:int(len(a) * .93)]                                                    # its last bit lies on the photo's edge, badly read
            q = np.stack([a[::-1, 0], (-a[::-1, 1]) % m], 1)                             # from the jaw up the other cheek
            out = facing[np.clip(q[:, 0].astype(int), 0, s.n - 1), q[:, 1].astype(int) % m] < 0
            q = q[:max(int(np.argmin(out)) if not out.all() else len(q), 5)]
            chain = [a]
            if (name, 'B') in got:
                b = got.pop((name, 'B'))[1]
                if jaw(b[0]) > jaw(b[-1]):
                    b = b[::-1]
                d = np.array([b[0, 0] - q[-1, 0], wrap(b[0, 1] - q[-1, 1])])
                chain += [q + d * np.linspace(0, 1, len(q))[:, None] ** 1.5, b]
            else:
                chain.append(q[:int(len(q) * .8)])
            runs.append((name, kind, tidy(np.vstack(chain), m, .5 / 19.6 * s.n)))
        for name, a, b in ROUND_THE_END:
            if name in HIDDEN:                                     # already one line under the jaw: close it over the nose
                i = [r[0] for r in runs].index(name)
                kind, q = runs.pop(i)[1:3]
                q = q[int(len(q) * (1 - a) / 2):int(len(q) * (1 + b) / 2)]
                k = len(q) // 2                                    # the joint lies under the jaw, where nothing is near
                q = np.vstack([q[k:], q[:k + 1]])
            else:
                (kind, x), (_, y) = got.pop((name, 'A')), got.pop((name, 'B'))
                q = np.vstack([x[:int(len(x) * a)], y[:int(len(y) * b)][::-1]])
            runs.append((name, kind, tidy(q, m, .8 / 19.6 * s.n)))
        for (na, va, ia), (nc, vc, ic) in JOINED:
            pick = {r[0]: r[2] for r in runs}
            end = lambda n, v, i: got[n, v][1][int(i / 9 * (len(got[n, v][1]) - 1)) if i > 0 else i] if (n, v) in got else pick[n][0 if v == 'A' else -1]
            a, b = end(na, va, ia), end(nc, vc, ic)
            e = np.linspace(0, 1, 400)[:, None]
            runs.append((na, 'V', a + np.array([b[0] - a[0], wrap(b[1] - a[1])]) * e))
        runs += [(name, kind, q, v) for (name, v), (kind, q) in got.items() if kind != 'G']
        dug = np.vstack([r[2][len(r[2]) // 16:-(len(r[2]) // 16) or None:2] for r in runs if r[1] == 'V' and not r[0].startswith('collar')])
        on = lambda q: np.stack([map_coordinates(s.P[..., k], q.T, order=1, mode='grid-wrap') for k in range(3)], 1)
        dug = dug[dug[:, 0] < s.n - 2]
        tree = cKDTree(on(dug))
        for r in runs:                                                # a crest keeps half a millimetre from every valley: broad backs, no knife edges
            if r[1] == 'C' and r[0] not in RINGS:
                q = r[2]
                for _ in range(3):
                    d, i = tree.query(on(q))
                    away = np.stack([q[:, 0] - dug[i, 0], wrap(q[:, 1] - dug[i, 1])], 1)
                    push = gaussian_filter1d(away * np.clip(.5 / np.maximum(d, .15) - 1, 0, 2)[:, None], 14, axis=0, mode='nearest')
                    q[:] = q + push
                    q[:, 0] = np.clip(q[:, 0], 0, s.n - 2)
                    q[:, 1] %= m
        val = {k: np.full((s.n, s.m), np.nan) for k in 'VC'}
        tight = np.zeros((s.n, s.m), bool)                              # the collar's ridges do lie that close
        for name, kind, q, *side in runs:
            side = side[0] if side else 'A'
            deep = DEPTH.get((name, side), DEPTH[name])
            h = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, np.size(deep)), np.atleast_1d(deep))
            seg = np.arange(0, len(q) - 1, .12)
            w = q.copy()
            w[:, 1] = q[0, 1] + np.r_[0, np.cumsum(wrap(np.diff(q[:, 1])))]
            i, j = (np.interp(seg, np.arange(len(q)), w[:, c]) for c in (0, 1))
            i, j = np.clip(np.round(i).astype(int), 0, s.n - 1), np.round(j).astype(int) % m
            val[kind][i, j] = np.interp(seg, np.arange(len(q)), h)
            if name in RINGS and kind == 'C':
                tight[i, j] = True
        hit = {k: ~np.isnan(v) for k, v in val.items()}
        c, v = np.argwhere(hit['C'] & ~tight), np.argwhere(hit['V'])
        d = cKDTree(s.P[tuple(v.T)]).query(s.P[tuple(c.T)])[0]
        hit['C'][tuple(c[d < .15].T)] = False                          # a crest never runs into a valley: it fades out before
        for name, at, high, shoulder in FULL:
            q = np.vstack([s.read(pic(v, 0), v, 2, np.array([px])) for v, px in at])
            q[:, 1] = q[0, 1] + wrap(q[:, 1] - q[0, 1])
            q = tidy(np.vstack([q, q[:1]]), m, .3 / 19.6 * s.n)
            q[:, 1] = q[0, 1] + wrap(q[:, 1] - q[0, 1])
            inside = s.inside(q)
            inside[tree.query(s.P.reshape(-1, 3), distance_upper_bound=2.)[0].reshape(s.n, m) < shoulder] = False
            hit['C'] |= inside & ~hit['V']
            val['C'][inside] = high
        t_fixed = hit['V'] | hit['C']
        with ThreadPoolExecutor(3) as ex:
            jobs = [ex.submit(s.solve, t_fixed, hit['C'].astype(float)), ex.submit(s.solve, hit['V'], np.nan_to_num(val['V']), 1e-4),
                    ex.submit(s.solve, hit['C'], np.nan_to_num(val['C']), .12)]
            t, low, top = (j.result() for j in jobs)
        t = np.clip(t, 0, 1)
        r = (1 - (1 - t) ** ROUND[0]) ** ROUND[1]
        H = low + (top - low) * r
        cell = 19.6 / s.n
        H = gaussian_filter(H, .07 / cell, mode=('nearest', 'wrap'))
        far = np.clip((edge + .3 / cell - np.arange(s.n)[:, None]) * cell / .2, 0, 1)
        H = H * (1 - far) + gaussian_filter1d(H, .4 / cell, axis=1, mode='wrap') * far        # the collar was turned: nothing jumps along it
        for v, px, wide, high in SWELL:
            q = s.read(pic(v, 0), v, 2, np.array([px]))[0].round().astype(int)
            H = H + high * np.exp(-(np.linalg.norm(s.P - s.P[q[0], q[1] % m], axis=-1) / wide) ** 2)
        for name, v, px, wide, high, rise, deep in BALLS:
            H = s.ball(H, s.read(pic(v, high), v, 2, np.reshape(px, (-1, 2))), wide, high, rise, deep)
        for name, v, px, wide, high, rise, groove in STROKES:
            H = s.stroke(H, s.read(pic(v, float(np.mean(high))), v, 2, smooth(px, 1200)), wide, high, rise, groove)
        for (name, v), (kind, q) in got.items():
            if kind == 'G':
                g = np.stack([map_coordinates(s.P[..., k], q[::3].T, order=1, mode='nearest') for k in range(3)], 1)
                d, i = cKDTree(g).query(s.P.reshape(-1, 3), distance_upper_bound=1.0)
                deep = np.interp(np.arange(len(g) + 1), np.linspace(0, len(g) - 1, np.size(DEPTH[name])), np.atleast_1d(DEPTH[name]))
                H = H + (np.exp(-(np.minimum(d, 9) / WIDE.get(name, .2)) ** 2) * deep[i]).reshape(H.shape)
        poly = s.read(pic('A', -.2), 'A', 2, smooth(traces.MOUTH_A + traces.MOUTH_A[:1], 200))
        poly = poly.mean(0) + (poly - poly.mean(0)) * MOUTH_SIZE
        far = s.read(pic('B', 0), 'B', 2, np.array([MOUTH_B]))[0]
        for q in (poly, far + (poly - poly.mean(0)) * [1, -1]):
            H = s.dent(H, q, *MOUTH)
        for v, px, reach, blur in SOFT:
            q = s.read(pic(v, 0), v, 2, np.array([px]))[0].round().astype(int)
            w = np.exp(-(np.linalg.norm(s.P - s.P[q[0], q[1] % m], axis=-1) / reach) ** 4)
            across = blur * s.m / (s.hv[q[0]].sum())                       # the head narrows: a mm is more cells there
            H = H * (1 - w) + gaussian_filter(H, (blur / cell, across), mode=('nearest', 'wrap')) * w
        s.H = gaussian_filter(H, .06 / cell, mode=('nearest', 'wrap'))
        rim = runs[0][2]
        s.rim = np.interp(np.arange(s.m), rim[:, 1], rim[:, 0])             # the head ends here: the hoop runs out of it
        s.hit = hit

    def knot(s, got):
        """Valleys that share a point in the photo share it on the head too."""
        px = {(n, v): np.array(p, float) for n, v, kind, p in traces.LINES if kind == 'V' and (n, v) in got and n not in HALVES and n != 'palmette|crown'}
        for key, p in px.items():
            for end in (0, -1):
                for other, o in px.items():
                    d = np.linalg.norm(o - p[end], axis=1)
                    if other == key or other[1] != key[1] or d.min() > 1:
                        continue
                    a, b = got[key][1], got[other][1]
                    i = int(d.argmin())
                    tip = i in (0, len(o) - 1)
                    to = b[-1 if i else 0] if tip else b[int(np.hypot(b[:, 0] - a[end, 0], (b[:, 1] - a[end, 1] + s.m / 2) % s.m - s.m / 2).argmin())]
                    gap = np.array([to[0] - a[end, 0], (to[1] - a[end, 1] + s.m / 2) % s.m - s.m / 2])
                    e = np.linspace(0, 1, len(a))[:, None] if end == -1 else np.linspace(1, 0, len(a))[:, None]
                    a += gap * (.5 if tip else 1) * np.clip(e * 5 - 4, 0, 1) ** 2        # over the line's last fifth
                    if tip:
                        e = np.linspace(0, 1, len(b))[:, None] if i else np.linspace(1, 0, len(b))[:, None]
                        b -= gap * .5 * np.clip(e * 5 - 4, 0, 1) ** 2

    def ball(s, H, at, wide, high, rise, deep):
        a, b = (s.P[int(round(q[0])), int(round(q[1])) % s.m] for q in (at[0], at[-1]))        # one middle, or the two ends of an oval
        d = (np.linalg.norm(s.P - a, axis=-1) + np.linalg.norm(s.P - b, axis=-1)) / 2 / np.hypot(wide, np.linalg.norm(b - a) / 2)
        H = H - np.exp(-((d - 1.05) / .22) ** 2) * deep                                # the valley round it
        dome = high - rise * (1 - np.sqrt(np.maximum(1 - np.minimum(d, 1) ** 2, 0)))
        w = np.clip((1.02 - d) / .12, 0, 1)
        return H * (1 - w) + np.where(d < 1, dome, H) * w

    def stroke(s, H, q, wide, high, rise, groove):
        """A round band along q that melts into what it starts in: a rim, or an end that rolls up. The groove beside it opens after its first sixth."""
        p = np.stack([map_coordinates(s.P[..., k], q.T, order=1, mode='grid-wrap') for k in range(3)], 1)
        p = gaussian_filter1d(p, 20, axis=0, mode='nearest')
        d, i = cKDTree(p).query(s.P.reshape(-1, 3), distance_upper_bound=1.6)
        near = np.isfinite(d)
        e = i[near] / (len(p) - 1)
        w, top = (np.interp(e, np.linspace(0, 1, len(x)), x) for x in (wide, high))
        x = d[near] / w
        round_ = np.minimum(x, 1) ** 4 if rise <= .1 else 1 - np.sqrt(1 - np.minimum(x, 1) ** 2)       # a rim is a flat strip, a rolled end is round
        band = top - rise * round_ - 4 * np.maximum(x - 1, 0) * w
        a = H.reshape(-1).copy()
        h = a[near] - groove * np.exp(-((x - 1.15) / .28) ** 2) * np.clip(e * 4 - .7, 0, 1)
        k = np.clip(.5 + (band - h) / .24, 0, 1)
        a[near] = band * k + h * (1 - k) + .12 * k * (1 - k)
        return a.reshape(H.shape)

    def inside(s, q):
        from matplotlib.path import Path
        g = np.stack(np.meshgrid(np.arange(s.n), np.arange(s.m), indexing='ij'), -1).reshape(-1, 2)
        return np.any([Path(q + [0, turn]).contains_points(g) for turn in (-s.m, 0, s.m)], axis=0).reshape(s.n, s.m)

    def dent(s, H, q, deep, soft):
        inside = s.inside(q)
        x = np.clip(gaussian_filter(inside.astype(float), soft * s.n / 19.6 / 2) * 1.7 - .35, 0, 1)
        return H - deep * x * x * (3 - 2 * x)


def clay(head, view, k):
    pic = head.picture(view, k)
    n = pic[..., 3:6] @ head.cams[view].R.T
    lights = [((-.45, .72, .55), .72), ((.6, .15, .6), .22), ((0, 0, 1.), .2)]
    v = sum(w * np.clip(n @ (np.array(d) / np.linalg.norm(d)), 0, 1) for d, w in lights)
    h = np.nan_to_num(pic[..., 6], nan=-1)
    cave = np.clip(1 + .55 * (h - gaussian_filter(h, 9 * k / 2)), .55, 1.12)
    img = np.clip((.10 + .92 * v) * cave, 0, 1)[..., None] * np.array([222, 205, 190])
    return Image.fromarray(np.where(np.isnan(pic[..., :1]), 247, img).astype(np.uint8)), pic


def sheet(head, photos, out, wide=1700, lines=True, k_over=1):
    rows = []
    for view, photo in zip('AB', photos):
        b = BOX[view]
        k = wide / (b[2] - b[0])
        size = wide, int((b[3] - b[1]) * k)
        im = Image.open(photo).convert('RGB').crop(b).resize(size, Image.LANCZOS)
        c = clay(head, view, k)[0].resize(size)
        cells = [im, c]
        if lines:
            o = c.copy()
            d = ImageDraw.Draw(o)
            for name, v, kind, p in traces.LINES:
                if v == view:
                    d.line([tuple(q) for q in (smooth(p, 200) - b[:2]) * k], fill=(230, 40, 190) if kind == 'C' else (0, 130, 220), width=3)
            for line in ((traces.OUTLINE_A, traces.JAW_A) if view == 'A' else (traces.OUTLINE_B, traces.UNDER_B)):
                d.line([tuple(q) for q in (np.array(line, float) - b[:2]) * k], fill=(20, 170, 20), width=3)
            cells.append(o)
        rows.append(cells)
    g = 12
    img = Image.new('RGB', (len(rows[0]) * (wide + g) - g, sum(r[0].height for r in rows) + g), 'white')
    y = 0
    for r in rows:
        for i, c in enumerate(r):
            img.paste(c, (i * (wide + g), y))
        y += r[0].height + g
    img.save(out, quality=93)


def measure(head, k=3, far=1.0, say=True, learn=0.):
    """Each traced line against the built one: across the traced line, in the photo's own view, the nearest place within `far` mm where the
    built skin is lowest (valley) or highest (crest); none there counts as `far`. The outlines against the built outline. mm.
    learn: the share of each miss by which the line is moved the other way before the next build."""
    rows = {}
    for v, scale in (('A', 25.4), ('B', 28.2)):
        pic = head.picture(v, k)
        b = BOX[v]
        full = np.where(np.isnan(pic[..., 6]), -9, gaussian_filter(np.nan_to_num(pic[..., 6]), 1.5))
        r = np.linspace(-far, far, 81)
        for name, w, kind, p in traces.LINES:
            if w != v or kind in 'GM':
                continue
            q = smooth(p[:HALVES[name]] if name in HALVES else p)
            t = np.gradient(q, axis=0)
            n = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
            pick = np.arange(20, 581, 10)
            g = (q[pick, None] + n[pick, None] * r[None, :, None] * scale - b[:2]) * k
            x = map_coordinates(full, [g[..., 1], g[..., 0]], order=1, mode='nearest') * (1 if kind == 'C' else -1)
            on = map_coordinates(full, [g[..., 1], g[..., 0]], order=0, mode='nearest') > -5
            ok = on[:, 40]
            peak = np.zeros_like(x, bool)
            peak[:, 1:-1] = (x[:, 1:-1] >= x[:, :-2]) & (x[:, 1:-1] >= x[:, 2:]) & on[:, :-2] & on[:, 2:]
            away = np.where(peak, np.abs(r), 9).argmin(1)
            miss = np.where(peak.any(1), r[away], far)[ok]
            if len(miss) < 5:
                continue
            rows[f'{v} {kind} {name}'] = np.abs(miss)
            if learn and name not in RINGS and name not in BESIDE_A_BALL:
                m = np.where(np.abs(miss) < .7, miss, 0)
                d = gaussian_filter1d(np.interp(np.arange(600), pick[ok], m), 70, mode='nearest')
                if name in HALVES:                                    # mirrored afterwards: moved whole, never bent
                    d = np.full(600, np.median(miss[np.abs(miss) < .7]) if (np.abs(miss) < .7).any() else 0.)
                was = head.moved.get((name, v), np.zeros(600))
                head.moved[name, v] = np.clip(was - learn * d, -.45, .45)
                head.fix[name, v] = head.moved[name, v][:, None] * n * scale
    for (v, q, n), name in zip(base.outlines(), ('A top', 'A jaw', 'B top', 'B under')):
        c = head.cams[v].project(head.points().reshape(-1, 3)[np.unique(head.faces())])[0]
        rows[f'{v} O {name}'] = np.abs(base.reach(c, q, n)) / (25.4 if v == 'A' else 28.2)
    learnt = lambda name: 'not moved' if name[2] == 'O' or name[4:] in RINGS + BESIDE_A_BALL else (
        'frozen (lines.npz)' if not head.moved else f'moved by its own miss, up to {np.abs(head.moved.get((name[4:], name[0]), np.zeros(1))).max():.2f}')
    every = np.concatenate(list(rows.values()))
    if not say:
        return np.median(every)
    for name, x in sorted(rows.items(), key=lambda i: -np.median(i[1])):
        print(f'{name:24} median {np.median(x):.2f}  90 % under {np.percentile(x, 90):.2f}  worst {x.max():.2f}  {learnt(name)}')
    print(f'ALL {len(rows)} lines: median {np.median(every):.2f}, 90 % under {np.percentile(every, 90):.2f}; '
          f'lines whose median is over .6: {[n for n, x in rows.items() if np.median(x) > .6]}')
    return rows


def main(p1, p2, out, n=260):
    t = time.time()
    h = Head(int(n))
    for turn in range(3):
        h.lay()
        if turn < 2:
            print('turn', turn, measure(h, 2, say=False, learn=.7).round(3))
    print('built', round(time.time() - t, 1), 's')
    sheet(h, (p1, p2), out)
    sheet(h, (p1, p2), out.rsplit('.', 1)[0] + '_plain.jpg', lines=False)
    measure(h)
    dbg = np.repeat(np.clip((h.H + 1.5) / 2 * 255, 0, 255).astype(np.uint8)[..., None], 3, 2)
    dbg[h.hit['V']], dbg[h.hit['C']] = (0, 130, 255), (255, 40, 190)
    Image.fromarray(np.roll(dbg, h.m // 2, 1)).resize((h.m * 3, h.n * 3), 0).save(out.rsplit('.', 1)[0] + '_map.png')
    np.savez_compressed(out.rsplit('.', 1)[0] + '.npz', points=h.points(), faces=h.F, H=h.H)
    np.savez_compressed(out.rsplit('.', 1)[0] + '_lines.npz', **{'/'.join(k): v[::12].astype(np.float32) for k, v in h.fix.items()})      # sculpt.py's lines.npz
    print('all', round(time.time() - t, 1), 's')
    return h


if __name__ == '__main__':
    main(*sys.argv[1:])
