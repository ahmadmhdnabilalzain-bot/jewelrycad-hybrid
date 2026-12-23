"""The beak: two full planes in one crisp crease, and on them the fan plate, a clear triangle with a step round it and fine grooves. Edges traced in the front photo; how deep they lie comes from the
clay's skin, the middle line from both side outlines."""
import numpy as np
from planes import *
from scipy.interpolate import LinearNDInterpolator
from matplotlib.path import Path
from places import lines
from relief import hit
from core import Field
from hulls import smax, smin
FLANK = dict(R=[(1905,1575),(1870,1625),(1845,1680),(1840,1730),(1870,1770)], L=[(2240,1520),(2285,1580),(2325,1650),(2350,1710),(2340,1770)])      # how far out each plane stays flat
PLATE = dict(R=[(1945,1318),(1915,1390),(1890,1470),(1888,1555),(1945,1590),(2035,1632),(2080,1655)], L=[(2125,1318),(2180,1360),(2220,1420),(2243,1482),(2168,1550),(2112,1612),(2084,1655)])
FAN = [[(1965,1370),(1935,1445),(1905,1525)], [(1995,1385),(1965,1480),(1945,1560)], [(2020,1420),(2000,1510),(1992,1590)], [(2040,1470),(2030,1560),(2042,1628)], [(2068,1420),(2072,1520),(2092,1605)], [(2100,1390),(2125,1470),(2148,1545)], [(2135,1375),(2172,1435),(2188,1515)], [(2165,1365),(2200,1415),(2226,1475)]]
# the brows, front photo: outline, lit front edge, inner corner; between two courses the skin is flat, and from the inner corners one plane each falls to the valley's foot.  (x, y, how far forward in mm: from the skin there, or None)
BROW = dict(R=([(1500,1275),(1590,1130),(1690,1033),(1780,1004),(1858,1006)], [(1520,1300),(1615,1165),(1712,1056),(1795,1046),(1848,1080),(1900,1180),(1930,1300)], [(1862,1012),(1900,1085),(1940,1190),(1958,1300)]),
 L=([(2640,1240),(2570,1100),(2470,1032),(2380,1010),(2300,1014)], [(2612,1262),(2545,1140),(2460,1088),(2370,1072),(2288,1084),(2246,1160),(2226,1290)], [(2292,1020),(2252,1090),(2216,1180),(2204,1290)]))
FOOT = [(2058,1018,.35),(2062,1100,.6),(2056,1200,.95),(2050,1300,1.5)]      # the valley's foot (depth a guess: no photo looks into it)
LID = dict(R=[(1598,1405),(1608,1290),(1645,1205),(1708,1132),(1760,1104),(1815,1118),(1865,1185),(1900,1260),(1914,1330)], L=[(2258,1330),(2262,1250),(2288,1182),(2340,1148),(2410,1150),(2480,1190),(2540,1260),(2568,1350),(2565,1430),(2535,1512)])      # the upper lid's inner edge
LOWER = dict(R=[(1592,1412),(1635,1492),(1682,1568)])      # the lower lid's inner edge
PROUD, CUT = .1, .2      # mm: how far the plate's edge stands over the beak, how deep the fine grooves go (guesses; the step shows in both side photos as about this much)
def brows(G, F, Y, Z, yz, inside, ease):
    """Flat faces strung between the brows' courses, and the lids as steps with a firm edge."""
    def lie(p, n=160):      # a course on the calm skin, its depth evened so that the faces come out flat
        p = np.array(p, float); q = np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(p)), a) for a in p.T], 1); q = nd.gaussian_filter1d(q, 5, axis=0, mode='nearest'); h, _ = hit(F, C['F'], q[:, :2]); return h, q
    def at_x(q, x): o, d = C['F'].rays(q[:, :2]); return o+d*((x-o[..., 0])/d[:, 0])[:, None]
    foot = lie(FOOT)[1]; foot = at_x(foot, foot[:, 2]); tri = []; loops = []; heads = {}
    for s, (top, edge, corner) in BROW.items():
        e, qe = lie(edge); xe = nd.gaussian_filter1d(e[:, 0], 12, mode='nearest')+.06; e = at_x(qe, xe); T, qt = lie(top); k = cKDTree(e[:, 1:]).query(T[:, 1:])[1]; t = at_x(qt, nd.gaussian_filter1d(xe[k], 8, mode='nearest')-.75)
        c, qc = lie(corner); k = cKDTree(e[:, 1:]).query(at_x(qc, 2.)[:, 1:])[1]; c = at_x(qc, nd.gaussian_filter1d(xe[k], 8, mode='nearest')-.0)
        m = int(np.argmin(np.linalg.norm(e[:, 1:]-t[-1, 1:], axis=1))); up = np.stack([np.interp(np.linspace(0, m, 160), range(160), a) for a in e.T], 1); down = np.stack([np.interp(np.linspace(m, 159, 160), range(160), a) for a in e.T], 1)
        heads[s] = c
        for a, b in ((t, up), (down, c), (c, foot)): tri += [a*(1-w)+b*w for w in np.linspace(0, 1, 24)]
        loops.append(np.concatenate([t[::8], c[::8], down[::-8], up[::-8]]))
    first = {s: heads[s][0] for s in 'RL'}; way = np.array([first['R'], foot[0], first['L']]); way = np.concatenate([np.linspace(way[k], way[k+1], 60) for k in (0, 1)]); up = way.copy(); up[:, 1] = 5.35; up[:, 0] = G.ravel()[cKDTree(yz).query(up[:, 1:])[1]]      # behind the valley's head one short plane to the crest's foot
    tri += [way*(1-w)+up*w for w in np.linspace(0, 1, 24)]; loops.append(np.r_[way[::8], up[::-8]])
    P = np.concatenate(tri); g = LinearNDInterpolator(P[:, 1:]+1e-5*np.random.default_rng(0).normal(size=(len(P), 2)), P[:, 0])(Y, Z)
    m = np.logical_or.reduce([inside(l[:, 1:]) > 0 for l in loops]+[inside(np.r_[heads['R'][::8], foot[::-8]][:, 1:]) > 0, inside(np.r_[heads['L'][::8], foot[::-8]][:, 1:]) > 0]); m = nd.binary_closing(m, iterations=6); d = .06*(nd.distance_transform_edt(m)-nd.distance_transform_edt(~m)); w = ease(d/.24+.6); w[~np.isfinite(g)] = 0; G = G*(1-w)+np.nan_to_num(g)*w
    for s, L in list(LID.items())+list(LOWER.items()):
        l = lie(L)[0]; k = cKDTree(l[:, 1:]); r, i = k.query(yz); r, i = r.reshape(Y.shape), i.reshape(Y.shape); c = l[:, 1:].mean(0) if len(L) > 4 else np.array([.4, 2.7]); n = np.gradient(l[:, 1:], axis=0); n = np.stack([n[:, 1], -n[:, 0]], 1); n /= np.linalg.norm(n, axis=1, keepdims=True); n *= np.sign(((l[:, 1:]-c)*n).sum(1).sum())
        u = ((np.stack([Y, Z], -1)-l[i, 1:])*n[i]).sum(-1); run = np.interp(i, [0, 6, 153, 159], [0, 1, 1, 0]); near = np.clip((.95-r)/.4, 0, 1)*(np.abs(u) > .6*r)      # u: mm outside the edge
        steep = np.clip(np.sqrt(1+sum(k*k for k in np.gradient(nd.gaussian_filter(G, 4), .06))), 1, 1.7)
        G = G+steep*run*near*np.where(u > 0, .2*np.clip(1-u/.3, 0, 1)-.16*np.exp(-((u-.42)/.1)**2), .2-.5*ease(-u/.12)*np.exp(np.minimum(u, 0)/.5))
    return G, d
def beak_on(f, lo, h):
    """The beak faces forward, so its skin is one height x over (y, z); the skin is slid along x onto the new height, which cannot tear or fold."""
    F = Field(f, h, lo); mid = next(iter(lines(['culmen']).values()))[1]; mid = mid[np.isfinite(mid[:, 0])]; n = 200; at = lambda a, b: np.stack([np.interp(np.linspace(a, b, n), -mid[:, 1], mid[:, k]) for k in range(3)], 1)      # by height, downward
    q = .06; y, z = np.arange(-6, 5.6, q), np.arange(-4.5, 4.5, q); Y, Z = np.meshgrid(y, z, indexing='ij'); x = np.arange(9.5, -4, -.05); v = F(np.stack(np.broadcast_arrays(x, Y[..., None], Z[..., None]), -1)); k = np.maximum((v < 0).argmax(-1), 1); a, b = (np.take_along_axis(v, (k-j)[..., None], -1)[..., 0] for j in (1, 0)); G = x[k-1]-.05*a/(a-b)
    met_ = (v < 0).any(-1); G0 = G.copy(); see = lambda p, n=n: hit(F, C['F'], along(np.array(p, float), n))[0]; yz = np.stack([Y, Z], -1).reshape(-1, 2)
    def inside(loop):      # mm inside the closed course, negative outside
        d = cKDTree(np.concatenate([np.linspace(p, r, 40) for p, r in zip(loop, np.roll(loop, -1, 0))])).query(yz)[0]; return (d*np.where(Path(loop).contains_points(yz), 1, -1)).reshape(Y.shape)
    ease = lambda t: (lambda t: t*t*(3-2*t))(np.clip(t, 0, 1)); fl, fr = see(FLANK['L']), see(FLANK['R']); crease = at(.9, 4.25)
    T = np.concatenate([fr*(1-t)+crease*t for t in np.linspace(0, 1, 40)]+[crease*(1-t)+fl*t for t in np.linspace(0, 1, 40)[1:]]); t = LinearNDInterpolator(T[:, 1:], T[:, 0])(Y, Z); w = ease(inside(np.r_[fr[::8], fl[::-8]][:, 1:])/.45); w[~np.isfinite(t)] = 0; w *= .55; G = G*(1-w)+np.nan_to_num(t)*w
    pr, pl = see(PLATE['R']), see(PLATE['L']); d = inside(np.r_[pr[::8], pl[::-8]][:, 1:]); slope = np.sqrt(1+sum(k*k for k in np.gradient(nd.gaussian_filter(G, 3), q)))
    out = PROUD*ease(d/.16+.5)-.1*np.exp(-((d+.16)/.14)**2)      # the step, and the fine crease at its foot
    for g in FAN:
        p = see(g, 80); e, i = cKDTree(p).query(np.stack([G, Y, Z], -1).reshape(-1, 3)); run = np.interp(i/79, [0, .3, .9, 1], [.2, 1, 1, .8]); out -= (CUT*run*np.exp(-(e/.13)**2)).reshape(Y.shape)
    G, face = brows(G, F, Y, Z, yz, inside, ease)
    G += out*slope; D = np.clip(nd.gaussian_filter(G-G0, .8), -1.8, 1.8); edge = ease(np.minimum.reduce([Y-y[0], y[-1]-Y, Z-z[0], z[-1]-Z])/.5); D *= edge*met_; print('beak: skin slid along x, mm, most', np.abs(D).max().round(2))
    a = np.maximum(((np.array([-6., y[0], z[0]])-lo)/h).astype(int), 0); X = lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, np.minimum(((np.array([10., y[-1], z[-1]])-lo)/h).astype(int), f.shape))], indexing='ij'), -1)*h; c = [(X[..., 1]-y[0])/q, (X[..., 2]-z[0])/q]
    s, g0, c_face = (nd.map_coordinates(m, c, order=1, mode='nearest') for m in (D, G0, face)); s *= ease((X[..., 0]-g0+2.5)/1.5); p = X.copy(); p[..., 0] -= s; f = f.copy(); f[tuple(slice(i, i+m) for i, m in zip(a, X.shape[:3]))] = smin(F(p), smax(np.maximum(.7*(X[..., 0]-g0-s), g0+s-2.8-X[..., 0]), .12-c_face, .15), .04).astype(f.dtype)
    return f
def corners(f, lo, h):
    for p, r in (((-.2, 4.7, 1.15), (.8, 4.6, 1.6)), ((-.2, 4.7, -1.4), (.75, 4.55, -2.15))):      # the corner behind each brow, where brow, valley and crest meet, is filled
        p, r = np.array(p), np.array(r); a = ((np.minimum(p, r)-1.2-lo)/h).astype(int); X = lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, ((np.maximum(p, r)+1.2-lo)/h).astype(int))], indexing='ij'), -1)*h
        t = np.clip((X-p)@(r-p)/((r-p)@(r-p)), 0, 1); k = tuple(slice(i, i+m) for i, m in zip(a, X.shape[:3])); f[k] = smin(f[k], np.linalg.norm(X-p-t[..., None]*(r-p), axis=-1)-.45, .3).astype(f.dtype)
    return f
