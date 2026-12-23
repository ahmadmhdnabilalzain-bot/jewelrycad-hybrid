"""The beak: two full planes in one crisp crease, and on them the fan plate, a clear triangle with a step round it and fine grooves. Edges traced in the front photo; how deep they lie comes from the
clay's skin, the middle line from both side outlines."""
import numpy as np
from planes import *
from scipy.interpolate import LinearNDInterpolator
from matplotlib.path import Path
from places import lines
from relief import hit
from core import Field
FLANK = dict(R=[(1905,1575),(1870,1625),(1845,1680),(1840,1730),(1870,1770)], L=[(2240,1520),(2285,1580),(2325,1650),(2350,1710),(2340,1770)])      # how far out each plane stays flat
PLATE = dict(R=[(1945,1318),(1915,1390),(1890,1470),(1888,1555),(1945,1590),(2035,1632),(2080,1655)], L=[(2125,1318),(2180,1360),(2220,1420),(2243,1482),(2168,1550),(2112,1612),(2084,1655)])
FAN = [[(1965,1370),(1935,1445),(1905,1525)], [(1995,1385),(1965,1480),(1945,1560)], [(2020,1420),(2000,1510),(1992,1590)], [(2040,1470),(2030,1560),(2042,1628)], [(2068,1420),(2072,1520),(2092,1605)], [(2100,1390),(2125,1470),(2148,1545)], [(2135,1375),(2172,1435),(2188,1515)], [(2165,1365),(2200,1415),(2226,1475)]]
VALE = [(1040,1905,2050,2255),(1100,1925,2055,2232),(1180,1935,2055,2225),(1260,1935,2050,2235),(1310,1925,2045,2245)]      # front photo: at height y the right brow's edge, the valley's foot, the left brow's edge (x)
DEEP = .75      # mm, how deep the valley's foot lies under the brows' edges (a guess)
PROUD, CUT = .1, .2      # mm: how far the plate's edge stands over the beak, how deep the fine grooves go (guesses; the step shows in both side photos as about this much)
def beak_on(f, lo, h):
    """The beak faces forward, so its skin is one height x over (y, z); the skin is slid along x onto the new height, which cannot tear or fold."""
    F = Field(f, h, lo); mid = next(iter(lines(['culmen']).values()))[1]; mid = mid[np.isfinite(mid[:, 0])]; n = 200; at = lambda a, b: np.stack([np.interp(np.linspace(a, b, n), -mid[:, 1], mid[:, k]) for k in range(3)], 1)      # by height, downward
    q = .06; y, z = np.arange(-6, 5.6, q), np.arange(-4.5, 4.5, q); Y, Z = np.meshgrid(y, z, indexing='ij'); x = np.arange(9.5, 0, -.05); v = F(np.stack(np.broadcast_arrays(x, Y[..., None], Z[..., None]), -1)); k = np.maximum((v < 0).argmax(-1), 1); a, b = (np.take_along_axis(v, (k-j)[..., None], -1)[..., 0] for j in (1, 0)); G = x[k-1]-.05*a/(a-b)
    G0 = G.copy(); see = lambda p, n=n: hit(F, C['F'], along(np.array(p, float), n))[0]; yz = np.stack([Y, Z], -1).reshape(-1, 2)
    def inside(loop):      # mm inside the closed course, negative outside
        d = cKDTree(np.concatenate([np.linspace(p, r, 40) for p, r in zip(loop, np.roll(loop, -1, 0))])).query(yz)[0]; return (d*np.where(Path(loop).contains_points(yz), 1, -1)).reshape(Y.shape)
    ease = lambda t: (lambda t: t*t*(3-2*t))(np.clip(t, 0, 1)); fl, fr = see(FLANK['L']), see(FLANK['R']); crease = at(.9, 4.25)
    T = np.concatenate([fr*(1-t)+crease*t for t in np.linspace(0, 1, 40)]+[crease*(1-t)+fl*t for t in np.linspace(0, 1, 40)[1:]]); t = LinearNDInterpolator(T[:, 1:], T[:, 0])(Y, Z); w = ease(inside(np.r_[fr[::8], fl[::-8]][:, 1:])/.45); w[~np.isfinite(t)] = 0; w *= .55; G = G*(1-w)+np.nan_to_num(t)*w
    pr, pl = see(PLATE['R']), see(PLATE['L']); d = inside(np.r_[pr[::8], pl[::-8]][:, 1:]); slope = np.sqrt(1+sum(k*k for k in np.gradient(nd.gaussian_filter(G, 3), q)))
    out = PROUD*ease(d/.16+.5)-.1*np.exp(-((d+.16)/.14)**2)      # the step, and the fine crease at its foot
    for g in FAN:
        p = see(g, 80); e, i = cKDTree(p).query(np.stack([G, Y, Z], -1).reshape(-1, 3)); run = np.interp(i/79, [0, .3, .9, 1], [.2, 1, 1, .8]); out -= (CUT*run*np.exp(-(e/.13)**2)).reshape(Y.shape)
    px = C['F'].project(np.stack([G0, Y, Z], -1).reshape(-1, 3))[0]; v = np.array(VALE, float).T; a, m, b = (np.interp(px[:, 1], v[0], k) for k in v[1:]); t = np.where(px[:, 0] < m, (px[:, 0]-a)/(m-a), (b-px[:, 0])/(b-m))
    vale = (DEEP*np.clip(np.clip(t, 0, 1), 0, .85)*ease((px[:, 1]-1095)/70)*ease((1335-px[:, 1])/45)).reshape(Y.shape)*(d < 0)      # two planes falling from the brows to the valley's foot
    G += out*slope-vale*np.minimum(slope, 1.2); D = np.clip(nd.gaussian_filter(G-G0, .6), -.9, .9); edge = ease(np.minimum.reduce([Y-y[0], y[-1]-Y, Z-z[0], z[-1]-Z])/.5); D *= edge; print('beak: skin slid along x, mm, most', np.abs(D).max().round(2))
    a = np.maximum(((np.array([-1., y[0], z[0]])-lo)/h).astype(int), 0); X = lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, np.minimum(((np.array([10., y[-1], z[-1]])-lo)/h).astype(int), f.shape))], indexing='ij'), -1)*h; c = [(X[..., 1]-y[0])/q, (X[..., 2]-z[0])/q]
    s, g0 = (nd.map_coordinates(m, c, order=1, mode='nearest') for m in (D, G0)); s *= ease((X[..., 0]-g0+2.5)/1.5); p = X.copy(); p[..., 0] -= s; f = f.copy(); f[tuple(slice(i, i+m) for i, m in zip(a, X.shape[:3]))] = F(p).astype(f.dtype); return f
