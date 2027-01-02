"""Woven claws for a round stone: each claw rises from two feet a step to either side, so the bars cross on the way up.

    metal, stones = claws(6.5, 6)       # stone mm, claws; the girdle's seat plane at z = 0, seat cut

Closed over the stone as in the photo; `bench.claws.open_claws` gives the casting form. Plain claw heads are
`cad.heads.claw_head`.
"""
from __future__ import annotations

import numpy as np
import repair
import seats
import trimesh
from cad import heads

from .. import rods, wires

STONE = (3.0, 10.0)       # mm
COUNTS = (4, 6)
WIRE = (0.6, 1.2)         # mm
OVER = 0.25               # mm a claw's tip reaches in over the girdle


def claws(stone_mm: float, count: int = 6, *, wire: float = 0.8) -> tuple[trimesh.Trimesh, list]:
    """-> (metal, the stone's placement)."""
    if not STONE[0] <= stone_mm <= STONE[1]:
        raise ValueError(f'a stone of {stone_mm:g} mm: {STONE[0]:g} to {STONE[1]:g} mm are built')
    if count not in COUNTS:
        raise ValueError(f'{count} claws: 4 or 6 are woven')
    if not WIRE[0] <= wire <= WIRE[1]:
        raise ValueError(f'a wire of {wire:g} mm: {WIRE[0]:g} to {WIRE[1]:g} mm are built')
    d = float(stone_mm)
    pr = heads.proportions('round', d)
    girdle = heads.girdle_z('round', d)
    top = girdle + pr['girdle']
    tip = heads.retainer_top(d, top, wire)
    foot, base = .34 * d, -(pr['pavilion'] - girdle) - .8               # the ring the bars spring from, under the culet
    step = 2 * np.pi / count

    def at(angle, r, z):
        return (r * np.cos(angle), r * np.sin(angle), z)

    bars = [rods.ring('base', foot, base, wire)]
    for k in range(count):
        for side in (-1, 1):
            out = d / 2 + wire / 2 + .1 * wire * side                   # one family passes outside the other
            line = [at((k + side) * step, foot, base), at((k + .5 * side) * step, (foot + out) / 2, (base + girdle) / 2),
                    at(k * step, d / 2 + wire / 2 - .05, girdle), at(k * step, d / 2 + wire / 2 - OVER, top),
                    at(k * step, d / 2 - OVER, tip)]
            bars.append(rods.Rod(f'claw {k + 1}{"ab"[side > 0]}', line, wire))
    metal = repair.to_manifold(rods.solid(bars, fillet=.1, step=.05))
    metal = metal - heads.seat_cutter('round', d, d, depth=abs(base) + 1.0, hole_ratio=None)
    return wires.one_body(seats.manifold_to_trimesh(metal)), [heads.stone('round', d, d, 'prong')]
