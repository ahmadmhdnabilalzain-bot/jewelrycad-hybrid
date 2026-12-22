"""Recommend: DesignSpec + ordered size → every hidden dimension (PLAN Phase 2, pipeline step 2).

The customer never gives dimensions. This module decides them the way an experienced designer would, from the
designers' own production files first and the researched expert knowledge second:
- `analysis/CONVENTIONS.md` (designer STL measurements; they win every conflict, founder rule #23)
- `knowledge/expert/design_vocabulary/proportions.yaml` (ratios measured on the paired designer files)
- `knowledge/expert/bench_setting/engine_defaults.yaml` (decided setting defaults)
- `knowledge/expert/gems_settings/calibrated_sizes.csv` (standard calibrated stone sizes)
- `knowledge/expert/sizing_findings/findings.csv`, `knowledge/expert/metals_casting/alloys.csv`
- the rules already coded in `engine/seat_rules.py` and `engine/seats.py` (prongs, bezels, beads, pitch), reused

Every number is a `Value(value, unit, rule, source)`: the output says which rule and which file each one came
from. `Recommendation.shank_kwargs()` is the argument set of `shank.make_shank` (engine/shank.py) and
`Recommendation.settings` lists, per stone group, the `seats.py` builder and its arguments.

    spec = understand.RecordedProvider().read(key="rg154")
    rec = recommend(spec, us_size=7, karat=18)
    rec.to_dict()     # JSON with rule + source on every value
"""
from __future__ import annotations

import csv
import math
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache

import design_spec as D
import seat_rules as SR

KB = D.ROOT / "knowledge" / "expert"
CONV = "analysis/CONVENTIONS.md"
PROP = "knowledge/expert/design_vocabulary/proportions.yaml"
BENCH = "knowledge/expert/bench_setting/engine_defaults.yaml"
CAL = "knowledge/expert/gems_settings/calibrated_sizes.csv"
FIND = "knowledge/expert/sizing_findings/findings.csv"
TAX = "knowledge/expert/design_vocabulary/taxonomy.yaml"
SEATS = "engine/seats.py"
RULES = "engine/seat_rules.py"
LEDGER = "FOUNDER_INSTRUCTIONS.md"


@dataclass
class Value:
    value: object
    unit: str
    rule: str
    source: str

    def __float__(self):
        return float(self.value)


def V(value, unit, rule, source) -> Value:
    if isinstance(value, float):
        value = round(value, 3)
    return Value(value, unit, rule, source)


# ---------------------------------------------------------------------------------------------------------
# Size and metal
# ---------------------------------------------------------------------------------------------------------

US_ID0, US_STEP = 11.63, 0.8128  # proportions.yaml ring_size.id_from_us; CONVENTIONS §2 (US 7 = 17.32)


def ring_id(us_size=None, id_mm=None, eu_size=None) -> Value:
    if id_mm is not None:
        return V(float(id_mm), "mm", "ordered inner diameter", "order")
    if eu_size is not None:
        return V(float(eu_size) / math.pi, "mm", "ISO 8653: size = inner circumference", PROP + " ring_size.iso_8653")
    us = 7.0 if us_size is None else float(us_size)
    rule = "ID = 11.63 + 0.8128 x US" + ("" if us_size is not None else " (no size given: designer model size US 7)")
    return V(US_ID0 + US_STEP * us, "mm", rule, PROP + " ring_size.id_from_us; " + CONV + " §2")


GOLD = "knowledge/expert/gold_production/engine_defaults.yaml"


def metal(spec: D.DesignSpec, karat: int | None) -> dict:
    """Karat and colour (founder #40: always gold, mostly 18k/21k/22k, rarely 14k) and the alloy density, read
    from the gold production knowledge base (`metals:` rows, each citing its alloys.csv density row)."""
    import karat as K

    k = 18 if karat is None else int(karat)
    K._karat(k)  # raises on a karat outside allowed_karats
    colour = spec.metal.colour if spec.metal.colour in ("yellow", "rose", "white") else (
        "white" if spec.metal.colour in ("platinum", "silver", "black_rhodium") else "yellow")
    out = {"karat": V(k, "k", "always gold; 18k unless the customer orders 21k/22k/14k" if karat is None
                      else "ordered karat", LEDGER + " #40"),
           "colour": V(colour, "", "colour read from the photo (silver/platinum photos are offered in white gold)",
                       LEDGER + " #40; design_spec metal.colour")}
    metals = K.defaults()["metals"]
    rows = [(n, m) for n, m in metals.items() if m.get("karat") == k and str(m.get("colour", "")).startswith(colour)]
    note = ""
    if not rows:  # 21k/22k are yellow only in the table: other colours fall back to that karat's yellow
        rows = [(n, m) for n, m in metals.items() if m.get("karat") == k]
        note = f" ({colour} {k}k has no row: {rows[0][0]} used)" if rows else ""
    if rows:
        name, m = rows[0]  # white: Pd white first (safe for heads, bench_setting nickel_white_gold_heads)
        out["alloy"] = V(name, "", "alloy row for this karat and colour" + note, GOLD + " metals")
        out["density"] = V(float(m["density_g_cm3"]), "g/cm3", "alloy density for weight estimates",
                           f"{GOLD} metals.{name} ({m.get('density_row')})")
    return out


def karat_scaled(part: str, v: Value, karat: int) -> Value:
    """21k/22k: structural parts become max(designer value, karat minimum, value x multiplier) (engine/karat.py,
    gold_production engine_defaults); 18k/14k and not-scaled parts keep the designer value."""
    import karat as K

    new = K.scale_part(part, float(v.value), karat)
    if abs(new - float(v.value)) < 1e-9:
        return v
    return V(new, v.unit, f"{v.rule}; scaled for soft {karat}k ({part})",
             f"{v.source}; engine/karat.py scale_part; {GOLD} karat_multipliers")


# ---------------------------------------------------------------------------------------------------------
# Stone sizes: snap to standard calibrated sizes
# ---------------------------------------------------------------------------------------------------------

CAL_SHAPE = {"square": "princess", "octagon/emerald": "emerald"}  # the CSV's name → the DesignSpec's
CAL_AS = {"asscher": "princess", "radiant": "emerald"}  # cuts sold in another cut's outline sizes: square, oblong


@lru_cache(maxsize=None)
def calibrated_table() -> dict[str, list[tuple]]:
    """shape → [(length, width, row id)] from calibrated_sizes.csv (coloured calibrated sizes; round rows
    give the diameter; a tapered baguette by its wide end). Melee rounds come from seats.MELEE_MM
    (sieve-calibrated)."""
    out: dict[str, list[tuple]] = {}
    with open(KB / "gems_settings" / "calibrated_sizes.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["category"] != "coloured_calibrated":
                continue
            cond = dict(p.strip().split("=", 1) for p in r["condition"].split(";") if "=" in p)
            shape = CAL_SHAPE.get(cond.get("shape", ""), cond.get("shape", ""))
            if r["parameter"] == "calibrated_diameter":
                v = float(r["value"])
                out.setdefault("round", []).append((v, v, r["id"]))
            elif r["parameter"] == "calibrated_size_length":
                w = re.match(r"[0-9.]+", cond.get("W", cond.get("W_wide", "")))
                if w:
                    out.setdefault(shape, []).append((float(r["value"]), float(w.group()), r["id"]))
    for shape, like in CAL_AS.items():
        out[shape] = out[like]
    return out


MELEE_MAX = 3.0
SNAP_REACH = (0.9, 1.1)  # a width under 0.9 x the smallest or over 1.1 x the largest listed size is a custom cut


def calibrated_reach(shape: str, width_mm: float) -> bool:
    """True when the calibrated sizes of this shape reach a stone this wide."""
    widths = [w for _, w, _ in calibrated_table()[shape]]
    return SNAP_REACH[0] * min(widths) <= width_mm <= SNAP_REACH[1] * max(widths)


def snap_stone(shape: str, width_mm: float, colourless: bool = True) -> dict:
    """Nearest standard size for a stone whose WIDTH (across, as read on the photo) is width_mm.
    Rounds ≤ 3.0 snap to the calibrated melee steps (seats.MELEE_MM); larger stones and fancy shapes snap to
    the calibrated L×W table by width. A width the table does not reach is never pulled to its end size (a 1.5 mm
    princess became 4 mm, DOCS-02): it keeps the read width at the shape's usual length : width, `calibrated` False."""
    import seats

    shape = "round" if shape in ("mixed", "cabochon") else shape
    if shape not in calibrated_table():
        raise ValueError(f"no calibrated sizes for a {shape!r} stone in {CAL}; known: {sorted(calibrated_table())}")
    if shape == "round" and width_mm <= MELEE_MAX + 0.1:
        d = seats.snap_stone(width_mm)
        return {"length": d, "width": d, "calibrated": True, "rule": "snap to the calibrated melee steps 0.8-3.0",
                "source": SEATS + " MELEE_MM; " + CAL + " melee_sieve/melee_calibrated rows"}
    if shape == "round" and colourless:
        ct = min(seats.CENTRE_CT, key=lambda c: abs(seats.carat_to_mm(c) - width_mm))
        d = round(seats.carat_to_mm(ct), 2)
        if width_mm <= SNAP_REACH[1] * d:
            return {"length": d, "width": d, "carat": ct, "calibrated": True,
                    "rule": f"diamond centre: nearest standard weight {ct} ct (ct = D^2 x 0.61 D x 0.0061)",
                    "source": SEATS + " CENTRE_CT / CENTRE_SOURCE; "
                    "knowledge/expert/gems_settings/cuts_mm_carat.csv wf_round_0.0061"}
    table = calibrated_table()[shape]
    if not calibrated_reach(shape, width_mm):
        ratios = sorted(le / w for le, w, _ in table)
        W = round(width_mm, 1)
        return {"length": round(W * ratios[len(ratios) // 2], 1), "width": W, "calibrated": False,
                "rule": f"custom cut: outside the calibrated {shape} sizes, read width kept, usual length : width",
                "source": f"{CAL} {table[0][2]}-{table[-1][2]}"}
    L, W, rid = min(table, key=lambda t: (abs(t[1] - width_mm), t[0]))
    return {"length": L, "width": W, "calibrated": True, "rule": f"nearest calibrated {shape} size by width",
            "source": f"{CAL} {rid}"}


# a seat measured on the AI mesh replaces the photo size only within this factor of it; outside, the measurement
# is more likely a wrong seat (a merged pair, a bead ring) than a 2x photo misread, so the photo size stays
SEAT_VS_PHOTO = (0.5, 2.0)


def stone_size(g: D.StoneGroup, id_mm: float, figurative: bool, seat_mm: float | None = None,
               warnings: list | None = None) -> dict:
    """Stone width for one group. The photo ratio reads small stones 0.2-0.5 mm off (UNDERSTANDING_CALIBRATION.md
    §3: 17 % median error end to end), so a seat width measured on the AI mesh wins when one is given (§9 step 2);
    the photo ratio is the fallback."""
    if g.size_ref == "finger_id" and g.size_rel:
        raw, how = g.size_rel * id_mm, f"size_rel {g.size_rel} x ID {id_mm:.2f}"
    elif g.size_mm_est:
        raw, how = g.size_mm_est, f"photo estimate {g.size_mm_est} mm"
    else:
        raw, how = None, "no size read: default by role"
    if seat_mm:
        lo, hi = SEAT_VS_PHOTO
        if raw is None or lo * raw <= seat_mm <= hi * raw:
            how = f"seat measured on the AI mesh {seat_mm:.2f} mm" + (f" (photo: {how})" if raw else "")
            raw = seat_mm
        elif warnings is not None:
            warnings.append(f"{g.role} {g.shape}: measured seat {seat_mm:.2f} mm is outside {lo}-{hi} x the photo "
                            f"size {raw:.2f} mm; kept the photo size")
    if raw is None:
        raw = 1.3 if g.role in ("melee", "accent", "halo") else 5.0
    s = snap_stone(g.shape, raw, g.colour in ("colourless", "white"))
    if not s["calibrated"] and warnings is not None:
        warnings.append(f"{g.role} {g.shape}: {s['length']} x {s['width']} mm is not a calibrated size; order the "
                        "stones cut to size")
    return {"raw_mm": round(raw, 3), "how": how, **s}


# ---------------------------------------------------------------------------------------------------------
# Rings: shank family and section
# ---------------------------------------------------------------------------------------------------------

# bottom W / ID by archetype, measured on the designer files (proportions.yaml band_width_by_archetype)
BAND_W_OVER_ID = {"wire": 0.054, "fashion_thin": 0.081, "signet_womens": 0.092, "row_band": 0.137,
                  "solitaire_flat_band": 0.171, "figurative": 0.20, "split_pear_cocktail": 0.22,
                  "mens_signet": 0.257, "wide_ornament_band": 0.475}
# shank families of engine/shank.py (CONVENTIONS §2): bottom W range, T range, default T
FAMILY = {"thin": ((1.28, 1.62), (1.0, 1.0), 1.00), "classic": ((2.0, 3.4), (1.7, 2.1), 1.76),
          "wide": ((4.0, 6.1), (1.4, 1.75), 1.58), "openwork": ((3.3, 4.0), (1.25, 1.6), 1.40),
          "pave": ((1.6, 3.4), (1.0, 1.2), 1.20)}


def archetype(spec: D.DesignSpec, centre_mm: float | None) -> str:
    t = spec.piece.type
    sh = spec.shank
    if t.startswith("ring.signet"):
        return "mens_signet" if t == "ring.signet.mens" or (sh and sh.width_class == "very_wide") \
            else "signet_womens"
    if t.startswith("ring.band.wide") or (sh and sh.width_class == "very_wide" and not spec.stones):
        return "wide_ornament_band"
    if t.startswith("ring.figurative") or (spec.head and spec.head.style == "head.figurative"):
        return "figurative"
    if t.startswith("ring.cocktail") and centre_mm and centre_mm >= 8:
        return "split_pear_cocktail"
    if t.startswith(("ring.eternity", "ring.five_stone", "ring.three_stone")) or \
            (spec.head and spec.head.style in ("head.bar", "head.shared_prong")):
        return "row_band"
    if t.startswith("ring.solitaire") or (centre_mm and centre_mm >= 4.0):
        return "solitaire_flat_band"
    if t.startswith("ring.cocktail"):
        return "solitaire_flat_band"  # a dome/statement head needs a classic shank, not a fashion wire
    if sh and sh.width_class == "thin" and t == "ring.fashion.wire":
        return "wire"
    return "fashion_thin"


def shank_params(spec: D.DesignSpec, id_mm: float, centre_mm: float | None) -> dict:
    sh = spec.shank or D.Shank()
    arch = archetype(spec, centre_mm)
    openwork_shank = sh.style == "shank.wire_bundle" or "openwork.lattice" in spec.techniques and \
        sh.width_class in ("wide", "very_wide")
    pave_shank = sh.style in ("shank.pave", "shank.channel") and \
        any(g.setting in ("pave", "channel") and g.role in ("accent", "melee") for g in spec.stones)
    fam = ("openwork" if openwork_shank else
           "thin" if arch in ("wire", "fashion_thin") else
           "wide" if arch in ("mens_signet", "wide_ornament_band") else
           "pave" if pave_shank and arch == "solitaire_flat_band" else "classic")
    (wlo, whi), (tlo, thi), t_def = FAMILY[fam]
    src_fam = f"{CONV} §2 ({fam} family; engine/shank.py FAMILIES)"
    out = {"family": V(fam, "", f"archetype '{arch}' → shank family '{fam}'", src_fam),
           "archetype": V(arch, "", "from piece type, head and stone size", PROP + " band_width_by_archetype")}

    # bottom width
    if fam == "thin":
        w = 1.43 if sh.width_class == "thin" else 1.60
        out["width_bottom"] = V(w, "mm", "thin fashion shank: designer stock half-shank 1.43 (thin) / 1.60 (medium),"
                                " range 1.28-1.62", CONV + " §2 'Thin fashion shank'")
    elif fam == "openwork":
        out["width_bottom"] = V(3.6, "mm", "openwork shank → solid sizing segment 3.3-4.0 wide at the bottom",
                                CONV + " §2 'Openwork/lattice shank'")
    elif fam == "pave" and sh.width_class == "thin":
        out["width_bottom"] = V(2.0, "mm", "thin pave shank: the narrowest band that carries the melee row (>= 2.0)",
                                f"{TAX} shank.pave; B_rosegold_rings C12")
    else:
        w = BAND_W_OVER_ID[arch] * id_mm
        rule = f"bottom W = {BAND_W_OVER_ID[arch]} x ID ({arch})"
        if any(g.setting in ("pave", "channel") and g.role in ("accent", "melee") for g in spec.stones) and \
                sh.style in ("shank.pave", "shank.channel") and w < 2.0:
            w, rule = 2.0, rule + "; pave/channel shank needs >= 2.0"
        out["width_bottom"] = V(w, "mm", rule, PROP + " band_width_by_archetype" +
                                (f"; {TAX} shank.pave" if "2.0" in rule else ""))
        if not wlo - 1e-9 <= w <= whi + 1e-9:
            out["width_bottom_note"] = V(f"{w:.2f} outside the {fam} family range {wlo}-{whi}", "",
                                         "measured archetype ratio wins over the family range (designer files)",
                                         CONV + " §2; " + PROP)
    # bottom thickness
    if fam == "thin":
        t = V(1.00, "mm", "thin fashion shank 1.00 thick (also the designer floor)", CONV + " §2, §4 shank >= 1.0")
    elif fam == "wide":
        t = V(1.58 if arch != "mens_signet" else 1.75, "mm", "wide band/signet 1.4-1.75 thick", CONV + " §2")
    elif fam == "openwork":
        t = V(1.40, "mm", "sizing segment 1.25-1.6 thick", CONV + " §2")
    elif fam == "pave":
        t = V(1.20, "mm", "pave shank: designers set melee in a band 0.95-1.2 thick (not the plain solitaire "
              "1.7-2.1)", "analysis/B_rosegold_rings C12 (154/158/168); " + CONV + " §4 shank >= 1.0")
    else:
        t = V(t_def if arch != "split_pear_cocktail" else 1.90, "mm",
              "classic/solitaire shank bottom 1.7-2.1 thick (ADCAD 1.76; cocktail 1.9 mid-range)",
              CONV + " §2 'Classic/solitaire shank'")
    out["thickness_bottom"] = t

    # top (under the head)
    if fam == "thin":
        out["width_top"] = V(0.90, "mm", "narrowing to 0.9 under the head", CONV + " §2")
        out["thickness_top"] = V(1.00, "mm", "constant 1.00 on the stock half-shank", CONV + " §2")
    elif sh.taper == "reverse_tapered" or arch in ("solitaire_flat_band", "split_pear_cocktail", "mens_signet",
                                                     "signet_womens", "figurative"):
        wb = float(out["width_bottom"])
        head_w = (centre_mm + 2 * 0.5) if centre_mm else None
        if arch in ("mens_signet", "signet_womens"):
            wt = V(round(wb * 2.2, 2), "mm", "signet shank widens 1.45-6x toward the table (2.2x mid)",
                   TAX + " shank.tapered (designer files 1.45-6x)")
        elif head_w:
            wt = V(round(max(wb, min(head_w, wb * 1.8)), 2), "mm",
                   "reverse taper to the head: head W = stone + 2 x 0.5, capped at 1.8 x bottom W",
                   BENCH + " prong_head.metal_around_major_stone_per_side; " + TAX + " shank.tapered")
        else:
            wt = V(round(wb * 1.5, 2), "mm", "reverse taper 1.5x toward the head", TAX + " shank.tapered (1.45-6x)")
        out["width_top"] = wt
        out["thickness_top"] = V(round(float(t) * 1.3, 2), "mm", "thickens ~1.3x under the head (shank.py classic "
                                 "default 1.76 → 2.30)", "engine/shank.py FAMILIES classic")
    else:
        out["width_top"] = V(float(out["width_bottom"]), "mm", "uniform band", CONV + " §2")
        out["thickness_top"] = V(float(t), "mm", "uniform band", CONV + " §2")
    if fam == "openwork":
        out["sizing_segment_arc"] = V(8.0, "mm", "solid sizing segment 7-9 mm of arc", CONV + " §2")
    out["inside_profile"] = V("flat", "", "flat bore on every measured designer ring (court only if the photo "
                              "clearly shows it)", CONV + " §2; " + TAX + " profiles.measured_note")
    out["edge_round"] = V({"thin": 0.10, "classic": 0.15, "wide": 0.25, "openwork": 0.15, "pave": 0.10}[fam], "mm",
                          "edge rounds 0.1 (fashion) - 0.25 (wide)", CONV + " §2; engine/shank.py FAMILIES")
    if sh.open:
        out["open_ends"] = V(True, "", "bypass/open shank: ends are part of the head design (AI mesh), the shank "
                             "regenerates only below the shoulders", CONV + " §2 resize rule")
    if arch in ("mens_signet", "signet_womens"):
        out["hollow_back_depth"] = V(1.6, "mm", "signets hollowed from the back, depth ≈ 1.6", CONV + " §2")
        out["table_plate"] = V(1.4, "mm", "signet top plate 1.4", CONV + " §2")
    return out


HEAD_H_OVER_ID = {"wire": 0.07, "bar": 0.11, "fashion": 0.21, "signet_table": 0.16, "row": 0.22,
                  "tulip_or_pear_basket": 0.435, "figurative": 0.33, "big_stone_claws": 0.72}


def head_params(spec: D.DesignSpec, id_mm: float, centre: dict | None) -> dict:
    hs = spec.head.style if spec.head else None
    t = spec.piece.type
    key = ("signet_table" if hs == "head.signet_table" else "bar" if hs == "head.bar" else
           "row" if hs == "head.shared_prong" or t.startswith(("ring.eternity", "ring.five_stone")) else
           "figurative" if hs == "head.figurative" else
           "big_stone_claws" if centre and centre["width"] >= 8 and spec.head and spec.head.height_class == "high" else
           "tulip_or_pear_basket" if centre and centre["width"] >= 5 else
           "wire" if t == "ring.fashion.wire" else "fashion")
    out = {"height_above_finger": V(HEAD_H_OVER_ID[key] * id_mm, "mm", f"head top above the finger = "
                                    f"{HEAD_H_OVER_ID[key]} x ID ({key})",
                                    PROP + " head_height_above_finger_over_id")}
    if centre:
        out["width"] = V(centre["width"] + 2 * 0.5, "mm", "head W = stone W + 2 x 0.5 (0.45-0.6)",
                         BENCH + " prong_head.metal_around_major_stone_per_side; " + PROP + " head_vs_band")
        out["culet_to_finger"] = V(0.8, "mm", "culet clears the finger by >= 0.8 (min 0.5)",
                                   BENCH + " prong_head.culet_to_finger")
        if spec.head and spec.head.gallery in ("gallery.rail", "gallery.open", "gallery.filigree_scroll") and \
                centre["width"] >= 4:
            out["gallery_wire"] = V(1.1, "mm", "gallery wire ≈ 1.1 thick, 0.55 above the finger", CONV + " §2")
    return out


# ---------------------------------------------------------------------------------------------------------
# Settings per stone group
# ---------------------------------------------------------------------------------------------------------

def prong_d(stone_w: float, shape: str = "round") -> Value:
    """Prong Ø for a stone of WIDTH stone_w (fancy shapes are measured across, not along)."""
    return V(SR.prong_diameter(stone_w, shape), "mm", "prong Ø by stone width: <=1.6 → 0.37 x stone (floor 0.53); "
             "<=3 → 0.60; <5 → 0.70; to 8 → 0.17 x stone in 0.85-1.08 (cornered 1.07); above 8 → 0.13 x stone, "
             "never below 1.2", f"{RULES} prong_diameter; {BENCH} prong_head.prong_diameter; {CONV} §3")


def default_prongs(g: D.StoneGroup, size: dict) -> Value:
    n = SR.prong_count(size["width"], g.shape, size["length"], photo=g.prongs)
    rule = ("prong count read from the photo" if g.prongs else
            "unseen: cornered stones 4, pears 5 (V at the point), else 4 below 0.5 ct and 6 from 0.5 ct")
    return V(n, "", rule, f"{RULES} prong_count; {BENCH} prong_head.prong_count")


def setting_params(spec: D.DesignSpec, g: D.StoneGroup, size: dict, figurative: bool) -> dict:
    import seats

    d = size["width"]
    R = seats.RULES
    out: dict = {}
    if g.setting == "prong":
        cluster = g.arrangement in ("cluster_hex", "cluster")
        out["builder"] = V("cluster_head" if cluster else "prong_head", "", "cluster → shared prongs at triangle "
                           "centroids; single → cup + prongs" if cluster else "cup + seat + prongs on the surface",
                           SEATS)
        out["prong_d"] = prong_d(d, g.shape)
        if not cluster:
            out["n_prongs"] = default_prongs(g, size)
        girdle_top, crown = seats.seat_levels(g.shape, d)
        out["prong_height"] = V(SR.prong_tip(d, girdle_top, crown), "mm", "prong tip above the seat: 0.8-1.0 on small "
                                "stones, crown + 0.3 over the girdle from 3 mm up (left long, setter trims)",
                                f"{RULES} prong_tip; {CONV} §3; {BENCH} prong_length_above_girdle")
        out["cup_height"] = V(R["cup_height"], "mm", "seat cup 1.0-1.36 tall", SEATS + " RULES (B notes C9)")
        out["hole_ratio"] = V(R["hole_ratio"], "x stone", "through-hole 0.3-0.5 x stone", CONV + " §3")
        if cluster:
            out["pitch"] = V(d + 0.06, "mm", "cluster pitch = stone + 0.05-0.07", TAX + " head.cluster")
        if g.shape in ("pear", "marquise", "heart"):
            out["v_prong"] = V(True, "", "V-prong guards the point(s); tip void", BENCH + " prong_head.v_prong")
    elif g.setting == "bezel":
        base, lip = SR.bezel_walls(d)
        if d <= 5.0:
            out["builder"] = V("collet_setting", "", "tube/collet for small stones", SEATS)
            out["collet_od"] = V(d + 0.8, "mm", "tube OD = stone + 0.8-1.0", CONV + " §3 tube/collet")
            out["height"] = V(R["collet_height"], "mm", "collet height ≈ 1.8, open bottom", CONV + " §3")
        else:
            out["builder"] = V("bezel (rim)", "", "full bezel rim for a centre stone", BENCH + " bezel_tube_flush")
        out["wall_base"] = V(base, "mm", "wall 0.45 to 5 mm stones, 0.45 → 0.8 from 5 to 8 mm, 0.8 above",
                             f"{RULES} bezel_walls; {BENCH} bezel_tube_flush.wall_thickness")
        out["wall_lip"] = V(lip, "mm", "lip wall 0.25 (<= 5 mm), 0.3 (5-8 mm), 0.4 (> 8 mm)",
                            f"{RULES} bezel_walls; {BENCH} bezel_tube_flush.wall_thickness")
        out["wall_above_girdle"] = V(0.5, "x crown height", "bezel wall rises 0.5 x crown height above the girdle",
                                     BENCH + " bezel_tube_flush.wall_above_girdle (BZ-001)")
    elif g.setting == "pave":
        out["builder"] = V("pave_field", "", "plate + seat + through-hole per stone + shared bead pins", SEATS)
        out["pitch"] = V(seats.pave_pitch(d), "mm", "pitch = stone + 0.05", CONV + " §3 pavé beads")
        if figurative:
            out["skin"] = V(0.75, "mm", "pavé on figurative/curved surfaces: thin skin 0.6-0.9", CONV + " §3")
            out["bead_d"] = V(SR.bead_diameter(d, figurative=True), "mm", "figurative beads Ø0.35-0.45",
                              f"{RULES} bead_diameter; {CONV} §3")
        else:
            out["plate"] = V(R["pave_plate"], "mm", "pavé plate 0.40 under the melee", CONV + " §3")
            out["bead_d"] = V(SR.bead_diameter(d), "mm", "bead Ø = 0.5 x stone clamped 0.43-0.65",
                              f"{RULES} bead_diameter; {CONV} §3")
        out["bead_height"] = V(R["bead_height"], "mm", "beads 0.65-0.86 tall", CONV + " §3")
        out["hole_ratio"] = V(R["hole_ratio"], "x stone", "through-hole 0.3-0.5 x stone", CONV + " §3")
        out["layout"] = V("rail" if g.arrangement in ("row", "graduated_row", "outline", "line") else "hex", "",
                          "one row → rail (4 beads per stone); field → hex (3 per stone)", SEATS + " pave_field")
    elif g.setting in ("channel", "bar"):
        out["builder"] = V("channel / bead-set bar", "", "bead-set bar (designer five-stone)",
                           BENCH + " channel.bead_set_bar")
        out["channel_width"] = V(d + 0.1, "mm", "channel = stone + 0.1", BENCH + " channel.bead_set_bar")
        out["rail"] = V(0.55, "mm", "rail 0.55", BENCH + " channel.bead_set_bar")
        out["stone_gap"] = V(0.4, "mm", "gap 0.4 between stones", BENCH + " channel.bead_set_bar")
    elif g.setting == "flush":
        out["builder"] = V("seat_only", "", "flush seat, no retainers", SEATS)
        out["hole_ratio"] = V(0.75, "x stone", "flush through-hole 0.75 x stone", BENCH + " bezel_tube_flush.flush")
    else:
        out["builder"] = V("manual", "", f"{g.setting} setting: no builder yet; flagged for review", SEATS)
    return out


# ---------------------------------------------------------------------------------------------------------
# Non-ring construction
# ---------------------------------------------------------------------------------------------------------

def findings_params(spec: D.DesignSpec) -> dict:
    out = {}
    types = {f.type for f in spec.findings}
    if "jump_ring" in types or spec.piece.category in ("pendant", "necklace", "earring"):
        out["jump_ring_wire"] = V(0.8, "mm", "bail/jump-ring wire 0.6-1.0", CONV + " §5 Bail/jump ring")
        out["jump_ring_id"] = V(1.6, "mm", "jump ring ID 1.0-2.1 (OD = ID + 2 x wire)",
                                CONV + " §5; " + FIND + " FCW-019")
    if "bail.v_rabbit_ear" in types:
        out["bail_id"] = V("3.6 x 2.0", "mm", "rabbit-ear bail ID (long x short), stock size",
                           FIND + " FCW-030")
    if types & {"bail.fixed", "bail.hidden"}:
        out["bail_opening"] = V(4.0, "mm", "opening passes a standard lobster: 3.75-4.25", FIND + " FCW-043")
    if types & {"chain.cable", "chain.rolo", "chain.curb", "clasp.lobster", "clasp.spring_ring",
                "finding.french_hook", "finding.lever_back"}:
        out["bought_findings"] = V(sorted(t for t in types if t.startswith(("chain.", "clasp.lobster",
                                                                             "clasp.spring", "finding."))),
                                   "", "chains, chain clasps and ear wires are bought, not modelled", CONV + " §1")
    if spec.techniques and any(t in spec.techniques for t in ("filigree", "openwork.lattice")):
        out["infill_wire"] = V(0.25, "mm", "filigree/lattice infill 0.22-0.30, engine floor 0.25",
                               CONV + " §4 gauge hierarchy")
        out["outline_wire"] = V(0.62, "mm", "outline 0.6-0.65", CONV + " §4")
        out["frame_wire"] = V(1.4, "mm", "frame/rim 1.2-1.7", CONV + " §4")
    if any(t.startswith("relief") or t.startswith("engraving") for t in spec.techniques):
        out["relief_max_depth"] = V(0.5, "mm", "engraving/relief no deeper than wide nor 0.5",
                                    BENCH + " casting_design.checks (CD-039, CD-040)")
    return out


def bracelet_params(spec: D.DesignSpec, wrist_mm: float | None, length_mm: float | None) -> dict:
    out = {}
    if length_mm is None:
        w = 160.0 if wrist_mm is None else wrist_mm
        length_mm = w + 19.0
        out["length"] = V(length_mm, "mm", f"length = wrist ({w:.0f}) + 1.9 cm (comfort, 1.3-2.5 cm)",
                          PROP + " non_ring.bracelet_length")
    else:
        out["length"] = V(length_mm, "mm", "ordered length", "order")
    t = spec.piece.type
    if t.startswith(("bracelet.tennis", "bracelet.line")):
        st = spec.main_stone()
        d = (st.size_mm_est or 4.0) if st else 4.0
        pitch = d + 0.8 if t == "bracelet.tennis" else d + 2.0
        out["link_pitch"] = V(pitch, "mm", "link pitch = stone + metal (designer 5.3-6.0 at ~4.5-5 mm stones)",
                              CONV + " §5 line bracelet")
        out["link_count"] = V(int(length_mm // pitch), "", "repeat identical links to the length, never scale",
                              CONV + " §5")
        out["hinge_clearance"] = V(0.3, "mm", "hinge tab through an eye: add >= 0.3 clearance", CONV + " §5")
    elif t.startswith("bracelet.station"):
        out["cast_part_length"] = V(60.0, "mm", "station centre is fixed (≈60); wrist size changes only the chain",
                                    CONV + " §5 station bracelet")
    elif t.startswith("bracelet.bangle"):
        out["inner"] = V("60 x 50", "mm", "medium oval bangle inner 60 x 50", CONV + " §5 bangle")
    return out


# ---------------------------------------------------------------------------------------------------------
# Top level
# ---------------------------------------------------------------------------------------------------------

@dataclass
class Recommendation:
    piece: str
    size: dict = field(default_factory=dict)
    metal: dict = field(default_factory=dict)
    shank: dict = field(default_factory=dict)
    head: dict = field(default_factory=dict)
    stones: list = field(default_factory=list)  # per group: {group, count, size, setting}
    construction: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def shank_kwargs(self) -> dict:
        """Arguments for engine/shank.py make_shank(id_mm, profile_family, width_bottom, thickness_bottom,
        width_top, thickness_top, edge_round)."""
        if not self.shank:
            return {}
        s = self.shank
        return {"id_mm": float(self.size["id_mm"]), "profile_family": s["family"].value,
                "width_bottom": float(s["width_bottom"]), "thickness_bottom": float(s["thickness_bottom"]),
                "width_top": float(s["width_top"]), "thickness_top": float(s["thickness_top"]),
                "edge_round": float(s["edge_round"])}

    def settings(self) -> list[dict]:
        """Per stone group: the seats.py builder name and its plain-number arguments."""
        out = []
        for g in self.stones:
            args = {k: v.value for k, v in g["setting"].items() if k != "builder"}
            out.append({"builder": g["setting"]["builder"].value, "stone_d": g["size"]["width"],
                        "stone_l": g["size"]["length"], "count": g["count"].value, **args})
        return out

    def every_value(self):
        """Yield (path, Value) for every recommended value (the test that nothing lacks a rule/source)."""
        def walk(node, path):
            if isinstance(node, Value):
                yield path, node
            elif isinstance(node, dict):
                for k, v in node.items():
                    yield from walk(v, f"{path}.{k}")
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    yield from walk(v, f"{path}[{i}]")
        for k in ("size", "metal", "shank", "head", "stones", "construction"):
            yield from walk(getattr(self, k), k)


POLICY_SETTING = {"prong": "prong", "bezel": "bezel", "pave": "pave", "channel": "channel", "flush": "flush",
                  "tension": "tension", "bar": "channel", "invisible": "channel"}


def apply_stone_type(rec: Recommendation, spec: D.DesignSpec, stone_type: str, karat: int) -> None:
    """The customer's stone type (founder #43) changes the holders and how the piece is cast: setting swaps for
    fragile stones, prong/bezel thickening, cast-in-place vs setter-set seats (engine/stone_policy.py)."""
    import stone_policy as S
    for g, e in zip(spec.stones, rec.stones):
        setting = POLICY_SETTING.get(g.setting, g.setting)
        if setting == "prong" and g.arrangement in ("cluster_hex", "cluster"):
            setting = "cluster"
        if setting == "bezel" and e["size"]["width"] <= 5.0:
            setting = "collet"
        cut = g.shape if g.shape != "mixed" else "round"
        r = S.construction_rules(stone_type, cut, float(e["size"]["width"]), karat, setting,
                                 stone_colour=g.colour)
        src = "knowledge/expert/stone_types/rules.csv " + " " + ", ".join(r["src"][:6]) + "; engine/stone_policy.py construction_rules"
        h, st = r["holder_params"], e["setting"]
        st["stone_type"] = V(stone_type, "", "customer's stone type", LEDGER + " #43")
        st["cast_in_place"] = V(r["cast_in_place"], "", "; ".join(r["notes"][-2:]) or "stone policy", src)
        st["seat_mode"] = V(r["seat_params"]["mode"], "", f"seat fit {r['seat_params']['fit_mm']} mm, cone "
                            f"{r['seat_params']['cone_half_angle_deg']} deg", src)
        if r["setting"] != setting:
            st["setting_changed_to"] = V(r["setting"], "", f"{setting} is not safe for {stone_type}", src)
            rec.warnings.append(f"{g.role} {g.shape}: {setting} → {r['setting']} for {stone_type} ({src})")
        if "prong_d" in st and h["prong_d"] > float(st["prong_d"]) + 1e-9:
            st["prong_d"] = V(h["prong_d"], "mm", f"stone type {stone_type}: prong x{h['prong_scale_stone']} "
                              f"(stone) x{h['prong_scale_karat']} (karat)", src)
        if "n_prongs" in st and h["prong_min"] > int(st["n_prongs"].value) and setting == "prong":
            st["n_prongs"] = V(h["prong_min"], "", f"{stone_type} at {karat}k needs >= {h['prong_min']} prongs", src)
        if "wall_base" in st and h["bezel_wall_base"] > float(st["wall_base"]) + 1e-9:
            st["wall_base"] = V(h["bezel_wall_base"], "mm", f"stone type {stone_type}: bezel wall scaled", src)


def recommend(spec: D.DesignSpec, us_size=None, id_mm=None, eu_size=None, karat: int | None = None,
              wrist_mm: float | None = None, length_mm: float | None = None,
              stone_type: str | None = None, seat_mm: dict[int, float] | None = None) -> Recommendation:
    """Fill every hidden dimension of `spec` for the ordered size and metal, and (when the customer has chosen
    one, founder #43) the holders and seats the stone type needs. `seat_mm` maps a stone-group index to the
    seat width measured on the AI mesh; it replaces the photo size of that group (see `stone_size`)."""
    rec = Recommendation(piece=spec.piece.type)
    cat = spec.piece.category
    figurative = spec.piece.type.startswith("ring.figurative") or (spec.head is not None and
                                                                   spec.head.style == "head.figurative")
    rid = ring_id(us_size, id_mm, eu_size) if cat == "ring" else None
    id_val = float(rid) if rid else 17.32  # non-rings: size_rel is not used (size_ref piece/link width)
    if rid:
        rec.size["id_mm"] = rid
    rec.metal = metal(spec, karat)

    main = spec.main_stone()
    sizes = {}
    for i, g in enumerate(spec.stones):
        sz = stone_size(g, id_val, figurative, (seat_mm or {}).get(i), rec.warnings)
        sizes[i] = sz
        entry = {"group": V(f"{g.role} {g.shape} {g.arrangement}", "", "as read", "DesignSpec"),
                 "count": V(g.count, "", "count read from the photo", "DesignSpec"),
                 "size": sz,
                 "setting": setting_params(spec, g, sz, figurative)}
        rec.stones.append(entry)

    # halo coherence: halo OD = centre + 2 x halo stone + 0.2; halo melee 15-20 % of the centre
    centre_i = next((i for i, g in enumerate(spec.stones) if g.role == "centre"), None)
    halo_i = next((i for i, g in enumerate(spec.stones) if g.role == "halo"), None)
    if centre_i is not None and halo_i is not None:
        c, h = sizes[centre_i]["width"], sizes[halo_i]["width"]
        rec.construction["halo_od"] = V(c + 2 * h + 0.2, "mm", "halo OD = centre + 2 x halo stone + 0.2",
                                        PROP + " head_vs_band; " + TAX + " head.halo")
        if c >= 5 and not 0.15 * c - 0.2 <= h <= 0.2 * c + 0.2:
            rec.warnings.append(f"halo melee {h} is outside 15-20 % of the {c} centre ({PROP} head_vs_band)")

    centre = sizes.get(spec.stones.index(main)) if main is not None and main.role in ("centre",) else None
    if cat == "ring":
        rec.shank = shank_params(spec, id_val, centre["width"] if centre else None)
        rec.head = head_params(spec, id_val, centre)
        if centre:
            cov = centre["width"] / id_val
            rec.construction["coverage"] = V(cov, "x ID", "stone width / ID: modest 0.25-0.30, typical 0.33-0.40, "
                                             "statement 0.45", PROP + " stone_vs_finger")
        if spec.piece.type.startswith("ring.eternity.full") and main:
            d = sizes[0]["width"]
            n = math.floor(math.pi * (id_val + float(rec.shank["thickness_bottom"])) / (d + 0.2))
            rec.construction["eternity_count"] = V(n, "", "N = floor(pi x (ID + band depth) / (stone + 0.2))",
                                                   PROP + " eternity.count_formula")
    elif cat == "bracelet":
        rec.construction.update(bracelet_params(spec, wrist_mm, length_mm))
    rec.construction.update(findings_params(spec))
    rec.construction["floors"] = V({"shank": 1.0, "pave_plate": 0.40, "filigree": 0.25, "hollow_wall": 0.45},
                                   "mm", "engine floors = designer minimums; never thicken beyond them",
                                   CONV + " §4; knowledge/expert/design_vocabulary/techniques.yaml engine_floors")
    k = int(rec.metal["karat"].value)
    if k in (21, 22):
        import karat as K

        if rec.shank:
            # the classic part's floor is a 1.7 mm shank's: only that family starts there. The others are thinner on
            # purpose (pave 1.2, openwork 1.4, wide 1.58) and scale from their own value over the 1.0 shank floor
            part = "shank_classic" if rec.shank["family"].value == "classic" else "shank_fashion"
            for key in ("thickness_bottom", "thickness_top"):
                rec.shank[key] = karat_scaled(part, rec.shank[key], k)
        for g, entry in zip(spec.stones, rec.stones):
            s = entry["setting"]
            for key, part in (("prong_d", "prong"), ("bead_d", "pave_bead"), ("wall_base", "bezel_wall")):
                if key in s:
                    s[key] = karat_scaled(part, s[key], k)
            if "wall_lip" in s:
                s["wall_lip"] = V(SR.bezel_walls(entry["size"]["width"], k)[1], "mm",
                                  f"{s['wall_lip'].rule}; scaled for soft {k}k", s["wall_lip"].source)
            ok, note = K.setting_allowed(g.setting, k)
            if not ok:
                rec.warnings.append(note)
            pr = K.pave_rules(k, entry["size"]["width"])
            if g.setting == "pave" and not pr["micro_pave_allowed"]:
                rec.warnings.append(f"{k}k: no micro-pave below 1.0 mm stones; use >= 1.0 mm melee ({GOLD})")
        if "jump_ring_wire" in rec.construction:
            rec.construction["jump_ring_wire"] = karat_scaled("jump_ring_wire", rec.construction["jump_ring_wire"], k)
    if any(g.colour not in ("colourless", "white") for g in spec.stones):
        rec.warnings.append("coloured stone: check hardness before prong/tension (" + BENCH + " soft_gems)")
    if stone_type and spec.stones:
        apply_stone_type(rec, spec, stone_type, k)
    return rec
