"""Seat detector: find the stones on an AI (Tripo) mesh and measure them (#113).

Image-to-3D never gives seats. It melts pavé into a bump or cell texture 0.05–0.3 mm deep whose rhythm is
the stone pitch (COMPLEX_BENCHMARK §3: 'pavé melted into a bump texture' on every pavé piece), and it
models a set stone (a centre, an eye, a cabochon) as a dome of metal. Both are measurable:

1. **Bump field h.** Dense surface samples; h = n · (X_fine − X_coarse), the difference of two
   normal-consistent Gaussian smoothings (σ 0.12 and 0.7 mm). A smooth sculpt has h ≈ 0 up to a slow
   curvature bias; a melted pavé field has h oscillating at the stone pitch.
2. **Texture energy E.** The RMS of h over a 0.8 mm ball. The pavé region is where E is high over most
   of a 1.5 mm ball: those faces form the region, split into connected fields (`pave_fields`).
3. **Pitch → stone width.** Local maxima of h (smoothed at σ 0.25) inside a field are the melted stone
   tops; their density gives the hex pitch (√(A / (n √3/2)), capped by the nearest-neighbour p90), and the stone is pitch − 0.05 (CONVENTIONS §3,
   pitch D + 0.05), snapped to a standard melee size.
4. **Domes.** Set stones larger than melee are bumps at a larger scale (h at σ 1.5): a dome whose rim
   is a circle of width w ≈ the stone (`domes`).
5. **Matching to the DesignSpec.** The reading's groups are matched by role (#113): pavé groups take
   the fields (all of them when there is one pavé group, largest first otherwise); a centre is the
   largest, highest dome; eyes and accents take the remaining domes on the motif.

`seat_mm(detection)` gives `recommend.recommend(..., seat_mm=…)`'s input. All lengths are mm.

    det = detect(mesh, spec)
    rec = recommend.recommend(spec, us_size=7, seat_mm=seat_mm(det))
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import seats

RULES = {
    "spacing": 0.05,        # sample spacing of the bump field (melee 0.8–1.5 → ≥ 16 samples per stone)
    "sigma_fine": 0.2,      # band-pass low edge: removes the 0.04–0.16 mm Tripo facets and sample noise
    "sigma_coarse": 0.5,    # band-pass high edge: a melee stone (0.8–1.5) is 2–3 σ; the sculpt's form and creases pass
    "energy_r": 0.8,        # RMS of h over this ball
    "energy_min": 0.011,    # E above this is texture (smooth Tripo sculpt: E p50 0.005–0.007; melted pavé 0.012–0.03)
    "vote_r": 1.5,          # region: share of E > energy_min within this ball …
    "vote_min": 0.40,       # … at least this
    "field_min_mm2": 6.0,   # smaller patches are chasing, fur or noise, not a pavé field
    "peak_sigma": 0.25,     # stone tops: maxima of h smoothed at this scale …
    "peak_r": 0.40,         # … the highest within this radius
    "pave_gap": 0.05,       # pitch = D + 0.05 (CONVENTIONS §3)
    "melee_range": (0.8, 2.0),
    "dome_sigma": 1.6,      # set stones: bumps at this scale
    "dome_h_min": 0.25,     # a dome stands at least this proud of the coarse surface
}


@dataclass
class Field:
    """Dense samples of a mesh with the bump field."""
    P: np.ndarray
    N: np.ndarray
    fid: np.ndarray
    h: np.ndarray
    E: np.ndarray | None = None


@dataclass
class PaveField:
    face_mask: np.ndarray
    area_mm2: float
    pitch_mm: float | None
    stone_mm: float | None
    peaks: np.ndarray
    centroid: np.ndarray
    normal: np.ndarray
    nn_p10_p50_p90: list


@dataclass
class Dome:
    point: np.ndarray
    normal: np.ndarray
    width_mm: float
    height_mm: float


@dataclass
class Detection:
    fields: list[PaveField]
    domes: list[Dome]
    groups: list[dict] = field(default_factory=list)
    report: dict = field(default_factory=dict)


# --- the bump field --------------------------------------------------------------------------------

def _voxel_mean(P, N, h):
    key = np.floor(P / h).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    cnt = np.bincount(inv)
    Q = np.stack([np.bincount(inv, P[:, i]) for i in range(3)], 1) / cnt[:, None]
    QN = np.stack([np.bincount(inv, N[:, i]) for i in range(3)], 1)
    QN /= np.linalg.norm(QN, axis=1, keepdims=True) + 1e-12
    return Q, QN


def _smooth(P, N, Q, QN, sig, k, chunk=200_000):
    """Gaussian mean of Q around each P, over neighbours facing the same way (thin parts keep both faces)."""
    tree = cKDTree(Q)
    out = np.empty_like(P)
    for s in range(0, len(P), chunk):
        p, n = P[s:s + chunk], N[s:s + chunk]
        d, idx = tree.query(p, k=k, distance_upper_bound=3 * sig, workers=-1)
        ok = np.isfinite(d)
        idx = np.where(ok, idx, 0)
        w = np.exp(-(np.where(ok, d, 0) / sig) ** 2) * ok * (np.einsum("ijk,ik->ij", QN[idx], n) > 0.5)
        ws = w.sum(1, keepdims=True)
        m = np.einsum("ij,ijk->ik", w, Q[idx]) / np.maximum(ws, 1e-12)
        out[s:s + chunk] = np.where(ws > 1e-9, m, p)
    return out


def bump_field(mesh: trimesh.Trimesh, spacing: float = RULES["spacing"], seed: int = 0,
               max_samples: int = 1_500_000) -> Field:
    """Samples and h, the band-pass height at the melee scale: n · (X(σ_fine) − X(σ_coarse))."""
    sp = max(spacing, math.sqrt(mesh.area / max_samples))
    P, fid = trimesh.sample.sample_surface_even(mesh, int(mesh.area / sp ** 2), radius=0.7 * sp, seed=seed)
    P = np.asarray(P, float)
    N = np.asarray(mesh.face_normals[fid], float)
    Q1, Q1N = _voxel_mean(P, N, max(sp, 0.25 * RULES["sigma_fine"]))
    Q2, Q2N = _voxel_mean(P, N, max(sp, 0.2 * RULES["sigma_coarse"]))
    X1 = _smooth(P, N, Q1, Q1N, RULES["sigma_fine"], 64)
    X2 = _smooth(P, N, Q2, Q2N, RULES["sigma_coarse"], 160)
    h = np.einsum("ij,ij->i", X1 - X2, N)
    F = Field(P, N, np.asarray(fid), h)
    F.X = X1
    return F


def _ball_stats(F: Field, centres_idx, r, values, k=200):
    """Mean and RMS-about-the-mean of `values` over the normal-consistent ball around each sample."""
    tree = cKDTree(F.P)
    mu = np.empty(len(centres_idx))
    rms = np.empty(len(centres_idx))
    for s in range(0, len(centres_idx), 100_000):
        ci = centres_idx[s:s + 100_000]
        d, idx = tree.query(F.P[ci], k=k, distance_upper_bound=r, workers=-1)
        ok = np.isfinite(d)
        idx = np.where(ok, idx, 0)
        ag = ok & (np.einsum("ijk,ik->ij", F.N[idx], F.N[ci]) > 0.5)
        v = values[idx]
        c = np.maximum(ag.sum(1), 1)
        m = (v * ag).sum(1) / c
        mu[s:s + 100_000] = m
        rms[s:s + 100_000] = np.sqrt(((v - m[:, None]) ** 2 * ag).sum(1) / c)
    return mu, rms


def quadric_residual(P, N, X, centres, r, k=256, chunk=20_000):
    """RMS residual of a least-squares quadric height field fitted around each centre over the
    normal-consistent samples within r. Smooth curvature (a dome, a fillet, a shank edge) is absorbed by the
    quadric; the bump-groove rhythm of melted pavé is not."""
    tree = cKDTree(X)
    out = np.zeros(len(centres))
    for s in range(0, len(centres), chunk):
        ci = centres[s:s + chunk]
        c, n = X[ci], N[ci]
        d, idx = tree.query(c, k=k, distance_upper_bound=r, workers=-1)
        ok = np.isfinite(d)
        idx = np.where(ok, idx, 0)
        ok &= np.einsum("ijk,ik->ij", N[idx], n) > 0.5
        e1 = np.cross(n, np.where(np.abs(n[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]))
        e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
        e2 = np.cross(n, e1)
        rel = X[idx] - c[:, None]
        x, y, z = (np.einsum("ijk,ik->ij", rel, e) for e in (e1, e2, n))
        A = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1) * ok[..., None]
        AtA = np.einsum("ijk,ijl->ikl", A, A) + 1e-6 * np.eye(6)
        Atz = np.einsum("ijk,ij->ik", A, z * ok)
        coef = np.linalg.solve(AtA, Atz[..., None])[..., 0]
        res = (z - np.einsum("ijk,ik->ij", A, coef)) * ok
        cnt = ok.sum(1)
        out[s:s + chunk] = np.where(cnt >= 24, np.sqrt((res ** 2).sum(1) / np.maximum(cnt, 1)), 0.0)
    return out


def texture_energy(F: Field, r: float = RULES["energy_r"], stride: int = 3) -> np.ndarray:
    """E: the quadric residual RMS over r of the denoised samples (X at σ_fine), at every sample."""
    sub = np.arange(0, len(F.P), stride)
    X = F.X if getattr(F, "X", None) is not None else F.P
    e = quadric_residual(F.P, F.N, X, sub, r, k=int(min(320, max(64, math.pi * r * r / (0.06 ** 2) / 2))))
    E = e[cKDTree(F.P[sub]).query(F.P, workers=-1)[1]]
    F.E = E
    return E


# --- pavé fields -----------------------------------------------------------------------------------

def _face_components(mesh, mask):
    adj = mesh.face_adjacency
    keep = mask[adj[:, 0]] & mask[adj[:, 1]]
    a, b = adj[keep, 0], adj[keep, 1]
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(mask), len(mask)))
    _, lab = connected_components(g, directed=False)
    lab = np.where(mask, lab, -1)
    return lab


def stone_peaks(F: Field, sel: np.ndarray, sigma: float = RULES["peak_sigma"], r: float = RULES["peak_r"]):
    """Indices of the melted stone tops among the samples `sel`."""
    idx = np.nonzero(sel)[0]
    if len(idx) < 20:
        return idx[:0]
    tree = cKDTree(F.P[idx])
    d, nb = tree.query(F.P[idx], k=64, distance_upper_bound=2 * sigma, workers=-1)
    ok = np.isfinite(d)
    nb = np.where(ok, nb, 0)
    w = np.exp(-(np.where(ok, d, 0) / sigma) ** 2) * ok
    hs = (w * F.h[idx][nb]).sum(1) / np.maximum(w.sum(1), 1e-12)
    d2, nb2 = tree.query(F.P[idx], k=96, distance_upper_bound=r, workers=-1)
    ok2 = np.isfinite(d2)
    hmax = np.where(ok2, hs[np.where(ok2, nb2, 0)], -np.inf).max(1)
    is_peak = (hs >= hmax - 1e-12) & (hs > np.percentile(hs, 35))
    return idx[is_peak]


def snap_melee(d: float) -> float:
    return float(seats.snap_stone(d))


def texture_samples(F: Field) -> np.ndarray:
    """Samples inside a melted-texture region: E above energy_min over most of a vote_r ball."""
    E = F.E if F.E is not None else texture_energy(F)
    hot = (E > RULES["energy_min"]).astype(float)
    sub = np.arange(0, len(F.P), 4)
    vote, _ = _ball_stats(F, sub, RULES["vote_r"], hot, k=400)
    vote = vote[cKDTree(F.P[sub]).query(F.P, workers=-1)[1]]
    return vote >= RULES["vote_min"]


def face_labels(mesh, F: Field, sel: np.ndarray, k: int = 6) -> np.ndarray:
    tree = cKDTree(F.P)
    d, idx = tree.query(mesh.triangles_center, k=k, workers=-1)
    ok = np.einsum("ijk,ik->ij", F.N[idx], mesh.face_normals) > 0.3
    v = (sel[idx] & ok).sum(1)
    return v * 2 > np.maximum(ok.sum(1), 1)


def pave_fields(mesh: trimesh.Trimesh, F: Field, min_mm2: float = RULES["field_min_mm2"],
                sel: np.ndarray | None = None) -> list[PaveField]:
    """Connected pavé fields on the mesh from a per-sample label (default: the texture alone)."""
    sel = texture_samples(F) if sel is None else sel
    # faces: the label of the nearest normal-consistent sample (dense meshes have more faces than samples)
    fm = face_labels(mesh, F, sel)
    lab = _face_components(mesh, fm)
    areas = mesh.area_faces
    out = []
    for c in np.unique(lab[lab >= 0]):
        m = lab == c
        A = float(areas[m].sum())
        if A < min_mm2:
            continue
        s_in = m[F.fid]
        pk = stone_peaks(F, s_in)
        if len(pk) >= 4:
            nn = cKDTree(F.P[pk]).query(F.P[pk], 2)[0][:, 1]
            q = np.percentile(nn, [10, 50, 90])
            # hex lattice: one stone per √3/2 p² of surface. The density pitch is robust to the extra
            # noise maxima that shorten the nearest-neighbour spacing; the NN p90 bounds it.
            pitch = float(min(math.sqrt(A / (len(pk) * math.sqrt(3) / 2)), q[2]))
        else:
            q, pitch = [None] * 3, None
        stone = None
        if pitch is not None:
            lo, hi = RULES["melee_range"]
            stone = snap_melee(min(hi, max(lo, pitch - RULES["pave_gap"])))
        n = (mesh.face_normals[m] * areas[m][:, None]).sum(0)
        out.append(PaveField(m, A, pitch, stone, F.P[pk], mesh.triangles_center[m].mean(0),
                             n / (np.linalg.norm(n) + 1e-12),
                             [None if v is None else round(float(v), 3) for v in q]))
    out.sort(key=lambda f: -f.area_mm2)
    return out


# --- the photo: sparkle through the photo-matched pose ---------------------------------------------

PHOTO = {
    "speck_contrast": 0.06,   # a speck: a local maximum ≥ 0.06 brighter than its 0.35 mm surround
    "speck_window": 0.30,     # … the highest within 0.3 mm
    "density_sigma": 0.8,     # specks per mm², averaged over 0.8 mm
    "density_min": 1.8,       # pavé: ≥ 1.8 specks/mm² (polished gold 0.2–0.6, faceted metal ≤ 1.3 on the bench)
    "density_max_metal": 0.9, # visible and below this: polished metal, vetoes the texture
    "refine": ((-15, 16, 5), (-15, 16, 5), (-10, 11, 5)),
}


def photo_mask(rgba) -> np.ndarray:
    a = np.asarray(rgba)
    if a.ndim == 3 and a.shape[2] == 4:
        return a[..., 3] > 127
    from PIL import Image
    g = np.asarray(Image.fromarray(a[..., :3] if a.ndim == 3 else a).convert("L")).astype(float)
    return g < 245  # white studio background


def sparkle_density(rgba, px_per_mm: float) -> np.ndarray:
    """Specks per mm² at every photo pixel: set diamonds throw many small bright facet glints, polished metal
    a few broad highlights (bench-complex-v1 photos)."""
    from scipy import ndimage
    a = np.asarray(rgba).astype(float) / 255.0
    rgb = a[..., :3] if a.ndim == 3 else np.repeat(a[..., None], 3, -1)
    al = photo_mask(rgba)
    L = rgb @ np.array([0.299, 0.587, 0.114])
    m = al.astype(float)

    def nc(x, sg):
        return ndimage.gaussian_filter(x * m, sg) / np.maximum(ndimage.gaussian_filter(m, sg), 1e-3)
    ppm = float(px_per_mm)
    Ls = ndimage.gaussian_filter(L, max(0.8, 0.06 * ppm))
    loc = Ls - nc(L, 0.35 * ppm)
    w = max(3, int(PHOTO["speck_window"] * ppm)) | 1
    inner = ndimage.binary_erosion(al, iterations=int(0.3 * ppm) + 1)
    spk = (Ls >= ndimage.maximum_filter(Ls, w)) & (loc > PHOTO["speck_contrast"]) & inner
    return np.where(al, nc(spk.astype(float), PHOTO["density_sigma"] * ppm) * ppm ** 2, 0.0)


def _view_points(P, az, el, rl):
    import judge
    p = P @ judge.view_rotation(az, el).T
    c, s_ = math.cos(math.radians(rl)), math.sin(math.radians(rl))
    return np.stack([c * p[:, 0] - s_ * p[:, 1], s_ * p[:, 0] + c * p[:, 1], p[:, 2]], 1)


def photo_pose(mesh_pts: np.ndarray, mask: np.ndarray, top: int = 4) -> list[dict]:
    """Candidate poses (azim, elev, roll) of the mesh in the photo, best silhouette IoU first: the judge's
    view-sphere search, each of the `top` distinct best refined on a 5° grid."""
    import judge
    bank = judge.silhouette_bank(mesh_pts, res=64)
    t = judge._mask_desc(mask, 64)
    descs, params = bank
    iou = (descs & t).sum((1, 2)) / np.maximum((descs | t).sum((1, 2)), 1)
    seeds = []
    for i in np.argsort(-iou):
        az, el, rl = params[i]
        if all(abs(((az - a + 180) % 360) - 180) > 30 or abs(el - e) > 25 for a, e, _ in seeds):
            seeds.append((az, el, rl))
        if len(seeds) >= top:
            break
    t96 = judge._mask_desc(mask, 96)
    out = []
    for az0, el0, rl0 in seeds:
        best = None
        for da in range(*PHOTO["refine"][0]):
            for de in range(*PHOTO["refine"][1]):
                for dr in range(*PHOTO["refine"][2]):
                    q = _view_points(mesh_pts, az0 + da, max(-89, min(89, el0 + de)), rl0 + dr)
                    m = _silhouette(q, 192)
                    d = judge._mask_desc(m, 96)
                    v = (d & t96).sum() / max(1, (d | t96).sum())
                    if best is None or v > best["iou"]:
                        best = {"iou": float(v), "azim": az0 + da, "elev": max(-89, min(89, el0 + de)), "roll": rl0 + dr}
        out.append(best)
    out.sort(key=lambda b: -b["iou"])
    return out


def _silhouette(q, k):
    from scipy import ndimage
    x, y = q[:, 0], q[:, 1]
    span = max(np.ptp(x), np.ptp(y)) or 1.0
    ij = np.floor(np.stack([(x - x.min()) / span, (y.max() - y) / span], 1) * (k - 1)).astype(int)
    m = np.zeros((k, k), bool)
    m[ij[:, 1], ij[:, 0]] = True
    return ndimage.binary_closing(m, iterations=2)


def project_to_photo(F: Field, pose: dict, mask: np.ndarray, pixel_mm: float = 0.12):
    """(photo pixel (u, v) per sample, visible flag, photo px per mm) for a pose: the mesh's projected bbox
    mapped onto the photo mask's bbox (the silhouette match's own normalisation), visibility by z-buffer."""
    q = _view_points(F.P, pose["azim"], pose["elev"], pose["roll"])
    ys, xs = np.nonzero(mask)
    span_m = max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
    span_p = max(np.ptp(xs), np.ptp(ys))
    ppm = span_p / span_m
    cxm, cym = (q[:, 0].min() + q[:, 0].max()) / 2, (q[:, 1].min() + q[:, 1].max()) / 2
    cxp, cyp = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    u = cxp + (q[:, 0] - cxm) * ppm
    v = cyp - (q[:, 1] - cym) * ppm
    # visibility: within 0.15 mm of the front-most sample of its pixel_mm cell, and facing the camera
    gi = np.floor((q[:, 0] - q[:, 0].min()) / pixel_mm).astype(np.int64)
    gj = np.floor((q[:, 1] - q[:, 1].min()) / pixel_mm).astype(np.int64)
    key = gi * (gj.max() + 1) + gj
    zmax = np.full(key.max() + 1, -np.inf)
    np.maximum.at(zmax, key, q[:, 2])
    import judge
    nz = (F.N @ judge.view_rotation(pose["azim"], pose["elev"]).T)[:, 2]
    vis = (q[:, 2] >= zmax[key] - 0.15) & (nz > 0.15)
    return np.stack([u, v], 1), vis, ppm


def photo_samples(F: Field, rgba, tex: np.ndarray | None = None, poses=None):
    """Per-sample pavé evidence from the photo: (pavé, metal, info). pavé = visible and sparkling; metal =
    visible and plainly polished. Of the candidate poses, the one whose sparkle agrees best with the mesh
    texture wins (it resolves the front/back ambiguity of a silhouette)."""
    mask = photo_mask(rgba)
    sub = F.P[:: max(1, len(F.P) // 60000)]
    poses = poses or photo_pose(sub, mask)
    best = None
    for pose in poses:
        uv, vis, ppm = project_to_photo(F, pose, mask)
        dens = sparkle_density(rgba, ppm) if best is None or abs(ppm - best[4]) > 0.5 else best[5]
        h, w = dens.shape
        ui = np.clip(np.round(uv[:, 0]).astype(int), 0, w - 1)
        vi = np.clip(np.round(uv[:, 1]).astype(int), 0, h - 1)
        inside = mask[vi, ui]
        d = np.where(vis & inside, dens[vi, ui], np.nan)
        pave = vis & inside & (d >= PHOTO["density_min"])
        metal = vis & inside & (d < PHOTO["density_max_metal"])
        agree = 0.0
        if tex is not None and (vis & inside).any():
            vi_ = vis & inside
            agree = float(np.mean(pave[vi_] == tex[vi_]))
        score = pose["iou"] + 0.5 * agree
        if best is None or score > best[0]:
            best = (score, pave, metal, {"pose": pose, "agree_with_texture": round(agree, 3),
                                         "visible_share": round(float((vis & inside).mean()), 3),
                                         "px_per_mm": round(float(ppm), 2)}, ppm, dens)
    return best[1], best[2], best[3]


# --- domes (set stones) ----------------------------------------------------------------------------

def domes(mesh: trimesh.Trimesh, F: Field, min_w: float = 1.5, max_w: float = 10.0) -> list[Dome]:
    """Bumps at the set-stone scale: maxima of the large-scale height that stand ≥ dome_h_min proud.
    Width = 2 × the radius where the height has fallen to half (a dome's rim)."""
    sig = RULES["dome_sigma"]
    Q, QN = _voxel_mean(F.P, F.N, 0.3)
    Xc = _smooth(Q, QN, Q, QN, 2.5 * sig, 128)
    Xf = _smooth(Q, QN, Q, QN, 0.3, 32)
    H = np.einsum("ij,ij->i", Xf - Xc, QN)
    tree = cKDTree(Q)
    d, nb = tree.query(Q, k=128, distance_upper_bound=sig, workers=-1)
    ok = np.isfinite(d)
    Hn = np.where(ok, H[np.where(ok, nb, 0)], -np.inf)
    peak = (H >= Hn.max(1) - 1e-12) & (H > RULES["dome_h_min"])
    out = []
    for i in np.nonzero(peak)[0]:
        idx = tree.query_ball_point(Q[i], max_w / 2)
        idx = np.array([j for j in idx if QN[j] @ QN[i] > 0.0])
        r = np.linalg.norm(Q[idx] - Q[i], axis=1)
        half = idx[H[idx] < 0.5 * H[i]]
        if len(half) == 0:
            continue
        w = 2 * float(np.percentile(np.linalg.norm(Q[half] - Q[i], axis=1), 5))
        if min_w <= w <= max_w and r.max() > w / 2:
            out.append(Dome(Q[i], QN[i], w, float(H[i])))
    out.sort(key=lambda d: -d.width_mm)
    return out


# --- matching to the DesignSpec --------------------------------------------------------------------

def _groups(spec):
    if spec is None:
        return []
    out = []
    for g in getattr(spec, "stones", []) or []:
        get = (lambda k, g=g: g.get(k)) if isinstance(g, dict) else (lambda k, g=g: getattr(g, k, None))
        out.append({k: get(k) for k in ("role", "shape", "count", "arrangement", "setting", "size_rel")})
    return out


def match(fields: list[PaveField], ds: list[Dome], spec=None) -> list[dict]:
    """One entry per DesignSpec stone group: what was found on the mesh for it."""
    gs = _groups(spec)
    pave_i = [i for i, g in enumerate(gs) if g["arrangement"] in ("pave_field", "halo", "line", "row", "scatter")
              and g["shape"] == "round" and g["role"] in ("melee", "halo", "accent", "side")]
    out = []
    free_fields = list(range(len(fields)))
    for j, i in enumerate(pave_i):
        take = free_fields if j == len(pave_i) - 1 else free_fields[:1]
        free_fields = [f for f in free_fields if f not in take]
        fl = [fields[f] for f in take]
        widths = [f.stone_mm for f in fl if f.stone_mm]
        areas = [f.area_mm2 for f in fl if f.stone_mm]
        w = float(np.average(widths, weights=areas)) if widths else None
        out.append({"group": i, **gs[i], "found": "pave_fields" if fl else "none", "fields": take,
                    "width_mm": round(snap_melee(w), 2) if w else None,
                    "area_mm2": round(float(sum(f.area_mm2 for f in fl)), 1)})
    used = set()
    for i, g in enumerate(gs):
        if i in pave_i:
            continue
        cand = [k for k in range(len(ds)) if k not in used]
        if g["role"] == "centre":
            cand.sort(key=lambda k: -ds[k].width_mm)
        n = int(g.get("count") or 1)
        take = cand[:n]
        used.update(take)
        out.append({"group": i, **g, "found": "domes" if take else "none", "domes": take,
                    "width_mm": round(float(np.median([ds[k].width_mm for k in take])), 2) if take else None})
    out.sort(key=lambda e: e["group"])
    return out


def bore_facing(mesh: trimesh.Trimesh, F: Field) -> np.ndarray | None:
    """Samples on a ring's finger side (no pavé inside a shank), or None when the piece has no bore."""
    try:
        import judge
        bore = judge.find_bore(F.P[:: max(1, len(F.P) // 80000)])
    except Exception:
        bore = None
    if not bore:
        return None
    z = np.asarray(bore["axis"], float)
    z /= np.linalg.norm(z)
    q = F.P - np.asarray(bore["center"], float)
    rad = q - np.outer(q @ z, z)
    rad /= np.linalg.norm(rad, axis=1, keepdims=True) + 1e-9
    return np.einsum("ij,ij->i", F.N, rad) < -0.3


def pave_label(mesh, F: Field, photo=None):
    """Per-sample pavé label: the texture region, confirmed and extended by the photo when one is given.
    A texture patch is kept when the photo sees it sparkle (or cannot see it at all and it joins one that
    does); a patch the photo sees as polished metal is dropped; sparkle without texture is added (Tripo
    smoothed the stones away). Ring bore faces never take pavé."""
    tex = texture_samples(F)
    info = {"texture_share": round(float(tex.mean()), 3)}
    bore = bore_facing(mesh, F)
    if photo is None:
        lab = tex
    else:
        pav, met, pinfo = photo_samples(F, photo, tex)
        info |= pinfo
        lab = (tex & ~met) | pav
        # close the label over 0.6 mm (sparkle and texture interleave at the stone pitch)
        sub = np.arange(0, len(F.P), 4)
        vote, _ = _ball_stats(F, sub, 0.6, lab.astype(float), k=200)
        lab = vote[cKDTree(F.P[sub]).query(F.P, workers=-1)[1]] >= 0.5
        info["photo_pave_share"] = round(float(pav.mean()), 3)
        F.photo_pave, F.photo_metal = pav, met
    if bore is not None:
        lab &= ~bore
        info["bore_faces_excluded"] = True
    return lab, info


def keep_confirmed(fields: list[PaveField], F: Field, min_share: float = 0.25, min_mm2: float = 2.0):
    """With a photo: keep the fields the photo confirms (sparkle on ≥ min_share of their visible part, or
    ≥ min_mm2 of sparkle), and the fields the photo cannot see."""
    if not hasattr(F, "photo_pave"):
        return fields
    out = []
    a_per = None
    for f in fields:
        s_in = f.face_mask[F.fid]
        a_per = f.area_mm2 / max(1, s_in.sum())
        seen = s_in & (F.photo_pave | F.photo_metal)
        pv = (s_in & F.photo_pave).sum()
        if seen.sum() == 0 or pv / seen.sum() >= min_share or pv * a_per >= min_mm2:
            out.append(f)
    return out


def detect(mesh: trimesh.Trimesh, spec=None, photo=None, with_domes: bool = True) -> Detection:
    """photo: the customer's photo (RGBA with the preprocess mask, or RGB on white), optional."""
    F = bump_field(mesh)
    texture_energy(F)
    lab, linfo = pave_label(mesh, F, photo)
    fl = keep_confirmed(pave_fields(mesh, F, sel=lab), F)
    ds = domes(mesh, F) if with_domes else []
    det = Detection(fl, ds, match(fl, ds, spec))
    det.report = {
        "samples": int(len(F.P)), "label": linfo, "energy_p50_p90": np.percentile(F.E, [50, 90]).round(4).tolist(),
        "fields": [{"area_mm2": round(f.area_mm2, 1), "pitch_mm": None if f.pitch_mm is None else round(f.pitch_mm, 3),
                    "stone_mm": f.stone_mm, "peaks": int(len(f.peaks)), "nn_p10_p50_p90": f.nn_p10_p50_p90,
                    "centroid": np.round(f.centroid, 2).tolist()} for f in fl],
        "domes": [{"width_mm": round(d.width_mm, 2), "height_mm": round(d.height_mm, 3),
                   "point": np.round(d.point, 2).tolist()} for d in ds[:12]],
        "groups": det.groups,
    }
    det.field = F
    return det


def seat_mm(det: Detection) -> dict[int, float]:
    """{stone-group index: measured width} for recommend.recommend(seat_mm=…)."""
    return {g["group"]: float(g["width_mm"]) for g in det.groups if g.get("width_mm")}
