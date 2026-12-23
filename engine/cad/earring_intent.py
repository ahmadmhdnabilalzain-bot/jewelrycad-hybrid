"""The earring's row of cad.categories (design): the reading -> one element, its stones for the PAIR, and what nothing
here builds (`missing`, which cad.plan refuses by name).

The reading counts stones per earring (design_spec.StoneGroup.count), so every group is asked twice over. The stones of
the intent are read off the built earring itself, so the design and the casting cannot disagree."""
from __future__ import annotations

import re

from cad import coverage
from cad import earring_build as EBU
from cad.intent import DesignIntent, Element, StoneIntent
from cad.pendant_intent import FORM_WORDS, _stone_mm, form_of
from cad.pendant_size import size_of
from cad.types import PlanGap

# finding.* of the reading (design vocabulary, and the words readings use for a post) -> the fitting built
FITTING_WORDS = {"french_hook": "french_hook", "lever_back": "lever_back", "omega": "omega", "screw_back": "screw_back",
                 "push_back": "push_back", "post": "push_back"}
HUNG_FINDINGS = ("jump_ring",)
CAST_ONLY_STYLES = ("earring.threader", "earring.jacket")   # not built: named as gaps
HOOP_SIZE = {"earring.huggie": 9.0, "earring.hoop": 18.0}   # sizing_findings/other_sizes.csv: huggie 8-10, 12-20 small
HOOP_WIDTH, HOOP_THICK = 3.2, 2.0                            # other_sizes.csv: 2 mm hoop tube (Blue Nile)
CUFF_SIZE, CUFF_WIDTH, CUFF_THICK = 9.0, 4.0, 1.0           # own choice: the ear's rim
MELEE_MM = 1.2                                               # CONVENTIONS §3 pave melee when the reading gives no size
TOP_MM = 5.0                                                 # own choice: top button of a drop or chandelier
STRANDS = 3                                                  # own choice: chandelier strands without a drop count


def _group(spec, *roles):
    return next(((i, g) for i, g in enumerate(spec.stones) if g.role in roles), (None, None))


def _melee(spec) -> tuple[int | None, object]:
    return next(((i, g) for i, g in enumerate(spec.stones) if coverage.is_melee(g) and g.role != "halo"), (None, None))


def style_of(spec) -> str:
    """stud, drop, chandelier, hoop, climber or cuff, from the piece's type."""
    kind = spec.piece.type
    if kind in CAST_ONLY_STYLES:
        raise PlanGap(f"piece.type = {kind}: the CAD library does not build it yet")
    for style in ("chandelier", "climber", "cuff", "drop", "stud"):
        if kind.startswith(f"earring.{style}"):
            return style
    if kind.startswith(("earring.hoop", "earring.huggie")):
        return "hoop"
    if kind.startswith("earring.dangle"):
        return "drop"
    raise PlanGap(f"piece.type = {kind}: not an earring style the CAD library knows")


def fitting_of(spec, style: str) -> tuple[str | None, str]:
    """(the fitting, why). Hoops close themselves and cuffs clamp on."""
    if style in ("hoop", "cuff"):
        return None, "its own closure"
    for f in spec.findings:
        word = f.type.removeprefix("finding.").split(".")[0]
        detail = f"{word} {f.detail}".lower()
        if "screw" in detail:
            return "screw_back", f"reading: {f.type}"
        if word in FITTING_WORDS:
            return FITTING_WORDS[word], f"reading: {f.type}"
        if word == "kidney_wire":
            raise PlanGap("finding.kidney_wire: not built yet")
    return "push_back", "no fitting in the reading: a post with push back"


def _head_params(spec, i: int, g, size: float) -> dict:
    """The pendant library's head params for stone group i, with its halo or cluster ring."""
    d, _why = _stone_mm(g, size)
    halo_i, halo = _group(spec, "halo")
    side_i, side = _group(spec, "side")
    cluster = side is not None and side.arrangement == "cluster"
    style = "halo" if halo else "cluster" if cluster else "bezel" if g.setting == "bezel" else "claw"
    p = {"setting": style, "shape": g.shape, "size_mm": d, "prongs": g.prongs or 4, "ring_group": None}
    if halo:
        # cad.heads.halo_head does not hold 0.9 mm melee (no metal over the girdle): 1.2 unless the reading says
        p |= {"melee_count": halo.count, "melee_mm": _stone_mm(halo, size)[0] if halo.size_mm_est else MELEE_MM,
              "ring_group": halo_i}
    if cluster:
        p |= {"cluster_count": side.count, "ring_group": side_i}
    return p


def _field_params(spec, p: dict) -> dict:
    i, g = _melee(spec)
    if g is None:
        return p
    mm = float(g.size_mm_est) if g.size_mm_est else MELEE_MM
    return p | {"field_group": i, "field_count": int(g.count), "melee_mm": round(mm, 2)}


def _solid_params(spec, size: float) -> dict:
    """What a stud (or a top) is: a stone's head, a named form, a sculpted figure or a button (with its pave)."""
    i, centre = _group(spec, "centre")
    if centre is not None and centre.count == 1:
        return {"body": "head", "head": _head_params(spec, i, centre, size), "stone_group": i, "size": size}
    form = form_of(spec)
    if form:
        return {"body": "form", "form": form, "size": size, "text": spec.notes if form in EBU.EB.LETTERED else None}
    if any(m.startswith(("motif.figure", "motif.animal", "custom:")) for m in spec.motifs) and not spec.stones:
        return {"body": "figure", "size": size}
    return _field_params(spec, {"body": "plate", "size": size})


def _drop_params(spec, size: float) -> dict:
    """What hangs: the drop group's stone, else the centre stone, else a pave or polished plate."""
    i, g = _group(spec, "drop")
    top = None
    if g is None:
        i, g = _group(spec, "centre")
    else:
        top_i, centre = _group(spec, "centre")
        if centre is not None and centre.count == 1:
            top = {"body": "head", "head": _head_params(spec, top_i, centre, size / 3), "stone_group": top_i,
                   "size": size / 3}
    length = max(size - TOP_MM - 3.0, 5.0)
    p = {"top": top or {"body": "plate", "size": TOP_MM}, "top_stone": top is not None, "drop_length": round(length, 2),
         "link_length": round(length * 0.6, 2)}
    melee_i, melee = _melee(spec)
    if g is not None and not coverage.is_melee(g):
        d, _why = _stone_mm(g, size)
        return p | {"drop": "stone", "drop_shape": g.shape, "drop_stone_mm": d, "drop_group": i,
                    "drops": int(g.count)}
    if melee is not None:
        mm = float(melee.size_mm_est) if melee.size_mm_est else MELEE_MM
        return p | {"drop": "pave", "drop_shape": "pear", "melee_mm": round(mm, 2), "drop_group": melee_i}
    return p | {"drop": "plain", "drop_shape": "bar"}


def _params(spec, style: str, size: float) -> dict:
    if style == "stud":
        return _solid_params(spec, size)
    if style == "drop":
        return _drop_params(spec, size)
    if style == "chandelier":
        p = _drop_params(spec, size)
        drops = p.get("drops", STRANDS)
        return p | {"strands": drops if 2 <= drops <= 7 else STRANDS}
    if style == "climber":
        return _field_params(spec, {"size": max(size, 18.0), "width": 2.4, "thick": 1.4})
    if style == "cuff":
        return _field_params(spec, {"inner_d": CUFF_SIZE, "width": CUFF_WIDTH, "thick": CUFF_THICK})
    inner = HOOP_SIZE.get(spec.piece.type.rsplit(".", 1)[0] if spec.piece.type.count(".") > 1 else spec.piece.type,
                          HOOP_SIZE["earring.hoop"])
    hoop = _field_params(spec, {"inner_d": inner, "width": HOOP_WIDTH, "thick": HOOP_THICK})
    if _group(spec, "drop")[1] is None:
        return hoop
    hung = {k: v for k, v in _drop_params(spec, size).items() if k not in ("top", "top_stone")}
    return hoop | {"drops": 1} | hung


def _covers(spec, params: dict) -> list[str]:
    """The reading's asks this element's metal answers (cad.coverage keys)."""
    covers = [f"finding:{f.type}" for f in spec.findings
              if f.type.removeprefix("finding.").split(".")[0] in (*FITTING_WORDS, *HUNG_FINDINGS)]
    if params.get("body") == "form":
        words = set(dict(FORM_WORDS).get(params["form"], ()))
        covers += [f"motif:{m}" for m in spec.motifs if words & set(re.split(r"[^a-z]+", m.lower()))]
    if params.get("body") == "figure":
        covers += [f"motif:{m}" for m in spec.motifs]
    if params.get("body") == "head":
        covers += ["head.style", "head.gallery"]
    if params.get("field_group") is not None or params.get("drop") == "pave":
        covers += [f"technique:{t}" for t in spec.techniques if "pave" in t.lower()]
    return covers


def design(spec, fit=None, *, id_mm: float | None = None, us_size=None, karat: int = 18,
           overrides: dict | None = None, stone_type: str | None = None) -> DesignIntent:
    """The intent of a pair of earrings. An earring has no finger: fit, id_mm and us_size do not apply."""
    style = style_of(spec)
    fitting, why = fitting_of(spec, style)
    size = size_of(spec)
    params = _params(spec, style, size.mm)
    if fitting:
        params["fitting"] = fitting
    params |= (overrides or {}).get("body", {})
    element = Element("body", "ornament", f"earring.{style}", "earring", params, covers=_covers(spec, params))
    it = DesignIntent(spec.piece.type, None, karat, spec.metal.colour if spec.metal.colour else "yellow", "mirror",
                      category="earring")
    it.elements = [element]
    made = EBU.one_earring({"name": element.name, "template": element.template, "params": params}, karat,
                           fit if hasattr(fit, "mesh") else None)
    left, right = EBU.pair(made)
    it.stones = [StoneIntent(s.shape, s.size_mm, s.position, s.direction, group=g, part=item.name, setting=s.setting,
                             x_axis=s.x_axis)
                 for item in (*left, *right) for s, g in item.stones]
    it.cast_bodies = len(left) + len(right)
    it.counts = coverage.counts(spec, it.stones, {i: 2 * int(g.count) for i, g in enumerate(spec.stones)})
    it.missing = coverage.gaps(spec, it.elements, it.counts)
    it.report = [{"element": "body", "built": f"a pair of {style} earrings", "why": why, **size.as_report()}]
    if fitting:
        it.notes.append(f"fitting {fitting}: {why}")
    if stone_type:
        it.notes.append(f"stone_type {stone_type}: earring seats are not adapted to it (not built yet)")
    return it
