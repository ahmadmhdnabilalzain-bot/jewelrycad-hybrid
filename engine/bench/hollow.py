"""A ring's thick body as a shell of even section, drained from inside the finger hole.

A generated body-as-shank ring is solid: the middle freezes last and shrinks, and `lighten.open_back` only reaches
what it sees from the finger. This takes out everything deeper than `wall` under any surface (carved cells included,
so their floors keep the full wall), then drills from the finger hole into every cavity so that none is sealed and
the investment washes out. What the customer sees does not move.

    clay, rep = hollow.shell(clay, wall=1.1, bore_mm=16.9, keep=solid_near_seats)     # after carving, before finish

`rep`: cavities (mm3 each), vents (point in the cavity each one reaches), and pockets left solid because no vent from
the finger hole reaches them. Debugging: a cavity that breaks a visible face means `keep` misses a later CAD cut.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Callable

import numpy as np
from scipy import ndimage

import final_check
from bench.clay import Clay

AXIS = 1                     # clay space: the finger runs along +Y
ROUND = 0.35                 # mm: a cavity has no feature finer than this


def _ball(radius_cells: int) -> np.ndarray:
    r = radius_cells
    g = np.mgrid[-r:r + 1, -r:r + 1, -r:r + 1]
    return (g ** 2).sum(0) <= r * r


def shell(clay: Clay, wall: float, bore_mm: float, vent: float = final_check.DRAIN_HOLE_MM, spacing: float = 7.0,
          least_mm3: float = 3.0, keep: Callable[[np.ndarray], np.ndarray] | None = None) -> tuple[Clay, dict]:
    """wall: mm of metal under every surface. vent: drain hole diameter. spacing: mm between the vents of one
    cavity. keep(points (N, 3) mm) -> bool (N,): where the metal stays solid (seats cut later, claws)."""
    depth = _depth(clay)
    deep = depth > wall
    if keep is not None:
        at = np.nonzero(deep)
        solid = keep(clay.lo + np.stack(at, -1) * clay.step)
        deep[tuple(a[solid] for a in at)] = False
    deep = ndimage.binary_opening(deep, _ball(max(1, round(ROUND / clay.step))))
    lab, n = ndimage.label(deep)
    volume = np.bincount(lab.ravel(), minlength=n + 1)[1:] * clay.step ** 3
    cavity = np.zeros_like(deep)
    rep = {'wall_mm': wall, 'cavities_mm3': [], 'vents': [], 'left_solid_mm3': 0.0}
    holes = []
    across = [k for k in range(3) if k != AXIS]
    for k in np.argsort(-volume):
        if volume[k] < least_mm3:
            rep['left_solid_mm3'] += float(volume[k])
            continue
        p = clay.lo + np.argwhere(lab == k + 1) * clay.step
        r = np.hypot(p[:, across[0]], p[:, across[1]])
        order = np.argsort(r)
        chosen: list[np.ndarray] = []
        for i in order[::max(1, len(order) // 4000)]:
            if r[i] < bore_mm / 2 + wall + 2.5 and all(np.linalg.norm(p[i] - q) >= spacing for q in chosen):
                chosen.append(p[i])
        if not chosen:                                   # nothing of it lies near the finger: it stays solid
            rep['left_solid_mm3'] += float(volume[k])
            continue
        cavity |= lab == k + 1
        rep['cavities_mm3'].append(round(float(volume[k]), 1))
        holes += chosen
        rep['vents'] += [np.round(q, 2).tolist() for q in chosen]
    field = clay.field.copy()
    if cavity.any():
        # the cavity's skin follows the depth, not the mask's steps, which pinch and fold in the mesh
        near = ndimage.binary_dilation(cavity, iterations=2)
        skin = ndimage.gaussian_filter(np.clip(depth - wall, -2.0, 2.0), 1.0)
        field[near] = np.maximum(field[near], skin[near])
    for q in holes:
        field = np.maximum(field, _vent(clay, q, vent, bore_mm))
    return replace(clay, field=field.astype(np.float32)), rep


def _depth(clay: Clay) -> np.ndarray:
    """mm of metal from each voxel to the nearest air, good between voxels; 0 in the air. Measured here because a
    carved clay's field is no longer a true distance inside."""
    air = clay.field >= 0
    dist, idx = ndimage.distance_transform_edt(~air, return_indices=True)
    return np.where(air, 0, dist * clay.step - np.maximum(clay.field[tuple(idx)], 0)).astype(np.float32)


def _vent(clay: Clay, to: np.ndarray, diameter: float, bore_mm: float) -> np.ndarray:
    """Positive inside a radial drill from inside the finger hole to the point `to`."""
    foot = np.zeros(3)
    foot[AXIS] = to[AXIS]
    out = to - foot
    length = np.linalg.norm(out)
    d = out / length
    a, b = foot + d * (bore_mm / 2 - 0.6), to
    out_field = np.full(clay.field.shape, -2.0, np.float32)
    pad = diameter / 2 + 3 * clay.step
    lo = np.clip(np.floor((np.minimum(a, b) - pad - clay.lo) / clay.step).astype(int), 0, None)
    hi = np.minimum(np.ceil((np.maximum(a, b) + pad - clay.lo) / clay.step).astype(int) + 1, clay.field.shape)
    box = tuple(slice(i, j) for i, j in zip(lo, hi))
    p = clay.lo + np.stack(np.mgrid[box], -1) * clay.step
    t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    out_field[box] = np.maximum(diameter / 2 - np.linalg.norm(p - a - t[..., None] * (b - a), axis=-1), -2.0)
    return out_field
