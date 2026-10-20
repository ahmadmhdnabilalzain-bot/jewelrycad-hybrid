"""Phase 2 calibration: blind DesignSpec readings and recommended dimensions vs the designer truth.

Inputs (all in the repo):
  analysis/understanding/readings.json     reader 1, blind (committed before any truth was opened)
  analysis/understanding/readings_r2.json  reader 2, blind and independent (session p2-finish, committed in
                                           f2862eb before truth.json existed); also reads bench-complex-v1
  analysis/bench_complex/readings.json     the complex benchmark's designer reading (for reader agreement)
  analysis/understanding/truth.json     structured truth extracted from analysis/pairs/*.json (designer STL
                                        measurements), one record per training pair, with evidence quotes
Output:
  analysis/understanding/results.json   every per-pair score and the summary used in UNDERSTANDING_CALIBRATION.md

Run: cd engine && uv run python ../analysis/understanding/calibrate.py
"""
import json
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import recommend as R  # noqa: E402
import understand as U  # noqa: E402


def count_tol(truth: int) -> int:
    """PLAN Phase 2 tolerance, as engine/judge.py compare_spec applies it: ±10 % for counts ≤ 20 (exact up to 5,
    at least ±1 above 5), ±20 % above 20."""
    return 0 if truth <= 5 else max(1, round(0.1 * truth)) if truth <= 20 else round(0.2 * truth)


def num(x):
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        try:
            if "-" in x:
                a, b = x.split("-")[:2]
                return (float(a) + float(b)) / 2
            return min(float(v) for v in x.split("x"))  # LxW → width (across)
        except ValueError:
            return None
    return None


def score(prov, truth):
    rows = []
    for key, t in truth.items():
        spec = prov.read(key=key)
        r = {"pair": key}
        # --- understanding ---
        r["piece_read"], r["piece_truth"] = spec.piece.category, t["piece_category"]
        r["piece_ok"] = r["piece_read"] == r["piece_truth"]
        r["count_read"], r["count_truth"] = spec.stone_count, t["stone_count_stl"]
        if t["stone_count_stl"] is not None:
            tol = count_tol(t["stone_count_stl"])
            r["count_tol"] = tol
            r["count_ok"] = abs(spec.stone_count - t["stone_count_stl"]) <= tol
        r["settings_read"], r["settings_truth"] = spec.setting_types, sorted(t["setting_types"])
        r["settings_ok"] = r["settings_read"] == r["settings_truth"]
        r["settings_any_stones"] = bool(r["settings_read"] or r["settings_truth"])
        # --- recommendation at the designer's own size ---
        rec = R.recommend(spec, id_mm=t.get("id_mm")) if t["piece_category"] == "ring" and t.get("id_mm") \
            else R.recommend(spec)
        dims = {}
        if rec.shank and t.get("shank_bottom_w"):
            dims["shank_w"] = (float(rec.shank["width_bottom"]), t["shank_bottom_w"])
            dims["shank_t"] = (float(rec.shank["thickness_bottom"]), t["shank_bottom_t"])
            dims["family"] = rec.shank["family"].value
        # prong Ø: the rule fed with the TRUE stone size (isolates the rule) and end to end (read size)
        prong = []
        for s in t.get("stones", []):
            d, pd = num(s.get("size_mm")), num(s.get("prong_d"))
            if d and pd:
                prong.append({"stone": d, "shape": s.get("shape"), "truth": pd,
                              "rule": float(R.prong_d(d, s.get("shape") or "round"))})
        dims["prong"] = prong
        holes = [s["hole_ratio"] for s in t.get("stones", []) if isinstance(s.get("hole_ratio"), (int, float))]
        dims["hole_ratio_truth"] = holes
        beads = []
        for s in t.get("stones", []):
            d, bd = num(s.get("size_mm")), num(s.get("bead_d"))
            if d and bd:
                import seats
                beads.append({"stone": d, "truth": bd, "rule": seats.bead_diameter(d)})
        dims["bead"] = beads
        # end-to-end stone size: main read stone (snapped) vs the truth's largest stone
        main = spec.main_stone()
        tsz = [num(s.get("size_mm")) for s in t.get("stones", []) if num(s.get("size_mm"))]
        if main is not None and tsz:
            i = spec.stones.index(main)
            dims["main_stone"] = (rec.stones[i]["size"]["width"], max(tsz) if main.role == "centre" else min(tsz))
        r["dims"] = dims
        r["id_truth"] = t.get("id_mm")
        rows.append(r)
    return rows


def summarize(rows):
    def pct(flags):
        flags = list(flags)
        return round(100 * sum(flags) / len(flags), 1), sum(flags), len(flags)

    count_rows = [r for r in rows if r.get("count_truth") is not None and r["count_truth"] <= 20]
    big = [r for r in rows if r.get("count_truth") is not None and r["count_truth"] > 20]
    summ = {
        "piece_type": pct(r["piece_ok"] for r in rows),
        "stone_count_le20": pct(r["count_ok"] for r in count_rows),
        "stone_count_gt20": pct(r["count_ok"] for r in big),
        "stone_count_unresolved_truth": [r["pair"] for r in rows if r.get("count_truth") is None],
        "setting_type_pieces_with_stones": pct(r["settings_ok"] for r in rows if r["settings_any_stones"]),
        "setting_type_all": pct(r["settings_ok"] for r in rows),
    }
    sw = [(r["pair"], *r["dims"]["shank_w"]) for r in rows if "shank_w" in r["dims"]]
    stt = [(r["pair"], *r["dims"]["shank_t"]) for r in rows if "shank_t" in r["dims"]]
    pr = [(r["pair"], p["stone"], p["rule"], p["truth"]) for r in rows for p in r["dims"]["prong"]]
    summ["shank_w_abs_err_median"] = round(st.median(abs(a - b) for _, a, b in sw), 3)
    summ["shank_w_rel_err_median"] = round(st.median(abs(a - b) / b for _, a, b in sw), 3)
    summ["shank_t_abs_err_median"] = round(st.median(abs(a - b) for _, a, b in stt), 3)
    summ["prong_abs_err_median"] = round(st.median(abs(a - b) for _, _, a, b in pr), 3) if pr else None
    summ["n_shank"], summ["n_prong"] = len(sw), len(pr)
    bd = [(r["pair"], b["stone"], b["rule"], b["truth"]) for r in rows for b in r["dims"]["bead"]]
    summ["bead_abs_err_median"] = round(st.median(abs(a - b) for _, _, a, b in bd), 3) if bd else None
    summ["n_bead"] = len(bd)
    ms = [(r["pair"], *r["dims"]["main_stone"]) for r in rows if "main_stone" in r["dims"]]
    summ["main_stone_rel_err_median"] = round(st.median(abs(a - b) / b for _, a, b in ms), 3) if ms else None
    summ["n_main_stone"] = len(ms)
    summ["exit_met"] = (summ["piece_type"][0] == 100.0 and summ["stone_count_le20"][0] >= 90.0 - 1e-9
                        and summ["setting_type_pieces_with_stones"][0] >= 90.0)
    return summ


def agreement(a: dict, b: dict) -> dict:
    """Reader 2 vs the bench-complex designer reading (no STL truth exists for the complex set): piece, setting
    families, whether there are stones, stone count within ±20 % (±1 up to 5), brand flag."""
    rows = []
    for k in sorted(set(a) & set(b)):
        x, y = U.parse_spec(a[k]["spec"]), U.parse_spec(b[k]["design_spec"])
        cx, cy = x.stone_count, y.stone_count
        tol = 1 if max(cx, cy) <= 5 else round(0.2 * max(cx, cy))
        rows.append({"id": k, "piece": x.piece.category == y.piece.category,
                     "type": x.piece.type == y.piece.type,
                     "settings": x.setting_types == y.setting_types,
                     "settings_overlap": bool(set(x.setting_types) & set(y.setting_types)) or not (cx or cy),
                     "has_stones": bool(cx) == bool(cy), "count": abs(cx - cy) <= tol,
                     "count_r2": cx, "count_designer": cy, "settings_r2": x.setting_types,
                     "settings_designer": y.setting_types,
                     "brand": bool(x.brand_markers) == bool(y.brand_markers)})
    n = len(rows)
    summ = {f: round(100 * sum(r[f] for r in rows) / n, 1) for f in
            ("piece", "type", "settings", "settings_overlap", "has_stones", "count", "brand")}
    summ["n"] = n
    return {"summary": summ, "rows": rows}


def main():
    with open(os.path.join(HERE, "truth.json"), encoding="utf-8") as f:
        truth = json.load(f)["pairs"]
    out = {}
    for name, fname in (("reader1", "readings.json"), ("reader2", "readings_r2.json")):
        prov = U.RecordedProvider(os.path.join(HERE, fname))
        rows = score(prov, truth)
        summ = summarize(rows)
        out[name] = {"summary": summ, "rows": rows}
        print(f"== {name} ({fname})")
        print(json.dumps(summ, indent=1))
        report(rows)
    with open(os.path.join(HERE, "readings_r2.json"), encoding="utf-8") as f:
        r2 = json.load(f)["readings"]
    with open(os.path.join(HERE, "..", "bench_complex", "readings.json"), encoding="utf-8") as f:
        bench = json.load(f)["readings"]
    out["complex_agreement"] = agreement({k: v for k, v in r2.items() if k.startswith("CB")}, bench)
    print("== complex: reader 2 vs bench designer reading")
    print(json.dumps(out["complex_agreement"]["summary"], indent=1))
    for r in out["complex_agreement"]["rows"]:
        print(f"{r['id']}  piece {'✓' if r['piece'] else '✗'}  set {r['settings_r2']}/{r['settings_designer']}"
              f"  count {r['count_r2']}/{r['count_designer']} {'✓' if r['count'] else '✗'}")
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)


def report(rows):
    for r in rows:
        d = r["dims"]
        print(f"{r['pair']:10s} piece {r['piece_read']:8s}{'✓' if r['piece_ok'] else '✗'}  count "
              f"{r['count_read']:>4}/{str(r['count_truth']):>4} {'✓' if r.get('count_ok') else '✗' if 'count_ok' in r else '-'}"
              f"  set {r['settings_read']}/{r['settings_truth']} {'✓' if r['settings_ok'] else '✗'}"
              f"  shank {d.get('shank_w')} {d.get('shank_t')} {d.get('family', '')}  prong {d['prong']}"
              f"  main {d.get('main_stone')}")


if __name__ == "__main__":
    main()
