"""The one rule set for what holds a stone: prong Ø, prong height and count, bezel walls, beads, carats.

`seats.py` (mesh path), `recommend.py`, `stone_policy.py` and `cad/heads.py` (CAD path) all call these functions, so a
recommended dimension and the built one cannot differ. The numbers are read from the knowledge base, never copied:
- `knowledge/expert/bench_setting/engine_defaults.yaml` (each value with its rule ids and designer evidence)
- `knowledge/expert/gold_production/engine_defaults.yaml`, through karat.py (soft 21k/22k)
- `knowledge/expert/gems_settings/cuts_mm_carat.csv` (weight factors)

All sizes are mm; a fancy stone is given by its WIDTH (across, not along). No CadQuery and no geometry here.
"""
from __future__ import annotations

import csv
import math
from functools import lru_cache
from pathlib import Path

import yaml

import karat as K

EXPERT = Path(__file__).resolve().parent.parent / "knowledge" / "expert"
BENCH = EXPERT / "bench_setting" / "engine_defaults.yaml"
CARATS = EXPERT / "gems_settings" / "cuts_mm_carat.csv"

FRAGILE_SCALE = 1.15  # ST-E03 (stone_types/rules.csv): prongs and bezel walls round a fragile stone
CORNERED = ("princess", "emerald", "asscher", "radiant", "cushion", "wedge", "baguette", "tapered_baguette",
            "lozenge", "hexagon", "kite", "trapezoid", "halfmoon")


@lru_cache(maxsize=None)
def bench() -> dict:
    return yaml.safe_load(BENCH.read_text(encoding="utf-8"))


def _check(stone_w: float) -> float:
    w = float(stone_w)
    if not (math.isfinite(w) and w > 0):
        raise ValueError(f"stone width must be a positive number of mm, got {stone_w!r}")
    return w


def _row(table: list[dict], w: float) -> tuple[dict, float]:
    """The first table row that covers a stone w wide, and the width the row starts at."""
    start = 0.0
    for r in table:
        if w <= r["stone_max"] if "stone_max" in r else w < r["stone_below"]:
            return r, start
        start = r.get("stone_max", r.get("stone_below"))
    raise ValueError(f"no bench_setting table row covers a {w} mm stone")


def _sized(rule: dict, w: float, lo: str = "min", hi: str = "max") -> float:
    v = rule["value"] * (w if rule.get("unit") == "x stone" else 1.0)
    return min(rule.get(hi, math.inf), max(rule.get(lo, 0.0), v))


# --- prongs ---------------------------------------------------------------------------------------

def prong_diameter(stone_w: float, cut: str = "round", karat: int = 18, fragile: bool = False) -> float:
    """Prong Ø (prong_head.prong_diameter): the designers' table by stone width, never under 1.2 above 8 mm (PR-069);
    the corner prong of a cornered stone from 5 mm; × 1.15 round a fragile stone; scaled for soft 21k/22k."""
    w = _check(stone_w)
    rules = bench()["prong_head"]["prong_diameter"]
    d = _sized(_row(rules["table"], w)[0], w)
    corner = rules["cornered"]
    if cut in corner["shapes"] and w >= corner["stone_min"]:
        d = max(d, corner["value"])
    return round(K.scale_part("prong", d * (FRAGILE_SCALE if fragile else 1.0), karat), 4)


def prong_tip(stone_w: float, girdle_top: float, crown_height: float) -> float:
    """Prong tip above the seat plane of a prong left long for the setter (prong_head.prong_length_above_girdle).
    girdle_top: the girdle's top above the same seat plane. A small stone keeps the designers' 0.8 (0.6–1.0); it is
    raised within that range, and from 3 mm up without a cap, to reach 0.3 over the table."""
    r = bench()["prong_head"]["prong_length_above_girdle"]
    over = girdle_top + crown_height + r["over_crown"]
    seat = r["above_seat"]
    if _check(stone_w) < r["small_below"]:
        return min(seat["max"], max(seat["value"], over))
    return max(seat["value"], over)


def prong_tip_set(stone_w: float, girdle_top: float, prong_d: float) -> float:
    """Lowest prong or bead tip above the seat plane that still holds the stone: a claw modelled in its set position."""
    r = bench()["prong_head"]["prong_length_above_girdle"]
    small = _check(stone_w) < r["small_below"]
    tip = girdle_top + r["set_over_girdle"]["small" if small else "value"] + prong_d / 2
    return min(r["above_seat"]["max"], max(r["above_seat"]["min"], tip)) if small else tip


def prong_count(stone_w: float, cut: str = "round", stone_l: float | None = None, photo: int | None = None) -> int:
    """Prongs for a single stone: what the photo shows; unseen, 4 on cornered stones, 5 on a pear, else 4 below 0.5 ct
    and 6 from there (prong_head.prong_count, PR-019/PR-073). The carat is the diamond-equivalent weight."""
    if photo:
        return int(photo)
    r = bench()["prong_head"]["prong_count"]
    if cut == "pear":
        return r["pear"]
    if cut in CORNERED:
        return r["cornered"]
    weighed = "round" if cut in ("mixed", "cabochon") else cut  # no weight factor of their own
    return 6 if carat_weight(weighed, stone_l or stone_w, stone_w) >= r["six_from_ct"] else r["count"]


# --- bezels and beads -----------------------------------------------------------------------------

def bezel_walls(stone_w: float, karat: int = 18, fragile: bool = False) -> tuple[float, float]:
    """(wall at the base and girdle, wall at the lip) of a bezel or collet (bezel_tube_flush.wall_thickness)."""
    w = _check(stone_w)
    row, start = _row(bench()["bezel_tube_flush"]["wall_thickness"]["table"], w)
    base = row["base"]
    if isinstance(base, list):
        base = base[0] + (base[1] - base[0]) * (w - start) / (row["stone_max"] - start)
    f = FRAGILE_SCALE if fragile else 1.0
    lip = row["lip"] * f * K.multiplier("bezel_wall", karat)
    return round(K.scale_part("bezel_wall", base * f, karat), 4), round(lip, 4)


def bezel_lip_height(crown_height: float, girdle: float = 0.0) -> float:
    """Bezel wall above the girdle, the part burnished over the crown: ½ crown, ≥ 0.15 (BZ-001). `girdle`: the
    girdle's thickness, when the height is taken from its lower edge (the ledge the stone sits on)."""
    r = bench()["bezel_tube_flush"]["wall_above_girdle"]
    return max(r["min_for_melee"], girdle + r["value"] * crown_height)


def bezel_crown_contact() -> float:
    """Share of the crown, girdle to table, the metal of a bezel covers at least (BZ-002, BZ-003)."""
    return bench()["bezel_tube_flush"]["crown_contact"]["value"]


def bead_diameter(stone_w: float, figurative: bool = False) -> float:
    """Pavé bead Ø (pave.beads.diameter)."""
    r = bench()["pave"]["beads"]["diameter"]
    return _sized({"unit": r["unit"], **(r["figurative"] if figurative else r)}, _check(stone_w), "min_mm", "max_mm")


def culet_clearance() -> float:
    """Air kept under a culet that a seat's hole must clear (bezel_tube_flush.culet_clearance)."""
    return bench()["bezel_tube_flush"]["culet_clearance"]["value"]


# --- carats ---------------------------------------------------------------------------------------

DIAMOND_SG = 3.52
ROUND_DEPTH = 0.61  # total depth / Ø (cut_proportions.csv rb_gia_td_excl_ret)
# total depth / width of a well-cut fancy diamond: cut_proportions.csv ov_depth_doa, pr_depth_b4c, mq_depth_b4c,
# ht_depth_b4c, em_depth_mer, as_td_b4c, pc_depth_moh, cu_depth_mer, ra_depth_moh, tr_depth_kd
FANCY_DEPTH = {"oval": 0.61, "pear": 0.61, "marquise": 0.61, "heart": 0.61, "emerald": 0.625, "asscher": 0.625,
               "princess": 0.70, "cushion": 0.65, "radiant": 0.64, "trillion": 0.40}
SAME_FACTOR = {"round": "round_brilliant"}
# where two sources differ the CSV's M-confidence row is used, not the L one
SKIP_ROWS = {"wf_radiant_usc", "wf_pear_lw2.00_dnd", "wf_marquise_lw1.25_essl", "wf_cushion_usc", "wf_baguette_usc"}


@lru_cache(maxsize=None)
def _weight_factors() -> dict[str, list[tuple[float, float]]]:
    """cut → [(L:W, ct/mm³)], sorted; a cut with one factor has one row."""
    out: dict[str, list] = {}
    with open(CARATS, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["parameter"] == "weight_factor" and r["id"] not in SKIP_ROWS:
                lw = float(r["id"].split("_lw")[1]) if "_lw" in r["id"] else 1.0
                out.setdefault(r["cut"], []).append((lw, float(r["value"])))
    return {k: sorted(v) for k, v in out.items()}


def carat_weight(cut: str, length: float, width: float, sg: float = DIAMOND_SG) -> float:
    """Estimated carats of one stone: the trade's weight factors (cuts_mm_carat.csv wf_*) × the stone's own density
    over diamond's, so a CZ (5.8) reads 1.65 × the diamond of its size. A cut without a factor is an error."""
    table = _weight_factors().get(SAME_FACTOR.get(cut, cut))
    if table is None:
        raise ValueError(f"no weight factor for cut {cut!r} in {CARATS.name}; known: {sorted(_weight_factors())}")
    w, length = _check(width), _check(length)
    if cut == "round":
        plan, depth = w * w, ROUND_DEPTH * w
    elif cut == "oval":
        plan, depth = ((length + w) / 2) ** 2, FANCY_DEPTH[cut] * w
    else:
        plan, depth = length * w, FANCY_DEPTH.get(cut, 0.625) * w
    lw = length / w
    f = table[0][1]
    for (a, fa), (b, fb) in zip(table, table[1:]):
        if lw >= a:
            f = fa + (fb - fa) * min(1.0, (lw - a) / (b - a))
    return plan * depth * f * sg / DIAMOND_SG
