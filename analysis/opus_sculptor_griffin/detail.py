"""Hand work, a layer of its own on the finished form, cut last and on the finest cells, so nothing evens it afterwards.   detail.py <work with clay.npz> [step]
Writes <work>/marks.npz (all of it in space, read by cast.py as well) and <work>/detail.npz (the clay with it, on finer cells).
First the planes are brought to an edge (arris.py), then the hammer (shallow flats, meeting in edges), then the graver and the chisel, stroke by stroke as read off a photo: from where, to where, how wide and deep (mm).
Kinds: 'bar' a hair or bead left standing, its back round, a cut with straight flanks on either side (no flank under two cells wide: one-cell flanks came out ragged); 'hair' a slanted cut, steep above and a long slope below, so a row of them leaves sharp crests lying over each other; 'edge' the same with its steep wall on the line itself and the slope to the right hand of travel; 'vee' a cut with straight flanks; 'wire' a round thread laid half into the skin, a sharp line on both its sides, 'hoop' a flat band with crisp edges closed round an eye ('band' in space); 'facet' a shallow ball drawn straight through a rim, its edges left sharp."""
import sys, numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from scipy.interpolate import CubicSpline
EVEN = .04      # mm: the coarser cells' steps show as ripples once the skin is worked on finer cells
PLACES = 49      # along each stroke
TILT = np.radians(12)      # of an eye's ring: how far its top leans outward
SEED = 324171; SPREAD = .72; FACE = .45, 1.4; BLOW = .012, .042; LIGHT = .06; HAMMER = 5.      # hammer: mm between blows, least and widest half length, least and deepest blow, a small blow is a light one: its depth over its lesser half width (small and deep reads as a nick, and is refused as one), its own round (mm)
RAISE = .25      # of a bar's depth stands over the old skin, the rest is cut beside it: raised by all of it a bar was nothing but two steep flanks and read as a dark slot
GROOVE = .16      # mm: the cut beside a bar, bar's flank to outer lip
mid = lambda q: [r for a, b in zip(q, q[1:]) for r in (a, tuple(tuple((np.array(a[i])+b[i])/2) for i in (0, 1)))]+[q[-1]]
UP_ROW = [((1550,828),(1572,858)), ((1598,840),(1625,878)), ((1650,840),(1680,890)), ((1705,848),(1738,892)), ((1755,860),(1785,903)), ((1800,880),(1832,922)), ((1855,900),(1888,940)), ((1905,915),(1934,953)), ((1950,938),(1980,972)), ((1990,958),(2020,996)), ((2030,985),(2060,1020)), ((2066,1015),(2094,1050)), ((2100,1055),(2124,1086))]
LOW_ROW = [((1530,872),(1585,866)), ((1590,890),(1640,882)), ((1645,908),(1700,894)), ((1695,924),(1752,908)), ((1748,942),(1806,924)), ((1800,960),(1858,944)), ((1852,980),(1910,962)), ((1905,1000),(1960,982)), ((1955,1024),(2008,1008)), ((2005,1050),(2052,1036)), ((2050,1080),(2092,1066)), ((2094,1112),(2130,1100))]
# view, list of (from, to), width, depth or height, how full at the start and at the end (1: blunt or runs out into an edge, 0: fades), kind
at = lambda x, y: (1700+x/1.1, 950+y/1.1)
MARKS = [
 ('R', [((1800,800),(1902,750)), ((1768,862),(1872,830)), ((1748,892),(1868,850)), ((1738,926),(1860,885)), ((1718,961),(1850,918)), ((1712,998),(1842,945)), ((1712,1037),(1806,990)), ((1790,994),(1836,972)), ((1716,1060),(1822,1012)), ((1732,1087),(1838,1030)), ((1740,1112),(1842,1070)), ((1656,1156),(1750,1118))], .33, .13, .35, .75, 'hair'),      # crest, right: the row of bristles along its ridge, each a slanted cut ending at the edge
 ('R', [((1700,823),(1790,806)), ((1632,872),(1752,846)), ((1640,902),(1752,880)), ((1592,930),(1720,908)), ((1590,967),(1712,938)), ((1630,1004),(1712,986)), ((1578,1032),(1706,1010)), ((1610,1057),(1706,1038)), ((1580,1087),(1706,1066)), ((1592,1114),(1714,1092))], .3, .1, .15, .3, 'hair'),      # the hair behind it, side by side
 ('R', [((1846,1003),(1956,1042)), ((1846,1032),(1942,1064)), ((1842,1062),(1925,1088))], .28, .08, .6, .1, 'hair'),
 ('R', [((1932,900),(2010,914)), ((2010,913),(2085,908)), ((1903,940),(1975,966)), ((1985,966),(2062,968)), ((2055,968),(2150,1010)), ((1945,856),(1990,822)), ((1985,820),(2050,830))], .24, .09, .3, .2, 'vee'),      # crest in front: flat planes, each ending in a cut step
 ('L', [((2250,850),(2335,838)), ((2330,838),(2436,801)), ((2362,869),(2456,841)), ((2292,896),(2356,885)), ((2356,898),(2470,875)), ((2356,931),(2480,914)), ((2376,961),(2474,947)), ((2382,996),(2460,984)), ((2392,1036),(2440,1029))], .33, .13, .3, .5, 'hair'),      # crest, left: a comb of fine ticks
 ('-R', [(at(*a), at(*b)) for a, b in [((300,283),(277,325)), ((362,264),(312,326)), ((444,242),(390,304)), ((502,227),(460,285)), ((552,221),(512,279)), ((617,209),(580,273)), ((684,195),(652,242)), ((750,177),(731,240)), ((804,162),(789,231)), ((858,151),(858,204)), ((922,137),(909,180))]], .3, .13, .2, .2, 'vee'),      # back of the right ear
 ('-F', [((1138,1012),(1143,1048)), ((1145,980),(1161,1028)), ((1163,956),(1179,1016)), ((1200,962),(1211,1003)), ((1240,936),(1231,988)), ((1273,918),(1260,976)), ((1319,899),(1311,948)), ((1351,881),(1338,940)), ((1420,860),(1384,892))], .38, .17, .8, .1, 'facet'),      # its rim
 ('F', [((1530,1050),(1576,1046)), ((1530,1080),(1580,1079)), ((1534,1105),(1580,1109))], .16, .07, .3, .3, 'vee'),      # beads on its inner corner
 ('-L', [((1548,890),(1590,944)), ((1692,948),(1748,1012)), ((1798,996),(1860,1064)), ((1902,1026),(1958,1104)), ((2008,1080),(2066,1172)), ((2102,1140),(2150,1222))], .78, .1, .9, .4, 'facet'),      # left ear's rim, broad facets
 ('L', [((1600,1080),(1690,1160)), ((1715,1180),(1795,1240)), ((1822,1262),(1912,1318)), ((1938,1330),(2040,1385))], .5, .06, .5, .5, 'facet'),      # its lower rim
 ('L', [((2160,1395),(2242,1348)), ((2200,1222),(2212,1292))], .32, .14, .2, .2, 'vee'),
 ('-L', mid(UP_ROW), .22, .1, .3, .3, 'vee'), ('-L', mid(LOW_ROW), .22, .1, .3, .3, 'vee'),      # back of the left ear: two rows leaning against each other
 ('F', [((1755,1286),(1794,1304),(1807,1343),(1801,1379),(1782,1403),(1755,1420),(1725,1427),(1703,1412),(1690,1390),(1689,1348),(1703,1314),(1728,1294),(1755,1286))], .285, .07, .5, -.06, 'hoop'),      # the eyes' rings: flat bands with a crisp edge, .28 to .29 mm in the metal. The gold's are .07 to .31 (front photo), too thin in places to cast and polish; the added width goes inward, the outside keeps the gold's size (-.06: mm the line read is drawn in sideways for that); stoutest at the bottom here, at the top in the other eye, as the gold's (that place along the line, 0 to 1, stands before the last 1)
 ('F', [((2410,1276),(2441,1288),(2461,1320),(2469,1360),(2462,1405),(2438,1434),(2408,1444),(2368,1428),(2347,1406),(2340,1368),(2343,1328),(2362,1294),(2384,1281),(2410,1276))], .285, .07, 0, -.06, 'hoop'),
 ('F', [((1546,1214),(1585,1162),(1630,1110),(1682,1070),(1741,1052),(1800,1056),(1852,1078),(1897,1130),(1936,1188))], .3, .1, .2, .2, 'edge'),      # the brows' inner edge, cut down to the lid
 ('F', [((1930,1286),(1917,1240),(1884,1175),(1852,1130),(1800,1097),(1741,1087),(1695,1100),(1650,1142),(1610,1190))], .22, .07, .2, .2, 'edge'),      # the lid's own ridge from outside
 ('F', [((2262,1106),(2330,1088),(2395,1087),(2460,1097),(2525,1142),(2573,1214),(2602,1292),(2606,1383),(2588,1458))], .3, .1, .2, .2, 'edge'),
 ('F', [((2566,1462),(2577,1395),(2574,1305),(2545,1240),(2498,1175),(2440,1126),(2375,1113))], .22, .07, .2, .2, 'edge'),
 ('L', [((1530,1604),(1572,1650),(1603,1712),(1636,1775),(1690,1838),(1745,1880),(1795,1925),(1833,1988),(1862,2068),(1888,2160),(1905,2222))], .34, .075, .1, .3, 'wire'),      # cheeks: thin raised creases between smooth lappets
 ('L', [((1806,1908),(1850,1955),(1900,1990),(1970,2024),(2022,2052))], .2, .06, .4, .1, 'wire'),
 ('L', [((1648,1722),(1676,1782),(1735,1846),(1800,1882),(1900,1903),(2000,1942),(2070,1982),(2136,2012))], .3, .11, .1, .1, 'edge'),
 ('R', [((2322,1812),(2240,1902),(2182,1964),(2126,2024),(2066,2062),(2006,2100),(1950,2124),(1870,2136),(1760,2134))], .18, .065, .3, .1, 'wire'),
 ('R', [((2300,1806),(2235,1866),(2170,1932),(2100,1994),(2030,2042),(1940,2082),(1840,2106),(1720,2102))], .28, .1, .1, .1, 'edge'),
 ('R', [((2120,2036),(2062,2108),(1995,2196),(1936,2272)), ((1896,2256),(1965,2170),(2030,2098),(2090,2044))], .22, .1, .3, .6, 'edge'),
 ('R', [((2386,1850),(2340,1892),(2290,1946),(2240,2020))], .2, .055, .3, .1, 'wire'),
 ('R', [((2040,740),(2130,790)), ((2140,790),(2185,870)), ((1700,745),(1800,755)), ((1838,690),(1880,715))], 1.5, .06, .8, .8, 'facet'),      # the crest's tufts: flat hammered planes that meet in edges
 ('L', [((1990,760),(2000,840)), ((2075,745),(2090,840)), ((2255,760),(2330,785))], 1.4, .05, .8, .8, 'facet'),
]
# The ears tooth by tooth, each with its own width and depth: in even rows they read as a machine's. They stand in place of the rows marked '-' above, which still draw their chance numbers, so no other stroke moves.
EARS = [(v, [(a, b)], w, d, s0, s1, kind) for v, kind, s0, s1, row in (
 ('L', 'vee', .45, .3, [((1652,836),(1684,890),.3,.1), ((1710,852),(1748,898),.34,.11), ((1792,884),(1830,930),.3,.1), ((1850,902),(1890,950),.26,.075), ((1906,914),(1956,976),.32,.11), ((1979,944),(2014,1004),.27,.085), ((2038,978),(2064,1030),.22,.09), ((2076,1016),(2101,1062),.2,.06)]),      # back of the left ear: few, long and wide, not two dozen ticks a row
 ('L', 'vee', .4, .4, [((1546,877),(1614,870),.32,.085), ((1588,896),(1656,888),.27,.06), ((1670,922),(1742,899),.26,.1), ((1720,937),(1792,911),.28,.11), ((1768,956),(1862,941),.34,.09), ((1834,967),(1892,954),.24,.07), ((1879,981),(1928,966),.26,.1), ((1924,996),(1996,987),.23,.065), ((1963,1017),(2018,1011),.3,.095), ((2008,1042),(2072,1034),.25,.08), ((2050,1068),(2096,1063),.27,.07), ((2100,1106),(2136,1095),.2,.08)]),
 ('L', 'facet', .9, .4, [((1534,893),(1572,940),.5,.07), ((1690,951),(1752,1020),.74,.1), ((1792,992),(1850,1058),.62,.075), ((1899,1027),(1962,1112),.84,.11), ((2004,1078),(2066,1178),.92,.12), ((2106,1138),(2150,1216),.66,.08)]),      # its rim
 ('R', 'vee', .6, .5, [((1944,1241),(1994,1201),.18,.06), ((1972,1243),(2038,1187),.22,.085), ((2054,1227),(2108,1168),.34,.12), ((2118,1210),(2161,1156),.33,.13), ((2161,1205),(2203,1150),.3,.11), ((2223,1202),(2262,1138),.31,.13), ((2292,1170),(2322,1125),.2,.08), ((2361,1170),(2385,1108),.28,.09), ((2419,1165),(2434,1096),.34,.11), ((2482,1146),(2482,1085),.35,.12), ((2532,1125),(2530,1079),.32,.09)]),      # back of the right ear: blunt ovals
 ('F', 'facet', .8, .1, [((1138,1012),(1143,1046),.3,.1), ((1147,982),(1161,1030),.36,.15), ((1163,957),(1180,1019),.36,.16), ((1201,960),(1210,999),.38,.13), ((1241,935),(1230,990),.42,.17), ((1275,915),(1260,977),.43,.16), ((1319,899),(1310,944),.32,.13), ((1350,878),(1337,941),.36,.17), ((1428,858),(1380,892),.44,.14)]),      # its rim
 ) for a, b, w, d in row]
def hoop(p, u, n, w, deep, stout, out):
    """A ring round an eye: a flat band with crisp edges, standing `deep` over the line read off the photo, its top leaning a little outward. Tried and left: a round wire (looked like a tyre at a width that can be cast), a broad slope outward (a quarter larger than the gold's), a roof with one crest (a tube again; sharper it is too thin to cast)."""
    A = lambda u: np.stack([np.ones_like(u)]+[f(2*np.pi*k*u) for k in (1, 2) for f in (np.cos, np.sin)], 1); c = p.copy(); keep = np.ones(len(p), bool)
    for _ in range(4): k = np.linalg.lstsq(A(u[keep]), p[keep], rcond=None)[0]; e = np.linalg.norm(p-A(u)@k, axis=1); keep = e < max(.05, 2*np.median(e))
    n = n.mean(0); n /= np.linalg.norm(n); v = np.linspace(0, 1, PLACES); half = w/2*(1+.05*np.maximum(np.cos(2*np.pi*(v-stout)), 0)); c = A(v)@k; o = c-c[:-1].mean(0); o -= (o@n)[:, None]*n; o /= np.linalg.norm(o, axis=1, keepdims=True); m = np.cos(TILT)*n+np.sin(TILT)*o; s = c+o*(out*(1-o[:, 1:2]**2))+n*(deep-.89*half*(np.cos(TILT)+np.sin(TILT)))[:, None]; q = np.c_[s, m, half, np.full(PLACES, deep)]; q[-1] = q[0]; return 'band', q
def strokes(F):
    """The marks in space, 25 places each: (place on the skin, way out, half width, depth or height); for a facet the ball's middle and radius."""
    from places import C
    from see import cast
    rng = np.random.default_rng(SEED); out = []; missed = []
    def hit(v, q):
        X = cast(F, C[v], (q[0]-1, q[1]-1, q[0]+1, q[1]+1), 1)[1].reshape(-1, 3); X = X[np.isfinite(X[:, 0])]; return X.mean(0) if len(X) else np.full(3, np.nan)
    for i, (v, lines, w, deep, s0, s1, kind) in enumerate(MARKS+EARS):
        if i == len(MARKS): rng = np.random.default_rng(SEED+2)
        old = v[0] == '-'; v = v[-1]
        for l in lines:
            shut = l[0] == l[-1]; l = np.array(l, float); l[:len(l)-shut] += rng.normal(0, 1. if len(l) == 2 else .5, (len(l)-shut, 2)); l[-1] = l[0] if shut else l[-1]; a, b = l[0], l[-1]
            if len(l) == 2: u = np.linspace(0, 1, 25); d = b-a; q = a+d*u[:, None]+np.array([-d[1], d[0]])*(rng.normal(0, .02)*np.sin(np.pi*u))[:, None]
            else: u = np.linspace(0, 1, PLACES); t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]; q = CubicSpline(t/t[-1], l, bc_type='periodic' if shut else 'natural')(u)
            p = np.array([hit(v, x) for x in q]); ok = np.isfinite(p[:, 0]); j = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1)]
            if ok.sum() < .8*len(u) or np.nanmax(j) > .5: missed.append((v, a.round().tolist(), int(ok.sum()), round(float(np.nanmax(j)), 2)))
            if ok.sum() < 12: continue
            if kind == 'hoop': out.append(hoop(p[ok], u[ok], np.stack([F(p[ok]+.12*np.eye(3)[i])-F(p[ok]-.12*np.eye(3)[i]) for i in range(3)], 1), w, deep, s0, s1)); continue
            cutoff = np.flatnonzero(~ok | (j > .5)); k = slice(0, cutoff[0]) if len(cutoff) and cutoff[0] >= 12 else ok; p, t = p[k], u[k]; t = (t-t[0])/(t[-1]-t[0])      # a line of sight that jumps to another form ends the stroke there
            p = nd.gaussian_filter1d(p, 1.5, axis=0, mode='nearest'); e = .12; n = np.stack([F(p+e*np.eye(3)[i])-F(p-e*np.eye(3)[i]) for i in range(3)], 1); n = nd.gaussian_filter1d(n, 3, axis=0, mode='nearest'); n /= np.linalg.norm(n, axis=1, keepdims=True)
            full = np.minimum(np.clip(s0+(1-s0)*t/.3, 0, 1), np.clip(s1+(1-s1)*(1-t)/.3, 0, 1)); half = w/2*rng.uniform(.9, 1.12)*(.55+.45*full); s = p-F(p)[:, None]*n; d = deep*rng.uniform(.85, 1.15)*full
            if old: continue
            if kind == 'facet': u = n.mean(0); u /= np.linalg.norm(u); r = ((w/2)**2+deep**2)/2/deep; n = np.tile(u, (len(s), 1)); s = nd.gaussian_filter1d(s, 5, axis=0, mode='nearest')+u*(r-d)[:, None]; half = np.full(len(s), r)
            if kind == 'wire': s = s+n*(d-half)[:, None]
            out.append((kind, np.c_[s, n, half, d]))
    print(len(out), 'strokes; look at', missed, flush=True); return out
def locks_ways(F):
    """The ruff's locks, places along each on the skin: the planes' step leaves them alone."""
    import forms; from places import views; from see import cast; out = []
    for v, K in forms.LOCKS.items():
        for l in K:
            q = np.array(l.px, float); u = np.linspace(0, len(q)-1, 24); q = np.stack([np.interp(u, np.arange(len(q)), q[:, i]) for i in (0, 1)], 1)
            for x in q: X = cast(F, views(v), (x[0]-1, x[1]-1, x[0]+1, x[1]+1), 1)[1].reshape(-1, 3); out.append(X[0])
    out = np.array(out); return out[np.isfinite(out[:, 0])]
def blows(F):
    """Places of the hammer's blows on the outer skin and the way out there, spread by chance."""
    from skimage.measure import marching_cubes
    v = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.)[0]; v = (v-1)*F.step+F.lo; v = v[np.random.default_rng(SEED).permutation(len(v))[:150000]]; keepers = []; left = np.ones(len(v), bool); tree = cKDTree(v)
    for i in range(len(v)):
        if left[i]: keepers.append(i); left[tree.query_ball_point(v[i], SPREAD)] = False
    p = v[keepers]; n = np.stack([F(p+.15*np.eye(3)[i])-F(p-.15*np.eye(3)[i]) for i in range(3)], 1); return np.c_[p, n/np.linalg.norm(n, axis=1, keepdims=True)]
def pressed(lo, step, top, kind, w, scale, up_to=.24, down_to=.25):
    """One stroke on a grid: its box, mm taken there, and for a bar how much of it stands there (0 to 1) times its height; for a facet the ball's own field."""
    if kind == 'band': w = CubicSpline(np.linspace(0, 1, len(w)), w, bc_type='periodic')(np.linspace(0, 1, 6*len(w)))      # or its chords show as ripples
    p, n, half, deep = w[:, :3]*scale, w[:, 3:6], w[:, 6]*scale, w[:, 7]*scale; m = half.max()+.35+max(down_to-.25, 0); ball = p
    if kind == 'facet': reach = np.sqrt(2*half.max()*deep.max())+.12; m = reach+step; p = p-n*(half-deep)[:, None]      # a wide ball reaches far past its own place (it once took both ears away): it works only this near the stroke
    l = np.maximum(np.floor((p.min(0)-m-lo)/step).astype(int), 0); h = np.minimum(np.ceil((p.max(0)+m-lo)/step).astype(int), top); s = tuple(slice(a, b) for a, b in zip(l, h)); size = [b.stop-b.start for b in s]
    Y = np.stack(np.meshgrid(*[lo[i]+np.arange(l[i], h[i])*step for i in range(3)], indexing='ij'), -1).reshape(-1, 3); cut = np.zeros(len(Y))+dict(facet=-9., wire=9., band=9.).get(kind, 0.); lift = np.zeros(len(Y))
    for i in range(len(p)-1):
        a = p[i+1]-p[i]; t = np.clip((Y-p[i])@a/(a@a+1e-12), 0, 1); z = Y-p[i]-a*t[:, None]
        if kind == 'facet': a = ball[i+1]-ball[i]; t = np.clip((Y-ball[i])@a/(a@a+1e-12), 0, 1); cut = np.maximum(cut, np.minimum(half[i]-np.linalg.norm(Y-ball[i]-a*t[:, None], axis=1), reach-np.linalg.norm(z, axis=1))); continue
        if kind == 'wire': cut = np.minimum(cut, np.linalg.norm(z, axis=1)-(half[i]+(half[i+1]-half[i])*t)); continue
        if kind == 'band': up = (z*(n[i]+(n[i+1]-n[i])*t[:, None])).sum(1); x2 = np.maximum((z*z).sum(1)-up*up, 0); cut = np.minimum(cut, (up**6+x2**3)**(1/6)-(half[i]+(half[i+1]-half[i])*t)); continue      # a square wire with its corners hardly broken
        up = z@n[i]; x = np.sqrt(np.maximum((z*z).sum(1)-up*up, 0)); b = half[i]+(half[i+1]-half[i])*t; g = deep[i]+(deep[i+1]-deep[i])*t; here = np.clip((up_to-up)/.1, 0, 1)*np.clip((down_to+up)/.1, 0, 1)      # never as deep as the far side of a thin wall, and gone again just over the skin (reaching .4 mm up, the pictures took a bar for a pit)
        if kind == 'vee': cut = np.maximum(cut, g*np.maximum(1-x/b, 0)*here)
        elif kind in ('hair', 'edge'): y = z@np.cross(n[i], a/(np.linalg.norm(a)+1e-12)); end = np.linalg.norm(z-np.outer(up, n[i])-np.outer(y, np.cross(n[i], a/(np.linalg.norm(a)+1e-12))), axis=1); q = (b*(kind == 'hair')-y)/(2*b); cut = np.maximum(cut, g*np.clip(np.minimum(q/.27, (1-q)/.73), 0, 1)*np.clip(1-end/.08, 0, 1)*here)      # drawn from left to right the steep wall is above, in either side view
        else: lift = np.maximum(lift, RAISE*g*np.maximum(1-(x/b)**4, 0)*here); cut = np.maximum(cut, 1.3*g*np.clip(1-np.abs(x-b-GROOVE/2)/(GROOVE/2), 0, 1)*here*((i > 0) | (t > 0))*((i < len(p)-2) | (t < 1)))      # beside it, not round its ends: a groove all round reads as a stamp
    return s, cut.reshape(size).astype(np.float32), lift.reshape(size).astype(np.float32)
def under(F, deep, ways):
    """The hollow gives way under each cut by as much as the cut takes, so the wall stays as thick there as beside it. deep: mm below the outer skin; the outer .35 mm stays as it is."""
    for kind, w in ways:
        if kind not in ('facet', 'wire', 'band'): s, cut, _ = pressed(F.lo, F.step, F.f.shape, kind, w, 1., down_to=1.5); F.f[s] -= cut*np.clip((deep[s]-.35)/.1, 0, 1)
def moved(tree, much, Y, reach=(.2, .35)):
    """The planes' move at places Y, from the six skin places round them; none farther than `reach` mm from the clay's own skin. The metal has walls inside that the clay never had: the outside's edges came through on them, with ledges .1 mm high beside the neck bar (161 saw teeth, 15 without them)."""
    d, j = tree.query(Y, k=6, workers=-1); w = 1/(d*d+1e-4); return (much[j]*w).sum(1)/w.sum(1)*np.clip((reach[1]-d[:, 0])/(reach[1]-reach[0]), 0, 1)
def work(f, lo, step, z, scale=1.):
    """All hand work laid into a field (changed in place); lo and step in the field's own mm, scale: that size over the clay's. z: marks.npz."""
    ways, hits = list(zip(z['kinds'], z['ways'])), z['hits']; top = f.shape; plain = f.copy() if f.size < 2e8 else None; rng = np.random.default_rng(SEED); N = len(hits); q = rng.normal(size=(N, 3)); q -= (q*hits[:, 3:]).sum(1, keepdims=True)*hits[:, 3:]; q /= np.linalg.norm(q, axis=1, keepdims=True)
    long, deep = rng.uniform(*FACE, N), rng.uniform(*BLOW, N); slim = rng.uniform(.3, .85, N); deep = np.minimum(deep, LIGHT*long*slim); lean = rng.normal(0, .05, (N, 2)); r = np.cross(hits[:, 3:], q); edge = cKDTree(z['places'][:, :3]*scale); tree = cKDTree(hits[:, :3]*scale)
    for i in range(0, top[0], 24):
        g = f[i:i+24]; k = np.argwhere(np.abs(g) < .3)
        if not len(k): continue
        Y = lo+(k+[i, 0, 0])*step; v = g[tuple(k.T)]; near = np.clip((.3-np.abs(v))/.12, 0, 1); v -= (moved(edge, z['places'][:, 3]*scale, Y)*near).astype(np.float32)
        d, j = tree.query(Y, k=22, workers=-1); y = (Y[:, None]-hits[j, :3]*scale)/scale; up = np.einsum('abc,abc->ab', y, hits[j, 3:]); a = np.einsum('abc,abc->ab', y, q[j]); b = np.einsum('abc,abc->ab', y, r[j]); low = deep[j]*(1-(a/long[j])**2-(b/long[j]/slim[j])**2)+np.clip(lean[j, 0]*a+lean[j, 1]*b, -.02, .02); low = (np.minimum(low, deep[j])*np.clip((.32-np.abs(up))/.16, 0, 1)).max(1); v += (np.maximum(low, 0)*near).astype(np.float32); g[tuple(k.T)] = v      # the deepest blow stands: two flats meet in an edge
    cut, lift = np.zeros(top, np.float32), np.zeros(top, np.float32)
    late = []
    for kind, w in ways:
        s, c, u = pressed(lo, step, top, kind, w, scale)
        if kind in ('wire', 'band'): late.append((s, c))      # after the cuts: it lies on them
        elif kind == 'facet': f[s] = np.minimum(np.maximum(f[s], c), f[s]+1.2*w[:, 7].max()*scale)      # never deeper than it was meant, wherever the ball meets other metal
        else: cut[s] = np.maximum(cut[s], c); lift[s] = np.maximum(lift[s], u)
    f += cut*np.clip(1-lift/.008, 0, 1)-lift
    for s, c in late: f[s] = np.minimum(f[s], c)      # a bar stands over its neighbour's groove
    if plain is not None: b = np.abs(plain) < step/2; print('hand work at the skin, mm: from %.3f to %.3f; middle half %.3f to %.3f' % ((f-plain)[b].min(), (f-plain)[b].max(), *np.percentile((f-plain)[b], [25, 75])), flush=True)
    return f
def torn(f, lo, step, rim, scale, end=(.0, .13), bevel=(.08, .34), tears=((2.1, -4.7, .42, .26), (-3.5, -3.3, .22, .3), (6., 4.65, .15, .15))):
    """The neck's end worked by hand (f in place, final mm): the hollow leaves a machined band there, as wide as the casting floor; the photo has a thin torn wire. The wall stays; its end is laid in short uneven planes, a bevel on either corner, narrower and wider by chance. rim: its outer edge, a closed line, clay mm. tears: (y, z, depth, half width), final mm, small notches. The band's own place and thickness are measured in f."""
    q = rim*scale; q = np.r_[q, q[:1]]; t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; m = int(t[-1]/.1); u = np.arange(m)*t[-1]/m; c = np.stack([nd.gaussian_filter1d(np.interp(u, t, q[:, i]), 3, mode='wrap') for i in range(3)], 1)
    a = np.roll(c, -3, 0)-np.roll(c, 3, 0); a /= np.linalg.norm(a, axis=1, keepdims=True); e = np.array([[-1., 0, 0]])-(-a[:, :1])*a; e /= np.linalg.norm(e, axis=1, keepdims=True); n = np.cross(a, e); n *= np.sign(((c-c.mean(0))*n).sum(1, keepdims=True))
    at = lambda p: nd.map_coordinates(f, ((p-lo)/step).reshape(-1, 3).T, order=1, mode='nearest').reshape(p.shape[:-1])
    r = np.arange(.8, -1.8, -.02); v = at(c[:, None]-.45*e[:, None]+r[None, :, None]*n[:, None]) < 0; out = r[v.argmax(1)]; wall = np.array([(~w[k:]).argmax()*.02 if (~w[k:]).any() else 2. for w, k in zip(v, v.argmax(1))]); med = lambda x: nd.median_filter(x, 9, mode='wrap'); out, wall = med(out), med(wall); usual = np.median(wall); bar = wall > usual+.2; wall = np.where(bar, usual, wall); wall = nd.gaussian_filter1d(wall, 3, mode='wrap'); bar = nd.gaussian_filter1d(nd.maximum_filter1d(bar.astype(float), 7, mode='wrap'), 3, mode='wrap')      # where the bar runs into the wall the inner bevel fades and the end's cut runs out up the bar
    x = np.arange(.8, -.8, -.02); v = at(c[:, None]+((out-wall/2)[:, None]*n)[:, None]+x[None, :, None]*e[:, None]) < 0; top = med(x[v.argmax(1)])
    rng = np.random.default_rng(SEED+1)
    def by_chance(lo_, hi):      # short straight pieces of uneven length
        k = np.cumsum(rng.uniform(.3, 1.1, 400)); k = k[k < t[-1]-.3]; y = rng.uniform(lo_, hi, len(k)); return nd.gaussian_filter1d(np.interp(u, k, y, period=t[-1]), 1.6, mode='wrap')
    w0, w1, w2 = by_chance(*end), by_chance(*bevel), by_chance(*bevel); tree = cKDTree(c); done = 0
    for i in range(0, f.shape[0], 24):
        if lo[0]+i*step > c[:, 0].max()+1: break
        g = f[i:i+24]; k = np.argwhere(np.abs(g) < .35); Y = lo+(k+[i, 0, 0])*step; d, j = tree.query(Y, distance_upper_bound=1.2, workers=-1); on = np.isfinite(d); k, Y, j = k[on], Y[on], j[on]
        if not len(k): continue
        z = Y-c[j]; R = (z*n[j]).sum(1)-out[j]; A = (z*e[j]).sum(1)-top[j]; H = .5**.5; tear = np.full(len(k), -9.)
        for y0, z0, depth, half in tears: p = np.argmin((c[:, 1]-y0)**2+(c[:, 2]-z0)**2); side = np.abs(((Y-c[p])*a[p]).sum(1)); tear = np.maximum(tear, np.where(np.linalg.norm(Y-c[p], axis=1) < 1., (A+depth*(1-side/half))*half/np.hypot(half, depth), -9.))
        cut = np.maximum.reduce([A+w0[j], (R+A+w0[j])*H+w1[j]*H, (A+w0[j]-R-wall[j])*H+w2[j]*H-2*bar[j], tear]); cut = np.where(bar[j] > .01, np.minimum(cut, (R+wall[j]+.05)*.7+.6*(1-bar[j])), cut); cut = np.where((R < .12) & (R > -wall[j]-.25), cut, -9.); old = g[tuple(k.T)]; new = np.maximum(old, cut).astype(np.float32); done += int(((new >= 0) & (old < 0)).sum()); g[tuple(k.T)] = new
    print('neck end: wall %.2f mm (%.2f to %.2f) .45 mm in from the end, %.2f mm3 taken' % (usual, *np.percentile(wall, [2, 98]), done*step**3), flush=True)
def neck_line():
    from places import lines
    L = lines(['rim L', 'rim R']); return np.r_[L['rim L'][1], L['rim R'][1][::-1]]
def finer(F, step):
    m = np.ceil((np.array(F.f.shape)-1)*F.step/step).astype(int)+1; k = np.arange(m.max())*step/F.step; c = nd.spline_filter(np.clip(F.f, -.8, .8), 3, output=np.float32, mode='nearest'); out = np.empty(m, np.float32)
    for q in range(m[0]): out[q] = nd.map_coordinates(c, np.stack(np.broadcast_arrays(k[q], k[:m[1], None], k[None, :m[2]])), order=3, prefilter=False, mode='nearest')
    return nd.gaussian_filter(out, EVEN/step)
if __name__ == '__main__':
    from core import Field
    from sculpt import load, keep
    D = sys.argv[1]; step = float(sys.argv[2]) if len(sys.argv) > 2 else .044; F = load(f'{D}/clay.npz'); print('clay', F.f.shape, F.step)
    import arris
    old = dict(np.load(f'{D}/marks.npz')) if 'again' in sys.argv else {}      # 'again': only the strokes anew (the planes take 3 min)
    ways, hits = strokes(F), old['hits'] if old else blows(F); np.savez(f'{D}/marks.npz', kinds=[k for k, _ in ways], ways=np.stack([np.stack([np.interp(np.linspace(0, len(w)-1, PLACES), np.arange(len(w)), c) for c in w.T], 1) for _, w in ways]), hits=hits, rim=neck_line(), places=old['places'] if old else arris.moves(F), hoops=[i for i, (_, w) in enumerate(ways) if np.linalg.norm(w[0, :3]-w[-1, :3]) < .01]); print(len(hits), 'blows')
    keep(f'{D}/detail.npz', Field(work(finer(F, step), np.array(F.lo), step, dict(np.load(f'{D}/marks.npz')), 1.), step, F.lo))
