# what moved more than .1 mm since the points saved in the given file
import sys; sys.path.insert(0, '.')
import numpy as np, form
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components
a, b = np.load(sys.argv[1]), form.build(.15).mesh()[0]
d = cKDTree(a).query(b)[0]; q, e = b[d > .1], d[d > .1]
if not len(q): print('nothing moved more than .1'); sys.exit()
t = cKDTree(q); l = connected_components(t.sparse_distance_matrix(t, .5))[1]
for i in np.argsort(-np.bincount(l)):
    m = l == i
    if m.sum() > 3: print('moved', m.sum(), 'from', q[m].min(0).round(1), 'to', q[m].max(0).round(1), 'worst %.2f' % e[m].max())
