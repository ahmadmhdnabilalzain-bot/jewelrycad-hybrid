"""Ears and crest: each body is what is left when its outline, drawn in every photo that shows it, is cut through space from that camera.
Outlines are px of the 4000 px photos; where a form is hidden behind another the outline is let run on into the head."""
import numpy as np
from scipy import ndimage as nd
from skimage.draw import polygon
from scipy.interpolate import splprep, splev
from places import C
EAR_L = dict(
 F=[(2228,862),(2300,812),(2370,775),(2440,748),(2590,748),(2640,775),(2700,810),(2760,835),(2815,875),(2860,930),(2888,1000),(2893,1090),(2890,1180),(2850,1235),(2830,1285),(2760,1282),(2670,1250),(2600,1180),(2510,1105),(2420,1040),(2340,990),(2285,935)],
 L=[(1407,860),(1425,820),(1480,785),(1580,778),(1700,790),(1820,835),(1900,870),(2000,930),(2090,1010),(2160,1110),(2230,1210),(2250,1320),(2260,1440),(2200,1455),(2120,1435),(1980,1400),(1850,1345),(1700,1240),(1560,1120),(1480,1030),(1430,950)],
 B=[(1130,1060),(1135,1000),(1150,930),(1200,850),(1290,780),(1400,690),(1470,680),(1610,678),(1680,710),(1760,760),(1835,820),(1860,1000),(1780,1330),(1400,1360),(1250,1320),(1180,1275),(1150,1210),(1130,1120)],
 R=[(1300,760),(1800,720),(2100,725),(2330,730),(2400,725),(2500,730),(2560,745),(2700,758),(2750,780),(2785,840),(2770,900),(2730,970),(2690,1020),(2660,1500),(1300,1600)])
EAR_R = dict(
 F=[(1133,980),(1145,940),(1200,880),(1290,830),(1400,795),(1500,787),(1575,787),(1640,820),(1695,860),(1740,910),(1800,1000),(1760,1050),(1700,1060),(1640,1095),(1600,1120),(1560,1180),(1480,1250),(1400,1265),(1290,1255),(1270,1230),(1210,1170),(1165,1100),(1138,1030)],
 R=[(1740,1300),(1770,1230),(1830,1180),(1950,1120),(2100,1050),(2250,1005),(2400,990),(2540,990),(2620,1010),(2670,1060),(2682,1100),(2660,1150),(2580,1200),(2450,1245),(2330,1290),(2200,1335),(2110,1375),(2000,1405),(1900,1420),(1840,1405),(1770,1385)],
 B=[(2370,840),(2395,800),(2490,750),(2600,770),(2700,800),(2800,850),(2870,890),(2930,960),(2968,1040),(2965,1090),(2920,1180),(2850,1240),(2720,1330),(2450,1330),(2340,1050)],
 L=[(1420,760),(1430,720),(1470,690),(1530,675),(1600,690),(1750,725),(1880,770),(2050,810),(2300,850),(2700,1000),(2700,1500),(1420,1500)])
# where the ears grow out of the skull, hidden behind them: mass set by eye so that no daylight shows under the ears, as in the photos
def down(p, d): return [(x, y+d) for x, y in p]
ROOT_L = dict(F=[(2170,900),(2230,862),(2340,830),(2480,850),(2560,960),(2610,1120),(2640,1230),(2400,1230),(2180,1090)], L=down(EAR_L['L'], 75), B=[(1835,800),(1700,800),(1560,900),(1480,1020),(1300,1200),(1500,1300),(1900,1150)])
ROOT_R = dict(F=[(1810,1010),(1720,900),(1640,880),(1560,980),(1520,1130),(1450,1230),(1560,1270),(1750,1200),(1830,1090)], R=down(EAR_R['R'], 75), B=[(2380,830),(2520,850),(2680,960),(2800,1130),(2820,1230),(2600,1250),(2350,1100)])
def round_loop(p, n=400, s=0.):
    p = np.array(p, float); p = np.r_[p, p[:1]]; t, _ = splprep(p.T, s=s, per=1, k=3); return np.stack(splev(np.linspace(0, 1, n, endpoint=False), t), 1)
def cone(X, view, poly, sharp=False):
    """Signed distance (mm, negative inside) of places X to the outline as this camera sees it."""
    p = np.array(poly, float) if sharp else round_loop(poly); lo = p.min(0)-400; k = .25; q = (p-lo)*k; n = np.ceil((p.max(0)+400-lo)*k).astype(int)
    m = np.zeros(n, bool); r, c = polygon(q[:, 0], q[:, 1], n); m[r, c] = True
    d = nd.gaussian_filter(nd.distance_transform_edt(~m)-nd.distance_transform_edt(m), 3.)/k
    x, z = C[view].project(X); return nd.map_coordinates(d, np.moveaxis((x-lo)*k, -1, 0), order=1, mode='nearest')/C[view].px_mm
def smax(a, b, r):
    h = np.clip(.5+.5*(a-b)/r, 0, 1); return b*(1-h)+a*h+r*h*(1-h)
def smin(a, b, r): return -smax(-a, -b, r)
def body(X, outlines, r=.35, sharp=False):
    f = None
    for v, p in outlines.items(): d = cone(X, v, p, sharp); f = d if f is None else smax(f, d, r)
    return f
