"""A ribbed petal rosette round a folded star, by its size and petal count.

    metal = rosette(14, 8)        # mm across, petals; a bead in the middle, the plate side at z = 0

The form is `cad.rosette.ribbed_rosette`, which also has a stone seat in the middle (centre='seat'). Flat star
and quatrefoil outlines are `bench.straps.star`.
"""
from __future__ import annotations

import manifold3d as m3d
import repair
import trimesh
from cad import rosette as cad_rosette

from .. import wires

ACROSS = (9.0, 25.0)      # mm; smaller, the petals part from the star
PETALS = (6, 16)          # fewer part from the star, more crowd the ribs
FULL = 16.7               # mm across at scale 1


def rosette(across: float, petals: int = 10) -> trimesh.Trimesh:
    """One body, `across` mm over the petal tips."""
    if not ACROSS[0] <= across <= ACROSS[1]:
        raise ValueError(f'a rosette {across:g} mm across: {ACROSS[0]:g} to {ACROSS[1]:g} mm are built')
    if not PETALS[0] <= petals <= PETALS[1]:
        raise ValueError(f'{petals} petals: {PETALS[0]} to {PETALS[1]} petals are built')
    man, _ = cad_rosette.ribbed_rosette(petals, scale=across / FULL, star_points=petals)   # a star tip under each petal
    solid = [part for part in man.decompose() if abs(part.volume()) > 1e-4]      # not the union's crumbs
    return wires.one_body(repair.from_manifold(m3d.Manifold.compose(solid)))
