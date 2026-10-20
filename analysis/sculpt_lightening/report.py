"""Markdown tables for analysis/SCULPT_LIGHTENING.md from calibrate.py's results.jsonl.

    uv run python analysis/sculpt_lightening/report.py <results.jsonl> [karat]
"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from calibrate import PIECES  # noqa: E402

EXIT_SAVING = 25.0


def flow_cell(c):
    f = c.get("flow") or {}
    return f'{f.get("verdict")} · {f.get("n_porosity_risk")} masses · {f.get("hot_feeders")} feeders'


def main():
    path = sys.argv[1]
    karat = sys.argv[2] if len(sys.argv) > 2 else "18k"
    rows = {}
    for ln in open(path):
        d = json.loads(ln)
        if d.get("karat", karat) == karat:
            rows[d["key"]] = d
    print(f"| piece | what | solid {karat} g | recommended g (saved) | lightest g (saved) | castability solid → rec → "
          f"lightest | flow (verdict · porosity masses · hot feeders): solid / rec / lightest | lightest method | exit |")
    print("|---|---|---|---|---|---|---|---|---|")
    for key in PIECES:
        d = rows.get(key)
        if d is None:
            continue
        if "error" in d:
            print(f"| {key} | {PIECES[key][2]} | error: {d['error']} |||||||")
            continue
        rec, light, vin = d["recommended"], d["lightest"], d["input"]
        p = light["params"]
        how = "none" if light["strategy"] == "none" else (
            f'wall {p.get("wall")}, rail {p.get("rail")}: scoop {p.get("scoop_mm3")} mm³'
            + (f', vented hollow {p.get("hollow_mm3")} mm³ ({p.get("vents")} × Ø{p.get("vent_d")})'
               if p.get("hollow_mm3") else "")
            + (f', {p.get("bridge_rounds")} feeder-bridge rounds' if p.get("bridge_rounds") else ""))
        rec_ok = (rec["castability"].get("checks") or {}).get("flow") != "fail"
        light_ok = light["castability"].get("verdict") != "fail" or vin["verdict"] == "fail"
        saved_ok = light["saved_pct"] >= EXIT_SAVING
        ex = ("✅" if saved_ok and rec_ok and light_ok else
              ("⚠️ < 25 %" if rec_ok and light_ok else "❌"))
        print(f'| {key} | {PIECES[key][2]} | {d["grams_in"]} | {rec["grams"]} ({rec["saved_pct"]} %) | '
              f'{light["grams"]} ({light["saved_pct"]} %) | {vin["verdict"]} → {rec["castability"].get("verdict")} → '
              f'{light["castability"].get("verdict")} | {flow_cell(vin)} / {flow_cell(rec["castability"])} / '
              f'{flow_cell(light["castability"])} | {how} | {ex} |')


if __name__ == "__main__":
    main()
