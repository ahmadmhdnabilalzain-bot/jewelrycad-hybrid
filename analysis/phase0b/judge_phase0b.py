"""Phase 0b design judge: Tripo meshes (baseline / pre / pre-autofix) vs the holdout ring PHOTOS.

Uses the calibrated judge exactly as analysis/JUDGE_CALIBRATION.md §5 did for Phase 0: the same renders, the
same sheet layout (calibrate.prepare / calibrate.sheet), the same rubric and verdict rule. The holdout
targets are never used here: the judge compares a mesh with the customer's photo.

Stages (uv run python analysis/phase0b/judge_phase0b.py <stage> --data <dir> --out <dir>):
  sheets   <data>/<variant>/<H>.glb + <data>/hph/<photo>  →  <out>/sheets/P01..P12.jpg, key in <out>/key.json
           (shuffled with a fixed seed; the key is not read while judging)
  report   recorded judgments (analysis/phase0b/judgments.json) + key → verdicts, also the floor-sheet metric
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "judge_calibration"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import calibrate as C  # noqa: E402
import judge as J  # noqa: E402

RINGS = {k: v[0] for k, v in C.TRIPO.items() if v[1] == "ring"}  # H1, H2, H3, H6 → hph/<photo>
VARIANTS = ["base", "pre", "pre-autofix"]
SEED = 20261021


def stage_sheets(a):
    designs = C.ensure(os.path.join(a.out, "designs"))
    sheets = C.ensure(os.path.join(a.out, "sheets"))
    comps = []
    for v in VARIANTS:
        for h, photo in RINGS.items():
            glb = os.path.join(a.data, v, f"{h}.glb")
            if not os.path.exists(glb):
                sys.exit(f"missing {glb}")
            key = f"{v}_{h}"
            if not os.path.exists(os.path.join(designs, f"{key}_features.json")):
                C.prepare(key, J.load_mesh(glb), "yellow", designs)
                print("prepared", key, flush=True)
            comps.append({"stl": key, "variant": v, "holdout": h, "photo": photo})
    random.Random(SEED).shuffle(comps)
    masks = {}
    for i, c in enumerate(comps):
        c["id"] = f"P{i + 1:02d}"
        if c["photo"] not in masks:
            masks[c["photo"]] = C.photo_mask(os.path.join(a.data, c["photo"]))[0]
        z = np.load(os.path.join(designs, f"{c['stl']}_bank.npz"))
        bank = z["descs"], [tuple(int(x) for x in p) for p in z["params"]]
        c["silhouette"] = J.silhouette_match(bank, masks[c["photo"]])
        _sheet(a, c)
    with open(os.path.join(a.out, "key.json"), "w") as f:
        json.dump(comps, f, indent=1)
    print(len(comps), "sheets in", sheets)


def _sheet(a, c):
    """calibrate.sheet, with the design folder and photo path of this experiment."""
    class Args:
        out, data = a.out, a.data
    C.PAIRS.setdefault(c["stl"], ("", "ring", [], c["photo"], 1))  # photo_path() and the metal lookup
    C.sheet(Args, {**c, "photo": c["stl"]}, os.path.join(a.out, "sheets", f"{c['id']}.jpg"), c["silhouette"])


def stage_report(a):
    with open(os.path.join(a.out, "key.json")) as f:
        comps = json.load(f)
    rec = J.RecordedVisionProvider(os.path.join(HERE, "judgments.json"))
    rows = []
    for c in comps:
        j = rec.judge([], None, key=c["id"])
        rows.append({"id": c["id"], "variant": c["variant"], "holdout": c["holdout"], "scores": j.scores,
                     "weighted": round(j.weighted, 3), "judge_verdict": j.verdict, "verdict": J.rubric_verdict(j),
                     "reason": j.reason, "silhouette_iou": c["silhouette"]["iou"]})
    rows.sort(key=lambda r: (VARIANTS.index(r["variant"]), r["holdout"]))
    with open(os.path.join(HERE, "judge_results.json"), "w") as f:
        json.dump(rows, f, indent=1)
    print("| variant | id | sil / motif / stones / prop / details | weighted | verdict | sheet |\n|---|---|---|---|---|---|")
    for r in rows:
        s = r["scores"]
        print(f"| {r['variant']} | {r['holdout']} | {s['silhouette']} / {s['motif']} / {s['stone_layout']} / "
              f"{s['proportions']} / {s['details']} | {r['weighted']:.2f} | {r['verdict']} | {r['id']} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["sheets", "report"])
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="judge0b_out")
    a = ap.parse_args()
    {"sheets": stage_sheets, "report": stage_report}[a.stage](a)


if __name__ == "__main__":
    main()
