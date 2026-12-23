"""Planes that meet in firm edges: a sheet strung between traced edges is laid exactly on the skin; outside it the old skin takes over within `fade`."""
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from core import unit
from cams import meet
from places import C
def met(rows, slide=.25):
    """Places on courses seen in the front photo and a side photo: [(front px), (side px), side].  The front place is kept; which place of the side photo's course it is may slide along that course
    (in order, `slide` mm of miss allowed per mm slid) until the two sight lines meet.  -> places, how far the sight lines pass (mm)."""
    P, M = np.zeros((len(rows), 3)), np.zeros(len(rows)); sides = [r[2] for r in rows]; k = 0
    while k < len(rows):
        e = k
        while e < len(rows) and sides[e] == sides[k]: e += 1
        cam = C[sides[k]]; f = np.array([r[0] for r in rows[k:e]], float); q = np.array([r[1] for r in rows[k:e]], float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]/cam.px_mm; g = np.arange(0, u[-1]+1e-6, .04); c = np.stack([np.interp(g, u, a) for a in q.T], 1)
        (o1, d1), (o2, d2) = C['F'].rays(f), cam.rays(c); n = np.cross(d1[:, None], d2[None]); miss = np.abs(((o2-o1)*n).sum(-1))/np.linalg.norm(n, axis=-1); hold = np.full(len(f), slide); hold[[0, -1]] = 4*slide; cost = miss**2+(hold[:, None]*(g[None]-u[:, None]))**2      # both ends are tips, sure places
        best = cost[0].copy(); back = []
        for t in range(1, len(f)): m = np.minimum.accumulate(best); a = np.maximum.accumulate(np.where(best <= m, np.arange(len(g)), 0)); back.append(a); best = m+cost[t]
        w = [int(best.argmin())]
        for a in back[::-1]: w.append(int(a[w[-1]]))
        w = w[::-1]; w = nd.gaussian_filter1d(g[w], .8, mode='nearest'); c = np.stack([np.interp(w, u, a) for a in q.T], 1)
        for t in range(len(f)): P[k+t], m = meet(C, {'F': f[t], sides[k]: c[t]}); M[k+t] = 2*max(m.values())
        k = e
    return P, M
def along(P, n, closed=False, calm=.008):
    """The same course through places, n steps, a little evened (mm)."""
    q = np.r_[P, P[:1]] if closed else P; t = np.linspace(0, 1, len(q)); f = CubicSpline(t, q, bc_type='periodic' if closed else 'natural'); u = np.linspace(0, 1, n, endpoint=not closed)
    return nd.gaussian_filter1d(f(u), calm*n, axis=0, mode='wrap' if closed else 'nearest')
def sheet(rows, between, closed=False, bulge=None, steps=14):
    """rows: courses of equal length, edge to edge; between two rows the sheet is flat, or stands `bulge` mm proud at its middle.  -> places, normals (outward: right-handed along x across)"""
    out = []
    for k in range(len(rows)-1):
        for t in np.linspace(0, 1, steps, endpoint=k == len(rows)-2): out.append((rows[k]*(1-t)+rows[k+1]*t, (bulge[k] if bulge else 0)*4*t*(1-t), k, t))
    P = np.stack([o[0] for o in out], 1); B = np.array([o[1] for o in out]); da = np.roll(P, -1, 0)-np.roll(P, 1, 0) if closed else np.gradient(P, axis=0); N = np.empty_like(P); K = np.array([o[2] for o in out])
    for k in range(len(rows)-1):      # each plane keeps its own slope: no evening over an edge
        N[:, K == k] = unit(np.cross(da[:, K == k], np.broadcast_to((rows[k+1]-rows[k])[:, None], P[:, K == k].shape)))
    N *= between; P = P+N*B[None, :, None]
    if bulge:
        for k in range(len(rows)-1):
            if bulge[k]: s = K == k; N[:, s] = unit(np.cross(da[:, s], np.gradient(P[:, s], axis=1)))*between
    return P, N
def carry(f, lo, h, p, wide=1.1, most=.8):
    """The skin eased broadly onto places p, so that a sheet laid there leaves no step beside it."""
    v = nd.map_coordinates(f, ((p-lo)/h).T, order=1); print('courses off the skin before, mm: median %.2f, worst %.2f' % (np.median(np.abs(v)), np.abs(v).max())); v = np.clip(v, -most, most); q = .25; a = p.min(0)-4*wide; n = np.ceil((np.ptp(p, axis=0)+8*wide)/q).astype(int)+1
    w, c = np.zeros(n), np.zeros(n); at = tuple(np.round((p-a)/q).astype(int).T); np.add.at(w, at, 1.); np.add.at(c, at, v); w, c = (nd.gaussian_filter(k, wide/2/q) for k in (w, c))
    e = c/(w+.15*w.max())*1.15; i = np.maximum(((a-lo)/h).astype(int), 0); j = np.minimum(((a+(n-1)*q-lo)/h).astype(int), f.shape); s = tuple(slice(b, d) for b, d in zip(i, j)); g = np.stack(np.meshgrid(*[((np.arange(b, d)*h+l)-k)/q for b, d, l, k in zip(i, j, lo, a)], indexing='ij')); f = f.copy(); f[s] -= nd.map_coordinates(e, g, order=1, mode='constant').astype(np.float32); return f
def lay(f, lo, h, P, N, fade=.35, deep=1.2, hold=None):
    """The skin of f (mm, negative inside) moved onto the sheet; `hold`, 0 to 1 per step along it, lets it run out at its ends."""
    p, n = P.reshape(-1, 3), N.reshape(-1, 3); r = deep+fade; a = np.maximum(((p.min(0)-r-lo)/h).astype(int), 0); b = np.minimum(((p.max(0)+r-lo)/h).astype(int)+2, f.shape); s = tuple(slice(i, j) for i, j in zip(a, b))
    X = lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*h; d, i = cKDTree(p).query(X.reshape(-1, 3), distance_upper_bound=r, workers=-1); ok = np.isfinite(d); x = X.reshape(-1, 3)[ok]; i = i[ok]
    up = ((x-p[i])*n[i]).sum(1); side = np.linalg.norm(x-p[i]-n[i]*up[:, None], axis=1); w = np.clip(1.15-side/fade, 0, 1)*np.clip((deep-np.abs(up))/.4, 0, 1); w = w*w*(3-2*w)
    if hold is not None: w = w*np.repeat(hold, P.shape[1])[i]
    g = f[s].reshape(-1).copy(); g[ok] = g[ok]*(1-w)+up*w; f = f.copy(); f[s] = g.reshape(f[s].shape); return f
