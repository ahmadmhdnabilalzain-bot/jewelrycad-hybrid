"""The mouth: both lips one flat band closed to a ring, a fine groove above it, a web in each corner. Edges traced in the front photo and a side photo, station by station."""
import numpy as np
from marks import MARKS
from planes import *
R, L = 'R', 'L'
# the ring's inner edge, from the beak's tip over the head's right corner along the lower lip and back over the left corner
INNER = [((2150,1957),(3195,1942),R),((2050,1940),(3130,1949),R),((1950,1922),(3075,1955),R),((1850,1900),(3020,1957),R),((1757,1885),(2972,1958),R),((1665,1876),(2840,1980),R),((1605,1887),(2690,2016),R),((1566,1918),(2590,2050),R),((1555,1955),(2535,2078),R),
 ((1575,1988),(2550,2088),R),((1640,2012),(2695,2072),R),((1720,2032),(2835,2066),R),((1800,2045),(2930,2062),R),((1900,2053),(2985,2060),R),((1980,2060),(3035,2054),R),((2065,2078),(3090,2047),R),
 ((2150,2070),(830,1846),L),((2250,2054),(895,1860),L),((2350,2042),(960,1880),L),((2450,2012),(1095,1916),L),((2530,1985),(1245,1944),L),((2600,1958),(1350,1955),L),((2648,1935),(1390,1950),L),((2664,1910),(1385,1930),L),((2645,1885),(1345,1907),L),((2590,1875),(1255,1854),L),((2520,1885),(1150,1810),L),((2430,1900),(1015,1764),L),((2320,1918),(895,1733),L),((2230,1940),(845,1721),L)]
OUTER = [((2147,1912),(3195,1905),R),((2050,1885),(3130,1908),R),((1950,1857),(3075,1905),R),((1850,1822),(3020,1896),R),((1757,1792),(2972,1889),R),((1665,1784),(2835,1889),R),((1600,1795),(2740,1907),R),((1545,1832),(2620,1955),R),((1522,1920),(2480,2050),R),
 ((1540,2000),(2440,2120),R),((1590,2060),(2560,2150),R),((1690,2092),(2760,2126),R),((1800,2098),(2890,2107),R),((1900,2100),(2960,2103),R),((1980,2104),(3010,2101),R),((2060,2116),(3062,2090),R),
 ((2150,2110),(815,1862),L),((2250,2095),(895,1878),L),((2350,2080),(960,1893),L),((2450,2055),(1095,1933),L),((2530,2025),(1230,1975),L),((2600,1995),(1350,1998),L),((2665,1965),(1470,2000),L),((2706,1910),(1465,1950),L),((2690,1855),(1385,1880),L),((2600,1800),(1255,1768),L),((2520,1797),(1150,1715),L),((2430,1812),(1015,1675),L),((2320,1845),(895,1655),L),((2230,1880),(845,1650),L)]
# the groove's upper edge, right corner over the tip to the left corner; its lower edge is the band's
ABOVE = [((1520,2010),(2350,2095),R),((1497,1940),(2430,2020),R),((1497,1860),(2520,1955),R),((1520,1795),(2620,1900),R),((1590,1752),(2730,1860),R),((1665,1735),(2835,1838),R),((1757,1744),(2972,1842),R),((1850,1780),(3020,1848),R),((1950,1812),(3075,1857),R),((2050,1842),(3130,1862),R),((2135,1875),(3190,1862),R),
 ((2220,1828),(840,1598),L),((2300,1795),(885,1603),L),((2400,1765),(970,1620),L),((2500,1748),(1120,1662),L),((2590,1748),(1250,1730),L),((2670,1775),(1350,1795),L),((2725,1820),(1420,1860),L),((2742,1885),(1480,1915),L),((2725,1950),(1520,1955),L)]
def courses():
    i, a = met(INNER); o, b = met(OUTER); u, c = met(ABOVE); top, jaw = (meet(C, MARKS[n])[0][0] for n in ('beak tip~', 'jaw tip~'))      # how far forward both tips stand: their ends in the two side photos
    i[0, 0], o[0, 0], u[10, 0] = top-.05, top-.1, top-.22; i[15, 0], o[15, 0], i[16, 0], o[16, 0] = jaw+.25, jaw, jaw-.4, jaw-.55
    for p, k in ((i, (29, 28, 27)), (o, (29, 28, 27)), (u, (11, 12, 13))): p[list(k), 0] += .95, .45, .15
    for p, k in ((i, (1, 2)), (o, (1, 2)), (u, (9, 8))): p[list(k), 0] += .35, .2      # beside the tip on the left the sight lines run almost along the lip and leave its depth open: eased toward the right side's run (a guess)
    return i, o, u, (a, b, c)
HOLE = [(1675,1800),(2600,1800),(2600,1876),(2550,1895),(2480,1928),(2400,1955),(2300,1982),(2200,2003),(2110,2013),(2020,2008),(1920,1990),(1820,1968),(1750,1955),(1700,1945),(1688,1905),(1668,1870)]      # its lower edge is torn in the photo; built clean
FINE = .17       # mm, how deep the fine groove goes: a guess, no photo shows it
def lips_on(f, lo, h):
    """Groove and band laid on the closed skin."""
    i, o, u, _ = courses(); i, o, u = along(i, 600, True), along(o, 600, True), along(u, 400); f = carry(carry(carry(f, lo, h, o), lo, h, u), lo, h, u, .8); g = o[cKDTree(o).query(u)[1]]; g = nd.gaussian_filter1d(g, 4, axis=0, mode='nearest')
    P, N = sheet([o, i], 1., True); out = np.sign((N*unit(P-np.array([-3., -5., 0.]))).sum()); P, N = sheet([o, i], out, True, bulge=[.04]); f = lay(f, lo, h, P, N, .25)
    P, N = sheet([u, g], 1.); out = np.sign((N*unit(P-np.array([-3., -5., 0.]))).sum()); side = N[:, len(N[0])//2]*out; e = np.clip(np.minimum(np.arange(400), np.arange(400)[::-1])/45, 0, 1)[:, None]; tip = np.exp(-((u[:, 2:]+1.1)/.9)**2); low = u*.35+g*.65-side*FINE*(1-.35*tip); P, N = sheet([u, low, g], out); return lay(f, lo, h, P, N, .12, .6, hold=(e*e*(3-2*e))[:, 0])      # reach .6: the groove's wall leans, and at 1.2 its slab came out of the beak again .8 mm off as a thin line
def opening(X, cone, smin, smax):
    """What is taken away between the lips (negative inside), the slope from the lower lip and the corners inward, and the hole that goes through."""
    p, *_ = courses(); q = along(p, 600, True); px = C['F'].project(q)[0]; loop = cone(X, 'F', [tuple(a) for a in px[::4]]); k = np.arange(600)/600*len(p); low = px[(k > 7.6) & (k < 23.4)][::4]
    low = cone(X, 'F', [(low[0][0], 1780), (low[-1][0], 1780)]+[tuple(a) for a in low[::-1]]); from scipy.interpolate import RBFInterpolator
    r = RBFInterpolator(q[::12, 1:], q[::12, 0], kernel='thin_plate_spline', smoothing=.02); y, z = np.meshgrid(np.arange(-8, -2, .1), np.arange(-8, 8, .1), indexing='ij'); t = r(np.stack([y, z], -1).reshape(-1, 2)).reshape(y.shape); ring = nd.map_coordinates(t, [(X[..., 1]+8)/.1, (X[..., 2]+8)/.1], order=1, mode='nearest')
    hole = smax(cone(X, 'F', HOLE), loop, .08); run = np.clip(-low/np.maximum(-low+np.maximum(hole, 0), .05), 0, 1); floor = ring-.02-.24*np.clip(-low/.12, 0, 1)-run*(.35+.8*np.exp(-((X[..., 2]+.5)/2.5)**2))+.8*np.maximum(low, 0); return smin(smax(loop, floor-X[..., 0], .08), smax(hole, -4-X[..., 0], .2), .35), floor, hole, loop, p[[8, 23]]
if __name__ == '__main__':
    i, o, u, m = courses()
    for n, p, d in zip(('inner', 'outer', 'above'), (i, o, u), m): print(n, 'sight lines pass, mm: median', np.median(d).round(2), 'worst', d.max().round(2)); print(np.c_[p, d].round(2).tolist())
