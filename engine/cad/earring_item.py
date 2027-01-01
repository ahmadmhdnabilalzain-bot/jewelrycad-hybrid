"""One cast solid of one earring, and the small helpers every earring builder shares.

An Item is finished metal (seats cut, beads on): it is what gets cast, mirrored for the other ear and checked. Frame
(findings.py): the earring hangs along +Y, its face is the XY plane, its front faces +Z. Units mm."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import manifold3d as m3d
import numpy as np

from cad import plan as CP
from cad.types import Assembly, Part, PlanGap, StonePlacement

CRUMB_MM3 = CP.DEBRIS_MM3   # a loose piece under this is dropped by the mesh step (cad.plan.to_mesh)


@dataclass
class Item:
    """One separate casting. `stones`: (placement, stone group of the reading). `lettering`: the shape reads as text, so
    the other ear gets a copy, never a mirror image (SURFACE-20)."""
    name: str
    solid: m3d.Manifold
    stones: list = field(default_factory=list)
    lettering: bool = False

    def moved(self, by) -> Item:
        by = [float(v) for v in by]
        stones = [(replace(s, position=tuple(np.add(s.position, by))), g) for s, g in self.stones]
        return Item(self.name, self.solid.translate(by), stones, self.lettering)

    def mirrored(self) -> Item:
        def flip(v):
            return None if v is None else (-v[0], v[1], v[2])

        stones = [(replace(s, position=flip(s.position), direction=flip(s.direction), x_axis=flip(s.x_axis)), g)
                  for s, g in self.stones]
        return Item(self.name, self.solid.mirror([1.0, 0.0, 0.0]), stones, self.lettering)


@dataclass
class Made:
    """One earring as built: its castings, the bought parts of ONE ear, and what to tell the person."""
    items: list
    bought: list = field(default_factory=list)
    report: list = field(default_factory=list)
    worn: tuple = ()  # (bought bodies of one ear in place, bench.closures.Closure list): what opens, to be measured


def one_body(solid: m3d.Manifold, step: str) -> m3d.Manifold:
    """`solid` without crumbs; PlanGap naming the step when more than one real body remains."""
    bodies = [p for p in solid.decompose() if p.volume() >= CRUMB_MM3]
    if len(bodies) != 1:
        raise PlanGap(f"{step}: {len(bodies)} separate bodies where one casting was meant, volumes "
                      f"{[round(p.volume(), 3) for p in bodies[:5]]} mm³")
    return bodies[0]


def solidify(parts: list[Part], name: str, group: int | None = None) -> Item:
    """Library parts (shape, cutters, retainers) as one finished casting with their stones."""
    asm = Assembly(list(parts))
    stones = [(replace(s, part=name), group) for s in asm.stones()]
    return Item(name, one_body(CP.union(asm), name), stones)


def placement(shape: str, size_mm, position, direction=(0.0, 0.0, 1.0), setting="pave", x_axis=None,
              part: str = "body") -> StonePlacement:
    return StonePlacement(shape, size_mm, position, direction, setting, x_axis, "diamond", part)


def seated(metal: m3d.Manifold, stones: list[dict], name: str, karat: int, group: int | None) -> Item:
    """`metal` with a real seat and shared beads for each stone dict (cad.plan.seat_stones)."""
    if not stones:
        return Item(name, one_body(metal, name))
    cutters, beads, placed = CP.seat_stones(stones, name, karat, open_face=True)
    asm = Assembly([Part(name, "setting", metal, stones=placed, cutters=cutters, retainers=beads)])
    return Item(name, one_body(CP.union(asm), name), [(s, group) for s in placed])
