"""Low-memory exact triangle diff of two binary STLs (memmap). usage: tri_diff.py a.stl b.stl out_prefix
Writes triangles only in b (added) and only in a (removed) as STL; prints counts and bounds."""
import sys

import numpy as np
import trimesh

dt = np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])


def load(p):
    with open(p, 'rb') as f:
        head = f.read(84)
    n = int(np.frombuffer(head[80:84], '<u4')[0])
    return np.memmap(p, dtype=dt, mode='r', offset=84, shape=(n,))


A, B = load(sys.argv[1]), load(sys.argv[2])
print('tris', len(A), len(B))
va = np.ascontiguousarray(A['v']).reshape(len(A), 9)
vb = np.ascontiguousarray(B['v']).reshape(len(B), 9)
ra = va.view(np.dtype((np.void, 36))).ravel()
rb = vb.view(np.dtype((np.void, 36))).ravel()
inA = np.isin(rb, ra)
inB = np.isin(ra, rb)
print('B tris also in A', inA.sum(), 'added', (~inA).sum(), '| A tris removed', (~inB).sum())
for name, sel, v in (('added', ~inA, vb), ('removed', ~inB, va)):
    if sel.sum() == 0:
        continue
    tri = v[sel].reshape(-1, 3, 3).astype(np.float64)
    m = trimesh.Trimesh(**trimesh.triangles.to_kwargs(tri))
    m.export(f'{sys.argv[3]}_{name}.stl')
    print(name, 'bounds', m.bounds.round(3).tolist(), 'extents', m.extents.round(3))
print('A bounds', va.reshape(-1, 3).min(0), va.reshape(-1, 3).max(0))
print('B bounds', vb.reshape(-1, 3).min(0), vb.reshape(-1, 3).max(0))
