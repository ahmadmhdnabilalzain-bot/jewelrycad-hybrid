"""Between the brows and down to the beak's edge, as planes in one height field x(y, z) seen from the front: first the faces, then the cuts.
Two faces fall from the brows' ridges into a V; the fan's body runs on the line the side photo measures (culmen) and starts in the hollow under them; where faces and fan meet, the higher one stands and the break is clear by itself.
Then nine pits are gouged out of the fan, as counted on the photo enlarged four times; what is left between them are its rays."""
import numpy as np
from scipy import ndimage as nd
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
from matplotlib.path import Path
from core import Field
from places import C
cam = C['F']; ease = lambda a: np.clip(a, 0, 1)**2*(3-2*np.clip(a, 0, 1))
A = [(1861,1016),(1880,1045),(1903,1091),(1922,1130),(1938,1166),(1952,1200),(1962,1235),(1969,1270),(1971,1300)]      # the brows' ridges, the picture's left and right one
B = [(2292,1036),(2274,1067),(2252,1092),(2230,1121),(2217,1150),(2211,1200),(2212,1242),(2224,1290),(2238,1335)]
V = [(2106,1000,1.5),(2105,1045,1.17),(2102,1100,.84),(2099,1155,.6),(2094,1210,.42),(2086,1255,.33),(2076,1300,.33)]      # the valley: pixel, and how far forward (mm). The depth is by eye: half an eye ring under what the judge saw; no photo shows it from the side
BREAK = [(1900,1330),(1935,1306),(1970,1302),(2040,1300),(2090,1310),(2130,1342),(2165,1362),(2200,1352),(2245,1345)]      # where the brows' faces end over the fan
RIM = [(1868,1536),(1884,1562),(1950,1592),(2000,1612),(2060,1637),(2114,1606),(2166,1557),(2210,1520),(2246,1496)]; SIDE = [(1866,1480),(1878,1425),(1900,1372),(1935,1322),(2262,1440),(2258,1392),(2246,1350)]
# middle line from the hollow to the rim, half width at its widest, depth: pixels, pixels, mm. Narrow at the top, widest at two thirds; each runs out INTO the rim, none stops free in the field; no two alike
PITS = [([(1926,1366),(1906,1420),(1891,1470),(1880,1540)], 12, .16), ([(1966,1378),(1946,1424),(1926,1478),(1905,1566)], 14, .2), ([(1996,1370),(1978,1430),(1957,1492),(1938,1583)], 10, .15), ([(2012,1398),(1997,1448),(1990,1510),(1993,1606)], 22, .28), ([(2040,1384),(2037,1445),(2039,1535),(2047,1634)], 16, .24),
    ([(2075,1364),(2078,1440),(2087,1515),(2103,1614)], 25, .31), ([(2100,1382),(2121,1430),(2146,1482),(2166,1557)], 22, .27), ([(2128,1360),(2161,1403),(2186,1450),(2203,1511)], 15, .22), ([(2158,1368),(2191,1397),(2219,1440),(2238,1503)], 12, .15)]
# measured: ends and beginnings of the pits, met from the front and a side photo; on the head's right the sight lines pass within .1 mm, on its left within .1 to .35
MET = [(2.65,.78,1.62),(3.42,.81,.9),(4.05,.65,.55),(4.49,.55,-.29),(3.8,.63,-.81),(2.9,1.06,-.88)]
RIM_X = [4.25,4.6,6.1,6.68,7.02,6.3,5.45,4.35,3.2]      # how far forward the rim stands at RIM, from the same marks; on the picture's right they are sure to .35 mm only, so there the ground goes back .1 at most: more left dents in the beak's flat
FLAT = [((2140,1652),.2), ((2140,1684),.24), ((2140,1716),.16), ((2176,1620),.12), ((2176,1652),.3), ((2176,1684),.33), ((2176,1732),.24), ((2220,1652),.26), ((2220,1684),.33), ((2220,1732),.26), ((2265,1684),.2)]      # the beak's left side sagged up to .4 mm behind the plane from rim to lip: filled to it, mm forward
def ground(G):
    """The ground brought to the fan's rim: under it, down the beak and out to the sockets the shift dies away."""
    h = G.step; now = front(G, RIM); o, d = cam.rays(np.array(RIM, float)); move = np.maximum(np.array(RIM_X)-now[:, 0], -.1); want = now+d*(move/d[:, 0])[:, None]; still = front(G, [(1872,1445),(1880,1415),(1900,1372),(1926,1330),(2255,1385),(1892,1398),(1903,1335),(2225,1345),(2246,1420),(1790,1490),(1800,1570),(1820,1640),(1880,1720),(1980,1780),(2090,1800),(2200,1815),(2290,1790),(2350,1690),(2340,1590),(2310,1500),(1800,1420),(2320,1400),(1840,1340),(2290,1330),(1980,1250),(2100,1250),(2200,1250)])
    sag = front(G, [q for q, _ in FLAT]); p = np.concatenate([want, still, sag]); D = RBFInterpolator(p[:, 1:], np.r_[want[:, 0]-now[:, 0], np.zeros(len(still)), [a for _, a in FLAT]], kernel='linear', smoothing=.02)
    lo, hi = np.array([-1., -4.2, -4.4]), np.array([9., 3.2, 4.]); a, b = (np.round((q-G.lo)/h).astype(int) for q in (lo, hi)); k = tuple(slice(i, j) for i, j in zip(a, b)); x, y, z = (G.lo[n]+np.arange(a[n], b[n])*h for n in range(3)); Y, Z = np.meshgrid(y, z, indexing='ij'); m = D(np.stack([Y, Z], -1).reshape(-1, 2)).reshape(Y.shape)
    e = np.concatenate([still[:, 1:]]); from scipy.spatial import ConvexHull; e = e[ConvexHull(e).vertices]; q = np.stack([Y, Z], -1).reshape(-1, 2); away = cKDTree(bend(np.r_[e, e[:1]], 800)).query(q)[0]*np.where(Path(e).contains_points(q), 1, 0); m = nd.gaussian_filter(m*ease(away/.6).reshape(Y.shape), .12/h)
    shift = m[None]*ease((x-.3)/1.6)[:, None, None]; c = np.stack(np.meshgrid(*[np.arange(len(v), dtype=float) for v in (x, y, z)], indexing='ij')); c[0] -= shift/h; f = G.f.copy(); f[k] = nd.map_coordinates(G.f[k], c, order=3, mode="nearest"); print('fan rim brought forward, mm', (want[:, 0]-now[:, 0]).round(2)); return Field(f, h, G.lo)
def front(F, px, near=14):
    """The skin's places under pixels of the front photo."""
    o, d = cam.rays(np.array(px, float)); o = np.broadcast_to(o, d.shape); T = np.linalg.norm(o[0])-near+np.arange(0, 24, .02); v = F((o[:, None]+d[:, None]*T[None, :, None]).reshape(-1, 3)).reshape(len(d), -1); return o+d*T[(v < 0).argmax(1)][:, None]
def bend(p, n=200): p = np.array(p, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]; return PchipInterpolator(u, p)(np.linspace(0, u[-1], n))
def surface(F, G, culmen, y, z, sharp=1.5):
    """x over the grid y, z.  F: the head with its brows and sockets drawn; G: the ground with the beak's planes."""
    Y, Z = np.meshgrid(y, z, indexing='ij'); m = culmen[np.argsort(-culmen[:, 1])]; at = lambda p, q, k: np.interp(-q, -p[:, 1], p[:, k])
    a, b = (nd.gaussian_filter1d(front(F, bend(q)[:, :2]), 6, axis=0, mode='nearest') for q in (A, B)); v = bend(V); o, d = cam.rays(v[:, :2]); v = o+d*((v[:, 2]-o[0] if np.ndim(o) == 1 else v[:, 2]-o[:, 0])/d[:, 0])[:, None]
    a, b, v = (q[np.argsort(-q[:, 1])] for q in (a, b, v)); za, zb, zv, xa, xb, xv = (at(p, Y, k) for p, k in ((a, 2), (b, 2), (v, 2), (a, 0), (b, 0), (v, 0)))
    left, right = xv+(xa-xv)*(Z-zv)/(za-zv), xv+(xb-xv)*(Z-zv)/(zb-zv); faces = (left+right+np.sqrt((left-right)**2+sharp**2))/2      # two planes and one line, its floor a little round
    k = front(F, bend(BREAK)[:, :2]); k = k[np.argsort(k[:, 2])]; under = np.interp(Z, k[:, 2], k[:, 1])-Y; under = np.maximum(under, 0)
    r = front(G, RIM); r[:, 0] += .03; s = front(F, SIDE); print('panel sides, x', s.round(2).tolist()); c = m[(m[:, 1] < 1.8) & (m[:, 1] > -1.75)][::1]; root = np.array([[1.5,2.02,-.2],[1.55,1.95,.5],[1.55,1.72,-1.0]]); p = np.concatenate([c, r, s, root, np.array(MET)]); body = RBFInterpolator(p[:, 1:], p[:, 0], kernel='thin_plate_spline', smoothing=.01)(np.stack([Y, Z], -1).reshape(-1, 2)).reshape(Y.shape)
    faces = np.where(faces > body, body+(faces-body)*np.exp(-(under/.3)**2), faces)      # past the break the brows' planes land on the fan: carried on, they stood beside it as a thin wall
    q = cam.project(np.stack([body, Y, Z], -1).reshape(-1, 3))[0]; cutaway = np.zeros(len(q))
    for line, w, deep in PITS:
        l = bend(line, 300); d, i = cKDTree(l).query(q, distance_upper_bound=w); hit = np.isfinite(d); t = i[hit]/299; run = ease((t+.03)/.5); half = w*(.3+.7*ease((t+.05)/.7))*np.sqrt(np.clip((1.001-t)/.42, 0, 1)); cutaway[hit] = np.maximum(cutaway[hit], 1.1*deep*run*np.minimum(1, (1.001-t)/.12)**.5*np.clip(1-(d[hit]/half)**2, 0, 1)**.6)
    soft = lambda a, b, w=.9: (a+b+np.sqrt((a-b)**2+w**2))/2-.12*w      # the fan rises out of the hollow in a round, no ledge
    fan = np.where(under > 0, soft(body, faces), body)-cutaway.reshape(Y.shape)*np.minimum(np.sqrt(1+sum(g**2 for g in np.gradient(body, y[1]-y[0]))), 2.2); return np.where(under > 0, fan, soft(faces, fan))
SOFT = [(2236,1325),(2246,1350),(2258,1392),(2260,1430)]      # here the panel stands before the socket: a narrow border hung over it and left a crack
def edge():      # the panel's outline in the photo
    return np.concatenate([bend(A)[:, :2], bend([(1971,1300),(1935,1322),(1900,1372),(1878,1425),(1866,1480),(1868,1536)])[:, :2], bend([(1868,1536),(1884,1562),(1950,1592),(2000,1612),(2060,1637),(2084,1660)])[:, :2], bend([(2084,1660),(2114,1606),(2166,1557),(2210,1520),(2246,1496)])[:, :2], bend([(2246,1496),(2262,1440),(2258,1392),(2246,1350)])[:, :2], bend(B)[::-1, :2]])
def put(F, G, culmen, fade=.12):
    """The panel laid into the head: its surface as close points with their normals, so a steep flank is as true as a flat face."""
    h = F.step; fine = .025; lo, hi = np.array([-.2, -2.4, -3.2]), np.array([8.6, 5.3, 2.9]); a, b = (np.round((q-F.lo)/h).astype(int) for q in (lo, hi)); k = tuple(slice(i, j) for i, j in zip(a, b)); y, z = (np.arange(lo[n]-.1, hi[n]+.1, fine) for n in (1, 2)); Y, Z = np.meshgrid(y, z, indexing='ij')
    X = nd.gaussian_filter(surface(F, G, culmen, y, z), .8); g = np.gradient(X, fine); s = np.stack([X, Y, Z], -1).reshape(-1, 3); N = np.stack([np.ones_like(X), -g[0], -g[1]], -1).reshape(-1, 3); N /= np.linalg.norm(N, axis=1, keepdims=True)
    e = edge(); soft = cKDTree(bend(SOFT)[:, :2]); within = lambda p: (lambda q: ease(cKDTree(e).query(q)[0]/cam.px_mm*np.where(Path(e).contains_points(q), 1, -1)/(fade+.3*ease(1.3-soft.query(q)[0]/40))))(cam.project(p)[0]); W = within(s)
    x = F.lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1).reshape(-1, 3)*h; d, i = cKDTree(s).query(x, distance_upper_bound=1.3, workers=-1); hit = np.isfinite(d); i = i[hit]; r = ((x[hit]-s[i])*N[i]).sum(1); r = np.where(np.abs(r) > .3, np.sign(r)*d[hit], r); w = np.minimum(W[i], within(x[hit]))*ease((5.25-x[hit][:, 1])/.4)      # by the surface's place and by the cell's own: past the outline nothing
    f = F.f.copy(); v = f[k].reshape(-1); old = v[hit]; t = ease((x[hit][:, 1]-3.7)/.5); r = r*(1-t)+np.maximum(r, old)*t; new = old*(1-w)+r*w; new = np.where((d[hit] > .9) & (np.sign(old) == np.sign(r)), old, new); v = v.copy(); v[hit] = new; f[k] = v.reshape(f[k].shape)
    return Field(f.astype(np.float32), h, F.lo)
