"""Band types of a ring that carries a head (brief 16): what the reading's shank style or section asks of the band the
designers' curve gave (euro, tapered, knife edge, court / comfort fit), and the cathedral's shoulder arches.

`shape` runs on the intent's one band before the head is designed; `add_arches` after it. cad.plan builds the arches
(`build_arches`) once the head stands. Ring frame: finger axis Y, head +Z, theta 0 = the head.
"""
from __future__ import annotations

import math

import numpy as np

from shank import PROFILE

from cad.types import Part, PlanGap

COURT = ("profile.court", "profile.flat_court")
RAIL_MM = 0.6                 # CONVENTIONS §2: the least metal a cast rail holds (a knife edge's sides)
KNIFE_MIN_T = 1.5             # sides are knife_side x T: >= RAIL_MM needs T >= 1.34; rounding the ridge takes some
EURO_HALF_DEG = 30.0          # the flat under a euro band reaches this far each side of the bottom
FINE_DEG = 1.0                # a reshaped band is sampled this finely (the flat is a curve in T over theta)
ARCH = "shank.cathedral.arch"
ARCH_FROM_DEG = 55.0          # an arch leaves the band this far from the head
ARCH_D = (1.5, 1.2)           # its wire, at the band and at the claw (>= shank floor 1.0)
ARCH_UNDER_GIRDLE_MM = 1.0    # it meets the claw this far under the girdle
ARCH_SPLAY = 0.25             # x the band's width: where an arch starts along the finger
ARCH_STEPS = 24
ARCH_SINK_MM = 0.3            # an arch starts this far under the band's top: its end stays inside a domed section


def shape(spec, elements: list, band: dict, report: list) -> None:
    """Reshape the one band (`elements[0]`) and its numbers (`band`, cad.intent.band) as the reading asks; a split's
    arms keep their wire width where they part. In place."""
    sh = spec.shank
    if sh is not None and sh.style == "shank.split" and len(elements) > 1:
        part_arms(elements, band, report)
    if sh is None or len(elements) != 1 or band.get("layout") is not None:
        return
    el = elements[0]
    court = sh.profile in COURT
    knife = sh.style == "shank.knife_edge" or sh.profile == "profile.knife_edge"
    tapered = sh.taper == "tapered" or (sh.style == "shank.tapered" and sh.taper != "reverse_tapered")
    euro = sh.style == "shank.euro"
    if not (court or knife or tapered or euro):
        return
    from cad import plan as PL
    path = PL._head_end(el.path, el.params)  # the head sector's section and the smoothing, before the reshaping
    theta = np.arange(0.0, 180.0 + FINE_DEG / 2, FINE_DEG)
    w, t = (np.interp(theta, path["theta"], np.asarray(path[k], float)) for k in ("w", "t"))
    done = []
    if court:
        t = np.maximum(t, PROFILE["comfort_min_t"])
        done.append(f"court inside: depth >= {PROFILE['comfort_min_t']} (profile.court)")
    if knife:
        t = np.maximum(t, KNIFE_MIN_T)
        done.append(f"knife edge: depth >= {KNIFE_MIN_T}, its sides >= {RAIL_MM}")
    if tapered:
        w = narrowing(theta, float(w[-1]), band["floor"])
        done.append(f"narrows to {w[0]:.2f} under the head (grammar.yaml curves.fashion_taper)")
    if euro:
        t = flat_bottom(theta, t, band["r0"])
        done.append(f"squared underside, flat {EURO_HALF_DEG:.0f} deg each side of the bottom (taxonomy shank.euro)")
    n = len(theta)
    el.path = {"theta": [float(a) for a in theta], "w": [round(float(v), 4) for v in w],
               "t": [round(float(v), 4) for v in t], "y": [0.0] * n, "r_in": [band["r0"]] * n, "mirror": True}
    el.params.update(shaped=True, width_top=round(float(w[0]), 3), thickness_top=round(float(t[0]), 3),
                     thickness_bottom=round(float(t[-1]), 3))
    band.update(w=el.path["w"], t=el.path["t"], wb=float(w[-1]), tb=float(t[-1]), wt=float(w[0]), tt=float(t[0]))
    if euro:
        el.covers.append("shank.style")
    report.append({"element": "shank", "photo": f"{sh.style}, {sh.profile}", "sketch": "-", "intent": "; ".join(done),
                   "why": "cad.shank_types.shape"})


def part_arms(elements: list, band: dict, report: list) -> None:
    """A split's arms narrow steadily from the whole band at the fork to their wire at the head. Following the band's
    own curve above the fork (which widens into the head) each arm grew as wide as the band and closed the opening."""
    fork = band.get("fork")
    arms = [e for e in elements if e.template == "shank.split.arm" and not e.params.get("rope")]
    if not fork or not arms:
        return
    at_fork = float(np.interp(fork, elements[0].path["theta"], elements[0].path["w"]))
    for a in arms:
        wire = float(a.params["wire_w"])
        a.path = {**a.path, "w": [round(min(float(w), float(np.interp(th, [0.0, fork], [wire, at_fork]))), 3)
                                  if th < fork else w for th, w in zip(a.path["theta"], a.path["w"])]}
        a.params["width_top"] = wire  # cad.plan caps the head sector at this, not at the band's head width
    report.append({"element": "arms", "photo": "a split shank", "sketch": "-",
                   "intent": f"arms from {at_fork:.2f} at the fork to their {arms[0].params['wire_w']} wire at the head",
                   "why": "cad.shank_types.part_arms"})


def narrowing(theta: np.ndarray, bottom_w: float, floor: float) -> np.ndarray:
    """A tapered band's width: the designers' stock taper (grammar.yaml curves.fashion_taper) on this bottom width."""
    from cad import intent as I
    at, rel = zip(*I.grammar()["curves"]["fashion_taper"]["w"])
    return np.maximum(bottom_w * np.interp(theta, at, rel), min(floor, bottom_w))


def flat_bottom(theta: np.ndarray, t: np.ndarray, r0: float) -> np.ndarray:
    """A euro band's depth: round inside; outside, the flat plane r0 + T(bottom) under the finger to EURO_HALF_DEG,
    then from each corner the straight side that runs tangent into the round band (the outline stays convex)."""
    off = 180.0 - theta
    R = r0 + t[-1]
    side = np.where(off <= EURO_HALF_DEG, off, 2 * EURO_HALF_DEG - off)
    flat = R / np.cos(np.radians(np.clip(side, 0.0, None))) - r0
    return np.where(off < 2 * EURO_HALF_DEG, np.maximum(t, flat), t)


def add_arches(spec, elements: list, heads: list, report: list) -> None:
    """A cathedral ring's arches, from the band up into the claws (or the bezel). Claimed only when there is such a
    head; without one the reading's shank.cathedral stays a named gap."""
    if spec.shank is None or spec.shank.style != "shank.cathedral" or len(elements) != 1:
        return
    head = next((e for e in heads if e.template.startswith(("head.prong_", "head.bezel")) and e.role != "gallery"), None)
    if head is None:
        return
    from cad import intent as I
    params = {"head": head.name, "from_deg": ARCH_FROM_DEG, "d_band": ARCH_D[0], "d_head": ARCH_D[1],
              "under_girdle": ARCH_UNDER_GIRDLE_MM}
    elements.append(I.Element("cathedral", "ornament", ARCH, "shank_types", params=params, path=None,
                              surface=I._surface("shank"), covers=["shank.style"]))
    report.append({"element": "cathedral", "photo": "shoulder arches", "sketch": "-",
                   "intent": f"two arches a side from {ARCH_FROM_DEG:.0f} deg of the band into the head, open under",
                   "why": "taxonomy shank.cathedral: arches rise from the shank to lift and support the head"})


def build_arches(d: dict, e: dict, asm) -> Part:
    """Four round arches: each leaves the band along its tangent and curves up into the head's metal in its quarter,
    under the girdle. The window between arch, band and head stays open."""
    from cad import contour as K
    from cad import plan as PL
    p = e["params"]
    head = next((q for q in asm.parts if q.name == p["head"]), None)
    stone = next((s for s in d["stones"] if s.get("part") == p["head"]), None)
    if head is None or stone is None:
        raise PlanGap(f"{e['name']}: no head {p['head']} with a stone for the arches to reach")
    z = float(stone["position"][2]) - float(p["under_girdle"])
    section = PL.robust_manifold(head.shape).slice(z).to_polygons()
    if not section:
        raise PlanGap(f"{e['name']}: the head {p['head']} has no metal {p['under_girdle']} mm under its girdle (z {z:.2f})")
    metal = np.vstack([np.asarray(q, float) for q in section])
    sh = next(x for x in d["elements"] if x["name"] == "shank")
    th = math.radians(float(p["from_deg"]))
    r_in, t, w = (float(np.interp(p["from_deg"], sh["path"]["theta"], sh["path"][k])) for k in ("r_in", "t", "w"))
    d0, d1 = float(p["d_band"]), float(p["d_head"])
    arches = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            claw = metal[int(np.argmax(metal @ np.array([sx, sy])))]
            end = np.r_[claw - 0.5 * d1 * np.array([sx, sy]) / math.sqrt(2), z]
            r = r_in + max(t - d0 / 2 - ARCH_SINK_MM, d0 / 2)
            start = np.array([sx * r * math.sin(th), sy * ARCH_SPLAY * w, r * math.cos(th)])
            tangent = np.array([-sx * math.cos(th), 0.0, math.sin(th)])
            ctrl = start + tangent * 0.55 * np.linalg.norm(end - start)
            u = np.linspace(0.0, 1.0, ARCH_STEPS + 1)[:, None]
            pts = (1 - u) ** 2 * start + 2 * u * (1 - u) * ctrl + u ** 2 * end
            dia = d0 + (d1 - d0) * u[:, 0]
            inside = np.hypot(pts[:, 0], pts[:, 2]) - dia / 2 - r_in
            if inside.min() < -0.01:
                raise PlanGap(f"{e['name']}: an arch stands {-inside.min():.2f} mm in the finger hole")
            arches += [(K.ball(da / 2, a) + K.ball(db / 2, b)).hull()
                       for a, b, da, db in zip(pts, pts[1:], dia, dia[1:])]
    return Part(e["name"], "ornament", K.union(arches), meta={"arches": 4})
