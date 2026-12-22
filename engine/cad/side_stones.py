"""Three-stone heads (brief 17): the reading's pair of side stones, each in a claw head of its own beside the centre.

The planner builds each side head exactly like a centre claw head (plan.build_centre) and stands it on its own posts,
so this module only says where the two stones are. A side stone's culet keeps the same height over the finger as the
centre's, and the two girdles stay SIDE_GAP_MM apart at their nearest. Units mm.
"""
from __future__ import annotations

import math

from cad import heads as H

SIDE_GAP_MM = 0.5  # girdle to girdle: each head's claws (about 0.9 each side at 1/2) meet without touching a stone


def _pairs(spec) -> list:
    return [(i, g) for i, g in enumerate(spec.stones)
            if g.role == "side" and g.arrangement == "pair" and g.count == 2 and g.setting == "prong"]


def add_side_settings(ctx, elements: list, stones: list) -> None:
    """Two claw heads beside the centre stone in `stones`, one each way round the finger, and their stones. Nothing
    when the reading has no prong-set pair of side stones."""
    from cad.intent import CROWN, PAVILION, Element, StoneIntent, _surface, claw_params, stone_dims
    centre = next((s for s in stones if s.part == "centre_setting"), None)
    found = _pairs(ctx.spec)
    if centre is None or len(found) != 1:
        return
    i, g = found[0]
    L, W = stone_dims(ctx.rec, i, g)
    centre_w = min(centre.size_mm)
    centre_pav = PAVILION.get(centre.shape, 0.44) * centre_w
    radius = float(centre.position[2]) - centre_pav + PAVILION.get(g.shape, 0.44) * W  # culets level over the finger
    arc = (centre_w + W) / 2 + SIDE_GAP_MM
    theta = arc / radius
    claws = claw_params(g, None, H.claw_count(g.shape, L, W))
    for k, side in enumerate((-1.0, 1.0)):
        name = f"side_setting_{k + 1}"
        normal = (round(side * math.sin(theta), 6), 0.0, round(math.cos(theta), 6))
        position = (round(radius * normal[0], 4), 0.0, round(radius * normal[2], 4))
        stones.append(StoneIntent(g.shape, (round(L, 3), round(W, 3)) if L != W else (round(W, 3),), position, normal,
                                  "prong", name, i, (0.0, 1.0, 0.0) if L != W else None))
        elements.append(Element(name, "head", "head.prong_4" if claws["prongs"] == 4 else "head.prong_6", "heads",
                                {"stone": [L, W], "shape": g.shape, **claws, "gallery_rail": True},
                                None, _surface("prongs"), ["a claw head of its own beside the centre"]))
    top = radius + CROWN.get(g.shape, 0.15) * W - ctx.bandinfo["r0"]
    ctx.report.append({"element": "side_settings", "photo": f"a pair of {g.shape} side stones", "sketch": "-",
                       "intent": f"2 x {L:.2f} x {W:.2f} beside the centre, top {top:.2f} over the finger",
                       "why": "a three-stone ring: each stone in its own claw head, culets level"})
