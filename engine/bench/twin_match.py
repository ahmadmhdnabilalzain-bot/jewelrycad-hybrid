"""Move the second pick of a twin pair onto the very place of the first, by matching the patch round it.

Two clicks by eye miss "the same place" by millimetres on the metal, and `bench.twin_depth` reads that as depth. Here the
patch round the first pick is sought round the second, under an affine warp (mirrored for mirror twins, any turn for
repeats). Edges are matched, not brightness: shine moves between twins. A match that scores under MIN_SCORE, or that
needs the pick to move more than `search` px, is dropped and the pick left as it was. A surface that turns strongly
between the two looks (beads, curved leaves) is not one affine warp: such pairs score low and are dropped.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import least_squares

RADIUS_PX = 24
SEARCH_PX = 14
MIN_SCORE = 0.7          # correlation of the two patches' edges
FLAT_GREY = 3.0          # a patch whose grey levels spread less than this shows nothing


@dataclass(frozen=True)
class Matched:
    marks: np.ndarray    # (n, copies, 2) px, the moved picks
    score: np.ndarray    # (n,) the worst copy's edge correlation
    kept: np.ndarray     # (n,) bool: False = leave this pair out


def _unit(v: np.ndarray) -> np.ndarray:
    v = v - v.mean()
    n = np.linalg.norm(v)
    return v / n if n > 1e-6 else v * 0


def _find(grey: np.ndarray, edges: np.ndarray, a: np.ndarray, b: np.ndarray, starts, radius: int, search: int):
    g = np.arange(-radius, radius + 1, 2.0)
    u = np.stack(np.meshgrid(g, g), -1).reshape(-1, 2)
    u = u[(u ** 2).sum(1) <= radius ** 2]
    weight = np.exp(-(u ** 2).sum(1) / (2 * (radius / 1.6) ** 2))

    def patch(at, warp):
        p = at + u @ warp.T
        return _unit(ndi.map_coordinates(edges, [p[:, 1], p[:, 0]], order=1) * weight)

    want = patch(a, np.eye(2))
    if not want.any() or np.std(ndi.map_coordinates(grey, [a[1] + u[:, 1], a[0] + u[:, 0]], order=1)) < FLAT_GREY:
        return b, 0.0                                                   # nothing to see round the first pick
    step = np.arange(-search, search + 1, 2.0)
    coarse = sorted(((float(want @ patch(b + (dx, dy), w)), dx, dy, i) for i, w in enumerate(starts) for dx in step for dy in step),
                    reverse=True)[:6]
    best = (0.0, b)
    for _, dx, dy, i in coarse:
        def miss(q):
            return patch(q[:2], q[2:].reshape(2, 2)) - want

        fit = least_squares(miss, np.concatenate([b + (dx, dy), starts[i].ravel()]), x_scale=[1, 1, .1, .1, .1, .1],
                            diff_step=1e-3, max_nfev=60)
        score = 1 - 2 * fit.cost                                        # |p - w|^2 = 2 - 2 p.w for unit patches
        if score > best[0] and np.linalg.norm(fit.x[:2] - b) <= search:
            best = (score, fit.x[:2])
    return best[1], best[0]


def refine(image, marks, *, mirror: bool = False, turns: int | None = None, radius: int = RADIUS_PX,
           search: int = SEARCH_PX, min_score: float = MIN_SCORE) -> Matched:
    """image: the photo (grey or RGB array, or PIL). marks: (places, copies, 2) px as `twin_depth.solve` takes them."""
    if mirror == (turns is not None):
        raise ValueError('say which symmetry: mirror=True, or turns=the number of repeats round the axis')
    grey = np.asarray(image, float)
    grey = grey[..., :3].mean(2) if grey.ndim == 3 else grey
    edges = np.hypot(ndi.gaussian_filter(grey, 1.2, order=(0, 1)), ndi.gaussian_filter(grey, 1.2, order=(1, 0)))
    edges = np.sqrt(edges)                                              # one glint must not outweigh every outline
    turned = [np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]) for t in np.radians(np.arange(-60, 61, 15))]
    if mirror:
        starts = [r @ np.diag([-s, 1.0]) for r in turned for s in (1.0, .7)]
    else:
        starts = [np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]) for t in np.radians(np.arange(0, 360, 15))]
    out = np.asarray(marks, float).copy()
    score = np.ones(len(out))
    for i, pair in enumerate(out):
        for j in range(1, pair.shape[0]):
            if not np.isfinite(pair[[0, j]]).all():
                continue
            found, s = _find(grey, edges, pair[0], pair[j], starts, radius, search)
            score[i] = min(score[i], s)
            if s >= min_score:
                out[i, j] = found
    kept = score >= min_score
    out[~kept] = np.asarray(marks, float)[~kept]
    return Matched(out, score, kept)
