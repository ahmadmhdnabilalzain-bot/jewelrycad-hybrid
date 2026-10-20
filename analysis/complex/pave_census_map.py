"""Radial max-height map of a ring in its own frame (analysis/complex/ringframe.py)."""
import numpy as np
import trimesh


def height_map(mesh, frame, s0, s1, w0, w1, px=0.025, n=6_000_000, seed=0):
    S, W = np.arange(s0, s1, px), np.arange(w0, w1, px)
    H = np.full((len(W), len(S)), -np.inf)
    s, w, h = frame.swh(mesh.triangles_center)
    near = (s > s0 - 1) & (s < s1 + 1) & (w > w0 - 1) & (w < w1 + 1)
    sub = mesh.submesh([np.where(near)[0]], append=True)
    left = n
    while left > 0:
        k = min(left, 2_000_000)
        pts, _ = trimesh.sample.sample_surface(sub, k, seed=seed + left)
        left -= k
        ss, ww, hh = frame.swh(pts)
        xi, yi = np.round((ss - s0) / px).astype(int), np.round((ww - w0) / px).astype(int)
        ok = (xi >= 0) & (xi < len(S)) & (yi >= 0) & (yi < len(W))
        np.maximum.at(H, (yi[ok], xi[ok]), hh[ok])
    H[~np.isfinite(H)] = np.nan
    return S, W, H
