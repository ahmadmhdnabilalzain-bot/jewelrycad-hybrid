"""Flower clusters (brief 17): one centre stone and a ring of petal stones of one size, each in a revolved seat cup,
held by shared ball prongs, on a flat-bottomed head sunk into the band; a blind teardrop pocket in each shoulder.

Every ratio is the designer file of this head (analysis/pairs/rg180.md, "Rules"): petals at centre-to-petal = one stone,
six shared prongs at the triple points, six outer prongs at 1.56 x the stone, cups sunk 0.21 into the band top, cup
bore 0.41 x the stone, pockets 0.5 deep and never through (the band keeps 1.0 under them). Gauges and prong heights
come from engine/seat_rules.py through cad.heads.

Frame of the head: the band's top at the head is z = 0 of the head, +z the table normal, x round the finger.
Units mm.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

from cad import contour as K
from cad import heads as H
from cad.reading_heads import HeadContext, HeadDesign
from cad.types import Part, PlanGap, StonePlacement

FLOWER = "head.flower_cluster"
PETALS = 6                  # round petals round one round centre touch their neighbours at exactly six
CUP_HEIGHT = 1.22           # rg180 cup height
CUP_SINK = 0.21             # cups and prongs sink this far into the band top
OUTER_PRONG_R = 1.27        # an outer claw stands here, x the stone: upright, close beside its two girdles
OUTER_BITE_MM = 0.12        # an outer prong's tip leans this far over the girdles of its two petals
CLAW_TIP = 0.75             # an outer claw's tip, x its leg
CLAW_KNEE = 0.9             # ... x its leg at the knee
CLAW_BASE = 1.25            # ... and at its foot: one taper from the band to the knee
CLAW_WEB = 0.8              # the web behind a claw, x its leg: inside the claw's own outline
STEM_OVER = 0.02            # an inner bead's stem at the girdles: this over the circle the three stones leave
WEB_MM = 0.24               # a claw's inner end stops where the metal between its two seats is this thick
CLAW_ROUND = 80.0           # deg: a claw's lobe, round its petal from the petal's outward line
CLAW_BEND = 1.8             # ... and only its tip bends, from this many leg radii under its crown
PITCH_GAP = 0.05            # metal between two girdles (CONV §3: pitch >= stone + 0.05)
CUP_FUSE = 0.04             # neighbouring cups overlap by this much, so the head is one body
RIM = CUP_HEIGHT - CUP_SINK  # the cup's rim over the band top: the girdles rest on it
POCKET_ARC = (15.0, 30.0)   # the shoulder pockets, degrees from the head (rg180: 150..165 from the bottom)
POCKET_DEPTH = 0.5
POCKET_WIDTH = 1.2          # at its widest
POCKET_FLOOR = 1.0          # the least band left under a pocket
POCKET_WALL = 0.5           # the least band left beside a pocket


def _layout(pitch: float) -> np.ndarray:
    """The seven seat centres (u, v): the centre, then the petals from +u counter-clockwise."""
    a = np.arange(PETALS) * 2 * math.pi / PETALS
    return np.vstack([[0.0, 0.0], pitch * np.c_[np.cos(a), np.sin(a)]])


def _girdle_over_seat(d: float) -> float:
    """A stone's girdle centre over its seat plane."""
    return H.girdle_z("round", d) + H.proportions("round", d)["girdle"] / 2


def design_flower(ctx: HeadContext) -> HeadDesign | None:
    """The flower's element and its stones: the reading's count must be one centre and six petals."""
    from cad.intent import Decision, Element, StoneIntent, _surface
    groups = [(i, g) for i, g in enumerate(ctx.spec.stones) if g.arrangement in ("cluster", "cluster_hex")]
    if len(groups) != 1 or groups[0][1].count != PETALS + 1 or groups[0][1].shape != "round":
        return None  # another flower (more petals, fancy petals): not this head
    i, g = groups[0]
    d = float(ctx.rec.stones[i]["size"]["width"])
    r0, tt = ctx.bandinfo["r0"], ctx.bandinfo["tt"]
    seat_z = r0 + tt + RIM - H.girdle_z("round", d)
    zg = seat_z + _girdle_over_seat(d)
    pitch = d + PITCH_GAP
    stones = [StoneIntent("round", (round(d, 3),), (round(float(u), 4), round(float(v), 4), round(zg, 4)), (0, 0, 1),
                          "prong", "flower_head", i) for u, v in _layout(pitch)]
    outer = OUTER_PRONG_R * d
    prong_d = H.prong_d(d, ctx.karat)
    zt = H.girdle_z("round", d) + H.proportions("round", d)["girdle"]
    top = seat_z - r0 + H.retainer_top(d, zt, prong_d)
    why = "one centre and six petals of one size in seat cups with shared ball prongs (pairs/rg180)"
    el = Element("flower_head", "head", FLOWER, "heads",
                 {"stone": round(d, 3), "pitch": round(pitch, 3), "prong_d": round(prong_d, 3), "rim": RIM,
                  "pockets": bool(ctx.spec.openwork)},
                 None, _surface("cluster"), ["cups bored to the band", "shoulder pockets are blind, never through"],
                 {"layout": Decision(f"1+{PETALS}", "reading", why, "analysis/pairs/rg180.md", photo=g.count)},
                 covers=["head.style"] + (["openwork"] if ctx.spec.openwork else [])
                 + [f"motif:{m}" for m in ctx.spec.motifs if "flower" in m])
    ctx.report.append({"element": "flower_head", "photo": f"a {g.count}-stone flower", "sketch": "-",
                       "intent": f"{g.count} x {d:.2f} round, pitch {pitch:.2f}, top {top:.2f} over the finger", "why": why})
    across = 2 * outer + prong_d
    return HeadDesign([el], stones, top, (across, across))


def _cups(centres: np.ndarray, d: float, rim: float) -> m3d.Manifold:
    """One cup per stone, from CUP_SINK under the band top to the rim, overlapping its neighbours."""
    r = d / 2 + (PITCH_GAP + CUP_FUSE) / 2
    cup = m3d.Manifold.cylinder(rim + CUP_SINK, r, r, K.segments(r)).translate([0.0, 0.0, -CUP_SINK])
    return K.union([cup.translate([float(u), float(v), 0.0]) for u, v in centres])


def _prong(xy, prong_d: float, top: float, tip=None) -> m3d.Manifold:
    """A ball-topped prong standing in the band at `xy`: its ball's crown at `top`, over `tip` when it leans."""
    r = prong_d / 2
    foot = np.asarray(xy, float)
    wide = r if tip is None else CLAW_BASE * r
    base = m3d.Manifold.cylinder(2 * r if tip is None else 0.05, wide, wide, K.segments(wide)).translate(
        [float(foot[0]), float(foot[1]), -CUP_SINK])
    if tip is None:
        head = K.ball(r, (float(foot[0]), float(foot[1]), top - r))
        return head + m3d.Manifold.batch_hull([base, head])
    # a claw: upright and slimming to a knee by the girdle, then its tip bends in over the two petals
    rt = CLAW_TIP * r
    knee = K.ball(CLAW_KNEE * r, (float(foot[0]), float(foot[1]), top - CLAW_BEND * r))
    points = [K.ball(rt, (float(u), float(v), top - rt)) for u, v in np.atleast_2d(tip)]
    return m3d.Manifold.batch_hull([base, knee]) + m3d.Manifold.batch_hull([knee, *points])


def _outer_tips(pitch: float, d: float, prong_d: float) -> list:
    """Where each outer claw ends: a lobe over each of its two petals, CLAW_ROUND from the petal's outward line. One
    ball between the two stood 100 deg round, and with the shared inner beads left each petal open over 165 deg."""
    reach = d / 2 + CLAW_TIP * prong_d / 2 - OUTER_BITE_MM  # a lobe to its petal's centre
    petals = _layout(pitch)[1:]
    out = []
    for k in range(PETALS):
        lobes = []
        for q, turn in ((petals[k], CLAW_ROUND), (petals[(k + 1) % PETALS], -CLAW_ROUND)):
            a = math.atan2(q[1], q[0]) + math.radians(turn)
            lobes.append(np.asarray(q, float) + reach * np.array([math.cos(a), math.sin(a)]))
        out.append(np.array(lobes))
    return out


def _prong_places(pitch: float, d: float) -> list:
    """Six shared prongs at the triple points and six on the outside, between each pair of petals."""
    a = (np.arange(PETALS) + 0.5) * 2 * math.pi / PETALS
    ring = np.c_[np.cos(a), np.sin(a)]
    return [*(pitch / math.sqrt(3) * ring), *(OUTER_PRONG_R * d * ring)]


def _webs(pitch: float, d: float, prong_d: float) -> list:
    """The metal from each outer claw to the two petal cups beside it (rg180's gallery), flush with the cups' rim: a
    lower block stood out as a ledge half way up the claw."""
    r = CLAW_WEB * prong_d / 2
    foot = m3d.Manifold.cylinder(RIM + CUP_SINK, r, r, K.segments(r)).translate([0.0, 0.0, -CUP_SINK])
    petals = _layout(pitch)[1:]
    places = _prong_places(pitch, d)[PETALS:]
    return [m3d.Manifold.batch_hull([foot.translate([float(u), float(v), 0.0])
                                     for u, v in (q, petals[k], petals[(k + 1) % PETALS])])
            for k, q in enumerate(places)]


def _fills(pitch: float, d: float) -> list:
    """Solid metal under each shared inner claw, up to the cups' rim, out to the tips of the gap the three cups leave
    there: the claw stopped short of them and a 0.02 pinhole stood at each tip, nothing the pour can fill."""
    cup = d / 2 + (PITCH_GAP + CUP_FUSE) / 2
    tip = pitch / (2 * math.sqrt(3)) - math.sqrt(cup ** 2 - (pitch / 2) ** 2)  # from the triple point
    r = tip + STEM_OVER
    fill = m3d.Manifold.cylinder(RIM + CUP_SINK, r, r, K.segments(r)).translate([0.0, 0.0, -CUP_SINK])
    return [fill.translate([float(u), float(v), 0.0]) for u, v in _prong_places(pitch, d)[:PETALS]]


def _bore_wedges(pitch: float, d: float, top: float) -> list:
    """What no outer claw may hold, up to `top`: the point it would leave between its two seats, thinner than WEB_MM."""
    from_centre = pitch * math.sqrt(3) / 2 + math.sqrt((d / 2 + WEB_MM / 2) ** 2 - (pitch / 2) ** 2)
    box = m3d.Manifold.cube([from_centre, pitch, top + CUP_SINK]).translate([0.0, -pitch / 2, -CUP_SINK])
    return [box.rotate([0.0, 0.0, (k + 0.5) * 360.0 / PETALS]) for k in range(PETALS)]


def _teardrop_pocket(path: dict, side: float) -> m3d.Manifold:
    """The blind pocket of one shoulder, in the ring frame: POCKET_DEPTH into the band's outer face over POCKET_ARC,
    pointed toward the head, round toward the bottom, never leaving less than POCKET_FLOOR or POCKET_WALL."""
    th = np.asarray(path["theta"], float)
    rows = []
    for k, t_deg in enumerate(np.linspace(*POCKET_ARC, 32)):
        q = k / 31.0  # 0 at the point, 1 at the round end
        w, t, r_in = (float(np.interp(t_deg, th, np.asarray(path[c], float))) for c in ("w", "t", "r_in"))
        width = min(POCKET_WIDTH, w - 2 * POCKET_WALL) * math.sin(math.pi / 2 * min(1.0, q / 0.65) ** 0.9)
        if q > 0.65:
            width *= math.sqrt(max(1.0 - ((q - 0.65) / 0.35) ** 2, 0.0))
        half = max(width, 0.02) / 2
        r_out = r_in + t
        floor = max(r_out - POCKET_DEPTH, r_in + POCKET_FLOOR)
        a = math.radians(side * t_deg)
        e_r = np.array([math.sin(a), 0.0, math.cos(a)])
        rows.append([e_r * floor + [0, -half, 0], e_r * floor + [0, half, 0],
                     e_r * (r_out + 1.0) + [0, half, 0], e_r * (r_out + 1.0) + [0, -half, 0]])
    V = np.asarray(rows, float)
    return m3d.Manifold.batch_boolean(
        [m3d.Manifold.hull_points(np.vstack([V[k], V[k + 1]]).tolist()) for k in range(len(V) - 1)], m3d.OpType.Add)


def build_flower(d: dict, e: dict, karat: int) -> list[Part]:
    """The head on the band: cups and prongs (metal), a seat per stone (cutters), pockets in the shoulders."""
    from cad import plan
    st = [s for s in d["stones"] if s.get("part") == e["name"]]
    if len(st) != PETALS + 1:
        raise PlanGap(f"{e['name']}: a flower head holds {PETALS + 1} stones, the design has {len(st)}")
    p = e["params"]
    dia, pitch, pd, rim = (float(p[k]) for k in ("stone", "pitch", "prong_d", "rim"))
    seat_z = rim - H.girdle_z("round", dia)
    base = float(st[0]["position"][2]) - _girdle_over_seat(dia) - seat_z  # the band top at the head
    centres = np.array([s["position"][:2] for s in st], float)
    under = seat_z + H.girdle_z("round", dia) + H.proportions("round", dia)["girdle"]  # the girdle's top
    top = seat_z + H.retainer_top(dia, under - seat_z, pd)
    stock = top - under - H.proportions("round", dia)["crown"]  # over the table: the setter pushes it over and cuts it
    up = [0.0, 0.0, base]
    metal = _cups(centres, dia, rim).translate(up)
    places = _prong_places(pitch, dia)
    tips = [None] * PETALS + list(_outer_tips(pitch, dia, pd))
    prongs = [_prong(xy, pd, top, tip).translate(up) for xy, tip in zip(places, tips)]
    seat = H.seat_cutter("round", dia, dia, depth=seat_z + CUP_SINK + 0.3, hole_ratio=H.HEAD_RULES["cup_hole_ratio"])
    cuts = [seat.translate([float(u), float(v), seat_z]).translate(up) for u, v in centres]
    stones = [StonePlacement("round", (dia,), tuple(s["position"]), (0.0, 0.0, 1.0), "cluster", None,
                             s.get("material", "diamond"), e["name"]) for s in st]
    # the prongs join the metal before the seats are cut: each seat notches them to the stone's own outline
    wedges = _bore_wedges(pitch, dia, under + 0.05)
    prongs[PETALS:] = [c - w.translate(up) for c, w in zip(prongs[PETALS:], wedges)]
    slit = m3d.Manifold.cube([pitch, pitch, under + 0.05 - rim], True).translate([0.0, 0.0, (under + 0.05 + rim) / 2])
    stem = pitch / math.sqrt(3) - dia / 2 + STEM_OVER
    core = m3d.Manifold.cylinder(under + 0.05 + CUP_SINK, stem, stem, K.segments(stem)).translate([0.0, 0.0, -CUP_SINK])
    prongs[:PETALS] = [b - (slit.translate([float(u), float(v), 0.0]) - core.translate([float(u), float(v), 0.0])).translate(up)
                       for b, (u, v) in zip(prongs[:PETALS], places)]
    head = Part(e["name"], "head", K.union([metal, *prongs, *(w.translate(up) for w in [*_webs(pitch, dia, pd), *_fills(pitch, dia)])]), stones, cutters=cuts,
                meta={"kind": "flower_cluster", "stones": len(stones), "prongs": len(prongs), "prong_d": pd,
                      "stock_mm": round(stock, 2)})
    parts = [head]
    if p.get("pockets"):
        shank = next(x for x in d["elements"] if x["name"] == "shank")
        path = plan._head_end(shank["path"], shank["params"])
        parts.append(Part(f"{e['name']}_pockets", "gallery", m3d.Manifold(),
                          cutters=[_teardrop_pocket(path, side) for side in (1.0, -1.0)],
                          meta={"kind": "shoulder_pockets", "depth": POCKET_DEPTH}))
    return parts
