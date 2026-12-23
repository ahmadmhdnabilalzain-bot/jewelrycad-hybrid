"""A flat field of rimmed cells for enamel or inlay (champlevé), each cell traced on the photo.

    metal, fills = field(outline, cells, depth=0.5, fill='enamel_blue')      # (x, y) mm; the back at z = 0

fills are (material, mesh) as `export.deliver` takes them through `finish.fill_table`: they are laid in after casting,
never part of the STL. Cells taken from photo pixels on a curved form are `bench.photo_cells`.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import repair
import shapely
import trimesh

from .. import finish, wires

DEPTH = (0.3, 0.8)     # mm (techniques.yaml enamel.champleve: 0.5 to 0.7)
FLOOR = 0.6            # mm of metal under a cell (bench.photo_cells.LEAVE_MM)
RIM = 0.4              # mm, the least metal between a cell and the edge
WALL = 0.3             # mm, the least metal between two cells (cell_wall 0.45 by default)
NARROW = 0.6           # mm, the least width of a cell: under this the fill does not flow in
GAP = 0.01             # mm the fill stays off its cell, so that the two meshes never share skin


def _shape(points, name: str) -> shapely.Polygon:
    p = shapely.Polygon(np.asarray(points, float))
    if not p.is_valid or p.area <= 0:
        raise ValueError(f'{name} crosses itself or has no area')
    return p


def _prism(shape: shapely.Polygon, bottom: float, top: float) -> m3d.Manifold:
    ring = np.asarray(shapely.geometry.polygon.orient(shape).exterior.coords)[:-1]    # the other way round is empty
    return m3d.CrossSection([ring.tolist()]).extrude(top - bottom).translate((0, 0, bottom))


def field(outline, cells, *, depth: float = 0.5, fill: str = 'enamel_blue') -> tuple[trimesh.Trimesh, list]:
    """outline: the plate's edge; cells: one ring of (x, y) each; depth: of every cell; fill: a `finish.material`."""
    if not DEPTH[0] <= depth <= DEPTH[1]:
        raise ValueError(f'a depth of {depth:g} mm: {DEPTH[0]:g} to {DEPTH[1]:g} mm are built')
    if not len(cells):
        raise ValueError('no cell given')
    finish.material(fill)                                            # an unknown name raises here
    edge = _shape(outline, 'the outline')
    holes = [_shape(c, f'cell {i}') for i, c in enumerate(cells)]
    for i, hole in enumerate(holes):
        if hole.buffer(-NARROW / 2).is_empty:
            raise ValueError(f'cell {i} is too narrow: under {NARROW} mm')
        if not edge.buffer(-RIM + 1e-6).contains(hole):
            raise ValueError(f'cell {i} leaves a rim under {RIM} mm')
        for j in range(i):
            if hole.distance(holes[j]) < WALL:
                raise ValueError(f'the wall between cells {j} and {i} is under {WALL} mm')
    top = FLOOR + depth
    cut = m3d.Manifold.batch_boolean([_prism(h, FLOOR, top + 1) for h in holes], m3d.OpType.Add)
    metal = wires.one_body(repair.from_manifold(_prism(edge, 0, top) - cut))
    fills = [(fill, repair.from_manifold(_prism(h.buffer(-GAP), FLOOR + GAP, top))) for h in holes]
    return metal, fills
