"""Fancy-cut pave: square-cut stones (princess, radiant, asscher, emerald) in a grid on a band, a shared claw at every
corner of the grid, so each stone is held at its four corners; each in a seat open to the finger.

    build(shape, L, W, id_mm, rows=2, arc_deg=120) -> Assembly (the band and its paving); L runs round the finger

The stone's height over the finger and its seat are cad.row_head's and cad.heads'. The gap between girdles is our own
(grade C: ask the caster). Baguettes are set in a channel (cad.channel_path); pears are not paved here."""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import seat_rules
import seats
from cad import contour as K, heads as H, row_head as R
from cad.types import Assembly, Part, PlanGap, StonePlacement

CUTS = ("princess", "radiant", "asscher", "emerald")
SIZES_MM = (1.3, 3.0)        # each side of the stone; proven (cad/test_fancy_pave)
ROWS = (1, 4)
ARC_DEG = (30.0, 200.0)      # about the top; the back stays a sizing segment
GAP_MM = 0.15                # girdle to girdle, round the finger and across it
BITE_MM = 0.15               # how far a claw reaches over each corner


def build(shape: str, L: float, W: float, id_mm: float, rows: int = 2, arc_deg: float = 120.0, karat: int = 18,
          material: str = "diamond") -> Assembly:
    """The band with rows of stones over arc_deg of its top and a shared claw at every corner. See the module's notes."""
    if shape not in CUTS:
        raise PlanGap(f"fancy-cut pave sets {', '.join(CUTS)}, not {shape!r}: baguettes go in a channel "
                      "(cad.channel_path), rounds in pave (cad.heads.pave_band)")
    L, W = H.dims(shape, L, W)
    if not all(SIZES_MM[0] - 1e-9 <= v <= SIZES_MM[1] + 1e-9 for v in (L, W)):
        raise PlanGap(f"fancy-cut pave is proven for sides of {SIZES_MM[0]:g} to {SIZES_MM[1]:g} mm, not {L:g} x {W:g}")
    if not ROWS[0] <= rows <= ROWS[1]:
        raise PlanGap(f"fancy-cut pave is proven for {ROWS[0]} to {ROWS[1]} rows, not {rows}: pave fewer or larger stones")
    if not ARC_DEG[0] <= arc_deg <= ARC_DEG[1]:
        raise PlanGap(f"fancy-cut pave runs {ARC_DEG[0]:g} to {ARC_DEG[1]:g} deg about the top, not {arc_deg:g}")
    pr = H.proportions(shape, min(L, W))
    r_in = id_mm / 2
    girdle = R.CULET_MM[R.SHARED] + pr["pavilion"] + pr["girdle"] / 2
    r = r_in + girdle
    pitch = L + GAP_MM + pr["girdle"] / 2 * L / r  # the girdles lean together under their middle
    step = 2 * math.asin(pitch / 2 / r)
    columns = int(math.radians(arc_deg) / step)
    if columns < 1:
        raise PlanGap(f"no stone of {L:g} mm fits {arc_deg:g} deg: give a longer arc or a smaller stone")
    across = W + GAP_MM
    under = girdle - R.SINK_OVER_W * min(L, W)

    cutter = H.seat_cutter(shape, L, W, depth=girdle + 1.0)
    middle = (0.0, 0.0, H.girdle_z(shape, min(L, W)) + pr["girdle"] / 2)
    stones, cutters = [], []
    from cad.plan import stone_frame
    for a in (np.arange(columns) - (columns - 1) / 2) * step:
        up = np.array([math.sin(a), 0.0, math.cos(a)])
        along = np.array([math.cos(a), 0.0, -math.sin(a)])
        for j in range(rows):
            at = r * up + [0.0, (j - (rows - 1) / 2) * across, 0.0]
            cutters.append(seats.place(cutter, stone_frame(at, up, along, middle)))
            stones.append(StonePlacement(shape, (L, W), tuple(at), tuple(up), "prong",
                                         None if shape in H.SQUARE else tuple(along), material, "paving"))

    # a claw at every node: thick enough to reach BITE_MM over the corners round it, at the height it closes
    chamfer = H.SQUARE_CORNER[shape] * W
    radius = seat_rules.prong_diameter(min(L, W), shape, karat) / 2
    for _ in range(3):
        top = H.retainer_top(min(L, W), pr["girdle"] / 2, 2 * radius)
        half_x = (r + top) * math.tan(step / 2) - L / 2
        radius = max(radius, math.hypot(half_x + chamfer / 2, GAP_MM / 2 + chamfer / 2) + BITE_MM)
    lift = r * (1 / math.cos(step / 2) - 1)  # neighbouring girdle planes meet this far over the node
    claws = []
    for a in (np.arange(columns + 1) - columns / 2) * step:
        up = np.array([math.sin(a), 0.0, math.cos(a)])
        node = r * math.cos(step / 2) * up
        for j in range(rows + 1):
            p = node + [0.0, (j - rows / 2) * across, 0.0]
            claws.append(m3d.Manifold.batch_hull([K.ball(R.CLAW_FOOT * radius, p + up * (under - girdle - R.FOOT_MM)),
                                                  K.ball(radius, p + up * (lift + top - radius))]))

    width = rows * across + 2 * R.CLAW_FOOT * radius  # the outer claws' feet stay inside the band's sides
    section = m3d.CrossSection.square((under, width), True).offset(-0.2, m3d.JoinType.Round).offset(
        0.2, m3d.JoinType.Round, 2.0, 32)
    band = m3d.Manifold.revolve(section.translate((r_in + under / 2, 0)), 4 * 48).rotate((90, 0, 0))
    asm = Assembly(meta={"intent": {"id_mm": id_mm}, "columns": columns, "rows": rows,
                         "claw_d": round(2 * radius, 3), "width": round(width, 3)})
    asm.add(Part("shank", "shank", band),
            Part("paving", "head", K.union(claws), stones, cutters,
                 meta={"kind": "fancy_pave", "holders": len(claws)}))
    return asm
