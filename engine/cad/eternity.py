"""A full shared-prong eternity (MatrixGold's eternity tools): rounds all the way round the finger, a pair of claws at
every joint holding both neighbours, each stone in a seat open to the finger.

    build(stone_d, id_mm, karat=18) -> Assembly (the band and its row)

The claws, seats and proportions are cad.row_head's shared-prong row (pairs/adcad323); this file only lays the stones
round the whole circle, the pitch opened to close it evenly. A part arc across the top is row_head's own job
(head.shared_prong). A full eternity cannot be resized afterwards: order it to the finger's size."""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

from cad import row_head as R
from cad.types import Assembly, Part, PlanGap

SIZES_MM = (1.5, 3.5)    # the stone; proven (cad/test_eternity)
ID_MM = (14.0, 22.0)     # the ring's inside; proven (cad/test_eternity)


def build(stone_d: float, id_mm: float, karat: int = 18, material: str = "diamond") -> Assembly:
    """The whole ring: rounds of stone_d all round an inside of id_mm, shared claws. See the module's notes."""
    if not SIZES_MM[0] - 1e-9 <= stone_d <= SIZES_MM[1] + 1e-9:
        raise PlanGap(f"a shared-prong eternity is proven for stones {SIZES_MM[0]:g} to {SIZES_MM[1]:g} mm, not "
                      f"{stone_d:g}: resize the stones, or set smaller ones as pave (cad.heads.pave_band)")
    if not ID_MM[0] - 1e-9 <= id_mm <= ID_MM[1] + 1e-9:
        raise PlanGap(f"a shared-prong eternity is proven for an inside of {ID_MM[0]:g} to {ID_MM[1]:g} mm, not "
                      f"{id_mm:g}: give the ring's inner diameter, not its circumference or size number")
    one = R.layout(R.SHARED, "round", 1, stone_d, stone_d, id_mm)  # the row's girdle height and least pitch
    r = one.r_in + one.girdle
    n = int(2 * math.pi / (2 * math.asin(one.pitch / 2 / r)))
    seats = []
    for a in (np.arange(n) - (n - 1) / 2) * 2 * math.pi / n:  # as row_head lays a row, so its joints fall between
        up = np.array([math.sin(a), 0.0, math.cos(a)])
        seats.append(R.Seat(r * up, up, np.array([math.cos(a), 0.0, -math.sin(a)])))
    lay = R.Layout(R.SHARED, "round", stone_d, stone_d, one.r_in, one.girdle, 2 * r * math.sin(math.pi / n), tuple(seats))
    row = R.build("row", lay, {}, karat, material)
    row.meta.update(kind="eternity", holders=2 * n)
    section = m3d.CrossSection.square((lay.under, lay.head_w), True).offset(-0.2, m3d.JoinType.Round).offset(
        0.2, m3d.JoinType.Round, 2.0, 32)
    band = m3d.Manifold.revolve(section.translate((lay.r_in + lay.under / 2, 0)), 4 * 48).rotate((90, 0, 0))
    asm = Assembly(meta={"intent": {"id_mm": id_mm}})
    asm.add(Part("shank", "shank", band), row)
    return asm
