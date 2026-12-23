"""A flat cast plate from a traced 2D outline, with openings and rounded edges, checked against the casting floors.

    mesh = flat_plate(outline, 1.2, holes=(opening,), round=.25)      # (x, y) mm, middle plane at z
    mesh = flat_plate(outline, 1.2, z=2.0)

The form is `bench.prism.Prism`: use that with `bench.forms` when the sheet is one stroke of a larger work (domed, cut,
blended into other metal). For a ring's split or swelling band use `bench.plates`; for a honeycomb `bench.pierced`.
"""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import Polygon

from . import forms
from .prism import Prism

FLOOR_MM = 0.5        # CHECKLIST Metal: scrollwork 0.5 x 0.6; filigree sheet may go to 0.25 (pass floor=)
OPENING_MM = 0.4      # CHECKLIST Metal: openings 0.4 mm or more, or closed
MIN_FLOOR_MM = 0.25


def _ring(points, name: str) -> Polygon:
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 3:
        raise ValueError(f'{name}: at least 3 (x, y) points, got shape {p.shape}')
    shape = Polygon(p)
    if not shape.is_valid or shape.area <= 0:
        raise ValueError(f'{name} crosses itself or has no area')
    return shape


def flat_plate(outline, thickness: float, holes=(), round: float = 0.2, z: float = 0.0, *, floor: float = FLOOR_MM,
               step: float = 0.05) -> trimesh.Trimesh:
    """One closed mesh. outline, holes: closed loops of (x, y), last point not repeated. round: radius of the face edges.
    Refuses a sheet or a web of metal under `floor`, an opening under 0.4 mm, a hole over the edge. A neck inside one
    outline is not measured: run `castability.analyse` on the piece."""
    if floor < MIN_FLOOR_MM:
        raise ValueError(f'floor {floor} mm is under the filigree floor {MIN_FLOOR_MM} mm')
    if thickness < floor:
        raise ValueError(f'a plate {thickness:.2f} mm thick is under the {floor:.2f} mm floor')
    if not 0 <= round <= thickness / 2:
        raise ValueError(f'edges of {round} mm radius need a radius of 0 to {thickness / 2:.2f} mm on this plate')
    edge = _ring(outline, 'outline')
    cut = [_ring(h, f'hole {i}') for i, h in enumerate(holes)]
    for i, h in enumerate(cut):
        if h.buffer(-OPENING_MM / 2).is_empty:
            raise ValueError(f'hole {i} is narrower than {OPENING_MM} mm: open it or leave it out')
        if not edge.contains(h):
            raise ValueError(f'hole {i} runs over the outline')
        others = [('the edge', edge.exterior), *((f'hole {j}', g) for j, g in enumerate(cut[:i]))]
        for name, other in others:
            web = h.distance(other)
            if web < floor:
                raise ValueError(f'{web:.2f} mm of metal between hole {i} and {name}, under {floor:.2f} mm')
    sheet = Prism(outline, z - thickness / 2, z + thickness / 2, holes=tuple(holes), round=round)
    return forms.solid([forms.Stroke(sheet)], step)
