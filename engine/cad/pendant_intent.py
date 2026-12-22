"""A pendant's design intent from its reading (no Tripo sketch, 0 credits, except a sculpted figure).

`cad.intent.design_intent` hands every pendant reading here. `cad.pendant_build` builds the elements.

| template | element | chosen when |
|---|---|---|
| `pendant.rods` | the crossed-rod (hyperboloid) bundle | a rod / hyperboloid motif; the rod count from the notes |
| `pendant.figure` | a sculpted body from the 3D sketch (brief 01) | a figure motif (animal, profile) |
| `pendant.form` | heart, cross, coin, medallion, locket, key, letter, name, geometric | the piece type or motif says so |
| `pendant.head` | the stone head itself (claw, bezel, halo, cluster) | a solitaire with no other body |
| `pendant.openwork` | rim, veins and cell lattice in an outline | openwork, leaf, lattice or filigree |
| `pendant.plate` | a solid round-edged body on the outline | everything else |
| `pendant.setting` | a centre stone's head on the body's face | a centre stone beside a body |
| `pendant.pave` | a field of seats cut into the body's face | a pave_field stone group |
| `bail.*` | fixed, rabbit ear, hidden, back loop, jump ring, tube | the reading's findings and words |

Sizes come from cad.pendant_size. Overrides (hand measurements or the judge's corrections) replace any parameter by
element: {"body": {"size": 30}, "bail": {...}}.
"""
from __future__ import annotations

import re

from cad import coverage
from cad import pendant_size as PS
from cad.pendant_forms import OVAL_RATIO
from cad.intent import DesignIntent, Element, StoneIntent

# Designer rules (sources in the comments)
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
PAVE_PLATE_T = 1.6         # a seat for a 1.0-1.5 mm melee plus 0.6 floor under it
CHAIN_DEFAULT_MM = 1.5     # crossrod §7: "pendant bail: wire 1.0, ID 2.0 (chains <= 1.5 mm)"
CHAIN_RANGE_MM = (0.5, 8.0)  # house limit of a chain's width: any other "N mm" of a chain finding is its length
RECT_ASPECT = 0.62         # house default: width / length of a plate the reading calls rectangular (golden ratio)
STONE_DEFAULT_MM = 5.0     # a centre stone the reading gives no size for (flagged in the report)

ROD_WORDS = ("rod", "rods", "crossed_rod", "crossed_rods", "hyperboloid", "bar_bundle", "sticks")
OPEN_WORDS = ("lattice", "filigree", "leaf", "openwork", "pierced", "mesh", "voronoi", "cell")
FIGURE_WORDS = ("woman", "man", "face", "profile", "head", "panther", "animal", "figure", "figurative", "cat", "dog",
                "bird", "horse", "elephant", "lion", "tiger", "snake", "serpent", "angel", "cherub", "buddha")
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
                "twelve": 12, "fifteen": 15, "sixteen": 16, "twenty": 20}
POLYGONS = {"triangle": 3, "pentagon": 5, "hexagon": 6, "octagon": 8}  # a geometric body the notes name by its sides
BAIL_FINDINGS = ("bail", "chain", "jump_ring", "clasp")  # finding families a bail element answers (chain: bought)
_SETTING = ("prong", "claw", "bezel", "basket", "halo")
BODY_WORDS = {"pendant.rods": ROD_WORDS, "pendant.figure": FIGURE_WORDS, "pendant.openwork": OPEN_WORDS,
              "pendant.head": _SETTING + ("pave", "micro", "cluster"), "pendant.setting": _SETTING,
              "pendant.pave": ("pave", "micro", "bead")}
# (form, words that name it); the first hit wins, so the more specific names come first
FORM_WORDS = (("key", ("key",)), ("locket", ("locket",)), ("cross", ("cross", "crucifix")),
              ("heart", ("heart",)), ("name", ("name", "nameplate", "script")),
              ("letter", ("letter", "initial", "monogram")), ("coin", ("coin",)),
              ("medallion", ("medallion", "medal")), ("bar", ("bar",)))


def _tags(spec) -> set:
    """The words of the piece's type, subtypes, motifs and techniques (not the free notes, where "not a heart" and
    "heart-shaped stone" would name a heart pendant)."""
    text = " ".join([spec.piece.type, *spec.piece.subtypes, *spec.motifs, *spec.techniques]).lower()
    return set(re.split(r"[^a-z]+", text))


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


def text_of(spec) -> str:
    """The lettering the notes quote ('Sara', "M"); the reading has no other field for it."""
    m = re.search(r"[\"'“‘]([^\"'”’]{1,20})[\"'”’](?!\w)", spec.notes or "")
    return m.group(1).strip() if m else ""


def outline_kind(spec) -> str:
    w = _words(spec)
    for k in ("leaf", "teardrop", "circle", "oval"):
        if k in w:
            return k
    if "drop" in w or "pear" in w:
        return "teardrop"
    return "circle" if re.search(r"\b(round|disc|coin)\b", w) else "teardrop"


def form_outline(spec) -> str | None:
    """The outline the reading names for a coin, medallion or locket ("oval medallion"); None keeps the form's own."""
    m = re.search(r"\b(round|circular|oval|heart)[- ](?:shaped )?(?:coin|medallion|medal|locket)\b", _words(spec))
    return None if m is None else "round" if m.group(1) == "circular" else m.group(1)


def form_of(spec) -> str | None:
    """The named body form of the reading, or None."""
    tags = _tags(spec)
    for form, words in FORM_WORDS:
        if tags & set(words):
            return form
    notes = (spec.notes or "").lower()
    m = re.search(r"\b(heart|cross|key|locket|coin)[- ](shaped )?(pendant|plate|charm)\b", notes)
    if m:
        return m.group(1)
    m = re.search(r"\b(initial|letter|monogram|name)[- ]?(letter )?(pendant|necklace|plate|charm)\b", notes)
    if m:
        return "name" if m.group(1) == "name" else "letter"
    if spec.piece.type.startswith("pendant.medallion"):
        return "medallion"
    return None


def bail_of(spec) -> str:
    """The bail the reading shows. A fixed loop when it shows none or only a loose jump ring (the crossrod's "jump
    ring at the crossing" is its cast loop, crossrod §3); a jump ring through a fixed loop when it shows both."""
    types = [f.type for f in spec.findings]
    text = " ".join(f"{f.type} {f.detail}" for f in spec.findings).lower() + " " + (spec.notes or "").lower()
    if any("rabbit" in t for t in types) or "rabbit-ear" in text or "rabbit ear" in text:
        return "rabbit_ear"
    if any(t == "bail.hidden" for t in types) or "hidden bail" in text:
        return "hidden"
    if re.search(r"loop (on|at) the back|back loop", text):
        return "back_loop"
    if re.search(r"\b(tube|slide|barrel) bail|bail\.(tube|enhancer)", text):
        return "tube"
    if "bail.jump_ring_fixed" in types or "jump_ring" in types and any(t.startswith("bail") for t in types):
        return "jump_ring"
    return "fixed"


def chain_width(spec) -> float:
    for f in spec.findings:
        if f.type.startswith("chain"):
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*mm", f.detail or ""):
                if CHAIN_RANGE_MM[0] <= float(m.group(1)) <= CHAIN_RANGE_MM[1]:
                    return float(m.group(1))
    return CHAIN_DEFAULT_MM


def _el(name, role, template, params, why, report, photo="-"):
    report.append({"element": name, "photo": photo, "sketch": "- (no sketch: 0 credits)", "intent": f"{template} {params}",
                   "why": why})
    return Element(name, role, template, "pendants", params)


def design(spec, fit=None, *, id_mm: float | None = None, us_size=None, karat: int = 18,
           overrides: dict | None = None, stone_type: str | None = None) -> DesignIntent:
    """The pendant's row of cad.categories: the intent with what each element answers of the reading, its stones per
    group, and what nothing here builds (`missing`, which cad.plan refuses by name). A pendant has no finger: fit,
    id_mm and us_size do not apply."""
    it = pendant_intent(spec, karat=karat, overrides=overrides)
    it.category = "pendant"
    it.stones = _laid(it.elements, spec)
    _claim(it.elements, spec)
    it.counts = coverage.counts(spec, it.stones)
    it.missing = coverage.gaps(spec, it.elements, it.counts)
    if stone_type:
        it.notes.append(f"stone_type {stone_type}: pendant heads are not adapted to it (not built yet)")
    return it


def _laid(elements: list, spec) -> list:
    """One StoneIntent per stone the elements will seat, named after the part that seats it (cad.plan.check_counts).
    The position is the builder's to decide, so none is given here."""
    by_name = {e.name: e for e in elements}
    out: list = []

    def lay(group, part: str, count: int) -> None:
        g = spec.stones[group]
        size = float(g.size_mm_est or 0.0)
        out.extend(StoneIntent(g.shape, (size, size), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), g.setting, part, group)
                   for _ in range(count))

    index = {id(g): i for i, g in enumerate(spec.stones)}
    for name in ("body", "setting"):
        e = by_name.get(name)
        if e is None or e.template not in ("pendant.head", "pendant.setting"):
            continue
        style = e.params.get("setting")
        lay(index[id(_main_stone(spec))], f"{name}_centre" if style == "halo" else name, 1)
        if style == "halo":
            lay(index[id(_group(spec, "halo"))], name, int(e.params["melee_count"]))
        if style == "cluster":
            lay(index[id(_group(spec, "side"))], name, int(e.params["cluster_count"]))
    if "pave" in by_name:
        field = next(g for g in spec.stones if g.arrangement == "pave_field")
        lay(index[id(field)], "pave", int(by_name["pave"].params["count"]))
    return out


def _claim(elements: list, spec) -> None:
    """Each element's `covers`: the reading's asks (cad.coverage keys) that its metal answers. An ask no element claims
    stays unclaimed and becomes a gap by name."""
    for e in elements:
        if e.template.startswith("bail."):
            e.covers = [f"finding:{f.type}" for f in spec.findings if f.type.split(".")[0] in BAIL_FINDINGS]
            continue
        words = set(BODY_WORDS.get(e.template, ()))
        if e.template == "pendant.form":
            words = set(dict(FORM_WORDS).get(e.params["kind"], ())) | {"geometric"}
            if e.params["kind"] == "key":  # the key's bow is a pierced rosette (cad.pendant_forms)
                words |= {"rosette", "openwork"}
        if e.template in ("pendant.plate", "pendant.openwork"):
            words |= {e.params["outline"], "geometric"}
        covers = [f"motif:{m}" for m in spec.motifs if words & set(re.split(r"[^a-z]+", m.lower()))]
        covers += [f"technique:{t}" for t in spec.techniques
                   if words & set(re.split(r"[^a-z]+", t.lower()))]
        pierced = e.template == "pendant.openwork" or e.params.get("pierced") or e.params.get("kind") == "key"
        if spec.openwork and pierced:
            covers.append("openwork")
        if e.template in ("pendant.head", "pendant.setting"):
            covers += ["head.style", "head.gallery"]
        e.covers = covers


def pendant_intent(spec, *, karat: int = 18, overrides: dict | None = None, order_mm: float | None = None,
                   rec=None) -> DesignIntent:
    """A pendant's DesignIntent from its reading alone."""
    ov = overrides or {}
    report: list = []
    it = DesignIntent(spec.piece.type, 0.0, int(karat), spec.metal.colour or "yellow", spec.symmetry,
                      report=report, archetype="pendant.cad")
    size = PS.size_of(spec, order_mm=order_mm, rec=rec)
    report.append({"element": "size", "photo": "-", "sketch": "-", "intent": size.as_report(), "why": size.why})
    els = _bodies(spec, size.mm, ov, report)
    rods = els[0].template == "pendant.rods"
    bail = bail_of(spec)
    cw = float(ov.get("bail", {}).get("chain_width", chain_width(spec)))
    # the crossrod's bail sits on the waist between its splayed rods, on a post; any other body's on its top
    p = {"chain_width": cw, "bridge": not rods, "post": 0.4 if rods and bail == "fixed" else None}
    if rods:
        p["plane"] = "face"  # crossrod: "bail ring in the pendant face plane so it faces forward"
    p |= ov.get("bail", {})
    els.append(_el("bail", "finding", f"bail.{bail}", p,
                   f"reading findings {[f.type for f in spec.findings]}; sized to a {cw} mm chain "
                   "(opening = chain + 0.5, ID ≥ 1.5, wire ≥ 0.8)", report))
    it.elements = els
    it.expect = {"bodies": 1}
    it.notes.append("built from the reading alone: 0 credits")
    if size.basis == "typical":
        it.notes.append(size.as_report()["warning"])
    return it


def _group(spec, role: str):
    return next((g for g in spec.stones if g.role == role), None)


def _main_stone(spec):
    """The one stone a pendant is set with: its centre group, else a lone single stone of another role."""
    centre = _group(spec, "centre")
    if centre is not None:
        return centre if centre.count == 1 else None
    return next((g for g in spec.stones if g.count == 1 and g.arrangement == "single"), None)


def _stone_mm(g, piece_mm: float) -> tuple[float, str]:
    if g.size_rel and g.size_ref == "piece_width":
        return round(g.size_rel * piece_mm, 2), "photo ratio to the piece"
    if g.size_mm_est:
        return float(g.size_mm_est), "reading estimate"
    return min(STONE_DEFAULT_MM, 0.4 * piece_mm), "no size in the reading: default, confirm with the customer"


def _bodies(spec, size: float, ov: dict, report: list) -> list:
    """The body element(s) and whatever is set into or on them; the bail is added by the caller."""
    body_ov = dict(ov.get("body", {}))
    words = _words(spec)
    tags = _tags(spec)
    centre = _main_stone(spec)
    field = next((g for g in spec.stones if g.arrangement == "pave_field"), None)
    if tags & set(ROD_WORDS):
        n = count_of(spec) or ROD_COUNT
        p = {"structure": "hyperboloid", "n": n, "d": ROD_D, "length": ROD_LEN_OVER_D * ROD_D,
             "tilt_deg": ROD_TILT_DEG, "axis": "X"} | body_ov
        return [_el("body", "ornament", "pendant.rods", p,
                    f"crossed-rod reading: {n} rods ({'notes' if count_of(spec) else 'crossrod default'}); "
                    f"Ø {ROD_D}, L = {ROD_LEN_OVER_D} d, tilt {ROD_TILT_DEG}° (crossrod §6, 3alola-earning1)",
                    report, spec.notes)]
    if tags & set(FIGURE_WORDS):
        return [_el("body", "ornament", "pendant.figure", {"size": size} | body_ov,
                    "a figure is sculpted: the general body rebuilds it from the 3D sketch (brief 01)", report,
                    spec.notes)] + _on_face(spec, size, ov, report, centre, field)
    form = form_of(spec)
    sides = next((n for word, n in POLYGONS.items() if word in words), None)
    if not form and sides:
        form = "geometric"
    if form:
        p = {"kind": form, "size": size}
        if form == "geometric":
            p |= {"sides": sides, "pierced": bool(spec.openwork)}
        if form in ("letter", "name"):
            text = text_of(spec)
            if not text:
                raise ValueError(f"pendant.{form}: the reading quotes no text to set; it needs the name or initial")
            p["text"] = text
        if form in ("heart", "coin", "medallion"):
            p["pierced"] = bool(spec.openwork)
        if form in ("coin", "medallion", "locket") and form_outline(spec):
            p["outline"] = form_outline(spec)
        if form == "key" and "rosette" in words:
            p["rosette"] = 8
        return [_el("body", "ornament", "pendant.form", p | body_ov, f"{form} pendant", report, spec.notes)
                ] + _on_face(spec, size, ov, report, centre, field)
    disc = bool(re.search(r"\b(disc|disk|plate|frame|lattice|leaf)\b", words)) or bool(spec.openwork)
    if centre is not None and not disc and not field and spec.piece.type == "pendant.solitaire":
        return [_head(spec, centre, size, ov, report)]
    kind = body_ov.pop("outline", None) or outline_kind(spec)
    square = bool(re.search(r"\b(square|rectang\w*)\b", words))
    L = float(body_ov.pop("length", size))
    aspect = {"leaf": LEAF_ASPECT, "teardrop": TEARDROP_ASPECT, "oval": OVAL_RATIO}.get(kind, 1.0)
    if square:  # one outline kind draws both: a square and a rectangle differ in width only
        kind, aspect = "square", RECT_ASPECT if re.search(r"\brectang\w*", words) else 1.0
    width = float(body_ov.pop("width", L * aspect))
    common = {"outline": kind, "length": L, "width": width}
    if not field and (spec.openwork or tags & set(OPEN_WORDS)):
        p = common | {"rim_d": RIM_D, "fill": {"cell": FILL_CELL, "wire_d": FILL_D, "source": "track_i", "seed": 0},
                      "vein": {"d": VEIN_D, "pairs": 5, "angle_deg": 40.0} if kind == "leaf" else None,
                      "bend_r": None} | body_ov
        els = [_el("body", "ornament", "pendant.openwork", p,
                   f"openwork {kind}: rim {RIM_D}, veins {VEIN_D}, cell lattice {FILL_D} (CONVENTIONS §4, KOCANLi)",
                   report, spec.notes)]
    else:
        p = common | {"thickness": PAVE_PLATE_T if field else PLATE_T} | body_ov
        els = [_el("body", "ornament", "pendant.plate", p, f"solid {kind} plate, round edge", report, spec.notes)]
    if "rail" in ov:
        els.append(_el("rail", "ornament", "pendant.rail", dict(ov["rail"]), "the hand intent's outer rail", report))
    return els + _on_face(spec, size, ov, report, centre, field)


def _head(spec, centre, size: float, ov: dict, report: list):
    """A solitaire: the stone's head is the whole body (taxonomy pendant.solitaire)."""
    d, why = _stone_mm(centre, size)
    halo, side = _group(spec, "halo"), _group(spec, "side")
    cluster = side if side is not None and side.arrangement == "cluster" else None
    style = "halo" if halo else "cluster" if cluster else "bezel" if centre.setting == "bezel" else "claw"
    p = {"setting": style, "shape": centre.shape, "size_mm": d, "prongs": centre.prongs or 4}
    if halo:
        p |= {"melee_count": halo.count, "melee_mm": _stone_mm(halo, size)[0] if halo.size_mm_est else None}
    if cluster:
        p["cluster_count"] = cluster.count
    return _el("body", "setting", "pendant.head", p | ov.get("body", {}), f"{style} head, {d} mm stone ({why})", report,
               spec.notes)


def _on_face(spec, size: float, ov: dict, report: list, centre, field) -> list:
    """What sits on a body's face: a centre stone's head, a pave field."""
    out = []
    if centre is not None:
        d, why = _stone_mm(centre, size)
        halo = _group(spec, "halo")
        p = {"shape": centre.shape, "size_mm": d, "setting": "bezel" if centre.setting == "bezel" else "prong",
             "prongs": centre.prongs or 4}
        if halo:
            p |= {"setting": "halo", "melee_count": halo.count,
                  "melee_mm": _stone_mm(halo, size)[0] if halo.size_mm_est else None}
        p |= ov.get("setting", {})
        out.append(_el("setting", "setting", "pendant.setting", p, f"centre {centre.shape} {d} mm on the face ({why})",
                       report))
    if field is not None:
        d, why = _stone_mm(field, size)
        p = {"shape": field.shape, "size_mm": d, "count": field.count} | ov.get("pave", {})
        out.append(_el("pave", "setting", "pendant.pave", p, f"{field.count} stones bead-set in the face ({why})", report))
    return out
