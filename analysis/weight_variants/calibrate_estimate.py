"""Calibrate and score the early weight estimate (engine/weight.py) on the training pairs.

Input per pair: the BLIND photo reading (analysis/understanding/readings.json, read from photos only) and the
ordered size the designer built (ring ID measured on the STL; bracelet cast length; pendant/earring largest
dimension). Truth: the recommended and lightest volumes engine/lighten.py measured on the designer STL
(calibrate_lighten.py → lighten_results.jsonl). Holdout pairs (H1–H7) are never used.

Prints the fitted constants for engine/weight.py and writes estimate_calibration.json (per-pair predictions,
leave-one-out errors).

    uv run python analysis/weight_variants/calibrate_estimate.py <readings.json> <cal_out_dir> [<repaired_dir>]

Without <repaired_dir> (the repaired designer STLs), a non-ring's size is the one the last run recorded in
estimate_calibration.json (its largest dimension does not change between runs).
"""
import json
import math
import os
import sys

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import weight as W  # noqa: E402

PAIRS_DIR = os.path.join(HERE, "..", "pairs")
RIDGES = (0.1, 0.3, 1.0, 3.0, 10.0)
# analysis/pairs/GROUP_figurative.md §1 (bore-centred probe; the inscribed circle is fooled by scale skirts)
FIG_ID = {"panther": 18.97, "dragon": 17.32, "scrollband": 18.94, "pavedome": 16.56, "sunflower": 18.93,
          "mermaid": 16.56}  # mermaid: pairs/mermaid.json primary_anchor
# The bracelet STLs are laid out flat (links in a grid), so their extent is not the wrist length, and no pair file
# records it: line/tennis bracelets are taken at the standard 180 mm a customer orders (CONVENTIONS §5 91 = 197.6).
BRACELET_MM = 180.0


def pair_id_mm(key):
    """The designer's ring ID from the decoded pair (analysis/pairs/<key>.json), if recorded there."""
    p = os.path.join(PAIRS_DIR, key + ".json")
    if os.path.exists(p):
        sa = json.load(open(p)).get("scale_anchoring") or {}
        if isinstance(sa.get("ID_mm"), (int, float)):
            return float(sa["ID_mm"])
    return None


def main():
    readings_path, cal = sys.argv[1:3]
    rep = sys.argv[3] if len(sys.argv) > 3 else None
    prev_out = os.path.join(HERE, "estimate_calibration.json")
    prev = {p["key"]: p for p in json.load(open(prev_out))["pairs"]} if os.path.exists(prev_out) else {}
    readings = json.load(open(readings_path))["readings"]
    res = {}
    for line in open(os.path.join(cal, "lighten_results.jsonl")):
        r = json.loads(line)
        if "error" not in r:
            res.setdefault(r["key"], {})[r["karat"]] = r
    rows = []
    for key, rd in readings.items():
        if rd.get("split") != "training" or key not in res:
            continue
        spec = rd["spec"]
        r18 = res[key]["18k"]
        cat = spec["piece"]["category"]
        if cat == "ring":
            idm = pair_id_mm(key)
            if idm:
                size, src = idm, "pair json"
            elif key in FIG_ID:
                size, src = FIG_ID[key], "GROUP_figurative"
            else:
                size, src = 2 * r18["bore_r"], "inscribed bore"
        elif cat == "bracelet" and "station" not in spec["piece"]["type"]:
            size, src = BRACELET_MM, "standard length (assumed)"
        elif rep:
            ext = trimesh.load(os.path.join(rep, key + ".stl"), force="mesh").extents
            size, src = float(max(ext)), "largest dimension"
        else:
            size, src = prev[key]["size_mm"], prev[key]["size_src"]
        rows.append({"key": key, "category": cat, "type": spec["piece"]["type"], "spec": spec, "size": size,
                     "size_src": src, "class": W.construction_class(spec),
                     "rec": r18["recommended"]["volume_mm3"], "designer": r18["designer_mm3"],
                     "light": {k: res[key][k]["lightest"]["volume_mm3"] for k in res[key]},
                     "rec_k": {k: res[key][k]["recommended"]["volume_mm3"] for k in res[key]}})

    # ---- rings: log-linear ridge, λ by leave-one-out ----
    rings = [r for r in rows if r["category"] == "ring"]
    X = np.array([W.ring_features(r["spec"], r["size"]) for r in rings])
    y = np.log([r["rec"] for r in rings])
    best = min(RIDGES, key=lambda lam: np.mean(W.loo_errors(X, y, lam) ** 2))
    coef = W.fit_log_linear(X, y, best)
    loo = W.loo_errors(X, y, best)
    # baseline: volume ∝ ID only (one constant), to show the photo features matter
    base = W.loo_errors(X[:, :2], y, 0.0)
    band = [float(np.quantile(loo, 0.1)), float(np.quantile(loo, 0.9))]
    check_band = [float(loo.min()), float(loo.max())]  # verify.check_weight: no designer ring fails its own weight

    # ---- non-rings: one constant per family, leave-one-out where n > 1 ----
    other = {}
    nonring = [r for r in rows if r["category"] != "ring"]
    pend = [r for r in nonring if r["category"] in ("pendant", "earring", "necklace")]
    lk = np.log([r["rec"] / r["size"] ** 3 for r in pend])
    other["pendant_k"] = float(math.exp(lk.mean()))
    pend_loo = [lk[i] - np.mean(np.delete(lk, i)) for i in range(len(lk))]
    br = [r for r in nonring if r["category"] == "bracelet" and "station" not in r["type"]]
    stn = [r for r in nonring if r["category"] == "bracelet" and "station" in r["type"]]

    def bracelet_c(r):
        st = W._main_stone_mm(r["spec"], None) or 3.0
        return r["rec"] / (r["size"] * (st + 1.5) ** 2)

    lc = np.log([bracelet_c(r) for r in br])
    other["bracelet_c"] = float(math.exp(lc.mean()))
    br_loo = [lc[i] - np.mean(np.delete(lc, i)) for i in range(len(lc))] if len(lc) > 1 else [0.0]
    other["station_mm3"] = float(np.mean([r["rec"] for r in stn])) if stn else 230.0
    nonring_band = float(np.quantile(np.abs(np.concatenate([pend_loo, br_loo])), 0.9))

    # ---- lightest saving per construction class and karat: mean and largest ----
    saving = {}
    for cls in ("solid", "light"):
        sel = [r for r in rows if r["class"] == cls]
        saving[cls] = {"n": len(sel)}
        for k in W.KARATS:
            sv = [1 - r["light"][k] / r["rec_k"][k] for r in sel]
            saving[cls][k] = {"mean": round(float(np.mean(sv)), 3), "max": round(float(np.max(sv)), 3)}

    # ---- per-pair predictions (leave-one-out for rings) ----
    out = []
    ring_i = {r["key"]: i for i, r in enumerate(rings)}
    for r in rows:
        if r["key"] in ring_i:
            i = ring_i[r["key"]]
            pred = math.exp(y[i] - loo[i])
        elif r in pend:
            j = pend.index(r)
            pred = r["rec"] * math.exp(-pend_loo[j])
        elif r in br and len(br) > 1:
            pred = r["rec"] * math.exp(-br_loo[br.index(r)])
        else:
            pred = other["station_mm3"] if "station" in r["type"] else r["rec"]
        s = saving[r["class"]]["18k"]["mean"]
        out.append({"key": r["key"], "type": r["type"], "class": r["class"], "size_mm": round(r["size"], 2),
                    "size_src": r["size_src"], "designer_mm3": r["designer"], "rec_mm3": r["rec"],
                    "pred_rec_mm3": round(pred, 1), "err_rec_pct": round(100 * (pred / r["rec"] - 1), 1),
                    "light_18k_mm3": r["light"]["18k"], "pred_light_18k_mm3": round(pred * (1 - s), 1),
                    "err_light_pct": round(100 * (pred * (1 - s) / r["light"]["18k"] - 1), 1),
                    "true_g": {k: {"rec": round(W.weight_g(r["rec_k"][k], k), 2),
                                   "light": round(W.weight_g(r["light"][k], k), 2)} for k in W.KARATS}})
    summary = {
        "rings": {"n": len(rings), "ridge": best, "coef": [round(float(c), 4) for c in coef],
                  "features": W.RING_MODEL["features"],
                  "loo_median_abs_pct": round(100 * float(np.median(np.abs(np.expm1(loo)))), 1),
                  "loo_p90_abs_pct": round(100 * float(np.quantile(np.abs(np.expm1(loo)), 0.9)), 1),
                  "baseline_size_only_median_abs_pct": round(100 * float(np.median(np.abs(np.expm1(base)))), 1),
                  "band_log": [round(b, 3) for b in band],
                  "check_band_log": [round(b, 3) for b in check_band],
                  "within_band": float(np.mean((loo >= band[0]) & (loo <= band[1])))},
        "nonrings": {"n_pendant_earring": len(pend), "n_line_bracelet": len(br), "n_station": len(stn),
                     **{k: round(v, 5) for k, v in other.items()}, "band_log_abs": round(nonring_band, 3),
                     "loo_abs_pct": [round(100 * abs(math.expm1(v)), 1) for v in list(pend_loo) + list(br_loo)]},
        "saving": saving,
    }
    json.dump({"summary": summary, "pairs": out}, open(os.path.join(HERE, "estimate_calibration.json"), "w"),
              indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
