"""The largest round finger that passes straight through a built ring, whatever hangs into its opening.

    o = ring_opening.measure([shank, bezel, pins])      # as worn: a swivel bezel in the pose it rests in
    o.diameter_mm, o.us, o.centre
    ring_opening.check(o, ordered_mm)                   # None, or what is wrong, against the trade's tolerance

The ring is looked at along the finger (`axis`), all parts together, over the full width: the circle must be clear of
every one of them. `final_check` measures a round hole with a band all round it and is right for those; this is for an
opening closed by something else (swivel bezel, box head, stirrup). What the size means there, with its sources:
agent/skills/shanks.md, "Ring size when something hangs into the opening".
"""
from __future__ import annotations

from typing import NamedTuple

import manifold3d as m3d
import numpy as np
import seats
import shapely
from shank import US_ID0, US_STEP
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

TOLERANCE_MM = US_STEP / 8     # ring_sizes.csv RS045 (Stuller): an eighth of a size up or down
PRECISION_MM = 0.002


class Opening(NamedTuple):
    diameter_mm: float
    us: float                  # as a US size, not rounded
    centre: tuple              # a point of the circle's axis, in the piece's own coordinates


def measure(parts, axis=(0.0, 1.0, 0.0)) -> Opening:
    """`parts`: one mesh or manifold, or all those worn together. Raises ValueError when metal does not hold a circle."""
    parts = parts if isinstance(parts, (list, tuple)) else [parts]
    solids = [p if isinstance(p, m3d.Manifold) else seats.trimesh_to_manifold(p) for p in parts]
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    e1 = np.cross(a, np.eye(3)[int(np.argmin(np.abs(a)))])
    e1 /= np.linalg.norm(e1)
    turn = np.vstack([e1, np.cross(a, e1), a])                  # the finger along z
    seen = []
    for s in solids:
        # loops as manifold gives them: outlines turn one way, holes the other
        loops = [np.asarray(q) for q in s.transform(np.hstack([turn, np.zeros((3, 1))])).project().to_polygons()]
        rings = [(_area(q), Polygon(q).buffer(0)) for q in loops if len(q) >= 3]
        solid = unary_union([p for area, p in rings if area > 0])
        seen.append(solid.difference(unary_union([p for area, p in rings if area < 0])))
    metal = unary_union(seen)
    hull = MultiPoint(shapely.get_coordinates(metal)).convex_hull
    best = None
    for hole in shapely.get_parts(hull.difference(metal)):
        if hole.area < 1.0:
            continue
        line = shapely.maximum_inscribed_circle(hole, tolerance=PRECISION_MM)
        if best is None or line.length > best.length:
            best = line
    if best is None:
        raise ValueError('ring_opening: no opening along this axis')
    c = shapely.get_point(best, 0)
    r = c.distance(metal)
    side = hull.exterior.difference(metal.buffer(0.01))          # where the outline is bridged, not metal
    if not side.is_empty and c.distance(side) <= best.length + 2 * PRECISION_MM:
        raise ValueError(f'ring_opening: the opening is not closed: a circle of {2 * best.length:.2f} mm leaves at the side')
    return Opening(2 * r, (2 * r - US_ID0) / US_STEP, tuple(float(v) for v in turn.T @ [c.x, c.y, 0.0]))


def check(opening: Opening, ordered_mm: float) -> str | None:
    off = opening.diameter_mm - ordered_mm
    if abs(off) <= TOLERANCE_MM:
        return None
    return (f'the opening passes {opening.diameter_mm:.2f} mm (US {opening.us:.2f}), ordered {ordered_mm:.2f}: '
            f'{abs(off):.2f} mm too {"large" if off > 0 else "small"}, {TOLERANCE_MM:.2f} allowed')


def _area(q: np.ndarray) -> float:
    return 0.5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)))
