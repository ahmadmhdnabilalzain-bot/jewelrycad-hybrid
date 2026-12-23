"""Automated judges that replace human review (PLAN Phases 3, 3b, 3c; README decision log 2026-10-20).

Two judges:

1. **Design match**: is a candidate piece "the same design" as a reference?
   - `geometry_features` + `compare_features`: feature level, from geometry (mesh vs mesh). Ring detection,
     ID-relative proportions (head height and width, shank width and thickness), mirror symmetry, openwork,
     shape distribution and canonical-view silhouettes.
   - `compare_spec`: feature level against a DesignSpec (stone count and pattern, setting types, motifs...).
   - `silhouette_match`: automatic image-level check. It searches render views of the candidate for the one
     whose outline best matches the object mask of the reference photo.
   - Vision rubric (`RUBRIC`, `VisionJudgment`, `rubric_verdict`): renders of the candidate vs the reference
     photo, scored per criterion by a pluggable `VisionProvider`. `AnthropicVisionProvider` is the
     production provider; `RecordedVisionProvider` replays judgments recorded as data (calibration).
   - `judge_design_match` combines whatever signals are available into match / partial / different.

2. **Render quality** (`render_quality_metrics`, `judge_render_quality`): exposure, sharpness, background
   cleanliness, framing and material cues, with acceptance ranges calibrated on the designers' own studio
   renders (`analysis/JUDGE_CALIBRATION.md`).

Every threshold below was chosen on the calibration set in `analysis/JUDGE_CALIBRATION.md`; change one only
together with a re-run of `analysis/judge_calibration/calibrate.py`.

Also here: `render_mesh`, a small numpy point-splat renderer (no OpenGL) used for the judge's own views
until the Blender renders of Phase 3b exist.
"""
from __future__ import annotations

import base64
import io
import json
import math
import os
from dataclasses import asdict, dataclass, field
from typing import Protocol, Sequence

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

MATCH, PARTIAL, DIFFERENT = "match", "partial", "different"

# ---------------------------------------------------------------------------------------------------------
# Mesh loading and sampling
# ---------------------------------------------------------------------------------------------------------


def load_mesh(paths: str | Sequence[str], scale: float = 1.0) -> trimesh.Trimesh:
    """Load one or more mesh files (STL/GLB/OBJ...) as one triangle soup, scaled to mm."""
    if isinstance(paths, (str, os.PathLike)):
        paths = [paths]
    parts = []
    for p in paths:
        m = trimesh.load(p, force="mesh", process=False)
        parts.append(m)
    mesh = parts[0] if len(parts) == 1 else trimesh.util.concatenate(parts)
    if scale != 1.0:
        mesh.apply_scale(scale)
    return mesh


def sample_surface(mesh: trimesh.Trimesh, n: int, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Area-weighted surface points and shading normals (vertex normals, face normal on sharp edges)."""
    rng = np.random.default_rng(seed)
    tri = mesh.triangles
    area = mesh.area_faces
    fi = rng.choice(len(area), size=n, p=area / area.sum())
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    w = np.stack([1 - s, s * (1 - r2), s * r2], 1)
    t = tri[fi]
    pts = np.einsum("ni,nij->nj", w, t)
    fn = mesh.face_normals[fi]
    try:
        vn = mesh.vertex_normals[mesh.faces[fi]]
        nn = np.einsum("ni,nij->nj", w, vn)
        nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        sharp = np.einsum("ij,ij->i", nn, fn) < 0.8
        nn[sharp] = fn[sharp]
    except Exception:  # degenerate meshes: flat shading
        nn = fn
    return pts, nn


# ---------------------------------------------------------------------------------------------------------
# Point-splat renderer (orthographic, z-buffered, studio metal shading)
# ---------------------------------------------------------------------------------------------------------

METALS = {
    "yellow": (0.95, 0.74, 0.40),
    "rose": (0.93, 0.62, 0.52),
    "white": (0.86, 0.87, 0.89),
}


def view_rotation(azim_deg: float, elev_deg: float, roll_deg: float = 0.0) -> np.ndarray:
    """World→camera rotation. The camera looks along -z of its frame; world +y is up at roll 0.
    azim rotates about world +y, elev tilts the camera above the horizon."""
    a, e, r = (math.radians(v) for v in (azim_deg, elev_deg, roll_deg))
    ry = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(e), -math.sin(e)], [0, math.sin(e), math.cos(e)]])
    rz = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return rz @ rx @ ry


def _zbuffer(u: np.ndarray, v: np.ndarray, z: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Index of the nearest point per pixel (-1 where empty)."""
    ok = (u >= 0) & (u < size) & (v >= 0) & (v < size)
    idx = np.nonzero(ok)[0]
    pix = v[idx] * size + u[idx]
    order = np.lexsort((-z[idx], pix))
    pix_s = pix[order]
    first = np.ones(len(pix_s), bool)
    first[1:] = pix_s[1:] != pix_s[:-1]
    buf = np.full(size * size, -1, np.int64)
    buf[pix_s[first]] = idx[order][first]
    return buf.reshape(size, size), ok


def render_points(pts: np.ndarray, nrm: np.ndarray, R: np.ndarray, size: int = 512, margin: float = 0.08,
                  metal: str | tuple = "yellow", background: int = 255,
                  frame: tuple[float, float, float] | None = None,
                  outline: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Render sampled points. Returns (RGB uint8 image, boolean object mask).
    `frame` = (cx, cy, half_extent) in camera units fixes the framing; default fits the object.
    `outline` darkens depth discontinuities and the object outline, so thin prongs, wires and beads stay
    legible against the metal behind them (rubric v2, analysis/JUDGE_RUBRIC_V2.md)."""
    p = pts @ R.T
    n = nrm @ R.T
    if frame is None:
        lo, hi = p[:, :2].min(0), p[:, :2].max(0)
        cx, cy = (lo + hi) / 2
        half = max(hi - lo) / 2 or 1.0
    else:
        cx, cy, half = frame
    s = size * (1 - 2 * margin) / (2 * half)
    u = np.floor((p[:, 0] - cx) * s + size / 2).astype(np.int64)
    v = np.floor(size / 2 - (p[:, 1] - cy) * s).astype(np.int64)
    buf, _ = _zbuffer(u, v, p[:, 2], size)
    mask = buf >= 0
    # close pinholes: empty pixels with >= 6 of 8 filled neighbours take the nearest neighbour's sample
    for _ in range(2):
        cnt = ndimage.convolve(mask.astype(np.int32), np.ones((3, 3), np.int32), mode="constant") - mask
        holes = (~mask) & (cnt >= 6)
        if not holes.any():
            break
        best = np.full(buf.shape, -1, np.int64)
        bestz = np.full(buf.shape, -np.inf)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                sh = np.roll(np.roll(buf, dy, 0), dx, 1)
                zz = np.where(sh >= 0, p[:, 2][np.maximum(sh, 0)], -np.inf)
                better = zz > bestz
                best[better], bestz[better] = sh[better], zz[better]
        buf = np.where(holes, best, buf)
        mask = buf >= 0
    color = np.array(METALS.get(metal, metal) if isinstance(metal, str) else metal, float)
    img = np.full((size, size, 3), float(background) / 255.0)
    ii = buf[mask]
    nn = n[ii]
    nn = np.where(nn[:, 2:3] < 0, -nn, nn)  # two-sided: dirty meshes have flipped faces
    view = np.array([0.0, 0.0, 1.0])
    refl = 2 * nn[:, 2:3] * nn - view  # reflection of the view ray
    # studio environment: bright softbox overhead and to the left, dark floor band, soft side fill
    env = (0.25 + 0.95 * np.clip(refl[:, 1], 0, 1) ** 1.5 + 0.35 * np.clip(-refl[:, 0], 0, 1) ** 2
           - 0.15 * np.clip(-refl[:, 1], 0, 1))
    key = np.array([-0.45, 0.65, 0.62]); key /= np.linalg.norm(key)
    diff = np.clip(nn @ key, 0, 1)
    h = key + view; h /= np.linalg.norm(h)
    spec = np.clip(nn @ h, 0, 1) ** 60
    fres = 0.25 + 0.75 * (1 - np.clip(nn[:, 2], 0, 1)) ** 3
    shade = color * (0.18 + 0.35 * diff[:, None] + 0.55 * env[:, None] * (0.7 + 0.3 * fres[:, None]))
    shade += 0.9 * spec[:, None]
    if outline:
        shade *= _edge_shade(buf, mask, p[:, 2] * s)[mask][:, None]
    img[mask] = np.clip(shade, 0, 1)
    return (img * 255 + 0.5).astype(np.uint8), mask


EDGE_DEPTH_PX = 3.0  # a depth step larger than this many pixel widths is an edge (a prong in front of the head)


def _edge_shade(buf: np.ndarray, mask: np.ndarray, zpx: np.ndarray) -> np.ndarray:
    """Per-pixel shading factor: 0.45 on the far side of a depth step, 0.6 on the object outline, 1 elsewhere.
    `zpx` is the point depth in pixel units (towards the camera = larger)."""
    z = np.where(mask, zpx[np.maximum(buf, 0)], 0.0)
    f = np.ones(buf.shape)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = np.roll(np.roll(z, dy, 0), dx, 1)
        nbm = np.roll(np.roll(mask, dy, 0), dx, 1)
        f = np.where(mask & ~nbm, np.minimum(f, 0.6), f)  # outline against the background
        f = np.where(mask & nbm & (nb - z > EDGE_DEPTH_PX), np.minimum(f, 0.45), f)  # occluded side of a step
    return f


PREVIEW_POINTS_PER_PX = 16  # v2: was 9; denser splats keep sub-mm prongs and beads continuous at 384 px


def render_mesh(mesh: trimesh.Trimesh, views: Sequence[tuple[float, float, float]], size: int = 512,
                n_points: int | None = None, metal: str = "yellow", frame_R: np.ndarray | None = None,
                seed: int = 0) -> list[np.ndarray]:
    """Render `views` (azim, elev, roll) of `mesh` in its current frame. Returns RGB arrays."""
    n = n_points or int(min(6_000_000, max(400_000, PREVIEW_POINTS_PER_PX * size * size)))
    pts, nrm = sample_surface(mesh, n, seed)
    if frame_R is not None:
        pts, nrm = pts @ frame_R.T, nrm @ frame_R.T
    return [render_points(pts, nrm, view_rotation(*v), size, metal=metal)[0] for v in views]


# ---------------------------------------------------------------------------------------------------------
# Canonical frame and geometry features
# ---------------------------------------------------------------------------------------------------------

RING_ID_RANGE_MM = (12.0, 25.0)  # US 0..14 and a margin; bangles/bracelets are > 45
BANGLE_MIN_ID_MM = 32.0  # wider than any finger, narrower than any wrist (bangles and cuffs are 50-70)
RING_BORE_RATIO = 0.35  # scale-free ring rule, bore ID / largest extent: big-head rings CB05 0.375, CB09 0.393; nearest
# non-ring, the gpd0006 pendant window, 0.282; was 0.45 (analysis/JUDGE_COMPLEX.md §2)
MM_SPAN_RANGE = (3.0, 400.0)  # a largest extent in this range is taken as millimetres


def _occupancy(p2: np.ndarray, res: int) -> tuple[np.ndarray, float, np.ndarray]:
    lo, hi = p2.min(0), p2.max(0)
    span = max(hi - lo) or 1.0
    px = span / (res - 4)
    ij = np.floor((p2 - lo) / px).astype(int) + 2
    occ = np.zeros((res, res), bool)
    occ[np.clip(ij[:, 1], 0, res - 1), np.clip(ij[:, 0], 0, res - 1)] = True
    occ = ndimage.binary_closing(occ, iterations=1)
    return occ, px, lo - 2 * px


def _enclosed_holes(occ: np.ndarray) -> tuple[np.ndarray, int]:
    lab, k = ndimage.label(~occ)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
    holes = np.isin(lab, [i for i in range(1, k + 1) if i not in border])
    return holes, k


def _pca_frame(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    c = pts.mean(0)
    _, _, vt = np.linalg.svd(pts[:: max(1, len(pts) // 50000)] - c, full_matrices=False)
    if np.linalg.det(vt) < 0:
        vt[2] *= -1
    return c, vt  # rows: largest → smallest extent


OPEN_BORE_COVERAGE = 0.65  # an open shank (tension, bypass, cuff) must surround the bore on >= 65 % of directions


def _ray_coverage(occ: np.ndarray, cy: float, cx: float, r: float, n: int = 72) -> float:
    """Share of directions from (cy, cx) that meet metal between 0.9 r and 1.8 r (+3 px)."""
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rs = np.linspace(0.9 * r, 1.8 * r + 3, 24)
    yy = np.clip(np.round(cy + np.outer(np.sin(ang), rs)).astype(int), 0, occ.shape[0] - 1)
    xx = np.clip(np.round(cx + np.outer(np.cos(ang), rs)).astype(int), 0, occ.shape[1] - 1)
    return float(occ[yy, xx].any(1).mean())


def find_bore(pts: np.ndarray, res: int = 160) -> dict | None:
    """Detect a finger (or wrist) bore along one of the PCA axes. Returns {axis, center, radius, open,
    coverage, circularity} in world units, or None.
    - closed: the largest enclosed through-hole;
    - open (#78, #87): tension, bypass and cuff shanks leave a gap, so the bore is the largest hole inside the
      piece's convex hull, accepted only when metal surrounds it on >= OPEN_BORE_COVERAGE of the directions.
    Each is tried on the raw occupancy and on a morphological opening of it, which removes thin inner arcs (a
    double inner wall, a sizing bar) that would otherwise shrink the inscribed circle (CB05, CB09)."""
    from skimage.morphology import convex_hull_image
    c, vt = _pca_frame(pts)
    best = None
    for k in range(3):
        ax = vt[k]
        e1, e2 = vt[(k + 1) % 3], vt[(k + 2) % 3]
        q = pts - c
        p2 = np.stack([q @ e1, q @ e2], 1)
        occ0, px, origin = _occupancy(p2, res)
        for occ in (occ0, ndimage.binary_opening(occ0, iterations=2)):
            if not occ.any():
                continue
            holes, _ = _enclosed_holes(occ)
            hull = convex_hull_image(occ)
            for region, is_open in ((holes, False), (hull & ~occ & ~holes, True)):
                if not region.any():
                    continue
                lab, nh = ndimage.label(region)
                sizes = ndimage.sum(region, lab, range(1, nh + 1))
                hole = lab == int(np.argmax(sizes)) + 1
                frac = hole.sum() / max(1, hull.sum() if is_open else (occ | holes).sum())
                if frac < 0.12:
                    continue
                dt = ndimage.distance_transform_edt(hole)
                yy, xx = np.unravel_index(np.argmax(dt), dt.shape)
                rpx = dt[yy, xx] + 0.5
                # the bore must be near-circular: inscribed circle area vs hole area
                circ = math.pi * rpx ** 2 / hole.sum()
                cov = _ray_coverage(occ, yy, xx, rpx)
                if circ <= 0.45 or (is_open and cov < OPEN_BORE_COVERAGE):
                    continue
                score = frac * circ * (0.8 * cov if is_open else 1.0)
                if best is None or score > best["score"]:
                    ctr2 = origin + (np.array([xx, yy]) + 0.5) * px
                    best = {"axis": ax, "center": c + ctr2[0] * e1 + ctr2[1] * e2, "radius": rpx * px,
                            "score": score, "circularity": circ, "open": is_open, "coverage": cov}
    return best


def canonical_frame(pts: np.ndarray, bore: dict | None) -> np.ndarray:
    """Rotation (rows = new axes) and implied translation for a canonical pose.
    Rings: z = finger axis, +y = head direction (farthest metal from the bore axis), x completes.
    Others: PCA (x largest extent, z smallest), signs fixed by third moments."""
    if bore is not None:
        z = bore["axis"] / np.linalg.norm(bore["axis"])
        q = pts - bore["center"]
        radial = q - np.outer(q @ z, z)
        e1 = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(z, e1)
        ang = np.arctan2(radial @ e2, radial @ e1)
        rr = np.linalg.norm(radial, axis=1)
        # head = direction of the tallest metal: 95th-percentile radius per 5° bin, smoothed over ±15°
        bins = ((ang + np.pi) / (2 * np.pi) * 72).astype(int) % 72
        prof = np.zeros(72)
        for b in range(72):
            sel = rr[bins == b]
            prof[b] = np.quantile(sel, 0.95) if len(sel) else 0.0
        prof = ndimage.uniform_filter1d(prof, 7, mode="wrap")
        a = (np.argmax(prof) + 0.5) / 72 * 2 * np.pi - np.pi
        y = np.cos(a) * e1 + np.sin(a) * e2
        x = np.cross(y, z)
        return np.stack([x, y, z])
    c, vt = _pca_frame(pts)
    q = pts - c
    for k in range(2):
        if np.mean((q @ vt[k]) ** 3) < 0:
            vt[k] = -vt[k]
    vt[2] = np.cross(vt[0], vt[1])
    return vt


@dataclass
class GeometryFeatures:
    is_ring: bool
    scale_mm: float  # ring: ID; other: largest extent
    extents_ratio: list  # canonical extents / largest
    symmetry: float  # mirror symmetry 0..1 (rings: across the finger-axis/head plane)
    openwork: float  # see-through fraction of the head/top silhouette
    d2: list  # pairwise-distance histogram (scale-free)
    points: list  # 2000 canonical surface points / scale (for pose-tolerant silhouette comparison)
    ring: dict = field(default_factory=dict)  # ID-relative ring proportions
    # ring | ring.open (tension, bypass, signet with a filled back) | bangle | cuff | other  (#78, #87)
    piece_class: str = ""

    def to_json(self) -> dict:
        return asdict(self)


SIL_VIEWS_AXES = ((0, 1), (0, 2), (2, 1))  # front (along z), top (along y), side (along x)


def _norm_mask(p2: np.ndarray, res: int = 40) -> np.ndarray:
    """Occupancy of 2D points normalised to their own bounding box (scale- and translation-free)."""
    lo = p2.min(0)
    span = max(np.ptp(p2, axis=0)) or 1.0
    ij = np.floor((p2 - lo) / span * (res - 1)).astype(int)
    m = np.zeros((res, res), bool)
    m[ij[:, 1], ij[:, 0]] = True
    return ndimage.binary_dilation(m, iterations=1)


def _sym_score(q: np.ndarray, axis: int, tol: float, spin_axis: int | None = None) -> float:
    """Share of points whose mirror image (across the plane normal to `axis`) lies within `tol` of the piece.
    With `spin_axis`, the mirror plane may also turn up to ±12° about that axis (pose noise)."""
    from scipy.spatial import cKDTree
    tree = cKDTree(q)
    best = 0.0
    for deg in ((0,) if spin_axis is None else range(-12, 13, 3)):
        t = math.radians(deg)
        R = np.eye(3)
        i, j = [k for k in range(3) if k != spin_axis] if spin_axis is not None else (0, 1)
        R[i, i], R[i, j], R[j, i], R[j, j] = math.cos(t), -math.sin(t), math.sin(t), math.cos(t)
        r = q @ R.T
        r[:, axis] *= -1
        d, _ = tree.query(r @ R, k=1)
        best = max(best, float(np.mean(d < tol)))
    return best


def geometry_features(mesh: trimesh.Trimesh, n: int = 120_000, seed: int = 0) -> GeometryFeatures:
    """Feature-level description of a piece from its geometry (units: mm when the mesh is in mm)."""
    pts, _ = sample_surface(mesh, n, seed)
    bore = find_bore(pts)
    piece_class = classify_bore(pts, bore)
    is_ring = piece_class.startswith("ring")
    if not is_ring:
        bore = None
    F = canonical_frame(pts, bore)
    origin = bore["center"] if bore is not None else pts.mean(0)
    q = (pts - origin) @ F.T
    ext = q.max(0) - q.min(0)
    ring = {}
    if bore is not None:
        idmm = 2 * bore["radius"]
        rr = np.hypot(q[:, 0], q[:, 1])
        ang = np.degrees(np.arctan2(q[:, 0], q[:, 1]))  # 0 = head (+y), ±180 = bottom
        head = np.abs(ang) < 15
        bottom = np.abs(ang) > 165
        ring = {
            "head_height": float((rr[head].max() - idmm / 2) / idmm) if head.any() else 0.0,
            "head_width": float(np.ptp(q[head, 2]) / idmm) if head.any() else 0.0,
            "head_span": float(np.ptp(q[q[:, 1] > idmm / 2 * 0.6, 0]) / idmm) if (q[:, 1] > idmm * 0.3).any() else 0.0,
            "bottom_width": float(np.ptp(q[bottom, 2]) / idmm) if bottom.any() else 0.0,
            "bottom_thickness": float((rr[bottom].max() - idmm / 2) / idmm) if bottom.any() else 0.0,
        }
        scale = idmm
        sym = _sym_score(q[:: max(1, len(q) // 20000)], 0, 0.02 * idmm, spin_axis=2)
        top = q[q[:, 1] > 0.3 * idmm]
        open_src = np.stack([top[:, 0], top[:, 2]], 1) if len(top) > 100 else q[:, [0, 2]]
    else:
        scale = float(ext.max())
        sub = q[:: max(1, len(q) // 40000)]
        sym = max(_sym_score(sub[::2], a, 0.01 * scale, spin_axis=2) for a in (0, 1))
        open_src = q[:, :2]
    occ, _, _ = _occupancy(open_src, 96)
    holes, _ = _enclosed_holes(occ)
    openwork = float(holes.sum() / max(1, (occ | holes).sum()))
    rng = np.random.default_rng(seed)
    a, b = rng.integers(0, len(q), (2, 60000))
    d = np.linalg.norm(q[a] - q[b], axis=1)
    rms = np.sqrt(np.mean(np.sum((q - q.mean(0)) ** 2, 1)))
    hist, _ = np.histogram(d / (rms + 1e-12), bins=32, range=(0, 3.2))
    d2 = hist / hist.sum()
    pick = rng.choice(len(q), size=min(2000, len(q)), replace=False)
    return GeometryFeatures(
        is_ring=bool(is_ring), scale_mm=float(scale), extents_ratio=(ext / ext.max()).round(4).tolist(),
        symmetry=round(sym, 4), openwork=round(openwork, 4), d2=d2.round(5).tolist(),
        points=(q[pick] / scale).round(4).tolist(), ring={k: round(v, 4) for k, v in ring.items()},
        piece_class=piece_class)


def classify_bore(pts: np.ndarray, bore: dict | None) -> str:
    """Piece class from the bore. In millimetres (largest extent within MM_SPAN_RANGE) the ID decides: a finger
    ID is a ring, a wrist ID a bangle (closed) or a cuff (open); the scale-free rule alone let bangles through
    as rings (#87). Otherwise (AI output in arbitrary units, or a mesh scaled to a nominal extent) a bore wide
    relative to the piece is a ring."""
    if bore is None:
        return "other"
    span = float(np.ptp(pts, axis=0).max())
    idmm = 2 * bore["radius"]
    ring = "ring.open" if bore.get("open") else "ring"
    if MM_SPAN_RANGE[0] <= span <= MM_SPAN_RANGE[1]:
        if idmm >= BANGLE_MIN_ID_MM:
            return "cuff" if bore.get("open") else "bangle"
        if RING_ID_RANGE_MM[0] <= idmm <= RING_ID_RANGE_MM[1]:
            return ring
    return ring if idmm / span > RING_BORE_RATIO else "other"


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0


def _best_sil_iou(pa: list, pb: list) -> float:
    """Mean IoU of the 3 canonical-view silhouettes, maximised over the frame's sign ambiguities (x and z
    flips) and a ±20° spin about the main axis (pose error of the canonical frame)."""
    a = np.asarray(pa, float)
    b0 = np.asarray(pb, float)
    A = [_norm_mask(a[:, list(ax)]) for ax in SIL_VIEWS_AXES]
    best = 0.0
    for deg in range(-20, 21, 5):
        t = math.radians(deg)
        rot = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        for fx in (1, -1):
            for fz in (1, -1):
                b = b0 @ rot.T * np.array([fx, 1, fz])
                iou = np.mean([_iou(A[i], _norm_mask(b[:, list(ax)])) for i, ax in enumerate(SIL_VIEWS_AXES)])
                best = max(best, float(iou))
    return best


# weights and thresholds: grid search for the best balanced accuracy on 62 same-design and 406 different-design
# mesh pairs (analysis/JUDGE_CALIBRATION.md §2). Symmetry is measured and reported but earned no weight.
GEOM_WEIGHTS = {"silhouette": 0.5, "d2": 0.1, "proportions": 0.1, "symmetry": 0.0, "openwork": 0.3}
GEOM_MATCH = 0.80
GEOM_PARTIAL = 0.70


@dataclass
class FeatureMatch:
    verdict: str
    score: float
    scores: dict
    notes: list = field(default_factory=list)


def compare_features(cand: GeometryFeatures, ref: GeometryFeatures) -> FeatureMatch:
    """Feature-level geometry comparison (scale-free). Score in [0, 1]."""
    notes = []
    if cand.is_ring != ref.is_ring:
        return FeatureMatch(DIFFERENT, 0.0, {"piece_type": 0.0}, ["one is a ring, the other is not"])
    s = {}
    s["silhouette"] = _best_sil_iou(cand.points, ref.points)
    s["d2"] = 1 - 0.5 * float(np.abs(np.array(cand.d2) - np.array(ref.d2)).sum())
    if cand.is_ring:
        keys = ["head_height", "head_width", "head_span", "bottom_width", "bottom_thickness"]
        errs = []
        for k in keys:
            a, b = cand.ring.get(k, 0), ref.ring.get(k, 0)
            errs.append(abs(a - b) / max(0.06, (a + b) / 2))  # relative, floor so tiny values don't explode
        s["proportions"] = float(np.clip(1 - np.mean(np.minimum(errs, 1.5)) / 1.5, 0, 1))
    else:
        er = np.abs(np.array(cand.extents_ratio) - np.array(ref.extents_ratio))
        s["proportions"] = float(np.clip(1 - er.sum(), 0, 1))
    s["symmetry"] = 1 - min(1.0, abs(cand.symmetry - ref.symmetry) * 2)
    s["openwork"] = 1 - min(1.0, abs(cand.openwork - ref.openwork) * 3)
    score = sum(GEOM_WEIGHTS[k] * s[k] for k in GEOM_WEIGHTS)
    verdict = MATCH if score >= GEOM_MATCH else PARTIAL if score >= GEOM_PARTIAL else DIFFERENT
    for k, v in s.items():
        if v < 0.5:
            notes.append(f"{k} differs ({v:.2f})")
    return FeatureMatch(verdict, round(score, 4), {k: round(v, 4) for k, v in s.items()}, notes)


# ---------------------------------------------------------------------------------------------------------
# DesignSpec comparison (feature level, from the understanding step)
# ---------------------------------------------------------------------------------------------------------

SPEC_FIELDS = ("piece_type", "stone_count", "stone_pattern", "setting_types", "motifs", "symmetric",
               "openwork", "shank_profile", "shank_style", "techniques")
# A field below 1.0 (stone_count: outside the PLAN tolerance; setting_types, techniques: any setting family or
# technique added or missing) or below 0.5 (motifs, stone_pattern) blocks a MATCH whatever the weighted score (#87):
# a 4-prong vs a bezel solitaire, a solitaire with vs without pave shoulders, a bezel ring with vs without a sculpted
# relief (synth run 9: techniques 1 of 2 shared) is a different design to a buyer.
SPEC_CRITICAL = {"motifs": 0.5, "stone_pattern": 0.5, "techniques": 1.0, "setting_types": 1.0, "stone_count": 1.0}


def _jaccard(a, b) -> float:
    a, b = set(a or []), set(b or [])
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def compare_spec(cand: dict, ref: dict) -> FeatureMatch:
    """Compare two DesignSpec-like dicts field by field. Only fields present in both are scored.
    Stone count follows the PLAN Phase 2 tolerance: ±10% for counts ≤ 20 (at least ±1 above 5), ±20% above."""
    s, notes = {}, []
    if "piece_type" in cand and "piece_type" in ref:
        s["piece_type"] = float(cand["piece_type"] == ref["piece_type"])
    if "stone_count" in cand and "stone_count" in ref:
        a, b = int(cand["stone_count"]), int(ref["stone_count"])
        tol = 0 if b <= 5 else max(1, round(0.1 * b)) if b <= 20 else round(0.2 * b)
        s["stone_count"] = 1.0 if abs(a - b) <= tol else 0.5 if abs(a - b) <= 2 * tol + 1 else 0.0
    for k in ("stone_pattern", "shank_profile", "shank_style"):
        if k in cand and k in ref:
            s[k] = float(cand[k] == ref[k])
    for k in ("setting_types", "motifs", "techniques"):
        if k in cand and k in ref:
            s[k] = _jaccard(cand[k], ref[k])
    for k in ("symmetric", "openwork"):
        if k in cand and k in ref:
            s[k] = float(bool(cand[k]) == bool(ref[k]))
    if not s:
        return FeatureMatch(PARTIAL, 0.5, {}, ["no comparable fields"])
    if s.get("piece_type", 1.0) == 0.0:
        return FeatureMatch(DIFFERENT, 0.0, s, ["different piece type"])
    w = {"piece_type": 1, "stone_count": 2, "stone_pattern": 2, "setting_types": 1.5, "motifs": 2.5,
         "symmetric": 0.5, "openwork": 1, "shank_profile": 1, "shank_style": 1, "techniques": 1.5}
    score = sum(w[k] * v for k, v in s.items()) / sum(w[k] for k in s)
    critical = [k for k, floor in SPEC_CRITICAL.items() if k in s and s[k] < floor]
    notes += [f"{k} differs" for k in critical]
    verdict = MATCH if score >= 0.8 and not critical else PARTIAL if score >= 0.5 else DIFFERENT
    return FeatureMatch(verdict, round(score, 4), s, notes)


def piece_type_of(f: GeometryFeatures) -> str:
    """DesignSpec piece category geometry can vouch for: ring, bracelet (bangle, cuff) or other."""
    pc = f.piece_class or ("ring" if f.is_ring else "other")
    return "ring" if pc.startswith("ring") else "bracelet" if pc in ("bangle", "cuff") else "other"


def spec_from_features(f: GeometryFeatures) -> dict:
    """The DesignSpec fields geometry can vouch for on its own."""
    return {"piece_type": piece_type_of(f), "symmetric": f.symmetry >= 0.6, "openwork": f.openwork >= 0.08}


# ---------------------------------------------------------------------------------------------------------
# Multi-part layout and stone seats (laid-flat pieces #96; the seat check of #78)
# ---------------------------------------------------------------------------------------------------------

ISLAND_MIN_SHARE = 0.02  # an island (spatially separate part) carries >= 2 % of the surface; smaller is debris
LAID_FLAT_MIN_PARTS = 3  # the 3 training bracelets lay out 5-9 islands; every training ring has 1-2
PART_TYPE_TOL = 0.15  # islands within ±15 % in surface share and in each sorted extent are one part type
PART_LONG_RATIO = 4.0  # a part this many times longer than wide (in-plane principal axes) also gets a zoomed detail
# panel: glbr0031 10-box ladders 4.4-5.5; 3-stone glbr0020 links 2.8-3.4 and single-stone links <= 2.9 do not
PART_DETAIL_WIDTHS = 2.0  # the detail panel shows this many part widths (pins included) from one end: 3-4 seats
PART_SHAPE_RES = 96  # top-view raster of one island for the part-type shape check, scaled to the island
PART_SHAPE_MIN = 0.95  # top-view agreement for one part type: identical cast copies 1.00 (glbr0031 halves); links of
# one size with a different stone shape 0.56-0.905 (glbr0013 round/heart/emerald/pear/oval rows, glbr0020 mixed links)


@dataclass
class PartLayout:
    n_parts: int
    laid_flat: bool
    types: list  # [{"type": "A", "count": n, "members": [island ids], "share": f, "extents": [...]}], largest first
    labels: np.ndarray | None = None  # island id per input point (-1 = debris); not serialised

    def to_json(self) -> dict:
        return {"n_parts": self.n_parts, "laid_flat": self.laid_flat, "types": self.types}


def _top_mask(q: np.ndarray, res: int = PART_SHAPE_RES) -> np.ndarray:
    """Top-view occupancy of one island (canonical +z up), centred, on its own in-plane principal axes and scaled
    to its largest extent: seat openings and outlines, without position, rotation or size."""
    xy = q[:, :2] - q[:, :2].mean(0)
    _, v = np.linalg.eigh(np.cov(xy.T) + 1e-12 * np.eye(2))
    xy = xy @ v[:, ::-1]
    half = float(np.abs(xy).max()) or 1.0
    ij = np.clip(np.rint((xy / half + 1) / 2 * (res - 1)).astype(int), 0, res - 1)
    m = np.zeros((res, res), bool)
    m[ij[:, 1], ij[:, 0]] = True
    return ndimage.binary_closing(m, iterations=1)


def _mask_agreement(a: np.ndarray, b: np.ndarray) -> float:
    """Shape agreement of two top masks, 0-1: the smaller of the two one-pixel-tolerant coverages, best over the
    four axis flips (the principal axes have no sign; a mirrored copy is the same part type)."""
    best = 0.0
    da = ndimage.binary_dilation(a, iterations=1)
    for fy in (1, -1):
        for fx in (1, -1):
            bb = b[::fy, ::fx]
            db = ndimage.binary_dilation(bb, iterations=1)
            best = max(best, min((a & db).sum() / max(a.sum(), 1), (bb & da).sum() / max(bb.sum(), 1)))
    return float(best)


def part_layout(pts: np.ndarray) -> PartLayout:
    """Spatially separate parts of a piece (cast parts laid out flat or apart). Designer files overlap many
    shells inside one part (rg154 has 37 connected components but 1 island), so parts are found as islands of a
    voxel occupancy at 1/400 of the largest extent, not as mesh components. One part type needs the same surface
    share, extents AND top-view shape (#96: the glbr0013 rows of round, heart, emerald, pear and oval links share
    one size, so size alone made them one type and the judge saw only the round row)."""
    span = float(np.ptp(pts, axis=0).max()) or 1.0
    vox = span / 400
    ij = np.floor((pts - pts.min(0)) / vox).astype(int) + 1
    g = np.zeros(ij.max(0) + 2, bool)
    g[tuple(ij.T)] = True
    lab, k = ndimage.label(ndimage.binary_dilation(g, iterations=1))
    pl = lab[tuple(ij.T)] - 1
    share = np.bincount(pl, minlength=k) / len(pts)
    keep = np.nonzero(share >= ISLAND_MIN_SHARE)[0]
    labels = np.where(np.isin(pl, keep), pl, -1)
    info = []
    for i in keep:
        q = pts[pl == i]
        info.append((int(i), float(share[i]), np.sort(np.ptp(q, axis=0))[::-1], _top_mask(q)))
    info.sort(key=lambda t: -t[1])
    types: list = []
    for i, sh, ext, top in info:
        for t in types:
            if abs(sh - t["share"]) <= PART_TYPE_TOL * t["share"] and \
                    np.all(np.abs(ext - t["_ext"]) <= PART_TYPE_TOL * np.maximum(t["_ext"], 1e-9)) and \
                    _mask_agreement(top, t["_top"]) >= PART_SHAPE_MIN:
                t["members"].append(i)
                break
        else:
            types.append({"members": [i], "share": sh, "_ext": ext, "_top": top})
    for n, t in enumerate(types):
        t["type"] = chr(ord("A") + n) if n < 26 else f"T{n}"
        t["count"] = len(t["members"])
        t["extents"] = [round(float(x), 3) for x in t.pop("_ext")]
        del t["_top"]
        t["share"] = round(t["share"], 4)
    return PartLayout(len(keep), len(keep) >= LAID_FLAT_MIN_PARTS, types, labels)


SEAT_PX_MM = 0.08  # top-view raster for seat openings: a 1 mm melee seat is 12 px across
SEAT_POINTS = 2_000_000  # surface samples for the seat raster (a 105 mm bracelet at 0.08 mm stays closed)
SEAT_D_RANGE_MM = (1.0, 10.0)  # equivalent diameter of a seat opening (melee to a large centre stone)
SEAT_FLAT_RATIO = 0.35  # the seat check reads a top view: only for flat pieces (smallest / largest extent)
SHAPE_CLASS = {"round": "round", "heart": "round", "trillion": "round", "princess": "square", "square": "square",
               "asscher": "square", "cushion": "square", "radiant": "square", "oval": "elongated",
               "marquise": "elongated", "pear": "elongated", "emerald": "elongated", "baguette": "elongated"}


def seat_layout(pts: np.ndarray, px: float = SEAT_PX_MM) -> dict:
    """Stone seats seen from the top of a flat piece (mm): the enclosed openings of seat size in the top-view
    occupancy, with a shape class per opening (round / square / elongated, from the opening's second moments
    and its fill of its own principal-axes box). On the 3 laid-flat training bracelets this finds 15/15, 30/31
    and 26/27 of the designer's stones (analysis/JUDGE_COMPLEX.md §3). Rings, bangles and other non-flat pieces
    return {"applicable": False}: their seats face many directions (a ring band is flat by its extents, so the
    bore decides)."""
    c, vt = _pca_frame(pts)
    q = (pts - c) @ vt.T
    ext = np.ptp(q, axis=0)
    sub = pts[:: max(1, len(pts) // 120_000)]
    if not (MM_SPAN_RANGE[0] <= ext[0] <= MM_SPAN_RANGE[1]) or ext[2] / ext[0] > SEAT_FLAT_RATIO \
            or classify_bore(sub, find_bore(sub)) != "other":
        return {"applicable": False, "count": 0, "shapes": {}}
    ij = np.floor((q[:, :2] - q[:, :2].min(0)) / px).astype(int) + 3
    occ = np.zeros(ij.max(0)[::-1] + 4, bool)
    occ[ij[:, 1], ij[:, 0]] = True
    occ = ndimage.binary_closing(occ, iterations=1)
    holes, _ = _enclosed_holes(occ)
    lab, k = ndimage.label(holes)
    shapes: dict = {}
    count = 0
    for sl, i in zip(ndimage.find_objects(lab), range(1, k + 1)):
        yy, xx = np.nonzero(lab[sl] == i)
        area = len(yy) * px * px
        d = 2 * math.sqrt(area / math.pi)
        if not SEAT_D_RANGE_MM[0] <= d <= SEAT_D_RANGE_MM[1]:
            continue
        xy = np.stack([xx, yy], 1).astype(float)
        xy -= xy.mean(0)
        w, v = np.linalg.eigh(np.cov(xy.T) + 1e-9 * np.eye(2))
        elong = math.sqrt(w[1] / max(w[0], 1e-9))
        pr = xy @ v
        box = np.prod(np.ptp(pr, axis=0) + 1)
        fill = len(yy) / box
        cls = "elongated" if elong >= 1.3 else "square" if fill >= 0.88 else "round"
        shapes[cls] = shapes.get(cls, 0) + 1
        count += 1
    return {"applicable": True, "count": count, "shapes": shapes}


def _count_score(a: int, b: int) -> float:
    """PLAN Phase 2 stone-count tolerance of the reading b: exact up to 5, ±10 % (at least 1) to 20, ±20 % above."""
    tol = 0 if b <= 5 else max(1, round(0.1 * b)) if b <= 20 else round(0.2 * b)
    return 1.0 if abs(a - b) <= tol else 0.5 if abs(a - b) <= 2 * tol + 1 else 0.0


def compare_seats(seats: dict, stones: Sequence[dict]) -> FeatureMatch | None:
    """Seats measured on the candidate vs the stones read from the photo (DesignSpec stone groups: count, shape).
    None when the seat check does not apply, or when the photo shows no stones: the openings of a stoneless
    openwork piece are not seats (a pierced key pendant has 8 of them). MATCH needs the count within tolerance and
    the same dominant shape class; DIFFERENT needs both measured and both wrong."""
    want = sum(int(g.get("count", 0)) for g in stones)
    if not seats.get("applicable") or want == 0:
        return None
    s = {"stone_count": _count_score(int(seats["count"]), want)}
    by_cls: dict = {}
    for g in stones:
        cls = SHAPE_CLASS.get(str(g.get("shape", "")).lower())
        if cls:
            by_cls[cls] = by_cls.get(cls, 0) + int(g.get("count", 0))
    if by_cls and seats["shapes"]:
        s["seat_shape"] = float(max(by_cls, key=by_cls.get) == max(seats["shapes"], key=seats["shapes"].get))
    notes = [f"{seats['count']} seats measured vs {want} stones read"]
    ok = all(v == 1.0 for v in s.values())
    bad = s["stone_count"] == 0.0 and s.get("seat_shape") == 0.0
    verdict = MATCH if ok else DIFFERENT if bad else PARTIAL
    return FeatureMatch(verdict, round(sum(s.values()) / len(s), 4), s, notes)


# Pavé seats on rings and sculpted (non-flat) pieces (#78 item 2). Point splats cannot show them, so they are
# measured: the piece becomes a height field (rings: the outer radius over an unwrap around the bore; other pieces:
# one field per ±PCA and ±model axis), the large-scale form is removed (a Gaussian of PIT_DETREND_MM, so a seat on a
# slope or on a curved bar is still a closed pit), and every closed basin (grayscale hole filling) deeper than
# PIT_DEPTH_MM is split at its separate minima. A seat cup or through-hole is such a pit; beads, prongs and the
# plate between beads are not, since the plate drains to the field's edge. Openwork gaps, texture and engraving can
# also form pits, so the measured count is a FLOOR check only: the judge vetoes a model with far fewer seats than
# the stones read (`compare_pave_seats`), never one with more. Calibration: analysis/JUDGE_COMPLEX.md §8.
PIT_PX_MM = 0.08  # height-field cell, as SEAT_PX_MM: a 0.4 mm seat hole (1 mm melee) is 5 cells across
PIT_DETREND_MM = 1.0  # Gaussian sigma of the removed form: wider than a seat, narrower than a bar or a dome
PIT_DEPTH_MM = 0.2  # a pit is at least this deep below its spill level (cups 0.3-0.6, through-holes 1-3)
PIT_DYNAMIC_MM = 0.12  # two minima in one basin are two seats when each is this much deeper than their saddle
PIT_D_RANGE_MM = (0.2, 10.0)  # equivalent diameter: a 0.2 mm hole (0.5 mm melee) to a large centre seat
PIT_MAX_ELONG = 2.5  # major / minor axis: engraved lines, slits and gaps between tiles are longer
PIT_MIN_SOLIDITY = 0.6  # area / convex-hull area: a bar seat between bead pairs is 0.66-0.78, an openwork gap less
PAVE_SEAT_SETTINGS = ("pave", "channel", "flush")  # settings whose stones sit in a cut seat, not on prongs
PAVE_SEAT_MIN_READ = 6  # the floor check needs at least this many seat-set stones read (pavé, not a 3-stone row)
PAVE_SEAT_FLOOR = 1 / 3  # fewer than a third of the read stones measured → DIFFERENT; readers over-count big
# fields by up to 2.7x (pavedome: 160 read, about 60 seats) and the check must survive that


def _pit_fields(pts: np.ndarray) -> list[tuple[str, np.ndarray, np.ndarray, bool]]:
    """(name, uv mm, height mm, wraps) per height field of a piece: a ring's outer radius unwrapped around its
    bore (u = arc length at the outer surface, v = along the finger), or each of the 6 ±PCA directions and the 6
    ±axes of the model's own frame for another piece. A face may lie along any PCA axis (a bar pendant's
    longest-but-one axis is its face normal), and a bail tilts the PCA frame 22° off the face of a bar pendant
    (synth C0004: 1 of 6 seats in the PCA fields, 5 in the model's +z), where engine-built models are posed."""
    sub = pts[:: max(1, len(pts) // 120_000)]
    bore = find_bore(sub)
    if bore is not None and classify_bore(sub, bore) != "other":
        z = bore["axis"] / np.linalg.norm(bore["axis"])
        e1 = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(z, e1)
        q = pts - bore["center"]
        r = np.hypot(q @ e1, q @ e2)
        u = (np.arctan2(q @ e2, q @ e1) + np.pi) * np.quantile(r, 0.9)
        return [("ring", np.stack([u, q @ z], 1), r, True)]
    c, vt = _pca_frame(pts)
    out = []
    for frame, q in (("pca", (pts - c) @ vt.T), ("world", pts - c)):
        for k, ax in enumerate("xyz"):
            uv = q[:, [i for i in range(3) if i != k]]
            out += [(f"{frame}+{ax}", uv, q[:, k], False), (f"{frame}-{ax}", uv, -q[:, k], False)]
    return out


def _height_grid(uv: np.ndarray, h: np.ndarray, wrap: bool, px: float = PIT_PX_MM) -> np.ndarray:
    """Top-most surface per cell (-inf where the field has no metal). Sampling gaps of one cell are filled from
    their neighbours; real holes stay empty. A ring unwrap is rolled so its seam falls where the field is quietest,
    never through a pavé field."""
    ij = np.floor((uv - uv.min(0)) / px).astype(int)
    H = np.full(ij.max(0) + 1, -np.inf)
    np.maximum.at(H, (ij[:, 0], ij[:, 1]), h)
    have = np.isfinite(H)
    gap = ndimage.binary_closing(have, iterations=1) & ~have
    H[gap] = ndimage.maximum_filter(H, size=3)[gap]
    if wrap:
        s = np.nan_to_num(np.nanstd(np.where(np.isfinite(H), H, np.nan), axis=1), nan=0.0)
        H = np.roll(H, -int(np.argmin(ndimage.uniform_filter1d(s, 25, mode="wrap"))), axis=0)
    return H


def _pits(H: np.ndarray, wrap: bool, px: float = PIT_PX_MM) -> list[dict]:
    """Closed pits of a height grid: [{d_mm, elong, depth_mm, solidity}], before the seat filters."""
    from skimage.measure import regionprops
    from skimage.morphology import h_maxima, reconstruction
    from skimage.segmentation import watershed
    f = np.isfinite(H)
    if not f.any():
        return []
    s = PIT_DETREND_MM / px
    mode = "wrap" if wrap else "constant"
    trend = ndimage.gaussian_filter(np.where(f, H, 0.0), s, mode=mode) / np.maximum(
        ndimage.gaussian_filter(f.astype(float), s, mode=mode), 1e-6)
    G = np.where(f, H - trend, -np.inf)
    G[~f] = G[f].min() - 0.5  # holes through the piece are the deepest level (a seat's through-hole)
    G = np.pad(G, 1, constant_values=G.min())
    seed = np.full_like(G, G.max())
    seed[[0, -1], :] = G[[0, -1], :]
    seed[:, [0, -1]] = G[:, [0, -1]]
    depth = (reconstruction(seed, G, method="erosion") - G)[1:-1, 1:-1]  # filled basins minus the surface
    region = depth > PIT_DEPTH_MM
    markers, n = ndimage.label(h_maxima(depth, PIT_DYNAMIC_MM) & region)
    if n == 0:
        return []
    seg = watershed(-depth, markers, mask=region)
    out = []
    for rp in regionprops(seg, intensity_image=depth):
        out.append({"d_mm": round(2 * math.sqrt(rp.area * px * px / math.pi), 3),
                    "elong": round(rp.axis_major_length / max(rp.axis_minor_length, 1.0), 3),
                    "depth_mm": round(float(rp.intensity_max), 3), "solidity": round(float(rp.solidity), 3)})
    return out


def _is_seat_pit(p: dict) -> bool:
    return (PIT_D_RANGE_MM[0] <= p["d_mm"] <= PIT_D_RANGE_MM[1] and p["elong"] <= PIT_MAX_ELONG
            and p["solidity"] >= PIT_MIN_SOLIDITY and p["depth_mm"] >= PIT_DEPTH_MM)


def pave_seat_layout(pts: np.ndarray, px: float = PIT_PX_MM) -> dict:
    """Seat-like pits on any piece, rings and sculpted surfaces included (mm points, e.g. SEAT_POINTS samples).
    count = the most seat pits seen in one field (a seat faces one way; the other fields see its back or its
    through-hole). Synth: 53/53 pavé, halo, channel and bar models reach their true count (99/99 signet pavé, 6/6
    bar rows); designer rings: rg154 16 (14 stones in the STL), rg168 13 (11), rg173 8 (8), pavedome 69 (about 57
    holes) (analysis/JUDGE_COMPLEX.md §8)."""
    ext = np.ptp(pts, axis=0).max()
    if not MM_SPAN_RANGE[0] <= ext <= MM_SPAN_RANGE[1]:
        return {"applicable": False, "count": 0, "fields": {}}
    fields = {}
    for name, uv, h, wrap in _pit_fields(pts):
        fields[name] = sum(_is_seat_pit(p) for p in _pits(_height_grid(uv, h, wrap, px), wrap, px))
    best = max(fields, key=fields.get)
    return {"applicable": True, "count": fields[best], "field": best, "fields": fields}


def pave_seat_count_along(pts: np.ndarray, up, px: float = PIT_PX_MM) -> int:
    """Seat pits of one surface patch seen along its own facing `up` (a figurative ring's leaf, whose seats face
    the head's way, not the ring's radius): pave_seat_layout's pit raster and seat filters on the height field of
    `pts` along `up`. For pavé that faces several ways, a caller adds each such patch's count to the main field's
    count over the rest of the piece, so no seat is counted twice (#223)."""
    up = np.asarray(up, float) / np.linalg.norm(up)
    e1 = np.cross(up, [1.0, 0, 0] if abs(up[0]) < 0.9 else [0, 1.0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    uv = np.stack([pts @ e1, pts @ e2], 1)
    return int(sum(_is_seat_pit(p) for p in _pits(_height_grid(uv, pts @ up, False, px), False, px)))


def compare_pave_seats(seats: dict, stones: Sequence[dict]) -> FeatureMatch | None:
    """Floor check of the seats measured on the candidate (`pave_seat_layout`) against the seat-set stones read
    from the photo (PAVE_SEAT_SETTINGS). None unless at least PAVE_SEAT_MIN_READ such stones are read. MATCH when
    the seats reach the read count within the PLAN tolerance (more is fine: other pits count too), DIFFERENT when
    fewer than PAVE_SEAT_FLOOR of them are there (a pavé surface without cut seats: AI bumps, a missed field),
    else PARTIAL."""
    want = sum(int(g.get("count") or 0) for g in stones if str(g.get("setting", "")).lower() in PAVE_SEAT_SETTINGS)
    if not seats.get("applicable") or want < PAVE_SEAT_MIN_READ:
        return None
    got = int(seats["count"])
    s = {"pave_seats": 1.0 if got >= want or _count_score(got, want) == 1.0 else
         0.0 if got < PAVE_SEAT_FLOOR * want else 0.5}
    verdict = {1.0: MATCH, 0.5: PARTIAL, 0.0: DIFFERENT}[s["pave_seats"]]
    return FeatureMatch(verdict, s["pave_seats"], s, [f"{got} seat pits measured ({seats.get('field')}) vs {want} "
                                                      f"seat-set stones read"])


def part_closeups(pts: np.ndarray, nrm: np.ndarray, layout: PartLayout, size: int = 384, metal: str = "yellow",
                  copies: int = 3) -> tuple[Image.Image, list]:
    """Judge-sheet panels for a laid-flat piece (#96), from canonical points (+z up, so the top view looks down
    -z): a strip of `copies` real parts in a row (members of the most repeated part type, then the next largest
    islands; never one part pasted several times, since the parts of a mixed-shape bracelet differ), and one
    top-down close-up per distinct part type, each cropped to that part, plus a tilted detail of one end for a long
    part: [(caption, image)]."""
    main = max(layout.types, key=lambda t: (t["count"], t["share"]))
    top = view_rotation(0, 0, 0)

    def one(island, px):
        sel = layout.labels == island
        return Image.fromarray(render_points(pts[sel], nrm[sel], top, px, metal=metal)[0])
    def detail(island, px):
        # a long part (a ladder of 10 box settings) shows each seat at a few pixels: zoom to one end, tilted
        sel = np.nonzero(layout.labels == island)[0]
        xy = pts[sel, :2] - pts[sel, :2].mean(0)
        _, v = np.linalg.eigh(np.cov(xy.T) + 1e-12 * np.eye(2))
        u, w = xy @ v[:, -1], np.ptp(xy @ v[:, 0])  # along and across the part's in-plane principal axes
        if np.ptp(u) < PART_LONG_RATIO * max(w, 1e-9):
            return None
        end = sel[u <= u.min() + PART_DETAIL_WIDTHS * w]
        # long axis along the screen x, then tilted 45°: the box walls and corner posts of each seat show
        R = view_rotation(0, 45, 0) @ view_rotation(0, 0, -math.degrees(math.atan2(v[1, -1], v[0, -1])))
        return Image.fromarray(render_points(pts[end], nrm[end], R, px, metal=metal)[0])
    rest = [i for t in layout.types for i in t["members"] if i not in main["members"]]
    row = (main["members"] + rest)[:copies]
    row += row[:1] * (copies - len(row))  # fewer islands than copies: repeat the main part
    tiles = [one(i, size * 3 // 4) for i in row]
    strip = Image.new("RGB", (tiles[0].width * copies, tiles[0].height), "white")
    for i, tile in enumerate(tiles):
        strip.paste(tile, (i * tile.width, 0))
    closes = []
    for t in layout.types:
        closes.append((f"PART {t['type']}  x{t['count']}", one(t["members"][0], size)))
        zoom = detail(t["members"][0], size)
        if zoom is not None:
            closes.append((f"PART {t['type']}  detail: one end, tilted 45", zoom))
    return strip, closes


# ---------------------------------------------------------------------------------------------------------
# Photo object mask and silhouette matching
# ---------------------------------------------------------------------------------------------------------


def load_rgb(path_or_img, background=(255, 255, 255)) -> tuple[np.ndarray, np.ndarray | None]:
    """RGB float array in [0,1] composited on `background`, and the alpha channel when the image has a
    meaningful one (otherwise None)."""
    im = path_or_img if isinstance(path_or_img, Image.Image) else Image.open(path_or_img)
    alpha = None
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        a = np.asarray(im)[..., 3] / 255.0
        if a.min() < 0.5 and a.max() > 0.5:
            alpha = a
        bg = Image.new("RGBA", im.size, tuple(background) + (255,))
        bg.alpha_composite(im)
        im = bg
    return np.asarray(im.convert("RGB"), float) / 255.0, alpha


def object_mask(rgb: np.ndarray, alpha: np.ndarray | None = None) -> np.ndarray:
    """Foreground mask. Alpha when present; otherwise distance from a smooth background model fitted to
    the image border (handles gradients and vignetting), with a threshold set from the border's own spread."""
    h, w = rgb.shape[:2]
    if alpha is not None:
        m = alpha > 0.5
    else:
        yy, xx = np.mgrid[0:h, 0:w]
        yy, xx = yy / h - 0.5, xx / w - 0.5
        b = max(2, min(h, w) // 40)
        border = np.zeros((h, w), bool)
        border[:b], border[-b:], border[:, :b], border[:, -b:] = True, True, True, True
        A = np.stack([np.ones(h * w), xx.ravel(), yy.ravel(), xx.ravel() ** 2, yy.ravel() ** 2,
                      (xx * yy).ravel()], 1)
        Ab = A[border.ravel()]
        bgm = np.empty((h * w, 3))
        for c in range(3):
            coef, *_ = np.linalg.lstsq(Ab, rgb[..., c].ravel()[border.ravel()], rcond=None)
            bgm[:, c] = A @ coef
        d = np.linalg.norm(rgb.reshape(-1, 3) - bgm, axis=1).reshape(h, w)
        thr = max(0.08, 2.5 * np.quantile(d[border], 0.95))
        m = d > thr
        m = ndimage.binary_opening(m, iterations=1)
    lab, k = ndimage.label(m)
    if k:
        sizes = ndimage.sum(m, lab, range(1, k + 1))
        keep = np.nonzero(sizes >= max(30, 0.02 * sizes.max()))[0] + 1
        m = np.isin(lab, keep)
    return m


def _mask_desc(mask: np.ndarray, res: int = 64) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return np.zeros((res, res), bool)
    crop = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = crop.shape
    s = (res - 2) / max(h, w)
    im = Image.fromarray(crop.astype(np.uint8) * 255).resize((max(1, round(w * s)), max(1, round(h * s))),
                                                              Image.BILINEAR)
    out = np.zeros((res, res), bool)
    a = np.asarray(im) > 127
    oy, ox = (res - a.shape[0]) // 2, (res - a.shape[1]) // 2
    out[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
    return out


SIL_VIEWS = [(az, el) for el in (-60, -30, 0, 30, 60, 85) for az in range(0, 360, 20)]
SIL_ROLLS = list(range(-40, 41, 10))  # photos are near-upright; the canonical frame fixes the rest
SIL_MATCH = 0.70  # best split on the 87 calibration pairs, only 70% accurate: informational, never a verdict


def silhouette_bank(mesh_or_pts, frame: np.ndarray | None = None, res: int = 64) -> tuple[np.ndarray, list]:
    """Normalised silhouettes of the candidate over the view sphere: (K x res x res bool, [(az, el, roll)])."""
    if isinstance(mesh_or_pts, trimesh.Trimesh):
        pts, _ = sample_surface(mesh_or_pts, 60000, 1)
    else:
        pts = mesh_or_pts
    if frame is not None:
        pts = pts @ frame.T
    descs, params = [], []
    k = 2 * res
    for az, el in SIL_VIEWS:
        p = pts @ view_rotation(az, el).T
        for rl in SIL_ROLLS:
            c, s_ = math.cos(math.radians(rl)), math.sin(math.radians(rl))
            x = c * p[:, 0] - s_ * p[:, 1]
            y = s_ * p[:, 0] + c * p[:, 1]
            span = max(np.ptp(x), np.ptp(y)) or 1.0
            ij = np.floor(np.stack([(x - x.min()) / span, (y.max() - y) / span], 1) * (k - 1)).astype(int)
            m = np.zeros((k, k), bool)
            m[ij[:, 1], ij[:, 0]] = True
            m = ndimage.binary_closing(m, iterations=2)
            descs.append(_mask_desc(m, res))
            params.append((az, el, rl))
    return np.stack(descs), params


def silhouette_match(bank_or_mesh, photo_mask: np.ndarray, frame: np.ndarray | None = None,
                     res: int = 64) -> dict:
    """Best IoU between the photo's object outline and orthographic silhouettes of the candidate over a view
    sphere. `bank_or_mesh` is a mesh, points, or a `silhouette_bank` result. Returns {iou, azim, elev, roll}."""
    bank = bank_or_mesh if isinstance(bank_or_mesh, tuple) else silhouette_bank(bank_or_mesh, frame, res)
    descs, params = bank
    t = _mask_desc(photo_mask, descs.shape[1])
    inter = (descs & t).sum((1, 2))
    union = (descs | t).sum((1, 2))
    iou = inter / np.maximum(union, 1)
    i = int(np.argmax(iou))
    az, el, rl = params[i]
    return {"iou": round(float(iou[i]), 4), "azim": az, "elev": el, "roll": rl}


def _sil_desc(pts: np.ndarray, az: float, el: float, rl: float, res: int = 64) -> np.ndarray:
    """One silhouette of `silhouette_bank`, at any pose (same projection, raster and closing)."""
    p = pts @ view_rotation(az, el).T
    c, s_ = math.cos(math.radians(rl)), math.sin(math.radians(rl))
    x = c * p[:, 0] - s_ * p[:, 1]
    y = s_ * p[:, 0] + c * p[:, 1]
    k = 2 * res
    span = max(np.ptp(x), np.ptp(y)) or 1.0
    ij = np.floor(np.stack([(x - x.min()) / span, (y.max() - y) / span], 1) * (k - 1)).astype(int)
    m = np.zeros((k, k), bool)
    m[ij[:, 1], ij[:, 0]] = True
    return _mask_desc(ndimage.binary_closing(m, iterations=2), res)


SIL_REFINE_STARTS = 8  # the bank's best poses searched around: a thin piece's IoU peak is only ≈ 5° wide, so the
# bank point nearest the true pose can rank well below the bank's best (a ring 9° off-grid: 0.52 there, 0.82 at the pose)
SIL_REFINE_GRID = (-10.0, -5.0, 0.0, 5.0, 10.0)  # deg, every axis, around each start: covers the bank's 20° spacing
SIL_REFINE_STEPS = (2.5, 1.25)  # deg: pattern search from the grid's 3 best poses


def silhouette_refine(pts: np.ndarray, photo_mask: np.ndarray, bank=None, res: int = 64) -> dict:
    """`silhouette_match`, then a finer pose search: a 5° grid around the bank's best poses and a pattern search
    down to 1.25°. The bank alone samples the pose at 20° / 10° steps, so a sub-0.1 mm change of the mesh can move
    its best IoU by ±0.01 (CB09, #223); the refined optimum is stable to that. Same projection, raster and IoU as the
    bank. Returns silhouette_match's dict plus `coarse_iou` (the bank's own value, the calibrated measure)."""
    bank = bank if bank is not None else silhouette_bank(pts, None, res)
    descs, params = bank
    t = _mask_desc(photo_mask, descs.shape[1])

    def score(q):
        d = _sil_desc(pts, q[0], min(90.0, max(-90.0, q[1])), q[2], res)
        return float((d & t).sum()) / max(1, int((d | t).sum()))

    iou = (descs & t).sum((1, 2)) / np.maximum((descs | t).sum((1, 2)), 1)
    seen = {}
    for i in np.argsort(-iou)[:SIL_REFINE_STARTS]:
        p0 = params[int(i)]
        for da in SIL_REFINE_GRID:
            for de in SIL_REFINE_GRID:
                for dr in SIL_REFINE_GRID:
                    q = (p0[0] + da, min(90.0, max(-90.0, p0[1] + de)), p0[2] + dr)
                    if q not in seen:
                        seen[q] = score(q)
    best = None
    for q in sorted(seen, key=seen.get, reverse=True)[:3]:
        pose, s = np.array(q, float), seen[q]
        for step in SIL_REFINE_STEPS:
            moved = True
            while moved:
                moved = False
                for ax in range(3):
                    for sg in (-1, 1):
                        cand = pose.copy()
                        cand[ax] += sg * step
                        cand[1] = min(90.0, max(-90.0, cand[1]))
                        v = score(cand)
                        if v > s + 1e-9:
                            pose, s, moved = cand, v, True
        if best is None or s > best[1]:
            best = (pose, s)
    pose, s = best
    return {"iou": round(s, 4), "azim": round(float(pose[0]) % 360, 2), "elev": round(float(pose[1]), 2),
            "roll": round(float(pose[2]), 2), "coarse_iou": round(float(iou.max()), 4)}


# ---------------------------------------------------------------------------------------------------------
# Vision rubric (provider-pluggable)
# ---------------------------------------------------------------------------------------------------------

RUBRIC_CRITERIA = ("piece_type", "silhouette", "motif", "stone_layout", "proportions", "details")
RUBRIC_WEIGHTS = {"silhouette": 0.25, "motif": 0.30, "stone_layout": 0.20, "proportions": 0.15, "details": 0.10}
RUBRIC_VERSION = 3  # v2: per-part scoring, preview-blur rule, extraneous_geometry flag, 1/3 anchors (JUDGE_RUBRIC_V2.md)
# v3 (#78, #96, analysis/JUDGE_COMPLEX.md): legibility and brand-signature gates, part close-ups and pair crops
RUBRIC_GATES = ("legibility", "signature")  # scored 0-4 like the criteria, never weighted; < GATE_MIN caps at PARTIAL
GATE_MIN = 3

RUBRIC = """\
You judge whether a CANDIDATE jewelry model is the same design as a REFERENCE photo.
The candidate is shown as plain metal renders from several angles (one angle chosen to match the photo).
The reference is a product photo or a studio render.

Judge DESIGN identity only. IGNORE all of these, because they never change the design:
- metal colour, two-tone plating, render quality, lighting, background, reflections, watermarks
- missing gemstones: candidate models carry no stones; empty seats, cups, prongs and holes stand for them
- ring size and overall scale
- chains, ear hooks and jump rings that appear only in the photo
- a photo that shows several copies of the piece

PREVIEW RENDERS. The candidate views are point-splat previews, not photoreal renders. They may blur, fuse or
roughen thin prongs, wires, beads, milgrain and pave. Judge STRUCTURE, not sharpness: the number, position,
direction and spacing of prongs, wires and seats. Never lower a score because a feature looks lumpy, soft or
noisy; lower it only when a feature is missing, added, or in a different place or number.

CAST PARTS LAID FLAT. Bracelets, earrings and sets are often modelled as separate cast parts laid out flat or
apart (links in a row, an earring front beside its back). Never lower a score because the parts are not
assembled. Instead:
1. List the distinct part types in the candidate; identical repeats (e.g. 12 equal links) are ONE part type.
2. Score every criterion for each part type against its counterpart in the photo: silhouette and proportions
   of that part against the matching section of the reference, details of that part. For stone_layout, judge
   the per-part stone pattern, and the total count = per-part count x number of parts, against the photo.
3. A part type that has no counterpart where the photo shows that region scores 0 on motif and details. A part
   that the photo cannot show (a hidden back, a clasp out of frame) is left out.
4. The scores for the piece are the MEAN over part types of each criterion (piece_type: the minimum).
   Report the per-part scores in "parts"; the engine computes the mean.
Piece type of a laid-flat part is the category of the assembled piece (a bracelet link is a bracelet).
When the sheet carries PART close-ups (one top-down close-up per distinct part type, and a strip of real parts
in a row), score each part type from its close-up: seat count, seat shapes and the outline of that part. Never
score a part type from the overview, where hinges and connectors dominate. Parts of one size that carry
different stone shapes are different part types: a mixed-shape piece's stone layout is all its close-ups
together, not any single one.

PAIRS. When the photo shows a pair or several copies (earrings, cufflinks), the reference panel is cropped to one
copy; compare the candidate with that one copy.

EXTRANEOUS GEOMETRY. Set "extraneous_geometry": true when the candidate contains metal that belongs to no
jewelry: a fused floor or background plate, a slab or sheet the piece sits on, print supports, stray sheets,
webs or filaments between parts, detached blobs or debris. Score all criteria AS IF that geometry were
removed (the design question), and set the flag (the ship question): the engine then caps the verdict at
PARTIAL. Do not set it for real design features (a gallery, a bezel back, an open-back plate under pave,
a bar that joins links, a bail).

Score each criterion 0-4 (use the written anchors; the in-between values are for cases between two anchors):
- piece_type: 4 = same category (ring / pendant / earring / bracelet / necklace); 0 = different. Use only 0 or 4.
- silhouette: overall outline and mass distribution from comparable angles.
  4 = same; 3 = same with small deviations; 2 = similar family; 1 = loosely similar; 0 = unrelated.
- motif: the principal motif (flower, figure, leaf, knot, signet emblem, halo, cluster...) and where it sits.
  4 = same motif, same placement; 3 = same motif and placement, one element differs (a petal shape, a
  leaf count off by one); 2 = related motif or a different placement; 1 = the same broad category only
  (both floral, both geometric); 0 = a different motif or none.
- stone_layout: number, arrangement and shape of stone positions (seats count as stones).
  4 = same count (+-10%) and pattern, same seat shapes;
  3 = same pattern, count off by one or two, or seat shapes not resolvable in the preview;
  2 = same pattern, a clearly different count or a different stone shape;
  1 = only the principal stone matches (same centre stone, but the accent or side-stone layout differs);
  0 = a different layout.
  When neither piece has stones, give 4. Melted or fused pave on the candidate counts by its seats or
  bumps; when the pave area is right but the seats cannot be counted, give 3.
- proportions: head/top size relative to the band or body, band width and taper, height.
  4 = same; 3 = one ratio visibly off (e.g. the head a little taller, the band a little wider);
  2 = noticeably different (two ratios off, or one off by about a third or more);
  1 = only the overall type of proportion matches (e.g. both a big head on a thin band);
  0 = very different.
- details: secondary details (beads, scrolls, openwork, engraving, texture, wire curls, edges).
  4 = all present; 3 = one secondary detail missing or different; 2 = some missing or different;
  1 = one detail matches; 0 = none match.

Two GATES, scored 0-4 the same way. They do not enter the mean, but either one below 3 caps the verdict at
PARTIAL, because a buyer rejects the piece for it whatever else is right:
- legibility: lettering, monograms, numerals, crests and emblems the photo shows.
  4 = every letter and emblem element readable and in place (or the photo shows none); 3 = readable, edges
  soft; 2 = some letters or emblem parts unreadable or garbled; 1 = only blobs where the text or emblem is;
  0 = missing.
- signature: the signature elements of the design's house style that the photo shows, the things that make a
  buyer name the brand or the model. Examples: Serpenti scale tiles and the coiled body; a Panthere head with
  spots, an articulated or bypass body; Buccellati rigato/telato engraving and lace openwork; an Alhambra
  clover with a beaded edge; a nail head and point; a stacked spiral band; a six-prong solitaire head; enamel
  stripes or plaques on an animal; a hedgehog's pyramid spikes. List them in "signature_elements".
  4 = every signature element present and placed right (or the photo shows none); 3 = all present, one
  softened; 2 = one missing or wrong; 1 = only the general idea; 0 = none.

Then give the overall verdict: "match" (a buyer would accept it as the same piece), "partial" (the same
idea or family, but a buyer would notice that it is a different piece), or "different".
Give a one-sentence reason.
"""

_SCORE = {"type": "integer", "enum": [0, 1, 2, 3, 4]}
RUBRIC_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        **{k: _SCORE for k in RUBRIC_CRITERIA + RUBRIC_GATES},
        "signature_elements": {"type": "array", "items": {"type": "string"}},
        "extraneous_geometry": {"type": "boolean"},
        "parts": {"type": "array", "items": {
            "type": "object",
            "properties": {"part": {"type": "string"}, **{k: _SCORE for k in RUBRIC_CRITERIA}},
            "required": ["part"] + list(RUBRIC_CRITERIA), "additionalProperties": False}},
        "verdict": {"type": "string", "enum": [MATCH, PARTIAL, DIFFERENT]},
        "reason": {"type": "string"},
    },
    "required": list(RUBRIC_CRITERIA + RUBRIC_GATES) + ["signature_elements", "extraneous_geometry", "parts",
                                                         "verdict", "reason"],
    "additionalProperties": False,
}

# calibrated in analysis/JUDGE_CALIBRATION.md §1 on the 29 training pairs (87 judgments); kept in rubric v2
# (analysis/JUDGE_RUBRIC_V2.md, third blind round)
RUBRIC_MATCH = 3.0  # weighted mean score (0-4) at or above → match, if motif and stone layout hold
RUBRIC_DIFFERENT = 2.0  # below → different
# v3: a MATCH carrying details < 3 needs an exact motif (4, or a part mean >= 3.5). It changes no verdict in runs
# 1, 3, 3b or the 12 bench judgments and removes the one false MATCH of the complex round (rg180 vs rg188: motif 3,
# details 2, the judge's own reason naming the missing surround and shank); JUDGE_COMPLEX.md §4
MOTIF_EXACT = 3.5


def aggregate_parts(parts: Sequence[dict]) -> dict:
    """Piece-level scores from per-part-type scores (laid-flat multi-part pieces, RUBRIC "CAST PARTS"):
    the mean over part types per criterion, the minimum for piece_type."""
    if not parts:
        raise ValueError("no parts to aggregate")
    out = {}
    for k in RUBRIC_CRITERIA:
        v = [float(p[k]) for p in parts]
        out[k] = min(v) if k == "piece_type" else sum(v) / len(v)
    return out


@dataclass
class VisionJudgment:
    scores: dict  # criterion → 0..4 (a part mean may be fractional)
    verdict: str  # the judge's own overall call
    reason: str = ""
    provider: str = ""
    extraneous_geometry: bool = False  # non-jewelry metal in the candidate (plate, support, sheet, debris)
    parts: list = field(default_factory=list)  # per-part-type scores for laid-flat multi-part pieces
    gates: dict = field(default_factory=dict)  # rubric v3 legibility / signature (absent in v1-v2 recordings = 4)

    @property
    def weighted(self) -> float:
        return sum(RUBRIC_WEIGHTS[k] * self.scores[k] for k in RUBRIC_WEIGHTS)


def rubric_verdict(j: VisionJudgment) -> str:
    """Deterministic verdict from the per-criterion scores (the judge's own overall call is recorded, but the
    engine decides by these calibrated rules so that every provider is held to the same standard).
    Extraneous geometry caps the verdict at PARTIAL: the design may be right, but the mesh cannot ship.
    So does a rubric v3 gate (legibility, signature) below GATE_MIN: illegible lettering or a lost brand
    signature is a different piece to a buyer (CB13, #78). And so do two deviations at once: a motif one element
    off (< MOTIF_EXACT) together with a secondary detail missing (details < 3) is noticed by a buyer (the
    rubric's own "partial"); analysis/JUDGE_COMPLEX.md §4."""
    if j.scores.get("piece_type", 4) == 0:
        return DIFFERENT
    w = j.weighted
    if w < RUBRIC_DIFFERENT:
        return DIFFERENT
    two_off = j.scores["motif"] < MOTIF_EXACT and j.scores["details"] < 3
    if w >= RUBRIC_MATCH and j.scores["motif"] >= 3 and j.scores["stone_layout"] >= 2 and not two_off \
            and not j.extraneous_geometry and all(j.gates.get(g, 4) >= GATE_MIN for g in RUBRIC_GATES):
        return MATCH
    return PARTIAL


class VisionProvider(Protocol):
    name: str

    def judge(self, candidate_images: Sequence[Image.Image], reference_image: Image.Image,
              key: str | None = None) -> VisionJudgment: ...


def _check_scores(d: dict, where: str = "") -> dict:
    scores = {k: int(d[k]) for k in RUBRIC_CRITERIA}
    for k, v in scores.items():
        if not 0 <= v <= 4:
            raise ValueError(f"{where}{k}={v} outside 0..4")
    return scores


def parse_judgment(data: dict, provider: str = "") -> VisionJudgment:
    """Validate a judgment (rubric v3; v1-v2 recordings without the flag, parts or gates still parse). With "parts",
    the piece scores are the part aggregate (`aggregate_parts`), whatever top-level scores were given."""
    parts = [{"part": str(p.get("part", f"part{i + 1}")), **_check_scores(p, f"part {i + 1}: ")}
             for i, p in enumerate(data.get("parts") or [])]
    scores = aggregate_parts(parts) if parts else _check_scores(data)
    verdict = data.get("verdict", "")
    if verdict not in (MATCH, PARTIAL, DIFFERENT):
        raise ValueError(f"bad verdict {verdict!r}")
    flag = data.get("extraneous_geometry", False)
    if not isinstance(flag, bool):
        raise ValueError(f"extraneous_geometry must be a boolean, got {flag!r}")
    gates = {g: int(data[g]) for g in RUBRIC_GATES if g in data}
    for g, v in gates.items():
        if not 0 <= v <= 4:
            raise ValueError(f"{g}={v} outside 0..4")
    return VisionJudgment(scores, verdict, data.get("reason", ""), provider, flag, parts, gates)


class RecordedVisionProvider:
    """Replays judgments recorded as data (JSON: {key: {criterion: score, ..., verdict, reason}}).
    Used for calibration, offline tests and audits."""

    def __init__(self, path_or_dict, name: str = "recorded"):
        self.name = name
        if isinstance(path_or_dict, dict):
            self.data = path_or_dict
        else:
            with open(path_or_dict, encoding="utf-8") as f:
                self.data = json.load(f)
        self.data = self.data.get("judgments", self.data)

    def judge(self, candidate_images, reference_image, key: str | None = None) -> VisionJudgment:
        if key not in self.data:
            raise KeyError(f"no recorded judgment for {key!r}")
        rec = self.data[key]
        return parse_judgment(rec, rec.get("judge", self.name))


def _png_b64(im: Image.Image, max_side: int = 1024) -> str:
    im = im.convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.standard_b64encode(buf.getvalue()).decode()


WAITS = (15, 45, 120)  # seconds before a live judge that gave no answer (an outage, not a "no") is asked again


class AnthropicVisionProvider:
    """Production provider: Claude through the Anthropic API, following RUBRIC exactly with a JSON schema
    output. Needs ANTHROPIC_API_KEY (a GitHub secret). The `anthropic` package is imported lazily so the
    offline engine does not depend on it."""

    def __init__(self, model: str = "claude-opus-5-6", effort: str = "high", client=None):
        self.model, self.effort, self.name = model, effort, f"anthropic:{model}"
        self._client = client

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def build_request(self, candidate_images, reference_image) -> dict:
        content = [{"type": "text", "text": "REFERENCE photo:"},
                   {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": _png_b64(reference_image)}},
                   {"type": "text", "text": f"CANDIDATE renders ({len(candidate_images)} views):"}]
        for im in candidate_images:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                        "data": _png_b64(im, 768)}})
        content.append({"type": "text", "text": "Score the candidate against the reference with the rubric."})
        return {
            "model": self.model, "max_tokens": 16000, "system": RUBRIC,
            "thinking": {"type": "adaptive"}, "output_config": {
                "effort": self.effort, "format": {"type": "json_schema", "schema": RUBRIC_JSON_SCHEMA}},
            "messages": [{"role": "user", "content": content}],
        }

    def judge(self, candidate_images, reference_image, key: str | None = None) -> VisionJudgment:
        resp = self._get_client().messages.create(**self.build_request(candidate_images, reference_image))
        if resp.stop_reason == "refusal":
            raise RuntimeError(f"vision judge refused: {getattr(resp, 'stop_details', None)}")
        if resp.stop_reason == "schema_enforcement_failed":
            raise RuntimeError("vision judge gave an answer outside the rubric's form")
        text = next(b.text for b in resp.content if b.type == "text")
        return parse_judgment(json.loads(text), self.name)


# ---------------------------------------------------------------------------------------------------------
# Combined design-match verdict
# ---------------------------------------------------------------------------------------------------------


@dataclass
class DesignVerdict:
    verdict: str
    signals: dict


def judge_design_match(vision: VisionJudgment | None = None, geometry: FeatureMatch | None = None,
                       spec: FeatureMatch | None = None, silhouette: dict | None = None,
                       seats: FeatureMatch | None = None, laid_flat: bool | None = None,
                       pave_seats: FeatureMatch | None = None) -> DesignVerdict:
    """Combine the available signals.
    - With vision: the rubric decides (it is the only signal calibrated on photo-vs-model pairs). On a laid-flat
      multi-part piece (`laid_flat`, or a judgment scored per part) a vision MATCH needs a geometry signal to
      agree, the mesh comparison or the measured seats vs the reading; else it is PARTIAL (#96: every false
      MATCH of round 3 was a misread laid-flat sheet).
    - Without vision (#87): the feature signals must ALL agree. The result is the weakest of geometry, spec and
      seats, so a geometry MATCH no longer outvotes a spec that sees a different setting or stone count.
    - Vetoes: a piece-type mismatch makes it DIFFERENT; a DIFFERENT feature signal caps a MATCH at PARTIAL.
    The seat signal counts only on laid-flat pieces, where it is validated (3/3 bracelets); on one-piece work it is
    recorded but ignored, since openwork openings read as seats (a pierced key pendant). The silhouette score
    never decides.
    - `pave_seats` (#78, `compare_pave_seats`) is a floor check for any piece: seat pits measured vs the pavé
      stones read. Its DIFFERENT (far fewer seats than stones) caps a MATCH at PARTIAL, with or without vision."""
    sig, rules = {}, []
    if vision is not None:
        sig["vision"] = {"verdict": rubric_verdict(vision), "weighted": round(vision.weighted, 3),
                         "scores": vision.scores, "provider": vision.provider,
                         "extraneous_geometry": vision.extraneous_geometry, "gates": vision.gates}
    for name, x in (("geometry", geometry), ("spec", spec), ("seats", seats), ("pave_seats", pave_seats)):
        if x is not None:
            sig[name] = asdict(x)
    if silhouette is not None:
        sig["silhouette"] = silhouette
    multi = bool(laid_flat) if laid_flat is not None else bool(vision is not None and vision.parts)
    if seats is not None and not multi:
        sig["seats"]["ignored"] = "not a laid-flat piece"
        seats = None
    feats = [x for x in (geometry, spec, seats, pave_seats) if x is not None]
    if vision is None and not feats:
        raise ValueError("no signal to judge with")
    rank = {MATCH: 2, PARTIAL: 1, DIFFERENT: 0}
    if vision is not None:
        v = sig["vision"]["verdict"]
        if v == MATCH and multi and not any(x is not None and x.verdict == MATCH for x in (geometry, seats)):
            v = PARTIAL
            rules.append("laid-flat: vision MATCH without geometry agreement")
    else:
        v = min((x.verdict for x in feats), key=rank.get)
    if any(x.scores.get("piece_type", 1) == 0 for x in feats):
        v = DIFFERENT
        rules.append("piece type differs")
    elif v == MATCH and any(x.verdict == DIFFERENT for x in feats):
        v = PARTIAL
        rules.append("a feature signal is DIFFERENT")
    if rules:
        sig["rules"] = rules
    return DesignVerdict(v, sig)


# ---------------------------------------------------------------------------------------------------------
# Render quality
# ---------------------------------------------------------------------------------------------------------

# Acceptance ranges calibrated on the designers' 18 studio renders (analysis/JUDGE_CALIBRATION.md §4): each
# range is the designer [min, max] widened by half its spread (one-sided metrics: [0, 2·max]); every designer
# render passes by construction. Two floors were set by hand and are marked.
RENDER_RANGES = {
    "object_luma": (0.7067, 0.8246),  # mean luminance on the object (high-key studio look)
    "clip_high": (0.0, 0.0427),  # share of object pixels blown out (> 0.98)
    "clip_low": (0.0, 0.0058),  # share of object pixels crushed (< 0.02)
    "dynamic_range": (0.1872, 0.9925),  # p98 - p2 luminance on the object: metal needs contrast
    "sharpness": (0.1287, 0.2944),  # p95 gradient magnitude inside the object, at 1024 px
    "bg_noise": (0.0, 0.0163),  # std of the background after removing a smooth trend
    "bg_clutter": (0.0, 0.0038),  # share of background pixels off the trend by > 0.1
    "fill": (0.12, 0.95),  # object bbox / frame (rule gives 0..1; floor 0.12 set by hand: no lost tiny piece)
    "edge_touch": (0.0, 0.0196),  # share of the frame border covered by the object (cropping)
    "center_offset": (0.0, 0.1566),  # bbox centre distance from the frame centre (fraction of side)
    "highlight": (0.03, 0.4235),  # share of object pixels > 0.9 (rule gives 0; floor 0.03 by hand: matte ≠ metal)
    "saturation": (0.0938, 0.289),  # mean colour saturation on the object (metal colour present)
}


def render_quality_metrics(img) -> dict:
    """Measurable render-quality criteria on one image (path, PIL image or RGB array)."""
    if isinstance(img, np.ndarray):
        rgb, alpha = (img.astype(float) / 255.0 if img.dtype == np.uint8 else img), None
    else:
        rgb, alpha = load_rgb(img)
    h, w = rgb.shape[:2]
    if max(h, w) > 1024:  # metrics are defined at 1024 px on the long side
        s = 1024 / max(h, w)
        pil = Image.fromarray((rgb * 255).astype(np.uint8)).resize((round(w * s), round(h * s)), Image.LANCZOS)
        rgb = np.asarray(pil, float) / 255.0
        if alpha is not None:
            alpha = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize(pil.size), float) / 255
        h, w = rgb.shape[:2]
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722])
    m = object_mask(rgb, alpha)
    if m.sum() < 50:
        return {"empty": True}
    obj = luma[m]
    ys, xs = np.nonzero(m)
    gy, gx = np.gradient(luma)
    grad = np.hypot(gx, gy)
    edge = m & ~ndimage.binary_erosion(m, iterations=2)
    inner = ndimage.binary_erosion(m, iterations=2)
    # sharpness: strongest local gradients inside the object (texture/edge crispness), robust to size
    sharp = float(np.quantile(grad[inner], 0.95)) if inner.sum() > 50 else float(np.quantile(grad[edge], 0.9))
    bgmask = ~ndimage.binary_dilation(m, iterations=max(3, min(h, w) // 100))
    bg = luma[bgmask]
    if bg.size > 100:
        trend = ndimage.uniform_filter(np.where(bgmask, luma, np.median(bg)), size=max(15, min(h, w) // 12))
        resid = (luma - trend)[bgmask]
        bg_noise = float(np.std(resid))
        bg_clutter = float(np.mean(np.abs(resid) > 0.1))
    else:
        bg_noise, bg_clutter = 0.0, 0.0
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    return {
        "object_luma": float(obj.mean()),
        "clip_high": float(np.mean(obj > 0.98)),
        "clip_low": float(np.mean(obj < 0.02)),
        "dynamic_range": float(np.quantile(obj, 0.98) - np.quantile(obj, 0.02)),
        "sharpness": sharp,
        "bg_noise": bg_noise,
        "bg_clutter": bg_clutter,
        "fill": float(bw * bh / (w * h)),
        # share of the frame border covered by the object: a chain leaving the frame touches it at a few
        # points, a cropped piece along a whole edge
        "edge_touch": float(np.concatenate([m[0], m[-1], m[:, 0], m[:, -1]]).mean()),
        "center_offset": float(math.hypot((xs.min() + xs.max()) / 2 / w - 0.5, (ys.min() + ys.max()) / 2 / h - 0.5)),
        "highlight": float(np.mean(obj > 0.9)),  # polished-metal and gem highlights
        "saturation": float(np.mean((rgb[m].max(1) - rgb[m].min(1)) / (rgb[m].max(1) + 1e-6))),  # metal colour
    }


@dataclass
class RenderQuality:
    verdict: str  # "catalogue" or "reject"
    failures: list
    metrics: dict


def judge_render_quality(img, ranges: dict = RENDER_RANGES) -> RenderQuality:
    m = render_quality_metrics(img)
    if m.get("empty"):
        return RenderQuality("reject", ["no object found"], m)
    fails = [f"{k}={m[k]:.3f} outside [{lo}, {hi}]" for k, (lo, hi) in ranges.items() if not lo <= m[k] <= hi]
    return RenderQuality("catalogue" if not fails else "reject", fails, {k: round(v, 4) for k, v in m.items()})
