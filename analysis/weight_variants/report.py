"""Markdown tables for analysis/WEIGHT_VARIANTS.md from lighten_results.jsonl and estimate_calibration.json.

    uv run python analysis/weight_variants/report.py <cal_out_dir> > /tmp/tables.md
"""
import json
import os
import sys
from glob import glob

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import weight as W  # noqa: E402

# How the designer built each file (analysis/*/notes.md, analysis/pairs/GROUP_*.md): "light" = the file is already
# open-backed, hollow, openwork or a thin fashion build; "solid" = solid where it is thick.
DESIGNER_BUILD = {
    "rg154": ("light", "thin fashion, openwork"), "rg158": ("light", "thin fashion"),
    "rg168": ("light", "thin fashion"), "rg173": ("light", "thin fashion"), "rg180": ("light", "thin fashion"),
    "rg188": ("light", "thin fashion"), "rg190": ("light", "thin wire"), "rg193": ("light", "thin fashion"),
    "rg230": ("light", "thin wire"), "ring008": ("light", "openwork pavé cocktail"),
    "ring021": ("solid", "solid solitaire shank 3.4 × 2.1"), "rg112": ("light", "signet, hollow back 1.6"),
    "fivestone": ("solid", "solid bar shank 2.8 × 1.7"), "adcad323": ("solid", "solid shared-prong blocks"),
    "stark": ("light", "signet, hollow back 1.65"), "r46": ("solid", "solid tapered shank 5.8 wide"),
    "dragon": ("solid", "solid core 4–5 mm (not hollowed)"), "panther": ("light", "open back channel 1.5–2.0"),
    "pavedome": ("light", "hollow tile boxes on a 0.6 liner"), "scrollband": ("solid", "solid wall 0.75–1.4"),
    "sunflower": ("light", "openwork filigree"), "crossrod": ("solid", "solid Ø2 rods"),
    "earring122": ("light", "filigree lace"), "glbr0013": ("light", "open-gallery line links"),
    "glbr0020": ("light", "open frames"), "glbr0031": ("light", "open-seat tennis links"),
    "gpd0006": ("light", "openwork head, open back"), "neck10010": ("light", "open back"),
    "d_011": ("light", "filigree cocktail"), "d_5_7": ("light", "lattice dome"), "d_takim6r": ("light", "filigree"),
    "d_1kocanli": ("light", "filigree"), "d_20": ("light", "hollow heads, hollow vented link"),
    "d_50": ("light", "pavé plates 0.40"), "d_51": ("light", "pavé plates 0.40"),
    "d_91": ("light", "hollow vented links + rails"), "d_ee1": ("light", "hollow bangle, open wrist side"),
    "d_ee2": ("light", "hollow bangle, open wrist side"), "d_takim6": ("light", "filigree cuff"),
}


def main():
    cal = sys.argv[1]
    res = {}
    for line in (x for p in sorted(glob(os.path.join(cal, "lighten_results*.jsonl"))) for x in open(p)):
        r = json.loads(line)
        res.setdefault(r["key"], {})[r.get("karat", "err")] = r
    order = list(DESIGNER_BUILD)
    print("### Per file: grams per karat (recommended → lightest), 18k saving, strategy, checks\n")
    print("| file | designer build | designer 18k g | 18k rec → light | 21k rec → light | 22k rec → light | "
          "14k rec → light | saved (18k) | lightest by | checks | verdict |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    stats = {"light": [], "solid": []}
    for key in order:
        if key not in res or "18k" not in res[key]:
            err = res.get(key, {}).get("err", {}).get("error", "not run")
            print(f"| {key} | {DESIGNER_BUILD[key][1]} | – | – | – | – | – | – | – | error: {err} | – |")
            continue
        r18 = res[key]["18k"]
        g = []
        for k in ("18k", "21k", "22k", "14k"):
            r = res[key][k]
            g.append(f'{W.weight_g(r["recommended"]["volume_mm3"], k):.2f} → '
                     f'{W.weight_g(r["lightest"]["volume_mm3"], k):.2f}')
        des = W.weight_g(r18["designer_mm3"], "18k")
        rec, light = r18["recommended"], r18["lightest"]
        saved_rl = 1 - light["volume_mm3"] / rec["volume_mm3"]
        saved_dl = 1 - light["volume_mm3"] / r18["designer_mm3"]
        rec_vs_des = 1 - rec["volume_mm3"] / r18["designer_mm3"]
        ok = all(res[key][k]["lightest"]["checks"]["passed"] and res[key][k]["recommended"]["checks"]["passed"]
                 for k in res[key] if k in W.KARATS)
        cv = light["checks"]["castability"]
        note = "pass" if ok else "FAIL"
        if "verdict" in cv:  # engine/castability.py: designer file → lightest (18k), new warnings named
            note += f' · cast {cv.get("verdict_in")} → {cv["verdict"]}'
            if cv.get("new_warn"):
                note += f' (+warn {", ".join(cv["new_warn"])})'
        elif not cv.get("passed_in", True):
            note += " (input already fails stub)"
        build, desc = DESIGNER_BUILD[key]
        if build == "light":
            verdict = "≈ lightest ✓" if saved_dl < 0.10 else f"designer {100 * saved_dl:.0f}% above lightest"
        else:
            verdict = ("= recommended ✓" if rec_vs_des < 0.02 else
                       f"recommended scoops {100 * rec_vs_des:.0f}% (designer left solid)")
        stats[build].append((key, saved_dl, rec_vs_des))
        print(f"| {key} | {desc} | {des:.2f} | {g[0]} | {g[1]} | {g[2]} | {g[3]} | "
              f"{100 * saved_rl:.1f}% | {light['strategy']} | {note} | {verdict} |")
    print()
    for b, rows in stats.items():
        if rows:
            close = sum(1 for _, s, _ in rows if s < 0.10)
            print(f"- designer-{b} files: {len(rows)}; lightest within 10% of the designer file: {close}")
    est = os.path.join(HERE, "estimate_calibration.json")
    if os.path.exists(est):
        e = json.load(open(est))
        print("\n### Early estimate (photo reading + size) vs measured, leave-one-out\n")
        print("| pair | type | class | size mm (source) | true rec 18k g | est. rec 18k g | error | true light 18k g "
              "| est. light 18k g | error |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for p in e["pairs"]:
            print(f'| {p["key"]} | {p["type"]} | {p["class"]} | {p["size_mm"]} ({p["size_src"]}) | '
                  f'{W.weight_g(p["rec_mm3"], "18k"):.2f} | {W.weight_g(p["pred_rec_mm3"], "18k"):.2f} | '
                  f'{p["err_rec_pct"]:+.0f}% | {W.weight_g(p["light_18k_mm3"], "18k"):.2f} | '
                  f'{W.weight_g(p["pred_light_18k_mm3"], "18k"):.2f} | {p["err_light_pct"]:+.0f}% |')
        print("\n```json\n" + json.dumps(e["summary"], indent=1) + "\n```")


if __name__ == "__main__":
    main()
