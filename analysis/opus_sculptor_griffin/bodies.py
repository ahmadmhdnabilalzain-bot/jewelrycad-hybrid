"""Locks as bodies of their own: each a fat leaf along a traced middle line, thin where it grows out of the cheek, blunt and free at its end, a little steeper on its lower side.

    Lock(px from its root to its free end, half width mm, how far its crest stands over the ground mm)      grow(F, ground, view, locks): joined with narrow valleys (JOIN mm)"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from core import Field, unit
from hulls import smin
from places import C
from drawn import Line, course
JOIN, FLAT, RIDGE = .06, .72, 1.45      # mm: the valley's radius; a lock's thickness against its width; its section's power: 2 is a sausage, 1 a roof
@dataclass
class Lock: px: list; wide: float; up: float; end: float = .5; root: float = .45; lean: float = .5      # end, root: width there against the middle; lean: how far the crest is pushed to the lower side
def under(G, L):
    """A lock where every sight line grazes: its middle line given in space as (x, z), set on the ground's underside."""
    q = np.array(L.px, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; q = np.stack([np.interp(np.arange(0, u[-1], .05), u, c) for c in q.T], 1); Y = np.arange(-12, -3, .05); v = G(np.stack([np.repeat(q[:, 0], len(Y)), np.tile(Y, len(q)), np.repeat(q[:, 1], len(Y))], 1)).reshape(len(q), -1); return np.stack([q[:, 0], Y[(v < 0).argmax(1)], q[:, 1]], 1)
def axis(G, cam, L):
    if cam is None: p = under(G, L)
    else: p = sight(G, cam, L)
    for _ in range(3): p = p-G(p)[:, None]*G.normal(p, .3)
    p = nd.gaussian_filter1d(p, 4, axis=0, mode='nearest'); N = unit(nd.gaussian_filter1d(G.normal(p, .4), 8, axis=0, mode='nearest')); return p, N
def sight(G, cam, L):
    q, _ = course(Line(L.px, 0.), cam.px_mm, .05); o, d = cam.rays(q); o = np.broadcast_to(o, d.shape); t = np.linalg.norm(-o, axis=1)-14; t = np.full(len(q), t.mean()); T = np.arange(0, 28, .1); v = G((o[:, None]+d[:, None]*(t[:, None, None]+T[None, :, None])).reshape(-1, 3)).reshape(len(q), -1); hit = (v < 0).argmax(1); ok = (v < 0).any(1); z = t+T[hit]; z = np.interp(np.arange(len(z)), np.flatnonzero(ok), z[ok]); return o+d*z[:, None]
def grow(F, G, view, locks):
    f = F.f.copy(); cam = C.get(view); every = None
    for L in locks:
        p, N = axis(G, cam, L); s = np.linspace(0, 1, len(p)); w = 1.16*L.wide*PchipInterpolator([0, .35, .72, .9, 1], [L.root, .85, 1, .84, L.end])(s); up = L.up*PchipInterpolator([0, .35, .7, 1], [-1.3, .55, 1., .3])(s); T = unit(np.gradient(p, axis=0)); S = unit(np.cross(T, N)); down = S*np.sign(-(S[:, 1:2])); c = p+N*(up-w*FLAT)[:, None]
        u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]; at = np.arange(0, u[-1], .008); c, N, down, T, w = (np.stack([np.interp(at, u, b) for b in np.reshape(a, (len(u), -1)).T], 1) for a in (c, N, down, T, w)); N, down, T, w = unit(N), unit(down), unit(T), w[:, 0]      # samples far closer than the grid: at .05 mm the nearest one left ripples along every lock; blending between two samples tore the locks under the chin
        a = np.maximum(((c.min(0)-1.4-F.lo)/F.step).astype(int), 0); b = np.minimum(((c.max(0)+1.4-F.lo)/F.step).astype(int)+2, f.shape); k = tuple(slice(i, j) for i, j in zip(a, b)); X = F.lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*F.step; x = X.reshape(-1, 3)
        d, i = cKDTree(c).query(x, distance_upper_bound=1.6, workers=-1); g = np.full(len(x), 3.); m = np.isfinite(d); i = i[m]; r = x[m]-c[i]; n, e, l = (r*N[i]).sum(1), (r*down[i]).sum(1), (r*T[i]).sum(1); W = w[i]
        e = e-L.lean*np.clip(n, -W, W)*.8; y = ((np.abs(e/W)**RIDGE+(np.abs(n/(W*FLAT))**2+.004)**(RIDGE/2))**(3/RIDGE)+np.abs(l/(W*1.1))**3)**(1/3); g[m] = (y-1)*W*.85; g = g.reshape(X.shape[:3]).astype(np.float32); every = np.full(f.shape, 3., np.float32) if every is None else every; every[k] = smin(every[k], g, JOIN)
    return Field(smin(f, every, .16), F.step, F.lo)
