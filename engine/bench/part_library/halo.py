"""A halo of small stones with a scalloped edge: one round lobe of metal about every stone.

    metal, stones = scalloped('oval', 8, 6, melee=1.3, karat=18)  # the centre's shape and size; the centre's own head is not here

The plate, the melee seats and the shared beads are `cad.heads.halo_head`.
"""
from __future__ import annotations

import manifold3d as m3d
import seats
import trimesh
from cad import heads

from .. import wires

CENTRE = (3.0, 14.0)      # mm
MELEE = (0.9, 2.0)        # mm
LIP = 0.55                # mm of lobe beyond a stone's girdle (the plain plate has 0.3)


def scalloped(shape: str, L: float, W: float, melee: float = 1.2, *, karat: int) -> tuple[trimesh.Trimesh, list]:
    """-> (metal with its seats cut, the melee placements)."""
    if not all(CENTRE[0] <= v <= CENTRE[1] for v in (L, W)):
        raise ValueError(f'a centre of {L:g} x {W:g} mm: {CENTRE[0]:g} to {CENTRE[1]:g} mm are built')
    if not MELEE[0] <= melee <= MELEE[1]:
        raise ValueError(f'a melee of {melee:g} mm: {MELEE[0]:g} to {MELEE[1]:g} mm are built')
    part = heads.halo_head(shape, L, W, melee_d=melee, karat=karat)
    low, high = part.meta['plate_z'], part.meta['seat_z'] - .01        # just under the plate's top: no shared face
    radius = part.stones[0].size_mm[0] / 2 + LIP
    lobe = m3d.Manifold.cylinder(high - low, radius, radius, 64)
    lobes = [lobe.translate((*stone.position[:2], low)) for stone in part.stones]
    metal = m3d.Manifold.batch_boolean([part.shape, *lobes], m3d.OpType.Add)
    metal = metal - m3d.Manifold.batch_boolean(part.cutters, m3d.OpType.Add)
    return wires.one_body(seats.manifold_to_trimesh(metal)), part.stones
