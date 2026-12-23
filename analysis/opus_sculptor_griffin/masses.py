"""Full masses that meet at decided edges: each is a closed outline traced in a side photo, with a full round back and a cut edge.  Where two touch they make a crease of themselves.  Laid last, after every evening pass, so nothing rounds them."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import spsolve
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from matplotlib.path import Path
from core import Field
from places import C
from planes import along
# name: (upper edge, lower edge) both from the neck forward, how high its back stands, over how many mm it rises from its edge, how high the edge itself is cut (mm, by eye)
MASS = dict(R={
 'brow tail': ([(1605,1628),(1750,1605),(1900,1585),(2050,1545),(2200,1500),(2320,1490),(2420,1430)], [(1610,1640),(1800,1650),(1950,1640),(2100,1602),(2300,1585),(2400,1530)], .5, .4, .1),
 'eye strand': ([(1930,1662),(2050,1622),(2200,1603),(2330,1583),(2420,1520)], [(1965,1712),(2100,1698),(2250,1676),(2350,1668),(2430,1672)], .5, .4, .1),
 'lock 1': ([(1600,1655),(1750,1652),(1900,1652),(1965,1680)], [(1590,1698),(1750,1700),(1880,1702),(1972,1712)], .42, .25, .1),
 'lock 2': ([(1570,1712),(1700,1706),(1860,1706),(1970,1714)], [(1470,1795),(1600,1790),(1750,1782),(1880,1765),(1985,1722)], .6, .4, .15),
 'lock 3': ([(1470,1800),(1650,1794),(1850,1774),(1985,1728)], [(1440,1868),(1560,1868),(1700,1834),(1850,1792),(1960,1748)], .42, .35, .1),
 'lock 4': ([(1440,1880),(1580,1868),(1700,1838),(1840,1798)], [(1395,1936),(1500,1936),(1610,1908),(1720,1862),(1815,1818)], .6, .35, .15),
 'lock 5': ([(1392,1942),(1510,1940),(1620,1908),(1740,1856)], [(1388,2008),(1500,1996),(1600,1955),(1690,1900),(1760,1856)], .42, .35, .1),
 'lock 6': ([(1385,2014),(1500,2000),(1600,1960),(1700,1896)], [(1400,2068),(1500,2052),(1590,2006),(1670,1944),(1720,1896)], .6, .35, .15),
 'lock 7': ([(1400,2074),(1510,2054),(1600,2006),(1680,1942)], [(1402,2106),(1500,2096),(1580,2046),(1660,1970)], .4, .25, .1),
 'lock 8': ([(1402,2110),(1500,2100),(1590,2046),(1640,1998)], [(1412,2140),(1490,2130),(1560,2092),(1610,2040)], .6, .25, .15),
 'lock 9': ([(1412,2144),(1490,2134),(1552,2100)], [(1465,2198),(1520,2164),(1562,2120)], .65, .3, .15),
 'lock 10': ([(1465,2202),(1530,2164),(1572,2130)], [(1540,2255),(1585,2215),(1600,2160)], .65, .35, .15),
 'cheek': ([(1690,1950),(1760,1862),(1860,1800),(1990,1738),(2120,1708),(2300,1694),(2440,1700),(2560,1740)], [(1665,2030),(1680,2090),(1800,2100),(1900,2092),(2000,2056),(2100,1996),(2180,1932),(2250,1882),(2350,1800),(2560,1760)], 1., 2.4, .12),
 'rear bag': ([(1650,2112),(1800,2106),(1905,2098),(2005,2062),(2108,2000),(2190,1935),(2290,1848)], [(1655,2150),(1720,2240),(1800,2330),(1880,2310),(1935,2220),(2010,2140),(2075,2055),(2130,1995),(2210,1930),(2300,1852)], .5, .8, .12),
 'front bag': ([(1925,2330),(1985,2225),(2060,2125),(2120,2040),(2200,1960),(2290,1872),(2370,1815)], [(2120,2330),(2190,2190),(2222,2100),(2265,2010),(2330,1935),(2400,1850)], .75, .7, .12)},
 L={
 'lock 1': ([(2170,1560),(2240,1510),(2330,1530),(2400,1590),(2442,1650)], [(2190,1620),(2290,1622),(2380,1640),(2447,1668)], .65, .5, .15),
 'lock 2': ([(2180,1632),(2290,1630),(2390,1648),(2448,1675)], [(2185,1700),(2300,1700),(2400,1715),(2468,1750)], .45, .4, .1),
 'lock 3': ([(2195,1712),(2300,1707),(2400,1722),(2472,1757)], [(2205,1760),(2320,1773),(2410,1785),(2492,1795)], .65, .4, .15),
 'lock 4': ([(2215,1766),(2320,1778),(2420,1792),(2498,1801)], [(2240,1818),(2330,1840),(2420,1860),(2507,1868)], .45, .4, .1),
 'lock 5': ([(2245,1824),(2340,1848),(2430,1868),(2510,1875)], [(2262,1880),(2340,1905),(2430,1920),(2527,1945)], .65, .4, .15),
 'lock 6': ([(2268,1888),(2350,1912),(2440,1930),(2524,1953)], [(2290,1945),(2370,1980),(2450,2008),(2524,2052)], .45, .4, .1),
 'lock 7': ([(2290,1952),(2370,1988),(2450,2023),(2522,2060)], [(2300,2035),(2370,2065),(2450,2095),(2522,2135)], .7, .5, .15),
 'lock 8': ([(2305,2045),(2380,2075),(2460,2106),(2517,2145)], [(2312,2072),(2390,2128),(2460,2175),(2507,2208)], .4, .3, .1),
 'lock 9': ([(2310,2080),(2380,2132),(2450,2182),(2500,2216)], [(2310,2140),(2350,2185),(2420,2240),(2492,2280)], .7, .4, .15),
 'lock 10': ([(2305,2160),(2350,2200),(2400,2242),(2440,2284)], [(2300,2230),(2330,2290),(2390,2360),(2445,2340)], .6, .4, .12),
 'lock 11': ([(2275,2250),(2300,2290),(2322,2350)], [(2255,2300),(2275,2380),(2315,2400)], .5, .3, .12),
 'cheek': ([(1560,1640),(1640,1625),(1760,1615),(1900,1615),(2020,1650),(2110,1740),(2185,1860),(2225,1980)], [(1640,1745),(1685,1803),(1740,1850),(1805,1884),(1900,1908),(2000,1950),(2100,2000),(2200,2035)], 1., 2.2, .12),
 'rear bag': ([(1812,1900),(1900,1922),(2000,1965),(2100,2014),(2190,2050),(2245,2100)], [(1830,1960),(1862,2060),(1892,2160),(1930,2300),(2050,2360),(2200,2340),(2250,2230)], .75, 1.4, .12),
 'front bag': ([(1600,1700),(1650,1790),(1720,1875),(1790,1955),(1833,2050),(1868,2150),(1905,2300)], [(1500,1720),(1540,1850),(1590,2000),(1650,2120),(1720,2230),(1820,2320)], .7, 1.2, .05)})
ZONE = dict(R=[(1330,1610),(1600,1590),(1750,1580),(1950,1550),(2150,1490),(2330,1440),(2450,1400),(2520,1480),(2470,1600),(2450,1700),(2520,1760),(2430,1850),(2330,1970),(2250,2110),(2215,2200),(2200,2400),(1450,2400),(1330,2100)],
 L=[(1500,1600),(1640,1560),(1900,1540),(2080,1590),(2150,1500),(2260,1440),(2430,1520),(2520,1680),(2580,1850),(2620,2080),(2570,2250),(2490,2430),(1750,2430),(1560,2200),(1480,1900)])      # side photo: where the old skin is evened out and the masses are laid
OPEN = dict(R=(2360, 2490), L=(1660, 1520))      # px: toward the beak the masses run out into it without an edge
LOW = .15      # mm: how far the edges of the masses, and the ground between two of them, lie under the evened skin; beside a single mass the ground stays
CLEFT = dict(R=[([(2112,2040),(2010,2140),(1930,2235),(1850,2340)], [(2118,2050),(2070,2125),(2000,2230),(1960,2340)], .5)], L=[([(1812,1925),(1845,2030),(1875,2140),(1900,2300)], [(1816,1920),(1860,2030),(1893,2140),(1935,2300)], .25)])      # cut between two bags, mm deep: through the lower outline
def taut(inside):
    """0 at the edge, 1 at the top: a skin stretched over the outline and blown up, full everywhere, with no keel along its middle."""
    at = -np.ones(inside.shape, int); at[inside] = np.arange(inside.sum()); n = inside.sum(); i, j = np.nonzero(inside); A = [sp.coo_matrix((np.full(n, 4.), (np.arange(n), np.arange(n))), (n, n))]
    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)): m = at[i+a, j+b]; ok = m >= 0; A.append(sp.coo_matrix((-np.ones(ok.sum()), (np.arange(n)[ok], m[ok])), (n, n)))
    out = np.zeros(inside.shape); h = spsolve(sum(A).tocsc(), np.ones(n)); out[inside] = h/h.max(); return out
def picture(v, k=3):
    """The masses as one height map over the photo, one cell per k px."""
    x0, y0, x1, y1 = 1200, 1300, 2700, 2450; X, Y = np.meshgrid(np.arange(x0, x1, k), np.arange(y0, y1, k)); p = np.stack([X, Y], -1).reshape(-1, 2).astype(float); mm = C[v].px_mm; H = np.zeros(len(p))
    out = []
    for n, (up, low, high, rise, cut) in MASS[v].items():
        if n.startswith('lock'): cut = high-(.38 if high > .5 else .28)      # the valley lies .3 to .4 under the back
        up, low = along(np.array(up, float), 300), along(np.array(low, float), 300)[::-1]; loop = np.r_[up, low]; line = lambda a, b: np.linspace(a, b, 40); u = cKDTree(up).query(p)[0]/mm; l = cKDTree(np.r_[line(up[-1], low[0]), low, line(low[-1], up[0])]).query(p)[0]/mm; inside = Path(loop).contains_points(p); out.append(np.where(inside, 0, np.minimum(u, l)))
        back = lambda d, r: (1-(1-np.clip(d/r, 0, 1))**2)**.5; H = np.maximum(H, np.where(inside, cut+(high-cut)*np.minimum(back(u, rise), back(l, .5*rise)) if n.startswith('lock') else cut+(high-cut)*taut(inside.reshape(X.shape)).ravel()**.6, 0))      # a lock: broad face above, sharp edge below
    lock = np.min([o for o, n in zip(out, MASS[v]) if n.startswith('lock')], 0); shut = nd.grey_closing(H.reshape(X.shape), int(.3*mm/k)).ravel()      # the hair's breadth left between two traced locks is no trench: its floor is their edges
    out = np.sort(out, 0)[:2]; solid = (out[0] <= 0).reshape(X.shape); m = int(.35*mm/k); solid = nd.gaussian_filter(nd.binary_erosion(nd.distance_transform_edt(~np.pad(solid, 2*m)) < m, iterations=m, border_value=1)[2*m:-2*m, 2*m:-2*m].astype(float), 1).ravel(); ground = -LOW*np.clip(1-(out[1]-.2)/.3, 0, 1)*solid; D = np.where(out[0] > 0, np.where((lock < .15) & (shut > 0), shut-LOW-.1, ground), H-LOW)      # only between masses, not off their ends
    for a, b, deep in CLEFT[v]:
        a, b = along(np.array(a, float), 200), along(np.array(b, float), 200); loop = np.r_[a, b[::-1]]; d = cKDTree(np.r_[a, b]).query(p)[0]/mm; D = np.where(Path(loop).contains_points(p), D-deep*np.clip(.3+d/.2, 0, 1), D)
    loop = np.array(ZONE[v], float); d = cKDTree(np.concatenate([np.linspace(a, b, 60) for a, b in zip(loop, np.roll(loop, -1, 0))])).query(p)[0]/mm; w = np.clip(d/.5, 0, 1)*Path(loop).contains_points(p); w = w*w*(3-2*w)
    a, b = OPEN[v]; run = np.clip((p[:, 0]-b)/(a-b), 0, 1); run = run*run*(3-2*run)
    return (x0, y0, k), nd.gaussian_filter((D*run).reshape(X.shape), .06*mm/k), (w*run).reshape(X.shape)      # .06 mm: a cut narrower than the clay's cells would break up into beads
def masses_on(f, lo, h, v):
    side = 1 if v == 'R' else -1; at, H, W = picture(v); a = ((np.array([-15., -11., 0 if side > 0 else -12.])-lo)/h).astype(int).clip(0); b = np.minimum(((np.array([3., 5., 12. if side > 0 else 0])-lo)/h).astype(int), f.shape); s = tuple(slice(i, j) for i, j in zip(a, b))
    X = lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*h; calm = nd.gaussian_filter(f[s], .5/h); near = np.abs(calm) < 2.5; x = X[near]; q = np.asarray(C[v].project(x)[0]); q = [(q[:, 1]-at[1])/at[2], (q[:, 0]-at[0])/at[2]]
    e, w = (nd.map_coordinates(m, q, order=1, mode='nearest') for m in (H, W)); n = np.stack(np.gradient(nd.gaussian_filter(f[s], .4/h)), -1)[near]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); to = C[v].eye-x; to /= np.linalg.norm(to, axis=1, keepdims=True)
    face = np.clip(((n*to).sum(1)+.02)/.27, 0, 1); w = w*face*np.clip((2.5-np.abs(calm[near]))/.8, 0, 1); g = f[s].copy(); g[near] = g[near]*(1-w)+(calm[near]-e)*w; f = f.copy(); f[s] = g; return f

# the shield on the beak: its ledge, tip to socket, and the grooves on it, side photos
LEDGE = dict(R=[(3134,1676),(3100,1661),(2960,1650),(2870,1626),(2800,1602),(2735,1596)], L=[(822,1390),(880,1370),(910,1356),(1000,1357),(1080,1361),(1200,1364),(1300,1358)])
GROOVES = dict(R=[[(2790,1470),(2830,1550),(2880,1610)], [(2835,1475),(2890,1550),(2965,1635)], [(2905,1475),(2970,1550),(3035,1635)], [(2960,1475),(3030,1550),(3085,1640)], [(3040,1520),(3090,1590),(3125,1660)]],
 L=[[(920,1345),(960,1310),(1005,1280)], [(1000,1345),(1045,1300),(1100,1250)], [(1090,1350),(1140,1300),(1190,1255)], [(1190,1348),(1230,1305),(1265,1265)]])
STEP, FINE = .3, .16      # mm: how high the ledge is, how deep the grooves
def shield_on(f, lo, h, mid):
    """mid: the beak's ridge line; each side of it follows its own photo."""
    a, b = (((np.array(k)-lo)/h).astype(int) for k in ([-2., -4., -6.], [10.4, 5., 6.])); s = tuple(slice(i, min(j, n)) for i, j, n in zip(a, b, f.shape)); X = lo+np.stack(np.meshgrid(*[np.arange(k.start, k.stop) for k in s], indexing='ij'), -1)*h; near = np.abs(f[s]) < 1.5; x = X[near]; off = x[:, 2]-mid[cKDTree(mid[:, :2]).query(x[:, :2])[1], 2]; right = np.clip(off/.3+.5, 0, 1); off = .1+.9*np.clip(np.abs(off)/1.5, 0, 1)**1.5; e = np.zeros(len(x))      # on the ridge the photo's outline already holds the shield: there it stands hardly proud
    for v, side in (('R', right), ('L', 1-right)):
        q = np.asarray(C[v].project(x)[0]); mm = C[v].px_mm; l = along(np.array(LEDGE[v], float), 300); d, i = cKDTree(l).query(q); up = np.where(q[:, 1] < np.interp(q[:, 0], *(l[np.argsort(l[:, 0])].T)), d, -d)/mm; run = np.interp(i, [0, 40, 210, 299], [.6, 1, 1, .4]); back = np.clip(((q[:, 0]-l[-1, 0])*(1 if v == 'R' else -1))/mm/.6, 0, 1)
        y = STEP*run*np.clip(up/.12+.5, 0, 1)*back
        for g in GROOVES[v]: g = along(np.array(g, float), 100); d, i = cKDTree(g).query(q); y -= FINE*np.interp(i, [0, 20, 80, 99], [0, 1, 1, .3])*np.exp(-(d/mm/.13)**2)
        e += side*y*off
    f = f.copy(); g = f[s].copy(); g[near] -= (e*np.clip((1.5-np.abs(g[near]))/.5, 0, 1)).astype(g.dtype); f[s] = g; return f
