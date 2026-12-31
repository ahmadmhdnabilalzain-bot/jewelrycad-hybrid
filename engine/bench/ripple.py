"""Ripple on a face the builder declares plain and polished: how far its radius leaves a fair curve.

The hoop is cut across the finger hole (bore along Y, head +Z, the delivered frame) and, over the declared arc each side
of the bottom, the outside and the bore are each compared with a low-order fit of themselves: a taper or a flare is
low-order, a ripple is not. Only a single closed or open band is measured; hammered, fluted or relief faces are not
declared plain.
"""
from __future__ import annotations

import itertools

import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator

LIMIT_MM = 0.03          # peak to trough: honest plain bands measure under 0.02 with their mesh error
FIT_DEGREE = 8           # over the whole declared arc: follows a taper, not a wave of a few mm
PLANES_MM = (-0.4, 0.0, 0.4)


def measure(metal: trimesh.Trimesh, arc_deg: float, bore: bool = True) -> float | None:
    """The worst peak-to-trough ripple, mm, over `arc_deg` each side of the bottom; None where no band is found there."""
    grid = np.radians(np.arange(-arc_deg, arc_deg + 0.25, 0.5))
    if arc_deg >= 180:
        grid = grid[:-1]
    worst = None
    for y in PLANES_MM:
        section = metal.section(plane_normal=(0, 1, 0), plane_origin=(0, y, 0))
        if section is None:
            return None
        faces = _faces(section.discrete, grid)
        if faces is None:
            return None
        for theta, r in faces if bore else faces[1:]:      # an opened back: the outside alone
            values = np.interp(grid, theta, r, period=2 * np.pi)
            x = grid / np.radians(arc_deg)
            left = values - np.polynomial.legendre.legval(x, np.polynomial.legendre.legfit(x, values, FIT_DEGREE))
            spread = float(np.percentile(left, 99.5) - np.percentile(left, 0.5))
            worst = spread if worst is None else max(worst, spread)
    return worst


def off_section(metal: trimesh.Trimesh, arc_deg: float, section, bore_mm: float | None = None) -> float | None:
    """Peak-to-trough, mm, of (thickness at mid-width - the declared one) over `arc_deg` each side of the bottom: what
    `measure`'s fit follows as form. `section`: (degrees from the bottom, thickness) samples, the band as meant; between
    them a monotone cubic, as cad.shanks sweeps it. None where no band is found. `bore_mm`: the thickness is read from
    this finger hole instead of the inner face (an opened back)."""
    grid = np.radians(np.arange(-arc_deg, arc_deg + 0.25, 0.5))
    if arc_deg >= 180:
        grid = grid[:-1]
    cut = metal.section(plane_normal=(0, 1, 0), plane_origin=(0, 0, 0))
    faces = None if cut is None else _faces(cut.discrete, grid)
    if faces is None:
        return None
    (ti, ri), (to, ro) = faces
    inner = bore_mm / 2 if bore_mm else np.interp(grid, ti, ri, period=2 * np.pi)
    have = np.interp(grid, to, ro, period=2 * np.pi) - inner
    deg, want = np.asarray(sorted(section), float).T
    off = have - PchipInterpolator(deg, want, extrapolate=True)(np.abs(np.degrees(grid)))
    return float(np.percentile(off, 99.5) - np.percentile(off, 0.5))


def _faces(loops: list, grid: np.ndarray) -> list | None:
    """(angle, radius) of the bore and of the outside: of the stretches of the loops that run the whole declared arc,
    the innermost and the outermost. A closed band gives two loops; a band open at the head gives one C-shaped loop,
    whose bore and outside are two stretches of it. None with fewer than two."""
    whole = []
    for loop in loops:
        dense = np.vstack([np.linspace(a, b, int(np.linalg.norm(b - a) / 0.05) + 2) for a, b in itertools.pairwise(loop)])
        angle = np.arctan2(dense[:, 0], -dense[:, 2])                  # 0 at the bottom of the hoop
        radius = np.hypot(dense[:, 0], dense[:, 2])
        near = np.abs(angle) <= grid[-1] + np.radians(2.0)
        if near.all():
            runs = [np.arange(len(dense))]
        else:
            start = int(np.argmin(near))                               # a point outside: no run wraps over the start
            turned = np.r_[start:len(dense), 0:start]
            edges = np.flatnonzero(np.diff(np.r_[False, near[turned], False].astype(int)))
            runs = [turned[a:b] for a, b in zip(edges[::2], edges[1::2])]
        for run in runs:
            order = run[np.argsort(angle[run])]
            theta, r = angle[order], radius[order]
            if len(theta) and theta[0] <= grid[0] + 0.02 and theta[-1] >= grid[-1] - 0.02 and np.diff(theta).max() < 0.1:
                whole.append((theta, r))
    if len(whole) < 2:
        return None
    whole.sort(key=lambda face: face[1].mean())
    return [whole[0], whole[-1]]
