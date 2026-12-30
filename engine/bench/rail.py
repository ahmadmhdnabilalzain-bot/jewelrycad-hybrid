"""A shank drawn freely: any section at any angle round the finger, smooth between them, the finger hole exact.

    metal = rail.ring(18.1, {0: rail.section('knife', 6.0, 3.0), 90: rail.section('flat', 3.0, 1.8),
                             180: rail.section('d', 2.4, 1.6)})                   # agent/skills/free_shank.md

Angles in degrees: 0 the head (+Z), 90 towards +X, 180 the palm. Finger axis +Y. A section is its outline seen along
the band: points (y along the finger, h up from the finger hole), mm. h = 0 is the finger: nothing goes under it and
every section touches it. The outline's own y is where the rail runs: move a section along y and the band follows.
Between two sections every point of the outline moves monotonically (PCHIP), so nothing swells past the sections given.
"""
from __future__ import annotations

import numpy as np
import seats
import shapely
import trimesh
from cad.shanks import _profile_points
from scipy.interpolate import PchipInterpolator

BORE = (15.7, 22.2)        # mm, US 5 to US 13 (as bench.signet)
WIDE = (1.0, 15.0)         # mm along the finger
THICK = (1.0, 6.0)         # mm up from the finger hole (CONVENTIONS §2: a shank is at least 1.0)
STEP_DEG = 0.5             # round the finger
UNDER, OVER = 48, 192      # points of a section: its finger side, the rest
EDGE = 0.15                # mm broken off a named profile's corners


class RailError(ValueError):
    pass


def section(profile: str, width: float, thickness: float, shift: float = 0.0, edge: float = EDGE) -> np.ndarray:
    """A named profile (cad.shanks: flat, d, knife, comfort, flat_court) as an outline, its middle at y = shift."""
    points = np.asarray(_profile_points(width, thickness, profile, edge)[0], float)     # (up, along)
    return np.c_[points[:, 1] + shift, points[:, 0]]


def _run(points: np.ndarray, start: int, stop: int, n: int) -> np.ndarray:
    """n points evenly along a closed outline, from vertex start to (not including) vertex stop."""
    loop = np.roll(points, -start, axis=0)
    loop = np.vstack([loop, loop[:1]])[:(stop - start) % len(points) + 1]
    along = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
    at = np.linspace(0, along[-1], n, endpoint=False)
    return np.stack([np.interp(at, along, loop[:, k]) for k in range(2)], 1)


def _outline(given, deg: float) -> np.ndarray:
    """The section at `deg` as UNDER + OVER points that correspond from section to section: the finger side from its
    left corner to its right, then the rest back."""
    points = np.asarray(given, float)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 3 or not np.isfinite(points).all():
        raise RailError(f'the section at {deg:g}: at least 3 (y, h) points')
    if np.allclose(points[0], points[-1]):
        points = points[:-1]
    shape = shapely.Polygon(points)
    if not shape.is_valid or shape.area < 0.1:
        raise RailError(f'the section at {deg:g}: its outline crosses itself or has no area; give the points in order')
    if abs(points[:, 1].min()) > 1e-6:
        raise RailError(f'the section at {deg:g}: its lowest point is {points[:, 1].min():.2f} mm from the finger hole; '
                        'h = 0 is the finger, give it 0')
    width, thick = np.ptp(points[:, 0]), points[:, 1].max()
    if not WIDE[0] - 1e-6 <= width <= WIDE[1] + 1e-6:
        raise RailError(f'the section at {deg:g}: {width:.2f} mm wide; {WIDE[0]} to {WIDE[1]} can be cast and worn')
    if not THICK[0] - 1e-6 <= thick <= THICK[1] + 1e-6:
        raise RailError(f'the section at {deg:g}: {thick:.2f} mm thick; {THICK[0]} to {THICK[1]} can be cast and worn')
    if not shape.exterior.is_ccw:
        points = points[::-1]
    left = int(np.argmin(points[:, 0] + points[:, 1]))              # the two corners on the finger side
    right = int(np.argmin(-points[:, 0] + points[:, 1]))
    return np.vstack([_run(points, left, right, UNDER), _run(points, right, left, OVER)])


def ring(inner_d: float, sections: dict) -> trimesh.Trimesh:
    """sections: {degrees round the finger: outline (section() or your own (y, h) points)}. One closed body, mm."""
    if not BORE[0] <= inner_d <= BORE[1]:
        raise RailError(f'a finger hole of {inner_d} mm; proven for {BORE[0]} to {BORE[1]}')
    if not sections:
        raise RailError('give at least one section')
    given = sorted((deg % 360, deg) for deg in sections)
    degs = np.array([d for d, _ in given])
    if len(degs) > 1 and np.min(np.diff(np.r_[degs, degs[0] + 360])) < 1.0:
        raise RailError('two sections less than 1 degree apart (the same place twice)')
    rows = np.stack([_outline(sections[key], key) for _, key in given])
    theta = np.arange(0, 360, STEP_DEG)
    theta = np.union1d(theta, degs)                                         # a given section is cut exactly
    around = np.r_[degs - 360, degs, degs + 360]
    loop = PchipInterpolator(around, np.concatenate([rows, rows, rows]), axis=0)(theta)      # (angles, points, 2)
    y, h = loop[..., 0], loop[..., 1]

    # a rail that runs off along the finger makes the band thinner than its section, square to the rail
    middle = (y.max(1) + y.min(1)) / 2
    slope = np.gradient(np.r_[middle[-1:], middle, middle[:1]],
                        np.radians(np.r_[theta[-1] - 360, theta, theta[0] + 360]) * inner_d / 2)[1:-1]
    square = np.ptp(y, axis=1) / np.hypot(1, slope)
    if square.min() < WIDE[0] - 1e-6:
        k = int(square.argmin())
        before = degs[degs <= theta[k]].max() if (degs <= theta[k]).any() else degs[-1]
        after = degs[degs > theta[k]].min() if (degs > theta[k]).any() else degs[0]
        raise RailError(f'the rail slants so hard between {before:g} and {after:g} degrees that the band is only '
                        f'{square[k]:.2f} mm wide across; put the two sections further apart, or shift them less')

    radius = inner_d / 2 + h
    turn = np.radians(theta)[:, None]
    V = np.stack([radius * np.sin(turn), y, radius * np.cos(turn)], -1)
    m, n = V.shape[:2]
    i = np.arange(m * n).reshape(m, n)
    j = np.roll(i, -1, 0)
    k, l = np.roll(j, -1, 1), np.roll(i, -1, 1)
    F = np.concatenate([np.stack([i, j, k], -1).reshape(-1, 3), np.stack([i, k, l], -1).reshape(-1, 3)])
    mesh = trimesh.Trimesh(V.reshape(-1, 3), F, process=False)
    if mesh.volume < 0:
        mesh = trimesh.Trimesh(mesh.vertices, mesh.faces[:, ::-1], process=False)
    solid = seats.trimesh_to_manifold(mesh)
    if solid.volume() <= 0:
        raise RailError('the band does not close: look for a section whose outline doubles back')
    return seats.manifold_to_trimesh(solid)
