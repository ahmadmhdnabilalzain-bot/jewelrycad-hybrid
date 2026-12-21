"""Stone-type options and the construction each stone type needs (founder ledger #43).

After the photo is read, the engine offers the stone types that fit the design (cubic zirconia,
natural diamond, lab-grown diamond, moissanite, coloured stones). The customer picks one, and the
choice changes the cast STL and how the factory casts it:

* **cast in place** (heat-safe stones: CZ, diamond, lab diamond, moissanite, corundum, ...): the
  stones are pressed into the printed resin before investing. The seat is cut to the stone's own
  shape with a snug fit, prong tips close over the crown, the culet stays open to the investment,
  and girdles never touch. The stones and a stone-in-place casting schedule go in the factory
  instructions.
* **setter-set** (everything else, or when the customer prefers it): the cast STL carries nominal
  seats (cone rim 0.74 × D, straight prongs left long), and the setter cuts bearings and sets the
  stones after casting and polishing.

Every number cites a row id in `knowledge/expert/stone_types/rules.csv` (ST-*, CIP-*) or in the
earlier knowledge bases (bench_setting CD-/BZ-/PR-/PV-, gems_settings SPB-/SIM-/LAB-,
metals_casting cast.sip.* / alloy.*). Where research and the designer files disagree, the designer
files win (CONVENTIONS §3 floors are never thinned). Thresholds marked ENGINEERING are our own,
derived from the cited numbers.

    opts = options_for({"category": "ring", "stones": [{"role": "centre", "cut": "round",
                        "size_mm": 6.5, "setting": "prong", "colour": "colourless"}]})
    rules = construction_rules("moissanite", "round", 6.5, 18)
    head = seats.prong_head(6.5, frame, **rules["seats_kwargs"]["prong_head"])

This module has no geometry and no heavy imports; prong and bezel sizes come from `seat_rules`, which the
geometry uses too.
"""

from __future__ import annotations

import csv
import math
from functools import lru_cache
from pathlib import Path

import karat as K
import seat_rules

KNOWLEDGE = Path(__file__).resolve().parent.parent / "knowledge" / "expert" / "stone_types"

KARATS = (14, 18, 21, 22)

# --- Gold: karat-dependent numbers ----------------------------------------------------------------
# Annealed hardness (HV), yellow-gold pour range and liquidus (°C). How much a softer alloy thickens prongs and
# bezel walls is karat.py's rule (gold_production karat_multipliers).
GOLD = {
    14: {"hv": 140, "pour_c": (905, 960), "liquidus_c": 850, "src": ["CIP-048", "alloy.au14y.hv_cast.upmr"]},
    18: {"hv": 135, "pour_c": (930, 1000), "liquidus_c": 870, "src": ["CIP-043", "CIP-042", "alloy.au18y.hv_annealed"]},
    # 21k: no supplier sheet found; pour and hardness interpolated by fineness (CIP-047, ST-E02).
    21: {"hv": 90, "pour_c": (990, 1040), "liquidus_c": 960, "src": ["CIP-047", "ST-E02"]},
    22: {"hv": 75, "pour_c": (1030, 1080), "liquidus_c": 1000, "src": ["CIP-045", "CIP-046", "alloy.au22y.hv_annealed"]},
}


def karat_scale(karat: int) -> float:
    """Prong scale for the alloy: gold_production karat_multipliers.round (22k 1.23, 21k 1.15, 18k and 14k 1.0),
    the cube root of the hardness ratio to 18k (ST-E01)."""
    if karat not in GOLD:
        raise ValueError(f"karat {karat} not in {KARATS}")
    return K.multiplier("prong", karat)


# --- Stone types ----------------------------------------------------------------------------------
# cip: "yes" | "care" (cast in place only clean, untreated stones, within the size limit) | "no".
# Every cast-in-place burnout is capped at 630 °C, the stone-in-place investment limit (ST-E07:
# Solitaire, Gem Set, Stone Cast all cap at 630; Schuster's 680 for CZ/corundum is one source).
# flask_max_c: flask temperature at the pour (Schuster: diamond 480–530, CZ/corundum/synthetics
# 550–600; CIP-010/011). cip_max_mm: largest stone the engine casts in place (ST-E05).
# toughness: GIA grade (ST-053…072). Durability is derived from Mohs, toughness and cleavage by
# durability() and decides the holder. Proportions (round): pavilion/crown angle, total depth % and
# girdle % set the seat cone and the culet clearance. tolerance_mm: calibrated size ±.

_DIAMOND_CUT = {"pavilion_deg": 40.75, "crown_deg": 34.5, "depth_pct": 61.5, "girdle_pct": 3.5}  # ST-001…004
_CORUNDUM_CUT = {"pavilion_deg": 41.7, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5}  # ST-013/014
_LOW_RI_CUT = {"pavilion_deg": 43.0, "crown_deg": 38.0, "depth_pct": 65.0, "girdle_pct": 3.5}   # ST-018/029
_MID_RI_CUT = {"pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5}   # gems_settings §2.2

STONE_TYPES: dict[str, dict] = {
    "cz": {
        "name": "Cubic zirconia", "family": "simulant", "colours": ["colourless", "any"],
        "mohs": (8.0, 8.5), "toughness": "fair", "cleavage": False, "sg": 5.8, "ri": 2.16,
        "cip": "yes", "flask_max_c": 600, "boric_acid": False, "cip_max_mm": 8.0,
        **_DIAMOND_CUT, "tolerance_mm": 0.05, "price_tier": "budget", "usd_per_ct": "≈ $20",
        "pros": ["lowest cost", "casts in place in gold (the classic stone-in-place stone)",
                 "any colour, calibrated sizes"],
        "cons": ["scratches and dulls over years (Mohs 8–8.5)", "brittle: chips at the girdle and culet",
                 "coloured CZ can darken in the flask: order heat-resistant grades",
                 "commodity CZ is only ±0.2 mm: buy precision-cut stones for cast in place"],
        "src": ["CIP-002", "CIP-007", "CIP-062", "CIP-063", "CIP-064", "ST-011", "ST-040", "ST-060", "ST-061",
                "ST-079", "ST-095", "ST-117", "ST-118", "ST-124", "CD-067"],
    },
    "diamond_natural": {
        "name": "Natural diamond", "family": "diamond", "colours": ["colourless", "yellow", "brown", "pink", "black"],
        "mohs": (10.0, 10.0), "toughness": "good", "cleavage": False, "sg": 3.52, "ri": 2.42,
        "cip": "care", "flask_max_c": 530, "boric_acid": True, "cip_max_mm": 3.0,
        **_DIAMOND_CUT, "tolerance_mm": 0.05, "price_tier": "luxury", "usd_per_ct": "≈ $5,350 (1 ct G VS2)",
        "pros": ["hardest and most valuable", "suits every setting incl. tension and micro-pavé",
                 "melee casts in place on a stone-in-place schedule"],
        "cons": ["highest cost", "frosts above about 630–700 °C: strict burnout cap",
                 "included or fracture-filled stones can crack: cast in place only clean melee up to 3 mm; "
                 "larger stones are set after casting"],
        "src": ["CIP-001", "CIP-003", "CIP-006", "CIP-010", "CIP-051", "CIP-052", "CIP-053", "ST-037", "ST-053",
                "ST-091", "ST-121", "ST-127", "CD-067"],
    },
    "diamond_lab": {
        "name": "Lab-grown diamond", "family": "diamond", "colours": ["colourless", "yellow", "pink", "blue"],
        "mohs": (10.0, 10.0), "toughness": "good", "cleavage": False, "sg": 3.52, "ri": 2.42,
        "cip": "care", "flask_max_c": 530, "boric_acid": True, "cip_max_mm": 3.0,
        **_DIAMOND_CUT, "tolerance_mm": 0.05, "price_tier": "mid", "usd_per_ct": "≈ $350 (1 ct)",
        "pros": ["same hardness, look and sizes as natural diamond", "about a fifteenth of the natural price",
                 "melee casts in place like natural melee"],
        "cons": ["lower resale value",
                 "some as-grown CVD stones change colour with heat (reversible, from ≈ 450 °C): regrade after casting"],
        "src": ["CIP-054", "CIP-055", "CIP-056", "CIP-057", "LAB-001", "LAB-002", "ST-006", "ST-007", "ST-038",
                "ST-078", "ST-092", "ST-126"],
    },
    "moissanite": {
        "name": "Moissanite", "family": "simulant", "colours": ["colourless", "any"],
        "mohs": (9.25, 9.25), "toughness": "good", "cleavage": False, "sg": 3.21, "ri": 2.67,
        "cip": "yes", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 6.0,
        **_DIAMOND_CUT, "tolerance_mm": 0.05, "price_tier": "budget-mid", "usd_per_ct": "≈ $390",
        "pros": ["nearly as hard as diamond, tough", "stable to well above casting heat: casts in place "
                 "(4–6 mm trial in karat gold)", "more fire than diamond"],
        "cons": ["rainbow fire and doubling read as 'not diamond' to experts",
                 "glows red/yellow while hot and returns when cool; colour-TREATED moissanite loses its colour: "
                 "set those after casting", "no published cut proportions: diamond defaults are used"],
        "src": ["CIP-058", "CIP-059", "CIP-060", "CIP-061", "SIM-001", "SIM-004", "ST-009", "ST-010", "ST-039",
                "ST-058", "ST-074", "ST-075", "ST-094", "ST-125"],
    },
    "sapphire": {
        "name": "Sapphire (natural)", "family": "corundum", "colours": ["blue", "pink", "yellow", "colourless", "green", "purple", "orange"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "sg": 4.0, "ri": 1.77,
        "cip": "care", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 3.0,
        **_CORUNDUM_CUT, "tolerance_mm": 0.2, "price_tier": "premium", "usd_per_ct": "≈ $1,000–2,000",
        "pros": ["hard and tough: any setting", "heat-treated stones have already seen more heat than the flask"],
        "cons": ["stones with large inclusions or fissures can crack in the flask",
                 "cut deeper than diamond (often 65 %, native cuts to 80 % with a bulged pavilion): deeper seat"],
        "src": ["CIP-066", "CIP-068", "CIP-011", "ST-013", "ST-014", "ST-015", "ST-016", "ST-025", "ST-041",
                "ST-056", "ST-057", "ST-093", "ST-119", "ST-128"],
    },
    "ruby": {
        "name": "Ruby (natural)", "family": "corundum", "colours": ["red", "pink"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "sg": 4.0, "ri": 1.77,
        "cip": "care", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 3.0,
        **_CORUNDUM_CUT, "tolerance_mm": 0.2, "price_tier": "premium", "usd_per_ct": "≈ $2,500 (wide range)",
        "pros": ["hard and tough: any setting"],
        "cons": ["lead-glass-filled (composite) rubies: the filler fails in the flask; never cast them in place",
                 "cut deeper than diamond: deeper seat"],
        "src": ["CIP-066", "CIP-067", "CIP-011", "ST-013", "ST-041", "ST-056", "ST-129"],
    },
    "lab_corundum": {
        "name": "Lab-grown sapphire / ruby", "family": "corundum", "colours": ["blue", "red", "pink", "colourless", "yellow", "purple"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "sg": 4.0, "ri": 1.77,
        "cip": "yes", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 5.0,
        **_CORUNDUM_CUT, "depth_pct": 63.0, "tolerance_mm": 0.1, "price_tier": "budget-mid", "usd_per_ct": "low",
        "pros": ["clean, calibrated and heat safe: the most reliable coloured stone to cast in place",
                 "hard and tough: any setting"],
        "cons": ["lower value than natural"],
        "src": ["CIP-066", "CIP-068", "CIP-011", "LAB-015", "LAB-016", "ST-116"],
    },
    "spinel_lab": {
        "name": "Lab-grown spinel", "family": "spinel", "colours": ["blue", "red", "pink", "colourless", "green", "any"],
        "mohs": (8.0, 8.0), "toughness": "good", "cleavage": False, "sg": 3.6, "ri": 1.72,
        "cip": "care", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 5.0,
        **_MID_RI_CUT, "depth_pct": 63.0, "tolerance_mm": 0.1, "price_tier": "budget", "usd_per_ct": "low",
        "pros": ["cheap coloured synthetic that casts in place", "harder than quartz-family gems"],
        "cons": ["some spinel colours fade with heat", "no tension settings (Mohs 8)"],
        "src": ["CIP-076", "CIP-068", "ST-045", "ST-065", "ST-087"],
    },
    "garnet": {
        "name": "Garnet", "family": "garnet", "colours": ["red", "orange", "green", "purple"],
        "mohs": (6.5, 7.5), "toughness": "fair", "cleavage": False, "sg": 3.8, "ri": 1.76,
        "cip": "care", "flask_max_c": 600, "boric_acid": True, "cip_max_mm": 3.0,
        "cip_no_colours": ("green",),  # tsavorite and demantoid are heat-sensitive (CIP-075)
        **_MID_RI_CUT, "tolerance_mm": 0.2, "price_tier": "budget", "usd_per_ct": "low",
        "pros": ["affordable natural coloured stone", "red garnets (almandine, pyrope, rhodolite) cast in place"],
        "cons": ["green tsavorite and demantoid are heat-sensitive: set after casting",
                 "softer: scratches in daily-wear rings", "no tension settings"],
        "src": ["CIP-074", "CIP-075", "ST-044", "ST-064"],
    },
    "emerald": {
        "name": "Emerald", "family": "beryl", "colours": ["green"], "fissured": True,
        "mohs": (7.5, 8.0), "toughness": "fair", "cleavage": False, "sg": 2.72, "ri": 1.58,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_LOW_RI_CUT, "girdle_pct": 4.0, "tolerance_mm": 0.2, "price_tier": "premium", "usd_per_ct": "≈ $2,000",
        "pros": ["the classic green stone"],
        "cons": ["never cast in place: damaged above about 350 °C, fillers darken and carbonise",
                 "fissured and brittle: bezel, half-bezel or protected corners; no tension, no thin claws"],
        "src": ["CIP-069", "CIP-070", "CIP-071", "BZ-053", "PR-061", "ST-042", "ST-062", "ST-081", "ST-098", "ST-130"],
    },
    "opal": {
        "name": "Opal", "family": "opal", "colours": ["white", "black", "fire", "any"], "cabochon": True,
        "mohs": (5.0, 6.5), "toughness": "poor", "cleavage": False, "sg": 2.1, "ri": 1.45,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        "pavilion_deg": None, "crown_deg": None, "depth_pct": 40.0, "girdle_pct": 0.0,
        "tolerance_mm": 0.2, "price_tier": "mid-premium", "usd_per_ct": "varies",
        "pros": ["unique play of colour"],
        "cons": ["never cast in place: cracks from 150–300 °C", "soft and weak: full bezel only, no prongs in rings"],
        "src": ["CIP-072", "CIP-073", "BZ-052", "PR-063", "ST-043", "ST-063", "ST-082", "ST-096"],
    },
    "tanzanite": {
        "name": "Tanzanite", "family": "zoisite", "colours": ["blue", "purple"],
        "mohs": (6.0, 7.0), "toughness": "poor", "cleavage": True, "sg": 3.35, "ri": 1.70,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_MID_RI_CUT, "tolerance_mm": 0.2, "price_tier": "mid-premium", "usd_per_ct": "varies",
        "pros": ["vivid violet-blue"],
        "cons": ["fades above its treatment heat and splits on cleavage: never cast in place",
                 "protective setting in rings"],
        "src": ["CIP-086", "CIP-087", "BZ-055", "ST-050", "ST-070", "ST-086", "ST-097"],
    },
    "topaz": {
        "name": "Topaz", "family": "topaz", "colours": ["blue", "colourless", "pink", "yellow"],
        "mohs": (8.0, 8.0), "toughness": "poor", "cleavage": True, "sg": 3.53, "ri": 1.62,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_LOW_RI_CUT, "tolerance_mm": 0.2, "price_tier": "budget", "usd_per_ct": "low",
        "pros": ["cheap large coloured stones"],
        "cons": ["treated blue loses colour from 200–300 °C and perfect cleavage: never cast in place",
                 "no tension; protect from knocks"],
        "src": ["CIP-078", "CIP-079", "BZ-060", "ST-046", "ST-066", "ST-083", "ST-099"],
    },
    "amethyst": {
        "name": "Amethyst / quartz", "family": "quartz", "colours": ["purple", "yellow", "pink", "green", "colourless"],
        "mohs": (7.0, 7.0), "toughness": "good", "cleavage": False, "sg": 2.66, "ri": 1.54,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_LOW_RI_CUT, "tolerance_mm": 0.2, "price_tier": "budget", "usd_per_ct": "low",
        "pros": ["cheap large coloured stones"],
        "cons": ["turns yellow above about 440 °C and cracks at 573 °C: never cast in place",
                 "scratches in daily-wear rings"],
        "src": ["CIP-080", "CIP-081", "ST-018", "ST-027", "ST-047", "ST-067", "ST-088"],
    },
    "peridot": {
        "name": "Peridot", "family": "olivine", "colours": ["green"],
        "mohs": (6.5, 7.0), "toughness": "fair", "cleavage": False, "sg": 3.34, "ri": 1.67,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_MID_RI_CUT, "tolerance_mm": 0.2, "price_tier": "budget", "usd_per_ct": "low",
        "pros": ["affordable green"],
        "cons": ["oxidises from 500–600 °C and cracks with uneven heat: never cast in place",
                 "protective prongs or bezel"],
        "src": ["CIP-084", "CIP-085", "BZ-056", "ST-049", "ST-069", "ST-085"],
    },
    "aquamarine": {
        "name": "Aquamarine", "family": "beryl", "colours": ["blue"],
        "mohs": (7.5, 8.0), "toughness": "good", "cleavage": False, "sg": 2.72, "ri": 1.58,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_LOW_RI_CUT, "tolerance_mm": 0.2, "price_tier": "mid", "usd_per_ct": "varies",
        "pros": ["clean light-blue stones, durable enough for rings"],
        "cons": ["colour shifts at 400–450 °C; Rio Grande: not for production cast in place: set after casting"],
        "src": ["CIP-088", "CIP-089", "ST-026", "ST-051", "ST-071", "ST-089"],
    },
    "tourmaline": {
        "name": "Tourmaline", "family": "tourmaline", "colours": ["green", "pink", "blue", "any"],
        "mohs": (7.0, 7.5), "toughness": "fair", "cleavage": False, "sg": 3.06, "ri": 1.63,
        "cip": "no", "flask_max_c": 0, "boric_acid": False, "cip_max_mm": 0.0,
        **_LOW_RI_CUT, "tolerance_mm": 0.2, "price_tier": "mid", "usd_per_ct": "varies",
        "pros": ["wide colour range"],
        "cons": ["heat changes colour and causes fractures; one study cast it at 550 °C but Rio Grande lists it "
                 "unsuitable: the engine sets it after casting"],
        "src": ["CIP-082", "CIP-083", "CIP-091", "ST-048", "ST-068", "ST-084"],
    },
}

TOUGHNESS_RANK = {"poor": 0, "fair": 1, "good": 2, "excellent": 3}
BURNOUT_CAP_C = 630  # ST-E07: stone-in-place investments cap the burnout at 630 °C

# Colour words the photo reader may give → the colour names used above.
COLOUR_ALIASES = {"white": "colourless", "clear": "colourless", "colorless": "colourless",
                  "violet": "purple", "teal": "blue", "champagne": "yellow"}


def durability(stone_type: str) -> str:
    """'tough' (Mohs ≥ 9 and toughness good or better): any holder, tension allowed in 14–18k.
    'fragile' (mean Mohs < 7, poor toughness, cleavage, or fissured like emerald): bezel or protected
    holders, thicker and more prongs, no tension, no thin claws (bench_setting soft_gems rule,
    BZ-052…061, PR-061). 'hard': everything else (no tension: SPB-116 / ST-090 Mohs ≥ 9)."""
    st = STONE_TYPES[stone_type]
    lo, hi = st["mohs"]
    tough = TOUGHNESS_RANK[st["toughness"]]
    if (lo + hi) / 2 < 7.0 or tough == 0 or st["cleavage"] or st.get("fissured"):
        return "fragile"
    if lo >= 9.0 and tough >= 2:
        return "tough"
    return "hard"


# --- Seat and holder rules (shared) ---------------------------------------------------------------

SEAT = {
    # Setter-set: the seat is modelled at the nominal stone size (cone rim 0.74 × D, CONVENTIONS §3
    # "cup OD = stone"); the setter cuts a bearing 1/3–1/2 into each prong (PR-002, ST-103…105) to the
    # actual stone. SPB-118 records CAD services modelling 0.05–0.12 oversize: the designers win.
    "setter_fit_mm": 0.0,
    # Cast in place: the resin seat is the stone's own cutter, girdle Ø + 0.03, so the stone presses
    # in and does not rock (CD-070, CIP-035 "fit closely"; no published resin tolerance, ST-114 →
    # ST-E04 ENGINEERING; test-print and fit the stones the factory actually bought).
    "cip_fit_mm": 0.03,
    # Girdles never touch when cast in place (CIP-029, CD-069): 0.10 between girdles (CIP-030, L).
    "cip_girdle_gap_mm": 0.10,
    "setter_girdle_gap_mm": 0.05,  # CONVENTIONS §3 pavé pitch = stone + 0.05
    # The stone must be open to the investment top and bottom (CIP-031/032, CD-068): through-hole,
    # never blind, ≥ 0.4 mm so it does not close in casting (CIP-034, ST-E08).
    "cip_hole_min_mm": 0.4,
    "hole_ratio": 0.45,  # seats.py RULES["hole_ratio"]
    # Prong tips already closed over the crown in the resin (no setter): ST-E06.
    "cip_prong_overhang_mm": 0.12,
    # Culet clearance to the metal below / the finger (PR-023, CIP-033: ≥ 0.5).
    "culet_clearance_mm": 0.5,
}

# Settings that are never cast in place: a full bezel/collet (CIP-037: bezels broke most often;
# CIP-031 the stone must be open to the investment), tension and invisible (fitted at the bench).
NO_CIP_SETTINGS = ("bezel", "collet", "tension", "invisible")
POINTED_CUTS = ("pear", "marquise", "princess", "heart", "trillion")
CORNERED_CUTS = ("emerald", "asscher", "radiant", "baguette", "cushion")  # guarded on fragile stones (BZ-053)


def pavilion_depth(stone_type: str, d: float) -> float:
    st = STONE_TYPES[stone_type]
    if st["pavilion_deg"] is None:
        return 0.0
    return d / 2 * math.tan(math.radians(st["pavilion_deg"]))


def crown_height(stone_type: str, d: float) -> float:
    st = STONE_TYPES[stone_type]
    if st["crown_deg"] is None:  # cabochon: dome height
        return st["depth_pct"] / 100 * d
    return (d / 2) * (1 - 0.57) * math.tan(math.radians(st["crown_deg"]))


def _prong_d_rule(stone_d: float) -> float:
    """18k prong Ø of a round stone (the shared rule)."""
    return seat_rules.prong_diameter(stone_d)


def _bezel_walls(stone_d: float) -> tuple[float, float]:
    """18k bezel walls (base, lip) (the shared rule)."""
    return seat_rules.bezel_walls(stone_d)


def _cip_decision(stone_type: str, d: float, setting: str, stone_colour: str | None) -> tuple[bool, list[str]]:
    st = STONE_TYPES[stone_type]
    if st["cip"] == "no":
        return False, [f"{st['name']}: not heat safe, set after casting ({st['cons'][0]})"]
    if stone_colour in st.get("cip_no_colours", ()):
        return False, [f"{stone_colour} {st['name'].lower()}: not heat safe, set after casting ({st['cons'][0]})"]
    if setting in NO_CIP_SETTINGS:
        return False, [f"{setting} settings are not cast in place (CIP-037/CIP-031): set after casting"]
    if d > st["cip_max_mm"]:
        return False, [f"{d} mm is above the {st['cip_max_mm']} mm cast-in-place limit for {st['name']} "
                       "(ST-E05, CIP-038: avoid large, expensive stones): set after casting"]
    why = [f"cast in place: burnout ≤ {BURNOUT_CAP_C} °C, flask ≤ {st['flask_max_c']} °C at the pour"]
    if st["cip"] == "care":
        why.append("with care: clean, untreated stones only (no fracture- or glass-filled stones; "
                   "inclusions crack: CIP-040)")
    return True, why


def construction_rules(stone_type: str, cut: str, size: float, karat: int, setting: str | None = None,
                       cast_in_place: bool | None = None, gold_colour: str = "yellow",
                       stone_colour: str | None = None, section_mm: float | None = None) -> dict:
    """What the chosen stone type does to the construction.

    size: girdle Ø (round) or width (fancy) in mm. setting: the photo's setting ("prong", "bezel",
    "collet", "pave", "cluster", "channel", "tension", "flush") or None. cast_in_place: None lets the
    policy decide; False forces setter-set; True asks for it (refused, with the reason, when unsafe).
    stone_colour: the colour read from the photo (some colours of a heat-safe gem are not heat safe).
    section_mm: the piece's heaviest section, for the caster's flask temperature.

    Returns {cast_in_place, setting, seat_params, holder_params, seats_kwargs, seats_gaps, casting,
    deliverables, export_stone, notes, src}. `seats_kwargs` holds the engine/seats.py arguments for
    each setting function (keyed by its function); `seats_gaps` lists what seats.py still cannot
    build (only the cabochon gem body).
    """
    if stone_type not in STONE_TYPES:
        raise ValueError(f"unknown stone type {stone_type!r}; known: {sorted(STONE_TYPES)}")
    if karat not in GOLD:
        raise ValueError(f"karat {karat} not in {KARATS}")
    if size <= 0:
        raise ValueError("size must be > 0 mm")
    st = STONE_TYPES[stone_type]
    d = float(size)
    dur = durability(stone_type)
    fragile = dur == "fragile"
    notes: list[str] = []

    # 1. Holder: from durability, cut, size and karat.
    forbidden = []
    if dur != "tough" or karat >= 21:
        forbidden.append("tension")  # SPB-116/ST-090 Mohs ≥ 9; a soft 21–22k cannot hold tension
    if fragile:
        forbidden += ["micro_pave", "thin_claws"]
    if st.get("cabochon"):
        forbidden += ["prong", "pave", "cluster", "channel", "flush"]  # opal: full bezel (BZ-052, ST-096)
    requested = setting
    if setting in forbidden:
        alt = "bezel" if fragile else "prong"
        notes.append(f"{setting} is not safe for {st['name']}" + (f" in {karat}k" if dur == "tough" else "")
                     + f": changed to {alt} (SPB-116, BZ-061, soft_gems rule)")
        setting = alt
    if setting is None:
        setting = "bezel" if fragile and d >= 4.0 else "prong"

    k = karat_scale(karat)
    s_stone = seat_rules.FRAGILE_SCALE if fragile else 1.0  # ST-E03
    # what the metal and the stone need at least (soft_gems rule: 6 on large fragile stones), which a photo's count
    # is raised to; unseen, the count is the shared rule's
    min_prongs = 6 if d >= 5.0 and (fragile or karat >= 21) and cut not in seat_rules.CORNERED else 4
    n_prongs = max(min_prongs, seat_rules.prong_count(d, cut))
    base_wall, lip_wall = seat_rules.bezel_walls(d, karat, fragile)
    holder = {
        "setting": setting, "forbidden": sorted(set(forbidden)), "durability": dur,
        "prong_count": n_prongs, "prong_min": min_prongs,
        "prong_d": seat_rules.prong_diameter(d, cut, karat, fragile),
        "prong_d_designer": seat_rules.prong_diameter(d, cut), "prong_scale_karat": k, "prong_scale_stone": s_stone,
        "prong_style": "waisted",
        "bezel_wall_base": base_wall, "bezel_wall_lip": lip_wall,
        # V-prongs / corner guards (BZ-061, engine_defaults v_prong; BZ-053 emerald corners)
        "guard_points": cut in POINTED_CUTS or (fragile and cut in CORNERED_CUTS),
    }
    if k > 1.0:
        notes.append(f"{karat}k is soft (≈ {GOLD[karat]['hv']} HV annealed vs 135 for 18k): prongs ×{k}, bezel "
                     f"walls ×{K.multiplier('bezel_wall', karat)} (ST-E01; BZ-009 asks for a thicker bezel in 22k)")
    if fragile:
        notes.append(f"{st['name']} is fragile: prongs ×{s_stone}, ≥ {min_prongs} prongs, no tension or thin "
                     "claws; occasional-wear advice on rings (ST-E03, BZ-060)")

    # 2. Cast in place?
    if cast_in_place is False:
        cip, why = False, ["setter-set by choice"]
    else:
        cip, why = _cip_decision(stone_type, d, setting, stone_colour)
        if cast_in_place and not cip:
            notes.append("cast in place was requested but refused: " + "; ".join(why))
    notes += why

    # 3. Seat.
    pav = st["pavilion_deg"]
    cone_half = 50.0 if pav is None else round(90.0 - pav, 2)
    hole_ratio = SEAT["hole_ratio"]
    if cip:
        hole_ratio = min(0.5, max(hole_ratio, SEAT["cip_hole_min_mm"] / d))  # ST-E08
    seat = {
        "mode": "cast_in_place" if cip else "setter_set",
        "fit_mm": SEAT["cip_fit_mm"] if cip else SEAT["setter_fit_mm"],
        "girdle_gap_mm": SEAT["cip_girdle_gap_mm"] if cip else SEAT["setter_girdle_gap_mm"],
        "cone_half_angle_deg": cone_half,
        "cone_rim_ratio": None if cip else 0.74,  # CIP: the cutter is the stone itself
        "pavilion_depth_mm": round(pavilion_depth(stone_type, d), 3),
        "girdle_mm": round(st["girdle_pct"] / 100 * d, 3),
        "crown_height_mm": round(crown_height(stone_type, d), 3),
        "total_depth_mm": round(st["depth_pct"] / 100 * d, 3),
        "hole_ratio": round(hole_ratio, 3),
        "blind_allowed": not cip,
        "culet_clearance_mm": SEAT["culet_clearance_mm"],
        "tolerance_mm": st["tolerance_mm"],
        "cutter": "stone body + fit, subtracted after the prongs (notches them)" if cip
                  else "seats.round_seat_cutter at nominal; the setter cuts the bearing",
    }
    if cip:
        seat["prong_overhang_mm"] = SEAT["cip_prong_overhang_mm"]
    if pav is not None and abs(cone_half - 50.0) > 1.0:
        notes.append(f"{st['name']} pavilion {pav}° → seat cone {cone_half}° from the axis "
                     "(the diamond seat is 50°)")
    if st["family"] in ("corundum", "garnet", "beryl") and stone_type != "lab_corundum":
        notes.append("natural coloured stones are often native-cut (deep, bulged pavilion, off-centre culet): "
                     "measure the actual stone and recut the seat (ST-015/016)")

    # 4. seats.py arguments (issue #37 added prong Ø, cone angle, cast in place, hex pitch, collet
    # walls and gem proportions).
    # The prong height is left to seats.py, which has the shared rule and the stone's own angles.
    pitch = round(d + seat["girdle_gap_mm"], 3)
    gem = {"stone_type": stone_type}
    if pav is not None:
        gem |= {"pavilion_deg": pav, "crown_deg": st["crown_deg"]}
    mode = {"cone_half_angle_deg": cone_half, "cast_in_place": cip, "seat_fit": seat["fit_mm"]}
    retain = {"prong_overhang": SEAT["cip_prong_overhang_mm"]}
    seats_kwargs = {
        "prong_head": {"n_prongs": n_prongs, "style": "waisted", "hole_ratio": seat["hole_ratio"],
                       "prong_d": holder["prong_d"], **mode, **retain, **gem},
        "cluster_head": {"hole_ratio": seat["hole_ratio"], "prong_d": holder["prong_d"], **mode, **retain, **gem},
        "seat_only": {"hole_ratio": seat["hole_ratio"], **mode, **gem},
        # seats.py's 0.5 → 0.25 collet is the designer default; only ever thickened (CONVENTIONS §3).
        "collet_setting": {"base_wall": max(0.5, holder["bezel_wall_base"]),
                           "lip_wall": max(0.25, holder["bezel_wall_lip"]), **gem},
        "pave_field": {"hole_ratio": seat["hole_ratio"], "pitch": pitch, **mode, **retain, **gem},
    }
    # 5. What seats.py still cannot build.
    gaps = []
    if pav is None:
        gaps.append({"param": "cabochon gem body", "value": {"depth_pct": st["depth_pct"]},
                     "why": "round_brilliant() models faceted stones only; the 3DM cabochon dome is not built"})

    # 6. Casting schedule for the factory.
    casting = {"process": "stone-in-place" if cip else "standard", "pour_c": GOLD[karat]["pour_c"],
               "liquidus_c": GOLD[karat]["liquidus_c"]}
    if cip:
        casting.update({
            "investment": "stone-in-place gypsum investment (R&R Solitaire, Gold Star Gem Set or SRS Stone Cast)"
                          + (" + 0.5–2 % boric acid by weight" if st["boric_acid"] else ", NO boric acid (dulls CZ)")
                          + "; not phosphate-bonded",
            "burnout_max_c": BURNOUT_CAP_C, "flask_max_c": st["flask_max_c"], "hold_at_cast_temp_min": 60,
            "resin": "use the resin maker's low-temperature (≤ 630 °C) schedule; the standard 740–750 °C "
                     "resin burnout destroys the stones (CIP-024)",
            "fill": "raise the metal temperature, not the flask, for fill (CIP-014)",
            "cooling": "cool in the flask ≥ 60 min, then knock out cold; never quench hot (CIP-016/017; "
                       "Legor allows a quench after 45–60 min, CIP-015)",
            "src": ["CIP-003", "CIP-004", "CIP-006", "CIP-007", "CIP-010", "CIP-011", "CIP-013", "CIP-014",
                    "CIP-015", "CIP-016", "CIP-017", "CIP-023", "CIP-024", "ST-E07"],
        })
        if karat >= 21:
            notes.append(f"{karat}k pours at {GOLD[karat]['pour_c'][0]}–{GOLD[karat]['pour_c'][1]} °C, ≈ 100 °C "
                         "hotter than 18k: more heat into the stones; keep the flask at the low end (CIP-049)")
        if gold_colour == "rose":
            notes.append("rose gold wants an early quench that cracks stones: cast in place in rose gold is "
                         "high risk (CIP-050)")
    else:
        row, flask = flask_range(karat, gold_colour, section_mm)
        casting.update({"flask_c": flask, "section_mm": section_mm, "src": [row]})

    deliver = _deliverables(cip, st, cut, d)
    export_stone = {"material": stone_type, "extra": {"density": st["sg"], "stone_type": st["name"],
                                                       "cast_in_place": cip}}
    src = sorted(set(st["src"]) | set(GOLD[karat]["src"]) | set(casting["src"]))
    return {"stone_type": stone_type, "cut": cut, "size_mm": d, "karat": karat, "setting_requested": requested,
            "cast_in_place": cip, "setting": setting, "seat_params": seat, "holder_params": holder,
            "seats_kwargs": seats_kwargs, "seats_gaps": gaps, "casting": casting, "deliverables": deliver,
            "export_stone": export_stone, "notes": notes, "src": src}


SECTION_THIN, SECTION_THICK = 0.5, 1.2  # mm: the section classes of the flask rows (cast.flask.wg_*)
FLASK_ROWS = {"white": ("cast.flask.wg_thin", "cast.flask.wg_medium", "cast.flask.wg_thick"),
              "yellow": ("cast.flask.au_fine", "alloy.au18y.flask", "cast.flask.au_heavy")}
# one supplier range for every section; the Argen rose rows give the flask in their condition text
FLASK_ALLOY = {(14, "white"): ("cast.flask.argen_14w", None), (18, "rose"): ("alloy.au18r.argen", (480, 510)),
               (14, "rose"): ("alloy.au14r.argen", (480, 510))}


@lru_cache(maxsize=None)
def _metal_rows() -> dict[str, dict]:
    out = {}
    for name in ("casting_rules.csv", "alloys.csv"):
        with open(KNOWLEDGE.parent / "metals_casting" / name, newline="", encoding="utf-8") as f:
            out.update({r["id"]: r for r in csv.DictReader(f)})
    return out


def flask_range(karat: int, gold_colour: str, section_mm: float | None) -> tuple[str, tuple[int, int]]:
    """(knowledge row, (low, high) °C) of the flask at the pour for a piece cast without stones, by alloy colour and
    heaviest section; an unknown section is taken as medium (0.5–1.2 mm). 21k/22k rose uses the yellow rows (no
    rose sheet for them)."""
    row, given = FLASK_ALLOY.get((karat, gold_colour), (None, None))
    if row is None:
        s = SECTION_THIN if section_mm is None else section_mm
        rows = FLASK_ROWS.get(gold_colour, FLASK_ROWS["yellow"])
        row = rows[0] if s < SECTION_THIN else rows[1] if s <= SECTION_THICK else rows[2]
    r = _metal_rows()[row]
    return row, given or (int(float(r["value_min"])), int(float(r["value_max"])))


def casting_sheet(stone_type: str, rows: list[dict], karat: int, gold_colour: str = "yellow",
                  section_mm: float | None = None) -> dict:
    """The caster's instructions for the piece as built (DOCS-01). rows: the delivered stone rows ({shape, size_mm,
    setting, cast_in_place, colour}). One stone set in the resin puts the whole flask on the stone-in-place
    schedule; the lowest limit of every row counts. `lines` is the text for the spec sheet."""
    rules = [construction_rules(stone_type, r["shape"] if r["shape"] != "mixed" else "round",
                                float(min(r["size_mm"])), karat, r["setting"], bool(r["cast_in_place"]),
                                gold_colour, r.get("colour"), section_mm) for r in rows]
    refused = [f"{r['shape']} {min(r['size_mm'])} mm" for r, k in zip(rows, rules)
               if r["cast_in_place"] and not k["cast_in_place"]]
    if refused:
        raise ValueError(f"built cast in place against the stone policy for {stone_type}: {', '.join(refused)}")
    hot = [k for k in rules if k["cast_in_place"]]
    if not hot:
        row, (lo, hi) = flask_range(karat, gold_colour, section_mm)
        return {"process": "standard", "pour_c": GOLD[karat]["pour_c"], "flask_c": (lo, hi), "src": [row],
                "lines": [f"Casting: standard burnout, flask {lo}-{hi} C at the pour."
                          + (" All stones are set after casting." if rows else "")]}
    first = hot[0]["casting"]
    burnout = min(k["casting"]["burnout_max_c"] for k in hot)
    flask = min(k["casting"]["flask_max_c"] for k in hot)
    sheet = {**first, "burnout_max_c": burnout, "flask_max_c": flask,
             "factory_steps": hot[0]["deliverables"]["factory_steps"],
             "src": sorted({i for k in hot for i in k["casting"]["src"]})}
    sheet["lines"] = [
        f"STONE-IN-PLACE CASTING (stone-in-place, stones in the resin): burnout never above {burnout} C, flask "
        f"{flask} C or lower at the pour.",
        f"Investment: {first['investment']}.", f"Resin: {first['resin']}.", f"Cooling: {first['cooling']}.",
        "Steps: " + "; ".join(sheet["factory_steps"]) + "."]
    return sheet


def _deliverables(cip: bool, st: dict, cut: str, d: float) -> dict:
    if cip:
        return {
            "metal_stl": "seats cut to the stone's shape (girdle + 0.03), prongs notched and closed over the crown, "
                         "culet holes open (≥ 0.4), girdles ≥ 0.10 apart; the factory prints, presses the "
                         "stones in, then invests",
            "3dm": "gem solids on the Stones layer, named CAST-IN-PLACE",
            "spec_sheet": [f"STONES CAST IN PLACE: {st['name']}, {cut} {d} mm (list with count)",
                           "buy the stones before printing; they go into the resin before investing",
                           "follow the stone-in-place casting schedule on this sheet",
                           "after casting: inspect every stone (cracks, clouding, frosting), tighten prongs, polish"],
            "factory_steps": ["print resin", "press stones into seats", "invest (stone-in-place investment)",
                              "burnout ≤ 630 °C", "cast", "slow cool, no hot quench", "clean, inspect, polish"],
        }
    return {
        "metal_stl": "nominal seats (cone rim 0.74 × D, through-hole), prongs straight and left long; no stones",
        "3dm": "gem solids on the Stones layer for reference and renders",
        "spec_sheet": [f"stones SET AFTER CASTING: {st['name']}, {cut} {d} mm (list with count)",
                       "the setter cuts the bearings to the actual stones and trims the prongs"],
        "factory_steps": ["print resin", "invest", "burnout", "cast", "clean and pre-polish",
                          "set stones (setter)", "final polish"],
    }


# --- Options for the customer ---------------------------------------------------------------------

PRICE_ORDER = {"budget": 0, "budget-mid": 1, "mid": 2, "mid-premium": 3, "premium": 4, "luxury": 5}
DURABILITY_LABEL = {"tough": "very durable", "hard": "durable", "fragile": "delicate"}
LAB_MADE = {"cz", "moissanite", "diamond_lab", "lab_corundum", "spinel_lab"}
# A colourless stone in the photo reads as "diamond": the founder's four diamond-look options lead.
DIAMOND_LOOK = ("cz", "moissanite", "diamond_lab", "diamond_natural")


def _colour_of(stone: dict) -> str:
    c = str(stone.get("colour") or stone.get("color") or "colourless").lower()
    return COLOUR_ALIASES.get(c, c)


def _comes_in(st: dict, colour: str) -> bool:
    cs = st["colours"]
    return colour in cs or ("any" in cs and colour != "colourless")


def options_for(design_spec: dict, karat: int = 18) -> list[dict]:
    """Stone-type options that fit the design read from the photo.

    design_spec: {"category": "ring"|"pendant"|"earring"|"bracelet"|..., "karat": 18, "stones":
    [{"role": "centre"|"accent"|"melee", "cut": "round", "size_mm": 6.5, "count": 1, "setting":
    "prong", "colour": "colourless", "stone_type": optional, what the photo reader thinks it is}]}.

    Returns one option per stone type that comes in the main stone's colour, best fit first:
    {stone_type, name, recommended, fits_as_photographed, changes, cast_in_place ("all"/"some"/"none"),
    price_tier, labels, pros, cons, per_stone}. Ordering: the type the photo shows; then types that
    keep every setting as photographed; then durable before delicate in rings; then cheaper first. For a
    colourless main stone the four diamond-look types (CZ, moissanite, lab and natural diamond) lead.
    """
    stones = design_spec.get("stones") or []
    if not stones:
        return []
    karat = int(design_spec.get("karat", karat))
    category = design_spec.get("category", "ring")
    main = max(stones, key=lambda s: float(s.get("size_mm", 1.0)))
    colour = _colour_of(main)
    out = []
    for key, st in STONE_TYPES.items():
        if not _comes_in(st, colour):
            continue
        changes, per = [], []
        for s in stones:
            r = construction_rules(key, s.get("cut", "round"), float(s.get("size_mm", 1.0)), karat, s.get("setting"),
                                   stone_colour=_colour_of(s))
            per.append({"role": s.get("role", "stone"), "size_mm": r["size_mm"], "count": int(s.get("count", 1)),
                        "setting": r["setting"], "cast_in_place": r["cast_in_place"],
                        "prong_d": r["holder_params"]["prong_d"], "prong_count": r["holder_params"]["prong_count"]})
            role, h = s.get("role", "stone"), r["holder_params"]
            if s.get("setting") and r["setting"] != s["setting"]:
                changes.append(f"{role}: {s['setting']} → {r['setting']}")
            elif r["setting"] == "prong" and h["prong_scale_stone"] > 1.0:  # karat scaling is common to all
                changes.append(f"{role}: thicker prongs (Ø {h['prong_d']} mm)")
            if r["setting"] == "prong" and s.get("prong_count") and int(s["prong_count"]) < h["prong_min"]:
                changes.append(f"{role}: {s['prong_count']} → {h['prong_min']} prongs")
        n_cip = sum(p["cast_in_place"] for p in per)
        cip = "all" if n_cip == len(per) else ("some" if n_cip else "none")
        dur = durability(key)
        cons = list(st["cons"])
        if category == "ring" and dur == "fragile":
            cons.append("in a ring: for occasional wear (scratches and chips with daily wear)")
        labels = [st["price_tier"], DURABILITY_LABEL[dur],
                  {"all": "cast in place", "some": "partly cast in place", "none": "set after casting"}[cip],
                  "lab-made" if key in LAB_MADE else "natural"]
        out.append({"stone_type": key, "name": st["name"], "fits_as_photographed": not changes,
                    "changes": changes, "cast_in_place": cip, "price_tier": st["price_tier"],
                    "usd_per_ct": st["usd_per_ct"], "labels": labels, "pros": list(st["pros"]), "cons": cons,
                    "per_stone": per})
    photo_type = main.get("stone_type")
    out.sort(key=lambda o: (o["stone_type"] != photo_type,
                            colour == "colourless" and o["stone_type"] not in DIAMOND_LOOK, bool(o["changes"]),
                            category == "ring" and "delicate" in o["labels"], PRICE_ORDER[o["price_tier"]]))
    for i, o in enumerate(out):
        o["recommended"] = i == 0
    return out


def cited_ids() -> set[str]:
    """Every knowledge row id this module cites (the self-check verifies each exists in a CSV)."""
    ids = set()
    for st in STONE_TYPES.values():
        ids |= set(st["src"])
    for g in GOLD.values():
        ids |= set(g["src"])
    ids |= {"CIP-003", "CIP-004", "CIP-006", "CIP-007", "CIP-010", "CIP-011", "CIP-013", "CIP-014", "CIP-015",
            "CIP-016", "CIP-017", "CIP-023", "CIP-024", "CIP-029", "CIP-030", "CIP-031", "CIP-032", "CIP-033",
            "CIP-034", "CIP-035", "CIP-037", "CIP-038", "CIP-040", "CIP-049", "CIP-050", "ST-E01", "ST-E03",
            "ST-E04", "ST-E05", "ST-E06", "ST-E07", "ST-E08", "ST-015", "ST-016", "ST-090", "ST-103", "ST-105",
            "ST-114", "PR-002", "PR-023", "SPB-116", "SPB-118", "BZ-009", "BZ-053", "BZ-060", "BZ-061", "CD-068",
            "CD-069", "CD-070"}
    ids |= {r for rows in FLASK_ROWS.values() for r in rows} | {r for r, _ in FLASK_ALLOY.values()}
    return ids
