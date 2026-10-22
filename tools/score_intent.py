"""Blind score of the design intents (track H, #295): intent vs the sealed designer file, and the raw Tripo sketch
vs the same file, measured the same way.

usage (ONLY in .github/workflows/job.yml stage `score`, after the four intents are committed):
    uv run python tools/score_intent.py analysis/design_intent --out phase3/intent_score

For each blind ring (H1, H2, H3, H6) the designer's file (data/holdout/targets, revealed by the score stage) is put
in the canonical frame (pipeline.canonicalise) and measured with engine/cad/fit.py's own measurement (profile around
the finger, head sector, arms), the same one the intent's `expect` and the sketch's fit use. Every length is compared
over its own ring's ID, so the designer's model size, the ordered US 7 and the sketch's scale do not matter.

Per axis: |ours / ID - designer / ID| / (designer / ID). An axis "beats the sketch" when the intent's error is
smaller than the raw sketch's. (The head axes name the head's envelope on both sides, measured differently: fit's
head is the metal in the head sector, the intent's its stones and settings.) Writes INTENT_TABLE.md and intent_scores.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "tools")]
RINGS = ("H1", "H2", "H3", "H6")
TIE = 0.005  # relative-error difference under which intent and sketch are equally close
AXES = ("bottom_w", "bottom_t", "head_top", "head_x", "head_y", "arms")


def designer(h: str) -> dict:
    import pipeline
    import score_phase0 as S0
    from cad import fit as F
    mesh, rep = pipeline.canonicalise(S0.load_target(S0.TARGET[h]))
    pts, _, _ = F.samples(mesh)
    id_mm = rep["id_mm"]
    prof = F.profile(pts, id_mm)
    head = F.head_sector(prof, pts)
    f = F.Fit(id_mm, prof, head, F.arms(pts, prof, head), {}, {}, [])
    return {"id_mm": id_mm, "bottom_w": prof.bottom("w"), "bottom_t": prof.bottom("t"), "head_top": head.top_mm,
            "head_x": head.width_x_mm, "head_y": head.width_y_mm,
            "arms": max(f.arms_at(a) for a in range(10, 171, 5))}


def sketch(fit_json: dict) -> dict:
    """The raw sketch's numbers from its fit (what Tripo gave, before any design decision)."""
    from cad import fit as F
    f = fit_json["fit"]
    p = f["profile"]
    prof = F.Profile(p["theta"], *[[np.nan if v is None else v for v in p[k]] for k in
                                   ("r_in", "r_out", "t", "w", "y_mid")], p["strands"], p["r0"])
    arms = [F.Arm(a["side"], a["theta"], a["y"], a["w"], a["t"], a["r"]) for a in f["arms"]]
    fo = F.Fit(f["id_mm"], prof, None, arms, {}, {}, [])
    return {"id_mm": f["id_mm"], "bottom_w": prof.bottom("w"), "bottom_t": prof.bottom("t"),
            "head_top": f["head"]["top_mm"], "head_x": f["head"]["width_x_mm"], "head_y": f["head"]["width_y_mm"],
            "arms": max(fo.arms_at(a) for a in range(10, 171, 5))}


def err(x: dict, d: dict, k: str) -> float | None:
    if x.get(k) is None or d.get(k) in (None, 0):
        return None
    if k == "arms":
        return float(abs(x[k] - d[k]))
    return float(abs(x[k] / x["id_mm"] - d[k] / d["id_mm"]) / (d[k] / d["id_mm"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("intents")
    ap.add_argument("--out", default="phase3/intent_score")
    a = ap.parse_args()
    src, out = Path(a.intents), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, table = {}, ["| ring | axis | designer (/ID) | intent (/ID) | sketch (/ID) | intent err | sketch err | |",
                       "|---|---|---|---|---|---|---|---|"]
    wins = ties = total = 0
    for h in RINGS:
        it = json.loads((src / f"{h}.intent.json").read_text())
        ours = dict(it["expect"])
        fj = src / f"{h}.fit.json"
        sk = sketch(json.loads(fj.read_text())) if fj.exists() else None
        de = designer(h)
        r = {"designer": de, "intent": ours, "sketch": sk, "axes": {}}
        for k in AXES:
            e_i, e_s = err(ours, de, k), (err(sk, de, k) if sk else None)
            # within TIE of each other is a tie: an intent that adopts the sketch's value differs from it only by
            # rounding (round 2 counted those 0.001-apart pairs as wins or losses at random)
            better = None if e_i is None or e_s is None else (e_i < e_s if abs(e_i - e_s) > TIE else "tie")
            r["axes"][k] = {"intent_err": e_i, "sketch_err": e_s, "beats_sketch": better}
            if better is not None:
                total += 1
                wins += better is True
                ties += better == "tie"
            f = (lambda x: "—" if x is None else f"{x:.3f}")  # noqa: E731
            rel = (lambda x: "—" if not x or x.get(k) is None else (str(x[k]) if k == "arms" else f"{x[k] / x['id_mm']:.3f}"))  # noqa: E731
            table.append(f"| {h} | {k} | {rel(de)} | {rel(ours)} | {rel(sk)} | {f(e_i)} | {f(e_s)} | "
                         f"{'=' if better == 'tie' else '✅' if better else ('—' if better is None else '❌')} |")
        rows[h] = r
    table.append(f"\nIntent closer to the designer than the raw sketch on **{wins} / {total}** axes ({ties} tied, "
                 f"{total - wins - ties} worse).")
    (out / "INTENT_TABLE.md").write_text("# Blind design intent vs designer file (and vs the raw sketch)\n\n" +
                                         "\n".join(table) + "\n")
    (out / "intent_scores.json").write_text(json.dumps({"rings": rows, "wins": wins, "ties": ties, "total": total}, indent=1,
                                                       default=float))
    print("\n".join(table))


if __name__ == "__main__":
    main()
