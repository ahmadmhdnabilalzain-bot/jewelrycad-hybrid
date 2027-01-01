"""The eye halo head (brief 17, rg168): a flat illusion disc, the centre stone and its halo level with each other in
one bead-set face, standing in an almond "eye".

The layout is the designer file of this head (analysis/pairs/rg168.md): a disc of centre + 2 x halo + 0.2, 0.95 thick,
the halo on radius (centre + halo) / 2 + 0.05, no basket and no gallery. Beads at the half pitch hold it all
(seats.halo_head's inner and outer bead): an inner bead reaches over the centre and two halo stones.

The eye round the disc is the band's two strands. On a finger they are the crossover band's to build, so the head
claims neither the eye nor the openwork there. With no band under it (r0 = 0, a pendant's plate) the head draws the
eye itself: an almond wire welded to the disc's two sides.

Frame: x round the finger, y along it, z up; the carrier's top under the head is at r0 + tt. Units mm.
"""
from __future__ import annotations

import math
from dataclasses import replace

import manifold3d as m3d
import seats

from cad import contour as K
from cad import heads as H
from cad.reading_heads import HeadContext, HeadDesign
from cad.types import Part, PlanGap

EYE_HALO = "head.eye_halo"
EYE_MOTIF = "custom:eye"
PLATE = 0.95        # the disc's thickness (pairs/rg168)
SINK = 0.25         # the disc's underside this far into what carries it: covers the band's curve under the disc
RIM = 0.2           # disc Ø = centre + 2 x halo + RIM (pairs/rg168)
RING_GAP = 0.05     # halo radius = (centre + halo) / 2 + RING_GAP, and at least this between halo girdles
FRAME_W = 0.9       # the almond's wire (pairs/rg168: strands 0.87 wide)
FRAME_RISE = 0.6    # its top over the carrier: under the disc's face
EYE_LENGTH = 4.5    # half the eye's opening, tip to middle (pairs/rg168: the strands cross at about +-4.5)
WELD = 0.15         # the disc's sides reach this far into the almond (pairs/rg168: 2.03 against 1.9)


def _halo(centre_d: float, read_d: float, count: int) -> tuple[float, float]:
    """(melee Ø, halo radius): the largest calibrated melee, at most the read size, of which `count` fit on the
    designer's radius; when even the smallest does not (a small finger's centre), the smallest, the radius widened."""
    sizes = [s for s in seats.MELEE_MM if s <= read_d + 1e-9] or [seats.MELEE_MM[0]]
    chord = 2 * math.sin(math.pi / count)
    for m in sorted(sizes, reverse=True):
        radius = (centre_d + m) / 2 + RING_GAP
        if radius * chord >= m + RING_GAP - 1e-9:
            return float(m), radius
    m = float(sizes[0])
    return m, (m + RING_GAP) / chord


def _beads(p: dict, karat: int) -> tuple[float, list]:
    """(bead Ø, (x, y) of the beads): an inner and an outer one at every half pitch of the halo."""
    bd = seats.pave_bead(p["melee"], karat)
    radii = seats._ring_beads(p["halo_r"], p["count"], p["melee"], bd)
    turns = [2 * math.pi * (i + 0.5) / p["count"] for i in range(p["count"])]
    return bd, [(r * math.cos(a), r * math.sin(a)) for a in turns for r in radii]


def design_eye_halo(ctx: HeadContext) -> HeadDesign | None:
    """The disc and its stones, when the reading names an eye round a round centre with a round halo."""
    from cad.intent import PAVE_SEAT_DROP, Decision, Element, StoneIntent, _surface, open_gallery
    groups = list(enumerate(ctx.spec.stones))
    centre = [(i, g) for i, g in groups if g.role == "centre" and g.shape == "round" and g.count == 1]
    halo = [(i, g) for i, g in groups if g.arrangement == "halo" and g.shape == "round"]
    if EYE_MOTIF not in ctx.spec.motifs or len(centre) != 1 or len(halo) != 1:
        return None
    (ci, _), (hi, hg) = centre[0], halo[0]
    c = float(ctx.rec.stones[ci]["size"]["width"])
    m, halo_r = _halo(c, float(ctx.rec.stones[hi]["size"]["width"]), hg.count)
    r0, base = ctx.bandinfo["r0"], ctx.bandinfo["r0"] + ctx.bandinfo["tt"]
    params = {"centre": c, "melee": m, "count": hg.count, "halo_r": round(halo_r, 4),
              "base": round(base, 4), "frame": r0 <= 0.0}
    bd, places = _beads(params, int(ctx.rec.metal["karat"].value))
    od = max(c + 2 * m + RIM, 2 * (max(math.hypot(*q) for q in places) + bd / 2) + 0.1)
    params["od"] = round(od, 3)
    top = base - SINK + PLATE
    girdle = round(top - PAVE_SEAT_DROP * m, 4)
    stones = [StoneIntent("round", (c,), (0.0, 0.0, girdle), (0, 0, 1), "prong", "eye_halo", ci)]
    for k in range(hg.count):
        a = 2 * math.pi * k / hg.count
        xy = (round(params["halo_r"] * math.cos(a), 4), round(params["halo_r"] * math.sin(a), 4))
        stones.append(StoneIntent("round", (m,), (*xy, girdle), (0, 0, 1), "pave", "eye_halo", hi))
    why = "an illusion disc with no basket, centre and halo in one bead-set face (pairs/rg168)"
    covers = ["head.style", "technique:pave.bead_set"] + open_gallery(ctx.spec)  # light holes, no basket
    if params["frame"]:
        covers += [f"motif:{EYE_MOTIF}", "openwork"]
    el = Element("eye_halo", "head", EYE_HALO, "heads", params, None, _surface("halo_frame"),
                 ["a light hole under every stone", "beads shared between the centre and the halo"],
                 {"melee": Decision(m, "rule", f"{hg.count} round the {c} mm centre on radius {halo_r:.2f}",
                                    "analysis/pairs/rg168.md")}, covers=covers)
    ctx.report.append({"element": "eye_halo", "photo": f"an eye round a centre and {hg.count} halo stones",
                       "sketch": "-", "intent": f"{c:.2f} + {hg.count} x {m:.2f} in a disc {od:.2f}", "why": why})
    half_w = od / 2 - WELD + FRAME_W
    footprint = (2 * (EYE_LENGTH + FRAME_W), 2 * half_w) if params["frame"] else (od, od)
    return HeadDesign([el], stones, top - r0, footprint)


def _almond(half_length: float, half_width: float) -> m3d.CrossSection:
    """The eye's opening: two equal arcs through (+-half_length, 0) and (0, +-half_width)."""
    r = (half_length ** 2 + half_width ** 2) / (2 * half_width)
    arc = m3d.CrossSection.circle(r, K.segments(r))
    return arc.translate([0.0, r - half_width]) ^ arc.translate([0.0, half_width - r])


def _metal(p: dict) -> m3d.Manifold:
    """The disc, and on a plate the almond wire round it."""
    low = p["base"] - SINK
    disc = m3d.Manifold.cylinder(PLATE, p["od"] / 2, p["od"] / 2, K.segments(p["od"] / 2)).translate([0, 0, low])
    if not p["frame"]:
        return disc
    opening = _almond(EYE_LENGTH, p["od"] / 2 - WELD)
    wire = opening.offset(FRAME_W, m3d.JoinType.Round) - opening
    return disc + m3d.Manifold.extrude(wire, SINK + FRAME_RISE).translate([0, 0, low])


def build_eye_halo(d: dict, e: dict, karat: int) -> list[Part]:
    """The disc with a library seat and light hole per stone, and its beads."""
    from cad import plan
    p = e["params"]
    st = [s for s in d["stones"] if s.get("part") == e["name"]]
    if len(st) != p["count"] + 1:
        raise PlanGap(f"{e['name']}: a centre and {p['count']} halo stones, the design has {len(st)}")
    cutters, placed = [], []
    for s in st:
        w = s["size_mm"][0]
        girdle = (0.0, 0.0, H.girdle_z("round", w) + H.proportions("round", w)["girdle"] / 2)
        frame = plan.stone_frame(s["position"], s["direction"], None, girdle)
        cutters.append(seats.place(H.seat_cutter("round", w, w, depth=PLATE, clear_above=1.5), frame))
        placed.append(replace(plan._loose_placement(s, e["name"]), setting=s["setting"]))
    edge = p["od"] - 2 * p["halo_r"] - p["melee"]  # the halo's seats cleared past the disc's edge: no lip is left
    cutters += plan.bright_cuts(st[1:], edge + 0.2)  # 0.1 past it: flush, the lip stood in feathers .03 thick (US 12)
    bd, places = _beads(p, karat)
    bead = plan._bead(bd, plan.BEAD_LIFT * p["melee"])
    level = st[1]["position"][2]
    beads = [seats.place(bead, plan.stone_frame((x, y, level), (0, 0, 1))) for x, y in places]
    return [Part(e["name"], "head", _metal(p), placed, cutters=cutters, retainers=beads,
                 meta={"kind": "eye_halo", "stones": len(placed)})]
