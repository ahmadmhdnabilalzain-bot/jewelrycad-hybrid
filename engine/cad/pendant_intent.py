"""Track L: a pendant's or an earring's design intent from its reading (no Tripo sketch, 0 credits).

`cad.intent.design_intent` hands every non-ring reading here. The output is the same `DesignIntent` the ring path
gives `cad.plan.build`, with the pendant templates of `cad.pendants`:

| template | element | from the reading |
|---|---|---|
| `pendant.rods` | the crossed-rod (hyperboloid) bundle | a rod / crossed-rod / hyperboloid motif; the rod count from the notes |
| `pendant.openwork` | rim, veins and a cell lattice in an outline | openwork, or a leaf / lattice / filigree motif |
| `pendant.plate` | a solid body on the outline, round edged | everything else |
| `pendant.rail` | an outer rail on spokes beside one side of the outline | a hand intent or the judge (KOCANLi) |
| `pendant.setting` | the centre stone's head on the face | a centre / solitaire stone group |
| `bail.loop` / `bail.jump_ring` / `bail.tube` | the bail, sized to the chain | the reading's findings |
| `earring.hoops` | two interlocked lattice hoops | an interlocked-hoops motif (earring122) |
| `earring.loop` / `earring.post` | the eye for a hook or lever-back; a notched ear post | the reading's findings |
| `earring.pair` | the mirrored mate, laid flat beside the first | every earring (designer sets ship mirrored pairs) |

Every number comes with its rule (the designer files in analysis/pairs, CONVENTIONS, proportions.yaml) in the
intent's `report`, as on the ring path. Overrides (a hand intent's measurements or the judge's corrections) replace
any parameter by element: {"body": {"length": 45.4, ...}, "bail": {...}}.
"""
from __future__ import annotations

import re

from cad.intent import DesignIntent, Element

# Designer rules (sources in the comments)
DROP_LENGTH_MM = 45.0      # proportions.yaml non_ring.drop_length comfortable 40-60; KOCANLi 45.4
LEAF_ASPECT = 0.54         # leaf width / length (KOCANLi 24.4 / 45.4)
TEARDROP_ASPECT = 0.62     # GPD-style drops
ROD_D = 1.9                # crossrod §2: rod Ø ≈ a rolo chain link; 3alola's 15 rods measure Ø 1.87 (volume) - 1.93
                           # (side-wall median), crossrod §6 rounded it to 2.0
ROD_LEN_OVER_D = 17.8      # 33.9 / 1.9 (crossrod §6: L/d 17 on the rounded 2.0)
ROD_TILT_DEG = 33.0        # crossrod §3 (32.8)
ROD_COUNT = 15             # crossrod §6 when the reading gives no count
RIM_D = 0.65               # CONVENTIONS §4 outline 0.6-0.65 (KOCANLi rim)
VEIN_D = 0.55              # KOCANLi veins 0.5-0.65 (sections at y = 0, ±10)
FILL_D = 0.30              # CONVENTIONS §4 infill 0.25-0.30 (KOCANLi 0.299)
FILL_CELL = 2.4            # KOCANLi cells about 2-3 mm across
PLATE_T = 1.2              # CONVENTIONS §4 frame / rim 1.2-1.7: a plain plate pendant
CHAIN_DEFAULT_MM = 1.5     # crossrod §7: "pendant bail: wire 1.0, ID 2.0 (chains <= 1.5 mm)"
HOOP_BIG_OD = 20.67        # earring122 §2 (catalogue 20)
HOOP_RATIO = 1.57          # earring122: big / small
HOOP_TILT_DEG = 60.0       # earring122 §6: the small hoop turned 60-90 deg through the big one

ROD_WORDS = ("rod", "crossed_rod", "crossed_rods", "hyperboloid", "bar_bundle", "sticks")
OPEN_WORDS = ("lattice", "filigree", "leaf", "openwork", "mesh", "voronoi", "cell")
HOOP_WORDS = ("interlocked_hoops", "hoops", "hoop", "circles")
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "twelve": 12, "fifteen": 15, "sixteen": 16, "twenty": 20}


def _words(spec) -> str:
    return " ".join([spec.piece.type, *spec.piece.subtypes, *spec.motifs, *spec.techniques, spec.notes or ""]).lower()


def count_of(spec, nouns=("rods", "rod", "bars", "sticks")) -> int | None:
    """The count the reading's notes give for a noun ("Bundle of ~16 round rods")."""
    text = (spec.notes or "").lower()
    for n in nouns:
        m = re.search(r"(~|about |approx\.? )?(\d+|" + "|".join(NUMBER_WORDS) + r")\s+(?:\w+\s+){0,2}" + n + r"\b", text)
        if m:
            v = m.group(2)
            return int(v) if v.isdigit() else NUMBER_WORDS[v]
    return None


def outline_kind(spec) -> str:
    w = _words(spec)
    for k in ("leaf", "teardrop", "heart", "circle", "oval"):
        if k in w:
            return "teardrop" if k == "heart" else k
    if "drop" in w or "pear" in w:
        return "teardrop"
    return "circle" if "round" in w or "disc" in w or "coin" in w else "teardrop"


def bail_of(spec) -> str:
    """The bail the reading shows: a tube (slide / tube / hidden), a fixed loop with a jump ring (two rings), else
    the fixed loop (the crossrod's "jump ring at the crossing" is its cast loop, crossrod §3)."""
    types = [f.type for f in spec.findings]
    text = " ".join(t + " " + f.detail for t, f in zip(types, spec.findings)).lower()
    if any(k in text for k in ("tube", "slide", "hidden", "barrel")):
        return "tube"
    if "jump_ring" in types and any(t.startswith("bail") for t in types):
        return "jump_ring"
    return "loop"


def chain_width(spec) -> float:
    for f in spec.findings:
        m = re.search(r"(\d+(?:\.\d+)?)\s*mm", f.detail or "")
        if f.type.startswith("chain") and m:
            return float(m.group(1))
    return CHAIN_DEFAULT_MM


def ear_finding(spec) -> str:
    types = " ".join(f.type for f in spec.findings).lower()
    if "lever" in types:
        return "lever_back"
    if any(k in types for k in ("post", "push_back", "screw_back")) or "stud" in spec.piece.type:
        return "post"
    return "french_hook"


def _el(name, role, template, params, why, report, photo="-"):
    report.append({"element": name, "photo": photo, "sketch": "- (no sketch: 0 credits)", "intent": f"{template} {params}",
                   "why": why})
    return Element(name, role, template, "pendants", params)


def pendant_intent(spec, *, karat: int = 18, overrides: dict | None = None) -> DesignIntent:
    """A pendant's or earring's DesignIntent from its reading alone."""
    ov = overrides or {}
    cat = spec.piece.category
    report: list = []
    it = DesignIntent(spec.piece.type, 0.0, int(karat), spec.metal.colour or "yellow", spec.symmetry,
                      report=report, archetype=f"{cat}.cad")
    w = _words(spec)
    els = []
    if cat == "earring":
        els += _earring(spec, w, ov, report)
    else:
        els += _pendant_body(spec, w, ov, report)
        bail = bail_of(spec)
        cw = float(ov.get("bail", {}).get("chain_width", chain_width(spec)))
        # the crossrod's bail sits on the waist between its splayed rods; any other body's on its top (a leaf's stem)
        p = {"chain_width": cw, "anchor": "top_centre" if els[0].template == "pendant.rods" else "top"}
        if bail == "loop":  # crossrod §3: ring OD 4.04 / ID 2.0 / wire 1.0 in the face plane on a 1.7 x 1.8 x 2.3 post,
            # the ring 0.4 clear of the waist (3alola-earning1.stl: post from 4.77 above the axis, ring centre 8.0)
            p |= {"inner_d": 2.0, "wire": 1.0, "plane": "face",
                  "post": 0.4 if els[0].template == "pendant.rods" else None}
        elif bail == "jump_ring":
            p |= {"inner_d": 2.0, "wire": 1.0, "plane": "face", "jump_ring": {"inner_d": 2.2, "wire": 0.8, "cast": False}}
        else:
            p |= {"wall": 0.8, "length": 4.0}
        p |= ov.get("bail", {})
        els.append(_el("bail", "finding", f"bail.{bail}", p,
                       f"reading findings {[f.type for f in spec.findings]}; sized to a {cw} mm chain "
                       "(opening = chain + 0.5, ID ≥ 1.5, wire ≥ 0.8)", report))
        stone = _centre_stone(spec, ov, report)
        if stone:
            els.append(stone)
    it.elements = els
    it.expect = {"bodies": 2 if cat == "earring" and any(e.template == "earring.hoops" for e in els) else 1,
                 "pair": cat == "earring"}
    if cat == "earring":
        it.expect["bodies"] *= 2
    it.notes.append("built from the reading alone: no Tripo sketch, 0 credits (track L)")
    it.archetype = f"{cat}.cad"
    return it


def _pendant_body(spec, w, ov, report) -> list:
    body_ov = dict(ov.get("body", {}))
    if any(k in w for k in ROD_WORDS):
        n = count_of(spec) or ROD_COUNT
        p = {"structure": "hyperboloid", "n": n, "d": ROD_D, "length": ROD_LEN_OVER_D * ROD_D,
             "tilt_deg": ROD_TILT_DEG, "axis": "X"}
        p |= body_ov
        return [_el("body", "ornament", "pendant.rods", p,
                    f"crossed-rod reading: {n} rods ({'notes' if count_of(spec) else 'crossrod default'}); "
                    f"Ø {ROD_D}, L = {ROD_LEN_OVER_D} d, tilt {ROD_TILT_DEG}°, waist 1.018 d / (2 sin π/N), axis across the "
                    "face (crossrod §6, measured on 3alola-earning1)",
                    report, spec.notes)]
    kind = body_ov.pop("outline", None) or outline_kind(spec)
    L = float(body_ov.pop("length", DROP_LENGTH_MM))
    Wd = float(body_ov.pop("width", L * (LEAF_ASPECT if kind == "leaf" else TEARDROP_ASPECT if kind == "teardrop" else 1.0)))
    openw = spec.openwork or any(k in w for k in OPEN_WORDS)
    common = {"outline": kind, "length": L, "width": Wd}
    if openw:
        p = common | {"rim_d": RIM_D, "fill": {"cell": FILL_CELL, "wire_d": FILL_D, "source": "track_i", "seed": 0},
                      "vein": {"d": VEIN_D, "pairs": 5, "angle_deg": 40.0} if kind == "leaf" else None,
                      "bend_r": None}
        p |= body_ov
        els = [_el("body", "ornament", "pendant.openwork", p,
                   f"openwork {kind}: rim {RIM_D}, veins {VEIN_D}, cell lattice {FILL_D} (CONVENTIONS §4 gauge "
                   f"hierarchy, KOCANLi); drop length {L} (proportions.yaml 40-60)", report, spec.notes)]
    else:
        p = common | {"thickness": PLATE_T} | body_ov
        els = [_el("body", "ornament", "pendant.plate", p, f"solid {kind} plate, round edge, {PLATE_T} thick", report,
                   spec.notes)]
    if "rail" in ov:
        els.append(_el("rail", "ornament", "pendant.rail", dict(ov["rail"]), "the hand intent's outer rail", report))
    return els


def _centre_stone(spec, ov, report):
    g = spec.main_stone()
    if g is None or g.role not in ("centre", "station") or g.count != 1:
        return None
    size = float(ov.get("setting", {}).get("size_mm", g.size_mm_est or 6.0))
    p = {"shape": g.shape, "size_mm": size, "setting": "bezel" if g.setting == "bezel" else "prong",
         "prongs": g.prongs or 4} | ov.get("setting", {})
    return _el("setting", "setting", "pendant.setting", p, f"centre {g.shape} {size} mm in a {p['setting']} on the face",
               report)


def _earring(spec, w, ov, report) -> list:
    els = []
    finding = ear_finding(spec)
    if any(k in w for k in HOOP_WORDS):
        big = float(ov.get("hoops", {}).get("big_od", HOOP_BIG_OD))
        p = {"big_od": big, "small_od": round(big / HOOP_RATIO, 2), "height": 3.0, "depth": 2.1, "rail_d": 0.55,
             "wire_d": 0.42, "tilt_deg": HOOP_TILT_DEG} | ov.get("hoops", {})
        els.append(_el("hoops", "ornament", "earring.hoops", p,
                       "interlocked lattice hoops (earring122 §6: big 20.67, small = big / 1.57, band 3.0 x 2.1, "
                       "diamond mesh between rails, small hoop turned 60° through the big one, ≥ 0.3 clear)",
                       report, spec.notes))
    else:
        kind = outline_kind(spec)
        L = float(ov.get("body", {}).get("length", 12.0 if finding == "post" else 25.0))
        p = {"outline": kind, "length": L, "width": L * (LEAF_ASPECT if kind == "leaf" else 0.8),
             "thickness": 1.0} | ov.get("body", {})
        els.append(_el("body", "ornament", "pendant.plate", p, f"{kind} drop, solid, round edge", report, spec.notes))
    if finding == "post":
        els.append(_el("post", "finding", "earring.post", {"d": 0.8, "length": 10.0, "notches": 1},
                       "stud: Ø0.8 × 10 post, notch 2 from the tip (vs_ear_post)", report))
    else:
        els.append(_el("loop", "finding", "earring.loop", {"finding": finding, "inner_d": 1.6, "wire": 0.8},
                       f"{finding.replace('_', ' ')}: cast eye ID 1.6 / wire 0.8 (earring122 §3); the ear wire is "
                       "bought (CONVENTIONS §1)", report))
    els.append(_el("pair", "connector", "earring.pair", {"mode": "mirror" if spec.symmetry != "none" else "copy",
                                                         "gap": 3.0},
                   "designer sets ship mirrored pairs (50/51, EE); laid flat 3 mm apart (earring.PAIR_GAP)", report))
    return els
