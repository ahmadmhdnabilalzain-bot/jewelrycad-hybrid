"""House-level finish on the regions that keep the Tripo mesh (#197; ledger #52/#54: the Van Cleef & Arpels bar).

The standard parts (heads, halos, pavé, shanks) are rebuilt as clean CAD (#194). What stays Tripo-sculpted (figures,
mermaids, panthers, dragons, organic forms) shows Tripo's skin: a lumpy surface, soft blob detail, a lopsided figure
and uneven beads. A house master finishes that metal by hand: polishes the plain metal to a mirror without rounding
its edges, re-cuts the edges, ridges, scales and hair, makes a symmetric piece exactly symmetric and evens out the
beads. `apply` does the same, in this order, every step measured by `engine/finish_surface.py` (and the result by the launch gate's `engine/finish_surface.py`, #196):

1. **Mirror polish** (`polish`): a rolling-guidance normal field at GUIDE_MM (0.3 mm; Zhang et al. 2014 on
   normals) removes the AI's wobble and its terracing (small, low-contrast steps 0.3–0.5 mm apart that a plain
   feature-preserving filter would keep as "edges"), while an intended edge, a large turn that persists at that
   scale, comes back sharp; a short bilateral pass over each face's own neighbours (Zheng et al. 2011), then the
   vertices follow the normals (Sun et al. 2007). Each vertex moves at most POLISH_CAP.
2. **Crisp detail** (`sharpen`, `unsharp`): where a face's neighbourhood is two flanks joined by a soft transition
   (`two_flanks`: 2-means of the normals, within/total dispersion < EDGE_RATIO) the face takes its flank's normal
   and the vertices rebuild the crease; then a normal-domain unsharp mask on the feature regions (edges, ridges,
   scale rims, fins, hair strands, feathers: a turn > finish_surface.FEATURE_DEG within 0.2 mm) concentrates each
   turn where it is steepest. Uniform curvature (a cheek, a round body) has neither two flanks nor a curvature
   peak and is left as polished, so nothing is faceted. Features ≥ 0.25 mm are kept and re-cut; each vertex moves
   at most SHARPEN_CAP.
3. **Even repeated elements** (`regularise`): beads, milgrain and domed scales found by finish_surface (bumps on a
   robust local base, one size family, in rows or fields) are rebuilt to one diameter and height (the median, as a
   spherical cap) and, along each row, to an even pitch between the row's ends.
4. **Volume**: smoothing shrinks a convex skin slightly; a uniform normal offset restores the input volume, so every
   section keeps its gauge (CONVENTIONS §4 floors).
5. **Exact symmetry** (`exact_mirror`): when the design reads `mirror` and the mesh agrees (symmetry.should_symmetrize),
   the better-finished half is mirrored onto the other (symmetry.mirror_half: exact) and kept only if
   symmetry.harm says it took nothing away.
6. **Guards**: watertight, volume within MAX_VOLUME_CHANGE, no vertex beyond its cap, and (check_castability)
   castability.analyse no worse than the input; otherwise the step that broke it is dropped and the input kept.

    out, rep = finish.apply(mesh, spec)        # spec: a DesignSpec or a dict (symmetry, piece_type, protect)

`spec.protect` (or kwarg `protect`): a face mask, or a mesh of the CAD parts already rebuilt, whose faces are left
untouched (so the hook can run after #194's rebuild). All lengths are mm.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import trimesh
from scipy.sparse import csr_matrix
from scipy.spatial import cKDTree

import detail_metrics as D
import finish_surface as FM

POLISH_CAP = 0.08         # mm: Tripo's wobble and terraces: 3–8 µm RMS, steps up to ~0.08 (bench panther, CB05)
SHARPEN_CAP = 0.12        # mm: a soft Tripo edge sits up to ~0.1 mm inside the crisp corner it stands for
REGULARISE_CAP = 0.30     # mm: a bead moved to an even pitch, a bump raised or lowered to the family's height
MAX_VOLUME_CHANGE = 0.01  # after the volume restore: anything more means a step took metal away
MIN_EDGE_MM = 0.02        # subdivide no finer
MAX_EDGE_MM = 0.06        # coarser meshes are subdivided first, so a 0.25 mm feature spans ≥ 4 edges
THREADS = int(os.environ.get("FINISH_THREADS", "0")) or os.cpu_count() or 1   # chunk loops run on this many threads


def _pmap(fn, items):
    """[fn(x) for x in items], on THREADS threads. numpy's kernels and cKDTree release the GIL, and each chunk is
    computed by exactly the arithmetic it had alone, so the result is bit-identical to the plain loop; only the
    chunks' temporaries are THREADS-fold (the chunk loops were single-core numpy on a 4-core runner, #312)."""
    items = list(items)
    if THREADS <= 1 or len(items) < 2:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(min(THREADS, len(items))) as ex:
        return list(ex.map(fn, items))


# --- spec ---------------------------------------------------------------------------------------------------------

def _get(spec, key, default=None):
    if spec is None:
        return default
    if isinstance(spec, dict):
        return spec.get(key, default)
    return getattr(spec, key, default)


REPEATED = ("milgrain", "granulation", "pave.bead_set", "texture.scale")  # what regularise evens (techniques ids)


def names_repeated(spec):
    """Does the reading name beads, milgrain, granulation or scales? None when there is no reading (a bare dict
    without `techniques`): then regularise runs, as before. A ring's seats, prongs and shoulders are what
    regularise found on H1 and H6, and refused (MAX_CLIPPED, MAX_FLIPPED) after ~1-2 min of element search (#312)."""
    tech = _get(spec, "techniques")
    if tech is None:
        return None
    return any(str(t) in REPEATED for t in tech)


def is_ring(spec) -> bool:
    """A ring (canonical frame: finger axis Y, head +Z) unless the spec names another piece."""
    if _get(spec, "ring") is not None:
        return bool(_get(spec, "ring"))
    piece = _get(spec, "piece")
    pt = _get(piece, "type") if piece is not None else _get(spec, "piece_type")
    return pt is None or str(pt).startswith("ring")


# --- mesh helpers -------------------------------------------------------------------------------------------------

def _face_adjacency_vertex(F: np.ndarray, n_v: int) -> csr_matrix:
    """Faces sharing at least one vertex (both directions, self included), as the sorted CSR structure of a
    float32 matrix; the row of entry e is np.repeat(arange, diff(indptr))."""
    m = len(F)
    inc = csr_matrix((np.ones(3 * m, np.float32), (np.repeat(np.arange(m, dtype=np.int32), 3), F.ravel())),
                     shape=(m, n_v))
    W = (inc @ inc.T).tocsr()
    W.sort_indices()
    return W


def _cross(a, b):
    """np.cross for (n, 3) rows, the same arithmetic without its axis shuffling: bit-identical, 5x faster (np.cross
    was 38 s of H6's finish, #312)."""
    out = np.empty_like(a)
    np.multiply(a[:, 1], b[:, 2], out=out[:, 0])
    out[:, 0] -= a[:, 2] * b[:, 1]
    np.multiply(a[:, 2], b[:, 0], out=out[:, 1])
    out[:, 1] -= a[:, 0] * b[:, 2]
    np.multiply(a[:, 0], b[:, 1], out=out[:, 2])
    out[:, 2] -= a[:, 1] * b[:, 0]
    return out


def _corners(V, F):
    """V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]: the same rows, gathered by np.take on contiguous index columns (5x faster
    than fancy indexing on F's strided columns; the gathers were most of _centres and _normals, #312)."""
    return tuple(np.take(V, np.ascontiguousarray(F[:, j]), axis=0) for j in range(3))


def _centres(V, F, corners=None):
    """V[F].mean(1), bit-identical (the same sum, then / 3) without the (m, 3, 3) gather: 3x faster."""
    a, b, c = corners or _corners(V, F)
    return (a + b + c) / 3


def _norm(X):
    """np.linalg.norm(X, axis=1) for (n, 3) rows: the same sum in the same order, bit-identical, ~7x faster (the
    norm inside _normals was most of its 50 s on H6's finish, #312)."""
    return np.sqrt(X[:, 0] * X[:, 0] + X[:, 1] * X[:, 1] + X[:, 2] * X[:, 2])


def _normals(V, F, corners=None):
    a, b, c = corners or _corners(V, F)
    n = _cross(b - a, c - a)
    a = _norm(n)
    return n / np.maximum(a, 1e-18)[:, None], 0.5 * a


def _weighted_mean(rows, cols, w, X, m):
    out = np.zeros((m, X.shape[1]))
    for k in range(X.shape[1]):
        out[:, k] = np.bincount(rows, w * X[cols, k], minlength=m)
    return out


def _unit(X):
    return X / np.maximum(_norm(X), 1e-18)[:, None]


def vertex_update(V, F, Nt, iters: int = 20, movable=None, normal_only: bool = False):
    """Move vertices so the faces take the target normals Nt (Sun et al. 2007): each vertex steps to the
    area-weighted mean of its projections onto the planes (centroid, target normal) of its faces (a sliver has no
    vote, so it cannot drag its vertices; normal_only: no in-plane motion at all), then `unfold` reverts any vertex
    whose faces flipped.

    Only the faces touching a movable vertex take part, and each iteration is one sparse product: the step
    Σ w (n·(c − v)) n is gathered as Σ w (n·c) n − (Σ w n nᵀ) v, so a vertex's sums come from per-face terms alone
    (H6's sharpen moves 5 % of the vertices; it used to iterate over all 1.6 M faces, #312)."""
    V0 = V
    V = V.copy()
    act = np.ones(len(F), bool) if movable is None else movable[F].any(1)
    if not act.any():
        return V
    verts, Fl = np.unique(F[act], return_inverse=True)
    Fl = Fl.reshape(-1, 3)
    Na = np.asarray(Nt, float)[act]
    m = len(Fl)
    S = csr_matrix((np.ones(3 * m), (Fl.ravel(), np.repeat(np.arange(m), 3))), shape=(len(verts), m))
    iu = ([0, 0, 0, 1, 1, 2], [0, 1, 2, 1, 2, 2])
    NN = Na[:, iu[0]] * Na[:, iu[1]]                  # the six terms of n nᵀ, fixed over the iterations
    mov = np.ones(len(verts), bool) if movable is None else movable[verts]
    Vl = V[verts]
    X = np.empty((m, 13))                             # per-face terms, filled in place each iteration
    Fc = [np.ascontiguousarray(Fl[:, j]) for j in range(3)]
    # face and vertex blocks, one per thread: every row's arithmetic is the plain loop's, bit for bit (#312)
    fblocks = FM._chunks(m, -(-m // THREADS))
    vblocks = FM._chunks(len(verts), -(-len(verts) // THREADS))
    Sb = [S[b] for b in vblocks]

    def faces(b):
        corners = tuple(np.take(Vl, f[b], axis=0) for f in Fc)
        C = _centres(None, None, corners)
        n, A = _normals(None, None, corners)
        Nb = Na[b]
        np.multiply((A * np.einsum("ij,ij->i", Nb, C))[:, None], Nb, out=X[b, 0:3])
        np.multiply(A[:, None], NN[b], out=X[b, 3:9])
        X[b, 9] = A
        np.multiply(A[:, None], n, out=X[b, 10:13])

    def step(j):
        b = vblocks[j]
        Y = Sb[j] @ X
        M = np.empty((len(Y), 3, 3))
        M[:, iu[0], iu[1]] = Y[:, 3:9]
        M[:, iu[1], iu[0]] = Y[:, 3:9]
        d = (Y[:, 0:3] - np.einsum("vij,vj->vi", M, Vl[b])) / np.maximum(Y[:, 9], 1e-18)[:, None]
        if normal_only:
            vn = _unit(Y[:, 10:13])
            d = np.einsum("ij,ij->i", d, vn)[:, None] * vn
        d[~mov[b]] = 0
        Vn[b] = Vl[b] + d
    for _ in range(iters):
        _pmap(faces, fblocks)
        Vn = np.empty_like(Vl)
        _pmap(step, range(len(vblocks)))
        Vl = Vn
    V[verts] = Vl
    return unfold(V0, V, F)


def unfold(V0, V, F, rounds: int = 6):
    """Revert, ring by ring, the vertices of faces whose normal turned by more than 90° from the input (a fold);
    faces that were degenerate in the input (no reliable normal) are not judged."""
    n0, a0 = _normals(V0, F)
    ok0 = a0 > 1e-10
    V = V.copy()
    for _ in range(rounds):
        n1, _ = _normals(V, F)
        bad = ok0 & (np.einsum("ij,ij->i", n0, n1) < 0)
        if not bad.any():
            break
        vb = np.unique(F[bad].ravel())
        V[vb] = V0[vb]
    return V


THIN_FRACTION = 0.05   # a thin wall (< THICK_MM) loses at most this fraction per skin, 10 % in all
THICK_MM = 0.6         # above this, metal may be shaved more freely: 0.03 + 0.25 × (wall − 0.6) per skin


def inward_limit(wall):
    """How far (mm) a vertex may move into the metal, from its local wall: ≤ 5 % per skin on thin walls (fins,
    wires, toes keep ≥ 90 % of their gauge), more on thick metal so a terrace crest can be shaved off."""
    w = np.where(np.isfinite(wall), wall, 10.0)
    return np.where(w < THICK_MM, THIN_FRACTION * w, THIN_FRACTION * THICK_MM + 0.25 * (w - THICK_MM))


def wall_thickness(mesh: trimesh.Trimesh, spacing: float = 0.03, lam: float = 2.0, seed: int = 5) -> np.ndarray:
    """Per-vertex local wall (mm): distance along the inward normal to the nearest opposite-facing skin, found in
    one 6-D KD query (position + lam × normal, so the query for −normal lands on the far side's samples). inf when
    no opposite skin is near (thick metal)."""
    P, PN, _ = FM.samples(mesh, spacing, seed)
    V, VN = np.asarray(mesh.vertices), np.asarray(mesh.vertex_normals)
    # sliding-midpoint splits: the same eight neighbours about six times sooner than a median-balanced tree, which cuts
    # through the flat sheets that surface samples make in six dimensions (most vertices have no skin near and search far)
    tree = cKDTree(np.hstack([P, lam * PN]), balanced_tree=False, compact_nodes=False)
    t = np.full(len(V), np.inf)

    def wall(c):
        _, idx = tree.query(np.hstack([V[c], -lam * VN[c]]), k=8, workers=-1)
        q = np.take(P, idx, axis=0)
        depth = np.einsum("nkj,nj->nk", V[c][:, None, :] - q, VN[c])   # how far behind the vertex the sample is
        lateral = np.linalg.norm((V[c][:, None, :] - q) - depth[..., None] * VN[c][:, None, :], axis=-1)
        opp = ((np.einsum("nkj,nj->nk", np.take(PN, idx, axis=0), VN[c]) < -0.5) & (depth > 0)
               & (lateral < np.maximum(0.5 * depth, 0.1)))
        t[c] = np.where(opp, depth, np.inf).min(1)
    _pmap(wall, FM._chunks(len(V), 50000))
    return t


def cap_displacement(V0, V, cap, normals=None, wall=None):
    """Limit each vertex's move to `cap`; with `wall` (wall_thickness) and the input vertex normals, the inward part
    of the move to `inward_limit(wall)`, so thin fins, wires and toes keep their gauge."""
    d = V - V0
    n = np.linalg.norm(d, axis=1)
    k = np.minimum(1.0, cap / np.maximum(n, 1e-18))
    d = d * k[:, None]
    if wall is not None and normals is not None:
        inward = -np.einsum("ij,ij->i", d, normals)
        over = np.maximum(inward - inward_limit(wall), 0)
        d = d + over[:, None] * normals
    return V0 + d, float(n.max(initial=0))


def subdivide_to(mesh: trimesh.Trimesh, max_edge: float = MAX_EDGE_MM, max_faces: int = 4_000_000):
    """Midpoint-subdivide (watertight-safe) until the mean edge is ≤ max_edge or the face budget is reached."""
    m = mesh
    rounds = 0
    while m.edges_unique_length.mean() > max_edge and 4 * len(m.faces) <= max_faces:
        v, f = trimesh.remesh.subdivide(m.vertices, m.faces)
        m = trimesh.Trimesh(v, f, process=False)
        rounds += 1
    return m, rounds


def split_faces(V: np.ndarray, F: np.ndarray, select: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One conforming midpoint round: every edge of a selected face is split at its midpoint, and every face then
    re-triangulates on its split edges (3 → 4 faces, 2 → 3, 1 → 2), so a neighbour that shares one split edge takes
    the same midpoint and the mesh stays watertight (red-green refinement). Unselected faces away from the
    selection are left exactly as they are."""
    E = np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1)          # (f, 3, 2): edge k joins corner k, k+1
    Es = np.sort(E.reshape(-1, 2), axis=1)
    uniq, inv = np.unique(Es, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3)
    split = np.zeros(len(uniq), bool)
    split[inv[select].ravel()] = True
    mid = -np.ones(len(uniq), np.int64)
    mid[split] = len(V) + np.arange(split.sum())
    V2 = np.vstack([V, 0.5 * (V[uniq[split, 0]] + V[uniq[split, 1]])])
    M = mid[inv]                                                              # (f, 3): midpoint of edge k, or -1
    s = M >= 0
    n = s.sum(1)
    out = [F[n == 0]]
    f3 = n == 3
    if f3.any():
        a, b, c = F[f3].T
        ab, bc, ca = M[f3].T
        out += [np.c_[a, ab, ca], np.c_[ab, b, bc], np.c_[ca, bc, c], np.c_[ab, bc, ca]]
    for cnt in (1, 2):
        sel = n == cnt
        if not sel.any():
            continue
        # rotate each face so its split pattern starts at corner 0: one split → edge 0; two → edges 0 and 1
        key = s[sel] if cnt == 1 else ~s[sel]
        r = np.argmax(key, axis=1) if cnt == 1 else (np.argmax(key, axis=1) + 1) % 3
        idx = (r[:, None] + np.arange(3)) % 3
        Fr = np.take_along_axis(F[sel], idx, 1)
        Mr = np.take_along_axis(M[sel], idx, 1)
        a, b, c = Fr.T
        if cnt == 1:                                                          # edge a-b split at m
            m = Mr[:, 0]
            out += [np.c_[a, m, c], np.c_[m, b, c]]
        else:                                                                 # a-b at m0, b-c at m1; c-a whole
            m0, m1 = Mr[:, 0], Mr[:, 1]
            out += [np.c_[m0, b, m1], np.c_[a, m0, m1], np.c_[a, m1, c]]
    return V2, np.vstack(out)


def refine_local(mesh: trimesh.Trimesh, max_edge: float = MAX_EDGE_MM, protect=None, max_faces: int = 4_000_000,
                 rounds: int = 3):
    """Like subdivide_to, but only where it is needed: subdivide_to's rule (refine while the mean edge is over
    max_edge) read on the unprotected faces alone (protect: a function of face centres, as protect_mask takes), and
    each round splits only the unprotected faces whose own mean edge is over max_edge. A finished job's CAD and its
    already-fine areas are not multiplied by 4 each round (job.step_finish, #312). A face's mean edge, not its
    longest: a boolean sliver keeps its shape under a midpoint split, and a longest-edge rule split H6's slivers for
    6 rounds (0.61 → 3.86 M faces, 11.7 GB). Conforming (split_faces), so a watertight mesh stays watertight."""
    V, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces, np.int64)
    done = 0
    for _ in range(rounds):
        L = np.linalg.norm(V[F[:, [1, 2, 0]]] - V[F], axis=2).mean(1)
        free = np.ones(len(F), bool) if protect is None else ~np.asarray(protect(_centres(V, F)), bool)
        if not free.any() or L[free].mean() <= max_edge:
            break
        sel = free & (L > max_edge)
        if len(F) + 3 * int(sel.sum()) > max_faces:
            break
        V, F = split_faces(V, F, sel)
        done += 1
    return trimesh.Trimesh(V, F, process=False), done


def protect_mask(mesh: trimesh.Trimesh, protect) -> np.ndarray:
    """Faces to leave untouched: a boolean face mask, a function of the face centres (evaluated on the subdivided
    mesh, so it stays exact however coarse the input; job.step_finish, #312), or every face within 0.02 mm of a given
    CAD mesh."""
    if protect is None:
        return np.zeros(len(mesh.faces), bool)
    if callable(protect) and not isinstance(protect, trimesh.Trimesh):
        return np.asarray(protect(np.asarray(mesh.triangles_center)), bool)
    if isinstance(protect, np.ndarray) and protect.dtype == bool and len(protect) == len(mesh.faces):
        return protect
    cad = protect if isinstance(protect, trimesh.Trimesh) else trimesh.util.concatenate(list(protect))
    pts, _ = trimesh.sample.sample_surface(cad, int(min(2_000_000, max(20000, cad.area / 0.02 ** 2))), seed=3)
    d, _ = cKDTree(pts).query(mesh.triangles_center, workers=-1)
    return d < 0.03


# --- 1. mirror polish ---------------------------------------------------------------------------------------------

GUIDE_MM = 0.3      # rolling-guidance scale: Tripo's terraces and wobble (steps 0.3–0.5 mm apart, a few degrees) go,
                    # an intended edge (a large turn that persists at this scale) and features ≥ 0.25 mm stay
GUIDE_SIGMA_R = 0.3  # range kernel on the guidance normals (chord; 0.3 ≈ 17°)


def guidance_normals(mesh: trimesh.Trimesh, scale: float = GUIDE_MM, sigma_r: float = GUIDE_SIGMA_R,
                     rolls: int = 4, spacing: float | None = None, seed: int = 0):
    """Rolling-guidance normal field (Zhang et al. 2014, on normals): a Gaussian-smoothed normal field at `scale`,
    then `rolls` joint-bilateral passes of the raw normals guided by it, so small low-contrast structure (the AI's
    wobble and terracing) is removed while large edges come back sharp. Computed on area-uniform samples, then
    each face takes the field at its nearest samples. Returns the face target normals."""
    spacing = spacing or scale / 4
    P, N, s = FM.samples(mesh, spacing, seed)
    tree = cKDTree(P)
    sig_s = scale / 2
    G = np.empty_like(N)
    chunks = FM._chunks(len(P), 20000)

    def first(c):
        d, idx, ok = FM._neighbours(tree, P[c], 64, scale)
        Ni = np.take(N, idx, axis=0)
        same = ok & (np.einsum("nkj,nj->nk", Ni, N[c]) > 0.0)
        ws = np.exp(-np.where(ok, d, 0) ** 2 / (2 * sig_s ** 2))
        w = np.where(same, ws, 0)
        G[c] = _unit((Ni * w[..., None]).sum(1) + 1e-12 * N[c])
        return idx, same, ws
    near = _pmap(first, chunks)   # each chunk's neighbours and spatial weights: the same for every roll (#312)
    for _ in range(rolls):
        G2 = np.empty_like(G)

        def roll(job):
            c, (idx, same, ws) = job
            wr = np.exp(-np.sum((np.take(G, idx, axis=0) - G[c][:, None, :]) ** 2, -1) / (2 * sigma_r ** 2))
            w = np.where(same, ws * wr, 0)
            G2[c] = _unit((np.take(N, idx, axis=0) * w[..., None]).sum(1) + 1e-12 * G[c])
        _pmap(roll, zip(chunks, near))
        G = G2
    near = None
    C = np.asarray(mesh.triangles_center)
    Nf = np.asarray(mesh.face_normals)
    d, idx = tree.query(C, k=4, workers=-1)
    Gi = np.take(G, idx, axis=0)
    w = np.exp(-d ** 2 / (2 * s ** 2)) * (np.einsum("nkj,nj->nk", Gi, Nf) > 0)
    T = (Gi * w[..., None]).sum(1)
    bad = np.linalg.norm(T, axis=1) < 1e-9
    T[bad] = Nf[bad]
    return _unit(T), {"scale_mm": scale, "sigma_r": sigma_r, "rolls": rolls, "samples": len(P)}


PAIR_CHUNK = 4_000_000   # face pairs per block in bilateral: the (pairs, 3) temporaries stay ~100 MB each


def bilateral(mesh: trimesh.Trimesh, Nf0, iters: int, sigma_r: float):
    """Bilateral normal filter over vertex-sharing neighbours (Zheng et al. 2011), starting from normals Nf0.
    The pair weights are written straight into the CSR data in blocks of PAIR_CHUNK pairs, with int32 indices:
    H1's 2.06 M finished faces have ~27 M pairs, and the int64 pair lists and whole-length temporaries made this
    the largest allocation of the finish (#312)."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    _, A = _normals(V0, F)
    C = _centres(V0, F)
    W = _face_adjacency_vertex(F, len(V0))
    r = np.repeat(np.arange(len(F), dtype=np.int32), np.diff(W.indptr))
    c = W.indices
    blocks = [slice(i, min(i + PAIR_CHUNK, len(c))) for i in range(0, len(c), PAIR_CHUNK)]
    sigma_s = sum(float(np.linalg.norm(C[r[b]] - C[c[b]], axis=1).sum()) for b in blocks) / max(len(c), 1) * 1.2
    ws = np.empty(len(c), np.float32)
    for b in blocks:
        ws[b] = A[c[b]] * np.exp(-np.sum((C[r[b]] - C[c[b]]) ** 2, 1) / (2 * sigma_s ** 2))
    # one row block of W per thread, each writing its own weights (scipy may copy a block built on views of W's
    # arrays, so the weights go into the block's own data); sub-blocks keep the temporaries at PAIR_CHUNK (#312)
    Wr = []
    for q in FM._chunks(len(F), -(-len(F) // THREADS)):
        e0, e1 = W.indptr[q.start], W.indptr[q.stop]
        Wr.append((e0, csr_matrix((np.empty(e1 - e0, np.float32), W.indices[e0:e1], W.indptr[q.start:q.stop + 1] - e0),
                                  shape=(q.stop - q.start, len(F)))))
    W = None
    sub = max(PAIR_CHUNK // THREADS, 1)
    Nf = np.asarray(Nf0, np.float32)

    def block(job):
        e0, w = job
        for b in FM._chunks(len(w.data), sub):
            g = slice(e0 + b.start, e0 + b.stop)
            w.data[b] = ws[g] * np.exp(-np.sum((Nf[r[g]] - Nf[c[g]]) ** 2, 1) / (2 * sigma_r ** 2))
        return w @ Nf
    for _ in range(iters):
        Nf = _unit(np.vstack(_pmap(block, Wr))).astype(np.float32)
    return Nf.astype(float), sigma_s


def polish(mesh: trimesh.Trimesh, scale: float = GUIDE_MM, iters: int = 10, sigma_r: float = 0.25,
           frozen=None, cap: float = POLISH_CAP, wall=None):
    """Mirror polish: rolling-guidance target normals at `scale`, a short bilateral pass over the faces' own
    neighbours, then the vertex update; every vertex within `cap`."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    N = np.asarray(mesh.face_normals)
    G, grep = guidance_normals(mesh, scale)
    Nf, sigma_s = bilateral(mesh, G, iters, sigma_r)
    if frozen is not None:
        Nf[frozen] = N[frozen]
    movable = None if frozen is None else ~np.isin(np.arange(len(V0)), F[frozen].ravel())
    V = vertex_update(V0, F, Nf, 40, movable)
    V, dmax = cap_displacement(V0, V, cap, np.asarray(mesh.vertex_normals), wall)
    out = trimesh.Trimesh(V, F, process=False)
    return out, {"guidance": grep, "iters": iters, "sigma_r": sigma_r, "sigma_s_mm": round(sigma_s, 4),
                 "max_move_mm": round(min(dmax, cap), 4),
                 "mean_move_mm": round(float(np.linalg.norm(V - V0, axis=1).mean()), 5)}


# --- 2. crisp detail ----------------------------------------------------------------------------------------------

def _k_for(mesh: trimesh.Trimesh, radius: float, cap: int = 160) -> int:
    """Neighbour count that covers `radius` at this mesh's face density (k-nearest alone would shrink the radius on
    a fine mesh)."""
    return int(np.clip(1.3 * np.pi * radius ** 2 / max(float(mesh.area_faces.mean()), 1e-12), 16, cap))


def feature_faces(mesh: trimesh.Trimesh, radius: float = 0.2, deg: float = FM.FEATURE_DEG) -> np.ndarray:
    """Faces whose normals turn more than `deg` within `radius` (same skin): edges, ridges, rims, strands. Measured
    on area-uniform samples (radius / 6 apart), so the radius does not depend on the tessellation."""
    P, PN, _ = FM.samples(mesh, radius / 6)
    tree = cKDTree(P)
    sp = np.empty(len(P))

    def spread(s):
        _, idx, ok = FM._neighbours(tree, P[s], 128, radius)
        sp[s] = FM._spread(PN[s], PN, idx, ok)
    _pmap(spread, FM._chunks(len(P), 20000))
    _, near = tree.query(np.asarray(mesh.triangles_center), k=3, workers=-1)
    return (sp[near] > deg).any(1)


def two_flanks(N, A, idx, ok, iters: int = 4):
    """Per face: 2-means of its neighbours' normals (area-weighted, same skin). Returns the two flank normals, the
    edge ratio (within-cluster dispersion / total dispersion: ≈ 0.25 on a uniformly curved surface, → 0 on a soft
    edge between two flat flanks) and the angle between the flanks (deg). The dot products are batched matmuls,
    each computed once (einsum over (m, k, 3) was a third of H6's finish, #312)."""
    n = np.take(N, idx, axis=0)                       # (m, k, 3)
    m_ = np.arange(len(n))

    def dot(c):                                       # (m, k): every neighbour's normal against c (m, 3)
        return np.matmul(n, c[:, :, None])[..., 0]

    def wsum(w):                                      # (m, 3): Σ_k w n
        return np.matmul(w[:, None, :], n)[:, 0]
    same = ok & (dot(N[idx[:, 0]]) > 0.0)
    w = np.where(same, np.take(A, idx), 0.0)
    W = np.maximum(w.sum(1), 1e-18)
    mean = _unit(wsum(w))
    dm = dot(mean)
    tot = (w * (1 - dm)).sum(1) / W
    c1 = n[m_, np.argmin(np.where(same, dm, 2.0), 1)]
    d1 = dot(c1)
    c2 = n[m_, np.argmin(np.where(same, d1, 2.0), 1)]
    d2 = dot(c2)
    for _ in range(iters):
        to1 = d1 >= d2
        c1 = _unit(wsum(w * to1) + 1e-12 * c1)
        c2 = _unit(wsum(w * ~to1) + 1e-12 * c2)
        d1, d2 = dot(c1), dot(c2)
    to1 = d1 >= d2
    within = (w * (1 - np.where(to1, d1, d2))).sum(1) / W
    ang = np.degrees(np.arccos(np.clip(np.einsum("mj,mj->m", c1, c2), -1, 1)))
    return c1, c2, within / np.maximum(tot, 1e-12), ang


EDGE_RATIO = 0.18   # 2-means within/total dispersion below this = a soft edge (uniform curvature reads ≈ 0.25)
EDGE_DEG = 25.0     # flanks at least this far apart


def sharpen(mesh: trimesh.Trimesh, radius: float = 0.2, k: int | None = None, ratio: float = EDGE_RATIO,
            min_deg: float = EDGE_DEG, frozen=None, cap: float = SHARPEN_CAP, passes: int = 2, wall=None):
    """Re-cut soft edges and ridges: where a face's neighbourhood is two flat flanks joined by a soft transition
    (`two_flanks`), the face takes the normal of its nearer flank; the vertex update then rebuilds the crease.
    Uniformly curved metal (a cheek, a round body) has no two flanks and is left as polished."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    V = V0.copy()
    total = 0
    k = k or _k_for(mesh, radius)
    for _ in range(passes):
        N, A = _normals(V, F)
        C = _centres(V, F)
        tree = cKDTree(C)
        Nt = N.copy()
        snap = np.zeros(len(F), bool)
        cand = np.flatnonzero(feature_faces(trimesh.Trimesh(V, F, process=False), radius, min_deg))
        if frozen is not None:
            cand = cand[~frozen[cand]]

        def flanks(s):   # chunks write disjoint faces of Nt and snap
            fi = cand[s]
            d, idx = tree.query(C[fi], k=k, distance_upper_bound=radius, workers=-1)
            ok = np.isfinite(d)
            idx = np.where(ok, idx, fi[:, None])
            c1, c2, r, ang = two_flanks(N, A, idx, ok)
            edge = (r < ratio) & (ang > min_deg)
            near1 = np.einsum("mj,mj->m", N[fi], c1) >= np.einsum("mj,mj->m", N[fi], c2)
            Nt[fi[edge]] = np.where(near1[edge, None], c1[edge], c2[edge])
            snap[fi[edge]] = True
        _pmap(flanks, FM._chunks(len(cand), 20000))
        movable = np.zeros(len(V), bool)
        movable[F[snap].ravel()] = True
        if frozen is not None:
            movable[F[frozen].ravel()] = False
        V = vertex_update(V, F, Nt, 25, movable)
        total = max(total, int(snap.sum()))
    V, dmax = cap_displacement(V0, V, cap, np.asarray(mesh.vertex_normals), wall)
    moved = np.linalg.norm(V - V0, axis=1) > 1e-6
    return trimesh.Trimesh(V, F, process=False), {
        "edge_faces": total, "edge_frac": round(total / len(F), 4), "radius_mm": radius, "passes": passes,
        "max_move_mm": round(min(dmax, cap), 4),
        "mean_move_mm": round(float(np.linalg.norm(V - V0, axis=1)[moved].mean()) if moved.any() else 0.0, 5)}


def unsharp(mesh: trimesh.Trimesh, scale: float = 0.15, amount: float = 1.5, radius: float = 0.2, base: float = 0.06,
            frozen=None, cap: float = SHARPEN_CAP, spacing: float = 0.03, seed: int = 0, passes: int = 2,
            wall=None):
    """Normal-domain unsharp mask on feature regions: n_b + amount·(n_b − n̄_scale), with n_b the normal averaged
    over `base` (so leftover speckle is not amplified), so the turn of a soft edge or ridge concentrates where it is
    steepest (a carved, crisp line) and the flanks flatten; then the vertex update."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    m = mesh
    for p in range(passes):
        N = np.asarray(m.face_normals)
        C = np.asarray(m.triangles_center)
        feat = feature_faces(m, radius)
        if frozen is not None:
            feat &= ~frozen
        P, PN, s = FM.samples(m, spacing, seed + p)
        tree = cKDTree(P)
        fi = np.flatnonzero(feat)
        Nt = N.copy()

        def mask(c):   # chunks write disjoint faces of Nt
            f = fi[c]
            d, idx, ok = FM._neighbours(tree, C[f], 96, scale)
            Pn = np.take(PN, idx, axis=0)             # (n, k, 3); the sums below are batched matmuls (#312)
            same = ok & (np.matmul(Pn, N[f][:, :, None])[..., 0] > 0.0)
            w = np.where(same, np.exp(-np.where(ok, d, 0) ** 2 / (2 * (scale / 2) ** 2)), 0)
            mean = _unit(np.matmul(w[:, None, :], Pn)[:, 0] + 1e-12 * N[f])
            wb = np.where(same & (np.where(ok, d, np.inf) <= base), 1.0, 0.0)
            nb = _unit(np.matmul(wb[:, None, :], Pn)[:, 0] + 1e-6 * N[f])
            Nt[f] = _unit(nb + amount * (nb - mean))
        _pmap(mask, FM._chunks(len(fi), 20000))
        movable = np.zeros(len(V0), bool)
        movable[F[feat].ravel()] = True
        if frozen is not None:
            movable[F[frozen].ravel()] = False
        V = vertex_update(np.asarray(m.vertices, float), F, Nt, 25, movable)
        V, dmax = cap_displacement(V0, V, cap, np.asarray(mesh.vertex_normals), wall)
        m = trimesh.Trimesh(V, F, process=False)
    return m, {"feature_faces": int(feat.sum()), "scale_mm": scale, "amount": amount, "passes": passes,
               "max_move_mm": round(min(dmax, cap), 4)}


# --- 3. even repeated elements ------------------------------------------------------------------------------------

def _cap_profile(r, D, H):
    """Spherical cap of base diameter D and height H, evaluated at radius r (0 outside)."""
    R = (D * D / 4 + H * H) / (2 * H)
    return np.where(r <= D / 2, np.sqrt(np.maximum(R * R - r * r, 0)) - (R - H), 0.0)


MAX_DOME = 0.6                       # a bead, milgrain grain or domed scale is a dome; taller is a toe, claw or spike
MIN_IN_ROWS = {"beads": FM.MIN_FAMILY, "scales": 12}   # a dozen scales before a coarse bump family is a scale row


MAX_CLIPPED = 0.10   # a family whose moves hit the cap this often (share of the moved vertices: plate beads 0 %,
                     # H6 60 %) is not domes on a base
MAX_FLIPPED = 0.02   # nor one whose moves fold this share of the faces round it (a face turned over > 90°; even
                     # beads on a plate fold 0.2 %, H6's seat-and-prong "scale" row 16 %, #312)


def _flipped(V0, V, F, idx) -> float:
    """Share of the faces touching the vertices `idx` whose normal turned by more than 90° from V0 to V."""
    touch = np.zeros(len(V0), bool)
    touch[idx] = True
    f = F[touch[F].any(1)]
    if len(f) == 0:
        return 0.0
    n0 = _cross(V0[f[:, 1]] - V0[f[:, 0]], V0[f[:, 2]] - V0[f[:, 0]])
    n1 = _cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]])
    return float((np.einsum("ij,ij->i", n0, n1) < 0).mean())


def regularise(mesh: trimesh.Trimesh, frozen=None, cap: float = REGULARISE_CAP, seed: int = 0, wall=None):
    """Beads, milgrain and domed scales to one size and an even pitch (see the module docstring). A family is
    left as it is when the cap model does not fit it (MAX_CLIPPED, MAX_FLIPPED)."""
    V0 = np.asarray(mesh.vertices, float)
    F = np.asarray(mesh.faces)
    rep = {}
    V = V0.copy()
    vn = np.asarray(mesh.vertex_normals)
    moved = np.zeros(len(V0), bool)
    for scale, cfg in FM.SCALES.items():
        cloud = None
        P, N, s = FM.samples(mesh, cfg["spacing"], seed)
        B, BN, _ = FM.samples(mesh, cfg["base_r"] / 7, seed + 7)
        cloud = (P, N, s, B, BN)
        els = FM.find_elements(mesh, scale, seed, cloud=cloud)
        fam = FM.family(els)
        cl = [g for g in FM.clusters(fam) if len(g) >= 3]
        members = [fam[i] for g in cl for i in g]
        before = FM.regularity(fam)
        if len(members) < MIN_IN_ROWS.get(scale, FM.MIN_FAMILY):
            rep[scale] = {"applied": False, "elements": len(els), "in_rows": len(members), "before": before}
            continue
        D = float(np.median([e["diameter"] for e in members]))
        H = float(np.median([e["height"] for e in members]))
        cent = np.array([e["centre"] for e in members])
        nrm = np.array([e["normal"] for e in members])
        new = cent.copy()
        pitch = float(np.median(FM.neighbour_spacing(cent)))
        rows = FM.rows(cent, pitch)
        for row in rows:
            X = cent[row]
            seg = np.linalg.norm(np.diff(X, axis=0), axis=1)
            t = np.concatenate([[0], np.cumsum(seg)])
            even = np.linspace(0, t[-1], len(row))
            new[row] = np.stack([np.interp(even, t, X[:, k]) for k in range(3)], 1)
        # vertices near any old or new element: base height and normal, then the target cap height
        reach = 0.8 * max(D, max(e["diameter"] for e in members)) + 2 * s  # the bead's foot is wider than its h_min disc
        vt = cKDTree(V0)
        near = np.unique(np.concatenate([np.asarray(vt.query_ball_point(np.vstack([cent, new]), reach, workers=-1,
                                                                        return_length=False)[i], np.int64)
                                         for i in range(2 * len(cent))]))
        if frozen is not None:
            near = near[~np.isin(near, np.asarray(mesh.faces)[frozen].ravel())]
        if len(near) == 0:
            continue
        # the base under the beads, fitted on the metal around them only (beads left out would not lift it)
        foot = cKDTree(np.vstack([cent, new])).query(B, workers=-1)[0] > reach
        _, _, h, _, bn = FM.heights(cloud, cfg["base_r"], cfg["spacing"], query=(V0[near], vn[near]),
                                    base_keep=foot if foot.sum() > 50 else None)
        # each bead's true height and foot diameter above that base (the detection's base sat partly on the beads)
        Hs, Ds = [], []
        co = cKDTree(cent)
        do, ko = co.query(V0[near], workers=-1)
        for i in range(len(cent)):
            sel = (ko == i) & (do < reach)
            if sel.sum() < 8:
                continue
            q = V0[near][sel] - cent[i]
            r = np.linalg.norm(q - np.einsum("ij,j->i", q, nrm[i])[:, None] * nrm[i], axis=1)
            hi = h[sel]
            Hi = float(hi.max())
            if Hi <= cfg["h_min"]:
                continue
            Hs.append(Hi)
            Ds.append(2 * float(np.percentile(r[hi > 0.05 * Hi], 98)))
        if len(Hs) >= FM.MIN_FAMILY // 2:
            D2, H2 = float(np.median(Ds)), float(np.median(Hs))
            if H2 <= min(2.0 * H + 0.05, D2) and D2 <= 1.6 * D:   # else the fair base failed: keep the detection's
                D, H = D2, H2
        if H > MAX_DOME * D:
            rep[scale] = {"applied": False, "elements": len(els), "in_rows": len(members),
                          "why": f"not domes (height {H:.2f} > {MAX_DOME} x diameter {D:.2f}): toes, claws or spikes"}
            continue
        tgt = np.zeros(len(near))
        ct = cKDTree(new)
        dd, kk = ct.query(V0[near], k=min(3, len(new)))
        for j in range(dd.shape[1]):
            q = V0[near] - new[kk[:, j]]
            r = np.linalg.norm(q - np.einsum("ij,ij->i", q, nrm[kk[:, j]])[:, None] * nrm[kk[:, j]], axis=1)
            tgt = np.maximum(tgt, _cap_profile(r, D, H))
        inside = (h > 0.01) | (tgt > 0)
        delta = np.where(inside, tgt - np.maximum(h, 0) * (tgt == 0) - h * (tgt > 0), 0.0)
        clipped = float((np.abs(delta[inside]) > cap).mean()) if inside.any() else 0.0
        delta = np.clip(delta, -cap, cap)
        Vs = V.copy()
        Vs[near] += delta[:, None] * bn
        flipped = _flipped(V, Vs, F, near)
        if clipped > MAX_CLIPPED or flipped > MAX_FLIPPED:
            # the cap model does not fit this metal: the base under the bumps is not a fair surface (a ring's
            # seats, prongs and shoulders read as a coarse 'scale' row), so the moves pile up at the cap and fold
            # the skin; castability then reads the folds as 0.01 mm walls (H6, H1: p1 0.1-0.2 -> 0.01-0.03, #312)
            rep[scale] = {"applied": False, "elements": len(els), "in_rows": len(members),
                          "why": f"cap model does not fit: {clipped:.0%} of the moves at the {cap} mm cap, "
                                 f"{flipped:.2%} of the faces folded",
                          "clipped_share": round(clipped, 4), "flipped_share": round(flipped, 5)}
            continue
        V = Vs
        moved[near[inside]] = True
        after = FM.regularity([dict(e, diameter=D, centre=new[i].tolist()) for i, e in enumerate(members)])
        rep[scale] = {"applied": True, "elements": len(els), "in_rows": len(members), "rows": len(rows),
                      "diameter_mm": round(D, 4), "height_mm": round(H, 4), "pitch_mm": round(pitch, 4),
                      "before": before, "target": after, "vertices_moved": int(inside.sum()),
                      "max_move_mm": round(float(np.abs(delta).max(initial=0)), 4),
                      "clipped_share": round(clipped, 4), "flipped_share": round(flipped, 5)}
    V, _ = cap_displacement(V0, V, cap, vn, wall)
    return trimesh.Trimesh(V, np.asarray(mesh.faces), process=False), rep


# --- 4. volume restore --------------------------------------------------------------------------------------------

def restore_volume(mesh: trimesh.Trimesh, target: float, frozen=None, wall=None):
    """A uniform offset along the vertex normals so the volume is the input's again (gauges kept). An inward offset
    (the finish left a little more metal) never lands on a thin wall (wall < THICK_MM): those vertices already gave
    their inward share to the polish, so the thicker metal takes the whole offset. Without that, H6's 0.107 mm
    thinnest wall lost 0.025 mm and castability refused the finish (#312)."""
    dv = target - mesh.volume
    F = np.asarray(mesh.faces)
    move = np.ones(len(mesh.vertices), bool)
    if frozen is not None:
        move[np.unique(F[frozen].ravel())] = False
    if dv < 0 and wall is not None:
        move &= ~(np.where(np.isfinite(wall), wall, 10.0) < THICK_MM)
    v_area = np.bincount(F.ravel(), np.repeat(mesh.area_faces / 3, 3), minlength=len(mesh.vertices))
    a = float(v_area[move].sum())
    delta = dv / a if a > 0 else 0.0
    V = np.asarray(mesh.vertices, float).copy()
    V[move] += delta * np.asarray(mesh.vertex_normals)[move]
    return trimesh.Trimesh(V, F, process=False), round(float(delta), 5)


# --- 5. exact symmetry --------------------------------------------------------------------------------------------

def exact_mirror(mesh: trimesh.Trimesh, spec_symmetry, ring: bool = True):
    """Mirror the better-finished half onto the other when the design is symmetric (symmetry.py gate + harm)."""
    import symmetry as S
    if ring:
        name, pl = "x", S.find_plane(mesh, (1.0, 0, 0), axis=(0, 1.0, 0))
    else:
        name, pl = S.detect(mesh, ring=False)[0]
    rep = {"plane": name, **pl.dict(), "spec_symmetry": spec_symmetry}
    if not S.should_symmetrize(spec_symmetry, pl.match):
        return mesh, rep | {"applied": False}
    n = np.asarray(pl.normal)
    side = np.sign((mesh.triangles_center @ n) - pl.offset)
    # the better half: the one with less residual noise after polishing (finish_surface on each half's faces)
    noise = {}
    for keep in (+1, -1):
        sub = mesh.submesh([np.flatnonzero(side == keep)], append=True)
        um = FM.curvature_noise(sub)["noise_um"] if len(sub.faces) > 100 else None
        noise[keep] = np.inf if um is None else um      # 0.0 is the best half, not an unmeasured one
    keep = min(noise, key=noise.get)
    out = S.mirror_half(mesh, pl, keep)
    h = S.harm(mesh, out, pl)
    rep |= {"keep_side": int(keep), "half_noise_um": {str(k): v for k, v in noise.items()}, "harm": h}
    if not h["ok"]:
        return mesh, rep | {"applied": False, "why": "mirroring a half would erase or move metal"}
    after = S.find_plane(out, pl.normal, axis=(0, 1.0, 0) if ring else None)
    return out, rep | {"applied": True, "rms_after_mm": round(after.rms_mm, 4)}


PROTECTED_MOVE_MM = 0.005   # a protected surface is exact CAD: a 6.0 mm seat 0.1 off the plane came back 6.2 wide


def protected_move(before: trimesh.Trimesh, after: trimesh.Trimesh, frozen) -> float:
    """How far the protected faces' surface moved: their centres against the nearest face's plane after the step."""
    pts = before.triangles_center[frozen]
    near = cKDTree(after.triangles_center).query(pts, workers=-1)[1]
    off = np.abs(np.einsum("ij,ij->i", pts - after.triangles_center[near], after.face_normals[near]))
    return float(np.percentile(off, 99))    # a needle's own normal is noise


# --- castability --------------------------------------------------------------------------------------------------

RANK = {"pass": 0, "warn": 1, "fail": 2}


def _rung_problems(cand, vol0, pm0, cb, ring):
    """Why a rung of the ladder may not be kept (its problems, volume change and castability report)."""
    dv = float(cand.volume / vol0 - 1)
    problems = [] if cand.is_watertight else ["not watertight"]
    if abs(dv) > MAX_VOLUME_CHANGE:
        problems.append(f"volume {dv:+.3%}")
    if pm0 is not None and not problems:
        problems.extend(printer_not_worse(pm0, D.measure(cand))[1])
    ca = None
    if cb is not None and not problems:
        ca = castability(cand, ring)
        ok, why = not_worse(cb, ca)
        if not ok:
            problems.extend(why)
    return problems, dv, ca


def _bare(m: trimesh.Trimesh) -> trimesh.Trimesh:
    """The same vertices and faces without the cache, so a kept stage does not also keep the normals, centres and
    neighbour tables the next step computes on it (#312)."""
    return trimesh.Trimesh(m.vertices, m.faces, process=False)


def _release():
    """Hand freed memory back to the OS (gc + malloc_trim, as job.release_memory and complex_seats._release). Each
    rung of the ladder (volume restore, exact mirror, castability on ~2 M faces) left ~2.5 GB of glibc arenas
    behind, so H1's three rungs climbed from 3 to 9.75 GB inside one apply (#312)."""
    import ctypes
    import gc
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except OSError:  # not glibc
        pass


def castability(mesh, ring=True):
    """castability.analyse of a mesh in mm. A watertight mesh is welded on exact duplicates first (closed=True):
    the 1e-5 weld pinched H6's refined skin into open shells and cost 56 s of a 76 s repair-lite (#312)."""
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind="ring" if ring else None, scale=1.0,
                       closed=bool(mesh.is_watertight))
    return rep


def _p1(rep: dict):
    return ((rep.get("checks", {}).get("thickness", {}) or {}).get("thickness_mm") or {}).get("p1")


def not_worse(before: dict, after: dict) -> tuple[bool, list]:
    """Castability no worse: the verdict and every check's verdict at most what they were, and the thinnest wall
    (thickness p1) not below its input value by more than 0.02 mm."""
    why = []
    vb, va = str(before.get("verdict", "")).lower(), str(after.get("verdict", "")).lower()
    if RANK.get(va, 2) > RANK.get(vb, 2):
        why.append(f"verdict {vb} → {va}")
    for k, cb in (before.get("checks") or {}).items():
        ca = (after.get("checks") or {}).get(k) or {}
        b, a = str(cb.get("verdict", "")).lower(), str(ca.get("verdict", "")).lower()
        if RANK.get(a, 0) > RANK.get(b, 0):
            why.append(f"{k} {b} → {a}")
    tb, ta = _p1(before), _p1(after)
    if tb is not None and ta is not None and ta < tb - 0.02:
        why.append(f"thinnest wall p1 {tb} → {ta} mm")
    return not why, why


PRINTER_GRADES = {"chord": "chord p95", "edge": "detail edge p95", "turn": "turn p95"}


def printer_grades(m: dict) -> dict:
    """Which printer grades (detail_metrics.printer_ready, #280) a mesh's measure fails: {grade: fail text}."""
    fails = D.printer_ready(m)["fails"]
    return {g: next((f for f in fails if f.startswith(p)), None) for g, p in PRINTER_GRADES.items()}


def printer_not_worse(before: dict, after: dict) -> tuple[bool, list]:
    """The printer bar no worse (#312): no grade the input passed (chord, detail edge, turn) fails after. A clean
    skin can pass before the finish; CB08's sculpted signet read turn 4.49° (bar 5°) and 7.71° after sharpen +
    unsharp, so the finish would have failed a deliverable that passed."""
    b, a = printer_grades(before), printer_grades(after)
    why = [f"printer {a[g]} (passed before)" for g in PRINTER_GRADES if b[g] is None and a[g] is not None]
    return not why, why


# --- the step -----------------------------------------------------------------------------------------------------

def gate_metrics(before, after, ring, cb=None, ca=None) -> dict:
    """The launch gate's finish metrics (engine/finish_metrics.py, #196 part C) on the input and the finished mesh,
    graded against its house bar; {} when that module is not there."""
    try:
        import finish_metrics as G
    except ImportError:
        return {}
    out = {}
    for tag, mesh, c in (("before", before, cb), ("after", after, ca)):
        mm = G.measure(mesh, ring)
        out[tag] = {"metrics": mm, "house_level": G.house_level(mm, castability=(c or {}).get("verdict"))}
    return out


def _cast_summary(c: dict) -> dict:
    return {"verdict": c.get("verdict"), "p1": _p1(c),
            "checks": {k: v.get("verdict") for k, v in (c.get("checks") or {}).items()}}


def apply(mesh: trimesh.Trimesh, spec=None, *, protect=None, check_castability: bool = True, measure: bool = True,
          steps=("polish", "sharpen", "regularise", "symmetry"), max_edge: float = MAX_EDGE_MM,
          refine: str = "uniform", check_printer: bool | None = None,
          baseline: dict | None = None) -> tuple[trimesh.Trimesh, dict]:
    """House-level finish of a sculpted (Tripo-kept) mesh in mm. Returns (mesh, report).

    The steps run in order and every stage is kept. The finished mesh is tried first; if a guard says no
    (watertight, volume, castability no worse, the printer bar no worse), the last step is dropped and the previous stage tried (the ladder:
    all → without the repeated elements → polish only); the input comes back unchanged only when even the polish
    would harm it. refine="local" subdivides only the unprotected faces still over max_edge (refine_local)
    instead of the whole mesh. baseline: a dict the caller keeps across calls on the same input mesh; the input's
    castability and printer measure are stored in it and reused, not measured again (job.step_finish's second
    try with a wider bore protected, #312)."""
    t0 = time.time()
    ring = is_ring(spec)
    sym = _get(spec, "symmetry")
    rep = {"steps": {}, "ring": ring, "spec_symmetry": sym, "faces_in": len(mesh.faces)}
    if not mesh.is_watertight:
        return mesh, rep | {"applied": False, "why": "input not watertight (repair runs first)", "verdict": "warn"}
    vol0 = float(mesh.volume)
    prot = protect if protect is not None else _get(spec, "protect")
    if refine == "local":
        m, rounds = refine_local(mesh, max_edge, protect=prot if callable(prot) and not isinstance(prot, trimesh.Trimesh)
                                 else None)
    else:
        m, rounds = subdivide_to(mesh, max_edge)
    rep["subdivided"] = rounds
    frozen = protect_mask(m, prot)
    frozen = frozen if frozen.any() else None
    rep["protected_faces"] = int(frozen.sum()) if frozen is not None else 0
    symmetric = None if sym is None else sym == "mirror"
    if measure:
        rep["before"] = FM.score(m, ring, symmetric=symmetric)
    wall = wall_thickness(m)
    fin = np.isfinite(wall)
    rep["wall_mm"] = {"thin_vertices_frac": round(float((wall < 0.6).mean()), 4),
                      "p1": round(float(np.percentile(wall[fin], 1)), 4) if fin.any() else None}
    stages = []   # (name, mesh): each stage builds on the previous one, the total inward move limited by the wall
    V_in, N_in = np.asarray(m.vertices, float).copy(), np.asarray(m.vertex_normals).copy()

    def total_limit(x):
        V, _ = cap_displacement(V_in, np.asarray(x.vertices, float), np.inf, N_in, wall)
        return trimesh.Trimesh(V, np.asarray(x.faces), process=False)
    if "polish" in steps:
        m, rep["steps"]["polish"] = polish(m, frozen=frozen, wall=wall)
        m = total_limit(m)
        stages.append(("polish", _bare(m)))
    if "sharpen" in steps:
        m, rep["steps"]["sharpen"] = sharpen(m, frozen=frozen, wall=wall)
        m, rep["steps"]["unsharp"] = unsharp(m, frozen=frozen, wall=wall)
        m = total_limit(m)
        stages.append(("crisp detail", _bare(m)))
    if "regularise" in steps and names_repeated(spec) is False:
        rep["steps"]["regularise"] = {"applied": False, "why": "the reading names no beads, milgrain, granulation "
                                                               "or scales"}
    elif "regularise" in steps:
        m, rep["steps"]["regularise"] = regularise(m, frozen=frozen, wall=wall)
        m = total_limit(m)
        if any(v.get("applied") for v in rep["steps"]["regularise"].values()):
            stages.append(("repeated elements", _bare(m)))
    _release()
    base = baseline if baseline is not None else {}
    if check_castability and "castability" not in base:
        base["castability"] = castability(mesh, ring)
    cb = base["castability"] if check_castability else None
    if cb is not None:
        rep["castability_input"] = _cast_summary(cb)
    # the printer bar no worse (#312): ~8 s a measure on 1.5 M faces; defaults with the castability guard
    if (check_castability if check_printer is None else check_printer) and "printer" not in base:
        base["printer"] = D.measure(mesh)
    pm0 = base["printer"] if (check_castability if check_printer is None else check_printer) else None
    if pm0 is not None:
        rep["printer_input"] = {g: f is None for g, f in printer_grades(pm0).items()}
    tried = []
    chosen = m = None  # the stages list holds the only reference to each stage
    for k in range(len(stages), 0, -1):
        name, cand = stages[k - 1]
        stages[k - 1] = (name, None)  # a rung is tried once: the ladder only goes down
        _release()
        cand, offset = restore_volume(cand, vol0, frozen, wall)
        srep = mirrored = None
        if "symmetry" in steps and sym is not None:
            mirrored, srep = exact_mirror(cand, sym, ring)
            mirrored = _bare(mirrored) if srep.get("applied") else None  # without the mirror's caches
            if mirrored is not None and frozen is not None:
                moved = protected_move(cand, mirrored, frozen)
                srep["protected_move_mm"] = round(moved, 4)
                if moved > PROTECTED_MOVE_MM:
                    mirrored, srep = None, srep | {"applied": False, "why": "mirroring would move the exact CAD (seats, bore)"}
            _release()  # (the plane search and harm's splits left ~2.5 GB under castability's own ~2 GB, #312)
        for mesh_k in ([mirrored] if mirrored is not None else []) + [cand]:    # a mirror that fails costs only itself
            problems, dv, ca = _rung_problems(mesh_k, vol0, pm0, cb, ring)
            tried.append({"up_to": name, "mirrored": mesh_k is mirrored, "problems": problems, "volume_change": round(dv, 5),
                          "castability": _cast_summary(ca) if ca is not None else None})
            if not problems:
                if mirrored is not None and mesh_k is cand:
                    srep = srep | {"applied": False, "why": f"the mirrored piece failed: {tried[-2]['problems']}"}
                cand = mesh_k
                break
        if not problems:
            chosen = (k, name, cand, offset, srep, dv, ca)
            break
        cand = ca = mirrored = mesh_k = None
    rep["ladder"] = tried
    if chosen is None:
        rep["seconds"] = round(time.time() - t0, 1)
        return mesh, rep | {"applied": False, "why": "; ".join(tried[-1]["problems"]) if tried else "no step ran",
                            "verdict": "warn"}
    k, name, m, rep["volume_offset_mm"], srep, dv, ca = chosen
    rep["kept_up_to"] = name
    rep["dropped"] = [n for n, _ in stages[k:]]
    if srep is not None:
        rep["steps"]["symmetry"] = srep
    rep["volume_change"] = round(dv, 5)
    rep["watertight"] = bool(m.is_watertight)
    if cb is not None:
        rep["castability"] = {"before": cb.get("verdict"), "after": ca.get("verdict"), "not_worse": True, "why": [],
                              "p1_before": _p1(cb), "p1_after": _p1(ca),
                              "checks_before": _cast_summary(cb)["checks"], "checks_after": _cast_summary(ca)["checks"]}
    if measure:
        rep["after"] = FM.score(m, ring, symmetric=symmetric)
        rep["grade_before"], rep["grade_after"] = FM.grade(rep["before"]), FM.grade(rep["after"])
        rep["gate_metrics"] = gate_metrics(mesh, m, ring, cb, ca)
    rep["faces_out"] = len(m.faces)
    rep["seconds"] = round(time.time() - t0, 1)
    house = rep.get("grade_after", {}).get("house_level")  # None: not measured, which is no claim about the finish
    rep |= {"graded": house is not None} | ({} if house is not None else {"note": "the finish was not measured"})
    return m, rep | {"applied": True, "verdict": "warn" if house is False else "pass"}
