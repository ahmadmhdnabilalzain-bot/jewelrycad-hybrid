"""Relief drawn over a photo, laid along the skin's own normal.

The ground is one evened mass without any relief.  On it traced lines carry heights (mm, square to the ground), and between the lines a taut skin is solved.  On a `crease` that skin
may break, so the light breaks in a line there; on a `soft` line it rolls over.  Afterwards only an edge radius of .035 mm.  A line is traced where the photo shows it; the tool slides it back to the
ground's own place below it (parallax), so high forms on slanting sides do not lean.

    lay_all(ground, [Patch('F', outline_px, [crease(px, h), soft(px, h), cut(px, deep, wide), ...], fade=.3), ...])"""
from dataclasses import dataclass
import os
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import splu
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.spatial import cKDTree
from matplotlib.path import Path
from core import Field, unit
from places import C, views
from see import cast
SLANT = .5      # the most a line may be slid along the skin, per mm of height: at a grazing sight line the photo no longer tells
@dataclass
class Line: px: list; h: object; kind: str = 'soft'; wide: float = 0.; ends: tuple = (1., 1.); firm: float = 1.; closed: bool = False; across: tuple = (); by: str = ''      # by: the photo it is traced in, if not the patch's own: two patches that share a line in space cannot part there
def crease(px, h, **k): return Line(px, h, 'crease', **k)
def soft(px, h, **k): return Line(px, h, 'soft', **k)
def swept(px, h, across, **k):
    """One traced line with its whole cross-section: across = [(mm to the right hand of travel as seen in the photo, share of h or 'low' height in mm as a tuple (mm,), 's' or 'c'), ...].
    The neighbours are measured on the skin, not traced, so a ledge that hides its own foot in the photo cannot fold."""
    return Line(px, h, 'swept', across=tuple(across), **k)
def through(p, kind='crease', **k): return Line(p, 0., kind+' 3d', **k)      # places known from two photos: the line's height is whatever carries the ground there
def cut(px, deep, wide=.12, ends=(.2, .2), **k): return Line(px, deep, 'cut', wide=wide, ends=ends, **k)      # a groove (deep > 0) or a bead (deep < 0) added last: full on the line, gone `wide` mm beside it; ends: over which part of its length it runs in and out
def fold(px, h, full, back, high=1, roll=False, **k):
    """A fold that lies over its neighbour: px its leading edge, h how high it stands there (mm; 0 at both ends, so it dies away). It plunges at the edge, swells round over `full` mm and sinks back into what is there within `back` mm more. high: 1 if it lies to the right hand of travel as seen in the photo, -1 to the left.
    roll: evenly round from edge to back, as a feather is, in place of a flat back with a blunt edge.
    Lines with a taut skin between them (crease, swept) give facets; for folds they gave double hairlines."""
    return Line(px, h, 'fold', wide=full, ends=(back, high, roll), **k)
def folded(H, L, q, h, mm, k):
    """One fold added to the heights H on the photo's cells; q: its edge in cells, h: its height along it."""
    q = np.r_[q[:1], nd.gaussian_filter1d(q, 8, axis=0, mode='nearest')[1:-1], q[-1:]]; t = np.gradient(nd.gaussian_filter1d(q, 8, axis=0, mode='nearest'), axis=0); v, u = np.indices(H.shape); d, i = cKDTree(q).query(np.stack([u.ravel(), v.ravel()], 1), workers=-1); w = np.stack([u.ravel(), v.ravel()], 1)-q[i]; side = np.sign(t[i, 0]*w[:, 1]-t[i, 1]*w[:, 0])*L.ends[1]; d = d*k/mm*side
    along = lambda a: a if np.isscalar(a) else np.interp(i/max(len(q)-1, 1), np.linspace(0, 1, len(a)), a)      # a width may change along the edge
    wide, back = along(L.wide), along(L.ends[0]); x = np.clip((d+.02)/wide, 0, 1); up = 1-(1-x)**2 if L.ends[2] else (1-(1-x)**2.3)**(1/2.3); b = np.clip((d-wide*.8)/back, 0, 1); far = (h[i]*up*(1-b*b*(3-2*b))*(d > -.02)).reshape(H.shape); soft = nd.gaussian_filter(far, .18*mm/k); g = np.clip((d.reshape(H.shape)-.3)/.3, 0, 1); return H+far*(1-g)+soft*g      # away from its edge laid smooth: where the nearest place on a bent edge jumps it left a seam
@dataclass
class Patch:
    view: str; outline: list; lines: list; fade: float = .3; bend: float = .35; hold: float = .03; near: float = .9; name: str = ''; cells: int = 4
def course(L, mm, gap=.025):
    """Even steps along a line drawn by a few points: a curve through them all; heights go with the points."""
    p = np.array([q[:2] for q in L.px], float); h = L.h
    if L.closed: p = np.r_[p, p[:1]]
    h = np.full(len(p), float(h)) if np.isscalar(h) else np.array(h, float); h = np.r_[h, h[:1]] if L.closed and len(h) == len(p)-1 else h
    if len(h) != len(p): h = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(h)), h)
    d = np.maximum(np.linalg.norm(np.diff(p, axis=0), axis=1), 1e-6); u = np.r_[0, np.cumsum(d**.5)]; t = np.linspace(0, u[-1], max(20, int(d.sum()/mm/gap)))
    q = CubicSpline(u, p, bc_type='periodic' if L.closed else 'natural')(t) if len(p) > 2 else np.stack([np.interp(t, u, a) for a in p.T], 1); return q, PchipInterpolator(u, h)(t) if len(p) > 2 else np.interp(t, u, h)
def solve(P, at, lx, ly, inside, feet):
    """Heights on the photo's cells; lx, ly: how many mm of skin one cell spans."""
    k = P.cells; n = inside.shape; N = inside.size; idx = np.arange(N).reshape(n); lost = np.full(n, 9.); A, r = [], []
    for L, (q, h) in feet:
        if L.kind in ('cut', 'fold') or not len(q): continue
        g = np.stack([(q[:, 1]-at[1])/k-.5, (q[:, 0]-at[0])/k-.5]); ok = (g[0] > 1) & (g[0] < n[0]-2) & (g[1] > 1) & (g[1] < n[1]-2); g, h = g[:, ok], h[ok]
        if not g.size: continue
        i, j = np.floor(g).astype(int); a, b = g[0]-i, g[1]-j; s = np.arange(len(h)); W = 30*L.firm
        A.append(sp.csr_matrix((np.concatenate([(1-a)*(1-b), a*(1-b), (1-a)*b, a*b])*W, (np.tile(s, 4), np.concatenate([idx[i, j], idx[i+1, j], idx[i, j+1], idx[i+1, j+1]]))), (len(h), N))); r.append(h*W)
        if L.kind.startswith('crease'): 
            for di in range(-1, 3):      # how far each cell lies from the line itself: a break that hops from cell to cell would leave stairs along every slanting edge
                for dj in range(-1, 3): np.minimum.at(lost, (np.clip(i+di, 0, n[0]-1), np.clip(j+dj, 0, n[1]-1)), np.hypot(di-a, dj-b))
    def sh(di, dj): a = idx[max(-di, 0):n[0]-max(di, 0), max(-dj, 0):n[1]-max(dj, 0)].ravel(); b = idx[max(di, 0):n[0]+min(di, 0), max(dj, 0):n[1]+min(dj, 0)].ravel(); return sp.csr_matrix((np.ones(len(a)), (a, b)), (N, N))
    E = sp.eye(N, format='csr'); R, Lf, D, U = sh(0, 1), sh(0, -1), sh(1, 0), sh(-1, 0); inner = np.zeros(n, bool); inner[1:-1, 1:-1] = True; free = inner*np.clip((lost-.5)/.8, 0, 1); area = np.sqrt(lx*ly); w = lambda a: sp.diags(a.ravel()); on = lambda M: w(np.asarray(M.sum(1)).reshape(n))
    b = P.bend; H = [w(free*b*area/lx**2)@(R+Lf-2*E), w(free*b*area/ly**2)@(D+U-2*E), w(free*b*area/(lx*ly)*2**.5/4)@(sh(1, 1)+sh(-1, -1)-sh(1, -1)-sh(-1, 1)), w(area/lx)@(R-on(R)@E), w(area/ly)@(D-on(D)@E)]
    hold = np.where(inside, P.hold, 3.)*1.; K = sp.vstack(H+[w(hold)]+A).tocsc(); y = np.concatenate([np.zeros(6*N)]+r); return splu((K.T@K).tocsc()).solve(K.T@y).reshape(n)
def lay(F, G, P):
    """F: the head so far; G: the ground (a field that is a true distance near its skin)."""
    cam = views(P.view); mm = cam.px_mm; k = P.cells; o = np.array(P.outline, float); pad = 10*k; x0, y0 = (o.min(0)-pad).astype(int); n = (np.ceil((o.max(0)+pad-(x0, y0))/k)).astype(int); at = (x0, y0); size = (n[1], n[0])
    T, X, _ = cast(G, cam, (x0, y0, x0+n[0]*k, y0+n[1]*k), 1/k); X = X.astype(float); T = T.astype(float); X[~np.isfinite(T)] = np.nan
    u, v = np.meshgrid(x0+(np.arange(n[0])+.5)*k, y0+(np.arange(n[1])+.5)*k); inside = Path(P.outline).contains_points(np.stack([u, v], -1).reshape(-1, 2)).reshape(size); m = inside & np.isfinite(T)
    a = np.maximum(((np.nanmin(X[m], 0)-2.2-F.lo)/F.step).astype(int), 0); b = np.minimum(((np.nanmax(X[m], 0)+2.2-F.lo)/F.step).astype(int)+2, F.f.shape); box = tuple(slice(i, j) for i, j in zip(a, b)); lo = F.lo+a*F.step
    g = G.f[box]; miss = ~np.isfinite(T); fill = nd.distance_transform_edt(miss, return_indices=True)[1]; T, X = T[tuple(fill)], X[tuple(fill)]
    lx, ly = (np.clip(np.linalg.norm(np.gradient(nd.gaussian_filter(X, (1, 1, 0)), axis=i), axis=-1), k/mm*.9, k/mm*3.5) for i in (1, 0)); lx, ly = (nd.gaussian_filter(q, 3) for q in (lx, ly))
    def far(v, q):      # how far along another camera's sight lines the ground stands
        a = (q.min(0)-60).astype(int); n = np.ceil((q.max(0)+60-a)/4).astype(int); t = cast(G, views(v), (a[0], a[1], a[0]+n[0]*4, a[1]+n[1]*4), .25)[0].astype(float); t = t[tuple(nd.distance_transform_edt(~np.isfinite(t), return_indices=True)[1])]; return nd.map_coordinates(t, [(q[:, 1]-a[1])/4-.5, (q[:, 0]-a[0])/4-.5], order=1, mode='nearest')
    def feet(L):      # where on the ground a traced line stands
        if L.kind.endswith('3d'):
            p = np.array(L.px, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; p = np.stack([np.interp(np.arange(0, u[-1], .025), u, c) for c in p.T], 1); h = np.clip(G(p), -1.2, 1.2); q = cam.project(p-G.normal(p, .25)*h[:, None])[0]; return q, h
        q, h = course(L, mm); lift = np.zeros(len(h)) if L.kind == 'cut' else h; o, d = views(L.by or P.view).rays(q); t = nd.map_coordinates(T, [(q[:, 1]-y0)/k-.5, (q[:, 0]-x0)/k-.5], order=1, mode='nearest') if not L.by else far(L.by, q); p = o+d*t[:, None]; N = nd.gaussian_filter1d(G.normal(p, .25), 4, axis=0, mode='wrap' if L.closed else 'nearest'); N = unit(N); a = np.maximum(-(N*d).sum(1), .1)
        slide = d+N*a[:, None]; tan = np.linalg.norm(slide, axis=1)/a; go = unit(slide)*(lift*np.minimum(tan, SLANT))[:, None]; p = p-go      # the way along the skin from where the line is seen to where it stands
        for _ in range(3): p = p-G(p)[:, None]*G.normal(p, .25)
        return p, h
    def onto(p, closed): return nd.gaussian_filter1d(cam.project(p)[0], 2, axis=0, mode='wrap' if closed else 'nearest')
    def legs_of(L):
        if L.kind.endswith('3d'): return [(L, feet(L))]
        p, h = feet(L); out = []
        if L.kind != 'swept': return [(L, (onto(p, L.closed), h))]
        dp = np.roll(p, -1, 0)-np.roll(p, 1, 0) if L.closed else np.gradient(p, axis=0); dp = nd.gaussian_filter1d(dp, 4, axis=0, mode='wrap' if L.closed else 'nearest'); right = unit(np.cross(dp, G.normal(p, .25)))
        for off, share, kind in L.across:
            r = p+right*off
            for _ in range(2): r = r-G(r)[:, None]*G.normal(r, .25)
            if L.closed: r = nd.gaussian_filter1d(r, 3, axis=0, mode='wrap')
            m = Line([], 0, 'crease' if kind == 'c' else 'soft', firm=L.firm); out.append((m, (onto(r, L.closed), h*share if np.isscalar(share) else h*0+share[0]*np.clip(np.abs(h)/max(np.abs(h).max(), 1e-6)*1.5, 0, 1))))
        return out
    legs = [m for L in P.lines for m in legs_of(L)]; tall = np.concatenate([h for _, (q, h) in legs if _.kind not in ('cut', 'fold')]); H = np.clip(solve(P, at, lx, ly, inside, legs), tall.min()-.08, tall.max()+.08)
    for L, (q, e) in legs:
        if L.kind == 'fold': H = folded(H, L, (q-(x0, y0))/k-.5, e, mm, k)
    if P.name in os.environ.get('SHOW', '-').split(','): np.save(os.environ['SHOW_TO'], H)
    H = nd.gaussian_filter(H, .035*mm/k); far = nd.distance_transform_edt(inside)*k/mm; w = np.clip(far/P.fade, 0, 1); w = w*w*(3-2*w)
    x = lo+np.stack(np.meshgrid(*[np.arange(s) for s in g.shape], indexing='ij'), -1)*F.step; near = np.abs(g) < 1.6; x = x[near]; e = g[near]; foot = x-G.normal(x, .15)*e[:, None]; foot = foot-G.normal(foot, .15)*G(foot)[:, None]; q, _ = cam.project(foot); c = [(q[:, 1]-y0)/k-.5, (q[:, 0]-x0)/k-.5]; t = np.linalg.norm(foot-cam.eye, axis=1)
    W = nd.map_coordinates(w, c, order=1, cval=0.)*np.clip((P.near-np.abs(t-nd.map_coordinates(T, c, order=1, mode='nearest')))/.3, 0, 1)*np.clip((1.6-np.abs(e))/.5, 0, 1); h = nd.map_coordinates(H, c, order=1, mode='nearest')
    N = G.normal(foot, .15); to = cam.eye-foot; to /= np.linalg.norm(to, axis=1, keepdims=True); W = W*np.clip(((N*to).sum(1)-.04)/.2, 0, 1)
    for L, (l, d) in legs:
        if L.kind != 'cut': continue
        o_, r = cam.rays(l); p = o_+r*nd.map_coordinates(T, [(l[:, 1]-y0)/k-.5, (l[:, 0]-x0)/k-.5], order=1, mode='nearest')[:, None]; dist, i = cKDTree(p).query(foot, distance_upper_bound=L.wide); hit = np.isfinite(dist); s = i[hit]/(len(p)-1); run = np.clip(s/max(L.ends[0], 1e-3), 0, 1)*np.clip((1-s)/max(L.ends[1], 1e-3), 0, 1); y = 1-dist[hit]/L.wide; h[hit] -= d[i[hit]]*run*(y*y*(3-2*y)*.5+y*.5)
    old = F.f[box]; new = old.copy(); new[near] = old[near]*(1-W)+(e-h)*W; F.f[box] = new; return float(np.abs(H*w).max())
def lay_all(G, patches, F=None, say=print):
    F = Field((F or G).f.copy(), G.step, G.lo)
    for P in patches: say(P.name or P.view, 'tallest %.2f mm' % lay(F, G, P), flush=True)
    return F
