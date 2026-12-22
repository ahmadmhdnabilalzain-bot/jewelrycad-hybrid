"""Pierced lace: a sheet cut through in honeycomb cells and pressed into a pillow. Exact CAD, not a distance field.

    edge = closed_curve(traced_points)                                     # mm, the metal's outer edge
    holes = openings(edge, pitch=1.35, web=0.28, rim=0.5, keep_out=[(x, y, radius)])
    pillow = Pillow(edge, rise=1.8, roll=3.0)                              # 0 at the edge, `rise` from `roll` mm inwards
    metal = bend(sheet(edge, holes, thickness=0.5), pillow)                # front face on z = pillow.height(x, y)

The sheet is bent by moving each point along Z only, so it stays watertight and never crosses itself. On a slope the
metal is thinner than the sheet by the cosine of the slope: `Pillow.slope_deg` gives the steepest one.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import manifold3d as m3d
import numpy as np
import shapely
from scipy import ndimage
from scipy.interpolate import splev, splprep
from shapely.geometry import Point, Polygon
from stone_policy import SEAT

HOLE_MIN = SEAT['cip_hole_min_mm']     # 0.4 mm: a smaller opening may fill in casting (CHECKLIST, CIP-034)
WEB_MIN = 0.25                         # mm, the casting floor of filigree
BEND_EDGE = 0.15                       # mm, longest edge of the mesh that is bent
SIMPLIFY = 0.0001                      # mm, how far the bent mesh may move when its slivers are merged
ARC = 24                               # segments to a quarter turn: a cell's corner stays inside the finish bar
GRID, SMOOTH = 0.05, 0.4               # mm: the pillow's distance grid, and how far it is smoothed


def closed_curve(points, step: float = 0.2) -> np.ndarray:
    """A smooth closed outline through `points`, one point every `step` mm (the last is not repeated)."""
    p = np.asarray(points, float)
    loop = np.vstack([p, p[:1]])
    tck, _ = splprep(loop.T, s=0, per=1)
    n = int(np.ceil(np.linalg.norm(np.diff(loop, axis=0), axis=1).sum() / step))
    return np.array(splev(np.linspace(0, 1, n, endpoint=False), tck)).T


def _seeds(bounds, pitch: float, jitter: float, seed: int) -> np.ndarray:
    """A hexagonal grid of cell middles over `bounds`, each moved by up to `jitter` x pitch."""
    x0, y0, x1, y1 = bounds
    row = pitch * np.sqrt(3) / 2
    out = [(x + (j % 2) * pitch / 2, y) for j, y in enumerate(np.arange(y0 - 2 * row, y1 + 2 * row, row))
           for x in np.arange(x0 - 2 * pitch, x1 + 2 * pitch, pitch)]
    return np.array(out) + np.random.default_rng(seed).uniform(-jitter, jitter, (len(out), 2)) * pitch


def openings(outline, pitch: float, web: float, rim: float, keep_out=(), jitter: float = 0.12,
             seed: int = 0, corner: float = 0.15) -> list[Polygon]:
    """The holes to cut: honeycomb cells `pitch` apart, `web` mm of metal between them, `rim` mm solid along the edge and
    solid discs (x, y, radius) where something sits. A cell too small to cast stays solid metal. jitter: 0 for a
    machine-true honeycomb, about 0.12 for a hand-pierced one; the same seed gives the same sheet. corner: mm, the radius
    a saw and burnisher leave in each corner of a cell."""
    if web < WEB_MIN:
        raise ValueError(f'a web of {web} mm, at least {WEB_MIN} mm')
    if pitch - web < HOLE_MIN:
        raise ValueError(f'a pitch of {pitch} mm with a web of {web} mm leaves openings under {HOLE_MIN} mm')
    edge = Polygon(outline)
    if not edge.is_valid:
        raise ValueError('the outline crosses itself')
    free = edge.buffer(-rim)
    if keep_out:
        free = free.difference(shapely.union_all([Point(x, y).buffer(r, 32) for x, y, r in keep_out]))
    points = shapely.MultiPoint(_seeds(edge.bounds, pitch, jitter, seed))
    cells = shapely.get_parts(shapely.voronoi_polygons(points))
    cut = shapely.intersection(shapely.buffer(cells[shapely.intersects(cells, free)], -web / 2), free)
    parts = shapely.get_parts(shapely.buffer(shapely.buffer(cut, -corner, quad_segs=ARC), corner, quad_segs=ARC))
    parts = parts[(shapely.get_type_id(parts) == 3) & ~shapely.is_empty(parts)]
    wide = 2 * shapely.length(shapely.maximum_inscribed_circle(parts, 0.01)) >= HOLE_MIN
    return list(parts[wide])


def sheet(outline, holes, thickness: float) -> m3d.Manifold:
    """The flat plate from z = -thickness to 0."""
    rings = [np.asarray(outline, float), *(np.asarray(h.exterior.coords)[:-1] for h in holes)]
    plan = m3d.CrossSection([r.tolist() for r in rings], m3d.FillRule.EvenOdd)
    return plan.extrude(thickness).translate((0, 0, -thickness))


@dataclass(frozen=True)
class Pillow:
    """A dish over an outline: height 0 on the edge, rising over `roll` mm to `rise` mm and level from there."""
    outline: np.ndarray
    rise: float
    roll: float

    @cached_property
    def _inside(self) -> tuple[np.ndarray, np.ndarray]:
        """(grid origin, mm inside the outline on a grid; negative outside). Smoothed: the plain distance to an outline
        has a crease along its middle line, which would show on the metal."""
        o = np.asarray(self.outline, float)
        origin, top = o.min(0) - 1.0, o.max(0) + 1.0
        x, y = (np.arange(a, b + GRID, GRID) for a, b in zip(origin, top))
        inside = shapely.contains_xy(Polygon(o), *np.meshgrid(x, y, indexing='ij'))
        d = (ndimage.distance_transform_edt(inside) - ndimage.distance_transform_edt(~inside)) * GRID
        d -= np.where(inside, 0.5, -0.5) * GRID          # the edge lies between an inside and an outside place
        return origin, ndimage.gaussian_filter(d, SMOOTH / GRID)

    def height(self, xy) -> np.ndarray:
        origin, grid = self._inside
        at = (np.asarray(xy, float) - origin) / GRID
        d = ndimage.map_coordinates(grid, at.reshape(-1, 2).T, order=3, mode='nearest').reshape(at.shape[:-1])
        return self.rise * np.sin(np.pi / 2 * np.clip(d / self.roll, 0.0, 1.0))

    def normal(self, x: float, y: float, e: float = 0.05) -> np.ndarray:
        """Unit normal of the front face, out of the metal."""
        h = self.height([(x + e, y), (x - e, y), (x, y + e), (x, y - e)])
        n = np.array([(h[1] - h[0]) / (2 * e), (h[3] - h[2]) / (2 * e), 1.0])
        return n / np.linalg.norm(n)

    @property
    def slope_deg(self) -> float:
        return float(np.degrees(np.arctan(np.pi / 2 * self.rise / self.roll)))


def bend(flat: m3d.Manifold, pillow: Pillow) -> m3d.Manifold:
    """The flat sheet pressed into the pillow."""
    def move(v):
        return np.column_stack([v[:, 0], v[:, 1], v[:, 2] + pillow.height(v[:, :2])])
    out = flat.refine_to_length(BEND_EDGE).warp_batch(move).simplify(SIMPLIFY)
    if out.is_empty():
        raise ValueError('bending left no metal')
    return out
