"""Planes that end in an edge. Ridges out of a clay field are swells; a hammer leaves flat faces that meet in an arris.
The skin's directions are gathered (each point takes the mean direction of those near it that already point nearly the same way, many times over) until faces are flat and the turn between two is sudden; then the skin is moved along itself, at most MOST mm, to fit them.
Every form keeps its place; only its cut changes. detail.work lays the moves into the finest field. Thin forms (fan, lips, eye rings, ear rims, ruff) fray under it and are left out."""
import numpy as np
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes
NEAR, ALIKE, ROUNDS, MOST = .3, .4, 12, .1      # mm; how unlike (length between two unit directions) may still be one face
def gather(F, near=NEAR, alike=ALIKE, rounds=ROUNDS, most=MOST, k=48, moves=50):
    v = marching_cubes(np.pad(F.f, 1, constant_values=1.), 0.)[0]; p = ((v-1)*F.step+F.lo).astype(np.float32); e = F.step
    n = np.stack([F(p+e*np.eye(3)[i])-F(p-e*np.eye(3)[i]) for i in range(3)], 1); n = (n/np.linalg.norm(n, axis=1, keepdims=True)).astype(np.float32); out = n.copy()
    d, j = cKDTree(p).query(p, k=k, distance_upper_bound=2*near, workers=-1); bad = ~np.isfinite(d); j[bad] = 0; ws = np.where(bad, 0, np.exp(-(d/near)**2)).astype(np.float32); ws *= (np.einsum('abc,ac->ab', n[j], n) > .2)
    for _ in range(rounds):
        new = np.empty_like(n)
        for a in range(0, len(p), 100000):
            m = n[j[a:a+100000]]; w = ws[a:a+100000]*np.exp(-((m-n[a:a+100000, None])**2).sum(2)/alike**2); q = (w[..., None]*m).sum(1); new[a:a+100000] = q/np.linalg.norm(q, axis=1, keepdims=True)
        n = new
    j2, w2 = j[:, 1:14], (ws[:, 1:14] > 0).astype(np.float32); w2 /= np.maximum(w2.sum(1, keepdims=True), 1); up = np.zeros(len(p), np.float32)
    for _ in range(moves):      # each point goes to where its neighbours' faces pass through it
        q = p+out*up[:, None]; t = q[j2]-q[:, None]; m = n[j2]; along = (m*out[:, None]).sum(2); want = ((t*m).sum(2)*np.sign(along)*w2).sum(1); up = np.clip(up+.6*want-.01*up, -most, most)
    for _ in range(5): up = .4*up+.6*(up[j2]*w2).sum(1)      # the last jitter from point to point
    return p, up
def brows(F):
    """Where a brow's sharp foot comes down beside the saddle: it came out as a row of beads."""
    from places import C; from see import cast; q = [(1925,1130),(1948,1185),(1960,1240),(1972,1295),(2216,1100),(2204,1160),(2206,1225),(2222,1290)]
    return np.array([np.nanmean(cast(F, C['F'], (x-1, y-1, x+1, y+1), 1)[1].reshape(-1, 3), 0) for x, y in q])
def moves(F):
    from places import lines, C; from lines import S; from detail import locks_ways
    p, up = gather(F); L = lines(list(S)); thin = [(q[1], r) for n, q in L.items() for r in [dict(ring=.45, lip=.45, jaw=.4, ear=.5, rim=.7, cere=.3).get(n.split()[0])] if r]; w = np.ones(len(p), np.float32)
    for q, r in [*thin, (locks_ways(F), .55), (np.array([[4.8, -.3, -.7]]), 2.3), (brows(F), .4)]: q = q[np.isfinite(q[:, 0])]; w = np.minimum(w, np.clip((cKDTree(q).query(p)[0]-r)/.4, 0, 1))
    print('edges: %d places; moved, mm: middle %.3f, 95 %% %.3f, most %.3f; %d %% of the skin left as it is' % (len(p), np.median(np.abs(up*w)), np.percentile(np.abs(up*w), 95), np.abs(up*w).max(), 100*(w == 0).mean()), flush=True); return np.c_[p, up*w].astype(np.float32)
