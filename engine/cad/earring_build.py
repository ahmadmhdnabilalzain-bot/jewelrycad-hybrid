"""The earring's row of cad.categories (build): one earring from its element, then always a pair.

The right ear is the left one mirrored (a spiral or a wing turns the other way); lettering is copied instead, so text
never reads backwards (SURFACE-20). The two stand PAIR_GAP apart in one file, each casting its own body.
The weight of one earring is stated with a warning above HEAVY_G."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import trimesh

import findings as F
import seats
from cad import earring_bodies as EB
from bench import checklist
from bench import closures as BC
from cad import earring_hoop as EH
from cad.bracelets.model import Piece as Worn
from cad.earring_item import Made
from cad.types import Assembly, Part, PlanGap, Ref

PAIR_GAP = 3.0      # engine/earring.PAIR_GAP
# No formal standard exists. Retailer guidance (Robinsons Jewelers, AJ Luxe jewelry guides, read 2026-12-22): 1-4 g is
# all-day wear, 5-7 g statement wear, 8 g and more is heavy.
HEAVY_G = 7.0
# a hoop with drops is refused past what an ear carries: 8 g and more is heavy (the guidance above), and from about
# 2.5 inches a hanging earring is a shoulder duster (thesize-net.pages.dev/earrings, read 2026-12-23)
MAX_DROPS_G, MAX_DROPS_MM = 8.0, 64.0
CARAT_PER_MM3 = 0.00364   # a brilliant's weight from its size: 6.5 mm round = 1.00 ct
BUILDERS = {"earring.stud": EB.stud, "earring.drop": EB.drop, "earring.chandelier": EB.chandelier,
            "earring.hoop": EH.hoop, "earring.cuff": EH.cuff, "earring.climber": EH.climber}


def one_earring(element: dict, karat: int, ref: Ref | None = None) -> Made:
    """The left earring of an element of the intent."""
    template = element["template"]
    if template not in BUILDERS:
        raise PlanGap(f"no builder for {template} ({element['name']})")
    p = dict(element.get("params") or {})
    made = BUILDERS[template](element["name"], p, karat, ref)
    if template == "earring.hoop" and p.get("drops"):
        grams = weights(made.items, karat)["total_g"]
        boxes = np.array([i.solid.bounding_box() for i in made.items])
        tall = float(boxes[:, 4].max() - boxes[:, 1].min())
        if tall > MAX_DROPS_MM:
            raise PlanGap(f"{element['name']}: {tall:.0f} mm from the top of the hoop to the end of the drop, over "
                          f"{MAX_DROPS_MM:g} mm is a shoulder duster: a smaller hoop or a shorter drop")
        if grams >= MAX_DROPS_G:
            raise PlanGap(f"{element['name']}: one earring is {grams} g, {MAX_DROPS_G:g} g and more is heavy for an "
                          "ear: a smaller drop or stone")
    return made


def pair(made: Made) -> tuple[list, list]:
    """(left castings, right castings): the right ear named `<casting>_r`, beside the left one."""
    lo = np.min([i.solid.bounding_box()[:3] for i in made.items], axis=0)
    hi = np.max([i.solid.bounding_box()[3:] for i in made.items], axis=0)
    width = float(hi[0] - lo[0])
    left = [i.moved((-(hi[0] + PAIR_GAP / 2), 0.0, 0.0)) for i in made.items]
    right = [i if i.lettering else i.mirrored() for i in left]
    right = [i.moved((width + PAIR_GAP, 0.0, 0.0)) if i.lettering else i for i in right]
    return left, [replace(i, name=f"{i.name}_r", stones=[(replace(s, part=f"{i.name}_r"), g) for s, g in i.stones])
                  for i in right]


def closures_of(made: Made, karat: int) -> tuple[list[str], list[str], list[str]]:
    """(failing, what is said, lines for the workshop) of one ear as built; the other is its mirror image."""
    hardware, closures = made.worn
    parts = [(i.name, i.solid) for i in made.items]
    across = float(made.items[0].solid.bounding_box()[3] - made.items[0].solid.bounding_box()[0])
    worn = Worn("earring", parts, across, across, hardware=list(hardware), closures=list(closures))
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(s) for _, s in parts])
    order = checklist.Order("earrings", karat=f"{karat}k", bodies=len(parts), design="hoop")
    failing, said = BC.check(metal, order, worn)
    return failing, said, BC.sheet(order, worn)


def weights(items: list, karat: int) -> dict:
    """What one ear carries: cast metal plus stones (bought findings not included)."""
    metal = F.weight_g(sum(i.solid.volume() for i in items), karat)
    carats = sum(CARAT_PER_MM3 * min(s.size_mm) ** 2 * max(s.size_mm) for i in items for s, _ in i.stones)
    return {"metal_g": metal, "stones_g": round(carats * 0.2, 2), "total_g": round(metal + carats * 0.2, 2)}


def build(d: dict, ref: Ref | None, karat: int) -> Assembly:
    """The pair (cad.categories), parts named after their element, the right ear with `_r`."""
    report: list = []
    asm = Assembly(meta={"report": report, "kind": "earring"})
    bought: list = []
    closures: dict = {"measured": [], "failing": [], "said": [], "sheet": []}
    for e in d["elements"]:
        made = one_earring(e, karat, ref)
        if made.worn:
            failing, said, sheet = closures_of(made, karat)
            closures["failing"] += [f"{e['name']}: {line}" for line in failing]
            closures["said"] += [f"{e['name']}: {line}" for line in said]
            closures["sheet"] += sheet
            if made.worn[1]:
                closures["measured"].append(e["name"])
            else:
                closures["said"].append(f"{e['name']}: what holds it shut is not measured: the post is too short to "
                                        "spring, and nothing else there gives by a measure")
        left, right = pair(made)
        for item in (*left, *right):
            stones = [replace(s, part=item.name) for s, _ in item.stones]
            asm.add(Part(item.name, "ornament", item.solid, stones=stones))
        bought += [{**line, "qty": 2 * line.get("qty", 1)} for line in made.bought]
        one = weights(made.items, karat)
        note = {"element": e["name"], "built": e["template"], "castings_per_ear": len(made.items),
                "weight_one_earring": one, "details": made.report}
        if one["total_g"] > HEAVY_G:
            note["warning"] = (f"one earring weighs {one['total_g']} g, over the {HEAVY_G:g} g retailers call "
                               "comfortable (8 g and more is heavy)")
        report.append(note)
    metal = sum(F.weight_g(p.shape.volume(), karat) for p in asm.parts)
    asm.meta |= {"bought": bought, "cast_parts": len(asm.parts), "pair_metal_g": round(metal, 2)}
    if closures["measured"] or closures["said"] or closures["failing"]:
        asm.meta["closures"] = closures
    return asm
