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
4. **Domes.** Set stones larger than melee are bumps at a larger scale (h at σ 1.5), found by `domes`. The
   bump's half-height width locates the stone but does not size it: it saturates near the 2.5 σ smoothing
   scale (synth prong stones 4.0–7.3 mm all read 2.8–3.3), so it never sizes a stone. A ring's claw-set centre
   is sized by its **crown** (`crown_width`, seeded at the top of the head by `head_apex_domes`): the up-facing
   cap connected to the apex (normals within 40° of +Z), projected, kept only as a disc round the seed. Exact
   on synth prong and bezel rings (11/12 within 2 %, one declined). Everything else is located, not sized,
   and the photo size stands (analysis/SEAT_WIDTH.md).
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
    "field_group_min": 10,  # a row/line/scatter this short is single stones, not a field: panther's 6 bead-set 1.8s
                            # read 1.1 off the texture, scrollband's 4 claw-set 2.0s 0.8 (analysis/SEAT_WIDTH.md)
    "crown_angle": 40.0,    # crown: faces within this of the dome normal (a brilliant's crown is 34°, the girdle 90°)
    "crown_reach": 7.0,     # … within this of the apex
    "crown_disc": 1.35,     # … a disc: p95 radius ≤ this × the area-equivalent radius (a disc: 0.97)
    "crown_centred": 0.75,  # … the seed inside it: within this × that radius of its centre (a table is flat: the seed
                            # can sit anywhere on it)
    "apex_band": 1.5,       # ring centre: crown seeds among the up-facing faces this close below the top of the head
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
    width_mm: float               # the bump's half-height width: locates, does not size (module doc, 4)
    height_mm: float
    stone_mm: float | None = None  # the crown's width (crown_width), None when the crown is not a clean disc
    apex: bool = False             # found at the top of a ring's head (head_apex_domes): only a centre takes it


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
    "refine": ((-10, 11, 5), (-10, 11, 5), (-5, 6, 5)),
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
    """Candidate poses (azim, elev, roll) of the mesh in the photo, best first: the judge's view-sphere search
    (64 px), then each of the `top` distinct best refined on a 5° grid at 256 px, ranked by IoU less 0.01 × the
    outline's p95 distance in px."""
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
    tf = judge._mask_desc(mask, 256)
    dt_t = _outline_dt(tf)
    out = []
    for az0, el0, rl0 in seeds:
        best = None
        for da in range(*PHOTO["refine"][0]):
            for de in range(*PHOTO["refine"][1]):
                for dr in range(*PHOTO["refine"][2]):
                    el = max(-89, min(89, el0 + de))
                    d = judge._mask_desc(_silhouette(_view_points(mesh_pts, az0 + da, el, rl0 + dr), 512), 256)
                    v = (d & tf).sum() / max(1, (d | tf).sum())
                    if best is None or v > best["iou"]:
                        best = {"iou": float(v), "azim": az0 + da, "elev": el, "roll": rl0 + dr, "_d": d}
        d = best.pop("_d")
        # outline distance (px of 256): a silhouette and its near-mirror differ in small protrusions (a snout,
        # an ear) that the IoU barely sees
        best["outline_p95"] = round(float(max(np.percentile(dt_t[_outline(d)], 95),
                                              np.percentile(_outline_dt(d)[_outline(tf)], 95))), 2)
        out.append(best)
    out.sort(key=lambda b: -(b["iou"] - 0.01 * b["outline_p95"]))
    return out


def _outline(b):
    from scipy import ndimage
    return b & ~ndimage.binary_erosion(b)


def _outline_dt(b):
    from scipy import ndimage
    return ndimage.distance_transform_edt(~_outline(b))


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


def photo_view(F: Field, rgba, tex: np.ndarray | None = None, poses=None) -> dict:
    """The photo-matched view: pose, each sample's photo pixel, visibility and the sparkle labels. Of the
    candidate poses (photo_pose), the best silhouette at 256 px with the closest outline wins."""
    mask = photo_mask(rgba)
    sub = F.P[:: max(1, len(F.P) // 60000)]
    poses = poses or photo_pose(F.P[:: max(1, len(F.P) // 200_000)], mask, top=6)
    best, dens = None, None
    for pose in poses:
        uv, vis, ppm = project_to_photo(F, pose, mask)
        if dens is None or abs(ppm - dens[1]) > 0.5:
            dens = (sparkle_density(rgba, ppm), ppm)
        d = dens[0]
        h, w = d.shape
        ui = np.clip(np.round(uv[:, 0]).astype(int), 0, w - 1)
        vi = np.clip(np.round(uv[:, 1]).astype(int), 0, h - 1)
        seen = vis & mask[vi, ui]
        dv = np.where(seen, d[vi, ui], np.nan)
        pave = seen & (dv >= PHOTO["density_min"])
        metal = seen & (dv < PHOTO["density_max_metal"])
        agree = float(np.mean(pave[seen] == tex[seen])) if tex is not None and seen.any() else 0.0
        score = pose["iou"] - 0.01 * pose["outline_p95"]
        if best is None or score > best["score"]:
            best = {"score": score, "uv": uv, "seen": seen, "pave": pave, "metal": metal, "ppm": ppm,
                    "size": (w, h),
                    "info": {"pose": pose, "agree_with_texture": round(agree, 3),
                             "visible_share": round(float(seen.mean()), 3), "px_per_mm": round(float(ppm), 2)}}
    return best


def photo_samples(F: Field, rgba, tex: np.ndarray | None = None, poses=None):
    """Per-sample pavé evidence from the photo alone: (pavé, metal, info). pavé = visible and sparkling;
    metal = visible and plainly polished."""
    v = photo_view(F, rgba, tex, poses)
    return v["pave"], v["metal"], v["info"]


def _in_polygons(xy, polys) -> np.ndarray:
    from matplotlib.path import Path as MPath
    out = np.zeros(len(xy), bool)
    for poly in polys:
        out |= MPath(np.asarray(poly, float)).contains_points(xy)
    return out


def grow_hidden(F: Field, seed: np.ndarray, allowed: np.ndarray, step: float = 0.4, reach: float = 4.0,
                crease_deg: float = 35.0):
    """Grow a label from `seed` through `allowed` samples (hidden and textured), `step` at a time, up to
    `reach` mm, never across a crease sharper than crease_deg (a pyramid edge, a tile wall): the photo shows
    one side, the mesh texture carries the field round the same smooth form."""
    lab = seed.copy()
    tree = cKDTree(F.P)
    front = np.nonzero(seed)[0]
    cmin = math.cos(math.radians(crease_deg))
    for _ in range(int(reach / step)):
        if len(front) == 0:
            break
        nb = tree.query_ball_point(F.P[front], step, workers=-1)
        src = np.repeat(front, [len(x) for x in nb])
        dst = np.fromiter((j for x in nb for j in x), np.int64, len(src))
        ok = allowed[dst] & ~lab[dst] & (np.einsum("ij,ij->i", F.N[src], F.N[dst]) > cmin)
        new = np.unique(dst[ok])
        lab[new] = True
        front = new
    return lab


def close_label(F: Field, lab: np.ndarray, r: float = 0.6) -> np.ndarray:
    """Morphological closing on the surface: dilate by r, then erode by r (normal-consistent balls). Fills
    the pinholes a photo projection leaves (self-occlusion, missed samples) without growing the border."""
    sub = np.arange(0, len(F.P), 3)
    nn = cKDTree(F.P[sub]).query(F.P, workers=-1)[1]
    v, _ = _ball_stats(F, sub, r, lab.astype(float), k=160)
    dil = v[nn] > 0.02
    v2, _ = _ball_stats(F, sub, r, dil.astype(float), k=160)
    return v2[nn] > 0.98


def read_label(mesh, F: Field, view: dict, regions: dict, tex: np.ndarray, stone_pts=()):
    """Pavé label from the reader's photo polygons: visible samples inside a polygon, grown into the hidden,
    textured surface round the form; visible samples outside every polygon block the growth. Samples on a
    single stone (eyes, a centre) are left out of the pavé."""
    w, h = view["size"]
    xy = view["uv"] / np.array([w, h]) * 100.0
    polys = [poly for g in regions.values() for poly in g.get("polygons", [])]
    lab = view["seen"] & _in_polygons(xy, polys) if polys else np.zeros(len(F.P), bool)
    lab = grow_hidden(F, lab, tex & ~view["seen"]) if lab.any() else lab
    lab = close_label(F, lab) if lab.any() else lab
    for p, r in stone_pts:
        lab &= np.linalg.norm(F.P - p, axis=1) > r
    return lab


def locate_points(F: Field, view: dict, pts_pct, radius_mm: float = 0.6):
    """Surface point and normal under each photo point (percent of width/height): the front-most visible
    sample within radius_mm of it, the normal from the samples within 0.8 mm."""
    w, h = view["size"]
    tree = cKDTree(F.P)
    out = []
    import judge
    Rv = judge.view_rotation(view["info"]["pose"]["azim"], view["info"]["pose"]["elev"])
    for x, y in pts_pct:
        px = np.array([x * w / 100.0, y * h / 100.0])
        d = np.linalg.norm(view["uv"] - px, axis=1) / view["ppm"]
        cand = np.nonzero(view["seen"] & (d <= radius_mm))[0]
        if len(cand) == 0:
            cand = np.nonzero(view["seen"] & (d <= 2 * radius_mm))[0]
        if len(cand) == 0:
            continue
        z = (F.P[cand] @ Rv.T)[:, 2]
        i = cand[np.argmax(z - 2.0 * d[cand])]
        nb = tree.query_ball_point(F.P[i], 0.8)
        n = F.N[nb][F.N[nb] @ F.N[i] > 0.3].mean(0)
        out.append((F.P[i], n / np.linalg.norm(n)))
    return out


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


def crown_width(mesh: trimesh.Trimesh, apex: np.ndarray, normal: np.ndarray | None = None) -> tuple[float | None, dict]:
    """The stone width at a dome from its crown: the faces connected to the apex whose normals are within
    crown_angle of the dome's, projected along it, as an area-equivalent diameter. Returns (width or None, info);
    None when the region is not a centred disc (it leaked into the setting or the band, or is a sliver)."""
    c = mesh.triangles_center
    dist = np.linalg.norm(c - apex, axis=1)
    if normal is None:
        s = dist < 0.6
        normal = (mesh.face_normals[s] * mesh.area_faces[s, None]).sum(0)
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    reach = RULES["crown_reach"]
    ok = (dist < reach) & (mesh.face_normals @ n > math.cos(math.radians(RULES["crown_angle"])))
    if not ok.any():
        return None, {"d": 0.0}
    adj = mesh.face_adjacency
    a = adj[ok[adj[:, 0]] & ok[adj[:, 1]]]
    N = len(mesh.faces)
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(N, N)), directed=False)
    reg = ok & (lab == lab[int(np.argmin(np.where(ok, dist, np.inf)))])
    w = mesh.area_faces[reg] * (mesh.face_normals[reg] @ n)
    A = float(w.sum())
    r_eq = math.sqrt(A / math.pi)
    u = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    q = np.stack([(c[reg] - apex) @ u, (c[reg] - apex) @ v], 1)
    cen = (q * w[:, None]).sum(0) / A
    rr = np.linalg.norm(q - cen, axis=1)
    o = np.argsort(rr)
    r95 = float(rr[o][min(len(o) - 1, int(np.searchsorted(np.cumsum(w[o]) / A, 0.95)))])
    info = {"d": round(2 * r_eq, 3), "r95_over_req": round(r95 / max(r_eq, 1e-9), 3),
            "offset_over_req": round(float(np.linalg.norm(cen)) / max(r_eq, 1e-9), 3)}
    good = (r95 <= RULES["crown_disc"] * r_eq and np.linalg.norm(cen) <= RULES["crown_centred"] * r_eq
            and 2 * r95 < reach and 2 * r_eq >= RULES["melee_range"][0])
    return (round(2 * r_eq, 2) if good else None), info


def head_apex_domes(mesh: trimesh.Trimesh, n_seeds: int = 5, spacing: float = 1.0) -> list[Dome]:
    """A ring's centre stone crowns the top of the head (canonical frame: head +Z). The bump peaks can miss it (its
    table is flat and wider than the dome scale), so its crown is also sought from the highest up-facing faces:
    up to n_seeds seeds `spacing` apart within apex_band of the top. Returns the crowns found, as domes."""
    c, fn = mesh.triangles_center, mesh.face_normals
    up = (fn[:, 2] > 0.9) & (c[:, 2] > c[:, 2].max() - RULES["apex_band"])
    seeds = []
    for i in np.argsort(-c[:, 2])[: 200_000]:
        if up[i] and all(np.linalg.norm(c[i] - c[j]) >= spacing for j in seeds):
            seeds.append(i)
            if len(seeds) == n_seeds:
                break
    out = []
    for i in seeds:
        w, _ = crown_width(mesh, c[i], np.array([0.0, 0.0, 1.0]))
        if w:
            out.append(Dome(c[i], np.array([0.0, 0.0, 1.0]), w, 0.0, w, apex=True))
    out.sort(key=lambda d: -d.stone_mm)
    return out[:1]


# --- matching to the DesignSpec --------------------------------------------------------------------

def _groups(spec):
    if spec is None:
        return []
    out = []
    for g in getattr(spec, "stones", []) or []:
        get = (lambda k, g=g: g.get(k)) if isinstance(g, dict) else (lambda k, g=g: getattr(g, k, None))
        out.append({k: get(k) for k in ("role", "shape", "count", "arrangement", "setting", "size_rel")})
    return out


def match(fields: list[PaveField], ds: list[Dome], spec=None, point_domes: dict | None = None) -> list[dict]:
    """One entry per DesignSpec stone group: what was found on the mesh for it. point_domes: {group: dome
    indices} located from the reader's photo points; otherwise single stones take the detected domes by role."""
    gs = _groups(spec)
    pave_i = [i for i, g in enumerate(gs) if g["arrangement"] in ("pave_field", "halo", "line", "row", "scatter")
              and g["shape"] == "round" and g["role"] in ("melee", "halo", "accent", "side")
              and (g["arrangement"] in ("pave_field", "halo") or int(g.get("count") or 0) >= RULES["field_group_min"])]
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
        if point_domes is not None:
            take = list(point_domes.get(i, []))
            src = "photo points"
        else:
            cand = [k for k in range(len(ds)) if k not in used and (g["role"] == "centre" or not ds[k].apex)]
            if g["role"] == "centre":  # a crown-sized dome first (the head's apex), then the largest bump
                cand.sort(key=lambda k: (ds[k].stone_mm is None, -(ds[k].stone_mm or ds[k].width_mm)))
            take = cand[:int(g.get("count") or 1)]
            src = "domes"
        used.update(take)
        ws = [ds[k].stone_mm for k in take if ds[k].stone_mm]  # crown-sized only: a bump width never sizes a stone
        out.append({"group": i, **g, "found": "domes" if take else "none", "located_by": src, "domes": take,
                    "width_mm": round(float(np.median(ws)), 2) if ws else (0.0 if take else None)})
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


PAVE_SEAT_MIN_READ = 6  # judge.PAVE_SEAT_MIN_READ: fewer seat-set stones read is a row, not a pavé field
# sparkle on under this share of the photo-visible texture: the detector saw no pavé there. Photo only (#67):
# the 8 bench-complex pavé pieces read 0.128 (CB05) – 0.895 (CB09), mermaid 0.887; a glint-free photo 0.081
SPARKLE_BLIND = 0.10


def read_pave_count(spec) -> int:
    """Stones the reader saw in cut seats (judge.PAVE_SEAT_SETTINGS: pavé, channel, flush)."""
    return sum(int(g.get("count") or 0) for g in _groups(spec) if g.get("setting") in ("pave", "channel", "flush"))


def pave_label(mesh, F: Field, photo=None, regions: dict | None = None, stone_pts=(), view=None,
               read_pave: int = 0):
    """Per-sample pavé label.
    - regions (the reader's stone locations in the photo) → read_label: the read polygons on the visible
      side, grown round the form through the hidden texture;
    - photo only → the texture, confirmed by the photo's sparkle: a patch the photo sees as polished metal
      is dropped, sparkle without texture is added (Tripo smoothed the stones away);
    - photo only, but its sparkle lies on under SPARKLE_BLIND of the texture it sees while the reader saw
      read_pave ≥ PAVE_SEAT_MIN_READ seat-set stones → the texture alone: the sparkle detector is blind on this
      photo (lighting, resolution), not the piece bare. Otherwise its "metal" erases the visible pavé and only
      hidden fragments survive (#67);
    - neither → the texture alone.
    Ring bore faces never take pavé. Returns (label, info, view)."""
    tex = texture_samples(F)
    info = {"texture_share": round(float(tex.mean()), 3)}
    bore = bore_facing(mesh, F)
    view = None
    if photo is None:
        lab = tex
    else:
        view = view or photo_view(F, photo, tex)
        info |= view["info"]
        pav, met = view["pave"], view["metal"]
        F.photo_pave, F.photo_metal = pav, met
        on_tex = view["seen"] & tex
        info["sparkle_on_texture"] = round(float(pav[on_tex].mean()), 3) if on_tex.any() else None
        blind = on_tex.any() and pav[on_tex].mean() < SPARKLE_BLIND
        if not regions and read_pave >= PAVE_SEAT_MIN_READ and blind:
            lab = tex
            info["source"] = f"mesh texture (photo sparkle blind; {read_pave} seat-set stones read)"
            info["sparkle_blind"] = True
            del F.photo_pave, F.photo_metal   # nothing for keep_confirmed to confirm against
        elif regions:
            lab = read_label(mesh, F, view, regions, tex, stone_pts)
            info["source"] = "reader regions + mesh texture"
            seen = view["seen"] & lab
            info["sparkle_agreement_in_read_region"] = round(float(pav[seen].mean()), 3) if seen.any() else None
        else:
            lab = (tex & ~met) | pav
            sub = np.arange(0, len(F.P), 4)
            vote, _ = _ball_stats(F, sub, 0.6, lab.astype(float), k=200)
            lab = vote[cKDTree(F.P[sub]).query(F.P, workers=-1)[1]] >= 0.5
            info["source"] = "photo sparkle + mesh texture"
        info["photo_pave_share"] = round(float(pav.mean()), 3)
    if bore is not None:
        lab &= ~bore
        info["bore_faces_excluded"] = True
    return lab, info, view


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


def detect(mesh: trimesh.Trimesh, spec=None, photo=None, regions: dict | None = None,
           with_domes: bool = True) -> Detection:
    """photo: the customer's photo (RGBA with the preprocess mask, or RGB on white), optional.
    regions: the reader's stone locations in that photo, {group index: {"polygons": [[[x%, y%], …]],
    "points": [[x%, y%], …]}} (analysis/complex_seats/stone_regions.json), optional."""
    F = bump_field(mesh)
    texture_energy(F)
    regions = {int(k): v for k, v in (regions or {}).items()}
    located, view0 = {}, None
    if photo is not None and regions:
        view0 = photo_view(F, photo, texture_samples(F))
        for gi, g in regions.items():
            if g.get("points"):
                located[gi] = locate_points(F, view0, g["points"])
    stone_r = []
    gs = _groups(spec)
    for gi, pts in located.items():
        sz = 1.5 if gi >= len(gs) else {"centre": 3.0}.get(gs[gi]["role"], 0.9)
        stone_r += [(p, sz) for p, _ in pts]
    lab, linfo, view = pave_label(mesh, F, photo, regions, stone_r, view0, read_pave_count(spec))
    fl = pave_fields(mesh, F, sel=lab)
    if not regions:
        fl = keep_confirmed(fl, F)
    ds = domes(mesh, F) if with_domes else []
    # Only a ring centre's apex crown sizes a stone: on the cached training GLBs every crown found at a bump peak was
    # the setting or the motif, not a stone (panther 4.93 vs 1.8, mermaid 1.87 vs 10), and a bezel's lip melts into
    # its stone's crown (rg230: 1.92, the 2.0 tube; stone 1.2). analysis/SEAT_WIDTH.md.
    if with_domes and getattr(getattr(spec, "piece", None), "category", None) == "ring" and any(
            g["role"] == "centre" and g["setting"] != "bezel" for g in _groups(spec)):
        ds = head_apex_domes(mesh) + ds  # first: the centre takes it (match)
    point_domes = {}
    for gi, pts in located.items():
        idx = []
        for p, n in pts:
            near = [d for d in ds if np.linalg.norm(d.point - p) < max(1.2, 0.5 * d.width_mm)]
            wmm = near[0].width_mm if near else float("nan")
            ds.append(Dome(p, n, wmm, near[0].height_mm if near else 0.0))
            idx.append(len(ds) - 1)
        point_domes[gi] = idx
    det = Detection(fl, ds, match(fl, ds, spec, point_domes if regions else None))
    det.report = {
        "samples": int(len(F.P)), "label": linfo, "energy_p50_p90": np.percentile(F.E, [50, 90]).round(4).tolist(),
        "fields": [{"area_mm2": round(f.area_mm2, 1), "pitch_mm": None if f.pitch_mm is None else round(f.pitch_mm, 3),
                    "stone_mm": f.stone_mm, "peaks": int(len(f.peaks)), "nn_p10_p50_p90": f.nn_p10_p50_p90,
                    "centroid": np.round(f.centroid, 2).tolist()} for f in fl],
        "domes": [{"width_mm": round(d.width_mm, 2), "height_mm": round(d.height_mm, 3), "stone_mm": d.stone_mm,
                   "point": np.round(d.point, 2).tolist()} for d in ds[:12]],
        "groups": det.groups,
    }
    det.field = F
    return det


def seat_mm(det: Detection) -> dict[int, float]:
    """{stone-group index: measured width} for recommend.recommend(seat_mm=…)."""
    return {g["group"]: float(g["width_mm"]) for g in det.groups if g.get("width_mm")}
