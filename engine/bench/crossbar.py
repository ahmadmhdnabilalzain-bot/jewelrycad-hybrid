"""A bar cast across a hollow's mouth for a cord to go round, measured on the metal: what an 'ornament' has to hang by.

    order = checklist.Order('ornament', length_mm=26.0, crossbar=Crossbar(one_end, other_end, cord_mm=2.0))

How the piece hangs, tilts or is fixed is not measured, and the sheet says so; only the bar and the way round it are.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
import trimesh
from shapely.geometry import Point
from shapely.ops import polylabel, unary_union

from cad.pendants import BAIL_WIRE_MIN

STATIONS = 9          # cuts square to the bar, over the middle 80 % of the line given
STEP_MM = 0.05        # the cord is measured in these steps
UNMEASURED = ('ornament: how it hangs or is fixed was NOT measured (balance, strength of a cord, a fastening). It is signed '
              'off as an object, not as a pendant, brooch or hair piece: ask how it will be worn before it is')


@dataclass(frozen=True)
class Crossbar:
    """The bar's middle line from one wall to the other, mm as delivered, and the cord that is to go round it."""
    start: tuple[float, float, float]
    end: tuple[float, float, float]
    cord_mm: float


@dataclass(frozen=True)
class Found:
    thick_mm: float       # the widest circle inside the bar, at its thinnest cut
    cord_mm: float        # the thickest cord that comes in from outside and goes right round it, 0 when none does


def _round(bar: shapely.Polygon, others: list, cord: float) -> bool:
    """A cord this thick, its middle kept half its width off the metal, reaches the bar from outside and closes round it and nothing else."""
    metal = unary_union([bar, *others])
    room = metal.envelope.buffer(3 * cord + 1).difference(metal.buffer(cord / 2))
    outside = max(getattr(room, 'geoms', [room]), key=lambda p: p.envelope.area)
    loops = [shapely.Polygon(hole) for hole in outside.interiors]
    return any(loop.contains(bar) and not any(loop.intersects(o) for o in others) for loop in loops)


def measure(metal: trimesh.Trimesh, bar: Crossbar) -> Found | None:
    """None when no free bar lies on the line given."""
    a, b = np.asarray(bar.start, float), np.asarray(bar.end, float)
    along, thick, cord = (b - a) / np.linalg.norm(b - a), [], 0.0
    for t in np.linspace(0.1, 0.9, STATIONS):
        at = a + t * (b - a)
        cut = metal.section(plane_origin=at, plane_normal=along)
        if cut is None:
            return None
        flat, to_3d = cut.to_2D()
        here = Point((np.linalg.inv(to_3d) @ [*at, 1])[:2])
        solid = unary_union(flat.polygons_full)
        parts = list(getattr(solid, 'geoms', [solid]))
        own = [p for p in parts if p.contains(here)]
        if not own:
            return None                                 # a gap: the bar is broken, or is not where it is said to be
        if len(parts) == 1:
            continue                                    # here it has grown into the wall
        middle = polylabel(own[0], 0.005)
        size = 2 * own[0].exterior.distance(middle)
        if 2 * own[0].envelope.length / 4 > 8 * size:   # not a bar: the wall itself
            continue
        thick.append(size)
        others = [p for p in parts if p is not own[0]]
        while _round(own[0], others, cord + STEP_MM):
            cord += STEP_MM
    return Found(round(min(thick), 2), round(cord, 2)) if thick else None


def problems(found: Found | None, bar: Crossbar) -> list[str]:
    """A cord pulls on the bar as a chain does on a cast bail, so the bar is held to the bail's own least wire."""
    if found is None:
        return ['ornament.bar: no free bar was found on the line the order gives (Order.crossbar)']
    bad = []
    if found.thick_mm < BAIL_WIRE_MIN:
        bad.append(f'ornament.bar: {found.thick_mm:.2f} mm thick, under the {BAIL_WIRE_MIN} mm of a cast bail')
    if found.cord_mm < bar.cord_mm:
        bad.append(f'ornament.cord: a {bar.cord_mm} mm cord does not go round the bar, {found.cord_mm:.2f} mm does')
    return bad


def sheet(found: Found | None) -> list[str]:
    """What the piece has to hang by, for the spec sheet, and what nobody measured."""
    if found is None:
        return [UNMEASURED]
    return [UNMEASURED, f'ornament: it has a cast bar across its open back, {found.thick_mm:.2f} mm thick at its thinnest '
                        f'(a cast bail needs {BAIL_WIRE_MIN}); a cord up to {found.cord_mm:.2f} mm goes round it. The cord pulls '
                        'there: look at both its roots on the casting']
