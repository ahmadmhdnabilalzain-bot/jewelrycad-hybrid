"""The left feathers' ridges measured: angle between the two flat sides (a line fitted to each, .05 to .2 mm from the ridge) and the rounding.   facets.py <clay.npz>      With a second clay: what else moved."""
import sys, numpy as np
from places import C
from see import cast
from sculpt import load
import left
F = load(sys.argv[1]); cam = C['L']; k = 1/3
def hit(q): X = cast(F, cam, (q[0]-1, q[1]-1, q[0]+1, q[1]+1), 1)[1].reshape(-1, 3); return np.nanmean(X, 0)
for n, (a, _, c, _) in enumerate(left.FEATHERS, 1):
    out = []
    for s in (.35, .5, .65):
        a_ = np.array(a, float); u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a_, axis=0), axis=1))]; at = lambda t: np.array([np.interp(t*u[-1], u, v) for v in a_.T]); p, t = hit(at(s)), hit(at(s+.05))-hit(at(s-.05)); t /= np.linalg.norm(t); N = F.normal(p[None], .3)[0]; N -= (N@t)*t; N /= np.linalg.norm(N); w = np.cross(N, t); x = np.arange(-.45, .451, .01); z = np.arange(.45, -.6, -.005)
        v = F((p+x[:, None, None]*w+z[None, :, None]*N).reshape(-1, 3)).reshape(len(x), len(z)); h = z[(v < 0).argmax(1)]; m = np.abs(x) < .2; i = np.where(m)[0][h[m].argmax()]; best = 180.
        for j in range(i-12, i+13):
            l, r = (x > x[j]-.2) & (x < x[j]-.05), (x < x[j]+.2) & (x > x[j]+.05)
            if l.sum() > 8 and r.sum() > 8: best = min(best, 180-np.degrees(np.arctan(np.polyfit(x[l], h[l], 1)[0])-np.arctan(np.polyfit(x[r], h[r], 1)[0])))
        out.append(round(float(best)))
    print('feather', n, 'ridge angle at 35, 50, 65 %:', out)
if len(sys.argv) > 2:
    G = load(sys.argv[2]); g = np.stack(np.meshgrid(*[np.arange(F.lo[i]+.3, F.lo[i]+F.step*(F.f.shape[i]-1)-.3, .1) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); a, b = F(g), G(g); near = np.minimum(np.abs(a), np.abs(b)) < .07; d = np.abs(a-b)[near]; p = g[near]
    from matplotlib.path import Path; own = np.zeros(len(p), bool)
    for q in (left.LEFT, left.EYE): own |= Path(q.outline).contains_points(C[q.view].project(p)[0][:, :2])
    for name, m in (('outside the two left patches', ~own), ('head\'s right half, z > .5', p[:, 2] > .5), ('middle and left', p[:, 2] <= .5)): print(name, 'moved over .1 mm: %d of %d places, most %.2f' % ((d[m] > .1).sum(), m.sum(), d[m].max())); q = p[m][d[m] > .1]; print('  box', q.min(0).round(1).tolist() if len(q) else '', q.max(0).round(1).tolist() if len(q) else '')
