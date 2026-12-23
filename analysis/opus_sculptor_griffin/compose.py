"""All masses joined: head, crest, ears, eyes; mouth cut, hollowed, neck open, bar set in.    compose.py <work folder> [step mm]  -> <folder>/clay.npz"""
import sys, time, numpy as np, trimesh
from concurrent.futures import ThreadPoolExecutor
from scipy.interpolate import RBFInterpolator, splprep, splev
from scipy import ndimage as nd
from core import *
from places import C, lines
from solid import field
from base import edge_px, over_px
from cams import meet
from marks import MARKS
from hulls import *
from scipy.spatial import cKDTree
BOWL = dict(L=('L', [(1440,885),(1500,892),(1600,955),(1750,990),(1870,1040),(1980,1110),(2080,1190),(2150,1290),(2160,1360),(2120,1398),(2030,1388),(1900,1348),(1800,1290),(1680,1190),(1560,1080),(1490,1000)]),
            R=('F', [(1150,1050),(1200,1005),(1300,962),(1400,912),(1480,892),(1520,920),(1532,1000),(1530,1080),(1490,1122),(1420,1155),(1340,1160),(1270,1142),(1200,1118),(1165,1085)]))
DEEP = dict(L=.55, R=.4)     # mm, guess: no photo shows the depth of the bowls
MOUTH = dict(F=[(1560,1905),(1620,1887),(1750,1886),(1850,1900),(1950,1922),(2050,1942),(2135,1957),(2230,1940),(2320,1918),(2430,1900),(2520,1885),(2600,1876),(2660,1893),(2640,1935),(2600,1962),(2530,1990),(2450,2025),(2350,2042),(2250,2057),(2150,2069),(2060,2081),(1980,2053),(1900,2050),(1800,2042),(1720,2027),(1640,1987),(1580,1945)],
             R=[(3400,1950),(3195,1942),(3080,1956),(2980,1960),(2880,1974),(2770,1997),(2670,2021),(2560,2030),(2300,2010),(2300,2110),(2560,2095),(2640,2074),(2760,2066),(2880,2071),(3000,2063),(3095,2046),(3400,2040)],
             L=[(500,1690),(700,1701),(830,1719),(960,1748),(1090,1785),(1200,1830),(1290,1868),(1400,1890),(1650,1890),(1650,1990),(1400,1975),(1270,1950),(1150,1929),(1050,1904),(950,1874),(850,1849),(765,1834),(500,1815)])
LOW = [(1545,1800),(2660,1800)]+MOUTH['F'][13:]            # the mouth's lower edge alone, open upward
HOLE = [(1675,1800),(2600,1800),(2600,1885),(2550,1915),(2400,1962),(2200,2003),(2070,2030),(1950,1985),(1800,1958),(1692,1945),(1678,1870)]
WALL_BACK, WALL_FRONT = .3, .55
def ear(s, h, L):
    z = 1 if s == 'R' else -1; lo = LO+np.round((np.array([-14., -2., .5 if z > 0 else -12.])-LO)/h)*h; X = grid(h, lo, np.array([5., 11.5, 12. if z > 0 else 1.5]))
    f = body(X, EAR_R if s == 'R' else EAR_L, .75)-.13      # what the soft joining takes off
    loop = np.concatenate([L[f'ear {s} outer rim'], L[f'ear {s} inner rim'][::-1]]); loop = loop[thin(loop, .5)]; t, _ = splprep(np.r_[loop, loop[:1]].T, per=1, s=len(loop)*.02); loop_all = np.stack(splev(np.linspace(0, 1, 500), t), 1); loop = loop_all[::6]
    c = loop.mean(0); u, _, vt = np.linalg.svd(loop-c); n = vt[2]; view, px = BOWL[s]; n = n*np.sign(n@(C[view].eye-c)); A = np.stack([vt[0], vt[1]])
    skin = RBFInterpolator((loop-c)@A.T, (loop-c)@n, kernel='thin_plate_spline', smoothing=1.5)
    g = np.stack(np.meshgrid(np.linspace(-9, 9, 73), np.linspace(-9, 9, 73), indexing='ij'), -1); m = skin(g.reshape(-1, 2)).reshape(73, 73)
    rimd = cone(X, view, [tuple(q) for q in C[view].project(loop_all)[0][:-1:10]]); q = (X-c)@A.T; up = (X-c)@n-nd.map_coordinates(m, np.moveaxis((q+9)*4, -1, 0), order=1, mode='nearest')
    hull = f; f = smax(f, np.minimum(up, 1.5)-.1-np.maximum(rimd, 0)*3, .3);  inside = cone(X, view, px)+.1; t = np.clip(-inside/1.0, 0, 1); deep = DEEP[s]*np.sin(np.pi/2*t)
    f = smax(f, -np.maximum(np.maximum(inside, -(up+deep)/1.6), hull+.45-4*np.clip(up+.7*deep, 0, 2)), .18)
    f = nd.gaussian_filter(f, .09/h)
    d = nd.gaussian_filter(nd.distance_transform_edt(f > -.2)*h, .15/h)-.4; f = smax(f, d, .1)      # skins thinner than .4 mm go; no sheet that thin is seen at the ears
    # the rim itself, a full round
    f = smin(f, cKDTree(loop_all-n*.2).query(X.reshape(-1, 3), workers=-1)[0].reshape(f.shape)-.28, .3)
    root = body(X, ROOT_R if s == 'R' else ROOT_L, .6); root = smax(root, X[..., 0]+3.6, .5)      # behind the brows only: over them the ear stands free, with a dark crease
    print('ear', s, 'opens to', n.round(2), 'rim loop off its smooth surface', np.abs((loop-c)@n-skin((loop-c)@A.T)).max().round(2)); return lo, f, root
def relief(F, D):
    """Every roll and groove as a smooth swell along its line; its rear end stays full, its front end runs out."""
    f = nd.gaussian_filter(F.f, .2/F.step); Z = np.load(f'{D}/relief.npz')      # the calm mass, evened: under its skin the field has small steps that a dent would lay bare
    reach = 2.6
    for n in Z.files:
        q, (hi, w) = Z[n][:-1], Z[n][-1][:2]; r = reach*w; a = np.maximum(((q.min(0)-r-F.lo)/F.step).astype(int), 0); b = np.minimum(((q.max(0)+r-F.lo)/F.step).astype(int)+2, f.shape); s = tuple(slice(i, j) for i, j in zip(a, b))
        X = F.lo+np.stack(np.meshgrid(*[np.arange(i, j) for i, j in zip(a, b)], indexing='ij'), -1)*F.step; d, i = cKDTree(q).query(X.reshape(-1, 3), distance_upper_bound=r, workers=-1); ok = np.isfinite(d)
        full = np.interp(np.arange(len(q))/len(q), [0, .12, .88, 1], [.55, 1, 1, .7]); full = full if n.startswith('ruff') or 'ring' not in n else full*0+1
        g = np.zeros(len(d)); g[ok] = np.exp(-(d[ok]/w)**2)*full[i[ok]]; f[s] -= (hi*g.reshape(X.shape[:3])).astype(np.float32)
    return Field(nd.gaussian_filter(f, .11/F.step), F.step, F.lo)
MOST = .4      # mm, the most the skin may be eased
def true_to_outlines(F, D, turns=3):
    """The rolls stand over the mass and carry its outline past the photo's: ease the skin back (or out), broadly, where a sight line along an outline cuts in or misses."""
    M = np.load(f'{D}/masks.npz'); O, d = [], []
    for v, (px, _) in edge_px({v: M[v] for v in 'FRLB'}, 'core').items(): o, e = C[v].rays(px); O.append(np.broadcast_to(o, e.shape)); d.append(e)
    o, e = C['F'].rays(over_px()['F'][0]); O.append(np.broadcast_to(o, e.shape)); d.append(e); O, d = np.concatenate(O), np.concatenate(d)
    mid = -(O*d).sum(1); T = mid[:, None]+np.arange(-22, 22, .12); q = .5; n = np.ceil((HI-LO)/q).astype(int)+1; X = LO+np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1)*q; f = F.f; tot = 0
    for i in range(turns):
        G = Field(f, F.step, F.lo); P = O[:, None]+d[:, None]*T[..., None]; val = G(P.reshape(-1, 3)).reshape(T.shape); val[~((P > LO) & (P < HI)).all(-1)] = 9; k = val.argmin(1); a = np.arange(len(k)); m = val[a, k]; p = P[a, k]; ok = np.abs(m) < 1.2
        print('outlines before turn', i, 'median, 95 %:', np.percentile(np.abs(m[ok]), [50, 95]).round(3))
        ok &= np.abs(m) < .7; at = tuple(np.clip(np.round((p[ok]-LO)/q).astype(int), 0, n-1).T); w, c = np.zeros(n), np.zeros(n); np.add.at(w, at, 1.); np.add.at(c, at, m[ok])
        w, c = (nd.gaussian_filter(a, 1.1/q) for a in (w, c)); tot = np.clip(tot+c/(w+.02), -MOST, MOST)      # spread evenly over about 1 mm: a sharper spread leaves pits and steps
        at = np.stack(np.meshgrid(*[np.arange(k)*F.step/q for k in F.f.shape], indexing='ij')); f = F.f-nd.map_coordinates(tot, at, order=1, mode='nearest').astype(np.float32)
    return Field(f, F.step, F.lo)
def eye(s, h, L, X):
    p = round_loop(L[f'ring {s}'][:-1:3], 80, .02); c = p.mean(0); vt = np.linalg.svd(p-c)[2]; n = vt[2]*np.sign(vt[2]@(C[s].eye-c)); return c, n, p
def put(f, lo, g, at, op):
    i = np.round((at-lo[0])/lo[1]).astype(int); s = tuple(slice(a, a+b) for a, b in zip(i, g.shape)); f[s] = op(f[s], g)
def join(D, h):
    t = time.time(); m = trimesh.load(f'{D}/core.ply', process=False); m = trimesh.Trimesh(*trimesh.remesh.subdivide_loop(m.vertices, m.faces, 1), process=False); L = {n: p for n, (k, p) in lines([n for n in __import__('lines').S if n.startswith(('ear', 'ring', 'rim', 'crest'))]).items()}
    say = lambda w: print(w, round(time.time()-t, 1), flush=True)
    with ThreadPoolExecutor(4) as ex:
        core = ex.submit(lambda: true_to_outlines(relief(field(np.array(m.vertices), np.array(m.faces), h), D), D)); ears = [ex.submit(ear, s, h, L) for s in 'RL']
        lo = LO+np.round((np.array([-14.5, 1.5, -6.5])-LO)/h)*h; X = grid(h, lo, np.array([1., 11.8, 6.5])); cr = [ex.submit(body, X, b, r) for b, r in ((FRONT, .3), (REAR, .3), (WEB, .5), (STEP, .4))]
        F = core.result(); cr = [c.result()-.06 for c in cr]; ears = [e.result() for e in ears]
    f = F.f.copy(); at = (LO, h); say('parts')
    # the crest's front piece: its right flank runs back and outward from the front face's edge, a little under the rear piece's edge
    e = L['crest front face, R edge']; o = np.argsort(e[:, 1]); X = grid(h, lo, np.array([1., 11.8, 6.5])); y = X[..., 1]; xr, zr = (np.interp(y, e[o, 1], e[o, k]) for k in (0, 2)); print('front edge of the crest', e[::max(1, len(e)//4)].round(1).tolist())
    zb = np.interp(y, [6., 7.5, 9., 10.2], [4.4, 3.5, 2.25, 1.25]); flank = (X[..., 2]-zr-np.clip((xr-X[..., 0])/2.6, -1, 1.5)*(zb-.5-zr))*.85; cr[0] = smax(cr[0], flank, .15)
    web = smax(smax(cr[2]-.25, flank+.05, .2), cone(X, 'R', WEB['R'])+.05, .15); crest = smin(smin(smin(cr[0], cr[1], .15), web, .3), cr[3], .4)
    put(f, at, crest, lo, lambda a, b: smin(a, b, .7))
    for l, g, r in ears:
        soft = (.15+2.2*np.clip((-4.5-(l[0]+np.arange(g.shape[0])*h))/3.5, 0, 1))[:, None, None]
        put(f, at, r, l, lambda a, b: smin(a, b, .7)); put(f, at, g, l, lambda a, b: smin(a, b, soft[:a.shape[0]]))
    say('crest and ears')
    # hollow: the inside follows the outside, calmer (seen from behind)
    G = grid(h); x = G[..., 0]; wall = WALL_FRONT+(WALL_BACK-WALL_FRONT)*np.clip((-x-9)/5, 0, 1)+.35*np.clip(x, 0, 1)*np.clip(-5-G[..., 1], 0, 1); inner = nd.gaussian_filter(F.f, .3/h)+wall
    lip = np.load(f'{D}/lips.npz'); corner = [lip[f'lip {s} lower edge'][-1] for s in 'RL']; print('corners of the mouth', np.round(corner, 1).tolist())
    for c in corner: inner += 1.3*np.exp(-((G-c)**2).sum(-1)/1.9**2)          # the flesh of the mouth's corners is solid, as far as the front shows it
    # eyes
    for s in 'RL':
        c, n, p = eye(s, h, L, None); l = LO+np.round((c-2.2-LO)/h)*h; X = grid(h, l, l+4.4); r = np.sqrt(np.maximum(((X-c)**2).sum(-1)-((X-c)@n)**2, 0)); u = (X-c)@n
        ring = cKDTree(p-n*.13).query(X)[0]-(.2 if s == 'R' else .22); R0 = np.linalg.norm(p-c, axis=1).mean(); foot = smax(r-R0-.05, np.maximum(u+.1, -u-1.2), .15)
        g = smin(ring, foot, .12); ball = np.linalg.norm(X-(c-n*.62), axis=-1)-.86; dish = np.linalg.norm(X-(c+n*.50), axis=-1)-.72
        g = smin(g, ball, .04) if s == 'R' else smax(g, -dish, .08); put(f, at, g, l, lambda a, b: smin(a, b, .15)); print('eye', s, 'middle', c.round(2), 'ring', R0.round(2))
    # mouth
    l = LO+np.round((np.array([-1., -7.5, -7.5])-LO)/h)*h; X = grid(h, l, np.array([10.2, -1.5, 7.5])); mo = smax(cone(X, 'F', MOUTH['F']), (lambda k: cone(X, 'R', MOUTH['R'])*k+cone(X, 'L', MOUTH['L'])*(1-k))(1/(1+np.exp(-X[..., 2]/.5))), .15)
    # from the lower lip's edge the metal slopes inward to the dark opening; only that opening goes through into the hollow
    e = np.concatenate([lip['jaw R edge'], lip['jaw L edge']]); e = e[np.argsort(e[:, 2])]; edge = nd.gaussian_filter1d(np.interp(np.linspace(-9, 9, 181), e[:, 2], e[:, 0]), 4); edge = np.interp(X[..., 2], np.linspace(-9, 9, 181), edge)
    low = cone(X, 'F', LOW); slope = (edge-.1+1.1*np.minimum(low, 0)-X[..., 0])/1.5
    mo = smin(smax(mo, slope, .1), smax(smax(cone(X, 'F', HOLE), cone(X, 'F', MOUTH['F']), .1), smax(-1-X[..., 0], X[..., 0]-edge+.3, .2), .2), .3); mo = nd.gaussian_filter(mo, .1/h); say('mouth')
    # the inner lip and the mouth's corners are metal: the hollow stops behind them (how thick they are is a guess, about .8 mm)
    hole, around, floor = cone(X, 'F', HOLE), cone(X, 'F', MOUTH['F']), edge-.1+1.1*np.minimum(low, 0); flesh = smax(smax(around-.5, .05-hole, .2), smax(floor-.8-X[..., 0], X[..., 0]-floor-.6, .2), .2)
    cut = inner; put(cut, at, flesh, l, lambda a, b: smax(a, -b, .2)); put(cut, at, mo, l, lambda a, b: smin(a, b, .2))
    # the torn neck edge
    rim = np.concatenate([L['rim L'], L['rim R']]); mid = np.array([rim[:, 1].mean(), rim[:, 2].mean()]); a = np.arctan2(rim[:, 2]-mid[1], rim[:, 1]-mid[0]); o = np.argsort(a); ang = np.linspace(-np.pi, np.pi, 361)
    xr = np.interp(ang, a[o], rim[o, 0], period=2*np.pi); xr = nd.gaussian_filter1d(xr, 1.5, mode='wrap'); th = np.arctan2(G[..., 2]-mid[1], G[..., 1]-mid[0]); behind = np.interp(th.ravel(), ang, xr).reshape(th.shape)-x
    f = smax(smax(f, -cut, .06), behind, .06)
    # the tear in the rim on the left: a slit from the edge forward
    p0 = np.array(meet(C, MARKS['rim tear L'])[0]); T = np.clip((x-(p0[0]-1))/2.1, 0, 1); r0 = p0[1:]-mid; r0 /= np.linalg.norm(r0); u, w = G[..., 1]-p0[1], G[..., 2]-p0[2]; d = np.abs(u*r0[1]-w*r0[0]+.4*T)-.24*(1-T)+.02
    f = np.where(np.hypot(u, w) < 1.3, smax(f, -np.maximum(d, x-p0[0]-1.1), .05), f)
    # the metal's edge along both lips, a full round, so that the sheet does not run out to a knife edge
    J = np.load(f'{D}/lips.npz')
    for n, r in (('jaw R edge', .3), ('jaw L edge', .3), ('lip R lower edge', .2), ('lip L lower edge', .2)):
        q = J[n]; a = np.maximum(((q.min(0)-1-LO)/h).astype(int), 0); b = np.minimum(((q.max(0)+1-LO)/h).astype(int), f.shape); s = tuple(slice(i, j) for i, j in zip(a, b)); d, i = cKDTree(q).query(G[s].reshape(-1, 3), workers=-1); d = (d-(r*np.clip((1-i/len(q))/.25, 0, 1)-.3*np.clip(1-(1-i/len(q))/.12, 0, 1))).reshape(G[s].shape[:3]); f[s] = smin(f[s], d, .3)
    say('hollow')
    # the bar, bent up toward the head's right side; how far behind the rim it sits is a guess
    bx = -16.6; way = []
    for px in [(1526, 1746), (1817, 1711), (2099, 1670), (2382, 1589), (2668, 1479)]: o_, d = C['B'].rays(np.array(px, float)); way.append(o_+d*((bx-o_[0])/d[0]))
    way = np.array(way); way = np.stack([np.interp(np.linspace(0, 4, 400), range(5), w) for w in way.T], 1); way = nd.gaussian_filter1d(way, 30, axis=0, mode='nearest')
    s = tuple(slice(max(int((a-1.2-o)/h), 0), int((b+1.2-o)/h)) for a, b, o in zip(way.min(0), way.max(0), LO)); bar = cKDTree(way).query(G[s].reshape(-1, 3), workers=-1)[0].reshape(G[s].shape[:3])-.85; whole = np.full(f.shape, 9., np.float32); whole[s] = smax(bar, F.f[s]+.08, .05); say('bar')
    return Field(f.astype(np.float32), h), Field(whole, h)
def largest(F):
    l, n = nd.label(F.f < 0); z = np.bincount(l.ravel())[1:]; print('loose pieces', n, sorted(z.tolist())[::-1][:5]); k = 1+z.argmax(); f = np.where((F.f < 0) & (l != k), .5*F.step, F.f)
    l, n = nd.label(f >= 0); z = np.bincount(l.ravel())[1:]; shut = (f >= 0) & (l != 1+z.argmax()); print('air shut in, cells', int(shut.sum())); assert shut.sum() < 50, 'a real hollow is shut in'; f[shut] = -.5*F.step
    return Field(np.where(np.abs(f) < 1e-4, 1e-4, f).astype(np.float32), F.step, F.lo)      # no value at zero: it makes slivers in the skin
if __name__ == '__main__':
    D = sys.argv[1]; head, bar = (largest(b) for b in join(D, float(sys.argv[2]) if len(sys.argv) > 2 else .125)); F = Field(np.minimum(head.f, bar.f), head.step, head.lo)
    for n, b in dict(head=head, bar=bar, clay=F).items(): np.savez(f'{D}/{n}.npz', f=b.f, step=b.step, lo=b.lo)      # clay = both together, for the pictures
    from look1 import four; four(F, .5).save(f'{D}/look.jpg')
