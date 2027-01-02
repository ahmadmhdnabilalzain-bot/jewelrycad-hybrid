"""Built for one photo's ring (rg154), not a ring style: do not pick it for a new ring.

The split band with a star frame (brief 16; training pair rg154): a closed flat band with a bead-set row, a second
strip that parts from it at the back and climbs one side to the centre stone, and three open rhombus leaves round a
claw head (the fourth quarter is the strip's).

The motif is drawn flat at the US 7 finger (arc mm from the head, mm along the finger), scales with the finger hole and
is wrapped onto it. The reading gives the claw count and the stone counts.
Sources: analysis/pairs/rg154.md (band 1.0 thick, leaves 4.1 x 4.8 with centres 2.96 from the stone, row pitch = stone
+ 0.05), its positions traced on the training photo rg154.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

from cad import contour as K
from cad import heads as H
from cad import plan as P
from cad import shank_loop as SL
from cad import shanks as SH
from cad.shank_designs import Context, Design
from cad.types import Part, PlanGap

TEMPLATE_PREFIX = "shank.star"
MOTIF = "custom:four_point_star"

REF_ID_MM = 17.32          # the US 7 finger hole the layout is drawn at
BAND_T = 1.1               # pairs/rg154: 1.0; 0.1 over the shank floor, the row's seats open through it
ROW_WALL = 0.35            # the row band is its stone plus this (pairs/rg154: 1.2 on a 0.9 stone)
ROW_MIN_W = 1.3
STRIP_W = 1.15             # the second strip (CONVENTIONS §4: no band wall under 1.0)
STRIP_INSET = 0.02         # the strip's bore stands this far inside the band's where the two are one: no shared faces
STRIP_PART_DEG = 115.0     # the strip leaves the band's centre line this far round from the head
STONE_Y = -1.0             # the centre stone's place along the finger (photo rg154: under the row)
ROW_OVER_STONE = 2.4       # the row's centre line this far along the finger from the centre stone
ROW_GAP = 0.12             # metal between two row girdles (cad.plan.STONE_GAP_MM 0.1)
GIRDLE_SINK = 0.12         # a row girdle's middle under the band's top
LEAF_LIFT = 0.45           # a leaf's underside over the finger: it overlaps the row band's top
LEAF_T = 1.0
SEAT_PLANE = 1.55          # the centre seat plane over the finger: level with the leaves' top, the stone over them
FOOT_SINK = 0.05           # half the gap the head's basket is checked against the finger by
# a leaf as (distance from the stone, half width): blunt ends under the head and at the point, and its window
LEAF = ((0.55, 0.3), (2.75, 1.97), (5.36, 0.08))
WINDOW = ((1.35, 0.0), (2.15, 0.87), (3.35, 0.0))
LEAF_DEG = (90.0, 0.0, -90.0)  # toward +y, along the band, toward -y; the strip comes in from 180


def matches(spec) -> bool:
    sh, head = spec.shank, spec.head
    roles = sorted((g.role, g.setting) for g in spec.stones)
    return bool(sh and head and sh.style == "shank.split" and head.style == "head.none_openwork"
                and MOTIF in spec.motifs and roles == [("accent", "pave"), ("centre", "prong")])


def _scale(id_mm: float) -> float:
    return id_mm / REF_ID_MM


def _half_width(profile: tuple, d: float) -> float:
    return float(np.interp(d, [p[0] for p in profile], [p[1] for p in profile]))


def _row_width(stone: float) -> float:
    return round(max(ROW_MIN_W, stone + ROW_WALL), 3)


def row_arcs(count: int, stone: float, k: float) -> list[float]:
    """The row stones' arc positions from the head: one in the top leaf's window, the rest in two equal runs clear of
    that leaf."""
    if count % 2 != 1:
        raise PlanGap(f"shank.star: the row has one stone in the leaf window and two equal runs, not {count} stones")
    first = k * _half_width(LEAF, ROW_OVER_STONE) + stone / 2 + 0.1
    run = [first + i * (stone + ROW_GAP) for i in range(count // 2)]
    return [-x for x in reversed(run)] + [0.0] + run


def design(ctx: Context) -> Design:
    from cad.intent import Element, StoneIntent, stone_dims
    spec, rec, id_mm = ctx.spec, ctx.rec, ctx.id_mm
    r0, k = id_mm / 2, _scale(id_mm)
    groups = {g.role: (i, g) for i, g in enumerate(spec.stones)}
    (ci, centre), (ri, row) = groups["centre"], groups["accent"]
    cw = stone_dims(rec, ci, centre)[1]
    rw = stone_dims(rec, ri, row)[1]
    claws = int(centre.prongs or 4)
    y_stone, y_row = STONE_Y * k, (STONE_Y + ROW_OVER_STONE) * k
    band_w = _row_width(rw)
    head = _centre_head(centre.shape, cw, claws, id_mm, ctx.karat, y_stone)
    seat = head.stones[0]
    stones = [StoneIntent(centre.shape, (cw,), tuple(np.round(seat.position, 4).tolist()), (0.0, 0.0, 1.0), "prong",
                          "star_head", ci)]
    r = r0 + BAND_T - GIRDLE_SINK
    for x in row_arcs(int(row.count), rw, k):
        a = x / r  # at the stones' own radius: measured at the finger they stood 1.13x too far apart
        stones.append(StoneIntent(row.shape, (rw,), (round(r * math.sin(a), 4), round(y_row, 4), round(r * math.cos(a), 4)),
                                  (round(math.sin(a), 6), 0.0, round(math.cos(a), 6)), "pave", "shank", ri))
    soft = {"edges": "soft", "edge_radius": SL.EDGE}
    elements = [
        Element("shank", "shank", "shank.star.band", "shanks", {"w": band_w, "t": BAND_T, "y": round(y_row, 4)},
                surface=soft, covers=["shank.style", "shank.profile", "technique:pave.bead_set"]),
        Element("strand", "shank", "shank.star.strand", "shanks",
                {"w": STRIP_W, "t": BAND_T, "y_row": round(y_row, 4), "y_stone": round(y_stone, 4)},
                surface=soft, covers=["shank.open"]),
        Element("star", "ornament", "shank.star.leaves", "ornaments", {"y": round(y_stone, 4), "t": LEAF_T},
                surface=soft, covers=["head.style", "openwork", "technique:openwork.motif_frame", f"motif:{MOTIF}"]),
        Element("star_head", "setting", "shank.star.head", "heads",
                {"shape": centre.shape, "stone": cw, "claws": claws, "y": round(y_stone, 4)}, surface=soft),
    ]
    ctx.report.append({"element": "star", "photo": "split band under a star of three open rhombus leaves",
                       "sketch": "-", "intent": f"a {band_w} x {BAND_T} band with {int(row.count)} bead-set "
                       f"{rw} mm rounds, a {STRIP_W} strip to a {claws}-claw {cw} mm centre, leaves x{k:.2f}",
                       "why": "cad.shank_star; analysis/pairs/rg154.md"})
    reach = LEAF[-1][0] * k
    return Design(elements, stones, band_w, BAND_T, r0 + SEAT_PLANE + 0.6 * cw,
                  (2 * reach, 2 * max(y_stone + reach, reach - y_stone)))


# --- The build ---------------------------------------------------------------------------------------------------

def _band(r0: float, w: float, t: float, y: float):
    theta = np.arange(0.0, 181.0, 5.0).tolist()
    n = len(theta)
    path = P._closed_loop({"theta": theta, "w": [w] * n, "t": [t] * n, "y": [y] * n, "r_in": [r0] * n})
    return P._tube(path, "flat", SL.EDGE, closed=True)[0]


def _strand(r0: float, w: float, t: float, y_row: float, y_stone: float):
    """The second strip: inside the row band from the bottom to STRIP_PART_DEG, then over to the centre stone, on the
    -x side."""
    th = np.linspace(-math.pi, 0.0, 240)
    part = math.radians(STRIP_PART_DEG)
    y = y_stone + (y_row - y_stone) * SH._smooth(np.abs(th) / part)
    r = r0 + STRIP_INSET
    path = np.c_[r * np.sin(th), y, r * np.cos(th)]
    return SL._sweep(path, SL._flat_section(w, t - 2 * STRIP_INSET), "the second strip")


def _edge_cuts(stones: list[dict], w: float) -> list:
    """The bright cut carried out over both sides of the band, along each row stone. The round cut alone stopped 0.095
    short of the edge and left the band's rounded corner standing as a fin that thin, which no casting holds. The beads
    hold the stone; the band keeps its width, and a rim of (w - stone) / 2 less the seat's fit at the girdle."""
    out = []
    for s in stones:
        d = max(s["size_mm"])
        n = np.asarray(s["direction"], float) / np.linalg.norm(s["direction"])
        y = np.array([0.0, 1.0, 0.0])
        frame = np.c_[np.cross(y, n), y, n, np.asarray(s["position"], float)]      # position: the girdle's top
        half = d / 2 + ROW_GAP / 2 + P.BRIGHT_PAST_MM                              # along the row, as the round cut
        out.append(m3d.Manifold.cube([2 * half, w + 0.02, d]).translate([-half, -(w + 0.02) / 2, 0.0]).transform(frame))
    return out


def _leaf_polygon(profile: tuple, k: float) -> np.ndarray:
    """A rhombus outline from its (distance, half width) profile, along +x, counter-clockwise."""
    low = [(k * d, -k * h) for d, h in profile]
    high = [(k * d, k * h) for d, h in reversed(profile) if h > 0]
    return np.array(low + high)


def _leaves(r0: float, y_stone: float, k: float):
    flat = []
    frame = m3d.CrossSection([_leaf_polygon(LEAF, k).tolist()]) - m3d.CrossSection([_leaf_polygon(WINDOW, k).tolist()])
    for deg in LEAF_DEG:
        flat.append(frame.rotate(deg).translate([0.0, y_stone]).extrude(LEAF_T))
    plate = K.union(flat).refine_to_length(0.25)
    r_in = r0 + LEAF_LIFT

    def wrap(v):
        x, y, z = v
        a = x / r_in
        return ((r_in + z) * math.sin(a), y, (r_in + z) * math.cos(a))

    return plate.warp(wrap)


def _centre_head(shape: str, w: float, claws: int, id_mm: float, karat: int, y: float) -> Part:
    """cad.heads' claw head on the stone axis, its seat plane SEAT_PLANE over the finger."""
    part = H.claw_head(shape, w, w, n_claws=claws, karat=karat, name="star_head")
    if SEAT_PLANE + part.meta["basket_z"] < FOOT_SINK * 2:
        raise PlanGap(f"shank.star: a {w} mm stone's basket reaches {-part.meta['basket_z']:.2f} under its seat, "
                      f"past the finger ({SEAT_PLANE} under it)")
    M = np.eye(4)
    M[1, 3], M[2, 3] = y, id_mm / 2 + SEAT_PLANE
    return H.place(part, M)


def build(d: dict, e: dict, karat: int) -> list[Part]:
    id_mm = float(d["id_mm"])
    r0, p = id_mm / 2, e["params"]
    if e["template"] == "shank.star.band":
        solid = _band(r0, float(p["w"]), float(p["t"]), float(p["y"]))
        stones = P._stones_of(d, e["name"])
        cutters, _, placed = P.seat_stones(stones, e["name"], karat)
        cutters += P.bright_cuts(stones, ROW_GAP)
        # off the band's own solid, not as a cutter: a cutter would shave the leaf leaning on the band to a feather
        for cut in _edge_cuts(stones, float(p["w"])):
            solid -= cut
        return [Part(e["name"], "shank", solid, placed, cutters=cutters, retainers=SL._row_beads(placed, karat=karat),
                     meta={"row_beads": True})]
    if e["template"] == "shank.star.strand":
        return [Part(e["name"], "shank", _strand(r0, float(p["w"]), float(p["t"]), float(p["y_row"]),
                                                 float(p["y_stone"])))]
    if e["template"] == "shank.star.leaves":
        return [Part(e["name"], "ornament", _leaves(r0, float(p["y"]), _scale(id_mm)))]
    if e["template"] == "shank.star.head":
        return [_centre_head(p["shape"], float(p["stone"]), int(p["claws"]), id_mm, karat, float(p["y"]))]
    raise PlanGap(f"{e['name']}: cad.shank_star builds no {e['template']}")
