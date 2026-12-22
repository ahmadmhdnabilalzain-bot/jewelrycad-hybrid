"""House-level surface-finish metrics of engine/finish.py (#197; ledger #52/#54).

The launch gate's own finish metrics are engine/finish_metrics.py (#196, part C: the engine vs the designer file of
the same design); finish.apply reports those too. This module holds the finish's calibrated house bar against the
whole designer set (analysis/FINISH_RESULTS.md §3), at the scales the finish works on.

A high-jewellery house file (Van Cleef & Arpels, Cartier) reads as: mirror-polished plain metal, crisp edges and
ridges, exact mirror symmetry where the design is symmetric, and machine-even beads, milgrain and scale rows. Tripo's
sculpts read as the opposite: a lumpy skin, blob detail, a lopsided figure and uneven beads. Four numbers measure it,
each on area-uniform surface samples with their facet normals, so they do not depend on the tessellation (a coarse
designer STL and a 2 M-face Tripo mesh are measured the same way). All lengths are mm.

- `curvature_noise(mesh)`: RMS residual (µm) of a local quadric fit within NOISE_R = 0.12 mm (graded; also reported
  at 0.3 mm for the longer-wave terracing) on **plain metal** (points whose
  neighbourhood normals stay within FEATURE_DEG of each other). A quadric absorbs the intended curvature, so what is
  left is the AI's surface wobble. Median over plain points (`noise_um`) and its 90th percentile.
- `edge_crispness(mesh)`: on **feature** points (normal turn > FEATURE_DEG within ~0.17 mm: edges, ridges, scale
  rims, hair strands), the local turn radius 1 / max(normal angle / distance) (`edge_radius_mm`, median). A crisp
  CAD edge turns within a few samples (≈ 0.1 mm); a Tripo blob edge over 0.4–0.8 mm.
- `symmetry_error(mesh, ring)`: `symmetry.find_plane` on the left/right plane (rings: through the finger axis of the
  canonical frame), `rms_mm` of the truncated mirror distance on the head. Only meaningful for a symmetric design.
- `repeated_elements(mesh)`: bumps standing out of a robust local quadric base (beads, milgrain, pavé beads,
  domed scales), grouped into a family of similar size and linked into rows or fields; coefficient of variation of
  their size (`cv_size`) and of the pitch along their rows (`cv_spacing`; n/a for a field such as pavé beads).
  Needs ≥ MIN_FAMILY elements, else `n/a`.

`score(mesh, ring, symmetric)` runs all four and `grade(metrics)` compares them with `HOUSE`, the house-level
bounds calibrated on the designer STLs of training-data-v1 (`analysis/FINISH_RESULTS.md` §2: every designer file
inside, every raw Tripo GLB outside). `grade` returns {metric: pass|fail|n/a} and `house_level` (no fail; None: nothing measured).

    m = finish_surface.score(mesh, ring=True, symmetric=True)
    finish_surface.grade(m)["house_level"]
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

FEATURE_DEG = 30.0      # a neighbourhood whose normals spread more than this is a feature, not plain metal
MAX_SAMPLES = 3_000_000
N_QUERY = 40_000
MIN_FAMILY = 8          # repeated elements: fewer than this is not a row or a field

# House-level bounds, calibrated on the 49 designer STLs of training-data-v1 against 15 raw Tripo GLBs (bench-complex-v1
# and the single-image training pairs), workflow `finish` run 39544471515, analysis/FINISH_RESULTS.md §3:
# - noise_um 0.6: designer median 0.10, p90 0.37; 46/49 designer files under it (KOCANLı filigree and 1.stl, listed
#   twice, are rough at 0.12 mm); 12/15 raw Tripo over it (CB16, CB17 smooth at this scale, CB18 has no plain metal)
# - edge_radius_mm 0.25, cv_size 0.21, cv_spacing 0.26: the designer maximum (every designer file inside)
# - symmetry_rms_mm 0.11: the designer maximum over symmetric designs (mirror match 1.0, score ≥ 0.95)
HOUSE = {
    "noise_um": 0.6,
    "edge_radius_mm": 0.25,
    "symmetry_rms_mm": 0.11,
    "cv_size": 0.21,
    "cv_spacing": 0.26,
}
# Where the designer files sit (median / p90), for reports: house bounds say "within the designer range", these say
# "where a typical designer file is".
DESIGNER = {"noise_um": (0.10, 0.37), "edge_radius_mm": (0.091, 0.165), "cv_size": (0.107, 0.203),
            "cv_spacing": (0.18, 0.25), "symmetry_rms_mm": (0.046, 0.074)}


# --- sampling ---------------------------------------------------------------------------------------------------

def samples(mesh: trimesh.Trimesh, spacing: float, seed: int = 0, cap: int = MAX_SAMPLES):
    """Area-uniform surface samples about `spacing` apart, with their facet normals; (points, normals, spacing)."""
    area = float(mesh.area)
    n = int(min(cap, max(2000, area / spacing ** 2)))
    pts, fi = trimesh.sample.sample_surface(mesh, n, seed=seed)
    nrm = np.asarray(mesh.face_normals)[fi]
    return np.asarray(pts, float), np.asarray(nrm, float), float(np.sqrt(area / n))


def _queries(n_pts: int, n: int = N_QUERY, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.sort(rng.choice(n_pts, size=min(n, n_pts), replace=False))


def _neighbours(tree: cKDTree, q: np.ndarray, k: int, r: float):
    d, i = tree.query(q, k=k, distance_upper_bound=r, workers=-1)
    ok = np.isfinite(d)
    i = np.where(ok, i, 0)
    return d, i, ok


def _frame(n: np.ndarray):
    """Tangent bases (u, v) for unit normals n (rows)."""
    a = np.where(np.abs(n[:, :1]) < 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 1.0, 0]]))
    u = np.cross(n, a)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    return u, np.cross(n, u)


def quadric_fit(q, qn, P, N, idx, ok, robust: int = 0, same_side: float = 0.3):
    """Least-squares height field h = a + bu + cv + du² + euv + fv² around each query point q (frame of its normal
    qn), over the neighbours idx/ok whose normal agrees (dot > same_side: the opposite skin of a thin wall is not
    part of this surface). robust > 0: Tukey re-weighting passes, so a bead does not pull its own base.
    Returns (coefficients (n, 6), residuals (n, k), weights (n, k), frame u, v)."""
    u, v = _frame(qn)
    D = P[idx] - q[:, None, :]
    x, y = np.einsum("nkj,nj->nk", D, u), np.einsum("nkj,nj->nk", D, v)
    h = np.einsum("nkj,nj->nk", D, qn)
    w = (ok & (np.einsum("nkj,nj->nk", N[idx], qn) > same_side)).astype(float)
    A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
    for it in range(robust + 1):
        AtA = np.einsum("nki,nk,nkj->nij", A, w, A) + 1e-9 * np.eye(6)
        Atb = np.einsum("nki,nk,nk->ni", A, w, h)
        coef = np.linalg.solve(AtA, Atb[..., None])[..., 0]
        res = h - np.einsum("nki,ni->nk", A, coef)
        if it < robust:
            s = 1.4826 * np.median(np.abs(np.where(w > 0, res, np.nan)), axis=1, keepdims=True)
            s = np.nan_to_num(s, nan=1.0) + 1e-6
            c = 4.685 * s
            w = (w > 0) * np.clip(1 - (res / c) ** 2, 0, None) ** 2
    return coef, res, w, u, v


def _chunks(n, size=4000):
    return [slice(a, min(n, a + size)) for a in range(0, n, size)]


# --- 1. curvature noise on plain metal --------------------------------------------------------------------------

def _spread(qn, N, idx, ok):
    """Largest angle (deg) between each query normal and its same-surface neighbours (dot > -0.5: not the far
    skin of a thin wall)."""
    dots = np.einsum("nkj,nj->nk", np.take(N, idx, axis=0), qn)   # np.take: the same rows, 2.5x faster (#312)
    dots = np.where(ok & (dots > -0.5), dots, 1.0)
    return np.degrees(np.arccos(np.clip(dots.min(1), -1, 1)))


NOISE_R = 0.12        # graded: a designer export's facets (0.2–1 mm) barely register; the AI wobble (0.1–0.3 mm) does
NOISE_R_COARSE = 0.3  # reported: the AI's longer-wave terracing (steps 0.3–0.5 mm apart)


def curvature_noise(mesh: trimesh.Trimesh, radius: float = NOISE_R, seed: int = 0, coarse: float | None = NOISE_R_COARSE) -> dict:
    out = _noise(mesh, radius, seed)
    if coarse:
        c = _noise(mesh, coarse, seed)
        out.update(noise_coarse_um=c["noise_um"], noise_coarse_p90_um=c["noise_p90_um"])
    return out


PLAIN_R = 0.3   # plain metal is decided at this scale: a 0.25 mm filigree wire is a feature here, not plain metal


def _noise(mesh, radius, seed, plain_r=PLAIN_R):
    P, N, s = samples(mesh, radius / 6.5, seed)
    tree = cKDTree(P)
    qi = _queries(len(P))
    rms, spread, kmax = np.empty(len(qi)), np.empty(len(qi)), np.empty(len(qi))
    Pc, Nc, _ = samples(mesh, plain_r / 6.5, seed + 3)
    tc = cKDTree(Pc)
    for c in _chunks(len(qi)):
        q, qn = P[qi[c]], N[qi[c]]
        _, idx, ok = _neighbours(tree, q, 128, radius)
        coef, res, w, _, _ = quadric_fit(q, qn, P, N, idx, ok)
        rms[c] = np.sqrt((w * res ** 2).sum(1) / np.maximum(w.sum(1), 1))
        _, idc, okc = _neighbours(tc, q, 128, plain_r)
        spread[c] = _spread(qn, Nc, idc, okc)
        # principal curvatures of the fit: 2 x eigenvalues of [[d, e/2], [e/2, f]]
        d_, e_, f_ = coef[:, 3], coef[:, 4] / 2, coef[:, 5]
        kmax[c] = 2 * (np.abs(d_ + f_) / 2 + np.sqrt(((d_ - f_) / 2) ** 2 + e_ ** 2))
    # plain metal is gently curved: a quadric cannot follow a 0.13 mm wire within 0.12 mm (≈ 1 µm of pure fit error)
    plain = (spread <= FEATURE_DEG) & (kmax <= 1 / (2 * radius))
    vals = rms[plain] * 1000
    return {"noise_um": round(float(np.median(vals)), 3) if len(vals) >= 50 else None,
            "noise_p90_um": round(float(np.percentile(vals, 90)), 3) if len(vals) >= 50 else None,
            "plain_frac": round(float(plain.mean()), 4), "spacing_mm": round(s, 4), "radius_mm": radius,
            "plain_r_mm": plain_r}


# --- 2. edge crispness ------------------------------------------------------------------------------------------

def denoised_normals(P, N, tree, r: float):
    """Facet normals averaged over r on the same skin: the AI's normal jitter (a 3 µm wobble at 0.1 mm turns the
    facets by ≈ 10°) would otherwise read as a crisp turn."""
    out = np.empty_like(N)
    for c in _chunks(len(P), 20000):
        _, idx, ok = _neighbours(tree, P[c], 24, r)
        nb = N[idx] * (ok & (np.einsum("nkj,nj->nk", N[idx], N[c]) > 0.3))[..., None]
        m = nb.sum(1) + 1e-9 * N[c]
        out[c] = m / np.linalg.norm(m, axis=1, keepdims=True)
    return out


def edge_crispness(mesh: trimesh.Trimesh, spacing: float = 0.03, seed: int = 0) -> dict:
    P, N, s = samples(mesh, spacing, seed)
    tree = cKDTree(P)
    N = denoised_normals(P, N, tree, 1.6 * s)
    qi = _queries(len(P))
    R = 6 * s
    rad, spread = np.full(len(qi), np.inf), np.empty(len(qi))
    for c in _chunks(len(qi)):
        q, qn = P[qi[c]], N[qi[c]]
        d, idx, ok = _neighbours(tree, q, 128, R)
        spread[c] = _spread(qn, N, idx, ok)
        dots = np.einsum("nkj,nj->nk", N[idx], qn)
        ang = np.arccos(np.clip(dots, -1, 1))
        use = ok & (dots > -0.5) & (d >= 2.0 * s)
        rate = np.where(use, ang / np.where(use, d, 1.0), 0.0).max(1)
        rad[c] = 1.0 / np.maximum(rate, 1e-6)
    feat = spread > FEATURE_DEG
    vals = rad[feat]
    return {"edge_radius_mm": round(float(np.median(vals)), 4) if len(vals) >= 50 else None,
            "edge_radius_p25_mm": round(float(np.percentile(vals, 25)), 4) if len(vals) >= 50 else None,
            "feature_frac": round(float(feat.mean()), 4), "spacing_mm": round(s, 4)}


# --- 3. symmetry error ------------------------------------------------------------------------------------------

def symmetry_error(mesh: trimesh.Trimesh, ring: bool = True) -> dict:
    import symmetry as S
    if ring:
        pl = S.find_plane(mesh, (1.0, 0, 0), axis=(0, 1.0, 0))
        name = "x"
    else:
        name, pl = S.detect(mesh, ring=False)[0]
    return {"plane": name, "symmetry_rms_mm": round(pl.rms_mm, 4), "score": round(pl.score, 4),
            "match": round(pl.match, 4), "normal": [round(float(x), 4) for x in pl.normal],
            "offset": round(pl.offset, 4)}


# --- 4. repeated elements ---------------------------------------------------------------------------------------

SCALES = {  # base radius, sample spacing, element diameter range, min height (mm)
    "beads": dict(base_r=0.9, spacing=0.05, d=(0.25, 1.1), h_min=0.06),
    "scales": dict(base_r=2.0, spacing=0.10, d=(0.9, 3.0), h_min=0.10),
}


def heights(mesh_or_pts, base_r: float, spacing: float, seed: int = 0, query=None, base_keep=None):
    """Signed height of samples (or of `query` points with normals) above a robust local quadric base fitted on a
    coarse cloud within base_r: positive = standing out (a bead, a scale dome). Returns (points, normals, h, spacing,
    base normal). base_keep: mask of the base cloud to fit on (known bumps left out, so they do not lift it)."""
    if isinstance(mesh_or_pts, trimesh.Trimesh):
        P, N, s = samples(mesh_or_pts, spacing, seed)
        B, BN, _ = samples(mesh_or_pts, base_r / 7, seed + 7)
    else:
        P, N, s, B, BN = mesh_or_pts
    if query is not None:
        P, N = query
    if base_keep is not None:
        B, BN = B[base_keep], BN[base_keep]
    tree = cKDTree(B)
    h = np.empty(len(P))
    bn = np.empty_like(N)
    for c in _chunks(len(P), 3000):
        q, qn = P[c], N[c]
        _, idx, ok = _neighbours(tree, q, 160, base_r)
        nb = BN[idx] * (ok & (np.einsum("nkj,nj->nk", BN[idx], qn) > 0.0))[..., None]
        fn = nb.sum(1) + 1e-9 * qn   # the base's own normal: a bead flank's tilted normal would skew the height
        fn /= np.linalg.norm(fn, axis=1, keepdims=True)
        coef, _, w, u, v = quadric_fit(q, fn, B, BN, idx, ok, robust=2)
        qn = fn
        h[c] = -coef[:, 0]   # the query point sits at height 0 in its own frame: the base is at coef[0]
        g = qn - coef[:, 1:2] * u - coef[:, 2:3] * v  # base surface normal at the query (gradient of h)
        bn[c] = g / np.linalg.norm(g, axis=1, keepdims=True)
    return P, N, h, s, bn


def _components(P, h, s, cfg, bn):
    """Connected sets of samples standing ≥ h_min above the base: round ones inside the diameter range."""
    up = np.flatnonzero(h > cfg["h_min"])
    if len(up) < 3:
        return []
    pairs = cKDTree(P[up]).query_pairs(1.8 * s, output_type="ndarray")
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(up), len(up)))
    _, lab = connected_components(g, directed=False)
    out = []
    order = np.argsort(lab)
    for grp in np.split(order, np.flatnonzero(np.diff(lab[order])) + 1):
        if len(grp) < 6:
            continue
        ids = up[grp]
        d = 2 * np.sqrt(len(ids) * s * s / np.pi)
        if not cfg["d"][0] <= d <= cfg["d"][1]:
            continue
        X = P[ids]
        c = X.mean(0)
        ev = np.linalg.eigvalsh(np.cov((X - c).T))
        if ev[1] < 0.35 * ev[2]:   # elongated: a ridge or a rim, not a bead
            continue
        nrm = bn[ids].mean(0)
        nrm /= np.linalg.norm(nrm)
        out.append({"centre": (c - nrm * float(np.mean(h[ids]))).tolist(), "peak": P[ids[np.argmax(h[ids])]].tolist(),
                    "diameter": float(d), "height": float(h[ids].max()), "n": int(len(ids)), "normal": nrm.tolist()})
    return out


def find_elements(mesh: trimesh.Trimesh, scale: str = "beads", seed: int = 0, cloud=None, refine: float = 2.5) -> list[dict]:
    """Bumps of the `scale` family: connected sample sets standing ≥ h_min above the base, round, inside the
    diameter range. Found on the coarse cloud, then re-measured on samples `refine`× finer around each bump (a
    0.4 mm bead is ~50 coarse samples, ±10 % in size; ~300 fine ones). Each: centre (on the base), diameter
    (area-equivalent), height, n samples, normal."""
    cfg = SCALES[scale]
    P, N, h, s, bn = heights(cloud if cloud is not None else mesh, cfg["base_r"], cfg["spacing"], seed)
    els = _components(P, h, s, cfg, bn)
    if not els or not refine:
        return els
    if cloud is None:
        B, BN, _ = samples(mesh, cfg["base_r"] / 7, seed + 7)
    else:
        B, BN = cloud[3], cloud[4]
    Pf, Nf, sf = samples(mesh, cfg["spacing"] / refine, seed + 11)
    cent = np.array([e["centre"] for e in els])
    reach = np.array([0.75 * e["diameter"] + 2 * s for e in els])
    d, k = cKDTree(cent).query(Pf, workers=-1)
    near = d < reach[k]
    if near.sum() < 10:
        return els
    Q, QN, hq, _, bq = heights((None, None, None, B, BN), cfg["base_r"], cfg["spacing"], query=(Pf[near], Nf[near]))
    return _components(Q, hq, sf, cfg, bq)


def family(elements: list[dict], tol: float = 0.35) -> list[dict]:
    """The largest group of elements whose diameter is within ±tol of its median: one bead or scale size."""
    if not elements:
        return []
    d = np.array([e["diameter"] for e in elements])
    best = []
    for m in np.unique(np.round(d, 3)):
        grp = [e for e in elements if abs(e["diameter"] / m - 1) <= tol]
        if len(grp) > len(best):
            best = grp
    med = np.median([e["diameter"] for e in best])
    return [e for e in best if abs(e["diameter"] / med - 1) <= tol]


def clusters(fam: list[dict], gap: float = 1.0) -> list[list[int]]:
    """Rows and fields: elements linked when the gap between their rims is under `gap` × their diameter. Scattered
    spots (a panther's rosettes) stay apart; milgrain, pavé beads and scale rows chain up."""
    if len(fam) < 2:
        return [[i] for i in range(len(fam))]
    c = np.array([e["centre"] for e in fam])
    d = np.array([e["diameter"] for e in fam])
    pairs = cKDTree(c).query_pairs(float((1 + gap) * d.max()), output_type="ndarray")
    if len(pairs):
        dist = np.linalg.norm(c[pairs[:, 0]] - c[pairs[:, 1]], axis=1)
        lim = (1 + gap) * 0.5 * (d[pairs[:, 0]] + d[pairs[:, 1]])
        pairs = pairs[dist <= lim]
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(fam), len(fam)))
    _, lab = connected_components(g, directed=False)
    return sorted([list(np.flatnonzero(lab == k)) for k in np.unique(lab)], key=len, reverse=True)


def neighbour_spacing(c: np.ndarray) -> np.ndarray:
    """Centre distance to the nearest element, plus to the second nearest when it is a true neighbour (within
    1.5× the nearest: a row's other side, a field's next cell; not the element two steps along at a row's end)."""
    if len(c) < 2:
        return np.zeros(0)
    d = cKDTree(c).query(c, k=min(3, len(c)))[0]
    out = [d[:, 1]]
    if d.shape[1] > 2:
        out.append(d[d[:, 2] <= 1.5 * d[:, 1], 2])
    return np.concatenate(out)


def rows(cent: np.ndarray, pitch: float | None = None, min_len: int = 4) -> list[list[int]]:
    """Chains of elements (mutual nearest neighbours, each linked to ≤ 2 within 1.5 × the pitch): milgrain, a bead
    row, a scale row. Ordered index lists of ≥ min_len. A field (pavé beads shared around stones) is not a row."""
    if len(cent) < min_len:
        return []
    if pitch is None:
        pitch = float(np.median(cKDTree(cent).query(cent, k=2)[0][:, 1]))
    d, nb = cKDTree(cent).query(cent, k=min(3, len(cent)))
    links = {i: [int(j) for dj, j in zip(d[i, 1:], nb[i, 1:]) if dj <= 1.5 * pitch] for i in range(len(cent))}
    links = {i: [j for j in v if i in links[j]] for i, v in links.items()}
    seen, out = set(), []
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
        if len(row) >= min_len:
            out.append(row)
    return out


def regularity(fam: list[dict]) -> dict:
    """Size variation over the repeated elements that form rows or fields (≥ MIN_FAMILY in clusters of ≥ 3), and
    spacing variation along their rows (consecutive pitches; a pavé field has no rows, so its spacing is n/a)."""
    cl = [g for g in clusters(fam) if len(g) >= 3]
    members = [fam[i] for g in cl for i in g]
    if len(members) < MIN_FAMILY:
        return {"n": len(members), "cv_size": None, "cv_spacing": None}
    d = np.array([e["diameter"] for e in members])
    out = {"n": len(members), "clusters": len(cl), "diameter_mm": round(float(np.median(d)), 4),
           "cv_size": round(float(d.std() / d.mean()), 4), "cv_spacing": None, "rows": 0}
    steps = []
    for g in cl:
        c = np.array([fam[i]["centre"] for i in g])
        for r in rows(c):
            steps.append(np.linalg.norm(np.diff(c[r], axis=0), axis=1))
    if steps and sum(len(x) for x in steps) >= MIN_FAMILY - 1:
        sp = np.concatenate(steps)
        out.update(rows=len(steps), pitch_mm=round(float(np.median(sp)), 4),
                   cv_spacing=round(float(sp.std() / sp.mean()), 4))
    return out


def repeated_elements(mesh: trimesh.Trimesh, seed: int = 0) -> dict:
    out = {}
    for scale in SCALES:
        out[scale] = regularity(family(find_elements(mesh, scale, seed)))
    best = max(out.values(), key=lambda r: r["n"] if r["cv_size"] is not None else -1)
    out["cv_size"], out["cv_spacing"] = best["cv_size"], best["cv_spacing"]
    return out


# --- all four, graded -------------------------------------------------------------------------------------------

def score(mesh: trimesh.Trimesh, ring: bool = True, symmetric: bool | None = None, seed: int = 0) -> dict:
    """The four metrics. symmetric: the design reading (None = unknown → symmetry measured but not graded)."""
    m = {"noise": curvature_noise(mesh, seed=seed), "edges": edge_crispness(mesh, seed=seed),
         "repeated": repeated_elements(mesh, seed=seed), "symmetric": symmetric}
    m["symmetry"] = symmetry_error(mesh, ring)
    return m


def flat(m: dict) -> dict:
    return {"noise_um": m["noise"]["noise_um"], "edge_radius_mm": m["edges"]["edge_radius_mm"],
            "symmetry_rms_mm": m["symmetry"]["symmetry_rms_mm"] if m.get("symmetric") else None,
            "cv_size": m["repeated"]["cv_size"], "cv_spacing": m["repeated"]["cv_spacing"]}


def grade(m: dict, house: dict = HOUSE) -> dict:
    f = flat(m)
    g = {k: ("n/a" if v is None else ("pass" if v <= house[k] else "fail")) for k, v in f.items()}
    graded = [v for v in g.values() if v != "n/a"]
    g["house_level"] = all(v == "pass" for v in graded) if graded else None  # None: nothing could be measured
    return g
