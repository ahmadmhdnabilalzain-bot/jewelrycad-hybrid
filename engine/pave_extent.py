"""Where the photo shows pavé: its sparkle mapped onto the mesh through the photo-matched pose (#136, CB01).

A covering pavé field (escalate.covers_piece: a pavé panther, a Serpenti) has a stone count but no field size, so
escalate.rebuild_pave paves outward from the figure until the count is placed. Distance cannot order a head: from
CB01's figure centre the cheeks are 7.4–7.9 mm and the neck 6.1–7.8 mm, so the 140 stones reached the neck first
and the cheeks and lower face stayed Tripo texture, though the photo paves the whole face. The photo says where:

1. `photo_pave_mask`: pavé pixels. Set melee is a dense field of near-white sparkles (low saturation, bright)
   with sharp dark facets between them; polished gold is saturated and smooth. A pixel is pavé where, over a window
   of ≈ 1.2 % of the image, both the share of white sparkles and the fine-scale contrast are high.
2. `paved_points`: dense surface samples that the pose shows (facing the camera, front-most along their ray) and
   that land inside the mask, plus their mirror images across the head's plane (inlays' `Plan.head_plane`, when
   the head is bilateral) that fall back on the surface: the far cheek the photo hides.

escalate.rebuild_pave paves the tiles' faces near these points first (`prefer`), then the rest by distance.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

WINDOW = 0.012          # of the image's long side: a few melee stones across (CB01: 21 px at 1730 px)
FINE = 0.004            # the fine-scale contrast's local mean (a sparkle against its facets)
WHITE_S, WHITE_V = 0.25, 0.6    # a sparkle: low saturation, bright (yellow gold: S ≥ 0.3 under studio light)
WHITE_SHARE = 0.08      # share of sparkle pixels in the window
CONTRAST = 0.04         # mean |V − local mean| in the window (CB01: polished gold p50 0.009, pavé head ≥ 0.06)
MIN_SHARE = 0.005       # a pavé component smaller than this share of the object is a glint on polished metal
MIRROR_MM = 0.3         # a mirrored sample this close to the surface is on it (the far cheek)
SAMPLES = 300_000


def _hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mx, mn = rgb.max(-1), rgb.min(-1)
    return (mx - mn) / np.maximum(mx, 1e-9), mx


def photo_pave_mask(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Pavé pixels (H x W bool) inside the object mask. rgb is float in [0, 1]."""
    s, v = _hsv(np.asarray(rgb, float))
    n = max(mask.shape)
    w = max(3, round(WINDOW * n))
    white = mask & (s < WHITE_S) & (v > WHITE_V)
    contrast = ndimage.uniform_filter(np.abs(v - ndimage.uniform_filter(v, max(3, round(FINE * n)))), w)
    pm = mask & (ndimage.uniform_filter(white.astype(float), w) > WHITE_SHARE) & (contrast > CONTRAST)
    pm = ndimage.binary_opening(pm, iterations=max(1, round(0.0015 * n)))
    pm = ndimage.binary_fill_holes(ndimage.binary_closing(pm, iterations=max(1, round(0.004 * n)))) & mask
    lab, k = ndimage.label(pm)
    if not k:
        return pm
    size = ndimage.sum(pm, lab, range(1, k + 1))
    return np.isin(lab, 1 + np.flatnonzero(size >= MIN_SHARE * mask.sum()))


def paved_points(mesh, pose, region: np.ndarray, plane=None, n: int = SAMPLES, seed: int = 7) -> np.ndarray:
    """Surface points (k x 3) the photo shows paved, through `pose` (photo_map.PhotoPose), and their mirror images
    across `plane` (c, n) that land on the surface."""
    import judge as J
    pts, nrm = J.sample_surface(mesh, n, seed)
    uv, _ = pose.project(pts)
    h, w = region.shape
    col, row = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
    inside = (col >= 0) & (col < w) & (row >= 0) & (row < h)
    hit = np.zeros(len(pts), bool)
    hit[inside] = region[row[inside], col[inside]]
    hit &= nrm @ pose.view_dir > 0.05
    if hit.any():
        idx = np.flatnonzero(hit)
        hit[idx] = pose.visible(pts[idx], ref=pts)
    out = pts[hit]
    if plane is not None and len(out):
        c, nn = (np.asarray(a, float) for a in plane)
        nn = nn / np.linalg.norm(nn)
        mir = out - 2 * np.outer((out - c) @ nn, nn)
        d, _ = cKDTree(pts).query(mir, workers=-1)
        out = np.vstack([out, mir[d <= MIRROR_MM]])
    return out


def near(mesh, points: np.ndarray, tol: float) -> np.ndarray:
    """Face mask: the faces whose centre lies within `tol` mm of a point."""
    if points is None or not len(points):
        return np.zeros(len(mesh.faces), bool)
    d, _ = cKDTree(np.asarray(points, float)).query(mesh.triangles_center, distance_upper_bound=tol, workers=-1)
    return np.isfinite(d)
