"""Rings drawn as one piece (cad.shank_designs): twisted and rope bands, a stack of bands cast together, a two-finger
ring and a signet. None carries a stone: a reading with stones is left to the composed design.

Ring frame: finger axis Y, head +Z, theta 0 = the head. A two-finger ring's bores sit side by side along X.
"""
from __future__ import annotations

import math
import re

import numpy as np

from cad.shank_designs import Context, Design
from cad.types import Part, PlanGap

TEMPLATE_PREFIX = "shank.type."
TWO_FINGER = re.compile(r"\b(two|double)[- ]finger")
STACKED = re.compile(r"\bstack(ed|able)?\b")
TWIST_D = (1.3, 2.2)          # a twisted band's strand Ø (>= the shank floor 1.0), 0.65 x the band's width in between
ROPE_D = 1.0                  # a rope band's strand Ø: the shank floor (techniques.yaml twisted_wire.rope)
PITCH_PER_D = 3.5             # helix pitch over strand Ø (cad.ornaments.rope: 3-4)
SIDES = 72                    # facets round a strand: 5 deg each (the quality gate's detail bar)
STEP_MM = 0.1                 # a strand has a section ring this often
STACK_BITE_MM = 0.3           # neighbouring bands of a stack overlap by this: one casting, grooves showing
TWO_FINGER_WALL_MM = 2.0      # metal between the two finger holes (shank.make_two_bore's wall, at the shank's depth)
WAIST_PAST_MM = 1.0           # a two-finger ring's waist reaches this far past the bands' crossing
TWO_FINGER_MIN = (3.0, 1.6)   # a two-finger band's least width and depth: it is levered by two fingers
SIGNET_MIN_T = 1.6            # CONVENTIONS §2: wide band / signet 1.4-1.75 deep
SIGNET_MIN_TOP_MM = 2.4       # a table this far over the finger keeps a hollow of 1.0 under its 1.4 plate
SIGNET_SHOULDER_W = 0.85      # the shoulders reach this x the table's width under it (inside the head's sides)
SIGNET_WIDEN_DEG = (30.0, 120.0)  # full width under the table to here, the bottom width from there
SIGNET_RISE_DEG = (25.0, 70.0)  # as deep as the table is high up to here, the plain depth from there


def kind(spec) -> str | None:
    """Which of these rings the reading is, or None."""
    if spec.piece.category != "ring" or spec.stones or spec.shank is None:
        return None
    head = spec.head.style if spec.head else None
    notes = (spec.notes or "").lower()
    if head == "head.signet_table":
        return "signet"
    if head not in (None, "head.none_band"):
        return None
    if TWO_FINGER.search(notes):
        return "two_finger"
    if spec.shank.style == "shank.twisted":
        return "rope" if "twisted_wire.rope" in spec.techniques else "twisted"
    if spec.shank.style == "shank.plain" and STACKED.search(notes) and stack_count(spec) >= 2:
        return "stacked"
    return None


def matches(spec) -> bool:
    return kind(spec) is not None


def stack_count(spec) -> int:
    from cad.intent import reading_count
    return reading_count(spec, nouns=("band", "bands", "rings")) or 1


def design(ctx: Context) -> Design:
    which = kind(ctx.spec)
    S = ctx.rec.shank
    wb, tb = float(S["width_bottom"]), float(S["thickness_bottom"])
    made = DESIGNS[which](ctx, wb, tb)
    ctx.report.append({"element": "shank", "photo": f"{ctx.spec.shank.style}: {which}", "sketch": "-",
                       "intent": ", ".join(f"{k} {v}" for k, v in made.elements[0].params.items()),
                       "why": "cad.shank_types_bands"})
    return made


def _element(ctx: Context, name: str, which: str, role: str, params: dict, w: float, t: float, covers: list):
    from cad import intent as I
    theta = I.ANGLES
    n = len(theta)
    path = {"theta": theta, "w": [round(w, 3)] * n, "t": [round(t, 3)] * n, "y": [0.0] * n,
            "r_in": [ctx.id_mm / 2] * n, "mirror": True}
    asks = ["shank.style"] + (["shank.profile"] if ctx.spec.shank.profile else [])
    return I.Element(name, role, TEMPLATE_PREFIX + which, "shank_types_bands", params=params, path=path,
                     surface=I._surface("shank", ctx.rec.shank), covers=asks + covers)


def _band_design(el, w: float, t: float, r0: float, half_x: float, half_y: float) -> Design:
    return Design([el], [], round(w, 3), round(t, 3), round(r0 + t, 3), (round(half_x, 3), round(half_y, 3)))


# twisted and rope -------------------------------------------------------------------------------------------------

def twist_section(strands: int, d: float) -> tuple[float, float]:
    """(a, across): the radius the strands' centres turn on, neighbours sunk rope_fuse x d into each other, and the
    band's overall width and depth."""
    from cad.ornaments import GAUGE
    a = (d - GAUGE["rope_fuse"] * d) / (2 * math.sin(math.pi / strands))
    return a, 2 * a + d


def _twisted(ctx: Context, wb: float, tb: float) -> Design:
    rope = kind(ctx.spec) == "rope"
    strands = 3 if rope else 2
    d = ROPE_D if rope else min(TWIST_D[1], max(TWIST_D[0], 0.65 * wb))
    a, across = twist_section(strands, d)
    r0 = ctx.id_mm / 2
    turns = max(1, round(2 * math.pi * (r0 + a + d / 2) / (PITCH_PER_D * d)))
    el = _element(ctx, "shank", "rope" if rope else "twisted", "shank",
                  {"strands": strands, "strand_d": round(d, 3), "turns": turns, "helix_r": round(a, 3)}, across, across,
                  ["technique:twisted_wire.rope"] if rope else [])
    return _band_design(el, across, across, r0, r0 + across, across / 2)


def strand(r0: float, a: float, d: float, turns: int, phase: float):
    """One round strand of a twist as a closed tube (manifold3d): its centre on a circle of radius a round the band's
    centre line r0 + a + d / 2, so the strands' innermost points lie on the finger hole r0."""
    from cad import plan as PL
    R = r0 + a + d / 2
    n = math.ceil(2 * math.pi * R / STEP_MM)
    th = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    phi = turns * th + phase
    out = np.c_[np.sin(th), np.zeros(n), np.cos(th)]
    P = out * (R + a * np.cos(phi))[:, None] + np.c_[np.zeros(n), a * np.sin(phi), np.zeros(n)]
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = out - T * np.sum(out * T, axis=1, keepdims=True)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    q = np.linspace(0.0, 2 * math.pi, SIDES, endpoint=False)[None, :, None]
    V = P[:, None, :] + d / 2 * (np.cos(q) * N[:, None, :] + np.sin(q) * B[:, None, :])
    return PL._rings_solid(V, wrap=True)


def _build_twisted(d: dict, e: dict) -> list[Part]:
    from cad import contour as K
    p = e["params"]
    k = int(p["strands"])
    solids = [strand(d["id_mm"] / 2, p["helix_r"], p["strand_d"], int(p["turns"]), 2 * math.pi * i / k)
              for i in range(k)]
    return [Part(e["name"], "shank", K.union(solids), meta={"strands": k})]


# stacked and two-finger -------------------------------------------------------------------------------------------

def _closed_band(d: dict, w: float, t: float, y: float = 0.0):
    """One plain closed band round the finger (cad.plan's band sweep) at y along it."""
    from cad import plan as PL
    r0 = d["id_mm"] / 2
    th = np.arange(-180.0, 180.0, 5.0)
    n = len(th)
    seg = {"theta": th, "w": np.full(n, w), "t": np.full(n, t), "y": np.full(n, y), "r_in": np.full(n, r0)}
    return PL._tube(seg, "d", 0.12, closed=True)[0]


def _stacked(ctx: Context, wb: float, tb: float) -> Design:
    n = stack_count(ctx.spec)
    total = n * wb - (n - 1) * STACK_BITE_MM
    el = _element(ctx, "shank", "stacked", "shank", {"bands": n, "band_w": round(wb, 3), "band_t": round(tb, 3)},
                  total, tb, [])
    r0 = ctx.id_mm / 2
    return _band_design(el, total, tb, r0, r0 + tb, total / 2)


def _build_stacked(d: dict, e: dict) -> list[Part]:
    p = e["params"]
    n, w = int(p["bands"]), float(p["band_w"])
    ys = [(i - (n - 1) / 2) * (w - STACK_BITE_MM) for i in range(n)]
    return [Part(f"{e['name']}_{i + 1}", "shank", _closed_band(d, w, float(p["band_t"]), y)) for i, y in enumerate(ys)]


def _two_finger(ctx: Context, wb: float, tb: float) -> Design:
    w, t = max(wb, TWO_FINGER_MIN[0]), max(tb, TWO_FINGER_MIN[1])
    r0 = ctx.id_mm / 2
    x = r0 + TWO_FINGER_WALL_MM / 2
    el = _element(ctx, "shank", "two_finger", "shank",
                  {"bores_x": [round(-x, 3), round(x, 3)], "band_w": round(w, 3), "band_t": round(t, 3)}, w, t, [])
    ctx.report.append({"element": "shank", "photo": "two finger holes", "sketch": "-",
                       "intent": f"both fingers at the ordered ID {ctx.id_mm:.2f} mm: the reading has one size",
                       "why": "a second size is the order's to give"})
    return _band_design(el, w, t, r0, x + r0 + t, w / 2)


def _build_two_finger(d: dict, e: dict) -> list[Part]:
    import manifold3d as m3d
    p = e["params"]
    w, t, xs = float(p["band_w"]), float(p["band_t"]), p["bores_x"]
    r0 = d["id_mm"] / 2
    if xs[1] - xs[0] - 2 * r0 < 1.0:
        raise PlanGap(f"{e['name']}: {xs[1] - xs[0] - 2 * r0:.2f} mm of metal between the finger holes, needs 1.0")
    band = _closed_band(d, w, t)
    parts = [Part(f"{e['name']}_{i + 1}", "shank", band.translate([x, 0.0, 0.0]), meta={"bores_x": xs})
             for i, x in enumerate(xs)]
    # the bar across the top: the hull of two pins lying inside the bands' depth, so it stands in neither hole
    pins = [m3d.Manifold.cylinder(w - 0.2, t / 2, t / 2, SIDES, True).rotate([90.0, 0.0, 0.0])
            .translate([x, 0.0, r0 + t / 2]) for x in xs]
    bar = m3d.Manifold.batch_hull(pins)
    return parts + [Part(f"{e['name']}_bar", "connector", bar),
                    Part(f"{e['name']}_waist", "connector", _waist([q.shape for q in parts], r0, t, xs[1] - xs[0]))]


def _waist(bands: list, r0: float, t: float, apart: float):
    """The metal that joins two bands where they meet: the hull of both across the wall, past where their outsides
    cross (left open, the two cusps there are slivers). cad.plan.union clears the finger holes out of it."""
    import manifold3d as m3d
    wall = apart - 2 * r0
    half_z = math.sqrt(max((r0 + t) ** 2 - (apart / 2) ** 2, 0.0)) + WAIST_PAST_MM
    box = m3d.Manifold.cube([wall + 2 * t, 20.0, 2 * half_z], True)
    return m3d.Manifold.batch_hull([b ^ box for b in bands])


def bores(asm) -> list[float]:
    """Where the finger holes of an assembly lie along X (cad.plan.union clears each): the origin unless a part of a
    two-finger ring names two."""
    return next((p.meta["bores_x"] for p in asm.parts if (p.meta or {}).get("bores_x")), [0.0])


# signet -----------------------------------------------------------------------------------------------------------

def _signet(ctx: Context, wb: float, tb: float) -> Design:
    import recommend as R
    from cad import intent as I
    arch = R.archetype(ctx.spec, None)
    t = max(tb, SIGNET_MIN_T)
    table, top, footprint = I.signet_element(ctx.spec, {"tt": t}, I.head_proportions(arch, ctx.spec), ctx.id_mm,
                                             ctx.report)
    table.component = "shank_types_bands"
    top = max(top, SIGNET_MIN_TOP_MM)
    table.template = TEMPLATE_PREFIX + "signet_table"
    table.params["top_above_finger"] = round(top, 3)
    shank = _element(ctx, "shank", "signet_band", "shank", {"band_w": round(wb, 3), "band_t": round(t, 3)}, wb, t, [])
    shoulders(shank.path, wb, t, table.params["y"], top)
    return Design([shank, table], [], round(wb, 3), round(t, 3), round(ctx.id_mm / 2 + top, 3), footprint)


def shoulders(path: dict, wb: float, t: float, table_w: float, top: float) -> None:
    """A signet's shoulders: the band widens smoothly from its bottom width into the table's (the designers' signets
    widen 2.3-6x, grammar.yaml curves.signet: pairs/stark, pairs/rg112) and deepens to meet the table's edge. In
    place."""
    theta = np.asarray(path["theta"], float)

    def rise(from_deg: float, to_deg: float) -> np.ndarray:  # 1 up to from_deg, 0 from to_deg on, smooth between
        k = np.clip((to_deg - theta) / (to_deg - from_deg), 0.0, 1.0)
        return k * k * (3 - 2 * k)

    path["w"] = [round(float(v), 3) for v in wb + max(SIGNET_SHOULDER_W * table_w - wb, 0.0) * rise(*SIGNET_WIDEN_DEG)]
    path["t"] = [round(float(v), 3) for v in t + (top - t) * rise(*SIGNET_RISE_DEG)]


def _build_signet_band(d: dict, e: dict) -> list[Part]:
    from cad import plan as PL
    solid = PL._tube(PL._closed_loop(e["path"]), "d", 0.12, closed=True)[0]
    return [Part(e["name"], "shank", solid)]


def _build_signet_table(d: dict, e: dict) -> list[Part]:
    import seats
    p = e["params"]
    r0 = d["id_mm"] / 2
    x, y, top = float(p["x"]), float(p["y"]), float(p["top_above_finger"])
    z0 = math.sqrt(max(r0 ** 2 - (x / 2) ** 2, 0.0))  # the foot reaches the finger hole out to the table's ends
    frame = seats.frame_at([0.0, 0.0, z0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0])
    st = seats.signet_table(x, y, r0 + top - z0, frame, shape=p["outline"])
    if not st.cutters:
        raise PlanGap(f"{e['name']}: no hollow under a table {top:.2f} mm over the finger")
    return [Part(e["name"], "head", st.bases[0], cutters=st.cutters, meta={"plate": st.meta["plate"]})]


DESIGNS = {"twisted": _twisted, "rope": _twisted, "stacked": _stacked, "two_finger": _two_finger, "signet": _signet}
BUILDS = {"twisted": _build_twisted, "rope": _build_twisted, "stacked": _build_stacked,
          "two_finger": _build_two_finger, "signet_band": _build_signet_band, "signet_table": _build_signet_table}


def build(d: dict, e: dict, karat: int) -> list[Part]:
    return BUILDS[e["template"].removeprefix(TEMPLATE_PREFIX)](d, e)
