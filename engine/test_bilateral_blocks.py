"""finish.bilateral in blocks (#312): the same normals as the whole-array filter, whatever the block size."""
import numpy as np
import trimesh
from scipy.sparse import csr_matrix

import finish as Fi


def reference(mesh, Nf0, iters, sigma_r):
    """The filter as it was before the blocks: every pair's weights as whole int64 / float arrays."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    _, A = Fi._normals(V0, F)
    C = V0[F].mean(1)
    m = len(F)
    inc = csr_matrix((np.ones(3 * m, np.float32), (np.repeat(np.arange(m), 3), F.ravel())), shape=(m, len(V0)))
    ff = (inc @ inc.T).tocoo()
    r, c = ff.row.astype(np.int64), ff.col.astype(np.int64)
    sigma_s = float(np.linalg.norm(C[r] - C[c], axis=1).mean()) * 1.2
    ws = (A[c] * np.exp(-np.sum((C[r] - C[c]) ** 2, 1) / (2 * sigma_s ** 2))).astype(np.float32)
    W = csr_matrix((ws, (r, c)), shape=(m, m))
    order = np.lexsort((c, r))
    r, c, ws = r[order], c[order], ws[order]
    W.sort_indices()
    Nf = np.asarray(Nf0, np.float32)
    for _ in range(iters):
        W.data = ws * np.exp(-np.sum((Nf[r] - Nf[c]) ** 2, 1) / (2 * sigma_r ** 2))
        Nf = Fi._unit(W @ Nf).astype(np.float32)
    return Nf.astype(float), sigma_s


s = trimesh.creation.icosphere(subdivisions=4, radius=3.0)
s = trimesh.Trimesh(s.vertices + 0.02 * np.random.default_rng(1).normal(size=s.vertices.shape), s.faces,
                    process=False)
N0 = np.asarray(s.face_normals)
ref, sig_ref = reference(s, N0, 6, 0.25)
for chunk in (Fi.PAIR_CHUNK, 1000, 7):                    # one block, many blocks, a block size that splits rows
    Fi.PAIR_CHUNK = chunk
    got, sig = Fi.bilateral(s, N0, 6, 0.25)
    assert abs(sig - sig_ref) < 1e-9 * sig_ref, (chunk, sig, sig_ref)
    assert np.abs(got - ref).max() < 1e-6, (chunk, np.abs(got - ref).max())
# the pair structure: self included, symmetric, sorted, int32 indices
W = Fi._face_adjacency_vertex(np.asarray(s.faces), len(s.vertices))
assert W.indices.dtype == np.int32 and W.has_sorted_indices and (W != W.T).nnz == 0
assert all(i in W.indices[W.indptr[i]:W.indptr[i + 1]] for i in range(0, len(s.faces), 97))
print('test_bilateral_blocks OK')
