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
    "sunflower": ("light", "openwork filigree"),
    "mermaid": ("light", "open back under the pavé, rails, solid sizing segment"), "crossrod": ("solid", "solid Ø2 rods"),
    "earring122": ("light", "filigree lace"), "glbr0013": ("light", "open-gallery line links"),
    "glbr0020": ("light", "open frames"), "glbr0031": ("light", "open-seat tennis links"),
    "gpd0006": ("light", "openwork head, open back"), "neck10010": ("light", "open back"),
    "d_011": ("light", "filigree cocktail"), "d_5_7": ("light", "lattice dome"), "d_takim6r": ("light", "filigree"),
    "d_1kocanli": ("light", "filigree"), "d_20": ("light", "hollow heads, hollow vented link"),
    "d_50": ("light", "pavé plates 0.40"), "d_51": ("light", "pavé plates 0.40"),
    "d_91": ("light", "hollow vented links + rails"), "d_ee1": ("light", "hollow bangle, open wrist side"),
    "d_ee2": ("light", "hollow bangle, open wrist side"), "d_takim6": ("light", "filigree cuff"),
}


COMPLEX = ("mermaid", "panther", "dragon", "sunflower")  # ledger #48: the difficulty bar


def cast(c: dict | None) -> str:
    """castability verdict of a version, with the SOFT_KARAT-style warnings it got for that karat."""
    if not c:
        return "–"
    v = c.get("verdict", "?")
    if c.get("karat_warnings"):
        v += " (" + ", ".join(sorted(set(c["karat_warnings"]))) + ")"
    return v


def main():
    cal = sys.argv[1]
    res = {}
    for line in (x for p in sorted(glob(os.path.join(cal, "lighten_results*.jsonl"))) for x in open(p)):
        r = json.loads(line)
        res.setdefault(r["key"], {})[r.get("karat", "err")] = r
    order = list(DESIGNER_BUILD)
    summary = {k: {"n": 0, "saved": [], "regressions": 0, "fail_in": 0} for k in W.KARATS}
    for karat in W.KARATS:
        print(f"### {karat}: grams per file, % saved, castability verdicts\n")
        print("| file | designer build | designer g | recommended g | lightest g | saved rec → light | "
              "saved vs designer file | lightest by | castability: designer → rec → lightest |")
        print("|---|---|---|---|---|---|---|---|---|")
        for key in order:
            r = res.get(key, {}).get(karat)
            name = f"**{key}**" if key in COMPLEX else key
            if r is None:
                err = res.get(key, {}).get("err", {}).get("error", "not run")
                print(f"| {name} | {DESIGNER_BUILD[key][1]} | – | – | – | – | – | – | error: {err} |")
                continue
            rec, light = r["recommended"], r["lightest"]
            des = W.weight_g(r["designer_mm3"], karat)
            g_rec, g_light = W.weight_g(rec["volume_mm3"], karat), W.weight_g(light["volume_mm3"], karat)
            s_rl = 1 - light["volume_mm3"] / rec["volume_mm3"]
            s_dl = 1 - light["volume_mm3"] / r["designer_mm3"]
            cr, cl = rec["checks"].get("castability"), light["checks"].get("castability")
            sm = summary[karat]
            sm["n"] += 1
            sm["saved"].append(s_dl)
            sm["regressions"] += bool((cr or {}).get("regression")) + bool((cl or {}).get("regression"))
            sm["fail_in"] += (r.get("castability_in") or {}).get("verdict") == "fail"
            # < 0.05 % is the 1 µm simplify after the boolean (sunflower 271.88 → 271.87 mm3), not gold removed
            strat = light["strategy"] if s_rl > 5e-4 or s_dl > 5e-4 else "— (nothing safe to remove)"
            print(f"| {name} | {DESIGNER_BUILD[key][1]} | {des:.2f} | {g_rec:.2f} | {g_light:.2f} | "
                  f"{100 * s_rl:.1f}% | {100 * s_dl:.1f}% | {strat} | "
                  f"{cast(r.get('castability_in'))} → {cast(cr)} → {cast(cl)} |")
        print()
    print("### Summary per karat\n")
    print("| karat | files | mean saved vs designer file | max saved | castability regressions delivered | "
          "designer files that already fail castability |")
    print("|---|---|---|---|---|---|")
    for k, sm in summary.items():
        if sm["n"]:
            print(f"| {k} | {sm['n']} | {100 * sum(sm['saved']) / sm['n']:.1f}% | {100 * max(sm['saved']):.1f}% | "
                  f"{sm['regressions']} | {sm['fail_in']} |")
    print()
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
