"""Old path, not for the workbench: each head is one training piece at its own size (agent/METHOD.md section 4).

Openwork motif heads (brief 17): the four-point star, the double wire loop, the mirrored scrolls and the ginkgo
leaf under a cluster. Each is drawn as the motif itself (windows, loops, curls, veins), set with the reading's stones
by cad.heads and sunk into what carries it.

Proportions are the designer files' (analysis/pairs/rg154.md, rg190.md, rg230.md, rg193.md); stone seats, claws,
bezels and cluster beads are cad.heads'; wires and scroll curves are cad.ornaments'.

Frame of a head: z = 0 is the top of what carries it (the band's top at the head, or a plate's face), +z the table
normal, x round the finger, y along it. Units mm.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

from cad import contour as K
from cad import heads as H
from cad import ornaments as O
from cad.reading_heads import HeadContext, HeadDesign
from cad.types import Part, PlanGap

STAR = "head.motif.four_point_star"
LOOPS = "head.motif.double_loop"
SCROLLS = "head.motif.scroll"
GINKGO = "head.motif.ginkgo"

SINK = 0.3          # a post, collet or tube reaches this far into what carries it
REFINE_MM = 0.25    # longest edge before a flat motif is curved

# rg154: a claw-set centre on a collet, four kite petals each with a rhombus window, rising to their tips
STAR_PETAL = {"root": 0.7, "tip": 5.0, "widest": 0.55, "width": 3.4, "wall": 0.75, "thick": 0.85,
              "lift": 1.2,     # the tips stand this much over the roots
              "clear": 0.35}   # the roots' underside over the band: the band's pave runs under the petals (rg154)
STAR_COLLET_R = 1.3            # reaches both wires of a split shank, between which the centre stands
STAR_GIRDLE_OVER_PETAL = 0.7   # the centre's girdle over the petals' underside at the root

# rg190: two round-wire oval loops from under the bezel, standing up in one plane and crossing (statement wire 1.07)
LOOP_WIRE = 1.05
LOOP_RISE_DEG = 40.0          # the loops' plane over the band's top
LOOP_ROOT_Z = -0.1            # their shared root, under the stone's pavilion
LOOP_SPECS = ((5.6, 4.0, 110.0), (4.4, 3.2, 62.0))  # length, width, direction from +x (deg)

# rg230: C-scrolls with ball ends mirrored either side of the bezel, lying on the band (wire 0.57-0.67)
SCROLL_WIRE = 0.6
SCROLL_BALL = 0.9
SCROLL_SINK = 0.15
SCROLL_SPECS = (  # where the tail starts (x, y), direction from there to the curl's eye (deg), radius, turn sense
    ((0.7, 0.15), 40.0, 1.7, -1),
    ((2.6, 0.0), -35.0, 1.55, 1),
)

# rg193: a ginkgo fan (notched margin, flaring sides, veins from the stalk) cupped under a 1 + 6 cluster
GINKGO_LEAF = {"radius": 6.2, "half_deg": 62.0, "flare": 0.8, "notch": 0.2, "notch_deg": 8.0, "wave": 0.025,
               "veins_deg": (-46.0, -28.0, -10.0, 0.0, 10.0, 28.0, 46.0), "rim": 0.8, "vein": 0.6, "lift": 1.2,
               "stalk": 1.3, "over_base": 0.9, "post_d": 2.0}
CLUSTER_PITCH_GAP = 0.05   # metal between girdles (CONV §3: pitch >= stone + 0.05)
CLUSTER_PETALS = 6


# --- shared pieces ----------------------------------------------------------------------------------------------

def _solid(part: Part) -> m3d.Manifold:
    """An ornament's exact shape as a mesh solid."""
    from cad.plan import robust_manifold
    return robust_manifold(part.shape)


def _cylinder(r: float, z0: float, z1: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(z1 - z0, r, r, K.segments(r)).translate([0.0, 0.0, z0])


def _cup(shape: m3d.Manifold, centre: tuple, radius: float, lift: float) -> m3d.Manifold:
    """A flat motif curved up: z rises by `lift` at `radius` from `centre` (x, y), with the distance squared."""
    def rise(v):
        v = np.array(v)
        v[:, 2] += lift * ((v[:, 0] - centre[0]) ** 2 + (v[:, 1] - centre[1]) ** 2) / radius ** 2
        return v
    return shape.refine_to_length(REFINE_MM).warp_batch(rise)


def _bezel(stone_d: float, base: float, karat: int) -> Part:
    """The tube bezel at the head's middle, its foot sunk into the carrier."""
    head = H.bezel_head("round", stone_d, stone_d, karat=karat)
    frame = np.eye(4)
    frame[2, 3] = base - SINK - head.meta["bottom"]
    return H.place(head, frame)


def _raised(part: Part, z: float) -> Part:
    frame = np.eye(4)
    frame[2, 3] = z
    return H.place(part, frame)


def _named(part: Part, name: str, extra: list = ()) -> Part:
    """The stone's head from cad.heads with the motif's metal joined to it, under the element's name."""
    shape = K.union([part.shape, *extra])
    for s in part.stones:
        s.part = name
    return Part(name, "head", shape, part.stones, cutters=part.cutters, meta=part.meta)


# --- what the designers share -----------------------------------------------------------------------------------

def _single_stone(ctx: HeadContext, setting: str) -> tuple[int, float] | None:
    """(group index, width) of the one round stone in `setting` the head holds; None when the reading has no such
    stone, or other stones this head would not place."""
    if len(ctx.spec.stones) != 1:
        return None
    g = ctx.spec.stones[0]
    if g.arrangement != "single" or g.count != 1 or g.shape != "round" or g.setting != setting:
        return None
    return 0, float(ctx.rec.stones[0]["size"]["width"])


def _base(ctx: HeadContext) -> tuple[float, float]:
    """(the carrier's top over the frame's origin, the radius a lying motif bends to; 0 on a flat carrier)."""
    r0, tt = ctx.bandinfo["r0"], ctx.bandinfo["tt"]
    return r0 + tt, (r0 + tt) if r0 > 0 else 0.0


def _design(ctx: HeadContext, template: str, motif: str, techniques: tuple, stones: list, top: float,
            footprint: tuple, params: dict, why: str, source: str) -> HeadDesign:
    """The head's one element, claiming what the reading names and this head builds, and its report line."""
    from cad.intent import Decision, Element, _surface
    covers = ["head.style", f"motif:{motif}"] + [f"technique:{t}" for t in ctx.spec.techniques if t in techniques]
    if ctx.spec.openwork:
        covers.append("openwork")
    if ctx.spec.head.gallery == "gallery.open":  # every motif here stands open under or round its stones
        covers.append("head.gallery")
    element = Element("motif_head", "head", template, "heads", params, None, _surface("motif"),
                      ["the motif is open through", "the carrier is joined under the stone"],
                      {"motif": Decision(motif, "reading", why, source)}, covers=covers)
    sizes = ", ".join(f"{s.size_mm[0]:.2f}" for s in stones)
    ctx.report.append({"element": "motif_head", "photo": motif, "sketch": "-",
                       "intent": f"{why}; stones {sizes}, top {top:.2f} over the finger", "why": source})
    return HeadDesign([element], stones, top, footprint)


def _intent_stones(part: Part, group: int, setting: str) -> list:
    from cad.intent import StoneIntent
    return [StoneIntent("round", (round(s.size_mm[0], 3),), tuple(round(float(v), 4) for v in s.position), (0, 0, 1),
                        setting, "motif_head", group) for s in part.stones]


def _stone_count_is(d: dict, e: dict, count: int) -> None:
    found = sum(s.get("part") == e["name"] for s in d["stones"])
    if found != count:
        raise PlanGap(f"{e['name']}: {e['template']} holds {count} stone(s), the design has {found}")


# --- the four-point star (rg154) --------------------------------------------------------------------------------

def _star_centre(stone_d: float, prongs: int, base: float, karat: int) -> Part:
    head = H.claw_head("round", stone_d, stone_d, n_claws=prongs, karat=karat)
    girdle = base + STAR_PETAL["clear"] + STAR_GIRDLE_OVER_PETAL
    return _raised(head, girdle - head.stones[0].position[2])


def _petal() -> m3d.Manifold:
    """One flat kite petal along +x with its rhombus window, underside at z = 0."""
    p = STAR_PETAL
    mid = p["root"] + p["widest"] * (p["tip"] - p["root"])
    stem = 0.35
    kite = m3d.CrossSection([[(p["root"], -stem), (mid, -p["width"] / 2), (p["tip"], 0.0), (mid, p["width"] / 2),
                              (p["root"], stem)]])
    window = kite.offset(-p["wall"], m3d.JoinType.Miter, 4.0)
    return m3d.Manifold.extrude(kite - window, p["thick"])


def design_star(ctx: HeadContext) -> HeadDesign | None:
    """The star and its claw-set centre; the reading's pave stays the band's."""
    centres = [(i, g) for i, g in enumerate(ctx.spec.stones) if g.role == "centre" and g.arrangement == "single"]
    if "custom:four_point_star" not in ctx.spec.motifs or len(centres) != 1 or centres[0][1].shape != "round":
        return None
    i, g = centres[0]
    d = float(ctx.rec.stones[i]["size"]["width"])
    base, _ = _base(ctx)
    prongs = g.prongs or 4
    centre = _star_centre(d, prongs, base, ctx.karat)  # the band rows stop short of it, their ends on arms that meet nothing
    top = centre.stones[0].position[2] + H.proportions("round", d)["crown"] + 0.3 - ctx.bandinfo["r0"]
    span = 2 * STAR_PETAL["tip"]
    return _design(ctx, STAR, "custom:four_point_star", ("openwork.motif_frame",),
                   _intent_stones(centre, i, "prong"), top,
                   # across: the band's pave clears the centre only, as beside any claw head (cad.intent: width + 1.0); the
                   # petals ride over the row
                   (d + 1.0, span), {"stone": round(d, 3), "prongs": prongs, "base": base, "close_row_ends": True},
                   "four kite petals with rhombus windows round a claw-set centre", "analysis/pairs/rg154.md")


def build_star(d: dict, e: dict, karat: int) -> list[Part]:
    _stone_count_is(d, e, 1)
    p = e["params"]
    base = p["base"]
    centre = _star_centre(p["stone"], p["prongs"], base, karat)
    root = base + STAR_PETAL["clear"]
    petals = K.union([_petal().rotate([0.0, 0.0, 90.0 * k]) for k in range(4)])
    petals = _cup(petals, (0.0, 0.0), STAR_PETAL["tip"], STAR_PETAL["lift"]).translate([0.0, 0.0, root])
    collet = _cylinder(STAR_COLLET_R, base - SINK, root + STAR_PETAL["thick"] / 2)
    bore = _cylinder(0.4 * p["stone"] / 2, base - SINK - 0.1, centre.stones[0].position[2])
    # the petals run in under the stone: its seat (the head's cutter) clears them
    return [_named(centre, e["name"], [petals, collet - bore])]


# --- the double loop (rg190) ------------------------------------------------------------------------------------

def _loop_path(length: float, width: float, heading: float) -> np.ndarray:
    """An oval loop's centre line, closed, through the root over the bezel's axis (its first point), pointing along
    `heading`, in the loops' rising plane; z from the carrier's top."""
    t = np.linspace(0.0, 2 * math.pi, 48, endpoint=False)
    along, across = length / 2 * (1 - np.cos(t)), width / 2 * np.sin(t)
    h, a = math.radians(heading), math.radians(LOOP_RISE_DEG)
    x = along * math.cos(h) - across * math.sin(h)
    y = along * math.sin(h) + across * math.cos(h)
    return np.c_[x, y * math.cos(a), LOOP_ROOT_Z + y * math.sin(a)]


def design_loops(ctx: HeadContext) -> HeadDesign | None:
    stone = _single_stone(ctx, "bezel")
    if stone is None or "custom:double_loop" not in ctx.spec.motifs:
        return None
    i, d = stone
    base, _ = _base(ctx)
    bezel = _bezel(d, base, ctx.karat)
    paths = [_loop_path(*s) for s in LOOP_SPECS]
    top = base + max(float(q[:, 2].max()) for q in paths) + LOOP_WIRE / 2 - ctx.bandinfo["r0"]
    every = np.vstack(paths)
    across = float(np.ptp(every[:, 0])) + LOOP_WIRE
    along = 2 * float(np.abs(every[:, 1]).max()) + LOOP_WIRE
    return _design(ctx, LOOPS, "custom:double_loop", ("twisted_wire.round_wire_loop", "setting.bezel_tube"),
                   _intent_stones(bezel, i, "bezel"), top, (across, along), {"stone": round(d, 3), "base": base},
                   "two crossing round-wire loops standing off a tube bezel", "analysis/pairs/rg190.md")


def build_loops(d: dict, e: dict, karat: int) -> list[Part]:
    _stone_count_is(d, e, 1)
    base = e["params"]["base"]
    loops = [_solid(O.wire(_loop_path(*spec) + [0.0, 0.0, base], LOOP_WIRE, closed=True, name=f"{e['name']}_loop"))
             for spec in LOOP_SPECS]
    return [_named(_bezel(e["params"]["stone"], base, karat), e["name"], loops)]


# --- the mirrored scrolls (rg230) -------------------------------------------------------------------------------

def _scroll_path(tail: tuple, heading: float, r0: float, sense: int) -> np.ndarray:
    """A C-scroll in the XY plane that starts at `tail` and curls round an eye `r0` away along `heading`."""
    spiral, _ = O.scroll_curve(r0, SCROLL_WIRE)
    spiral = spiral * [1.0, sense, 1.0]
    a = math.radians(heading)
    eye = np.array([tail[0] + r0 * math.cos(a), tail[1] + r0 * math.sin(a), 0.0])
    back = a + math.pi  # from the eye the tail lies the other way
    turn = np.array([[math.cos(back), -math.sin(back), 0.0], [math.sin(back), math.cos(back), 0.0], [0.0, 0.0, 1.0]])
    return spiral @ turn.T + eye


def _scroll_paths() -> list[np.ndarray]:
    """The right side's scrolls and their mirror images."""
    right = [_scroll_path(*s) for s in SCROLL_SPECS]
    return right + [q * [-1.0, 1.0, 1.0] for q in right]


def design_scrolls(ctx: HeadContext) -> HeadDesign | None:
    stone = _single_stone(ctx, "bezel")
    if stone is None or "motif.scroll" not in ctx.spec.motifs:
        return None
    i, d = stone
    base, radius = _base(ctx)
    bezel = _bezel(d, base, ctx.karat)
    every = np.vstack(_scroll_paths())
    top = bezel.stones[0].position[2] + H.proportions("round", d)["crown"] - ctx.bandinfo["r0"]
    footprint = (float(np.ptp(every[:, 0])) + SCROLL_BALL, float(np.ptp(every[:, 1])) + SCROLL_BALL)
    return _design(ctx, SCROLLS, "motif.scroll", ("twisted_wire.round_wire_loop", "setting.bezel_tube"),
                   _intent_stones(bezel, i, "bezel"), top, footprint,
                   {"stone": round(d, 3), "base": base, "bend_r": radius},
                   "ball-ended C-scrolls mirrored either side of a tube bezel", "analysis/pairs/rg230.md")


def build_scrolls(d: dict, e: dict, karat: int) -> list[Part]:
    _stone_count_is(d, e, 1)
    p = e["params"]
    z = SCROLL_WIRE / 2 - SCROLL_SINK
    pieces = []
    for path in _scroll_paths():
        path = path + [0.0, 0.0, z]
        pieces.append(_solid(O.wire(path, SCROLL_WIRE, step=0.1, name=f"{e['name']}_scroll")))
        pieces.append(K.ball(SCROLL_WIRE / 2, path[0]))
        pieces.append(K.ball(SCROLL_BALL / 2, path[-1]))
    curls = K.union(pieces)
    if p["bend_r"]:  # lay the curls round the finger, on the band's top
        curls = O.bend(curls.refine_to_length(REFINE_MM), p["bend_r"])
    else:
        curls = curls.translate([0.0, 0.0, p["base"]])
    return [_named(_bezel(p["stone"], p["base"], karat), e["name"], [curls])]


# --- the ginkgo leaf (rg193) ------------------------------------------------------------------------------------

def _fan_point(r, deg, stalk_y: float) -> np.ndarray:
    """Points of the fan's flat frame: `r` from the stalk at angle `deg` from +y."""
    a = np.radians(deg)
    r = np.broadcast_to(r, np.shape(a))
    return np.stack([r * np.sin(a), stalk_y + r * np.cos(a), np.zeros(np.shape(a))], axis=-1)


def _ray(deg: float, stalk_y: float) -> np.ndarray:
    """A vein (or a side edge) from the stalk to the margin, flaring as a ginkgo's do."""
    g = GINKGO_LEAF
    r = np.linspace(0.0, _margin_r(deg), 24)
    return _fan_point(r, deg * (r / g["radius"]) ** g["flare"], stalk_y)


def _margin_r(deg):
    """The fan's outer margin: a notch in the middle and a shallow wave."""
    g = GINKGO_LEAF
    notch = g["notch"] * np.exp(-(np.asarray(deg, float) / g["notch_deg"]) ** 2)
    wave = g["wave"] * (1 - np.cos(np.asarray(deg, float) * 2 * math.pi / 21.0))
    return g["radius"] * (1.0 - notch - wave)


def _margin(stalk_y: float) -> np.ndarray:
    g = GINKGO_LEAF
    deg = np.linspace(-g["half_deg"], g["half_deg"], 90)
    r = _margin_r(deg)
    return _fan_point(r, deg * (r / g["radius"]) ** g["flare"], stalk_y)


def _leaf(name: str) -> m3d.Manifold:
    """The cupped openwork leaf, stalk at (0, -radius/2), its middle at the origin, z = 0 at the stalk."""
    g = GINKGO_LEAF
    stalk_y = -g["radius"] / 2
    rims = [_margin(stalk_y)] + [_ray(sgn * g["half_deg"], stalk_y) for sgn in (-1, 1)]
    veins = [_ray(deg, stalk_y) for deg in g["veins_deg"]]
    stalk = np.array([[0.0, stalk_y, 0.0], [0.15, stalk_y - 0.55 * g["stalk"], 0.0], [0.55, stalk_y - g["stalk"], 0.0]])
    pieces = []
    for path, d in [(q, g["rim"]) for q in rims + [stalk]] + [(q, g["vein"]) for q in veins]:
        pieces.append(_solid(O.wire(path, d, name=f"{name}_wire")))
        pieces += [K.ball(d / 2, path[0]), K.ball(d / 2, path[-1])]
    return _cup(K.union(pieces), (0.0, stalk_y), g["radius"], g["lift"])


def _cluster(stone_d: float, base: float, karat: int) -> Part:
    """The 1 + 6 cluster lying on the leaf's middle."""
    pitch = stone_d + CLUSTER_PITCH_GAP
    angles = np.arange(CLUSTER_PETALS) * 2 * math.pi / CLUSTER_PETALS
    places = [(0.0, 0.0)] + [(pitch * math.cos(a), pitch * math.sin(a)) for a in angles]
    head = H.cluster_head([{"shape": "round", "W": stone_d, "x": x, "y": y} for x, y in places], karat=karat)
    g = GINKGO_LEAF
    leaf_top = base + g["over_base"] + g["lift"] / 4 + g["vein"] / 2  # the leaf's face at its middle
    return _raised(head, leaf_top + H.HEAD_RULES["plate"] - 0.2)


def design_ginkgo(ctx: HeadContext) -> HeadDesign | None:
    if "motif.ginkgo" not in ctx.spec.motifs or len(ctx.spec.stones) != 1:
        return None
    g = ctx.spec.stones[0]
    if g.arrangement not in ("cluster", "cluster_hex") or g.count != CLUSTER_PETALS + 1 or g.shape != "round":
        return None
    d = float(ctx.rec.stones[0]["size"]["width"])
    base, _ = _base(ctx)
    cluster = _cluster(d, base, ctx.karat)
    top = cluster.stones[0].position[2] + H.proportions("round", d)["crown"] + 0.2 - ctx.bandinfo["r0"]
    leaf = GINKGO_LEAF
    across = 2 * leaf["radius"] * math.sin(math.radians(leaf["half_deg"])) + leaf["rim"]
    along = leaf["radius"] + leaf["stalk"] + leaf["rim"]
    return _design(ctx, GINKGO, "motif.ginkgo", ("openwork.motif_frame",), _intent_stones(cluster, 0, "prong"), top,
                   (across, along), {"stone": round(d, 3), "base": base},
                   "a veined ginkgo fan cupped under a 1+6 cluster, on a short post", "analysis/pairs/rg193.md")


def build_ginkgo(d: dict, e: dict, karat: int) -> list[Part]:
    _stone_count_is(d, e, CLUSTER_PETALS + 1)
    g = GINKGO_LEAF
    base = e["params"]["base"]
    leaf = _leaf(e["name"]).translate([0.0, 0.0, base + g["over_base"]])
    post = _cylinder(g["post_d"] / 2, base - SINK, base + g["over_base"] + g["lift"] / 4)
    return [_named(_cluster(e["params"]["stone"], base, karat), e["name"], [leaf, post])]
