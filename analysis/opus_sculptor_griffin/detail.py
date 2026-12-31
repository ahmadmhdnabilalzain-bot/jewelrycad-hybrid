"""Hand work, a layer of its own on the finished form: graver strokes and a softly hammered skin.   detail.py <work with clay.npz> [step]
Writes <work>/marks.npz (the strokes in space, read by cast.py as well) and <work>/detail.npz (the clay with them, on finer cells).
Each stroke is read off a photo: from where, to where, how wide and deep (mm). It starts and ends thin, or runs out into an edge; it never stops as a round-ended bar. Ribs are what is left standing between two cuts.
Widths and depths vary a little, as a hand's do (seeded). A cut is wider than deep and at least .3 mm wide: narrower ones do not cast."""
import sys, numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
EVEN = .04      # mm: the coarser cells' steps show as ripples once the skin is worked on finer cells
SEED = 324171; SPREAD = .8; FACE = .6, 1.25; BLOW = .07      # hammer: mm between blows, least and widest blow (radius, mm), deepest blow (mm)
# view, list of (from, to), width, depth, how full at the start and at the end (1: runs out into an edge, 0: fades), kind: 'cut' a graver's line with firm sides, 'rib' a narrow valley with wide shoulders, so that what stands between two is a round rib, 'scoop' a ball drawn straight through a rim
at = lambda x, y: (1700+x/1.1, 950+y/1.1)
MARKS = [
 ('R', [(at(*a), at(*b)) for a, b in [((300,283),(277,325)), ((362,264),(312,326)), ((444,242),(390,304)), ((502,227),(460,285)), ((552,221),(512,279)), ((617,209),(580,273)), ((684,195),(652,242)), ((750,177),(731,240)), ((804,162),(789,231)), ((858,151),(858,204)), ((922,137),(909,180))]], .44, .2, 0, .2, 'cut'),      # back of the right ear
 ('F', [((1138,1016),(1143,1048)), ((1147,980),(1161,1028)), ((1163,956),(1177,1018)), ((1199,962),(1208,1003)), ((1241,936),(1232,988)), ((1273,918),(1262,978)), ((1318,899),(1310,950)), ((1351,881),(1338,942)), ((1418,862),(1386,900))], .36, .15, .7, 0, 'scoop'),      # its rim, inside
 ('F', [((1530,1003),(1574,1008)), ((1532,1046),(1580,1048)), ((1533,1078),(1584,1080))], .34, .07, 0, 0, 'scoop'),      # beads on its inner corner
 ('R', [((1862,846),(1760,868)), ((1856,878),(1730,912)), ((1848,912),(1712,963)), ((1842,946),(1705,1003)), ((1838,974),(1706,1031)), ((1836,994),(1715,1053)), ((1840,1026),(1735,1082)), ((1800,1085),(1690,1122))], .72, .38, .8, 0, 'rib'),      # crest behind, right: ribs ending in its edge
 ('R', [((1645,832),(1782,810)), ((1650,872),(1755,850)), ((1622,903),(1742,893)), ((1592,950),(1700,925)), ((1598,1008),(1698,986)), ((1580,1075),(1698,1038)), ((1612,1095),(1722,1066)), ((1800,800),(1902,752)), ((1838,735),(1902,703))], .8, .3, 0, 0, 'rib'),
 ('R', [((1850,1012),(1952,1042)), ((1862,1046),(1932,1068))], .6, .11, .5, 0, 'rib'),
 ('R', [((1925,880),(2050,908)), ((1905,930),(1985,985)), ((1985,960),(2110,995))], .8, .15, 0, 0, 'rib'),      # crest in front
 ('L', [((2262,858),(2438,814)), ((2352,868),(2462,844)), ((2300,894),(2452,872)), ((2374,916),(2472,900)), ((2350,940),(2458,921)), ((2388,961),(2476,944)), ((2356,984),(2448,972)), ((2404,1012),(2478,994))], .54, .28, 0, 0, 'rib'),      # crest behind, left: no two ends in one line
 ('L', [((1555,893),(1582,942)), ((1622,930),(1645,975)), ((1700,955),(1745,1015)), ((1800,995),(1850,1052)), ((1905,1025),(1962,1092)), ((2005,1080),(2062,1172)), ((2100,1150),(2152,1222))], .52, .14, .55, 0, 'scoop'),      # left ear's rim, inside: broad scoops
 ('L', [((2160,1395),(2242,1348)), ((2200,1222),(2212,1292))], .4, .12, 0, 0, 'cut'),
 ('L', [((1640,838),(1664,874)), ((1698,848),(1726,890)), ((1757,866),(1782,905)), ((1808,882),(1838,926)), ((1864,906),(1888,944)), ((1911,930),(1941,973)), ((1960,960),(1985,998)), ((2004,992),(2034,1036)), ((2048,1034),(2070,1066))], .44, .17, 0, 0, 'rib'),      # back of the left ear: two rows leaning against each other
 ('L', [((1716,906),(1652,921)), ((1772,922),(1700,944)), ((1826,943),(1762,960)), ((1880,966),(1812,986)), ((1934,994),(1878,1010)), ((1984,1022),(1926,1044)), ((2030,1056),(1984,1074))], .42, .15, 0, 0, 'rib'),
]
def strokes(F):
    """The marks in space: a ball's way for each stroke kind and (place on the skin, way out, half width, depth)."""
    from places import C
    from see import cast
    rng = np.random.default_rng(SEED); out = []; missed = []
    def hit(v, q):
        X = cast(F, C[v], (q[0]-1, q[1]-1, q[0]+1, q[1]+1), 1)[1].reshape(-1, 3); X = X[np.isfinite(X[:, 0])]; return X.mean(0) if len(X) else np.full(3, np.nan)
    for v, lines, w, deep, s0, s1, kind in MARKS:
        for a, b in lines:
            a, b = np.array(a, float)+rng.normal(0, 1.5, 2), np.array(b, float)+rng.normal(0, 1.5, 2); m = (a+b)/2; grow = 1.5 if kind == 'cut' or s0 == s1 else 1.; a, b = m+(a-m)*grow, m+(b-m)*grow; u = np.linspace(0, 1, 25); d = b-a; q = a+d*u[:, None]+np.array([-d[1], d[0]])*(rng.normal(0, .03)*np.sin(np.pi*u))[:, None]
            p = np.array([hit(v, x) for x in q]); ok = np.isfinite(p[:, 0]); j = np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1)]
            if ok.sum() < 20 or np.nanmax(j) > .5: missed.append((v, a.round().tolist(), int(ok.sum()), round(float(np.nanmax(j)), 2)))
            if ok.sum() < 12: continue
            cutoff = np.flatnonzero(~ok | (j > .5)); k = slice(0, cutoff[0]) if len(cutoff) and cutoff[0] >= 12 else ok; p, t = p[k], u[k]; t = (t-t[0])/(t[-1]-t[0])      # a line of sight that jumps to another form ends the stroke there
            p = nd.gaussian_filter1d(p, 1.5, axis=0, mode='nearest'); e = .15; n = np.stack([F(p+e*np.eye(3)[i])-F(p-e*np.eye(3)[i]) for i in range(3)], 1); n = nd.gaussian_filter1d(n, 3, axis=0, mode='nearest'); n /= np.linalg.norm(n, axis=1, keepdims=True)
            m = rng.uniform(.38, .58); rise = lambda x, s: s+(1-s)*np.sin(np.pi/2*np.clip(x, 0, 1)); full = np.where(t < m, rise(t/m, s0), rise((1-t)/(1-m), s1)); full = full**(.85 if kind == 'rib' else 1.); half = np.maximum(w/2*rng.uniform(.95, 1.15)*(.75+.25*full if kind == 'rib' else full**1.1), .02); s = p-F(p)[:, None]*n; d = deep*rng.uniform(.85, 1.15)*full
            if kind == 'scoop': u = n.mean(0); u /= np.linalg.norm(u); r = ((w/2)**2+deep**2)/2/deep; n = np.tile(u, (len(s), 1)); s = nd.gaussian_filter1d(s, 5, axis=0, mode='nearest')+u*(r-d)[:, None]; half = np.full(len(s), r)      # here the place is the ball's middle and the width its radius
            out.append((kind, np.c_[s, n, half, d]))
    print(len(out), 'strokes; look at', missed, flush=True); return out
def blows(F):
    """Places of the hammer's blows on the outer skin and the way out there, spread evenly but by chance."""
    from skimage.measure import marching_cubes
    v = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.)[0]; v = (v-1)*F.step+F.lo; v = v[np.random.default_rng(SEED).permutation(len(v))[:150000]]; keepers = []; left = np.ones(len(v), bool); tree = cKDTree(v)
    for i in range(len(v)):
        if left[i]: keepers.append(i); left[tree.query_ball_point(v[i], SPREAD)] = False
    p = v[keepers]; n = np.stack([F(p+.15*np.eye(3)[i])-F(p-.15*np.eye(3)[i]) for i in range(3)], 1); return np.c_[p, n/np.linalg.norm(n, axis=1, keepdims=True)]
def pressed(lo, step, top, kind, w, scale, up_to=.4, down_to=.25):
    """One stroke on a grid: (its box, mm taken there); for a scoop the ball's own field."""
    p, n, half, deep = w[:, :3]*scale, w[:, 3:6], w[:, 6]*scale, w[:, 7]*scale; m = half.max()+.35+max(down_to-.25, 0); l = np.maximum(np.floor((p.min(0)-m-lo)/step).astype(int), 0); h = np.minimum(np.ceil((p.max(0)+m-lo)/step).astype(int), top); s = tuple(slice(a, b) for a, b in zip(l, h))
    Y = np.stack(np.meshgrid(*[lo[i]+np.arange(l[i], h[i])*step for i in range(3)], indexing='ij'), -1).reshape(-1, 3); cut = np.zeros(len(Y))-(9. if kind == 'scoop' else 0.)
    for i in range(len(p)-1):
        a = p[i+1]-p[i]; t = np.clip((Y-p[i])@a/(a@a+1e-12), 0, 1); z = Y-p[i]-a*t[:, None]
        if kind == 'scoop': cut = np.maximum(cut, half[i]-np.linalg.norm(z, axis=1)); continue
        up = z@n[i]; x = np.maximum((z*z).sum(1)-up*up, 0)/(half[i]+(half[i+1]-half[i])*t)**2
        cut = np.maximum(cut, (deep[i]+(deep[i+1]-deep[i])*t)*(np.maximum(1.05-np.sqrt(x+.01), 0)**1.6 if kind == 'rib' else np.maximum(1-x, 0)**1.35)*np.clip((up_to-up)/.15, 0, 1)*np.clip((down_to+up)/.1, 0, 1))      # never as deep as the far side of a thin wall
    return s, cut.reshape([b.stop-b.start for b in s]).astype(np.float32)
def under(F, deep, ways):
    """The hollow gives way under each cut by as much as the cut takes, so the wall stays as thick there as beside it. deep: mm below the outer skin; the outer .35 mm stays as it is."""
    for kind, w in ways:
        if kind != 'scoop': s, cut = pressed(F.lo, F.step, F.f.shape, kind, w, 1., down_to=1.5); F.f[s] -= cut*np.clip((deep[s]-.35)/.1, 0, 1)
def work(f, lo, step, ways, hits, scale=1.):
    """The hand work laid into a field (changed in place); lo and step in the field's own mm, scale: that size over the clay's."""
    top = f.shape; plain = f.copy() if f.size < 2e8 else None; tree = cKDTree(hits[:, :3]*scale); rng = np.random.default_rng(SEED); face, blow = rng.uniform(*FACE, len(hits)), BLOW*rng.uniform(0, 1, len(hits))**.7
    for i in range(0, top[0], 24):      # the hammer: shallow blows of uneven size and weight, laid over each other
        g = f[i:i+24]; k = np.argwhere(np.abs(g) < .25)
        if not len(k): continue
        Y = lo+(k+[i, 0, 0])*step; d, j = tree.query(Y, k=14, workers=-1); under = np.einsum('abc,abc->ab', Y[:, None]-hits[j, :3]*scale, hits[j, 3:])/scale; x = np.clip((under+.72)/.5, 0, 1)*(1-np.minimum(d/scale/face[j], 1.)**2); low = (blow[j]*x*x).sum(1); near = np.clip((.25-np.abs(g[tuple(k.T)]))/.15, 0, 1); g[tuple(k.T)] += (low*near).astype(np.float32)      # only metal taken, and only outside: without 'under' the blows went through and thinned the wall from the hollow's side as well
    for kind, w in ways:      # the graver
        got = pressed(lo, step, top, kind, w, scale); s, cut = got; g = f[s]
        if kind == 'scoop': b = np.maximum(.08-np.abs(g-cut), 0)/.08; f[s] = np.maximum(g, cut)+b*b*.02      # its edge a little eased
        else: f[s] = g+cut
    if plain is not None: z = np.abs(plain) < step/2; print('hand work at the skin, mm: from %.3f to %.3f; middle half %.3f to %.3f' % ((f-plain)[z].min(), (f-plain)[z].max(), *np.percentile((f-plain)[z], [25, 75])), flush=True)
    return f
def finer(F, step):
    m = np.ceil((np.array(F.f.shape)-1)*F.step/step).astype(int)+1; k = np.arange(m.max())*step/F.step; c = nd.spline_filter(np.clip(F.f, -.8, .8), 3, output=np.float32, mode='nearest'); out = np.empty(m, np.float32)
    for q in range(m[0]): out[q] = nd.map_coordinates(c, np.stack(np.broadcast_arrays(k[q], k[:m[1], None], k[None, :m[2]])), order=3, prefilter=False, mode='nearest')
    return nd.gaussian_filter(out, EVEN/step)
if __name__ == '__main__':
    from core import Field
    from sculpt import load, keep
    D = sys.argv[1]; step = float(sys.argv[2]) if len(sys.argv) > 2 else .044; F = load(f'{D}/clay.npz'); print('clay', F.f.shape, F.step)
    ways, hits = strokes(F), blows(F); np.savez(f'{D}/marks.npz', kinds=[k for k, _ in ways], ways=np.stack([w if len(w) == 25 else w[np.linspace(0, len(w)-1, 25).round().astype(int)] for _, w in ways]), hits=hits); print(len(hits), 'blows')
    keep(f'{D}/detail.npz', Field(work(finer(F, step), np.array(F.lo), step, ways, hits), step, F.lo))
