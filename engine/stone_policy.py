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

This module has no geometry and no heavy imports; `seats` is imported lazily only to reuse its
prong-diameter rule, so the policy and the geometry can never drift apart.
"""

from __future__ import annotations

import math
from pathlib import Path

KNOWLEDGE = Path(__file__).resolve().parent.parent / "knowledge" / "expert" / "stone_types"

KARATS = (14, 18, 21, 22)

# --- Gold: karat-dependent numbers ----------------------------------------------------------------
# Annealed hardness (HV) and yellow-gold pour range (°C). Prongs and bezel walls in a softer alloy
# are scaled by the cube root of the hardness ratio to 18k (bending strength of a round prong grows
# with yield stress × Ø³; HV is the proxy for yield). ENGINEERING rule, floor 1.0, so nothing goes
# below the designer gauges (CONVENTIONS §3, measured on 18k files).
GOLD = {
    14: {"hv": 140, "pour_c": (930, 1020), "liquidus_c": 910, "src": ["alloy.au14y.cast_temp", "alloy.au14y.hv_cast.upmr", "alloy.au14y.melt.umicore"]},
    18: {"hv": 135, "pour_c": (930, 1000), "liquidus_c": 870, "src": ["alloy.au18y.cast_temp.legor", "alloy.au18y.hv_annealed", "alloy.au18y.melt.legor"]},
    # 21k: no supplier sheet found; interpolated between 18k and 22k by fineness (ST-K21).
    21: {"hv": 90, "pour_c": (1000, 1080), "liquidus_c": 950, "src": ["ST-K21"]},
    22: {"hv": 75, "pour_c": (1030, 1100), "liquidus_c": 980, "src": ["alloy.au22y.cast_temp", "alloy.au22y.hv_annealed", "alloy.au22y.melt.cookson"]},
}


def karat_scale(karat: int) -> float:
    """Prong/bezel scale for the alloy: (HV18 / HVk)^(1/3), never below 1.0. 22k → 1.22, 21k → 1.14."""
    if karat not in GOLD:
        raise ValueError(f"karat {karat} not in {KARATS}")
    return round(max(1.0, (GOLD[18]["hv"] / GOLD[karat]["hv"]) ** (1 / 3)), 3)


# --- Stone types ----------------------------------------------------------------------------------
# cip: "yes" | "care" (cast in place with the conditions below; the factory may still choose
# setter-set) | "no". flask_max_c: highest flask temperature at the pour that the stone tolerates;
# burnout_max_c: highest burnout soak. durability: "tough" (Mohs ≥ 9, toughness good+),
# "hard" (Mohs ≥ 8 but brittle or cleavable), "fragile" (Mohs < 8 with poor/fair toughness, fissures,
# or cleavage) → decides the holder. Proportions are for the round brilliant (or the type's typical
# faceted round) and set the seat cone and the culet clearance.

STONE_TYPES: dict[str, dict] = {
    "cz": {
        "name": "Cubic zirconia", "family": "simulant", "colours": "any",
        "mohs": (8.0, 8.5), "toughness": "fair", "cleavage": False, "durability": "hard",
        "sg": 5.8, "ri": 2.15,
        "cip": "yes", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": False,
        "pavilion_deg": 41.0, "crown_deg": 34.0, "depth_pct": 62.0, "girdle_pct": 3.0,
        "tolerance_mm": 0.03, "price_tier": "budget",
        "pros": ["lowest cost", "safe to cast in place in gold (most common stone-in-place stone)",
                 "any colour, precise calibrated sizes"],
        "cons": ["wears and scratches over years (Mohs 8–8.5)", "chips at the girdle/culet more easily than diamond",
                 "some coloured CZ shift colour in the burnout; ask the supplier for heat-resistant grades"],
        "src": ["cast.sip.schuster_cz", "CD-067", "SIM-010", "SIM-012"],
    },
    "diamond_natural": {
        "name": "Natural diamond", "family": "diamond", "colours": ["colourless", "yellow", "brown", "pink", "black"],
        "mohs": (10.0, 10.0), "toughness": "good", "cleavage": True, "durability": "tough",
        "sg": 3.52, "ri": 2.42,
        "cip": "care", "burnout_max_c": 630, "flask_max_c": 530, "boric_acid": True,
        "pavilion_deg": 40.75, "crown_deg": 34.5, "depth_pct": 61.5, "girdle_pct": 3.5,
        "tolerance_mm": 0.05, "price_tier": "luxury",
        "pros": ["hardest and most valuable", "suits every setting incl. tension and micro-pavé",
                 "melee can be cast in place with a stone-in-place schedule"],
        "cons": ["highest cost", "included or fracture-filled stones can crack or cloud in the flask: "
                 "cast in place only clean melee; set larger stones after casting"],
        "src": ["cast.sip.schuster_diam", "cast.sip.romanoff", "cast.sip.boric", "CD-067"],
    },
    "diamond_lab": {
        "name": "Lab-grown diamond", "family": "diamond", "colours": ["colourless", "yellow", "pink", "blue"],
        "mohs": (10.0, 10.0), "toughness": "good", "cleavage": True, "durability": "tough",
        "sg": 3.52, "ri": 2.42,
        "cip": "care", "burnout_max_c": 630, "flask_max_c": 530, "boric_acid": True,
        "pavilion_deg": 40.75, "crown_deg": 34.5, "depth_pct": 61.5, "girdle_pct": 3.5,
        "tolerance_mm": 0.05, "price_tier": "mid",
        "pros": ["same hardness, look and sizes as natural diamond", "a fraction of the natural price",
                 "cast in place like natural melee"],
        "cons": ["lower resale value", "some CVD stones are colour-treated after growth; keep the flask at or "
                 "below the diamond limit"],
        "src": ["LAB-001", "LAB-002", "cast.sip.schuster_diam"],
    },
    "moissanite": {
        "name": "Moissanite", "family": "simulant", "colours": ["colourless", "any"],
        "mohs": (9.25, 9.25), "toughness": "excellent", "cleavage": False, "durability": "tough",
        "sg": 3.21, "ri": 2.65,
        "cip": "yes", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 40.75, "crown_deg": 34.5, "depth_pct": 62.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.05, "price_tier": "budget-mid",
        "pros": ["nearly as hard as diamond, very tough", "very heat tolerant: casts in place",
                 "more fire than diamond at a low price"],
        "cons": ["rainbow fire and doubling read as 'not diamond' to experts",
                 "turns yellow while hot (returns when cool); do not judge colour out of the flask"],
        "src": ["SIM-001", "SIM-004", "CD-067"],
    },
    "sapphire": {
        "name": "Sapphire (natural)", "family": "corundum", "colours": ["blue", "pink", "yellow", "white", "green", "purple", "orange"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "durability": "tough",
        "sg": 4.0, "ri": 1.77,
        "cip": "care", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "premium",
        "pros": ["hard and tough: any setting", "heat-treated stones already survived higher heat"],
        "cons": ["stones with large inclusions or fissures can crack in the flask",
                 "cut deeper than diamond: deeper seat and culet hole"],
        "src": ["cast.sip.schuster_cz", "CD-067"],
    },
    "ruby": {
        "name": "Ruby (natural)", "family": "corundum", "colours": ["red", "pink"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "durability": "tough",
        "sg": 4.0, "ri": 1.77,
        "cip": "care", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "premium",
        "pros": ["hard and tough: any setting"],
        "cons": ["lead-glass-filled (composite) rubies are damaged by heat: never cast them in place",
                 "cut deeper than diamond: deeper seat and culet hole"],
        "src": ["cast.sip.schuster_cz", "CD-067"],
    },
    "lab_corundum": {
        "name": "Lab-grown sapphire / ruby", "family": "corundum", "colours": ["blue", "red", "pink", "white", "yellow", "purple"],
        "mohs": (9.0, 9.0), "toughness": "excellent", "cleavage": False, "durability": "tough",
        "sg": 4.0, "ri": 1.77,
        "cip": "yes", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 63.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.05, "price_tier": "budget-mid",
        "pros": ["clean, calibrated, heat safe: the most reliable coloured stone to cast in place",
                 "hard and tough: any setting"],
        "cons": ["lower value than natural"],
        "src": ["cast.sip.schuster_cz", "CD-067", "LAB-015", "LAB-016"],
    },
    "spinel_lab": {
        "name": "Lab-grown spinel", "family": "spinel", "colours": ["blue", "red", "pink", "white", "green", "any"],
        "mohs": (8.0, 8.0), "toughness": "good", "cleavage": False, "durability": "hard",
        "sg": 3.6, "ri": 1.72,
        "cip": "yes", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 63.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.05, "price_tier": "budget",
        "pros": ["cheap coloured stone that casts in place (a synthetic)", "harder than quartz-family gems"],
        "cons": ["no tension settings"],
        "src": ["cast.sip.schuster_cz", "CD-067"],
    },
    "garnet": {
        "name": "Garnet", "family": "garnet", "colours": ["red", "orange", "green", "purple"],
        "mohs": (6.5, 7.5), "toughness": "fair", "cleavage": False, "durability": "hard",
        "sg": 3.8, "ri": 1.76,
        "cip": "care", "burnout_max_c": 680, "flask_max_c": 600, "boric_acid": True,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "budget",
        "pros": ["affordable natural coloured stone", "listed as castable in place"],
        "cons": ["softer: scratches in daily-wear rings", "no tension settings"],
        "src": ["cast.sip.schuster_cz", "CD-067"],
    },
    "emerald": {
        "name": "Emerald", "family": "beryl", "colours": ["green"],
        "mohs": (7.5, 8.0), "toughness": "poor", "cleavage": False, "durability": "fragile",
        "sg": 2.72, "ri": 1.58,
        "cip": "no", "burnout_max_c": 350, "flask_max_c": 350, "boric_acid": False,
        "pavilion_deg": 43.0, "crown_deg": 38.0, "depth_pct": 65.0, "girdle_pct": 4.0,
        "tolerance_mm": 0.2, "price_tier": "premium",
        "pros": ["the classic green stone"],
        "cons": ["never cast in place: fissures and oil/resin fillings fail above about 350 °C",
                 "brittle: needs a bezel, half-bezel or protected corners; no tension, no thin claws"],
        "src": ["cast.sip.emerald", "cast.sip.unsuitable", "BZ-053", "PR-061", "PR-062"],
    },
    "opal": {
        "name": "Opal", "family": "opal", "colours": ["white", "black", "fire", "any"],
        "mohs": (5.0, 6.5), "toughness": "poor", "cleavage": False, "durability": "fragile",
        "sg": 2.1, "ri": 1.45,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": None, "crown_deg": None, "depth_pct": 50.0, "girdle_pct": 0.0,  # cabochon
        "tolerance_mm": 0.2, "price_tier": "mid-premium",
        "pros": ["unique play of colour"],
        "cons": ["never cast in place: contains water, cracks (crazes) with heat",
                 "soft: full bezel only; no prongs on rings, no tension"],
        "src": ["cast.sip.unsuitable", "CD-067", "BZ-052", "PR-063"],
    },
    "tanzanite": {
        "name": "Tanzanite", "family": "zoisite", "colours": ["blue", "purple"],
        "mohs": (6.0, 7.0), "toughness": "poor", "cleavage": True, "durability": "fragile",
        "sg": 3.35, "ri": 1.70,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.2, "price_tier": "mid-premium",
        "pros": ["vivid violet-blue"],
        "cons": ["cleavage and thermal-shock risk: never cast in place", "protective setting in rings"],
        "src": ["BZ-055", "PR-061"],
    },
    "topaz": {
        "name": "Topaz", "family": "topaz", "colours": ["blue", "white", "pink", "yellow"],
        "mohs": (8.0, 8.0), "toughness": "poor", "cleavage": True, "durability": "fragile",
        "sg": 3.53, "ri": 1.62,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 43.0, "crown_deg": 38.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "budget",
        "pros": ["cheap large coloured stones"],
        "cons": ["perfect cleavage: never cast in place, no tension, protect from knocks"],
        "src": ["cast.sip.unsuitable", "BZ-060"],
    },
    "amethyst": {
        "name": "Amethyst / quartz", "family": "quartz", "colours": ["purple", "yellow", "pink", "green", "white"],
        "mohs": (7.0, 7.0), "toughness": "good", "cleavage": False, "durability": "fragile",
        "sg": 2.66, "ri": 1.55,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 43.0, "crown_deg": 40.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "budget",
        "pros": ["cheap large coloured stones"],
        "cons": ["fades or changes colour with heat: never cast in place", "scratches in daily-wear rings"],
        "src": ["cast.sip.unsuitable", "CD-067"],
    },
    "peridot": {
        "name": "Peridot", "family": "olivine", "colours": ["green"],
        "mohs": (6.5, 7.0), "toughness": "fair", "cleavage": False, "durability": "fragile",
        "sg": 3.34, "ri": 1.67,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 42.0, "crown_deg": 36.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "budget",
        "pros": ["affordable green"],
        "cons": ["fractures with rapid heat: never cast in place", "protective prongs or bezel"],
        "src": ["cast.sip.unsuitable", "BZ-056"],
    },
    "aquamarine": {
        "name": "Aquamarine", "family": "beryl", "colours": ["blue"],
        "mohs": (7.5, 8.0), "toughness": "good", "cleavage": False, "durability": "hard",
        "sg": 2.72, "ri": 1.58,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 43.0, "crown_deg": 38.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "mid",
        "pros": ["clean light-blue stones, durable enough for rings"],
        "cons": ["beryl: colour and liquid inclusions are heat-sensitive; set after casting"],
        "src": ["ST-AQUA"],
    },
    "tourmaline": {
        "name": "Tourmaline", "family": "tourmaline", "colours": ["green", "pink", "blue", "any"],
        "mohs": (7.0, 7.5), "toughness": "fair", "cleavage": False, "durability": "fragile",
        "sg": 3.06, "ri": 1.63,
        "cip": "no", "burnout_max_c": 0, "flask_max_c": 0, "boric_acid": False,
        "pavilion_deg": 43.0, "crown_deg": 38.0, "depth_pct": 65.0, "girdle_pct": 3.5,
        "tolerance_mm": 0.1, "price_tier": "mid",
        "pros": ["wide colour range"],
        "cons": ["Rio Grande lists it unsuitable for stone-in-place (one study had it survive 550–700 °C): "
                 "set after casting"],
        "src": ["cast.sip.unsuitable", "cast.sip.tourmaline"],
    },
}

TOUGHNESS_RANK = {"poor": 0, "fair": 1, "good": 2, "excellent": 3}

# Colour words the photo reader may give → stone types that come in that colour.
COLOUR_ALIASES = {"white": "colourless", "clear": "colourless", "colorless": "colourless",
                  "violet": "purple", "teal": "blue", "champagne": "yellow"}

# --- Seat and holder rules (shared) ---------------------------------------------------------------

SEAT = {
    # Setter-set: model the seat at the nominal stone size (cone rim 0.74 × D); the setter cuts
    # the bearing to the actual stone (SPB-118 records CAD seats 0.05–0.12 oversize; designer files
    # are at nominal: CONVENTIONS §3 "cup OD = stone").
    "setter_fit_mm": 0.0,
    # Cast in place: the resin seat is the stone's own cutter, girdle cylinder Ø + 0.02-0.05 so the
    # stone presses in and does not rock (CD-070 "seats must fit the stone closely"; ST-* fit rows).
    "cip_fit_mm": 0.03,
    # Girdles never touch in a cast-in-place piece (CD-069, cast.sip.girdle_gap): ≥ 0.10 between
    # girdles (ENGINEERING: the forum 0.1 in CD-069 notes; designer pavé ships 0.05, too tight).
    "cip_girdle_gap_mm": 0.10,
    "setter_girdle_gap_mm": 0.05,  # CONVENTIONS §3 pavé pitch = stone + 0.05
    # Investment must reach the pavilion from below (CD-068): open hole, never blind.
    "cip_hole_ratio": 0.45,
    # Prong tips must already close over the crown in the resin (no setter): overlap 0.10–0.15 mm
    # past the girdle into the crown (CD-070 "notch prongs to hold stones"; ENGINEERING value).
    "cip_prong_overhang_mm": 0.12,
    # Gap from the culet to the bottom of the culet hole / finger (PR-023 0.8 culet-to-finger).
    "culet_to_finger_mm": 0.8,
}


def pavilion_depth(stone_type: str, d: float) -> float:
    st = STONE_TYPES[stone_type]
    if st["pavilion_deg"] is None:
        return 0.0
    return d / 2 * math.tan(math.radians(st["pavilion_deg"]))


def crown_height(stone_type: str, d: float) -> float:
    st = STONE_TYPES[stone_type]
    if st["crown_deg"] is None:  # cabochon: dome height
        return st["depth_pct"] / 100 * d
    table = 0.57
    return (d / 2) * (1 - table) * math.tan(math.radians(st["crown_deg"]))


def _prong_d_rule(stone_d: float) -> float:
    """Designer prong Ø from seats.prong_diameter (CONVENTIONS §3); lazily imported so this module
    stays importable without CadQuery. Falls back to the same table if seats cannot be imported."""
    try:
        import seats  # noqa: PLC0415
        return seats.prong_diameter(stone_d)
    except Exception:  # pragma: no cover - seats needs cadquery/manifold3d
        if stone_d <= 1.6:
            return max(0.53, 0.37 * stone_d)
        if stone_d <= 3.0:
            return 0.60
        if stone_d < 5.0:
            return 0.70
        return min(1.08, max(0.85, 0.17 * stone_d))


def _bezel_walls(stone_d: float) -> tuple[float, float]:
    """bench_setting engine_defaults bezel_tube_flush.wall_thickness (BZ-007/009/017/018/010)."""
    if stone_d <= 5.0:
        return 0.45, 0.25
    if stone_d <= 8.0:
        t = (stone_d - 5.0) / 3.0
        return 0.45 + t * (0.8 - 0.45), 0.3
    return 0.8, 0.4


def _cip_decision(stone_type: str, size_mm: float, karat: int, setting: str | None) -> tuple[bool, list[str]]:
    st = STONE_TYPES[stone_type]
    why = []
    if st["cip"] == "no":
        why.append(f"{st['name']} does not survive the burnout/pour ({', '.join(st['src'][:2])})")
        return False, why
    if setting in ("tension", "channel_invisible"):
        why.append(f"{setting} settings are fitted at the bench, not cast in place")
        return False, why
    if setting == "bezel" and size_mm > 3.0:
        why.append("a cast bezel around a larger stone shrinks onto it and can crack it: set after casting "
                   "(CD-071, cast.sip.tourmaline: bezel had the highest breakage)")
        return False, why
    # Large stones carry more risk (thermal gradient across the stone, inclusions): melee and small
    # stones only. ENGINEERING limit from CIP-* rows (stone-in-place is a melee/small-stone process).
    limit = CIP_MAX_SIZE_MM.get(st["family"], CIP_MAX_SIZE_MM["default"])
    if size_mm > limit:
        why.append(f"{size_mm} mm is above the {limit} mm cast-in-place limit for {st['family']}: set after casting")
        return False, why
    pour_lo, _ = GOLD[karat]["pour_c"]
    why.append(f"cast in place: flask ≤ {st['flask_max_c']} °C at the pour, burnout ≤ {st['burnout_max_c']} °C, "
               f"{karat}k pour from {pour_lo} °C")
    if st["cip"] == "care":
        why.append("with care: only clean, untreated (not fracture- or glass-filled) stones")
    return True, why


# Largest stone the engine will cast in place, by family (ENGINEERING; see ST-CIPSIZE rows).
CIP_MAX_SIZE_MM = {"default": 3.0, "simulant": 8.0, "corundum": 5.0, "spinel": 5.0, "diamond": 3.0, "garnet": 4.0}


def construction_rules(stone_type: str, cut: str, size: float, karat: int, setting: str | None = None,
                       cast_in_place: bool | None = None, wear: str = "daily") -> dict:
    """What the chosen stone type does to the construction.

    size: girdle Ø (round) or width (fancy) in mm. setting: the photo's setting ("prong", "bezel",
    "collet", "pave", "cluster", "channel", "tension", "flush") or None. cast_in_place: None lets the
    policy decide; False forces setter-set; True asks for it (refused, with the reason, when unsafe).

    Returns {cast_in_place, setting, seat_params, holder_params, seats_kwargs, casting, deliverables,
    export_stone, seats_gaps, notes, src}. `seats_kwargs` holds only arguments engine/seats.py takes
    today; `seats_gaps` lists what the policy wants that seats.py cannot take yet (follow-up issue).
    """
    if stone_type not in STONE_TYPES:
        raise ValueError(f"unknown stone type {stone_type!r}; known: {sorted(STONE_TYPES)}")
    if karat not in GOLD:
        raise ValueError(f"karat {karat} not in {KARATS}")
    if size <= 0:
        raise ValueError("size must be > 0 mm")
    st = STONE_TYPES[stone_type]
    d = float(size)
    notes: list[str] = []
    src = list(st["src"]) + list(GOLD[karat]["src"])

    # 1. Holder: from durability, size, karat.
    setting_in = setting
    forbidden = []
    if st["mohs"][0] < 9.0 or karat >= 21:
        forbidden.append("tension")  # SPB-116: Mohs ≥ 9; tension needs a hard (work-hardened) alloy
    if st["durability"] == "fragile":
        forbidden += ["micro_pave", "thin_claws"]
    if stone_type == "opal":
        forbidden += ["prong", "pave", "cluster", "channel"]
    if setting in forbidden:
        alt = "bezel" if st["durability"] == "fragile" or stone_type == "opal" else "prong"
        notes.append(f"{setting} is not safe for {st['name']}"
                     + (f" in {karat}k" if setting == "tension" and st["mohs"][0] >= 9 else "")
                     + f": changed to {alt} (BZ-061, SPB-116, soft_gems rule)")
        setting = alt
    if setting is None:
        setting = "bezel" if st["durability"] == "fragile" and d >= 4.0 else "prong"

    k = karat_scale(karat)
    fragile = st["durability"] == "fragile"
    # Fragile stones: thicker prongs (+15 %) and 6 prongs on stones ≥ 5 mm (ENGINEERING from
    # soft_gems rule "use 6 prongs, guard every point" and PR-061).
    prong_d = _prong_d_rule(d) * k * (1.15 if fragile else 1.0)
    if d >= 5.0:
        n_prongs = 6 if (fragile or karat >= 21) else 4
    else:
        n_prongs = 4 if d > 2.0 else 3
    if fragile and d < 5.0:
        n_prongs = max(n_prongs, 4)
    base_wall, lip_wall = _bezel_walls(d)
    holder = {
        "setting": setting, "forbidden": sorted(set(forbidden)),
        "prong_count": n_prongs, "prong_d": round(prong_d, 3), "prong_d_designer": round(_prong_d_rule(d), 3),
        "prong_scale_karat": k, "prong_scale_stone": 1.15 if fragile else 1.0,
        "prong_style": "waisted",
        "bezel_wall_base": round(max(base_wall * k, base_wall), 3), "bezel_wall_lip": round(lip_wall * k, 3),
        "guard_points": cut in ("pear", "marquise", "princess", "heart", "trillion") or fragile,
    }
    if karat >= 21:
        notes.append(f"{karat}k is soft (annealed ≈ {GOLD[karat]['hv']} HV vs 135 HV for 18k): prongs and bezel "
                     f"walls ×{k} (BZ-009: thicker bezel for 22k)")

    # 2. Cast in place?
    if cast_in_place is False:
        cip, why = False, ["setter-set by choice"]
    else:
        cip, why = _cip_decision(stone_type, d, karat, setting)
        if cast_in_place and not cip:
            notes.append("cast in place was requested but refused: " + "; ".join(why))
    notes += why

    # 3. Seat.
    pav = st["pavilion_deg"]
    cone_half = 50.0 if pav is None else round(90.0 - pav, 2)
    pav_depth = pavilion_depth(stone_type, d)
    girdle_t = st["girdle_pct"] / 100 * d
    seat = {
        "mode": "cast_in_place" if cip else "setter_set",
        "fit_mm": SEAT["cip_fit_mm"] if cip else SEAT["setter_fit_mm"],
        "girdle_gap_mm": SEAT["cip_girdle_gap_mm"] if cip else SEAT["setter_girdle_gap_mm"],
        "cone_half_angle_deg": cone_half,
        "cone_rim_ratio": None if cip else 0.74,  # CIP: the cutter is the stone itself
        "pavilion_depth_mm": round(pav_depth, 3),
        "girdle_mm": round(girdle_t, 3),
        "crown_height_mm": round(crown_height(stone_type, d), 3),
        "total_depth_mm": round(st["depth_pct"] / 100 * d, 3),
        "hole_ratio": SEAT["cip_hole_ratio"] if cip else 0.45,
        "blind_allowed": not cip,
        "culet_clearance_mm": SEAT["culet_to_finger_mm"],
        "tolerance_mm": st["tolerance_mm"],
        "cutter": "stone body + fit (cuts prongs too)" if cip else "seats.round_seat_cutter (nominal)",
    }
    if cip:
        seat["prong_overhang_mm"] = SEAT["cip_prong_overhang_mm"]
    if pav is not None and abs(cone_half - 50.0) > 1.0:
        notes.append(f"{st['name']} pavilion {pav}° → seat cone {cone_half}° from the axis (seats.py uses 50°)")

    # 4. seats.py arguments it accepts today.
    prong_height = max(0.6, min(1.0, crown_height(stone_type, d) * 0.6 + 0.3)) if not cip else \
        max(0.6, min(1.0, girdle_t + SEAT["cip_prong_overhang_mm"] + 0.3))
    pitch = d + seat["girdle_gap_mm"]
    seats_kwargs = {
        "prong_head": {"n_prongs": n_prongs, "style": "waisted", "hole_ratio": seat["hole_ratio"],
                       "prong_height": round(prong_height, 3)},
        "cluster_head": {"hole_ratio": seat["hole_ratio"], "prong_height": round(prong_height, 3)},
        "seat_only": {"hole_ratio": seat["hole_ratio"]},
        "collet_setting": {},
        "pave_field": {"hole_ratio": seat["hole_ratio"], "pitch": round(pitch, 3)},
    }
    # 5. What seats.py cannot take yet → follow-up issue (do not edit seats.py here).
    gaps = []
    if abs(holder["prong_d"] - holder["prong_d_designer"]) > 1e-6:
        gaps.append({"param": "prong_d", "value": holder["prong_d"],
                     "why": "prong Ø scaled for karat/stone; prong_head/cluster_head take no prong Ø"})
    if abs(cone_half - 50.0) > 1.0:
        gaps.append({"param": "cone_half_angle_deg", "value": cone_half,
                     "why": "seat cone must match the stone's pavilion; RULES fixes 50°"})
    if cip:
        gaps.append({"param": "seat_fit / cip", "value": SEAT["cip_fit_mm"],
                     "why": "cast in place: subtract the stone cutter after the prongs (prongs notched to "
                            "the stone, tips over the crown); round_seat_cutter has no fit offset"})
        gaps.append({"param": "pave_field pitch (hex)", "value": round(pitch, 3),
                     "why": "girdle gap ≥ 0.10 needs a hex pitch override; pitch only applies to rail rows"})
    if holder["bezel_wall_base"] > 0.5 + 1e-6 or holder["bezel_wall_lip"] > 0.25 + 1e-6:
        gaps.append({"param": "collet walls", "value": (holder["bezel_wall_base"], holder["bezel_wall_lip"]),
                     "why": "collet_setting fixes walls 0.5 → 0.25"})
    if abs(st["depth_pct"] - 61.5) > 1.0 and pav is not None:
        gaps.append({"param": "gem proportions", "value": {"pavilion_deg": pav, "crown_deg": st["crown_deg"]},
                     "why": "round_brilliant/girdle_height assume a diamond; 3DM gems and girdle height differ"})

    # 6. Casting schedule (factory instructions).
    casting = {
        "process": "stone-in-place" if cip else "standard",
        "pour_c": GOLD[karat]["pour_c"],
        "liquidus_c": GOLD[karat]["liquidus_c"],
    }
    if cip:
        casting.update({
            "investment": "stone-in-place investment (e.g. Romanoff Solitaire) or gypsum investment"
                          + (" + 2 % boric acid by weight" if st["boric_acid"] else ", no boric acid"),
            "burnout_max_c": st["burnout_max_c"], "flask_max_c": st["flask_max_c"],
            "cool_before_quench_min": 60, "quench": "never quench hot; air-cool in the flask ≥ 45–60 min",
            "src": ["cast.sip.romanoff", "cast.sip.schuster_diam", "cast.sip.schuster_cz", "cast.sip.boric",
                    "cast.sip.cool", "CD-072"],
        })
        if karat >= 21:
            notes.append(f"{karat}k pours ≥ {GOLD[karat]['pour_c'][0]} °C, about 100 °C hotter than 18k: more "
                         "thermal shock on the stones; keep the flask at the low end")
    else:
        casting.update({"flask_c": (600, 650), "src": ["alloy.au18y.flask"]})

    # 7. Deliverables.
    deliver = _deliverables(cip, st, cut, d)
    export_stone = {"material": stone_type, "extra": {"density": st["sg"], "stone_type": st["name"],
                                                       "cast_in_place": cip}}
    return {"stone_type": stone_type, "cut": cut, "size_mm": d, "karat": karat, "setting_requested": setting_in,
            "cast_in_place": cip, "setting": setting, "seat_params": seat, "holder_params": holder,
            "seats_kwargs": seats_kwargs, "seats_gaps": gaps, "casting": casting, "deliverables": deliver,
            "export_stone": export_stone, "notes": notes, "src": sorted(set(src))}


def _deliverables(cip: bool, st: dict, cut: str, d: float) -> dict:
    if cip:
        return {
            "metal_stl": "seats cut to the stone's shape (fit +0.03), prongs notched and closed over the crown, "
                         "culet holes open, girdles ≥ 0.10 apart; print, press the stones in, then invest",
            "3dm": "gem solids on the Stones layer, marked CAST-IN-PLACE",
            "spec_sheet": [f"STONES CAST IN PLACE: {st['name']}, {cut} {d} mm (list with count)",
                           "buy the stones before printing; they go into the resin before investing",
                           "use the stone-in-place casting schedule on this sheet",
                           "after casting: check every stone for cracks/clouding, tighten prongs, polish"],
            "factory_steps": ["print resin", "press stones into seats", "invest (stone-in-place)",
                              "burnout ≤ limit", "cast", "slow cool, no hot quench", "clean, inspect, polish"],
        }
    return {
        "metal_stl": "nominal seats (cone rim 0.74 × D, through-hole), prongs straight and left long; no stones",
        "3dm": "gem solids on the Stones layer for reference and renders",
        "spec_sheet": [f"stones SET AFTER CASTING: {st['name']}, {cut} {d} mm (list with count)",
                       "setter cuts the bearings to the actual stones and trims the prongs"],
        "factory_steps": ["print resin", "invest", "burnout", "cast", "clean and pre-polish",
                          "set stones (setter)", "final polish"],
    }


# --- Options for the customer ---------------------------------------------------------------------

def _colour_of(stone: dict) -> str:
    c = str(stone.get("colour") or stone.get("color") or "colourless").lower()
    return COLOUR_ALIASES.get(c, c)


def _comes_in(st: dict, colour: str) -> bool:
    cs = st["colours"]
    return cs == "any" or colour in cs or ("any" in cs and colour != "colourless")


PRICE_ORDER = {"budget": 0, "budget-mid": 1, "mid": 2, "mid-premium": 3, "premium": 4, "luxury": 5}


def options_for(design_spec: dict, karat: int = 18) -> list[dict]:
    """Stone-type options that fit the design read from the photo.

    design_spec: {"category": "ring"|"pendant"|"earring"|"bracelet"|..., "stones": [{"role":
    "centre"|"accent"|"melee", "cut": "round", "size_mm": 6.5, "count": 1, "setting": "prong",
    "colour": "colourless"}], "karat": 18}. Missing fields get defaults.

    Returns one option per stone type that comes in the photo's main colour, best fit first:
    {stone_type, name, recommended, fits_as_photographed, changes, cast_in_place, price_tier,
    labels, pros, cons, per_stone: [construction summary per spec stone]}.
    """
    stones = design_spec.get("stones") or []
    karat = int(design_spec.get("karat", karat))
    category = design_spec.get("category", "ring")
    if not stones:
        return []
    main = max(stones, key=lambda s: float(s.get("size_mm", 1.0)))
    colour = _colour_of(main)
    out = []
    for key, st in STONE_TYPES.items():
        if not _comes_in(st, colour):
            continue
        changes, per, cip_all = [], [], True
        for s in stones:
            r = construction_rules(key, s.get("cut", "round"), float(s.get("size_mm", 1.0)), karat,
                                   s.get("setting"))
            per.append({"role": s.get("role", "stone"), "size_mm": r["size_mm"], "setting": r["setting"],
                        "cast_in_place": r["cast_in_place"], "prong_d": r["holder_params"]["prong_d"]})
            cip_all &= r["cast_in_place"]
            if s.get("setting") and r["setting"] != s.get("setting"):
                changes.append(f"{s.get('role', 'stone')}: {s.get('setting')} → {r['setting']}")
        ring_fragile = category == "ring" and st["durability"] == "fragile"
        cons = list(st["cons"])
        if ring_fragile:
            cons.append("for occasional wear in a ring (scratches and chips with daily wear)")
        labels = [st["price_tier"], {"tough": "very durable", "hard": "durable", "fragile": "delicate"}[st["durability"]],
                  "cast in place" if cip_all else ("partly cast in place" if any(p["cast_in_place"] for p in per)
                                                    else "set after casting")]
        if st["family"] in ("simulant",) or key in ("diamond_lab", "lab_corundum", "spinel_lab"):
            labels.append("lab-made")
        if key == "diamond_natural" or key in ("sapphire", "ruby", "emerald"):
            labels.append("natural")
        fit = 2 if not changes else 1
        if ring_fragile:
            fit -= 1
        out.append({"stone_type": key, "name": st["name"], "fits_as_photographed": not changes,
                    "changes": changes, "cast_in_place": cip_all, "price_tier": st["price_tier"],
                    "labels": labels, "pros": list(st["pros"]), "cons": cons, "per_stone": per,
                    "_fit": fit})
    photo_type = main.get("stone_type")
    out.sort(key=lambda o: (o["stone_type"] != photo_type, -o["_fit"], PRICE_ORDER[o["price_tier"]]))
    for i, o in enumerate(out):
        o.pop("_fit")
        o["recommended"] = i == 0
    return out


def cited_ids() -> set[str]:
    """Every rule id this module cites (checked against the knowledge CSVs by the self-check)."""
    ids = set()
    for st in STONE_TYPES.values():
        ids |= set(st["src"])
    for g in GOLD.values():
        ids |= set(g["src"])
    ids |= {"cast.sip.romanoff", "cast.sip.schuster_diam", "cast.sip.schuster_cz", "cast.sip.boric",
            "cast.sip.cool", "CD-072", "alloy.au18y.flask"}
    return ids
