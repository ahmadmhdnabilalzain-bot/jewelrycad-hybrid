"""A gallery under a bezel (MatrixGold's Under Bezel): a shallow bezel that holds the stone, an open window, and a
second wall below, joined by posts. The culet hangs inside the lower wall.

    build(shape, L, W, gap=0.8) -> Part

The lower wall continues the bezel's foot straight down and is as thick as its wall; its underside is flat (the band it
stands on is unioned into it). Window: at least 0.4 (engine_defaults.yaml setting.gallery.rail_gap_min, PR-050, grade B),
so the investment and the polishing thread get through."""
from __future__ import annotations

import math

import manifold3d as m3d

import seat_rules
from cad import contour as K, heads as H
from cad.types import Part, PlanGap

SIZES_MM = (2.0, 10.0)  # proven: the stone's width at least, its length at most (test_under_bezel)
GAP_LEAST_MM = 0.4


def build(shape: str, L: float, W: float, gap: float = 0.8, karat: int = 18, walls: tuple[float, float] | None = None,
          material: str = "diamond", name: str = "bezel") -> Part:
    """A bezel with its gallery under it. gap: the least open window between the two walls (a deep stone opens it
    further, so that the lower wall's top is no higher than the culet). walls: as cad.heads.bezel_head's."""
    L, W = H.dims(shape, L, W)
    if W < SIZES_MM[0] - 1e-9 or L > SIZES_MM[1] + 1e-9:
        raise PlanGap(f"{name}: a gallery under a bezel is proven for stones {SIZES_MM[0]:g} to {SIZES_MM[1]:g} mm, "
                      f"not {L:g} x {W:g}: use a plain bezel (head.bezel)")
    if gap < GAP_LEAST_MM - 1e-9:
        raise PlanGap(f"{name}: a {gap:g} mm window cannot be cleared or polished, give at least {GAP_LEAST_MM}")
    pr = H.proportions(shape, W)
    wall, lip = walls or seat_rules.bezel_walls(W, karat)
    zg = H.girdle_z(shape, W)
    upper = H.bezel_head(shape, L, W, karat=karat, walls=(wall, lip), material=material, name=name,
                         height=seat_rules.bezel_lip_height(pr["crown"]) + pr["girdle"] + H.BEZEL_LEDGE_MM + wall)
    bottom, out = upper.meta["bottom"], H.HEAD_RULES["fit"] + upper.meta["foot"]
    top = min(bottom - gap, zg - pr["pavilion"])
    c = H.outline(shape, L, W, fill=True)
    lower = K.slab(c, top - wall, top, out) - K.slab(c, top - wall - 0.1, top + 0.1, out - wall)
    n = max(4, 4 * math.ceil(c.length(out) / H.GALLERY_STRUT_MM / 4))
    posts = [m3d.Manifold.batch_hull([K.ball(wall / 2, [x, y, z]) for z in (bottom + 0.1, top - 0.1)])
             for x, y in c.walk(n=n, d=out - wall / 2, start=0.5 / n)[0]]
    return Part(name, "setting", K.union([upper.shape, lower, *posts]), upper.stones, cutters=upper.cutters,
                meta={**upper.meta, "kind": "under_bezel", "bottom": round(top - wall, 3), "posts": n,
                      "window": (round(bottom, 4), round(top, 4)),
                      "culet_clear_mm": round(zg - pr["pavilion"] - (top - wall), 3)})
