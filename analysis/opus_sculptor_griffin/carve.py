"""A hollow carved into a solid along a photo's own sight lines, inside a traced outline: a crisp edge, a steep wall, a rolled foot.  Made for the ears' bowls, where a relief laid on a narrow face would fold.

    carve(F, 'L', [Hollow(outline_px, deep_mm, wall_mm), ...])     deep: one number or one per outline point (blended inward); the metal behind is never thinner than KEEP"""
from dataclasses import dataclass
import numpy as np
from scipy import ndimage as nd
from matplotlib.path import Path
from core import Field
from places import C
from see import cast
from drawn import Line, course
KEEP = .6
@dataclass
class Hollow: px: list; deep: object; wall: float = .25; flat: float = 0.      # flat > 0: a bevel of this slope that stops at `deep`, else a rolled foot
def depths(P, at, n, k, mm):
    q, d = course(Line(P.px, P.deep, closed=True), mm); u, v = np.meshgrid(at[0]+(np.arange(n[1])+.5)*k, at[1]+(np.arange(n[0])+.5)*k); ins = Path(q).contains_points(np.stack([u, v], -1).reshape(-1, 2)).reshape(n)
    from scipy.spatial import cKDTree
    s, i = cKDTree(q).query(np.stack([u, v], -1).reshape(-1, 2)); s = s.reshape(n)/mm; s = np.where(ins, s, -s)      # a true signed distance to the traced line, mm
    w = 1/((np.stack([u, v], -1).reshape(-1, 1, 2)-q[None, ::12])**2).sum(-1).clip(9)**1.5; full = ((w*d[::12]).sum(1)/w.sum(1)).reshape(n); a = np.maximum(s, 0)
    return s, np.minimum(a*P.flat, full) if P.flat else full*(1-np.exp(-a/P.wall))
def carve(F, view, hollows, k=2):
    cam = C[view]; mm = cam.px_mm; o = np.concatenate([np.array(p.px, float) for p in hollows]); at = (o.min(0)-24).astype(int); n = tuple(np.ceil((o.max(0)+24-at)/k).astype(int)[::-1])
    T, X, _ = cast(F, cam, (at[0], at[1], at[0]+n[1]*k, at[1]+n[0]*k), 1/k); miss = ~np.isfinite(T); i = tuple(nd.distance_transform_edt(miss, return_indices=True)[1]); T = nd.gaussian_filter(T.astype(float)[i], 4)
    u, v = np.meshgrid(at[0]+(np.arange(n[1])+.5)*k, at[1]+(np.arange(n[0])+.5)*k); eye, d = cam.rays(np.stack([u, v], -1).reshape(-1, 2)); d = np.asarray(d); eye = np.broadcast_to(eye, d.shape); steps = np.arange(.2, 6, .1); thick = np.full(len(d), 6.); open_ = np.ones(len(d), bool)
    for z in steps: out = open_ & (F(eye+d*(T.reshape(-1, 1)+z)) > 0); thick[out] = z; open_ &= ~out
    thick = nd.gaussian_filter(thick.reshape(n), 4); S, D = zip(*[depths(p, at, n, k, mm) for p in hollows]); s = np.max(S, 0); D = np.sum(D, 0); room = np.maximum(thick-KEEP, .02); D = D-np.log1p(np.exp((D-room)/.08))*.08; D = np.where(s > 0, np.maximum(D, 0), 0)
    g = np.gradient(D, k/mm); lean = np.sqrt(1+np.minimum(g[0]**2+g[1]**2, 16)); x = F.lo+np.stack(np.meshgrid(*[np.arange(m) for m in F.f.shape], indexing='ij'), -1)*F.step; near = (F.f < .4) & (F.f > -4); x = x[near]; q, _ = cam.project(x); c = [(q[:, 1]-at[1])/k-.5, (q[:, 0]-at[0])/k-.5]
    m = lambda a, out: nd.map_coordinates(a, c, order=1, cval=out); z = np.linalg.norm(x-cam.eye, axis=1)-m(T, 1e3); hole = (z-m(D, 0.))/m(lean, 1.); hole = np.maximum(hole, -m(s, -1.)); f = F.f.copy(); f[near] = np.maximum(f[near], -hole); calm = np.zeros(f.shape, np.float32); calm[near] = np.clip((m(s, -1.)-.12)/.25, 0, 1); f = f*(1-calm)+nd.gaussian_filter(f, .14/F.step)*calm; return Field(f, F.step, F.lo)

def inset(px, mm, cam):
    """A closed outline drawn `mm` inward."""
    q = np.array(px, float); t = np.roll(q, -1, 0)-np.roll(q, 1, 0); n = np.stack([-t[:, 1], t[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True); area = (q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1]).sum(); return [tuple(p) for p in q+n*np.sign(area)*mm*cam.px_mm]
def bead(F, view, px, r=.27, sink=.14):
    """A firm rim: an even bead along a traced closed line on the solid's skin, `sink` mm of its half thickness `r` let in."""
    from scipy.spatial import cKDTree
    cam = C[view]; q, _ = course(Line(px, 0., closed=True), cam.px_mm, .05); a = (q.min(0)-40).astype(int); n = np.ceil((q.max(0)+40-a)/2).astype(int); t = cast(F, cam, (a[0], a[1], a[0]+n[0]*2, a[1]+n[1]*2), .5)[0].astype(float); t = t[tuple(nd.distance_transform_edt(~np.isfinite(t), return_indices=True)[1])]
    t = nd.map_coordinates(t, [(q[:, 1]-a[1])/2-.5, (q[:, 0]-a[0])/2-.5], order=1, mode='nearest'); o, d = cam.rays(q); p = o+d*t[:, None]
    for _ in range(4): p = p-F(p)[:, None]*F.normal(p, .2); p = nd.gaussian_filter1d(p, 5, axis=0, mode='wrap')
    p = p-F.normal(p, .3)*sink; x = F.lo+np.stack(np.meshgrid(*[np.arange(m) for m in F.f.shape], indexing='ij'), -1)*F.step; return (cKDTree(p).query(x.reshape(-1, 3), workers=-1)[0].reshape(F.f.shape)-r).astype(np.float32)
