"""The eye head (brief 17, ring008): a split band whose two wires frame a navette "eye", and inside it a low dome of
pave on a diamond grid, tied to the frame at its four tips, open to the finger between and under the stones.

The layout is the designer file of this head (analysis/pairs/ring008.md): the wires part about 30 degrees either side of
the head, the eye is about half the finger wide, the field is a square grid turned 45 degrees and see-through windows
stay between it and the frame. The designer file holds pins without stones; the reading names a pave field of seats, so
each grid place holds a stone in a library seat with shared beads (cad.plan.seat_stones).

Frame of the field: x along the finger's circumference, y along the finger, h the height over the base surface (the
bore of a ring, or the face of a flat plate when there is no finger, r0 = 0). Units mm.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

from cad.reading_heads import HeadContext, HeadDesign
from cad.types import Part, PlanGap

EYE = "head.eye_pave"
EYE_MOTIF = "custom:eye"
FORK_DEG = 30.0        # the wires meet again this far from the head (ring008: +-31 deg, on the band's 5 deg samples)
RAIL_W = 1.1           # each wire of the frame, seen from the top (ring008: 0.9-1.0; never under the shank floor)
GRID_GAP = 0.05        # pave pitch = stone + 0.05 (CONV §3)
BEAD_BITE_MM = 0.14      # over the girdle: on the dome's down slope a 0.1 bite left 162 deg bare (limit 150)
FIELD_WALL = 0.37      # metal round the outer stones: the seat cut reaches 0.064 in, and 0.3 left a 0.236 web
TIE_W = 0.8            # a tie bar from a tip of the field to the frame
TIE_REACH = 0.2        # the see-through gap the two side ties bridge
TIE_OVERLAP = 0.3      # a tie starts this far inside the field
DOME_DROP = 0.5        # the field's top falls this much from its middle to its tips
SEAT_DROP = 0.15       # a girdle under the field's top, x the stone (cad.intent.PAVE_SEAT_DROP)
MESH_MM = 0.3          # the field's facets before and after it is bent round the finger
SLIVER_MM = 0.002      # bending leaves slivers this thin: collapsed, so the STL stays one body


def _grid(count: int) -> int:
    """The stones per side of the diamond grid; 0 when the count is not a square."""
    k = math.isqrt(count)
    return k if k * k == count else 0


def _places(k: int, pitch: float) -> list:
    """(x, y) of the k x k grid turned 45 degrees."""
    s = pitch / math.sqrt(2)
    return [(s * (i - j), s * (i + j - (k - 1))) for i in range(k) for j in range(k)]


def _bead_places(k: int, pitch: float) -> list:
    """(x, y) of the beads: the (k + 1) x (k + 1) grid between the stones, so each stone is held by four and an
    inner bead is shared by four."""
    s = pitch / math.sqrt(2)
    return [(s * (i - j), s * (i + j - k)) for i in range(k + 1) for j in range(k + 1)]


def _tip(k: int, pitch: float, d: float) -> float:
    """From the field's middle to each of its four (cut off) tips."""
    return (k - 1) * pitch / math.sqrt(2) + d / 2 + FIELD_WALL


def _top(x: float, y: float, height: float, tip: float) -> float:
    """The field's top over its base surface: a low dome."""
    return height - DOME_DROP * (x * x + y * y) / tip ** 2


def _on_base(x: float, y: float, h: float, r0: float, radius: float) -> np.ndarray:
    """A point of the field's frame in the piece: bent round the finger (arc length x at `radius`), or flat."""
    if r0 <= 0.0:
        return np.array([x, y, h])
    a = x / radius
    return np.array([math.sin(a) * (r0 + h), y, math.cos(a) * (r0 + h)])


def _normal(x: float, y: float, p: dict) -> np.ndarray:
    """The dome's outward normal at (x, y), from the piece's surface itself."""
    def at(u, v):
        return _on_base(u, v, _top(u, v, p["height"], p["tip"]), p["r0"], p["r0"] + p["height"])
    e = 1e-4
    n = np.cross(at(x + e, y) - at(x - e, y), at(x, y + e) - at(x, y - e))
    return n / np.linalg.norm(n)


def _girdle(x: float, y: float, p: dict) -> np.ndarray:
    """Where a girdle centre lies at (x, y): SEAT_DROP x the stone under the field's top."""
    h = _top(x, y, p["height"], p["tip"]) - SEAT_DROP * p["stone"]
    return _on_base(x, y, h, p["r0"], p["r0"] + p["height"])


def _frame_shape(theta: np.ndarray) -> np.ndarray:
    """1 at the head, 0 from the fork on: how far the two wires have parted (a navette's parabola)."""
    return 1.0 - np.clip(np.abs(theta) / FORK_DEG, 0.0, 1.0) ** 2


def _fit_band(rail_w: float, half: float, band_w: float):
    """The band change the eye needs: the two arms part to +-`half` at the head and meet again at FORK_DEG, and the
    band below the fork keeps its own width (the eye is the only widening)."""
    def fit(elements: list, report: list):
        arms = [e for e in elements if e.name.startswith("arm_")]
        if len(arms) != 2:
            raise PlanGap(f"the eye head: its frame is a band split in two, the design has {len(arms)} arms")
        shank = next(e for e in elements if e.name == "shank")
        theta = np.asarray(shank.path["theta"], float)
        below = np.minimum(np.asarray(shank.path["w"], float), band_w)
        t = np.asarray(shank.path["t"], float)
        ease = 0.5 + 0.5 * np.cos(np.pi * np.clip(np.abs(theta) / 90.0, 0.0, 1.0))  # the sketch's flare, gone
        t = (t[-1] + (t[0] - t[-1]) * ease).round(3).tolist()
        shank.path = {**shank.path, "w": below.round(3).tolist(), "t": t}
        shank.params = {**shank.params, "fork_deg": FORK_DEG}
        open_ = _frame_shape(theta)
        for arm in arms:
            side = math.copysign(1.0, arm.params["offset_at_head"])
            width = np.where(open_ > 0.0, band_w + (rail_w - band_w) * open_, below)
            arm.path = {**arm.path, "y": (side * half * open_).round(3).tolist(),
                        "w": width.round(3).tolist(),
                        "t": t}
            arm.params = {**arm.params, "wire_w": rail_w, "offset_at_head": round(side * half, 3)}
        report.append({"element": "arms", "photo": "the split band frames an eye", "sketch": "-",
                       "intent": f"two {rail_w:.2f} wires {2 * half + rail_w:.2f} wide over the head, meeting at "
                                 f"+-{FORK_DEG:.0f} deg", "why": "pairs/ring008"})
    return fit


def design_eye(ctx: HeadContext) -> HeadDesign | None:
    """The eye's field and its stones, when the reading names an eye and one square pave field."""
    from cad.intent import Decision, Element, StoneIntent, _surface
    fields = [(i, g) for i, g in enumerate(ctx.spec.stones) if g.arrangement == "pave_field"]
    if EYE_MOTIF not in ctx.spec.motifs or len(fields) != 1:
        return None
    i, g = fields[0]
    k = _grid(g.count)
    if not k or g.shape != "round":
        return None
    d = float(ctx.rec.stones[i]["size"]["width"])
    r0, height = ctx.bandinfo["r0"], ctx.bandinfo["tt"]
    pitch = d + GRID_GAP
    tip = _tip(k, pitch, d)
    rail_w = max(RAIL_W, ctx.bandinfo.get("floor", RAIL_W))
    half = tip + TIE_REACH + rail_w / 2
    params = {"stone": round(d, 3), "count": g.count, "r0": r0, "height": round(height, 3), "tip": round(tip, 3),
              "half": round(half, 3)}
    stones = []
    for x, y in _places(k, pitch):
        stones.append(StoneIntent("round", (round(d, 3),), tuple(np.round(_girdle(x, y, params), 4)),
                                  tuple(np.round(_normal(x, y, params), 4)), "pave", "eye_head", i))
    why = f"a {k} x {k} pave grid on a low dome inside the eye the split band frames (pairs/ring008)"
    el = Element("eye_head", "head", EYE, "heads", params, None, _surface("motif"),
                 ["light holes through to the finger under the stones", "four ties to the frame, windows between them"],
                 {"field": Decision(f"{k} x {k}", "reading", why, "analysis/pairs/ring008.md", photo=g.count)},
                 covers=["head.style", f"motif:{EYE_MOTIF}", "openwork", "technique:pave.bead_set"])
    ctx.report.append({"element": "eye_head", "photo": f"an eye with a {g.count}-stone pave field", "sketch": "-",
                       "intent": f"{g.count} x {d:.2f} at pitch {pitch:.2f}, {2 * tip:.2f} from tip to tip", "why": why})
    across = 2 * r0 * math.radians(FORK_DEG) if r0 > 0 else 2 * (tip + FIELD_WALL)
    return HeadDesign([el], stones, height, (across, 2 * (half + rail_w / 2)),
                      fit_band=_fit_band(rail_w, half, ctx.bandinfo.get("wb", 2 * rail_w)) if r0 > 0 else None)


def _outline(p: dict) -> m3d.CrossSection:
    """The field from the top: the diamond with its tips cut, and the four ties (to the frame's wires along the
    finger, to the fork along the circumference; on a flat plate only the plate carries them)."""
    tip, half = p["tip"], p["half"]
    wall = p["stone"] / 2 + FIELD_WALL
    cut = tip - wall + math.sqrt(2) * wall  # |x| + |y| of the diamond's sides: the outer stones keep their wall
    diamond = m3d.CrossSection([[(cut, 0), (0, cut), (-cut, 0), (0, -cut)]]) \
        ^ m3d.CrossSection.square([2 * tip, 2 * tip], True)
    # past the fork, not at it: a tie ending on the band's own end face unions into loose slivers
    reach = (p["r0"] + p["height"]) * math.radians(FORK_DEG) + TIE_OVERLAP if p["r0"] > 0 else tip
    length = lambda end: end - tip + TIE_OVERLAP
    for sign in (1, -1):
        diamond += m3d.CrossSection.square([TIE_W, length(half)], True) \
            .translate([0.0, sign * (half + tip - TIE_OVERLAP) / 2])
        if reach > tip:
            diamond += m3d.CrossSection.square([length(reach), TIE_W], True) \
                .translate([sign * (reach + tip - TIE_OVERLAP) / 2, 0.0])
    return diamond


def _field(p: dict) -> m3d.Manifold:
    """The field's metal: its outline from the base surface to the dome, bent round the finger."""
    slab = m3d.Manifold.extrude(_outline(p), 1.0).refine_to_length(MESH_MM)

    def bend(v):
        x, y, z = v
        return _on_base(x, y, z * _top(x, y, p["height"], p["tip"]), p["r0"], p["r0"] + p["height"]).tolist()
    return slab.warp(bend).simplify(SLIVER_MM)


def _beads(p: dict, karat: int) -> list:
    """The grid's raised beads, each reaching BEAD_BITE_MM over the girdles of the four stones round it."""
    import seats

    from cad import plan
    d, pitch = p["stone"], p["stone"] + GRID_GAP
    bd = max(seats.pave_bead(d, karat), 2 * (pitch / math.sqrt(2) - d / 2 + BEAD_BITE_MM))
    bead = plan._bead(bd, plan.BEAD_LIFT * d)
    return [seats.place(bead, plan.stone_frame(_girdle(x, y, p), _normal(x, y, p)))
            for x, y in _bead_places(math.isqrt(p["count"]), pitch)]


def build_eye(d: dict, e: dict, karat: int) -> list[Part]:
    """The field with a library seat per stone and its grid beads."""
    from cad import plan
    p = e["params"]
    st = [s for s in d["stones"] if s.get("part") == e["name"]]
    if len(st) != p["count"]:
        raise PlanGap(f"{e['name']}: the eye's field holds {p['count']} stones, the design has {len(st)}")
    cutters, _, stones = plan.seat_stones(st, e["name"], karat)  # its row beads are for one line, not a grid
    cutters += plan.bright_cuts(st, GRID_GAP)
    return [Part(e["name"], "head", _field(p), stones, cutters=cutters, retainers=_beads(p, karat),
                 meta={"kind": "eye_pave", "stones": len(stones)})]
