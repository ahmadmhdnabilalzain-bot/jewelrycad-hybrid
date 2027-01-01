"""What else moved between two clays, outside the left side's own patches.   facets.py <clay.npz> <other.npz>"""
import sys, numpy as np
from places import C
from sculpt import load
import left
F = load(sys.argv[1])
G = load(sys.argv[2]); g = np.stack(np.meshgrid(*[np.arange(F.lo[i]+.3, F.lo[i]+F.step*(F.f.shape[i]-1)-.3, .1) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); a, b = F(g), G(g); near = np.minimum(np.abs(a), np.abs(b)) < .07; d = np.abs(a-b)[near]; p = g[near]
from matplotlib.path import Path; own = np.zeros(len(p), bool)
for q in (left.LEFT, left.EYE): own |= Path(q.outline).contains_points(C[q.view].project(p)[0][:, :2])
for name, m in (('outside the two left patches', ~own), ('head\'s right half, z > .5', p[:, 2] > .5), ('middle and left', p[:, 2] <= .5)): print(name, 'moved over .1 mm: %d of %d places, most %.2f' % ((d[m] > .1).sum(), m.sum(), d[m].max())); q = p[m][d[m] > .1]; print('  box', q.min(0).round(1).tolist() if len(q) else '', q.max(0).round(1).tolist() if len(q) else '')
