"""All masses joined: head, crest, ears, eyes; mouth cut, hollowed, neck open, bar set in.    compose.py <work folder> [step mm]  -> <folder>/clay.npz"""
import sys, time, numpy as np, trimesh
from concurrent.futures import ThreadPoolExecutor
from scipy.interpolate import RBFInterpolator, splprep, splev
from scipy import ndimage as nd
from core import *
from places import C, lines
from solid import field
from base import edge_px, over_px
from cams import meet
from hulls import *
from scipy.spatial import cKDTree
from matplotlib.path import Path
import mouth
from planes import along
from masses import masses_on, shield_on
from beak import beak_on, corners, hit, LID
from ears import solid_ear
from tent import crest as crest_of
WALL_BACK, WALL_FRONT = .3, .55
RIM = [(2000,985,25),(1800,1040,40),(1650,1160,35),(1410,1450,15),(1480,1680,20),(1560,1880,35),(1700,2060,25),(2000,2130,35),(2300,2000,30),(2650,1700,20),(2700,1500,40),(2600,1250,35),(2500,1050,35),(2350,1000,30)]      # back photo: place on the rim and its thickness there, px
FOLD = (1540, 1850)      # back photo: the rim's inward fold
def ear(s, h, L):
    z = 1 if s == 'R' else -1; lo = LO+np.round((np.array([-14., -2., .5 if z > 0 else -12.])-LO)/h)*h; X = grid(h, lo, np.array([5., 11.5, 12. if z > 0 else 1.5])); f = solid_ear(s, L, h, lo, np.array([5., 11.5, 12. if z > 0 else 1.5]))
    root = body(X, ROOT_R if s == 'R' else ROOT_L, .6); root = smax(root, X[..., 0]+3.6, .5)      # behind the brows only: over them the ear stands free, with a dark crease
    return lo, f, root
LAID = ('cheek', 'ruff')      # laid as whole masses instead (masses.py)
def relief(F, D):
    """Every roll and groove as a smooth swell along its line; its rear end stays full, its front end runs out."""
    f = nd.gaussian_filter(F.f, .2/F.step); Z = np.load(f'{D}/relief.npz')      # the calm mass, evened: under its skin the field has small steps that a dent would lay bare
    reach = 2.6
    OVER = {'cheek R groove A': (0, 1, 0), 'cheek R groove A rear': (0, 1, 0), 'cheek R valley C': (-1, 0, 0), 'cheek L long groove': (-1, 0, 0), 'cheek L branch': (0, 1, 0)}      # which way the upper skin lies
    for n in Z.files:
        if n.startswith(('culmen', 'cere', 'beak flank', 'under cere')) or ' roll ' in n or ' crease ' in n or n.startswith(LAID) and not n.endswith('under ear') and not n.startswith('ruff chin'): continue      # the beak is laid as planes, the locks above
        q, (hi, w) = Z[n][:-1], Z[n][-1][:2]; r = reach*w; a = np.maximum(((q.min(0)-r-F.lo)/F.step).astype(int), 0); b = np.minimum(((q.max(0)+r-F.lo)/F.step).astype(int)+2, f.shape); s = tuple(slice(i, j) for i, j in zip(a, b))
        X = F.lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*F.step; d, i = cKDTree(q).query(X.reshape(-1, 3), distance_upper_bound=r, workers=-1); ok = np.isfinite(d)
        full = np.interp(np.arange(len(q))/len(q), [0, .12, .88, 1], [.55, 1, 1, .7]); full = full if n.startswith('ruff') or 'ring' not in n else full*0+1; k = np.arange(len(q))/len(q); full = np.sin(np.pi*k)**.8 if n == 'cheek R bag' else np.interp(k, [0, .5, 1], [0, 1, 1]) if n.endswith('A rear') else full      # these run out into the skin
        g = np.zeros(len(d)); g[ok] = np.exp(-(d[ok]/w)**2)*full[i[ok]]
        if n in OVER:      # one skin lies over the other: high at its edge, running out over about a millimetre, and a narrow crease in front of it
            x = X.reshape(-1, 3)[ok]; j = i[ok]; T = unit(np.gradient(q, axis=0)); N = F.normal(q, .5); A = unit(np.cross(T, N)); A *= np.sign((A@np.array(OVER[n])).sum()); u = ((x-q[j])*A[j]).sum(1); g[ok] = np.where(u > 0, -.8*np.exp(-u/.7)*(1-np.exp(-u/.12)), 1.)*np.where(u > 0, 1, np.exp(-(d[ok]/(.7*w))**2))*full[j]*np.clip((r-d[ok])/.3, 0, 1)+np.where(u > 0, np.exp(-(d[ok]/(.7*w))**2), 0)*full[j]
        f[s] -= (hi*g.reshape(X.shape[:3])).astype(np.float32)
    f = nd.gaussian_filter(f, .11/F.step)
    for v in 'RL': f = masses_on(f, F.lo, F.step, v)
    return Field(f, F.step, F.lo)
SURE = dict(F=3., R=2., L=2., B=1.)      # where two photos disagree about one place: the front's camera is the surest, the back's the least
GAP = dict(R=[(3190,1928),(3000,1935),(2800,1965),(2600,2020),(2620,2090),(2900,2065),(3050,2050),(3085,2035),(3040,1960)], L=[(705,1692),(1000,1750),(1400,1860),(1320,1960),(1000,1870),(850,1858),(775,1822)])      # side photos: the gap between the lips; both lips are traced already, the easing must not shave them
MOST = .4      # mm, the most the skin may be eased
def true_to_outlines(F, D, turns=3, part='core', wide=1.1, only=False):
    """The rolls stand over the mass and carry its outline past the photo's: ease the skin back (or out), broadly, where a sight line along an outline cuts in or misses."""
    M = np.load(f'{D}/masks.npz'); O, d, sure = [], [], []
    lips = np.concatenate([along(p, 300, k < 2) for k, p in enumerate(mouth.courses()[:3])])
    if part is None: lids = np.concatenate([hit(F, C['F'], along(np.array(p, float), 200))[0] for p in LID.values()]); lips = np.concatenate([lips, lids[np.isfinite(lids).all(1)]])
    for v, (px, _) in edge_px({v: M[v] for v in 'FRLB'}, part).items():
        if v in GAP: px = px[~Path(GAP[v]).contains_points(px)]
        o, e = C[v].rays(px); O.append(np.broadcast_to(o, e.shape)); d.append(e); sure.append(np.full(len(e), SURE[v]))
    if part: o, e = C['F'].rays(over_px()['F'][0]); O.append(np.broadcast_to(o, e.shape)); d.append(e); sure.append(np.full(len(e), SURE['F']))
    O, d, sure = (np.concatenate(k) for k in (O, d, sure))
    mid = -(O*d).sum(1); T = mid[:, None]+np.arange(-22, 22, .12); q = .5; n = np.ceil((HI-LO)/q).astype(int)+1; X = LO+np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1)*q; f = F.f; tot = 0; lip = cKDTree(lips).query(X.reshape(-1, 3), workers=-1)[0].reshape(X.shape[:3])      # lips and lids are traced and thin, so the last easing leaves them alone
    for i in range(turns):
        G = Field(f, F.step, F.lo); P = O[:, None]+d[:, None]*T[..., None]; val = G(P.reshape(-1, 3)).reshape(T.shape); val[~((P > LO) & (P < HI)).all(-1)] = 9; k = val.argmin(1); a = np.arange(len(k)); m = val[a, k]; p = P[a, k]; ok = np.abs(m) < 1.2
        print('outlines before turn', i, 'median, 95 %:', np.percentile(np.abs(m[ok]), [50, 95]).round(3))
        ok &= np.abs(m) < .7; at = tuple(np.clip(np.round((p[ok]-LO)/q).astype(int), 0, n-1).T); w, c = np.zeros(n), np.zeros(n); np.add.at(w, at, sure[ok]); np.add.at(c, at, m[ok]*sure[ok])
        w, c = (nd.gaussian_filter(a, wide/q) for a in (w, c)); free = np.clip((lip-1.)/1.5 if only else (lip-.5)/1.3, 0, 1); most = .25 if only else MOST; tot = np.clip(tot+c/(w+.02)*(free if part is None else 1), -most, most)      # spread evenly over about 1 mm: a sharper spread leaves pits and steps
        at = np.stack(np.meshgrid(*[np.arange(k)*F.step/q for k in F.f.shape], indexing='ij')); f = F.f-nd.map_coordinates(tot, at, order=1, mode='nearest').astype(np.float32)
    if only: return Field(tot.astype(np.float32), q, LO)      # the correction alone (mm, on its coarse grid): for the ground, so that thin forms laid on it keep their body
    return Field(f, F.step, F.lo)
DEEP_EYE = .3      # mm: how far the eye's floor lies under the ring's middle (by eye)
RING, OUT = .085, dict(R=-.065, L=-.005)      # mm: half the ring's thickness, and how far its middle course lies outside the traced one, so that its outer size is the front photo's
def eye(s, h, L, X):
    p = round_loop(L[f'ring {s}'][:-1:3], 80, .02); c = p.mean(0); vt = np.linalg.svd(p-c)[2]; n = vt[2]*np.sign(vt[2]@(C[s].eye-c)); return c, n, p
def put(f, lo, g, at, op):
    i = np.round((at-lo[0])/lo[1]).astype(int); s = tuple(slice(a, a+b) for a, b in zip(i, g.shape)); f[s] = op(f[s], g)
def join(D, h):
    t = time.time(); m = trimesh.load(f'{D}/core.ply', process=False); m = trimesh.Trimesh(*trimesh.remesh.subdivide_loop(m.vertices, m.faces, 1), process=False); L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}
    say = lambda w: print(w, round(time.time()-t, 1), flush=True)
    with ThreadPoolExecutor(4) as ex:
        core = ex.submit(lambda: true_to_outlines(relief(field(np.array(m.vertices), np.array(m.faces), h), D), D)); ears = [ex.submit(ear, s, h, L) for s in 'RL']
        lo = LO+np.round((np.array([-14.5, 1.5, -6.5])-LO)/h)*h; X = grid(h, lo, np.array([1., 11.8, 6.5])); cr = ex.submit(crest_of, X)
        F = core.result(); mid = next(iter(lines(['culmen']).values()))[1]; F = Field(mouth.lips_on(shield_on(beak_on(F.f, F.lo, h), F.lo, h, mid[np.isfinite(mid).all(1)]), F.lo, h), h, F.lo); cr = cr.result(); ears = [e.result() for e in ears]
    f = F.f.copy(); at = (LO, h); say('parts')
    soft = (.12+.7*np.clip((-6.-(lo[0]+np.arange(cr.shape[0])*h))/3, 0, 1))[:, None, None]; put(f, at, cr, lo, lambda a, b: smin(a, b, soft))      # firm at the forehead, melting into the neck
    for l, g, r in ears:
        soft = (.15+2.2*np.clip((-4.5-(l[0]+np.arange(g.shape[0])*h))/3.5, 0, 1))[:, None, None]
        put(f, at, r, l, lambda a, b: smin(a, b, .7)); put(f, at, g, l, lambda a, b: smin(a, b, soft[:a.shape[0]]))
    say('crest and ears')
    f = true_to_outlines(Field(f, h, LO), D, 5, None, 1.).f; f = corners(f, LO, h); say('outlines')      # once more with crest and ears on, against the photos' whole outlines
    return f, L
BAR_UP = .5      # OUR OWN CHANGE: mm the whole bar stands nearer the crown than in the back photo. Why: where it is on the gold, 1.2 mm nearer the jaw than the centre of gravity, a hanging head nods 7 degrees, 5 are allowed; so it is 4.4 (hang.py)
SADDLE = (-1.55, .28, .28, 2.1, 3.6)      # OUR OWN CHANGE, not on the gold: place along the bar from its middle (+ to the head's right), how deep it is cut, how high its two shoulders stand, where they stand and where they end, mm. On the bar's side towards the head only, so nothing shows from behind. Why: on a straight bar a cord has no resting place, it runs to one end (hang.py)
def bar_line():
    """The bar's middle line from the back photo; how far behind the rim it sits is a guess."""
    w = []
    for px in [(1526, 1746), (1817, 1711), (2099, 1670), (2382, 1589), (2668, 1479)]: o, d = C['B'].rays(np.array(px, float)); w.append(o+d*((-16.6-o[0])/d[0]))
    return nd.gaussian_filter1d(np.stack([np.interp(np.linspace(0, 4, 400), range(5), c) for c in np.array(w).T], 1), 30, axis=0, mode='nearest')+(0, BAR_UP, 0)
def saddle(way):
    """Half the bar's thickness towards the head, at every place of its line."""
    at, cut, up, near, end = SADDLE; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; u = np.abs(s-s[-1]/2-at); S = lambda q: np.clip(q, 0, 1)**2*(3-2*np.clip(q, 0, 1)); return .9-cut+(cut+up)*S(u/near)-up*S((u-near)/(end-near))
def finish(f, L, h, t=None, eyes=True, walls=None):
    """The closed skin f hollowed, eyes and mouth cut, neck torn open, bar set in.
    walls: (wall, at the neck's edge) in mm for the casting: the hollow then keeps that TRUE distance from the outer skin everywhere."""
    t = t or time.time(); say = lambda w: print(w, round(time.time()-t, 1), flush=True); at = (LO, h); F = Field(f.copy(), h, LO)
    # hollow: the inside follows the outside, calmer (seen from behind)
    G = grid(h); x = G[..., 0]; wall = WALL_FRONT+(WALL_BACK-WALL_FRONT)*np.clip((-x-9)/5, 0, 1)+.35*np.clip(x, 0, 1)*np.clip(-5-G[..., 1], 0, 1)
    b, mm = np.array(RIM, float).T, C['B'].px_mm; o_, d = C['B'].rays(b[:2].T); b3 = o_+d*((-16.5-o_[0])/d[:, 0])[:, None]; ce = b3[:, 1:].mean(0); t0 = np.arctan2(b3[:, 2]-ce[1], b3[:, 1]-ce[0]); o = np.argsort(t0)      # the rim's thickness as the back photo shows it, place by place
    thick = np.interp(np.arctan2(G[..., 2]-ce[1], G[..., 1]-ce[0]).ravel(), t0[o], b[2][o]/mm, period=2*np.pi).reshape(x.shape); near = np.clip((-x-13)/2.5, 0, 1); wall = wall*(1-near)+np.maximum(thick, .24)*near
    o_, d = C['B'].rays(np.array(FOLD, float)); p = o_+d*((-16.8-o_[0])/d[0]); fold = np.exp(-((G[..., 1]-p[1])**2+(G[..., 2]-p[2])**2)/.55**2)*np.clip((-x-13.2)/2.5, 0, 1)      # the rim bent inward, metal and all
    F.f += (.45*fold).astype(np.float32); f = F.f.copy(); wall += .35*fold; inner = nd.gaussian_filter(F.f, .3/h)+wall; inner = np.maximum(inner, .25+.5*h-nd.distance_transform_edt(f < 0, sampling=h).astype(np.float32))      # never nearer than .25 mm to the true skin: the calmer copy broke through in the ruff's deep valleys
    if walls: wall = walls[0]+(walls[1]-walls[0])*np.clip((-x-15.)/1.2, 0, 1); deep = nd.distance_transform_edt(f < 0, sampling=h).astype(np.float32)-.5*h; g = wall-deep; inner = np.maximum(g, nd.gaussian_filter(g, .3/h)+.02).astype(np.float32)
    l = LO+np.round((np.array([-4.4, -8., -7.5])-LO)/h)*h; X = grid(h, l, np.array([10.2, -1.5, 7.5])); mo, floor, hole, around, corner = mouth.opening(X, cone, smin, smax); ml = l; print('corners of the mouth', np.round(corner, 1).tolist())
    for c in corner: inner += (.45 if walls else 1.3)*np.exp(-((G-c)**2).sum(-1)/1.9**2)          # the flesh of the mouth's corners is solid, as far as the front shows it; in the cast version thinner behind (at 1.3 each corner was two lumps that starve)
    # eyes (already drawn on the skin in forms.py when eyes=False)
    for s in 'RL' if eyes else '':
        c, n, p = eye(s, h, L, None); l = LO+np.round((c-2.2-LO)/h)*h; X = grid(h, l, l+4.4); r = np.sqrt(np.maximum(((X-c)**2).sum(-1)-((X-c)@n)**2, 0)); u = (X-c)@n
        p = p+unit(p-c)*OUT[s]; ring = cKDTree(np.concatenate([p+n*k for k in np.linspace(-.15, 0., 5)])).query(X)[0]-RING; R0 = np.linalg.norm(p-c, axis=1); T = cKDTree(p-((p-c)@n)[:, None]*n); foot = smax(r-R0[T.query(X-u[..., None]*n)[1]]-.1, np.maximum(u-.02, -u-1.2), .08); R0 = R0.mean()
        R1 = np.linalg.norm(p-c, axis=1)[T.query(X-u[..., None]*n)[1]]; well = smax(r-R1+.05, -u-DEEP_EYE+.16*np.clip(r/R1, 0, 1)**2, .08); well = np.maximum(well, u-1.)      # inside the ring the eye lies lower than the ring
        g = smin(smax(smin(ring, foot, .06), -well, .05), ring, .04); put(f, at, well, l, lambda a, b: smax(a, -b, .05)); put(f, at, g, l, lambda a, b: smin(a, b, .08))
        if s == 'R': put(f, at, np.linalg.norm(X-(c-n*1.14), axis=-1)-1.1, l, lambda a, b: smin(a, b, .04))      # this one is domed
        print('eye', s, 'middle', c.round(2), 'ring', R0.round(2))
    # the inner lip and the mouth's corners are metal: the hollow stops behind them (how thick they are is a guess, about .8 mm)
    l = ml; X = grid(h, l, np.array([10.2, -1.5, 7.5])); flesh = smax(smax(around-.5, .05-hole, .2), smax(floor-.8-X[..., 0], X[..., 0]-floor-.6, .2), .2)
    cut = inner; put(cut, at, flesh, l, lambda a, b: smax(a, -b, .2)); put(cut, at, mo, l, lambda a, b: smin(a, b, .2))
    # the torn neck edge
    rim = np.concatenate([L['rim L'], L['rim R']]); mid = np.array([rim[:, 1].mean(), rim[:, 2].mean()]); a = np.arctan2(rim[:, 2]-mid[1], rim[:, 1]-mid[0]); o = np.argsort(a); ang = np.linspace(-np.pi, np.pi, 361)
    xr = np.interp(ang, a[o], rim[o, 0], period=2*np.pi); xr = nd.gaussian_filter1d(xr, 1.5, mode='wrap'); th = np.arctan2(G[..., 2]-mid[1], G[..., 1]-mid[0]); behind = np.interp(th.ravel(), ang, xr).reshape(th.shape)-x
    f = smax(smax(f, -cut, .06), behind, .06)
    say('hollow')
    # the bar, bent up toward the head's right side; how far behind the rim it sits is a guess
    way = bar_line(); s = tuple(slice(max(int((a-1.5-o)/h), 0), int((b+1.5-o)/h)) for a, b, o in zip(way.min(0), way.max(0), LO)); k = cKDTree(way).query(G[s].reshape(-1, 3), workers=-1)[1]; v = (G[s].reshape(-1, 3)-way[k]).reshape(G[s].shape); half = saddle(way)[k].reshape(v.shape[:3]); v[..., 0] = np.where(v[..., 0] > 0, v[..., 0]*(.9/half), v[..., 0]); bar = ((np.abs(v)**3.5).sum(-1))**(1/3.5)-.9; whole = np.full(f.shape, 9., np.float32); whole[s] = smax(bar, F.f[s]+.08, .05); say('bar')
    return Field(f.astype(np.float32), h), Field(whole, h)
def largest(F):
    l, n = nd.label(F.f < 0); z = np.bincount(l.ravel())[1:]; print('loose pieces', n, sorted(z.tolist())[::-1][:5]); k = 1+z.argmax(); f = np.where((F.f < 0) & (l != k), .5*F.step, F.f)
    l, n = nd.label(f >= 0); z = np.bincount(l.ravel())[1:]; shut = (f >= 0) & (l != 1+z.argmax()); print('air shut in, cells', int(shut.sum()), 'at', (F.lo+np.argwhere(shut).mean(0)*F.step).round(1).tolist() if shut.any() else ''); assert shut.sum()*F.step**3 < 2., 'a real hollow is shut in'; near = nd.binary_dilation(shut, np.ones((3, 3, 3))); f[near] = np.minimum(f[near], -.5*F.step)
    return Field(np.where(np.abs(f) < 1e-4, 1e-4, f).astype(np.float32), F.step, F.lo)      # no value at zero: it makes slivers in the skin
if __name__ == '__main__':
    D = sys.argv[1]; h = float(sys.argv[2]) if len(sys.argv) > 2 else .125; f, L = join(D, h); np.savez(f'{D}/outer.npz', f=f, step=h, lo=LO); head, bar = (largest(b) for b in finish(f, L, h)); F = Field(np.minimum(head.f, bar.f), head.step, head.lo)
    for n, b in dict(head=head, bar=bar, clay=F).items(): np.savez(f'{D}/{n}.npz', f=b.f, step=b.step, lo=b.lo)      # clay = both together, for the pictures
    from look1 import four; four(F, .5).save(f'{D}/look.jpg')
