"""Phase 3c: concept-preserving design variations (PLAN.md §2 "Variation loop", §3 Phase 3c).

A customer uploads one piece (say a famous bracelet) and asks for variations that keep the concept while the
pattern, engraving, stones or metal colour change. Three steps:

(a) **Plan** (`plan_variations`): from a DesignSpec (`engine/design_spec.py`, the dict form is enough), use
    `knowledge/expert/design_vocabulary/variation_grammar.yaml` to propose 3-6 variations. Each variation is a
    list of `Edit`s to VARIABLE attributes only; concept attributes are locked and every plan is checked by
    `assert_concept_kept`. A request that touches a concept attribute is never refused: it is returned in
    `declined` with an offer to start "a new design based on this one" (grammar procedure step 2).
(b) **Concept images** (`generate_concept_images`): one image per variation.
    - metal colour is a material change only (grammar: "render/material change only"), so it is done
      locally and exactly by `recolour_metal` (free, the geometry cannot drift);
    - everything else goes to Tripo's V3 image-to-image (`TripoImageClient`, international region first),
      with a prompt that names what must stay and the one thing that changes (`image_prompt`).
    Every paid call goes through a `CreditBudget` ledger with a hard cap, so development spending is bounded.
(c) **Hand-off** (`choose` / `to_image_to_3d`): the chosen variation's image and its edited DesignSpec re-enter
    the pipeline at the Tripo image-to-3D step.

Job entry point for `engine/job.py` and the web app: `run_job(job) -> dict` and `choose(result, variation_id)`.
Everything returned is JSON-serialisable. Brand resemblance is carried as a flag only, never a refusal
(founder ledger #20; legal work deferred, #21).

The DesignSpec carries no millimetres, so the grammar's coupled dependents (head from stone, halo from centre,
pitch from count) are recomputed downstream by `engine/recommend.py` from the edited spec; each edit lists them.
"""
from __future__ import annotations

import copy
import io
import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
GRAMMAR_PATH = ROOT / "knowledge" / "expert" / "design_vocabulary" / "variation_grammar.yaml"

MIN_VARIATIONS, MAX_VARIATIONS = 3, 6
GOLD_COLOURS = ("yellow", "rose", "white")  # the product is always gold (founder ledger #38/#40)

# Which attribute gives the most visible change, used after the family's own `surface` order.
GENERIC_PRIORITY = ("stone_colour", "pattern_swap", "stone_shape", "engraving", "shank_style", "setting_style",
                    "texture_finish", "milgrain_edges", "proportions", "stone_size", "stone_count")
# Free-text tokens in the grammar's `families.*.surface` lists that are not attribute names.
SURFACE_ALIASES = {"centre shape": "stone_shape", "halo stone colour": "stone_colour", "head elements": "stone_shape",
                   "stone eyes/colour": "stone_colour", "pave on/off": "setting_style", "petal count": "stone_count",
                   "stone size": "stone_size", "wire gauge": "proportions", "profile": "proportions",
                   "stone_count in the band": "stone_count", "pattern_swap of the table": "pattern_swap"}
CONCEPT_PIECE_WORDS = ("ring", "pendant", "necklace", "earring", "bracelet", "bangle", "brooch")


# ---------------------------------------------------------------------------------------------------------
# Grammar and DesignSpec access (dict form; a design_spec.DesignSpec is converted with .to_dict())
# ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def grammar() -> dict:
    with open(GRAMMAR_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def as_dict(spec) -> dict:
    d = spec.to_dict() if hasattr(spec, "to_dict") else spec
    if not isinstance(d, dict) or "piece" not in d:
        raise ValueError("a DesignSpec (or its dict form with a 'piece') is required")
    return copy.deepcopy(d)


def family(piece_type: str) -> str | None:
    """The most specific `families` entry covering this piece type (ring.eternity.half -> ring.eternity)."""
    fams, t = grammar()["families"], piece_type
    while t:
        if t in fams:
            return t
        t = t.rpartition(".")[0]
    return None


def classify(spec: dict) -> tuple[list[str], list[str]]:
    """(concept, variable) attribute names. A spec that already carries them (design_spec.finalize) is
    trusted; otherwise the same rules as design_spec.classify_fields are applied."""
    if spec.get("concept") or spec.get("variable"):
        return list(spec.get("concept", [])), [v for v in spec.get("variable", []) if v != "size"]
    attrs = grammar()["attributes"]
    concept = [k for k, a in attrs.items() if a["class"] == "concept"]
    variable = [k for k, a in attrs.items() if a["class"] in ("free", "bounded") and k != "size"]

    def lock(k):
        if k in variable:
            variable.remove(k)
            concept.append(k)

    shank, head = spec.get("shank") or {}, spec.get("head") or {}
    ptype = spec["piece"]["type"]
    if shank.get("style") in ("shank.split", "shank.bypass", "shank.crossover", "shank.wire_bundle") or shank.get("open"):
        lock("shank_style")
    if ptype.startswith("ring.signet"):
        lock("shank_style")
    if head.get("style") == "head.prong_6" and ptype.startswith("ring.solitaire"):
        lock("setting_style")
    if not spec.get("stones"):
        variable = [k for k in variable if not (k.startswith("stone_") or k == "setting_style")]
    if spec["piece"]["category"] != "ring":
        variable = [k for k in variable if k != "shank_style"]
    return concept, variable


def surface_order(spec: dict) -> list[str]:
    """Variable attributes in the order this family's designers vary them (grammar `families.*.surface`),
    then GENERIC_PRIORITY. Only attributes that are variable for this spec are returned."""
    _, variable = classify(spec)
    fam = family(spec["piece"]["type"])
    order: list[str] = []
    for tok in (grammar()["families"].get(fam, {}).get("surface", []) if fam else []):
        tok = str(tok).strip()
        name = next((a for a in grammar()["attributes"] if tok.startswith(a)), None)
        name = name or next((v for k, v in SURFACE_ALIASES.items() if tok.startswith(k)), None)
        if name and name not in order:
            order.append(name)
    order += [a for a in GENERIC_PRIORITY if a not in order]
    return [a for a in order if a in variable and a != "metal_colour"]


def concept_signature(spec: dict, edited: str | None = None) -> dict:
    """The facts that make this design itself. `edited` relaxes only what that attribute legitimately moves
    (a pattern swap may replace ornament motifs; a setting change may change the head style)."""
    concept, _ = classify(spec)
    stones = spec.get("stones") or []
    focal = [(g["role"], g["count"]) for g in stones if g["role"] in ("centre", "side", "station", "eye")]
    sig = {
        "piece": (spec["piece"]["category"], spec["piece"]["type"]),
        "symmetry": spec.get("symmetry"),
        "openwork": spec.get("openwork"),
        "layout": sorted((g["role"], g["arrangement"]) for g in stones),
        "focal_count": sorted(focal),
        "has_stones": bool(stones),
    }
    if edited != "pattern_swap":
        sig["motifs"] = sorted(spec.get("motifs") or [])
    if edited != "setting_style" and edited != "shank_style":
        sig["head"] = (spec.get("head") or {}).get("style")
    if "shank_style" in concept:
        sig["shank"] = (spec.get("shank") or {}).get("style")
    if "setting_style" in concept:
        sig["settings"] = sorted({g["setting"] for g in stones})
    if "stone_shape" in concept:
        sig["shapes"] = sorted({g["shape"] for g in stones})
    return sig


class ConceptLockError(ValueError):
    pass


def assert_concept_kept(source: dict, variant: dict, edited: str | None = None) -> None:
    a, b = concept_signature(source, edited), concept_signature(variant, edited)
    diff = {k: (a[k], b.get(k)) for k in a if a[k] != b.get(k)}
    if diff:
        raise ConceptLockError(f"variation changes concept facts: {diff}")


# ---------------------------------------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Edit:
    attribute: str  # variable attribute name from the grammar
    path: str  # where in the spec: "metal.colour", "stones[0].colour", "techniques", ...
    old: Any
    new: Any
    coupled: list[str] = field(default_factory=list)  # dependents recompute downstream (grammar `coupled`)


@dataclass
class Variation:
    id: str
    attribute: str
    title: str  # customer-facing, one line
    change: str  # the one change, as an instruction for the image model
    edits: list[Edit]
    spec: dict  # the edited DesignSpec (dict)
    method: str  # "recolour" (local, exact, free) | "image_edit" (Tripo image-to-image)
    prompt: str = ""
    recolour: dict | None = None  # {"from": colour, "to": colour}
    flags: list[str] = field(default_factory=list)


@dataclass
class VariationPlan:
    family: str | None
    concept: list[str]
    variable: list[str]
    concept_text: str
    variations: list[Variation]
    declined: list[dict] = field(default_factory=list)  # requests that touch the concept: offered as new designs
    flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _get(d: dict, path: str):
    cur: Any = d
    for part in re.findall(r"[^.\[\]]+", path):
        cur = cur[int(part)] if part.isdigit() else cur.get(part) if isinstance(cur, dict) else None
        if cur is None:
            return None
    return cur


def _set(d: dict, path: str, value) -> None:
    parts = re.findall(r"[^.\[\]]+", path)
    cur: Any = d
    for part in parts[:-1]:
        cur = cur[int(part)] if part.isdigit() else cur.setdefault(part, {})
    last = parts[-1]
    if last.isdigit():
        cur[int(last)] = value
    else:
        cur[last] = value


def _main_group(spec: dict) -> int | None:
    stones = spec.get("stones") or []
    if not stones:
        return None
    order = {r: i for i, r in enumerate(("centre", "station", "side", "eye", "halo", "accent", "melee"))}
    return min(range(len(stones)), key=lambda i: (order.get(stones[i]["role"], 9), -(stones[i].get("size_rel") or 0)))


def _coupled(attr: str) -> list[str]:
    return [str(c) for c in grammar()["attributes"][attr].get("coupled", [])]


def describe(spec: dict) -> str:
    """Plain-language description of the concept (what must not change), used in prompts and the UI."""
    p = spec["piece"]
    rest = p["type"].split(".", 1)[1] if "." in p["type"] else ""
    parts = [f"{rest.replace('.', ' ').replace('_', ' ')} {p['category']}".strip()]
    for g in spec.get("stones") or []:
        n = g["count"]
        if n == 1:
            parts.append(f"a single {g['shape']} {g['role']} stone ({g['setting']} set)")
        else:
            parts.append(f"{n} {g['shape']} {g['role']} stones in a {g['arrangement'].replace('_', ' ')} "
                         f"({g['setting']} set)")
    motifs = [m.split(":" if m.startswith("custom:") else ".", 1)[-1].replace("_", " ") for m in spec.get("motifs") or []]
    if motifs:
        parts.append("motif: " + ", ".join(motifs))
    sh = spec.get("shank") or {}
    if sh.get("style"):
        parts.append(f"{sh['style'].split('.', 1)[1].replace('_', ' ')} shank")
    if spec.get("openwork"):
        parts.append("openwork")
    return "; ".join(parts)


def _cand_stone_colour(spec):
    i = _main_group(spec)
    if i is None:
        return []
    g = spec["stones"][i]
    out = []
    # name every other stone group as staying (calibration: a halo was dropped when only the centre was named)
    others = [h for j, h in enumerate(spec["stones"]) if j != i]
    keep = "".join(f"; the {h['count']} {h['role']} stone{'s' if h['count'] > 1 else ''} stay exactly as they are, "
                   f"{h.get('colour', 'colourless')} and in place" for h in others)
    for col in ("emerald green", "ruby red", "sapphire blue", "pink sapphire"):
        if col.split()[0] not in str(g.get("colour", "")).lower():
            many = g["count"] > 1
            who = f"the {g['role']} stone{'s' if many else ''}"
            out.append((f"{col.split()[0].capitalize()} {g['role']} stone{'s' if many else ''}",
                        f"make {who} {'' if many else 'an ' if col[0] in 'aeiou' else 'a '}{col} gemstone{'s' if many else ''} "
                        f"(same cut, same size, same setting){keep}",
                        [Edit("stone_colour", f"stones[{i}].colour", g.get("colour"), col)]))
    return out


SHAPE_SWAP = {"round": "oval", "oval": "cushion", "cushion": "oval", "princess": "cushion", "pear": "marquise",
              "marquise": "pear", "emerald": "oval", "radiant": "oval", "asscher": "cushion", "heart": "pear"}
# what the new outline must look like (calibration: "cushion cut" alone left small princess stones unchanged)
SHAPE_LOOK = {"oval": "a smooth elongated oval outline with no corners", "cushion": "a square outline with clearly "
              "rounded corners and softly curved sides", "marquise": "a long boat outline with two pointed ends",
              "pear": "a teardrop outline, one rounded end and one point", "round": "a circular outline"}
EMPTY_SETTING = ("If a setting is shown empty in the image, show it set with the new stone. ")
PRONGS = {"round": 4, "oval": 4, "cushion": 4, "princess": 4, "pear": 5, "marquise": 6, "heart": 5}


def _cand_stone_shape(spec):
    i = _main_group(spec)
    if i is None:
        return []
    g = spec["stones"][i]
    new = SHAPE_SWAP.get(g["shape"])
    if not new:
        return []
    edits = [Edit("stone_shape", f"stones[{i}].shape", g["shape"], new, _coupled("stone_shape"))]
    if g["setting"] == "prong" and g.get("prongs") and g["count"] == 1:
        edits.append(Edit("stone_shape", f"stones[{i}].prongs", g["prongs"], max(g["prongs"], PRONGS[new])))
    if g["role"] == "centre" and any(h["role"] == "halo" for h in spec["stones"]):
        edits[0].coupled.append("halo outline follows the new centre shape")
    many = g["count"] > 1
    return [(f"{new.capitalize()}-cut {g['role']} stone{'s' if many else ''}",
             f"change the {g['role']} stone{'s' if many else ''} from {g['shape']} cut to {new} cut, "
             f"{SHAPE_LOOK.get(new, new)}, clearly different from the old {g['shape']} outline "
             f"(same size, same setting style, same count)", edits)]


def _cand_stone_size(spec):
    i = _main_group(spec)
    if i is None or not spec["stones"][i].get("size_rel") or spec["stones"][i]["count"] != 1:
        return []
    g = spec["stones"][i]
    new = round(min(g["size_rel"] * 1.15, 0.45 if g.get("size_ref", "finger_id") == "finger_id" else 1.9), 3)
    return [(f"Larger {g['role']} stone", f"make the {g['role']} stone about 15% larger (one calibrated step)",
             [Edit("stone_size", f"stones[{i}].size_rel", g["size_rel"], new, _coupled("stone_size"))])]


def _cand_stone_count(spec):
    for i, g in enumerate(spec.get("stones") or []):
        if g["role"] in ("accent", "melee") and g["arrangement"] in ("row", "graduated_row", "line") and g["count"] >= 2:
            new = g["count"] + 2
            return [(f"Two more {g['role']} stones", f"add one more {g['role']} stone at each end of the row",
                     [Edit("stone_count", f"stones[{i}].count", g["count"], new, _coupled("stone_count"))])]
    return []


def _cand_setting_style(spec):
    i = _main_group(spec)
    if i is None:
        return []
    g = spec["stones"][i]
    swap = {"prong": "bezel", "bezel": "prong"} if g["role"] in ("centre", "side", "station") else \
        {"pave": "channel", "channel": "pave"}
    new = swap.get(g["setting"])
    if not new:
        return []
    edits = [Edit("setting_style", f"stones[{i}].setting", g["setting"], new),
             Edit("setting_style", f"stones[{i}].prongs", g.get("prongs"), None if new != "prong" else 4)]
    if g["role"] == "centre" and spec.get("head"):
        hs = spec["head"].get("style")
        edits.append(Edit("setting_style", "head.style", hs, "head.bezel" if new == "bezel" else "head.prong_4"))
    return [(f"{new.capitalize()}-set {g['role']} stone{'s' if g['count'] > 1 else ''}",
             f"change how the {g['role']} stone{'s are' if g['count'] > 1 else ' is'} held from a {g['setting']} "
             f"setting to a {new} setting", edits)]


# surface ornament motifs a pattern swap may replace, and the replacement patterns (same scale class)
PATTERNS = {"motif.scroll": "flowing scrolls", "motif.acanthus": "acanthus leaves", "motif.swirl": "swirls",
            "motif.garland": "a leafy garland", "motif.star_rosette": "Art Deco geometric rosettes",
            "motif.fleur_de_lis": "fleurs-de-lis"}
PATTERN_TARGETS = ("motif.star_rosette", "motif.garland", "motif.scroll")
TECHNIQUE_WORDS = {"filigree": "filigree", "granulation": "granulation", "engraving.relief_cast": "cast relief",
                   "relief.repousse_style": "repousse relief", "guilloche": "guilloche pattern",
                   "openwork.lattice": "lattice openwork"}
ORNAMENT_TECHNIQUES = ("filigree", "granulation", "engraving.relief_cast", "relief.repousse_style", "guilloche",
                       "openwork.lattice")


def _cand_pattern_swap(spec):
    motifs = spec.get("motifs") or []
    orn = [m for m in motifs if m in PATTERNS]
    if orn:  # every ornament motif gives way to ONE new pattern that the piece does not have yet
        new = next(t for t in PATTERN_TARGETS if t not in motifs)
        words = PATTERNS[new]
        keep = [m for m in motifs if m not in orn]
        names = [PATTERNS[m] for m in orn]
        old_words = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        return [(f"{words[0].upper()}{words[1:]} pattern",
                 f"replace the {old_words} surface ornament with {words}, covering the same area at the same relief "
                 f"height", [Edit("pattern_swap", "motifs", motifs, keep + [new])])]
    tech = spec.get("techniques") or []
    for t in tech:
        if t in ORNAMENT_TECHNIQUES:
            new = "guilloche" if t != "guilloche" else "engraving.relief_cast"
            words = "an engine-turned guilloche pattern" if new == "guilloche" else "a cast floral relief"
            return [(f"{'Guilloche' if new == 'guilloche' else 'Floral relief'} pattern",
                     f"replace the {TECHNIQUE_WORDS[t]} ornament with {words} on the same area",
                     [Edit("pattern_swap", "techniques", tech, [new if x == t else x for x in tech])])]
    if spec["piece"]["type"].startswith("ring.signet"):
        return [("Engraved crest on the table", "decorate the flat signet table with an engraved heraldic crest",
                 [Edit("pattern_swap", "techniques", tech, tech + ["engraving.bright_cut"])])]
    return []


def _cand_engraving(spec):
    tech = spec.get("techniques") or []
    if any(t.startswith("engraving.") for t in tech):
        return []
    ptype, cat = spec["piece"]["type"], spec["piece"]["category"]
    if ptype.startswith("ring.signet"):
        where, words = "the flat table", "an engraved monogram (initials) on the flat table"
    elif cat == "ring":
        where, words = "the band", "fine hand-engraved scrollwork along the outer sides of the band"
    elif cat == "bracelet":
        where, words = "the outer surface", "a fine hand-engraved scroll pattern on the outer metal surface"
    else:
        where, words = "the metal frame", "a fine hand-engraved border on the visible metal frame"
    return [(f"Engraving on {where}", f"add {words}; nothing else changes",
             [Edit("engraving", "techniques", tech, tech + ["engraving.hand"])])]


def _cand_texture_finish(spec):
    fin = (spec.get("metal") or {}).get("finish") or ["high_polish"]
    new = "hammered" if not spec.get("stones") or spec["piece"]["type"].startswith(("ring.band", "ring.signet")) \
        else "satin"
    if new in fin:
        return []
    words = {"hammered": "a hand-hammered faceted texture", "satin": "a soft satin brushed finish"}[new]
    return [(f"{new.capitalize()} finish", f"give the metal surfaces {words} instead of mirror polish",
             [Edit("texture_finish", "metal.finish", fin, [new])])]


def _cand_milgrain(spec):
    tech = spec.get("techniques") or []
    if "milgrain" in tech:
        return []
    return [("Milgrain edges", "add a fine row of milgrain beads along the outer metal edges (vintage detail)",
             [Edit("milgrain_edges", "techniques", tech, tech + ["milgrain"])])]


def _cand_shank_style(spec):
    sh = spec.get("shank") or {}
    if not sh:
        return []
    new = "shank.plain" if sh.get("style") in ("shank.pave", "shank.channel") else "shank.pave"
    if new == sh.get("style"):
        return []
    words = "a plain polished band" if new == "shank.plain" else "a row of small pave diamonds along the band"
    return [(f"{'Plain' if new == 'shank.plain' else 'Pave'} band", f"change the band to {words}; the head is unchanged",
             [Edit("shank_style", "shank.style", sh.get("style"), new)])]


WIDTHS = ("thin", "medium", "wide", "very_wide")


def _cand_proportions(spec):
    sh = spec.get("shank")
    if sh and sh.get("width_class") in WIDTHS:
        k = WIDTHS.index(sh["width_class"])
        new = WIDTHS[k - 1] if k > 0 else WIDTHS[1]
        word = "slimmer" if WIDTHS.index(new) < k else "wider"
        return [(f"{word.capitalize()} version", f"make the band about 20% {word}; everything else the same",
                 [Edit("proportions", "shank.width_class", sh["width_class"], new, _coupled("proportions"))])]
    return [("Slimmer version", "make the piece about 20% slimmer in width and section; same design",
             [Edit("proportions", "notes", spec.get("notes", ""), (spec.get("notes", "") + " [variation: -20% width]").strip(),
                   _coupled("proportions"))])]


CANDIDATES = {"stone_colour": _cand_stone_colour, "stone_shape": _cand_stone_shape, "stone_size": _cand_stone_size,
              "stone_count": _cand_stone_count, "setting_style": _cand_setting_style,
              "pattern_swap": _cand_pattern_swap, "engraving": _cand_engraving, "texture_finish": _cand_texture_finish,
              "milgrain_edges": _cand_milgrain, "shank_style": _cand_shank_style, "proportions": _cand_proportions}


WARM_STONE_WORDS = ("orange", "yellow", "citrine", "champagne", "brown", "cognac", "pink", "morganite", "red", "ruby",
                    "garnet", "topaz", "amber", "peach")


def can_recolour(spec: dict) -> bool:
    """A local metal recolour is exact only when the source metal is gold-coloured AND no stone shares the gold
    hue range (calibration: an orange citrine turned yellow with the metal). Otherwise the image model does it."""
    if (spec.get("metal") or {}).get("colour", "yellow") not in ("yellow", "rose", "two_tone"):
        return False
    return not any(w in str(g.get("colour", "")).lower() for g in spec.get("stones") or [] for w in WARM_STONE_WORDS)


def _metal_candidates(spec, avoid=()):
    cur = (spec.get("metal") or {}).get("colour", "yellow")
    if cur == "two_tone":  # yellow + secondary: the yellow part changes, the secondary stays
        sec = (spec.get("metal") or {}).get("secondary") or "white"
        return [] if "rose" in avoid else [(f"Rose and {sec} gold", f"make the yellow gold parts rose gold",
                                            [Edit("metal_colour", "metal.colour", cur, "rose")])]
    out = []
    for col in GOLD_COLOURS:
        if col != cur and col not in avoid:
            out.append((f"{col.capitalize()} gold", f"make the metal {col} gold",
                        [Edit("metal_colour", "metal.colour", cur, col)]))
    return out


REQUEST_WORDS = [  # (regex, attribute) for free-text requests; first match wins per clause
    (r"\b(rose|pink) gold|white gold|yellow gold|metal colou?r|two[- ]tone", "metal_colour"),
    (r"emerald|ruby|sapphire|\b(green|red|blue|pink)\b|black stone|colou?r(ed)? stone|gem colou?r", "stone_colour"),
    (r"\bshape\b|oval|pear|princess|cushion|marquise|radiant|heart[- ]shaped", "stone_shape"),
    (r"bigger|larger|smaller|carat", "stone_size"),
    (r"more stones|fewer stones|less stones", "stone_count"),
    (r"bezel|prong|claw|channel", "setting_style"),
    (r"engrav|monogram|initials|inscription|\btext\b", "engraving"),
    (r"pattern|ornament|scroll|floral|geometric|art deco|filigree", "pattern_swap"),
    (r"hammer|satin|brushed|matte|texture|finish|sandblast", "texture_finish"),
    (r"milgrain|vintage edge", "milgrain_edges"),
    (r"pave band|plain band|twisted|knife[- ]edge|shank|band style", "shank_style"),
    (r"wider|thinner|slimmer|thicker|chunkier|width", "proportions"),
]


def parse_request(text: str, spec: dict) -> tuple[list[str], list[dict]]:
    """Free text -> (variable attributes asked for, declined concept requests). Never refuses: a concept
    change becomes an offer of a new design."""
    t = text.lower()
    attrs, declined = [], []
    cat = spec["piece"]["category"]
    for w in CONCEPT_PIECE_WORDS:
        if re.search(rf"\b(into|as) an? {w}\b|\bmake it an? {w}\b", t) and not w.startswith(cat):
            declined.append({"request": text, "attribute": "piece_type",
                             "offer": f"Turning the {cat} into a {w} changes the design itself; we can start a new "
                                      f"{w} design based on this one."})
    if re.search(r"\b(add|remove) (a )?halo\b|\bdifferent (shape|outline) of the (piece|head)\b", t):
        declined.append({"request": text, "attribute": "layout_topology",
                         "offer": "That changes the layout that makes this design; we can start a new design based "
                                  "on this one."})
    for clause in re.split(r"[,;]| and | or ", t):
        for pat, attr in REQUEST_WORDS:
            if re.search(pat, clause):
                if attr not in attrs:
                    attrs.append(attr)
                break
    return attrs, declined


def image_prompt(spec: dict, change: str) -> str:
    """Instruction for the image-edit model: keep the concept, change one thing."""
    stone_edit = bool(spec.get("stones")) and ("stone" in change)
    return (f"Edit this jewelry product image. Change ONLY this: {change}. {EMPTY_SETTING if stone_edit else ''}"
            f"Keep everything else exactly as it is in the image: the same piece ({describe(spec)}), the same "
            f"outline and silhouette, the same number, size and arrangement of every element, the same proportions, "
            f"the same camera angle, lighting and plain background. Photorealistic studio product render of solid "
            f"{(spec.get('metal') or {}).get('colour', 'yellow')} gold jewelry. No hands, no text, no extra objects.")


def plan_variations(spec, n: int = 4, request: str | dict | list | None = None) -> VariationPlan:
    """3-6 concept-preserving variations, one variable attribute each.

    `request`: free text ("emerald stones and a hammered finish"), or {"attribute": ..., "value": ...}, or a
    list of either. Requested attributes come first; the rest follow the family's own variation order. One
    metal-colour variation (a local recolour) is always included when the source is gold."""
    src = as_dict(spec)
    n = max(MIN_VARIATIONS, min(MAX_VARIATIONS, int(n)))
    concept, variable = classify(src)
    fam = family(src["piece"]["type"])

    asked, declined, values = [], [], {}
    for r in (request if isinstance(request, list) else [request] if request else []):
        if isinstance(r, dict):
            a = r.get("attribute")
            if a in variable:
                asked.append(a)
                if r.get("value") is not None:
                    values[a] = r["value"]
            else:
                declined.append({"request": r, "attribute": a,
                                 "offer": "That attribute is part of the concept; we can start a new design based "
                                          "on this one."})
        else:
            got, dec = parse_request(str(r), src)
            declined += dec
            for a in got:
                if a in variable:
                    asked.append(a)
                else:
                    declined.append({"request": r, "attribute": a,
                                     "offer": f"{a.replace('_', ' ')} is part of what makes this design; we can start "
                                              f"a new design based on this one."})

    order = list(dict.fromkeys(asked + surface_order(src)))
    out: list[Variation] = []
    flags = [f"brand_resemblance:{b} (flag only, never blocks; acknowledgment logged at checkout)"
             for b in src.get("brand_markers") or []]

    def add(attr, title, change, edits, method="image_edit", recolour=None):
        v = copy.deepcopy(src)
        for e in edits:
            _set(v, e.path, copy.deepcopy(e.new))
        v["concept"], v["variable"] = concept, variable
        v.setdefault("notes", "")
        assert_concept_kept(src, v, attr)
        vid = f"v{len(out) + 1}"
        out.append(Variation(vid, attr, title, change, edits, v, method,
                             prompt="" if method == "recolour" else image_prompt(src, change), recolour=recolour,
                             flags=list(flags)))

    if "metal_colour" in variable:
        cur = (src.get("metal") or {}).get("colour", "yellow")
        want = values.get("metal_colour")
        cands = _metal_candidates(src)
        if want:
            cands = [c for c in cands if c[2][0].new == want] or cands
        if cands:
            title, change, edits = cands[0]
            if can_recolour(src):
                add("metal_colour", title, change, edits, "recolour", {"from": cur, "to": edits[0].new})
            else:  # white-metal source or warm-coloured stones: the image model does it
                add("metal_colour", title, change, edits)
    if "metal_colour" in order:
        order.remove("metal_colour")
    for attr in order:
        if len(out) >= n:
            break
        cands = CANDIDATES[attr](src)
        if attr in values:  # a requested value overrides the default pick when it applies cleanly
            for c in cands:
                if str(values[attr]).lower() in str(c[2][0].new).lower():
                    cands = [c]
                    break
            else:
                if cands:
                    e0 = cands[0][2][0]
                    cands = [(cands[0][0], cands[0][1].replace(str(e0.new), str(values[attr])),
                              [Edit(e0.attribute, e0.path, e0.old, values[attr], e0.coupled)] + cands[0][2][1:])]
        if cands:
            add(attr, *cands[0])
    # still short (stone-less, ornament-free pieces): a second metal colour
    for title, change, edits in _metal_candidates(src, avoid=[v.spec["metal"]["colour"] for v in out
                                                               if v.attribute == "metal_colour"]):
        if len(out) >= n or "metal_colour" not in variable:
            break
        cur = (src.get("metal") or {}).get("colour", "yellow")
        method = "recolour" if can_recolour(src) else "image_edit"
        add("metal_colour", title, change, edits, method, {"from": cur, "to": edits[0].new} if method == "recolour" else None)
    return VariationPlan(fam, concept, variable, describe(src), out, declined, flags)


# ---------------------------------------------------------------------------------------------------------
# Concept images: local metal recolour
# ---------------------------------------------------------------------------------------------------------

# target (hue degrees, saturation factor vs the source metal, value factor)
METAL_TARGET = {"yellow": (42.0, 1.0, 1.0), "rose": (16.0, 0.72, 1.0), "white": (40.0, 0.07, 1.04)}


def metal_mask(rgb: np.ndarray) -> np.ndarray:
    """Soft 0..1 weight of gold-coloured pixels: warm hue (rose to yellow) and visible saturation. Colourless
    stones, white backgrounds and shadows stay out."""
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV"), float)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    warm = ((h >= 0) & (h <= 65)) | (h >= 345)
    w = np.clip((s - 0.10) / 0.12, 0, 1) * warm * np.clip((v - 0.06) / 0.10, 0, 1)
    return np.asarray(Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)), float) / 255


def recolour_metal(img: Image.Image, target: str) -> Image.Image:
    """Exact metal-colour variation: shift the hue/saturation of the gold pixels only. The geometry, stones and
    background are untouched by construction."""
    if target not in METAL_TARGET:
        raise ValueError(f"unknown metal colour {target!r}")
    rgb = np.asarray(img.convert("RGB"))
    w = metal_mask(rgb)
    if (w > 0.5).sum() < 0.002 * w.size:
        raise ValueError("no gold-coloured pixels to recolour (white-metal source): use image_edit")
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV"), float)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1], hsv[..., 2]
    sel = w > 0.5
    src_h = float(np.median(((h[sel] + 30) % 360) - 30))
    th, sf, vf = METAL_TARGET[target]
    nh = (h + (th - src_h)) % 360
    ns = np.clip(s * sf, 0, 255)
    nv = np.clip(v * vf, 0, 255)
    out = np.stack([nh * 255 / 360, ns, nv], -1).astype(np.uint8)
    new_rgb = np.asarray(Image.fromarray(out, "HSV").convert("RGB"), float)
    blend = rgb * (1 - w[..., None]) + new_rgb * w[..., None]
    return Image.fromarray(np.clip(blend + 0.5, 0, 255).astype(np.uint8))


# ---------------------------------------------------------------------------------------------------------
# Concept images: Tripo V3 image-to-image, behind a credit budget
# ---------------------------------------------------------------------------------------------------------

class BudgetExceeded(RuntimeError):
    pass


class CreditBudget:
    """Ledger of paid calls with a hard cap. Persisted as JSON so the cap holds across runs and sessions:
    {"cap": 100, "spent": 0, "price_per_image": null, "calls": [...]}. `reserve` refuses a call that could take
    the total over the cap (using the measured price, or `default_estimate` before the first measurement)."""

    def __init__(self, path: str | os.PathLike | None = None, cap: float = 100.0, default_estimate: float = 10.0):
        self.path = Path(path) if path else None
        self.data = {"cap": cap, "spent": 0.0, "price_per_image": None, "calls": []}
        if self.path and self.path.exists():
            self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
        self.data["cap"] = min(float(self.data["cap"]), float(cap))
        self.default_estimate = default_estimate

    @property
    def spent(self) -> float:
        return float(self.data["spent"])

    @property
    def estimate(self) -> float:
        return float(self.data["price_per_image"] or self.default_estimate)

    def reserve(self, what: str) -> None:
        if self.spent + self.estimate > float(self.data["cap"]) + 1e-9:
            raise BudgetExceeded(f"{what}: {self.spent} spent + ~{self.estimate} would pass the cap "
                                 f"{self.data['cap']} credits")

    def record(self, **call) -> None:
        self.data["calls"].append({**call, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        self.data["spent"] = round(self.spent + float(call.get("credits") or 0), 3)
        self.save()

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, indent=1), encoding="utf-8")


class TripoError(RuntimeError):
    pass


class TripoImageClient:
    """Minimal Tripo V3 client for image-to-image (same conventions as tools/tripo_generate.py: the region is
    picked by a balance probe, international first; 401 by HTTP status; retry only 1007/2000/429/5xx)."""

    BASES = ("https://openapi.tripo3d.ai/v3", "https://openapi.tripo3d.com/v3")
    RETRY_CODES = {1007, 2000}

    def __init__(self, api_key: str | None = None, base: str | None = None, session=None, sleep=time.sleep):
        key = api_key or os.environ.get("TRIPO_API_KEY")
        if not key:
            raise TripoError("TRIPO_API_KEY is not set")
        self.hdr = {"Authorization": f"Bearer {key}"}
        if session is None:
            import requests
            session = requests.Session()
        self.http, self.base, self.sleep = session, base, sleep

    def _call(self, method, path, tries=5, base=None, **kw):
        url = f"{base or self.base}{path}"
        for attempt in range(tries):
            try:
                r = self.http.request(method, url, headers=self.hdr, timeout=kw.pop("timeout", 120), **kw)
            except Exception as e:  # network blip
                if attempt == tries - 1:
                    raise TripoError(f"network error at {url}: {e!r}")
                self.sleep(2 ** attempt * 3)
                continue
            try:
                body = r.json()
            except ValueError:
                body = {}
            if r.status_code == 200 and body.get("code") == 0:
                return body.get("data")
            if r.status_code == 401:
                raise TripoError(f"401 unauthorized at {url} (wrong key or region)")
            retry = r.status_code == 429 or r.status_code >= 500 or body.get("code") in self.RETRY_CODES
            if not retry or attempt == tries - 1:
                raise TripoError(f"HTTP {r.status_code} code {body.get('code')}: {body.get('message')} "
                                 f"| suggestion: {body.get('suggestion')}")
            self.sleep(2 ** attempt * 3)

    def connect(self) -> dict:
        for base in ([self.base] if self.base else self.BASES):
            try:
                bal = self._call("GET", "/account/balance", tries=2, base=base)
            except TripoError:
                continue
            self.base = base
            return bal
        raise TripoError("key rejected by both regions")

    def balance(self) -> float:
        return float((self._call("GET", "/account/balance") or {}).get("balance", 0))

    def usage(self, limit: int = 20) -> list[dict]:
        data = self._call("GET", "/account/usage", params={"limit": limit, "offset": 0})
        items = data.get("items") if isinstance(data, dict) else data
        return [x for x in items or [] if isinstance(x, dict)]

    def upload(self, path) -> str:
        p = Path(path)
        return self._call("POST", "/files", files={"file": (p.name, p.read_bytes())})["file_token"]

    def image_to_image(self, file_token: str, prompt: str, model: str) -> str:
        data = self._call("POST", "/generation/image-to-image", timeout=60,
                          json={"input": file_token, "prompt": prompt, "model": model})
        return data["task_id"]

    def wait(self, task_id: str, timeout_s: int = 900, poll_s: float = 4.0) -> dict:
        t0 = time.time()
        while True:
            d = self._call("GET", f"/tasks/{task_id}", timeout=60)
            if d["status"] == "success":
                return d
            if d["status"] not in ("queued", "running") or time.time() - t0 > timeout_s:
                raise TripoError(f"task {task_id} {d['status']} error {d.get('error_code')}: {d.get('error_message')}")
            self.sleep(poll_s)

    @staticmethod
    def image_url(task: dict) -> str:
        out = task.get("output") or {}
        for k in ("generated_image_url", "generated_image", "image_url", "image"):
            if isinstance(out.get(k), str) and out[k]:
                return out[k]
        raise TripoError(f"no image in task output keys {sorted(out)}")

    def download(self, url: str) -> bytes:
        r = self.http.get(url, timeout=300)
        r.raise_for_status()
        return r.content

    def credits_of(self, task_id: str, task: dict | None = None) -> float | None:
        """Price of one finished task: /account/usage first (the founder's check), then the task's own field."""
        try:
            for row in self.usage(50):
                if str(row.get("task_id")) == task_id and row.get("credits_consumed") is not None:
                    return float(row["credits_consumed"])
        except TripoError:
            pass
        if task and task.get("credits_consumed") is not None:
            return float(task["credits_consumed"])
        return None


DEFAULT_MODEL = "banana"  # Tripo V3 image-to-image model (Gemini image editing); seedream_v5 is the fallback


def generate_concept_images(plan: VariationPlan, photo, out_dir, client: TripoImageClient | None = None,
                            budget: CreditBudget | None = None, model: str = DEFAULT_MODEL,
                            only: list[str] | None = None, max_side: int = 1024) -> list[dict]:
    """One image per variation into `out_dir/<id>.png`. Existing images are kept (reruns never pay twice); a
    started paid task is resumed from `<id>.task.json`. Without a client, image_edit variations are skipped
    and reported as such. Returns one record per variation."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    src = Image.open(photo).convert("RGB")
    results = []
    for v in plan.variations:
        if only and v.id not in only:
            continue
        dst = out / f"{v.id}.png"
        rec = {"id": v.id, "attribute": v.attribute, "method": v.method, "image": str(dst), "credits": 0.0}
        if dst.exists():
            results.append({**rec, "status": "exists"})
            continue
        if v.method == "recolour":
            recolour_metal(src, v.recolour["to"]).save(dst)
            results.append({**rec, "status": "ok"})
            continue
        if client is None:
            results.append({**rec, "image": None, "status": "skipped: no image client"})
            continue
        meta = out / f"{v.id}.task.json"
        tid = None
        try:
            if meta.exists():
                tid = json.loads(meta.read_text())["task_id"]
            else:
                (budget or CreditBudget()).reserve(v.id)
                up = out / "_input.png"
                if not up.exists():
                    im = src.copy()
                    im.thumbnail((max_side, max_side))
                    im.save(up)
                tid = client.image_to_image(client.upload(up), v.prompt, model)
                meta.write_text(json.dumps({"task_id": tid, "model": model, "prompt": v.prompt}))
            task = client.wait(tid)
            img = Image.open(io.BytesIO(client.download(client.image_url(task)))).convert("RGB")
            img.save(dst)
            credits = client.credits_of(tid, task)
            if budget is not None:
                if credits is not None and not budget.data.get("price_per_image"):
                    budget.data["price_per_image"] = credits
                budget.record(task_id=tid, key=f"{out.name}/{v.id}", model=model,
                              credits=credits if credits is not None else budget.estimate,
                              measured=credits is not None)
            results.append({**rec, "status": "ok", "task_id": tid, "credits": credits, "model": model})
        except BudgetExceeded as e:
            results.append({**rec, "image": None, "status": f"budget: {e}"})
        except TripoError as e:
            if tid is not None:  # a submitted task may still be charged: book it, and let a rerun start afresh
                credits = client.credits_of(tid)
                if budget is not None:
                    budget.record(task_id=tid, key=f"{out.name}/{v.id}", model=model, failed=str(e)[:200],
                                  credits=credits if credits is not None else budget.estimate,
                                  measured=credits is not None)
                meta.unlink(missing_ok=True)
            results.append({**rec, "image": None, "status": f"error: {e}"})
    return results


# ---------------------------------------------------------------------------------------------------------
# Variation judge (PLAN Phase 3c exit): same concept, yet visibly different in the edited attribute
# ---------------------------------------------------------------------------------------------------------

VARIATION_RUBRIC = """\
You judge a design VARIATION against its SOURCE image. The variation was asked to change ONE attribute
(given as EDIT) and keep the concept. Score the variation against the source with the design-match rubric
criteria below, IGNORING the requested edit itself (a requested stone colour, metal colour, pattern, engraving
or finish change never lowers a score), then score the edit.

- piece_type 0/4, silhouette 0-4, motif 0-4, stone_layout 0-4, proportions 0-4, details 0-4: exactly as in
  engine/judge.py RUBRIC (same piece type; same outline; same principal motif and placement; same stone count
  and pattern; same proportions; secondary details).
- edit_visible 0-4: 4 = the requested change is clearly visible and correct; 2 = visible but partial or only
  roughly as asked; 0 = not visible or a different change.
- unrequested: list any change that was NOT asked for (added/removed elements, a different outline...);
  unrequested_major: true when such a change is one a customer would object to (a stone changing colour
  with the metal, a halo removed).
Give a one-sentence reason.
"""
VARIATION_CRITERIA = ("piece_type", "silhouette", "motif", "stone_layout", "proportions", "details")
STONE_EDITS = ("stone_shape", "stone_size", "stone_count", "setting_style")


def variation_verdict(j: dict, attribute: str) -> dict:
    """Deterministic pass rule. Concept kept = the rubric's concept criteria hold: same piece type,
    silhouette >= 3, motif >= 3, stone layout >= 3 (>= 2 when the edit is a stone shape/size/count/setting edit,
    which the rubric scores as "same pattern, different shape or count"), proportions >= 2 (any when the edit is
    `proportions`). `details` is free: pattern, engraving and finish edits change details by design.
    Visibly different = edit_visible >= 3. Clean = no major unrequested change (`unrequested_major`), even of a
    variable attribute: the customer must get the variation they picked. A variation passes when all three hold."""
    s = {k: int(j[k]) for k in VARIATION_CRITERIA}
    concept = (s["piece_type"] == 4 and s["silhouette"] >= 3 and s["motif"] >= 3
               and s["stone_layout"] >= (2 if attribute in STONE_EDITS else 3)
               and (attribute == "proportions" or s["proportions"] >= 2))
    visible = int(j["edit_visible"]) >= 3
    clean = not j.get("unrequested_major", False)  # e.g. a stone that changed colour with the metal
    return {"concept_kept": concept, "edit_visible": visible, "clean": clean, "passed": concept and visible and clean}


def set_verdict(verdicts: list[dict]) -> bool:
    """A variation set passes when every variation in it keeps the concept and shows its edit."""
    return bool(verdicts) and all(v["passed"] for v in verdicts)


# ---------------------------------------------------------------------------------------------------------
# Hand-off and job entry point
# ---------------------------------------------------------------------------------------------------------

def to_image_to_3d(variation: dict | Variation, image: str | None) -> dict:
    """What the image-to-3D step receives: the chosen concept image and its edited DesignSpec."""
    v = asdict(variation) if isinstance(variation, Variation) else variation
    if not image:
        raise ValueError(f"variation {v['id']} has no concept image yet")
    return {"stage": "image_to_3d", "image": image, "spec": v["spec"],
            "variation": {"id": v["id"], "attribute": v["attribute"], "title": v["title"],
                          "edits": v["edits"], "method": v["method"]},
            "flags": v.get("flags", [])}


def run_job(job: dict, client: TripoImageClient | None = None, budget: CreditBudget | None = None) -> dict:
    """Variation job for engine/job.py and the web app.

    job = {"spec": DesignSpec dict, "photo": path, "out_dir": path,
           "n": 4, "request": "emerald stones and a hammered finish" (optional),
           "generate": true, "model": "banana", "budget_path": path (optional), "budget_cap": 100 (optional)}
    Returns a JSON-serialisable result: the plan (concept, variable, declined, flags) and one entry per variation
    with its title, edits, edited spec and concept image (or why there is none)."""
    plan = plan_variations(job["spec"], job.get("n", 4), job.get("request"))
    images = {}
    if job.get("generate", True) and job.get("photo"):
        if budget is None and (job.get("budget_path") or job.get("budget_cap")):
            budget = CreditBudget(job.get("budget_path"), job.get("budget_cap", 100.0))
        if client is None and any(v.method == "image_edit" for v in plan.variations) and os.environ.get("TRIPO_API_KEY"):
            client = TripoImageClient()
            client.connect()
        recs = generate_concept_images(plan, job["photo"], job["out_dir"], client, budget, job.get("model", DEFAULT_MODEL))
        images = {r["id"]: r for r in recs}
    pd = plan.to_dict()
    for v in pd["variations"]:
        r = images.get(v["id"], {})
        v["image"], v["image_status"] = r.get("image"), r.get("status", "not generated")
    return {"stage": "variations", **pd, "credits_spent": budget.spent if budget else None}


CONTRACT_MAX = 4  # web/ENGINE_CONTRACT.md §3 `variations`: 2-4 variations


def to_contract(result: dict) -> tuple[dict, list[dict]]:
    """`run_job` output -> the web app's `variations` stage callback (web/ENGINE_CONTRACT.md §3):
    (result, files). `files` holds local paths under the contract file names; engine/job.py uploads them.
    Variations without an image are left out."""
    out, files = [], []
    for v in result["variations"]:
        if not v.get("image") or len(out) >= CONTRACT_MAX:
            continue
        name = f"variation_{v['id']}.png"
        out.append({"id": v["id"], "title": v["title"], "description": v["change"][0].upper() + v["change"][1:] + "."})
        out[-1]["image"] = name
        files.append({"name": name, "path": v["image"]})
    return {"variations": out}, files


def variation_spec(spec, variation_id: str, n: int = 4, request=None) -> dict:
    """The edited DesignSpec of a variation, for the `build` stage, which receives only the variation's id and
    image (contract `params.variation`). Planning is deterministic, so the same (spec, n, request) gives the same
    variations; pass the values the `variations` stage used."""
    for v in plan_variations(spec, n, request).variations:
        if v.id == variation_id:
            return v.spec
    raise KeyError(f"no variation {variation_id!r}")


def choose(result: dict, variation_id: str) -> dict:
    """The customer picked one: hand its image and edited spec to the image-to-3D step."""
    for v in result["variations"]:
        if v["id"] == variation_id:
            return to_image_to_3d(v, v.get("image"))
    raise KeyError(f"no variation {variation_id!r}")
