"""House-level finish on the regions that keep the Tripo mesh (#197; ledger #52/#54: the Van Cleef & Arpels bar).

The standard parts (heads, halos, pavé, shanks) are rebuilt as clean CAD (#194). What stays Tripo-sculpted (figures,
mermaids, panthers, dragons, organic forms) shows Tripo's skin: a lumpy surface, soft blob detail, a lopsided figure
and uneven beads. A house master finishes that metal by hand: polishes the plain metal to a mirror without rounding
its edges, re-cuts the edges, ridges, scales and hair, makes a symmetric piece exactly symmetric and evens out the
beads. `apply` does the same, in this order, every step measured by `engine/finish_metrics.py`:

1. **Mirror polish** (`polish`): bilateral normal filtering (Zheng et al. 2011) over each face's vertex-sharing
   neighbours: a neighbour counts only if its normal agrees (range σ_r), so the wobble goes and edges stay. The
   vertices then follow the filtered normals (Sun et al. 2007). Each vertex moves at most POLISH_CAP: the noise
   amplitude, far under the 0.25 mm detail floor, so no intended feature can be erased.
2. **Crisp detail** (`sharpen`): on feature faces (normals turning > finish_metrics.FEATURE_DEG within ~0.2 mm:
   edges, ridges, scale rims, fins, hair strands, feathers) guided normal filtering (Zhang et al. 2015): each face
   takes the normal of the most consistent patch around it, so a soft transition snaps to its two flanks and the
   vertices rebuild a crisp crease. Patches are 0.12 mm across, so features ≥ 0.25 mm are kept and re-cut.
   Each vertex moves at most SHARPEN_CAP.
3. **Even repeated elements** (`regularise`): beads, milgrain and domed scales found by finish_metrics (bumps on a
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

import time

import numpy as np
import trimesh
from scipy.sparse import coo_matrix, csr_matrix
from scipy.spatial import cKDTree

try:  # engine/ on sys.path (CI runs tests from engine/) or the package layout
    import finish_metrics as FM
except ImportError:  # pragma: no cover
    from . import finish_metrics as FM

POLISH_CAP = 0.04         # mm: Tripo's wobble is 3–8 µm RMS, 0.02–0.04 peak (finish_metrics noise on the bench)
SHARPEN_CAP = 0.12        # mm: a soft Tripo edge sits up to ~0.1 mm inside the crisp corner it stands for
REGULARISE_CAP = 0.30     # mm: a bead moved to an even pitch, a bump raised or lowered to the family's height
MAX_VOLUME_CHANGE = 0.01  # after the volume restore: anything more means a step took metal away
PATCH_MM = 0.12           # guided patches: under half the 0.25 mm detail floor
MIN_EDGE_MM = 0.02        # subdivide no finer
MAX_EDGE_MM = 0.06        # coarser meshes are subdivided first, so a 0.25 mm feature spans ≥ 4 edges


# --- spec ---------------------------------------------------------------------------------------------------------

def _get(spec, key, default=None):
    if spec is None:
        return default
    if isinstance(spec, dict):
        return spec.get(key, default)
    return getattr(spec, key, default)


def is_ring(spec) -> bool:
    """A ring (canonical frame: finger axis Y, head +Z) unless the spec names another piece."""
    if _get(spec, "ring") is not None:
        return bool(_get(spec, "ring"))
    piece = _get(spec, "piece")
    pt = _get(piece, "type") if piece is not None else _get(spec, "piece_type")
    return pt is None or str(pt).startswith("ring")


# --- mesh helpers -------------------------------------------------------------------------------------------------

def _face_adjacency_vertex(F: np.ndarray, n_v: int) -> tuple[np.ndarray, np.ndarray]:
    """Pairs (i, j) of faces sharing at least one vertex (both directions, self included)."""
    m = len(F)
    inc = csr_matrix((np.ones(3 * m, np.float32), (np.repeat(np.arange(m), 3), F.ravel())), shape=(m, n_v))
    ff = (inc @ inc.T).tocoo()
    return ff.row.astype(np.int64), ff.col.astype(np.int64)


def _normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-18)[:, None], 0.5 * a


def _weighted_mean(rows, cols, w, X, m):
    out = np.zeros((m, X.shape[1]))
    for k in range(X.shape[1]):
        out[:, k] = np.bincount(rows, w * X[cols, k], minlength=m)
    return out


def _unit(X):
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-18)


def vertex_update(V, F, Nt, iters: int = 20, movable=None):
    """Move vertices so the faces take the target normals Nt (Sun et al. 2007): each vertex steps to the mean of its
    projections onto the planes (centroid, target normal) of its faces."""
    V = V.copy()
    fi = np.repeat(np.arange(len(F)), 3)
    vi = F.ravel()
    deg = np.bincount(vi, minlength=len(V)).astype(float)
    for _ in range(iters):
        C = V[F].mean(1)
        proj = np.einsum("ij,ij->i", Nt[fi], C[fi] - V[vi])[:, None] * Nt[fi]
        d = np.stack([np.bincount(vi, proj[:, k], minlength=len(V)) for k in range(3)], 1) / np.maximum(deg, 1)[:, None]
        if movable is not None:
            d[~movable] = 0
        V += d
    return V


def cap_displacement(V0, V, cap):
    d = V - V0
    n = np.linalg.norm(d, axis=1)
    k = np.minimum(1.0, cap / np.maximum(n, 1e-18))
    return V0 + d * k[:, None], float(n.max(initial=0))


def subdivide_to(mesh: trimesh.Trimesh, max_edge: float = MAX_EDGE_MM, max_faces: int = 4_000_000):
    """Midpoint-subdivide (watertight-safe) until the mean edge is ≤ max_edge or the face budget is reached."""
    m = mesh
    rounds = 0
    while m.edges_unique_length.mean() > max_edge and 4 * len(m.faces) <= max_faces:
        v, f = trimesh.remesh.subdivide(m.vertices, m.faces)
        m = trimesh.Trimesh(v, f, process=False)
        rounds += 1
    return m, rounds


def protect_mask(mesh: trimesh.Trimesh, protect) -> np.ndarray:
    """Faces to leave untouched: a boolean face mask, or every face within 0.02 mm of a given CAD mesh."""
    if protect is None:
        return np.zeros(len(mesh.faces), bool)
    if isinstance(protect, np.ndarray) and protect.dtype == bool and len(protect) == len(mesh.faces):
        return protect
    cad = protect if isinstance(protect, trimesh.Trimesh) else trimesh.util.concatenate(list(protect))
    pts, _ = trimesh.sample.sample_surface(cad, int(min(2_000_000, max(20000, cad.area / 0.02 ** 2))), seed=3)
    d, _ = cKDTree(pts).query(mesh.triangles_center, workers=-1)
    return d < 0.03


# --- 1. mirror polish ---------------------------------------------------------------------------------------------

def polish(mesh: trimesh.Trimesh, iters: int = 20, sigma_r: float = 0.35, sigma_s: float | None = None,
           frozen=None, cap: float = POLISH_CAP):
    """Feature-preserving smoothing: bilateral normal filter + vertex update, every vertex within `cap`."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    N, A = _normals(V0, F)
    C = V0[F].mean(1)
    r, c = _face_adjacency_vertex(F, len(V0))
    sigma_s = sigma_s or float(np.linalg.norm(C[r] - C[c], axis=1).mean()) * 1.2
    ws = (A[c] * np.exp(-np.sum((C[r] - C[c]) ** 2, 1) / (2 * sigma_s ** 2))).astype(np.float32)
    W = csr_matrix((ws, (r, c)), shape=(len(F), len(F)))  # fixed structure; the range weight changes the data
    order = np.lexsort((c, r))
    r, c, ws = r[order], c[order], ws[order]
    W.sort_indices()
    Nf = N.astype(np.float32)
    for _ in range(iters):
        W.data = ws * np.exp(-np.sum((Nf[r] - Nf[c]) ** 2, 1) / (2 * sigma_r ** 2))
        Nf = _unit(W @ Nf).astype(np.float32)
    Nf = Nf.astype(float)
    if frozen is not None:
        Nf[frozen] = N[frozen]
    movable = None if frozen is None else ~np.isin(np.arange(len(V0)), F[frozen].ravel())
    V = vertex_update(V0, F, Nf, 20, movable)
    V, dmax = cap_displacement(V0, V, cap)
    out = trimesh.Trimesh(V, F, process=False)
    return out, {"iters": iters, "sigma_r": sigma_r, "sigma_s_mm": round(sigma_s, 4),
                 "max_move_mm": round(min(dmax, cap), 4), "mean_move_mm": round(float(np.linalg.norm(V - V0, axis=1).mean()), 5)}


# --- 2. crisp detail ----------------------------------------------------------------------------------------------

def feature_faces(mesh: trimesh.Trimesh, radius: float = 0.2, deg: float = FM.FEATURE_DEG) -> np.ndarray:
    """Faces whose normals turn more than `deg` within `radius` (same skin): edges, ridges, rims, strands."""
    N = np.asarray(mesh.face_normals)
    C = np.asarray(mesh.triangles_center)
    tree = cKDTree(C)
    out = np.zeros(len(C), bool)
    for s in FM._chunks(len(C), 20000):
        _, idx, ok = FM._neighbours(tree, C[s], 48, radius)
        out[s] = FM._spread(N[s], N, idx, ok) > deg
    return out


def sharpen(mesh: trimesh.Trimesh, mask=None, patch: float = PATCH_MM, iters: int = 3, inner: int = 4,
            sigma_r: float = 0.25, frozen=None, cap: float = SHARPEN_CAP):
    """Guided normal filtering on the feature faces (and a 1-patch margin), then the vertex update."""
    V0, F = np.asarray(mesh.vertices, float), np.asarray(mesh.faces)
    N, A = _normals(V0, F)
    C = V0[F].mean(1)
    if mask is None:
        mask = feature_faces(mesh)
    if frozen is not None:
        mask = mask & ~frozen
    if mask.sum() == 0:
        return mesh, {"feature_faces": 0}
    tree = cKDTree(C)
    zone = np.zeros(len(F), bool)
    zone[mask] = True
    near = tree.query_ball_point(C[mask], patch, workers=-1, return_length=False)
    zone[np.unique(np.concatenate([np.asarray(n, np.int64) for n in near]))] = True
    zi = np.flatnonzero(zone)
    k = 32
    d, idx = tree.query(C[zi], k=k, distance_upper_bound=patch, workers=-1)
    ok = np.isfinite(d)
    idx = np.where(ok, idx, zi[:, None])
    sig_s = patch / 2
    ws = np.where(ok, A[idx] * np.exp(-np.where(ok, d, 0) ** 2 / (2 * sig_s ** 2)), 0.0)
    Nf = N.copy()
    for _ in range(iters):
        # patch consistency of every zone face: the normal dispersion of its patch (same skin)
        same = ok & (np.einsum("nkj,nj->nk", Nf[idx], Nf[zi]) > 0.3)
        pm = (Nf[idx] * (ws * same)[..., None]).sum(1)
        H = 1 - np.linalg.norm(pm, axis=1) / np.maximum((ws * same).sum(1), 1e-18)
        pmu = _unit(pm)
        Hall = np.full(len(F), np.inf)
        Hall[zi] = H
        Gall = Nf.copy()
        Gall[zi] = pmu
        # guidance: the mean normal of the most consistent patch the face belongs to (among its neighbours)
        cand = np.where(same, Hall[idx], np.inf)
        best = idx[np.arange(len(zi)), np.argmin(cand, 1)]
        G = Gall[best]
        Gz = np.zeros_like(Nf)
        Gz[zi] = G
        Gz[~zone] = Nf[~zone]
        for _ in range(inner):
            wr = np.exp(-np.sum((G[:, None, :] - Gz[idx]) ** 2, -1) / (2 * sigma_r ** 2))
            new = _unit((Nf[idx] * (ws * wr * same)[..., None]).sum(1) + 1e-12 * Nf[zi])
            Nf[zi] = np.where(mask[zi, None], new, Nf[zi])
    movable = np.zeros(len(V0), bool)
    movable[F[mask].ravel()] = True
    if frozen is not None:
        movable[F[frozen].ravel()] = False
    V = vertex_update(V0, F, Nf, 25, movable)
    V, dmax = cap_displacement(V0, V, cap)
    return trimesh.Trimesh(V, F, process=False), {
        "feature_faces": int(mask.sum()), "feature_frac": round(float(mask.mean()), 4), "patch_mm": patch,
        "max_move_mm": round(min(dmax, cap), 4), "mean_move_mm": round(float(np.linalg.norm(V - V0, axis=1)[movable].mean()), 5)}


# --- 3. even repeated elements ------------------------------------------------------------------------------------

def _cap_profile(r, D, H):
    """Spherical cap of base diameter D and height H, evaluated at radius r (0 outside)."""
    R = (D * D / 4 + H * H) / (2 * H)
    return np.where(r <= D / 2, np.sqrt(np.maximum(R * R - r * r, 0)) - (R - H), 0.0)


def _rows(cent: np.ndarray, pitch: float):
    """Chains of elements (each linked to ≤ 2 neighbours within 1.5 pitch): ordered index lists of ≥ 4."""
    tree = cKDTree(cent)
    d, nb = tree.query(cent, k=min(3, len(cent)))
    links = {i: [int(j) for dj, j in zip(d[i, 1:], nb[i, 1:]) if dj <= 1.5 * pitch] for i in range(len(cent))}
    links = {i: [j for j in v if i in links[j]] for i, v in links.items()}  # mutual
    seen, rows = set(), []
    for start in [i for i, v in links.items() if len(v) == 1]:
        if start in seen:
            continue
        row, prev, cur = [start], -1, start
        while True:
            nxt = [j for j in links[cur] if j != prev]
            if len(links[cur]) > 2 or not nxt or nxt[0] in row:
                break
            prev, cur = cur, nxt[0]
            row.append(cur)
        seen.update(row)
        if len(row) >= 4 and all(len(links[i]) <= 2 for i in row):
            rows.append(row)
    return rows


def regularise(mesh: trimesh.Trimesh, frozen=None, cap: float = REGULARISE_CAP, seed: int = 0):
    """Beads, milgrain and domed scales to one size and an even pitch (see the module docstring)."""
    V0 = np.asarray(mesh.vertices, float)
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
        if len(members) < FM.MIN_FAMILY:
            rep[scale] = {"applied": False, "elements": len(els), "in_rows": len(members), "before": before}
            continue
        D = float(np.median([e["diameter"] for e in members]))
        H = float(np.median([e["height"] for e in members]))
        cent = np.array([e["centre"] for e in members])
        nrm = np.array([e["normal"] for e in members])
        new = cent.copy()
        pitch = float(np.median(FM.neighbour_spacing(cent)))
        rows = _rows(cent, pitch)
        for row in rows:
            X = cent[row]
            seg = np.linalg.norm(np.diff(X, axis=0), axis=1)
            t = np.concatenate([[0], np.cumsum(seg)])
            even = np.linspace(0, t[-1], len(row))
            new[row] = np.stack([np.interp(even, t, X[:, k]) for k in range(3)], 1)
        # vertices near any old or new element: base height and normal, then the target cap height
        reach = 0.5 * max(D, max(e["diameter"] for e in members)) + 2 * s
        vt = cKDTree(V0)
        near = np.unique(np.concatenate([np.asarray(vt.query_ball_point(np.vstack([cent, new]), reach, workers=-1,
                                                                        return_length=False)[i], np.int64)
                                         for i in range(2 * len(cent))]))
        if frozen is not None:
            near = near[~np.isin(near, np.asarray(mesh.faces)[frozen].ravel())]
        if len(near) == 0:
            continue
        _, _, h, _, bn = FM.heights(cloud, cfg["base_r"], cfg["spacing"], query=(V0[near], vn[near]))
        tgt = np.zeros(len(near))
        ct = cKDTree(new)
        dd, kk = ct.query(V0[near], k=min(3, len(new)))
        for j in range(dd.shape[1]):
            q = V0[near] - new[kk[:, j]]
            r = np.linalg.norm(q - np.einsum("ij,ij->i", q, nrm[kk[:, j]])[:, None] * nrm[kk[:, j]], axis=1)
            tgt = np.maximum(tgt, _cap_profile(r, D, H))
        inside = (h > 0.5 * cfg["h_min"]) | (tgt > 0)
        delta = np.where(inside, tgt - np.maximum(h, 0) * (tgt == 0) - h * (tgt > 0), 0.0)
        delta = np.clip(delta, -cap, cap)
        V[near] += delta[:, None] * bn
        moved[near[inside]] = True
        after = FM.regularity([dict(e, diameter=D, centre=new[i].tolist()) for i, e in enumerate(members)])
        rep[scale] = {"applied": True, "elements": len(els), "in_rows": len(members), "rows": len(rows),
                      "diameter_mm": round(D, 4), "height_mm": round(H, 4), "pitch_mm": round(pitch, 4),
                      "before": before, "target": after, "vertices_moved": int(inside.sum()),
                      "max_move_mm": round(float(np.abs(delta).max(initial=0)), 4)}
    return trimesh.Trimesh(V, np.asarray(mesh.faces), process=False), rep


# --- 4. volume restore --------------------------------------------------------------------------------------------

def restore_volume(mesh: trimesh.Trimesh, target: float, frozen=None):
    """A uniform offset along the vertex normals so the volume is the input's again (gauges kept)."""
    dv = target - mesh.volume
    delta = dv / mesh.area
    V = np.asarray(mesh.vertices, float) + delta * np.asarray(mesh.vertex_normals)
    if frozen is not None:
        fv = np.unique(np.asarray(mesh.faces)[frozen].ravel())
        V[fv] = mesh.vertices[fv]
    return trimesh.Trimesh(V, np.asarray(mesh.faces), process=False), round(float(delta), 5)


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
    # the better half: the one with less residual noise after polishing (finish_metrics on each half's faces)
    noise = {}
    for keep in (+1, -1):
        sub = mesh.submesh([np.flatnonzero(side == keep)], append=True)
        noise[keep] = FM.curvature_noise(sub)["noise_um"] or np.inf if len(sub.faces) > 100 else np.inf
    keep = min(noise, key=noise.get)
    out = S.mirror_half(mesh, pl, keep)
    h = S.harm(mesh, out, pl)
    rep |= {"keep_side": int(keep), "half_noise_um": {str(k): v for k, v in noise.items()}, "harm": h}
    if not h["ok"]:
        return mesh, rep | {"applied": False, "why": "mirroring a half would erase or move metal"}
    after = S.find_plane(out, pl.normal, axis=(0, 1.0, 0) if ring else None)
    return out, rep | {"applied": True, "rms_after_mm": round(after.rms_mm, 4)}


# --- castability --------------------------------------------------------------------------------------------------

RANK = {"pass": 0, "warn": 1, "fail": 2}


def castability(mesh, ring=True):
    import castability as C
    rep, _ = C.analyse(np.asarray(mesh.triangles, np.float64), kind="ring" if ring else None, scale=1.0)
    return rep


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
    tb = ((before.get("checks", {}).get("thickness", {}) or {}).get("thickness_mm") or {}).get("p1")
    ta = ((after.get("checks", {}).get("thickness", {}) or {}).get("thickness_mm") or {}).get("p1")
    if tb is not None and ta is not None and ta < tb - 0.02:
        why.append(f"thinnest wall p1 {tb} → {ta} mm")
    return not why, why


# --- the step -----------------------------------------------------------------------------------------------------

def apply(mesh: trimesh.Trimesh, spec=None, *, protect=None, check_castability: bool = True, measure: bool = True,
          steps=("polish", "sharpen", "regularise", "symmetry")) -> tuple[trimesh.Trimesh, dict]:
    """House-level finish of a sculpted (Tripo-kept) mesh in mm. Returns (mesh, report); the input mesh comes back
    unchanged when a guard says the finish would harm it."""
    t0 = time.time()
    ring = is_ring(spec)
    sym = _get(spec, "symmetry")
    rep = {"steps": {}, "ring": ring, "spec_symmetry": sym, "faces_in": len(mesh.faces)}
    if not mesh.is_watertight:
        return mesh, rep | {"applied": False, "why": "input not watertight (repair runs first)"}
    vol0 = float(mesh.volume)
    m, rounds = subdivide_to(mesh)
    rep["subdivided"] = rounds
    frozen = protect_mask(m, protect if protect is not None else _get(spec, "protect"))
    frozen = frozen if frozen.any() else None
    rep["protected_faces"] = int(frozen.sum()) if frozen is not None else 0
    if measure:
        rep["before"] = FM.score(m, ring, symmetric=None if sym is None else sym == "mirror")
    if "polish" in steps:
        m, rep["steps"]["polish"] = polish(m, frozen=frozen)
    if "sharpen" in steps:
        m, rep["steps"]["sharpen"] = sharpen(m, frozen=frozen)
    if "regularise" in steps:
        m, rep["steps"]["regularise"] = regularise(m, frozen=frozen)
    m, rep["volume_offset_mm"] = restore_volume(m, vol0, frozen)
    if "symmetry" in steps and sym is not None:
        m2, rep["steps"]["symmetry"] = exact_mirror(m, sym, ring)
        if rep["steps"]["symmetry"].get("applied"):
            m = m2
    dv = float(m.volume / vol0 - 1)
    rep["volume_change"] = round(dv, 5)
    rep["watertight"] = bool(m.is_watertight)
    problems = []
    if not m.is_watertight:
        problems.append("not watertight")
    if abs(dv) > MAX_VOLUME_CHANGE:
        problems.append(f"volume {dv:+.3%}")
    if check_castability and not problems:
        cb, ca = castability(mesh, ring), castability(m, ring)
        ok, why = not_worse(cb, ca)
        rep["castability"] = {"before": cb.get("verdict"), "after": ca.get("verdict"), "not_worse": ok, "why": why,
                              "checks_before": {k: v.get("verdict") for k, v in (cb.get("checks") or {}).items()},
                              "checks_after": {k: v.get("verdict") for k, v in (ca.get("checks") or {}).items()}}
        if not ok:
            problems.extend(why)
    if measure:
        rep["after"] = FM.score(m, ring, symmetric=None if sym is None else sym == "mirror")
        rep["grade_before"], rep["grade_after"] = FM.grade(rep["before"]), FM.grade(rep["after"])
    rep["faces_out"] = len(m.faces)
    rep["seconds"] = round(time.time() - t0, 1)
    if problems:
        return mesh, rep | {"applied": False, "why": "; ".join(problems)}
    return m, rep | {"applied": True}
