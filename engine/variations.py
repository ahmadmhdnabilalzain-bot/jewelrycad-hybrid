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
import sys
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import requests
import yaml
from PIL import Image, ImageFilter
import preprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import tripo_generate  # noqa: E402
from tripo_generate import TripoError, TripoRefused, TripoTaskFailed, TripoUnknownCharge, started_path  # noqa: E402
import model_answer

GRAMMAR_PATH = ROOT / "knowledge" / "expert" / "design_vocabulary" / "variation_grammar.yaml"

MIN_VARIATIONS, MAX_VARIATIONS = 3, 6
GOLD_COLOURS = ("yellow", "rose", "white")  # the product is always gold (founder ledger #38/#40)

# Which attribute gives the most visible change, used after the family's own `surface` order.
GENERIC_PRIORITY = ("stone_colour", "pattern_swap", "stone_shape", "engraving", "shank_style", "setting_style",
                    "texture_finish", "milgrain_edges", "proportions", "stone_size", "stone_count")
# Free-text tokens in the grammar's `families.*.surface` lists that are not attribute names.
# "pave on/off" is not a setting-style swap (pave <-> channel on a figure changes how it reads): no alias.
SURFACE_ALIASES = {"centre shape": "stone_shape", "halo stone colour": "stone_colour", "head elements": "stone_shape",
                   "stone eyes/colour": "stone_colour", "petal count": "stone_count",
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


def is_figurative(spec: dict) -> bool:
    """A figure (animal, mermaid, panther...) is the concept whatever the category (grammar ring.figurative:
    "the figure (species/character, pose)"): a figurative cuff or pendant follows the same lock."""
    head = (spec.get("head") or {}).get("style") or ""
    return (spec["piece"]["type"].startswith("ring.figurative") or head == "head.figurative"
            or any(str(x).startswith("style.figurative") for x in spec.get("styles") or []))


def spec_family(spec: dict) -> str | None:
    """The grammar family for a spec: its piece type's family, else ring.figurative for any figurative piece."""
    return family(spec["piece"]["type"]) or ("ring.figurative" if is_figurative(spec) else None)


def family_surface(fam: str | None) -> list[str]:
    """The attribute names of a family's `surface` list, in its order (free-text tokens via SURFACE_ALIASES;
    a token that names no attribute, such as "pave on/off", is skipped)."""
    out: list[str] = []
    for tok in (grammar()["families"].get(fam, {}).get("surface", []) if fam else []):
        tok = str(tok).strip()
        name = next((a for a in grammar()["attributes"] if tok.startswith(a)), None)
        name = name or next((v for k, v in SURFACE_ALIASES.items() if tok.startswith(k)), None)
        if name and name not in out:
            out.append(name)
    return out


def classify(spec: dict) -> tuple[list[str], list[str]]:
    """(concept, variable) attribute names. A spec that already carries them (design_spec.finalize) starts from
    them, otherwise from the grammar classes; the grammar's locks are then applied either way."""
    attrs = grammar()["attributes"]
    if spec.get("concept") or spec.get("variable"):
        concept = list(spec.get("concept", []))
        variable = [v for v in spec.get("variable", []) if v != "size"]
    else:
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
    # grammar step 1 ("mark concept attributes for the family; lock them"): where the family lists its own
    # surface, a BOUNDED attribute outside that list is concept for it (a figurative eye stone keeps its shape,
    # a signet keeps its shank). FREE attributes (colours, engraving, finish, milgrain) stay variable.
    fam_surface = family_surface(spec_family(spec))
    if fam_surface:
        for k in [k for k in variable if attrs.get(k, {}).get("class") == "bounded" and k not in fam_surface]:
            lock(k)
    if not spec.get("stones"):
        variable = [k for k in variable if not (k.startswith("stone_") or k == "setting_style")]
    if spec["piece"]["category"] != "ring":
        variable = [k for k in variable if k != "shank_style"]
    return concept, variable


def surface_order(spec: dict) -> list[str]:
    """Variable attributes in the order this family's designers vary them (grammar `families.*.surface`),
    then GENERIC_PRIORITY. Only attributes that are variable for this spec are returned."""
    _, variable = classify(spec)
    order = family_surface(spec_family(spec))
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
    cur = str(g.get("colour", "")).lower()
    for col in ("emerald green", "ruby red", "sapphire blue", "pink sapphire"):
        # skip a colour the stones already have (green eyes -> "emerald green" would be no visible change)
        if not any(w in cur for w in col.split()):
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


# Tripo V3 image-to-image models (the `model` field of /generation/image-to-image). Each takes the same
# input image + prompt; they differ in how they read the prompt:
#   banana       Gemini image editing: follows a written instruction ("change only X, keep Y") well; the default.
#   chat_image   GPT image editing: strongest at local geometric edits (a new stone outline on small stones),
#                but re-renders the whole picture, so the keep-list must be explicit.
#   seedream_v5  Seedream: reads the prompt as a description of the TARGET image; best for surface edits
#                (pattern, finish, colour) when phrased as "the same photo of ..., with ...".
# The API's own ids (HTTP 400 code 1004 lists them: banana, banana2, banana_pro, chat_image_1, chat_image_1.5,
# chat_image_2, chat_image_2.5_*, seedream...); the bare name "chat_image" is rejected (round 2, issue #121).
CHAT_IMAGE = "chat_image_2"
IMAGE_MODELS = ("banana", CHAT_IMAGE, "seedream_v5")
DEFAULT_MODEL = "banana"
# candidate order per attribute when the judge rejects a candidate (the next one tries another model)
MODEL_LADDER = {"stone_shape": ("banana", CHAT_IMAGE, "seedream_v5"),
                "stone_size": ("banana", CHAT_IMAGE), "stone_count": ("banana", CHAT_IMAGE),
                "setting_style": ("banana", CHAT_IMAGE)}
DEFAULT_LADDER = ("banana", "seedream_v5", CHAT_IMAGE)


def model_ladder(attribute: str, first: str | None = None) -> tuple[str, ...]:
    lad = MODEL_LADDER.get(attribute, DEFAULT_LADDER)
    if first and first in IMAGE_MODELS:
        lad = (first,) + tuple(m for m in lad if m != first)
    return lad


def keep_list(spec: dict, attribute: str | None = None) -> list[str]:
    """Every concept element named one by one (calibration: an element that is not named can be dropped, as
    the halo was in round 1). The edited attribute's own element is described by the change, not here."""
    out = [f"the piece itself: {describe(spec)}"]
    for g in spec.get("stones") or []:
        n, many = g["count"], g["count"] > 1
        col = g.get("colour") or "colourless"
        what = (f"the {n} {g['role']} stones" if many else f"the {g['role']} stone")
        if attribute == "stone_colour" or attribute in STONE_EDITS:
            out.append(f"{what}: same number and same positions")
        else:
            out.append(f"{what}: {col}, {g['shape']} cut, {g['setting']} set, same number and positions")
    for m in spec.get("motifs") or []:
        if attribute != "pattern_swap":
            out.append(f"the {m.split(':' if m.startswith('custom:') else '.', 1)[-1].replace('_', ' ')} motif")
    if attribute != "metal_colour":
        out.append(f"the {(spec.get('metal') or {}).get('colour', 'yellow')} gold colour of the metal")
    out += ["the outline and silhouette of the piece", "the proportions and the thickness of every part",
            "the camera angle, framing, lighting and the plain background"]
    return out


def image_prompt(spec: dict, change: str, attribute: str | None = None, model: str = DEFAULT_MODEL,
                 hint: str = "") -> str:
    """Instruction for the image-edit model: keep the concept, change one thing. `hint` carries the judge's
    reason when an earlier candidate was rejected (so the retry is told what went wrong)."""
    stone_edit = bool(spec.get("stones")) and ("stone" in change)
    groups = spec.get("stones") or []
    small = stone_edit and any(g["count"] > 1 or (g.get("size_rel") or 1) < 0.3 for g in groups)
    metal = (spec.get("metal") or {}).get("colour", "yellow")
    must = "; ".join(keep_list(spec, attribute))
    extra = ""
    if small:
        extra += ("The stones are small in this image: apply the change to EVERY affected stone and make the "
                  "new look obvious at this image size. ")
    if attribute == "metal_colour":
        extra += "Only the metal changes colour: every gemstone keeps its exact colour. "
    if hint:
        extra += f"A previous attempt was rejected because: {hint}. Avoid that. "
    if model == "seedream_v5":  # describes the target picture
        return (f"The same studio product photo of this {metal} gold jewelry piece, identical in every way except: "
                f"{change}. {EMPTY_SETTING if stone_edit else ''}{extra}Identical: {must}. Photorealistic, "
                f"no hands, no text, no extra objects.")
    if model.startswith("chat_image"):  # a full re-render: the keep-list goes first and is explicit
        return (f"Edit this jewelry product image. Keep EXACTLY as in the image: {must}. "
                f"Make only this one change: {change}. {EMPTY_SETTING if stone_edit else ''}{extra}"
                f"Photorealistic studio product render, same composition. No hands, no text, no extra objects.")
    return (f"Edit this jewelry product image. Change ONLY this: {change}. {EMPTY_SETTING if stone_edit else ''}"
            f"{extra}Keep everything else exactly as it is in the image: {must}. Photorealistic studio product "
            f"render of solid {metal} gold jewelry. No hands, no text, no extra objects.")


def plan_variations(spec, n: int = 4, request: str | dict | list | None = None,
                    exclude: list[str] | tuple = ()) -> VariationPlan:
    """3-6 concept-preserving variations, one variable attribute each.

    `request`: free text ("emerald stones and a hammered finish"), or {"attribute": ..., "value": ...}, or a
    list of either. Requested attributes come first; the rest follow the family's own variation order. One
    metal-colour variation (a local recolour) is always included when the source is gold.
    `exclude`: attributes whose candidates the judge rejected; they are skipped so the next attribute in the
    family's order takes the slot (`run_job` back-fill). n may exceed MAX_VARIATIONS by len(exclude)."""
    src = as_dict(spec)
    n = max(MIN_VARIATIONS, min(MAX_VARIATIONS + len(exclude), int(n)))
    concept, variable = classify(src)
    fam = spec_family(src)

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
                             prompt="" if method == "recolour" else image_prompt(src, change, attr), recolour=recolour,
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
        if attr in exclude:
            continue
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

    def estimate_for(self, model: str | None = None) -> float:
        """Measured price of this model (`prices`), else the first measured image price for the default model,
        else the default estimate. Unmeasured models are never assumed cheaper than the estimate."""
        prices = self.data.get("prices") or {}
        if model in prices:
            return float(prices[model])
        if model in (None, DEFAULT_MODEL) and self.data.get("price_per_image"):
            return float(self.data["price_per_image"])
        return max(float(self.default_estimate), float(self.data.get("price_per_image") or 0))

    def reserve(self, what: str, model: str | None = None, cost: float | None = None) -> None:
        est = float(cost) if cost is not None else self.estimate_for(model)
        if self.spent + est > float(self.data["cap"]) + 1e-9:
            raise BudgetExceeded(f"{what}: {self.spent} spent + ~{est} would pass the cap "
                                 f"{self.data['cap']} credits")

    def measured(self, model: str, credits: float | None) -> None:
        if credits is None:
            return
        self.data.setdefault("prices", {}).setdefault(model, credits)
        if model == DEFAULT_MODEL and not self.data.get("price_per_image"):
            self.data["price_per_image"] = credits

    def record(self, **call) -> None:
        if call.get("task_id") and any(c.get("task_id") == call["task_id"] for c in self.data["calls"]):
            return  # a resumed task is booked once (round 2: a resumed image-to-3D was booked twice)
        self.data["calls"].append({**call, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        self.data["spent"] = round(self.spent + float(call.get("credits") or 0), 3)
        self.save()

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, indent=1), encoding="utf-8")


class PaidPending(TripoError):
    """Another paid request of this set has not delivered its image: nothing more is bought beside it."""


class ImageStatus(str, Enum):
    """What became of a variation's image. `why` in the result says the rest in words."""
    OK = "ok"
    EXISTS = "exists"
    WITHHELD = "withheld"   # no candidate may be shown: the slot goes to another variation
    PENDING = "pending"     # waits for the judge
    WAITING = "waiting"     # waits for an image that is, or may be, paid for
    BUDGET = "budget"       # the cap does not allow it
    SKIPPED = "skipped"     # nothing was asked for: no image client, or it could not be reached


# a slot that is filled, or that something already paid for will fill: no replacement is bought for it
OCCUPIED = (ImageStatus.OK, ImageStatus.EXISTS, ImageStatus.PENDING, ImageStatus.WAITING)


class TripoImageClient:
    """Minimal Tripo V3 client for image-to-image; every call follows tools/tripo_generate.py's rules (the region
    is picked by a balance probe, a paid request is never sent again after an unclear answer)."""

    def __init__(self, api_key: str | None = None, base: str | None = None, session=None, sleep=time.sleep):
        key = api_key or os.environ.get("TRIPO_API_KEY")
        if not key:
            raise TripoError("TRIPO_API_KEY is not set")
        self.hdr = {"Authorization": f"Bearer {key}"}
        if session is None:
            import requests
            session = requests.Session()
        self.http, self.base, self.sleep = session, base, sleep

    def _ask(self, method, url, hdr, tries=5, **kw):
        """tripo_generate.call over this client's session: one rule for what may be sent again."""
        return tripo_generate.call(method, url, hdr, tries, send=self.http.request, pause=self.sleep, **kw)

    def _call(self, method, path, tries=5, base=None, **kw):
        return self._ask(method, f"{base or self.base}{path}", self.hdr, tries, **kw)

    def connect(self) -> dict:
        for base in ([self.base] if self.base else tripo_generate.BASES):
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

    def image_to_image(self, file_token: str, prompt: str, model: str, meta: Path) -> str:
        """Start one paid edit; `meta` gets its task id, or its .started.json stays when nobody knows."""
        return tripo_generate.paid_task(self.base, "image-to-image",
                                        {"input": file_token, "prompt": prompt, "model": model}, self.hdr, meta,
                                        {"model": model, "prompt": prompt}, ask=self._ask)

    def wait(self, task_id: str, timeout_s: int = 900, poll_s: float = 4.0) -> dict:
        t0 = time.time()
        while True:
            d = self._call("GET", f"/tasks/{task_id}", timeout=60)
            if d["status"] == "success":
                return d
            if d["status"] not in ("queued", "running"):
                raise TripoTaskFailed(f"task {task_id} {d['status']} error {d.get('error_code')}: {d.get('error_message')}")
            if time.time() - t0 > timeout_s:
                raise TripoError(f"task {task_id} is still {d['status']} after {timeout_s} s")
            self.sleep(poll_s)

    @staticmethod
    def image_url(task: dict) -> str:
        out = task.get("output") or {}
        for k in ("generated_image_url", "generated_image", "image_url", "image"):
            if isinstance(out.get(k), str) and out[k]:
                return out[k]
        raise TripoError(f"no image in task output keys {sorted(out)}")

    def download(self, url: str) -> bytes:
        try:
            r = self.http.get(url, timeout=300)
            r.raise_for_status()
        except requests.RequestException as e:
            raise TripoError(f"image download failed: {e!r}") from e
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


def unfinished(out: Path) -> list[Path]:
    """The records of paid candidates in `out` whose image has not arrived."""
    images = lambda f: f.name.removesuffix(".task.json") + ".png"  # noqa: E731
    return [*out.glob("*.c[0-9]*.started.json"),
            *(f for f in out.glob("*.c[0-9]*.task.json") if not (out / images(f)).exists())]


def _paid_edit(client, budget, src_png: Path, prompt: str, model: str, meta: Path, key: str) -> Image.Image:
    """One paid image-to-image task, resumable from `meta`. Only a task that ended without an image is ever started
    again; one that may have been charged is booked at once, so the cap holds."""
    budget = budget or CreditBudget()
    lost = started_path(meta)  # a request that nobody knows the answer of

    def book(task_id, credits=None, **more):
        budget.measured(model, credits)
        budget.record(task_id=task_id, key=key, model=model, measured=credits is not None,
                      credits=credits if credits is not None else budget.estimate_for(model), **more)

    if meta.exists():
        tid = json.loads(meta.read_text())["task_id"]
    else:
        if not lost.exists():
            if others := unfinished(meta.parent):
                raise PaidPending(f"{others[0].name}: its image has not arrived, nothing more is bought beside it")
            budget.reserve(key, model)
        try:
            tid = client.image_to_image("" if lost.exists() else client.upload(src_png), prompt, model, meta)
        except TripoUnknownCharge:  # one charge per request sent, however often its answer is asked for
            book(f"unknown:{key}:{json.loads(lost.read_text())['started_at']}", unknown=True)
            raise
    try:
        task = client.wait(tid)
        img = Image.open(io.BytesIO(client.download(client.image_url(task)))).convert("RGB")
    except TripoTaskFailed:
        book(tid, credits=client.credits_of(tid), failed=True)
        meta.unlink()
        raise
    except TripoError:
        book(tid, credits=client.credits_of(tid))
        raise
    book(tid, credits=client.credits_of(tid, task))
    return img


def generate_concept_images(plan: VariationPlan, photo, out_dir, client: TripoImageClient | None = None,
                            budget: CreditBudget | None = None, model: str = DEFAULT_MODEL,
                            only: list[str] | None = None, max_side: int = 1024, judge=None,
                            max_candidates: int = 1) -> list[dict]:
    """Concept images, filtered by the judge BEFORE anything is presented.

    For each variation, candidates `out_dir/<id>.c<k>.png` are made one at a time (k = 1..max_candidates; the
    local recolour is one exact candidate). Each candidate goes through the free `screen_candidate` checks, then
    `judge(variation, source_image, candidate_image, key)` (a dict from `variation_verdict`, or None when the
    judge has no opinion). The first candidate that passes is copied to `out_dir/<id>.png` and presented; a
    rejected candidate's reason is passed to the next attempt's prompt, which uses the next model of
    `model_ladder`. Status: `ImageStatus`. A candidate the judge has no verdict for yet (None) is held back as `pending` and stops the
    loop (a recorded judge fills it in on the next run). When no candidate passes, the variation is `withheld`: it has no image and is never shown
    (`run_job` fills the slot with the next attribute). Without a judge, the first screened candidate is shown
    with `judged: false`. Existing files are reused: reruns never pay twice."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    src = preprocess.open_photo(photo).convert("RGB")
    up = out / "_input.png"
    results = []
    for v in plan.variations:
        if only and v.id not in only:
            continue
        dst = out / f"{v.id}.png"
        rec = {"id": v.id, "attribute": v.attribute, "method": v.method, "image": str(dst), "credits": 0.0, "why": "",
               "route": build_route(v), "candidates": []}
        if dst.exists():
            results.append({**rec, "status": ImageStatus.EXISTS.value})
            continue
        ladder = model_ladder(v.attribute, model)
        n_cand = 1 if v.method == "recolour" else max(1, int(max_candidates))
        hint, status, why = "", ImageStatus.WITHHELD, "no candidate passed the judge"
        for k in range(1, n_cand + 1):
            cpath = out / f"{v.id}.c{k}.png"
            m = "local" if v.method == "recolour" else ladder[(k - 1) % len(ladder)]
            prompt = "" if v.method == "recolour" else image_prompt(plan_source(v), v.change, v.attribute, m, hint)
            crec = {"k": k, "model": m, "image": str(cpath), "prompt": prompt}
            try:
                if not cpath.exists():
                    if v.method == "recolour":
                        recolour_metal(src, v.recolour["to"]).save(cpath)
                    elif client is None:
                        status, why = ImageStatus.SKIPPED, "no image client"
                        break
                    else:
                        if not up.exists():
                            im = src.copy()
                            im.thumbnail((max_side, max_side))
                            im.save(up)
                        _paid_edit(client, budget, up, prompt, m, out / f"{v.id}.c{k}.task.json",
                                   f"{out.name}/{v.id}.c{k}").save(cpath)
            except BudgetExceeded as e:
                # after a rejected candidate the variation cannot be shown within budget: withheld (back-filled)
                rejected = any(c.get("verdict") or (c.get("screen") or {}).get("ok") is False
                               for c in rec["candidates"])
                status = ImageStatus.WITHHELD if rejected else ImageStatus.BUDGET
                why = f"budget reached after a rejected candidate ({e})" if rejected else str(e)
                break
            except TripoError as e:
                crec["error"] = str(e)[:200]
                rec["candidates"].append(crec)
                hint = ""
                if isinstance(e, (TripoRefused, TripoTaskFailed)):  # nothing is on its way: another may be bought
                    continue
                meta = out / f"{v.id}.c{k}.task.json"
                bought = isinstance(e, PaidPending) or meta.exists() or started_path(meta).exists()
                status, why = (ImageStatus.WAITING if bought else ImageStatus.SKIPPED), str(e)[:200]
                break
            cand = Image.open(cpath).convert("RGB")
            crec["screen"] = screen_candidate(src, cand, v.attribute)
            if not crec["screen"]["ok"]:
                hint = crec["screen"]["reason"]
                rec["candidates"].append(crec)
                continue
            verdict = judge(v, src, cand, f"{out.name}/{v.id}.c{k}") if judge is not None else None
            crec["verdict"] = verdict
            rec["candidates"].append(crec)
            if judge is not None and verdict is None:  # not judged yet: held back, no further candidate
                status, why = ImageStatus.PENDING, "awaiting the judge"
                break
            if verdict is None or verdict.get("passed"):
                cand.save(dst)
                status, why, rec["judged"] = ImageStatus.OK, "", verdict is not None
                break
            hint = verdict.get("reason") or "the edit was not visible or the design changed"
        if not dst.exists():
            rec["image"] = None
        results.append({**rec, "status": status.value, "why": why})
    return results


def plan_source(v: Variation) -> dict:
    """The source spec of a variation (its edits undone), for prompts: the keep-list describes the SOURCE."""
    src = copy.deepcopy(v.spec)
    for e in v.edits:
        _set(src, e.path, copy.deepcopy(e.old))
    return src


# ---------------------------------------------------------------------------------------------------------
# Free screening of a candidate (no vision call): silhouette drift and "nothing changed"
# ---------------------------------------------------------------------------------------------------------

def foreground_mask(img: Image.Image, side: int = 384) -> np.ndarray:
    """Object mask on a plain studio background: distance from the border's median colour, with thin lines
    (a patterned backdrop, a watermark) opened away."""
    im = img.convert("RGB")
    im.thumbnail((side, side))
    a = np.asarray(im, float)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    m = np.linalg.norm(a - np.median(border, axis=0), axis=-1) > 40
    mi = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    return np.asarray(mi) > 127


def plain_backdrop(img: Image.Image) -> bool:
    """True when the image border is one even colour (the silhouette check is only meaningful then)."""
    a = np.asarray(img.convert("L").resize((256, 256)), float)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1], a[3], a[-4], a[:, 3], a[:, -4]])
    return float(np.percentile(np.abs(border - np.median(border)), 90)) < 12


def _framed(img: Image.Image, mask: np.ndarray, side: int = 160) -> tuple[np.ndarray, np.ndarray]:
    """The object cropped to its mask's box and centred in a square: image models re-frame (a 16:9 input
    comes back square and zoomed), so outlines are compared in the object's own frame."""
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return np.zeros((side, side), bool), np.zeros((side, side, 3))
    im = img.convert("RGB").resize(mask.shape[::-1])
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    L = max(x1 - x0, y1 - y0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    box = (int(cx - L / 2), int(cy - L / 2), int(cx - L / 2) + L, int(cy - L / 2) + L)
    mk = Image.fromarray((mask * 255).astype(np.uint8)).crop(box).resize((side, side))
    return np.asarray(mk) > 127, np.asarray(im.crop(box).resize((side, side)), float)


@lru_cache(maxsize=2)
def _segmented(rgb: bytes, size: tuple[int, int]) -> np.ndarray:
    from preprocess import preprocess
    try:
        return preprocess(Image.frombytes("RGB", size, rgb), method="birefnet").mask
    except ValueError:  # no object in the picture
        return np.zeros(size[::-1], bool)


def segment(img: Image.Image) -> np.ndarray:
    """Object mask on any backdrop, by the segmentation model the photo steps use (the source is asked for again with
    every candidate, so the last two answers are kept). On the recorded pictures with a patterned backdrop the
    colour-distance masks put correct edits as low as 0.00 IoU: they cannot judge an outline there."""
    im = img.convert("RGB")
    return _segmented(im.tobytes(), im.size)


def screen_candidate(src: Image.Image, cand: Image.Image, attribute: str, segment=segment) -> dict:
    """Cheap checks before the vision judge: the outline must stay (silhouette IoU of the object masks, each in
    its own frame) and the picture must actually change. Thresholds are loose on purpose: they only stop clear
    failures (a redrawn piece, an unchanged image) from costing a vision call or reaching the customer. Without the
    model a patterned backdrop leaves the outline unmeasured (`iou` None, `unmeasured` says why): the judge decides."""
    mask, unmeasured = (foreground_mask if plain_backdrop(src) else segment), None
    try:
        masks = mask(src), mask(cand)
    except (OSError, ImportError, RuntimeError) as e:
        masks, unmeasured = (foreground_mask(src), foreground_mask(cand)), f"no segmentation model: {e!r}"[:200]
    ms, a = _framed(src, masks[0])
    mc, b = _framed(cand, masks[1])
    inter, union = float((ms & mc).sum()), float((ms | mc).sum())
    iou = inter / union if union else 1.0
    changed = float((np.abs(a - b).max(-1) > 12).mean())
    # calibrated on the 30 judged round-1 images: re-framing and patterned backdrops put correct edits as low
    # as 0.33 IoU, so only a clear redraw is stopped here; an unchanged picture (the small pendant stone of
    # round 1) changes < 0.1% of the object's pixels, a correct subtle edit >= 0.2%.
    min_iou = 0.25
    res = {"iou": None if unmeasured else round(iou, 3), "changed": round(changed, 4),
           **({"unmeasured": unmeasured} if unmeasured else {})}
    if not unmeasured and iou < min_iou:
        return {"ok": False, **res, "reason": f"the outline of the piece moved or was redrawn (silhouette overlap {iou:.2f})"}
    if changed < 0.001:
        return {"ok": False, **res, "reason": "the image did not change: the requested edit is not visible"}
    return {"ok": True, **res, "reason": ""}


# ---------------------------------------------------------------------------------------------------------
# Build route: which 3D the chosen variation is built from (castability is measured on that geometry)
# ---------------------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _techniques() -> dict:
    with open(ROOT / "knowledge" / "expert" / "design_vocabulary" / "techniques.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["techniques"]


def _technique_build(t: str) -> str | None:
    """techniques.yaml `build` of a technique id (post_cast | texture | modelled), None if unknown."""
    return (_techniques().get(t) or {}).get("build")


BOUNDED_GEOMETRY = ("stone_shape", "stone_size", "stone_count", "setting_style", "shank_style", "proportions")


def build_route(v: Variation | dict) -> str:
    """Which 3D the chosen variation is built from (techniques.yaml `build`, grammar limits):
    `source_3d`   the cast geometry is the SOURCE's: a material change, a post-cast technique, or a texture the
                  construction applies. No new image-to-3D is paid; castability is the source's.
    `bounded_3d`  a bounded geometric edit inside the grammar limits (stone outline in the same seat footprint
                  class, setting, band style, +/-20% proportions). The concept image goes through image-to-3D
                  again, but the parts that change are the ENGINEERED ones (seats, prongs, shank: built to the
                  designer floors by code), so castability follows the source's.
    `sculpt_3d`   new sculpted metal (a motif/pattern swap, cast relief, modelled milgrain): image-to-3D again,
                  and castability can only be known from that new mesh."""
    attr = v["attribute"] if isinstance(v, dict) else v.attribute
    edits = v["edits"] if isinstance(v, dict) else [asdict(e) for e in v.edits]
    if attr in ("metal_colour", "stone_colour"):
        return "source_3d"
    if attr in BOUNDED_GEOMETRY:
        return "bounded_3d"
    if attr == "texture_finish":
        new = (edits[0]["new"] or [""])[0]
        b = _technique_build(f"texture.{'satin_brushed' if new in ('satin', 'brushed') else new}")
        return "source_3d" if b in ("post_cast", "texture") else "sculpt_3d"
    e = edits[0]
    if e["path"] == "techniques":
        added = [t for t in e["new"] if t not in (e["old"] or [])]
        return "source_3d" if added and {_technique_build(t) for t in added} <= {"post_cast", "texture"} \
            else "sculpt_3d"
    return "sculpt_3d"  # a motif swap re-sculpts the ornament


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


def set_castable(castability: list[str | None]) -> bool:
    """A set is castable when the geometry of every variation (its build route's 3D) is PASS or WARN under
    engine/castability.py (FAIL only beyond every production-proven designer file, founder rule #23)."""
    return bool(castability) and all(str(c).lower() in ("pass", "warn") for c in castability)


VARIATION_JSON_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {**{k: {"type": "integer"} for k in VARIATION_CRITERIA + ("edit_visible",)},
                   "unrequested": {"type": "array", "items": {"type": "string"}},
                   "unrequested_major": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": list(VARIATION_CRITERIA) + ["edit_visible", "unrequested", "unrequested_major", "reason"],
}


class RecordedVariationJudge:
    """Replays recorded variation judgments ({key: {criteria..., edit_visible, unrequested_major, reason}}),
    keyed `<set>/<vid>.c<k>`. Calibration and tests; the development judge is a Claude session (ledger #35).
    A key without a recording returns None: the candidate is held back until it is judged."""

    def __init__(self, path_or_dict):
        d = path_or_dict if isinstance(path_or_dict, dict) else json.loads(Path(path_or_dict).read_text("utf-8"))
        self.data = d.get("judgments", d)

    def __call__(self, variation, src_img, cand_img, key):
        j = self.data.get(key)
        if j is None:
            return None
        attr = variation["attribute"] if isinstance(variation, dict) else variation.attribute
        return {**variation_verdict(j, attr), "reason": j.get("reason", ""), "key": key}


class AnthropicVariationJudge:
    """Production judge (at launch, ledger #35): Claude through the Anthropic API with VARIATION_RUBRIC and a
    JSON schema. `anthropic` is imported lazily so the offline engine does not depend on it."""

    def __init__(self, model: str = "claude-opus-5-5", client=None):
        self.model, self._client = model, client

    def request(self, variation, src_img, cand_img) -> dict:
        from judge import _png_b64
        attr = variation["attribute"] if isinstance(variation, dict) else variation.attribute
        change = variation["change"] if isinstance(variation, dict) else variation.change
        img = lambda im: {"type": "image", "source": {"type": "base64", "media_type": "image/png",  # noqa: E731
                                                       "data": _png_b64(im)}}
        return {"model": self.model, "max_tokens": 8000, "system": VARIATION_RUBRIC,
                "thinking": {"type": "adaptive"},
                "output_config": {"format": {"type": "json_schema", "schema": VARIATION_JSON_SCHEMA}},
                "messages": [{"role": "user", "content": [
                    {"type": "text", "text": "SOURCE:"}, img(src_img), {"type": "text", "text": "VARIATION:"},
                    img(cand_img), {"type": "text", "text": f"EDIT ({attr}): {change}"}]}]}

    def __call__(self, variation, src_img, cand_img, key):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        attr = variation["attribute"] if isinstance(variation, dict) else variation.attribute

        def read(text):
            j = json.loads(text)
            return {**variation_verdict(j, attr), "reason": j.get("reason", ""), "key": key, "judgment": j}
        try:
            return model_answer.ask(self._client.messages.create, self.request(variation, src_img, cand_img), read,
                                    "variation judge")[0]
        except model_answer.NoAnswer as e:
            if e.reason == "refusal":
                return None
            raise


# ---------------------------------------------------------------------------------------------------------
# Hand-off and job entry point
# ---------------------------------------------------------------------------------------------------------

def to_image_to_3d(variation: dict | Variation, image: str | None) -> dict:
    """What the image-to-3D step receives: the chosen concept image and its edited DesignSpec."""
    v = asdict(variation) if isinstance(variation, Variation) else variation
    if not image:
        raise ValueError(f"variation {v['id']} has no concept image yet")
    route = build_route(v)
    return {"stage": "image_to_3d", "image": image, "spec": v["spec"], "route": route,
            "reuse_source_3d": route == "source_3d",  # no new image-to-3D: build from the source's 3D
            "variation": {"id": v["id"], "attribute": v["attribute"], "title": v["title"],
                          "edits": v["edits"], "method": v["method"]},
            "flags": v.get("flags", [])}


def run_job(job: dict, client: TripoImageClient | None = None, budget: CreditBudget | None = None,
            judge=None) -> dict:
    """Variation job for engine/job.py and the web app.

    job = {"spec": DesignSpec dict, "photo": path, "out_dir": path,
           "n": 4, "request": "emerald stones and a hammered finish" (optional),
           "generate": true, "model": "banana", "max_candidates": 2,
           "budget_path": path (optional), "budget_cap": 100 (optional)}
    `judge` (e.g. AnthropicVariationJudge at launch) filters candidates before they are presented; a variation
    with no passing candidate is withheld and the slot goes to the next attribute in the family's order (at
    most MAX_VARIATIONS - n extra tries). Returns a JSON-serialisable result: the plan (concept, variable,
    declined, flags) and one entry per variation with its title, edits, edited spec, build route and concept
    image (or why there is none)."""
    n, req = job.get("n", 4), job.get("request")
    plan = plan_variations(job["spec"], n, req)
    images: dict = {}
    withheld: list[str] = []
    if job.get("generate", True) and job.get("photo"):
        if budget is None and (job.get("budget_path") or job.get("budget_cap")):
            budget = CreditBudget(job.get("budget_path"), job.get("budget_cap", 100.0))
        if client is None and any(v.method == "image_edit" for v in plan.variations) and os.environ.get("TRIPO_API_KEY"):
            client = TripoImageClient()
            client.connect()
        gen = dict(client=client, budget=budget, model=job.get("model", DEFAULT_MODEL), judge=judge,
                   max_candidates=job.get("max_candidates", 2 if judge is not None else 1))
        for r in generate_concept_images(plan, job["photo"], job["out_dir"], **gen):
            images[r["id"]] = r
        # back-fill: a withheld variation's slot goes to the next attribute (new ids, never re-used)
        while True:
            withheld = [r["attribute"] for r in images.values() if r["status"] == ImageStatus.WITHHELD]
            # a slot is filled by a shown variation AND by one still awaiting the judge or its paid image (round 2:
            # counting only shown ones made the back-fill pay for a new variation every pass meanwhile)
            filled = sum(1 for r in images.values() if r["status"] in OCCUPIED)
            if not withheld or filled >= n or len(plan.variations) >= n + MAX_VARIATIONS:
                break
            bigger = plan_variations(job["spec"], len(plan.variations) + 1, req, exclude=withheld)
            # a variation is identified by its attribute AND value, so a second gold colour can fill a slot
            # once every other attribute was withheld (grammar: metal colour is free; the houses offer all three)
            used = {(x.attribute, str(x.edits[0].new)) for x in plan.variations}
            extra = [v for v in bigger.variations if (v.attribute, str(v.edits[0].new)) not in used
                     and v.attribute not in withheld]
            # the slot of a rejected variation goes first to a FREE exact one (another gold colour, local
            # recolour): it cannot fail the judge and costs nothing; only then to the next paid image edit
            src = as_dict(job["spec"])
            if "metal_colour" not in withheld and can_recolour(src):
                cur = (src.get("metal") or {}).get("colour", "yellow")
                for title, change, edits in _metal_candidates(src, avoid=[x.spec["metal"]["colour"]
                                                                          for x in plan.variations
                                                                          if x.attribute == "metal_colour"]):
                    v = copy.deepcopy(src)
                    for e in edits:
                        _set(v, e.path, copy.deepcopy(e.new))
                    v["concept"], v["variable"] = plan.concept, plan.variable
                    extra.insert(0, Variation("", "metal_colour", title, change, edits, v, "recolour",
                                              recolour={"from": cur, "to": edits[0].new}, flags=list(plan.flags)))
                    break
            if not extra:
                break
            v = extra[0]
            # a stable id from what it is, not its position: reruns with other judgments never mix up images
            v.id = f"x_{v.attribute}" + (f"_{v.edits[0].new}" if v.attribute == "metal_colour" else "")
            plan.variations.append(v)
            for r in generate_concept_images(plan, job["photo"], job["out_dir"], only=[v.id], **gen):
                images[r["id"]] = r
    pd = plan.to_dict()
    for v in pd["variations"]:
        r = images.get(v["id"], {})
        v["image"], v["image_status"], v["image_why"] = r.get("image"), r.get("status", "not generated"), r.get("why", "")
        v["route"], v["candidates"] = build_route(v), r.get("candidates", [])
    return {"stage": "variations", **pd, "withheld": withheld,
            "credits_spent": budget.spent if budget else None}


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
