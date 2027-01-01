"""A petal rosette by its size and petal count: cupped petals with a crease and a turned lip round a beaded dome.

    metal = rosette(14, 8)        # mm across, petals; the back at z = 0

The petal form is `bench.wrapped_leaf`. The caged, ribbed rosette of a dome ring is `cad.rosette.ribbed_rosette`;
flat star and quatrefoil outlines are `bench.straps.star`.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import repair
import trimesh

from .. import wires, wrapped_leaf
from . import border

ACROSS = (9.0, 25.0)      # mm
PETALS = (6, 16)
ROOT = .2                 # where a petal starts, as a share of the radius (under the centre)
SINK = .7                 # mm of petal under its face at the root
RIM = .5                  # mm of petal under its face at the tip
POINT = .75               # how much the outer end is narrowed, to close in a point
CURL = .08                # the tip turns up, as a share of the radius
CUP = .12                 # a petal's sides stand up, as a share of the radius
GRAIN = (.5, 1.0)         # mm, the beads round the centre
EDGE = .25                # mm, the radius of a tip's rounded edge
FLAT = .7                 # mm of half width under which a petal has no grooves: its three ridges would be blades
DEPTH = .8                # mm a ridge may stand over its groove, for each mm of half width past FLAT
TAPER = .9                # mm short of the tip where the petal starts to run into it


def _rounded_tip(petal: m3d.Manifold, radius: float) -> m3d.Manifold:
    """The petal's point drawn into a round end 2 x EDGE wide, from TAPER short of it, in place of its flat cap."""
    cut = petal.trim_by_plane((-1, 0, 0), -(radius - TAPER))
    face = np.asarray(cut.to_mesh().vert_properties)[:, :3]
    face = face[face[:, 0] > radius - TAPER - 1e-3]
    z = np.asarray(petal.trim_by_plane((1, 0, 0), radius - EDGE).to_mesh().vert_properties)[:, 2]
    low, high = z.min() + EDGE, max(z.min() + EDGE, z.max() - EDGE)
    ball = m3d.Manifold.sphere(EDGE, 24)
    end = [np.asarray(ball.translate((radius - EDGE, 0, h)).to_mesh().vert_properties)[:, :3] for h in (low, high)]
    kept = petal.trim_by_plane((-1, 0, 0), -(radius - TAPER + .02))   # overlaps the nose: touching does not fuse
    return kept + m3d.Manifold.hull_points(np.vstack([face, *end]))


def rosette(across: float, petals: int = 10) -> trimesh.Trimesh:
    """One body, `across` mm over the petal tips."""
    if not ACROSS[0] <= across <= ACROSS[1]:
        raise ValueError(f'a rosette {across:g} mm across: {ACROSS[0]:g} to {ACROSS[1]:g} mm are built')
    if not PETALS[0] <= petals <= PETALS[1]:
        raise ValueError(f'{petals} petals: {PETALS[0]} to {PETALS[1]} petals are built')
    radius = across / 2
    half = min(1.25 * np.pi * .65 * radius / petals, .34 * radius)      # neighbours overlap a little at the widest
    shape = wrapped_leaf.Leaf(half=half, height=.14 * radius, groove=.2, sink=SINK)

    def place(t: float, side: float, lift: float) -> np.ndarray:
        r = radius * (ROOT + (1 - ROOT) * t)
        cup = CUP * radius * (side / half) ** 2 * np.sin(np.pi * min(.1 + .8 * t, 1))
        relief = lift * (1 - .75 * t ** 4) if lift > 0 else lift     # the midrib dies out: a tall one at the narrow tip
        if lift > 0:                                     # the face: no ridge taller than the narrowed petal can carry
            floor = (wrapped_leaf.FOOT_MM + float(wrapped_leaf._height(np.array(t), shape)) * shape.groove) * (1 - .75 * t ** 4)
            wide = float(wrapped_leaf._width(np.array(t), half)) * (1 - POINT * t ** 3)
            relief = min(relief, floor + DEPTH * max(wide - FLAT, 0))
        if lift < 0:                                     # the underside: thinner towards the tip
            relief = lift * (1 - (1 - RIM / SINK) * t ** 2)
        return np.array([r, side * (1 - POINT * t ** 3),           # is a thin fin; the whole petal rises to its tip
                         cup + CURL * radius * t ** 2 + relief])

    one = _rounded_tip(wrapped_leaf.leaf(place, shape), radius)
    parts = [one.rotate((0, 0, 360 * k / petals)) for k in range(petals)]
    hub, high = .3 * radius, .2 * radius                                # the centre: a flat dome on the petal roots
    dome = m3d.Manifold.sphere(1, 96).scale((hub, hub, high + SINK))
    parts.append(dome.translate((0, 0, 0)).trim_by_plane((0, 0, 1), -SINK))
    flower = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    solid = [part for part in flower.decompose() if abs(part.volume()) > 1e-4]      # not the union's crumbs
    metal = wires.one_body(repair.from_manifold(m3d.Manifold.compose(solid)))
    grain = float(np.clip(.075 * across, *GRAIN))
    a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    crown = hub * .62
    z = (high + SINK) * np.sqrt(1 - (crown / hub) ** 2)
    line = np.stack([crown * np.cos(a), crown * np.sin(a), np.full(len(a), z)], 1)
    metal = border.milgrain(metal, line, grain, closed=True, normal=(0, 0, 1))
    metal.apply_translation((0, 0, -metal.bounds[0][2]))
    return metal
