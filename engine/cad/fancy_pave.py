"""Fancy-cut pave: square-cut stones (princess, radiant, asscher, emerald) in a grid on a band between two bright-cut
edges, small beads at the corners, so each stone is held at its four corners; each in a seat open to the finger. A
corner of the grid carries one shared bead where one reaches all its stones, else one bead to each stone.

    build(shape, L, W, id_mm, rows=2, arc_deg=120) -> Assembly (the band and its paving); L runs round the finger

The stone's height over the finger and its seat are cad.row_head's and cad.heads'. The gap between girdles is our own
(grade C: ask the caster). Baguettes are set in a channel (cad.channel_path); pears are not paved here."""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import seats
from cad import contour as K, heads as H, row_head as R
from cad.types import Assembly, Part, PlanGap, StonePlacement

CUTS = ("princess", "radiant", "asscher", "emerald")
SIZES_MM = (1.3, 3.0)        # each side of the stone; proven (cad/test_fancy_pave)
ROWS = (1, 4)
ARC_DEG = (30.0, 200.0)      # about the top; the back stays a sizing segment
GAP_MM = 0.25                # girdle to girdle: at 0.15 a bead at a grid corner, shared or not, was 0.09 thick there
BITE_MM = 0.1                # how far a bead reaches over each corner
BEAD_MM = (0.45, 0.6)        # the bead's Ø at most: stones up to 2 mm, at 3 mm
EDGE_MM = 0.45               # the edge rail along each side, level with the girdles (bench_setting pave.border, PV-001: 0.45-0.6)
EDGE_LEAN_MM = 0.1           # its inner face leans this far, so the rail keeps a flat top and no knife edge


def bead_d(side: float) -> float:
    """The bead's Ø for stones whose longer side is `side`."""
    return BEAD_MM[0] + (BEAD_MM[1] - BEAD_MM[0]) * min(max(side - 2.0, 0.0), 1.0)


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

    # beads: the corner of a cut stone's outline is chamfer / 2 in from the grid's corner, on both sides
    rb = bead_d(max(L, W)) / 2
    cut = H.SQUARE_CORNER[shape] * W / 2
    rise = BITE_MM * pr["crown"] / (min(L, W) * (1 - pr["table"]) / 2)  # how high the crown stands where the lap ends
    height = pr["girdle"] / 2 + rise                                   # a bead's middle over its girdle
    low = max(under - girdle - 0.4, 0.3 + rb - girdle)                # its stem's foot, in the metal
    half_x = (r + height) * math.tan(step / 2) - L / 2                # grid corner to a stone's side there
    shared = math.hypot(half_x + cut, GAP_MM / 2 + cut) <= rb - BITE_MM
    beads = []

    def bead(at, up):
        beads.append(m3d.Manifold.batch_hull([K.ball(0.9 * rb, at + up * low), K.ball(rb, at + up * height)]))

    if shared:
        for a in (np.arange(columns + 1) - columns / 2) * step:
            up = np.array([math.sin(a), 0.0, math.cos(a)])
            for j in range(rows + 1):
                bead(r / math.cos(step / 2) * up + [0.0, (j - rows / 2) * across, 0.0], up)
    else:  # one to each stone, out along its corner's diagonal
        off = max(rb - BITE_MM, 0.0) / math.sqrt(2)
        for s_ in stones:
            up, at = np.array(s_.direction), np.array(s_.position)
            along = np.array([up[2], 0.0, -up[0]])
            for i_ in (-1.0, 1.0):
                for k in (-1.0, 1.0):
                    bead(at + along * i_ * (L / 2 - cut + off) + [0.0, k * (W / 2 - cut + off), 0.0], up)

    reach = max(np.abs(np.asarray(b.bounding_box())[[1, 4]]).max() for b in beads)
    half = max(reach, (rows * across - GAP_MM) / 2) + EDGE_MM
    lip = r - r_in - under                                              # the edges stand to the girdles
    body = m3d.CrossSection.square((under, 2 * half), True).offset(-0.1, m3d.JoinType.Round).offset(
        0.1, m3d.JoinType.Round, 2.0, 32).translate((r_in + under / 2, 0))
    edges = [m3d.CrossSection([[(r_in + under - 0.15, k * half), (r_in + under + lip - 0.08, k * half),
                                (r_in + under + lip, k * (half - 0.08)),
                                (r_in + under + lip, k * (half - EDGE_MM + EDGE_LEAN_MM)),
                                (r_in + under - 0.15, k * (half - EDGE_MM))]
                               [::-int(k)]]) for k in (-1, 1)]
    band = m3d.Manifold.revolve(body + edges[0] + edges[1], 4 * 48).rotate((90, 0, 0))
    asm = Assembly(meta={"intent": {"id_mm": id_mm}, "columns": columns, "rows": rows, "bead_d": round(2 * rb, 3),
                         "shared_beads": shared, "width": round(2 * half, 3)})
    asm.add(Part("shank", "shank", band),
            Part("paving", "head", K.union(beads), stones, cutters,
                 meta={"kind": "fancy_pave", "holders": len(beads)}))
    return asm
