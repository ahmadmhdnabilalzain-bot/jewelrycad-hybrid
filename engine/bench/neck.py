"""The thinnest way for metal from one part of a casting into another.

    mm = neck.width(metal, (2.6, 0.4, -1.7), (2.6, 1.2, -3.0))         # two points inside the metal, one in each part
    neck.check(metal, {'rail into foot': (a, b)}, least=0.45)            # raises, and names every way that is thinner

The width is that of the widest ball that rolls from the one point to the other inside the metal. The spec sheet's wall
figure is an estimate by rays from a face to the face opposite: two bars that meet along a narrow strip have none there, so
it does not see that place. A longer way round through thicker metal counts as a
way: keep `reach` small, so that only the joint itself lies in the box."""
from __future__ import annotations

import numpy as np
import trimesh
from scipy import ndimage

import rays

STEP_MM = 0.02         # the grid; the width comes out up to two steps too small, never larger
WALLS = 64             # walls one line may pass through


def _inside(metal: trimesh.Trimesh, axes) -> np.ndarray:
    """Which grid points lie in the metal: along Z, what has been entered more often than left."""
    x, y = (a.ravel() for a in np.meshgrid(axes[0], axes[1], indexing='ij'))
    start = np.column_stack([x + 1.3e-4, y + 0.7e-4, np.full(len(x), metal.bounds[0, 2] - 1.0)])       # off the vertices
    up, depth = np.tile((0.0, 0.0, 1.0), (len(x), 1)), np.zeros((len(x), len(axes[2])), int)
    left = np.arange(len(x))
    for _ in range(WALLS):
        far, normal = rays.first_hit(metal, start[left], up[left])
        met = np.isfinite(far)
        left, far, normal = left[met], far[met], normal[met]
        if not len(left):
            return (depth > 0).reshape([len(a) for a in axes])
        z = start[left, 2] + far
        depth[left] += np.where(axes[2] > z[:, None], np.where(normal[:, 2] < 0, 1, -1)[:, None], 0)
        start[left, 2] = z + 1e-4
    raise ValueError(f'a line passes more than {WALLS} walls: the metal is no clean solid here')


def width(metal: trimesh.Trimesh, a, b, reach: float = 0.6) -> float:
    """mm of the thinnest place on the best way from a to b, both inside the metal; the box round them is `reach` wider.
    An end near the surface caps the answer at twice its own depth: put both ends in the thick of their parts."""
    ends = np.array([a, b], float)
    axes = [np.arange(lo - reach, hi + reach + STEP_MM, STEP_MM) for lo, hi in zip(ends.min(0), ends.max(0))]
    deep = ndimage.distance_transform_edt(np.pad(_inside(metal, axes), 1, mode='edge'))[1:-1, 1:-1, 1:-1] * STEP_MM - STEP_MM / 2
    one, other = (tuple(int(np.abs(axis - v).argmin()) for axis, v in zip(axes, end)) for end in ends)
    if min(deep[one], deep[other]) <= 0:
        raise ValueError(f'neck.width: {a} or {b} lies outside the metal')
    low, high = 0.0, 2 * float(min(deep[one], deep[other]))
    while high - low > STEP_MM / 8:
        middle = (low + high) / 2
        part, _ = ndimage.label(deep >= middle / 2)
        low, high = (middle, high) if part[one] and part[one] == part[other] else (low, middle)
    return low


def check(metal: trimesh.Trimesh, ways: dict, least: float, reach: float = 0.6) -> dict[str, float]:
    """{name: mm} of every way (its two points); raises where one is thinner than `least`."""
    found = {name: width(metal, *ends, reach=reach) for name, ends in ways.items()}
    if thin := [f'{name} {mm:.2f}' for name, mm in found.items() if mm < least]:
        raise ValueError(f'metal thinner than {least:g} mm between two parts: ' + ', '.join(thin))
    return found
