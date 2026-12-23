"""Gold against grey: outline masks of the four photos, holes (open mouth, neck seen through) kept."""
import sys, numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as nd
FILES = dict(F='DP-31087-001.jpg', R='DP-31087-002.jpg', L='DP-31087-003.jpg', B='DP-31087-004.jpg')
def photo(folder, v): return Image.open(Path(folder)/FILES[v]).convert('RGB')
# where the photo's shadow has the gold's colour the foot of the outline is drawn by hand (px); below it is ground
FOOT = dict(
 F=[(1400,2112),(1450,2140),(1500,2157),(1600,2168),(1640,2180),(1700,2205),(1780,2230),(1860,2237),(2000,2235),(2200,2235),(2280,2240),(2350,2243),(2450,2235),(2500,2205),(2560,2210),(2600,2205),(2640,2180),(2700,2158)],
 L=[(1590,2043),(1650,2055),(1700,2095),(1730,2150),(1790,2200),(1850,2235),(1915,2245),(1930,2270),(2000,2305),(2100,2316),(2150,2350),(2190,2395),(2245,2400),(2262,2385),(2300,2417),(2340,2408),(2352,2372),(2390,2374),(2440,2345),(2450,2320),(2442,2297),(2490,2282),(2560,2280),(2660,2289),(2780,2272),(2860,2240)],
 B=[(1290,2185),(1330,2220),(1370,2260),(1430,2275),(1500,2270),(1540,2290),(1590,2305),(1700,2305),(1780,2298),(1900,2303),(2000,2295),(2060,2310),(2200,2318),(2290,2300),(2380,2292),(2450,2255),(2530,2245),(2620,2210),(2700,2150)])
def foot(m, v):
    if v in FOOT:
        x, y = np.array(FOOT[v]).T; xs = np.arange(x[0], x[-1]+1); lim = np.interp(xs, x, y)
        for c, l in zip(xs, lim): m[int(l):, c] = False; m[int(l)-60:int(l), c] = True
        l, n = nd.label(m); m = l == 1+np.argmax(nd.sum(m,l,range(1,n+1)))
    return nd.binary_fill_holes(m) if v == 'F' else m
def mask(im):
    a = nd.gaussian_filter(np.asarray(im).astype(float), (2,2,0))
    sat = (a[...,0]-a[...,2])/(a.max(-1)+12)
    m = sat > .17
    m = nd.binary_opening(m, iterations=3); m = nd.binary_closing(m, iterations=6)
    l,n = nd.label(m); m = l == 1+np.argmax(nd.sum(m,l,range(1,n+1)))
    h,n = nd.label(~m); s = nd.sum(~m,h,range(1,n+1))
    for i in range(n):
        if s[i] < 6000: m[h==i+1] = True
    return m
if __name__ == '__main__':
    out = {}
    for v in 'FRLB':
        im = photo(sys.argv[1], v); m = foot(mask(im), v); out[v] = m
        e = m ^ nd.binary_erosion(m, iterations=4); a = np.asarray(im).copy(); a[e] = (0,255,255)
        ys,xs = np.nonzero(m); print(v, xs.min(), xs.max(), ys.min(), ys.max(), m.sum())
        Image.fromarray(a).crop((max(xs.min()-60,0), ys.min()-60, xs.max()+60, ys.max()+60)).resize((1100,900)).save(f'{sys.argv[2]}/m{v}.jpg')
    np.savez_compressed(f'{sys.argv[2]}/masks.npz', **out)
