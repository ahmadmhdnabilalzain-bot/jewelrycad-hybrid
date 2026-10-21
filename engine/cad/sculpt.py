"""Track D of the full-CAD construction (analysis/FULL_CAD.md, issue #291): organic figures (mermaids, panthers,
dragons, animals, flowers) rebuilt as clean, jewelry-grade surfaces. The Tripo mesh is a 3D sketch: it is measured,
never delivered. A designer sculpts the form in ZBrush and finishes it in Rhino; `Sculpt` does the same in code:

1. **Clean volume** (`clean_volume`): the reference becomes a signed distance field (parity inside test, exact
   distances near the surface), small gaps (< 0.3 mm, CONVENTIONS §7.5) are closed and specks dropped. When the reading
   says `mirror`, the field is averaged with its mirror image across the reference's best plane (engine/symmetry.py).
2. **Cage** (`build_cage`): the zero level set is meshed and reduced to a coarse control cage (edge ≈ CAGE_MM) by
   quadric decimation, which puts cage vertices on the form's edges; tangential relaxation evens it out, and pairs of
   triangles are merged into quads whose sides follow the principal directions of the form (`pair_quads`): a
   quad-dominant cage with flow along the form.
3. **Fit** (`fit_cage`): the cage's Catmull-Clark surface is fitted to the reference in the least-squares sense
   (symmetric point-to-plane ICP on the subdivided surface, a crease-aware fairness term on the cage), so the delivered
   surface is a subdivision surface: curvature-continuous everywhere except along the feature curves.
4. **Feature curves** (`find_creases`): where the fitted form turns sharply between two cage faces (fins, hair
   partings, scale borders, the rim of a signet face) the cage edge becomes a semi-sharp crease, kept as a chain and
   smoothed along its own length, and the fit is redone with the creases. Catmull-Clark with semi-sharp creases
   (DeRose et al. 1998) gives a crisp, even edge whose radius is set by the sharpness, not by Tripo's blur.
5. **Relief** (`relief`): repeated detail is regenerated, never copied: what the reference carries above the fitted
   form (Tripo's mushy scales and strands) is read as a band-limited residual, classified per zone (isotropic cells →
   scales; oriented ridges → hair strands / feathers) with its pitch and direction, and resynthesised as exact
   procedural relief at the CONVENTIONS gauges: features ≥ MIN_FEATURE_MM, crisp borders, rounded crowns.
6. **Exact symmetry and guards**: a `mirror` piece is cut at its plane and mirrored exactly; the result must be one
   closed, consistently oriented manifold with no fold-overs, else the step that broke it is dropped.

    sc = Sculpt()
    params = sc.fit(ref, {"role": "figure", "symmetry": "none"})
    [part] = sc.build(params)          # Part(role="figure", shape=manifold3d.Manifold, meta={...})

Frame and units: engine/cad/types.py (canonical ring frame: finger axis Y, head +Z, mm). Pure and deterministic, no
network, no Tripo calls. The delivered surface is the subdivision surface at production resolution (#57/#280: edge
≤ FINAL_EDGE_MM, never decimated); nothing of the Tripo surface survives (`provenance` in the part's meta).
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp
import trimesh
from scipy import ndimage
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

try:  # the shared contract (track A, #288); a local stub with the same names until it lands
    from cad.types import Part, Ref
except ImportError:  # pragma: no cover - only while engine/cad/types.py is not merged
    try:
        from .types import Part, Ref
    except ImportError:
        @dataclass
        class Ref:  # type: ignore[no-redef]
            spec: object
            mesh: object = None
            photo: str | None = None
            id_mm: float | None = None
            rec: object = None
            karat: int = 18
            extra: dict = field(default_factory=dict)

        @dataclass
        class Part:  # type: ignore[no-redef]
            name: str
            role: str
            shape: object
            stones: list = field(default_factory=list)
            cutters: list = field(default_factory=list)
            retainers: list = field(default_factory=list)
            meta: dict = field(default_factory=dict)

# --- Rules -----------------------------------------------------------------------------------------------------
PITCH_MM = 0.06           # volume grid: a tenth of the 0.5–0.6 mm detail Tripo resolves
MAX_VOXELS = 60_000_000
GAP_MM = 0.3              # optional closing of gaps narrower than this (CONVENTIONS §7.5); off by default: the
                          # closing also fills concave grooves (+8 % metal on the mermaid) and the cage bridges
                          # slits finer than CAGE_MM by itself
CAGE_MM = 0.40            # control cage edge: the form is fitted at this scale, finer detail is relief
FINAL_EDGE_MM = 0.05      # delivered edge length: a 0.25 mm feature spans ≥ 5 edges; chord ≪ 0.005 mm on R ≥ 1
CREASE_DEG = 38.0         # cage dihedral above this: a feature curve
CREASE_SHARPNESS = 2.0    # semi-sharp: crisp for two levels, then rounded (edge radius ≈ CAGE_MM / 8)
MIN_CHAIN = 3             # isolated crease edges are noise, not feature curves
MIN_FEATURE_MM = 0.25     # CONVENTIONS §4: the finest feature designers ship and casting holds
FIT_ITERS = 4
FAIR = 0.08               # fairness weight (relative to the data term)


# =================================================================================================================
# Polygon meshes and Catmull-Clark with semi-sharp creases
# =================================================================================================================

@dataclass
class Poly:
    """A closed polygon mesh: V (n, 3), F (f, 4) with -1 in the last column for a triangle, and per-edge crease
    sharpness keyed by the sorted vertex pair (0 = smooth)."""
    V: np.ndarray
    F: np.ndarray
    sharp: dict = field(default_factory=dict)

    @property
    def sizes(self) -> np.ndarray:
        return np.where(self.F[:, 3] < 0, 3, 4)

    def triangles(self) -> np.ndarray:
        """Faces as triangles: a quad is split along its shorter diagonal."""
        F, V = self.F, self.V
        tri = F[F[:, 3] < 0, :3]
        q = F[F[:, 3] >= 0]
        d02 = np.linalg.norm(V[q[:, 0]] - V[q[:, 2]], axis=1)
        d13 = np.linalg.norm(V[q[:, 1]] - V[q[:, 3]], axis=1)
        a = d02 <= d13
        t1 = np.where(a[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
        t2 = np.where(a[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
        return np.vstack([tri, t1, t2])

    def to_trimesh(self) -> trimesh.Trimesh:
        return trimesh.Trimesh(self.V.copy(), self.triangles(), process=False)


def half_edges(F: np.ndarray):
    """Half-edges of a mixed tri/quad face array: (v0, v1, face, corner) in face order."""
    k = np.where(F[:, 3] < 0, 3, 4)
    fi = np.repeat(np.arange(len(F)), k)
    ci = _corner_index(k)
    v0 = F[fi, ci]
    v1 = F[fi, (ci + 1) % k[fi]]
    return v0, v1, fi, ci


def _corner_index(k):
    starts = np.cumsum(k) - k
    return np.arange(int(k.sum())) - np.repeat(starts, k)


def edge_table(F: np.ndarray):
    """Unique undirected edges of a closed manifold mesh: E (e, 2) sorted, edge id per half-edge, the two faces of
    each edge. Raises if an edge does not have exactly two faces."""
    v0, v1, fi, ci = half_edges(F)
    a, b = np.minimum(v0, v1), np.maximum(v0, v1)
    key = a.astype(np.int64) * (int(max(a.max(), b.max())) + 1) + b
    uniq, he_e, cnt = np.unique(key, return_inverse=True, return_counts=True)
    if not np.all(cnt == 2):
        raise ValueError(f"not a closed 2-manifold: {int(np.sum(cnt != 2))} edges with != 2 faces")
    order = np.argsort(he_e, kind="stable")
    ef = fi[order].reshape(-1, 2)
    first = order[::2]
    E = np.stack([a[first], b[first]], 1)
    return E, he_e, ef, (v0, v1, fi, ci)


def _sharp_array(poly: Poly, E: np.ndarray) -> np.ndarray:
    s = np.zeros(len(E))
    if poly.sharp:
        lut = {k: v for k, v in poly.sharp.items() if v > 0}
        for i, (a, b) in enumerate(E):
            v = lut.get((int(a), int(b)))
            if v:
                s[i] = v
    return s


def subdivide_step(poly: Poly):
    """One Catmull-Clark step with semi-sharp creases. Returns (child Poly, sparse matrix M with child V = M @ V)."""
    V, F = poly.V, poly.F
    n, nf = len(V), len(F)
    E, he_e, ef, (v0, v1, fi, ci) = edge_table(F)
    ne = len(E)
    k = np.where(F[:, 3] < 0, 3, 4)
    s = _sharp_array(poly, E)
    rows, cols, vals = [], [], []

    # face points: centroid of the face's corners
    rows.append(n + ne + fi)
    cols.append(v0)
    vals.append(1.0 / k[fi])

    # edge points: smooth = (v0 + v1 + fp_a + fp_b) / 4; crease = midpoint; blended by min(s, 1)
    al = np.minimum(s, 1.0)
    er = n + np.arange(ne)
    for j in (0, 1):
        rows.append(er)
        cols.append(E[:, j])
        vals.append((1 - al) * 0.25 + al * 0.5)
    for j in (0, 1):  # fp of each adjacent face, expanded over its corners
        f = ef[:, j]
        corners = F[f]
        kk = k[f]
        for c in range(4):
            ok = (c < kk)
            rows.append(er[ok])
            cols.append(corners[ok, c])
            vals.append(((1 - al) * 0.25 / kk)[ok])

    # vertex points
    deg = np.bincount(E.ravel(), minlength=n).astype(float)        # valence (= number of incident faces, closed)
    sharp_e = s > 0
    c_cnt = np.bincount(E[sharp_e].ravel(), minlength=n)
    vs = np.bincount(E[sharp_e].ravel(), weights=np.repeat(s[sharp_e], 2), minlength=n) / np.maximum(c_cnt, 1)
    alpha = np.where(c_cnt >= 2, np.minimum(vs, 1.0), 0.0)
    # smooth rule (Q + 2R + (n-3)S) / n with Q = mean face point, R = mean edge midpoint
    w_s = 1 - alpha
    # Q / n: every corner of every incident face, weight 1 / (n^2 k_f)
    vv = v0  # the vertex at each corner (half-edge origin)
    for c in range(4):
        ok = c < k[fi]
        r = vv[ok]
        rows.append(r)
        cols.append(F[fi[ok], c])
        vals.append(w_s[r] / (deg[r] ** 2 * k[fi[ok]]))
    # 2R / n = (1 / n^2) * sum over incident edges of (v + w)
    for a_, b_ in ((0, 1), (1, 0)):
        r = E[:, a_]
        for col in (E[:, a_], E[:, b_]):
            rows.append(r)
            cols.append(col)
            vals.append(w_s[r] / deg[r] ** 2)
    rows.append(np.arange(n))
    cols.append(np.arange(n))
    vals.append(w_s * (deg - 3) / deg)
    # crease vertex (2 sharp edges): (a + 6v + b) / 8; corner (> 2): v
    crease_v = c_cnt == 2
    corner_v = c_cnt > 2
    rows.append(np.arange(n))
    cols.append(np.arange(n))
    vals.append(alpha * np.where(crease_v, 0.75, np.where(corner_v, 1.0, 0.0)))
    se = np.nonzero(sharp_e)[0]
    for a_, b_ in ((0, 1), (1, 0)):
        r = E[se, a_]
        ok = crease_v[r]
        rows.append(r[ok])
        cols.append(E[se, b_][ok])
        vals.append(alpha[r[ok]] * 0.125)

    M = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(n + ne + nf, n))

    # child faces: (corner, next edge point, face point, previous edge point)
    he_prev = _prev_half_edge(fi, ci, k)
    nF = np.stack([v0, n + he_e, np.full_like(v0, n + ne) + fi, n + he_e[he_prev]], 1)
    # child crease edges: each sharp parent edge -> two children with sharpness s - 1
    sharp = {}
    for e in np.nonzero(s > 1.0)[0]:
        for vtx in E[e]:
            a_, b_ = sorted((int(vtx), int(n + e)))
            sharp[(a_, b_)] = float(s[e] - 1.0)
    child = Poly(np.asarray(M @ V), nF.astype(np.int64), sharp)
    return child, M


def _prev_half_edge(fi, ci, k):
    starts = np.cumsum(k) - k
    return starts[fi] + (ci - 1) % k[fi]


def subdivide(poly: Poly, levels: int):
    """Catmull-Clark to `levels`; returns (Poly, S) with child V = S @ poly.V (S = None for 0 levels)."""
    S = None
    for _ in range(levels):
        poly, M = subdivide_step(poly)
        S = M if S is None else (M @ S).tocsr()
    return poly, S


# =================================================================================================================
# 1. Clean volume and 2. cage
# =================================================================================================================

def _engine(name):
    import importlib
    try:
        return importlib.import_module(name)
    except ImportError:  # pragma: no cover - package layout
        return importlib.import_module(f"engine.{name}")


def _pitch_for(mesh: trimesh.Trimesh, pitch: float) -> float:
    vol = float(np.prod(mesh.extents + 8 * pitch))
    return max(pitch, (vol / MAX_VOXELS) ** (1 / 3))


def clean_volume(mesh: trimesh.Trimesh, pitch: float = PITCH_MM, gap: float = 0.0, plane=None):
    """The reference as a clean closed surface: signed distance on a grid (engine/symmetry._sdf: parity inside test,
    exact distances in a band of 2 voxels), gaps narrower than `gap` closed, mirrored and averaged across `plane`
    (a symmetry.Plane) when given, meshed by marching cubes, specks dropped. Returns (trimesh, info)."""
    from skimage.measure import marching_cubes
    Sy = _engine("symmetry")
    m = mesh.copy()
    T = np.eye(4)
    if plane is not None:
        T = Sy._frame(plane)
        m.apply_transform(T)
    pitch = _pitch_for(m, pitch)
    sdf, origin = Sy._sdf(m, pitch, pad=max(3, int(math.ceil(gap / pitch)) + 3))
    if plane is not None:
        sdf = 0.5 * (sdf + sdf[::-1])
    closed_n = 0
    if gap > 0:  # morphological closing by r = gap / 2: dilate the solid, then erode it back (exact EDT distances)
        r = 0.5 * gap
        grown = sdf < r
        d_out = ndimage.distance_transform_edt(grown) * pitch      # distance inside the grown solid to its surface
        closed = d_out > r
        add = closed & (sdf >= 0)
        closed_n = int(add.sum())
        if closed_n:  # the closing's own distance (r - d) near the bridged gaps only: elsewhere the exact field stays
            near = ndimage.binary_dilation(add, iterations=int(math.ceil(2 * gap / pitch)))
            c = np.where(grown, r - d_out, np.inf).astype(np.float32)
            sdf = np.where(near, np.minimum(sdf, c), sdf).astype(np.float32)
    sdf[np.abs(sdf) < 1e-4 * pitch] = 1e-4 * pitch
    v, f, _, _ = marching_cubes(sdf, 0.0, spacing=(pitch, pitch, pitch))
    out = trimesh.Trimesh(v + origin, f[:, ::-1], process=True)
    if out.volume < 0:
        out.invert()
    out = Sy._largest_parts(out)
    out.apply_transform(np.linalg.inv(T))
    return out, {"pitch_mm": round(pitch, 4), "gap_voxels_closed": closed_n, "mirrored": plane is not None,
                 "faces": len(out.faces)}


def _vertex_normals(V, F_tri):
    fn = np.cross(V[F_tri[:, 1]] - V[F_tri[:, 0]], V[F_tri[:, 2]] - V[F_tri[:, 0]])
    vn = np.zeros_like(V)
    for j in range(3):
        np.add.at(vn, F_tri[:, j], fn)
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12)


def decimate(mesh: trimesh.Trimesh, edge_mm: float = CAGE_MM):
    """Quadric decimation to a cage of mean edge ≈ edge_mm (equilateral triangles: area √3/4 · e² each). Quadric
    error metrics keep vertices on the form's edges and corners, where the cage needs them."""
    import fast_simplification as fs
    target = max(200, int(mesh.area / (math.sqrt(3) / 4 * edge_mm ** 2)))
    for attempt in range(8):  # a collapse can pinch two sheets onto one edge: retry at a nudged target
        t = target * (1 + 0.013 * attempt * (-1) ** attempt)
        red = 1.0 - min(1.0, t / len(mesh.faces))
        V, F = fs.simplify(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int32), red, agg=5)
        out = trimesh.Trimesh(np.asarray(V, float), np.asarray(F), process=True)
        out.remove_unreferenced_vertices()
        if is_closed_manifold(np.c_[out.faces, -np.ones(len(out.faces), np.int64)]) and \
                len(out.split(only_watertight=False)) == len(mesh.split(only_watertight=False)):
            return out
    raise ValueError("quadric decimation did not give a closed manifold cage")


def is_closed_manifold(F: np.ndarray) -> bool:
    try:
        edge_table(F)
        return True
    except ValueError:
        return False


def relax(cage: trimesh.Trimesh, ref_pts: np.ndarray, ref_n: np.ndarray, iters: int = 3, step: float = 0.5,
          keep=None) -> trimesh.Trimesh:
    """Tangential relaxation: each vertex moves toward its neighbours' centroid within its tangent plane and is put
    back on the reference's local plane, so the triangles even out without the form moving. `keep`: vertices that
    stay (corners of the form)."""
    V = np.asarray(cage.vertices, float).copy()
    F = np.asarray(cage.faces)
    E = cage.edges_unique
    deg = np.bincount(E.ravel(), minlength=len(V)).astype(float)
    tree = cKDTree(ref_pts)
    for _ in range(iters):
        c = np.zeros_like(V)
        np.add.at(c, E[:, 0], V[E[:, 1]])
        np.add.at(c, E[:, 1], V[E[:, 0]])
        c /= np.maximum(deg, 1)[:, None]
        n = _vertex_normals(V, F)
        d = c - V
        d -= (d * n).sum(1, keepdims=True) * n
        if keep is not None:
            d[keep] = 0
        V = V + step * d
        _, j = tree.query(V, workers=-1)
        V -= ((V - ref_pts[j]) * ref_n[j]).sum(1, keepdims=True) * ref_n[j]
    out = trimesh.Trimesh(V, F, process=False)
    return out


def _corner_angles(P):
    """Interior angles (deg) of quads given as (q, 4, 3) corner arrays."""
    a = np.roll(P, 1, axis=1) - P
    b = np.roll(P, -1, axis=1) - P
    cos = (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-12)
    return np.degrees(np.arccos(np.clip(cos, -1, 1)))


def principal_field(V, F_tri, radius: float):
    """A smooth direction field along the form: per vertex, the direction of minimum curvature from the covariance of
    the normals within `radius` (the normals vary least along the minimum-curvature direction). Returns (dirs,
    anisotropy 0..1); on a sphere or a plane the anisotropy is ~0 and the direction is meaningless."""
    vn = _vertex_normals(V, F_tri)
    tree = cKDTree(V)
    nb = tree.query_ball_point(V, radius, workers=-1)
    dirs = np.zeros_like(V)
    aniso = np.zeros(len(V))
    for i, ids in enumerate(nb):
        if len(ids) < 4:
            continue
        N = vn[ids]
        C = (N - N.mean(0)).T @ (N - N.mean(0))
        w, U = np.linalg.eigh(C)  # ascending: U[:, 0] ≈ the vertex normal direction, U[:, 1] min curvature
        t = U[:, 1] - (U[:, 1] @ vn[i]) * vn[i]
        dirs[i] = t / (np.linalg.norm(t) + 1e-12)
        aniso[i] = (w[2] - w[1]) / (w[2] + 1e-12)
    return dirs, aniso


def pair_quads(cage: trimesh.Trimesh, max_dev_deg: float = 35.0, max_dihedral_deg: float = 25.0, flow=None):
    """Merge pairs of triangles into quads (greedy, best first): the quad's corner angles must stay within
    max_dev_deg of 90° and the two triangles within max_dihedral_deg of coplanar. With `flow` (per-vertex
    (dirs, anisotropy)), quads whose sides follow the field are preferred, so the quad rows run along the form.
    Returns a Poly (mixed quads and the triangles left over)."""
    V = np.asarray(cage.vertices, float)
    T = np.asarray(cage.faces)
    adj = cage.face_adjacency
    ae = cage.face_adjacency_edges
    t0, t1 = adj[:, 0], adj[:, 1]
    # quad corners: (a, d, b, c) where t0 = (a, b, c) holds the directed edge a -> b
    a = np.zeros(len(adj), np.int64)
    b = np.zeros(len(adj), np.int64)
    for k in range(3):
        u, w = T[t0, k], T[t0, (k + 1) % 3]
        m = ((u == ae[:, 0]) & (w == ae[:, 1])) | ((u == ae[:, 1]) & (w == ae[:, 0]))
        a[m], b[m] = u[m], w[m]
    c = T[t0].sum(1) - a - b
    d = T[t1].sum(1) - a - b
    Q = np.stack([a, d, b, c], 1)
    P = V[Q]
    dev = np.abs(_corner_angles(P) - 90).max(1)
    dih = np.degrees(cage.face_adjacency_angles)
    score = dev + 0.5 * dih
    if flow is not None:
        dirs, an = flow
        sides = np.roll(P, -1, axis=1) - P
        sides /= np.linalg.norm(sides, axis=-1, keepdims=True) + 1e-12
        fd = dirs[Q].mean(1)
        fd /= np.linalg.norm(fd, axis=-1, keepdims=True) + 1e-12
        cosang = np.abs((sides * fd[:, None]).sum(-1))           # 1 = along the flow, 0 = across: both are good
        mis = np.minimum(cosang, np.sqrt(np.maximum(0, 1 - cosang ** 2))).max(1)  # 0 when every side is on the cross
        score = score + 40.0 * mis * an[Q].mean(1)
    ok = (dev < max_dev_deg) & (dih < max_dihedral_deg)
    used = np.zeros(len(T), bool)
    quads = []
    for i in np.argsort(score):
        if not ok[i] or used[t0[i]] or used[t1[i]]:
            continue
        used[t0[i]] = used[t1[i]] = True
        quads.append(Q[i])
    tris = T[~used]
    F = np.vstack([np.asarray(quads, np.int64).reshape(-1, 4),
                   np.c_[tris, -np.ones(len(tris), np.int64)]]) if len(tris) else np.asarray(quads, np.int64)
    return Poly(V.copy(), F)


# =================================================================================================================
# 3. Fit and 4. feature curves
# =================================================================================================================

def poly_normals(V, F):
    """Per-vertex normals of a mixed tri/quad mesh (area-weighted, Newell)."""
    k = np.where(F[:, 3] < 0, 3, 4)
    n = np.zeros((len(F), 3))
    for c in range(4):
        cur = F[:, c]
        nxt = np.where(c + 1 < k, F[:, (c + 1) % 4], F[:, 0])
        ok = c < k
        n[ok] += np.cross(V[cur[ok]], V[nxt[ok]])
    vn = np.zeros_like(V)
    for c in range(4):
        ok = c < k
        np.add.at(vn, F[ok, c], n[ok])
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12), n


def fairness(poly: Poly) -> sp.csr_matrix:
    """Crease-aware umbrella operator of the cage: a smooth vertex against the mean of its neighbours, a crease
    vertex against the mean of its two crease neighbours (the feature curve is faired along itself), a corner (> 2
    creases) is free."""
    E, _, _, _ = edge_table(poly.F)
    n = len(poly.V)
    s = _sharp_array(poly, E) > 0
    c_cnt = np.bincount(E[s].ravel(), minlength=n)
    use = np.where(c_cnt[E[:, 0]] >= 2, s, True), np.where(c_cnt[E[:, 1]] >= 2, s, True)
    rows, cols = [], []
    for side, (a, b) in enumerate(((0, 1), (1, 0))):
        m = use[a]
        rows.append(E[m, a])
        cols.append(E[m, b])
    r, c = np.concatenate(rows), np.concatenate(cols)
    deg = np.bincount(r, minlength=n).astype(float)
    W = sp.csr_matrix((1.0 / np.maximum(deg[r], 1), (r, c)), shape=(n, n))
    L = sp.identity(n, format="csr") - W
    free = (c_cnt > 2) | (deg == 0)
    return sp.diags((~free).astype(float)) @ L


def _sample(mesh: trimesh.Trimesh, spacing: float, seed: int = 0, cap: int = 3_000_000):
    n = int(min(cap, max(20_000, mesh.area / spacing ** 2)))
    P, fi = trimesh.sample.sample_surface_even(mesh, n, radius=None, seed=seed) if False else \
        trimesh.sample.sample_surface(mesh, n, seed=seed)
    return np.asarray(P, float), np.asarray(mesh.face_normals)[fi]


def fit_cage(poly: Poly, ref_pts, ref_n, levels: int = 2, iters: int = FIT_ITERS, fair: float = FAIR,
             max_dist: float = 0.6, ref_tree=None, log=None) -> Poly:
    """Least-squares fit of the cage's Catmull-Clark surface (at `levels`) to the reference samples. Each iteration:
    forward correspondences (every surface vertex → the nearest reference sample with a compatible normal, target its
    tangent-plane projection) and backward ones (reference samples → the nearest surface vertex), then the cage that
    minimises |S X - T|² + fair · m/n · |L X|² (L: the crease-aware fairness), solved per axis by one sparse LU.
    Projected targets let the surface slide along the reference, so the point-to-point system acts point-to-plane."""
    tree = ref_tree or cKDTree(ref_pts)
    X = poly.V.copy()
    child, S = subdivide(poly, levels)
    L = fairness(poly)
    m, n = S.shape
    rng = np.random.default_rng(0)
    back_idx = rng.choice(len(ref_pts), min(len(ref_pts), m), replace=False)
    Bp, Bn = ref_pts[back_idx], ref_n[back_idx]
    for it in range(iters):
        Y = np.asarray(S @ X)
        Yn, _ = poly_normals(Y, child.F)
        d, j = tree.query(Y, workers=-1)
        okf = (d < max_dist) & ((Yn * ref_n[j]).sum(1) > 0.5)
        Tf = Y + ((ref_pts[j] - Y) * ref_n[j]).sum(1, keepdims=True) * ref_n[j]
        # backward: each reference sample pulls its nearest surface vertex onto its own tangent plane
        yt = cKDTree(Y)
        db, i = yt.query(Bp, workers=-1)
        okb = (db < max_dist) & ((Yn[i] * Bn).sum(1) > 0.5)
        Tb = Y[i] + ((Bp - Y[i]) * Bn).sum(1, keepdims=True) * Bn
        rows = np.concatenate([np.nonzero(okf)[0], i[okb]])
        Tall = np.vstack([Tf[okf], Tb[okb]])
        A = S[rows]
        w = fair * len(rows) / n
        M = (A.T @ A + w * (L.T @ L)).tocsc()
        R = A.T @ Tall
        lu = sp.linalg.splu(M + 1e-9 * sp.identity(n, format="csc"))
        X = np.column_stack([lu.solve(np.asarray(R[:, k]).ravel()) for k in range(3)])
        if log is not None:
            log.append({"iter": it, "fwd_ok": round(float(okf.mean()), 3), "bwd_ok": round(float(okb.mean()), 3),
                        "rms_fwd_um": round(1000 * float(np.sqrt(np.mean(d[okf] ** 2))), 1)})
    return Poly(X, poly.F.copy(), dict(poly.sharp))


def dihedral_edges(poly: Poly):
    """Per cage edge: (E, dihedral angle in degrees between its two faces)."""
    E, _, ef, _ = edge_table(poly.F)
    _, fn = poly_normals(poly.V, poly.F)
    fn = fn / (np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12)
    cos = (fn[ef[:, 0]] * fn[ef[:, 1]]).sum(1)
    return E, np.degrees(np.arccos(np.clip(cos, -1, 1)))


def find_creases(poly: Poly, deg: float = CREASE_DEG, min_chain: int = MIN_CHAIN,
                 sharpness: float = CREASE_SHARPNESS) -> dict:
    """Feature curves of the fitted cage: edges whose faces meet at more than `deg`, kept when they belong to a
    chain of at least `min_chain` edges (an isolated sharp edge is a sliver, not a fin). Returns {(a, b): s}."""
    E, ang = dihedral_edges(poly)
    cand = np.nonzero(ang > deg)[0]
    if len(cand) == 0:
        return {}
    from scipy.sparse.csgraph import connected_components
    n = len(poly.V)
    g = sp.coo_matrix((np.ones(len(cand)), (E[cand, 0], E[cand, 1])), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    comp = lab[E[cand, 0]]
    size = np.bincount(comp)
    keep = cand[size[comp] >= min_chain]
    return {(int(a), int(b)): float(sharpness) for a, b in E[keep]}
