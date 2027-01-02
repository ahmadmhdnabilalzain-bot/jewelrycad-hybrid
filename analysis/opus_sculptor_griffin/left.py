"""The head's left side as cut planes: every line traced in the left photo (gridp.py), its height in mm over the plain ground; between the lines the skin is pulled taut, so it stays flat and breaks only on a line.
A feather of the ruff is a wide lit plane, a ridge, a narrow dark plane, and the next one begins where it ends. A fold of the cheek is a step: a high side with a crisp edge, a foot under it. A line alone is never a fold (judges 5 and 6: "double hairlines")."""
import numpy as np
from drawn import Patch, crease, fold, soft, swept
TAUT = .12      # mm: stiffness of the skin between two lines (.35 before: every facet came out as a pillow)
#            ridge, its height; then the valley under it, its height (px in the left photo, root to tip)
TIPS = [(2256,1510),(2290,1528),(2332,1560),(2372,1600),(2422,1644),(2446,1692),(2441,1736),(2485,1768),(2492,1810),(2510,1876),(2519,1908),(2516,1940),(2540,1995),(2548,2052),(2529,2078),(2524,2112),(2509,2136),(2512,2168),(2500,2232),(2486,2276)]      # where the feathers end on the neck, each roll in its own round tip; the two that hang free under the jaw are bodies (forms.LOCKS)
ROOT = [(2000,1575),(2040,1622),(2085,1672),(2130,1722),(2172,1776),(2205,1826),(2238,1880),(2266,1938),(2282,2000),(2292,2070),(2298,2150),(2292,2230),(2262,2300)]      # the valley between cheek and ruff
DEEPER = lambda h, a, b: [a*x+b for x in h]
# A roll of the gold is a narrow strip standing over a wide dark floor: a crisp ridge, a flat lit face, a hard lower edge, straight down, a floor, and up again to the next ridge. Four of them under the top tuft. (Until 1 January every line of light was built as a roll of its own: twice as many, half as deep.)
TUFT = [([(2165,1588),(2220,1580),(2280,1587),(2325,1600),(2358,1616)], [.2,.56,.62,.54,.42])], [([(2162,1620),(2220,1625),(2300,1624),(2342,1630),(2384,1641)], [.0,.32,.38,.36,.3])]
RIDGES = [([(2190,1722),(2230,1711),(2300,1706),(2350,1706),(2400,1718),(2440,1735),(2474,1760)], [-.16,.4,.58,.58,.55,.47,.34]), ([(2250,1828),(2300,1834),(2350,1856),(2400,1868),(2450,1872),(2500,1882)], [-.2,.34,.54,.57,.54,.42]),
    ([(2290,1944),(2350,1981),(2400,2003),(2450,2025),(2500,2050)], [-.2,.44,.65,.65,.5]), ([(2312,2106),(2344,2128),(2381,2147),(2425,2172),(2469,2206),(2492,2228)], [-.2,.3,.55,.6,.54,.4])]
UNDER = [([(2205,1760),(2250,1768),(2300,1773),(2350,1775),(2400,1780),(2440,1786),(2480,1795)], [-.2,.3,.48,.49,.46,.4,.28]), ([(2262,1878),(2300,1893),(2350,1901),(2400,1913),(2450,1929),(2500,1941)], [-.26,.26,.45,.48,.45,.35]),
    ([(2306,2031),(2350,2056),(2400,2078),(2450,2100),(2496,2120)], [-.26,.33,.53,.53,.4]), ([(2306,2137),(2331,2175),(2362,2203),(2400,2228),(2450,2258),(2476,2271)], [-.26,.22,.43,.47,.42,.31])]
def rolls(crests, edges, down=.27, px=9, top=soft): return [q for (c, hc), (e, he) in zip(crests, edges) for q in (top(c, hc), crease(e, he), crease([(x, y+px) for x, y in e], [max(h-down, -.1) for h in he]))]
def even(px, h, n=9):
    """A traced line at n even steps of its length, so that two lines can be mixed."""
    p = np.array(px, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; t = np.linspace(0, u[-1], n); return np.stack([np.interp(t, u, c) for c in p.T], 1), np.interp(t, u, h)
def strips(ridges, under, floor, px, far=.5, root=.14):
    """Rolls as strips: under each hard edge the wall goes down within `px` to the floor (mm, root to tip; one for all, or one for each roll), and the floor runs on for the share `far` of the way to the next ridge. The floor begins at the share `root` of the roll's length (one, or one for each roll): right at the root its lines crossed the valley's and tore the skin."""
    out = []; n = 16; c = np.linspace(0, 1, n); pts = lambda a: [tuple(q) for q in a[m]]
    for k, ((r, hr), (e, he)) in enumerate(zip(ridges, under)):
        m = c >= (root if np.isscalar(root) else root[k]); g = floor if np.isscalar(floor[0]) else floor[k]; f = np.interp(c, np.linspace(0, 1, len(g)), g)[m]; a, _ = even(e, he, n); out += [crease(r, hr), crease(e, he), crease(pts(a+(0, px)), f)]
        if k+1 < len(ridges): b, _ = even(*ridges[k+1], n); out.append(soft(pts(a*(1-far)+b*far), f))
    return out
ROLLS = rolls(*TUFT)+[soft([(2200,1664),(2260,1668),(2330,1676),(2400,1696)], [-.1,.0,.04,.04])]+strips(RIDGES, UNDER, [-.3, -.12, -.02, .0, .0], 13, .5)
RUFF = [*ROLLS,
    swept(TIPS, [.1,.12,.16,.18,.18,.12,.16,.34,-.02,.3,.36,.16,-.06,.3,.36,.3,.0,-.06,.32,.2], [(0,1.,'c'),(-.09,(-.04,),'c')]),
    crease(ROOT, [-.05,-.16,-.28,-.36,-.40,-.42,-.42,-.42,-.42,-.40,-.38,-.34,-.3])]
STEP = [(0, 1., 'c'), (.09, (-.05,), 'c')]      # high side, crisp edge, foot to the right hand of travel
LEFT = Patch('L', [(1280,1500),(1400,1490),(1520,1500),(1620,1440),(1690,1415),(1800,1405),(1900,1440),(1990,1490),(2060,1525),(2140,1512),(2240,1478),(2330,1520),(2400,1590),(2450,1660),(2490,1745),(2530,1830),(2556,1930),(2590,2010),(2596,2100),(2560,2190),(2530,2290),(2440,2330),(2300,2340),(2150,2360),(1950,2330),(1750,2240),(1640,2080),(1590,1980),(1540,1860),(1490,1720),(1440,1620),(1290,1590)], [*RUFF,
    # the worked, uneven edge under the ear: the temple's plane ends there in a step
    swept([(1672,1440),(1705,1452),(1745,1441),(1782,1430),(1812,1444),(1834,1476),(1868,1467),(1902,1478),(1932,1502),(1966,1520)], [.02,.08,.1,.1,.11,.12,.1,.11,.09,.02], [(-.4,.5,'s'),(0,1.,'c'),(.12,(-.03,),'s')]),
    # the strip under the eye's corner
    fold([(1292,1544),(1360,1554),(1430,1558),(1490,1561),(1540,1556)], [.0,.14,.19,.2,.1], .16, .35, -1),
    # the plain cheek under the folds
    soft([(1560,1640),(1700,1690),(1850,1740),(2000,1800),(2110,1870)], [.0,.1,.18,.2,.12]), soft([(1700,1960),(1760,2040),(1810,2150)], [.0,.05,.08]), crease([(1612,1900),(1634,1944),(1660,1990),(1690,2050),(1708,2110)], [0.,-.08,-.12,-.12,-.08]),
    # the rear bag: a plane slanting up from the bulge's foot to a lit edge, then its full round
    soft([(1700,1850),(1780,1885),(1850,1915),(1950,1945),(2050,1980),(2120,2014)], [.0,-.06,-.14,-.16,-.12,.0]), crease([(1846,1960),(1890,1988),(1940,2010),(2010,2035),(2064,2062),(2110,2090)], [.06,.36,.52,.54,.44,.24]), soft([(1950,2110),(2010,2150),(2080,2170)], [.56,.58,.44]), soft([(2170,2060),(2180,2120),(2170,2200),(2150,2290)], [.04,.0,-.06,-.15]),
    # the folds, each over the one below
    fold([(1534,1536),(1600,1534),(1680,1538),(1760,1549),(1850,1564),(1940,1583),(2010,1614),(2066,1666),(2116,1726),(2160,1796),(2194,1868),(2216,1940),(2226,2010)], [.0,.16,.24,.28,.3,.3,.3,.28,.26,.24,.2,.12,.0], [.26,.3,.36,.42,.5,.7,.8,.8,.7], [.3,.3,.35,.4,.5,.7,.9,.9,.7]),      # over the cheek's top, round into the ruff
    fold([(1526,1592),(1574,1648),(1598,1712),(1614,1768),(1646,1815),(1694,1856),(1738,1898),(1772,1942),(1792,1990),(1800,2040)], [.0,.16,.24,.29,.31,.31,.29,.22,.1,.0], .2, .5, -1),      # the strand from the eye
    fold([(1784,1874),(1806,1910),(1824,1948),(1846,1994),(1864,2056),(1882,2132),(1908,2206),(1930,2270)], [.0,.2,.38,.54,.6,.6,.54,.46], .42, 1.1, 1),      # the front bag over the rear one
    fold([(1634,1680),(1652,1745),(1684,1793),(1724,1832),(1780,1869),(1850,1899),(1950,1926),(2050,1962),(2112,1996),(2170,2030)], [.0,.16,.36,.52,.62,.66,.64,.5,.26,.0], [.3,.4,.55,.7,.8,.8,.8,.8,.7,.6], [.5,.9,1.5,2.,2.2,2.1,2.,1.8,1.4,1.], -1),
    ], fade=.25, bend=TAUT, hold=.01, name='left cheek and ruff')      # the great bulge
def ringed(inner, outer, top, floor=.1, foot=.2, out=16, by=''):
    """An eye's ring: a narrow flat band between two cut edges, uneven as traced, its flank running out into the socket; within it a flat disc `floor` under the band. detail.py lays the crisp band itself on it."""
    c = [sum(q[k] for q in inner)/len(inner) for k in (0, 1)]; y = dict(closed=True, by=by); low = sum(top)/len(top)-floor
    def grow(q, px): d = [((a-c[0])**2+(b-c[1])**2)**.5 for a, b in q]; return [(c[0]+(a-c[0])*(1+px/e), c[1]+(b-c[1])*(1+px/e)) for (a, b), e in zip(q, d)]
    return [crease(inner, top, **y), crease(outer, top, **y), crease(grow(outer, out), [-foot+.25*(t-min(top)) for t in top], **y), crease(grow(inner, -8), low, **y)]
# The left eye, from the front photo: brow = a flat plane between two cut edges, a step at its foot; lid = a plane rising from that foot to a sharp ridge, then the wall of the socket; ring = a cone with a narrow lit crest, its flank running out into the socket (so it is thick at the foot and nothing stands free).
BROW_IN = [(2262,1142),(2272,1108),(2300,1090),(2340,1082),(2400,1087),(2450,1101),(2500,1120),(2545,1150),(2580,1194),(2600,1244),(2608,1300),(2610,1350),(2604,1404),(2588,1456),(2566,1490)]
BROW_OUT = [(2290,1046),(2340,1036),(2400,1048),(2455,1070),(2510,1100),(2560,1134),(2605,1176),(2630,1222),(2644,1280),(2652,1336),(2653,1394),(2630,1428),(2590,1466),(2548,1504)]
LID_IN = [(2268,1310),(2276,1246),(2306,1200),(2350,1166),(2400,1157),(2446,1172),(2488,1200),(2522,1234),(2546,1280),(2556,1330),(2557,1390),(2552,1440),(2544,1486)]
CREST_IN = [(2412,1290),(2436,1302),(2453,1330),(2461,1362),(2455,1398),(2436,1426),(2408,1436),(2372,1424),(2348,1398),(2343,1356),(2352,1322),(2376,1300)]
CREST_OUT = [(2414,1264),(2446,1278),(2468,1312),(2478,1362),(2471,1408),(2446,1440),(2408,1454),(2362,1434),(2337,1402),(2333,1354),(2344,1314),(2372,1284)]
EYE = Patch('F', [(2180,1060),(2240,1020),(2330,1012),(2420,1036),(2500,1080),(2575,1134),(2630,1180),(2654,1250),(2682,1340),(2684,1412),(2654,1476),(2600,1530),(2550,1562),(2450,1560),(2370,1552),(2300,1516),(2250,1450),(2226,1370),(2196,1300),(2182,1200)], [
    crease([(2292,1036),(2264,1076),(2232,1116),(2218,1156),(2211,1200),(2211,1242),(2225,1296),(2238,1340)], [.1,.24,.3,.31,.31,.3,.24,.1]),      # the corner towards the nose: the ridge that makes the V with the other brow
    crease([(2268,1096),(2256,1130),(2249,1170),(2246,1220),(2252,1280),(2262,1330)], [.17,.19,.2,.2,.14,.02]), crease([(2274,1120),(2264,1160),(2260,1220),(2264,1280)], [-.02,-.06,-.06,-.04]),
    crease(BROW_OUT, [.16,.2,.2,.2,.2,.19,.18,.18,.19,.2,.2,.18,.14,.04]), swept(BROW_IN, [.14,.16,.17,.17,.17,.17,.16,.16,.15,.15,.16,.17,.17,.14,.08], [(0,1.,'c'),(.07,(-.17,),'c')]),
    swept(LID_IN, [.03,.1,.16,.2,.21,.22,.22,.22,.22,.22,.22,.2,.14], [(0,1.,'c'),(.1,(-.22,),'c')]),
    *ringed(CREST_IN, CREST_OUT, [.35,.36,.35,.34,.34,.35,.35,.31,.28,.28,.31,.34], foot=.08, out=26),      # a steeper foot tears the socket here
    crease([(2258,1395),(2280,1468),(2330,1524),(2390,1549)], [.04,.1,.09,0.])], fade=.15, bend=TAUT, hold=.01, name='left eye')
