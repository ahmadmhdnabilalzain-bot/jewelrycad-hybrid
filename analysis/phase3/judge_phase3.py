"""Phase 3 design judge: the DELIVERED metal STL of each blind job vs the customer's photo (never the target).

The calibrated judge exactly as Phase 0 / 0b used it (analysis/JUDGE_CALIBRATION.md §5): the same renders, sheet
layout (calibrate.prepare / calibrate.sheet), rubric and verdict rule. Sheets are shuffled with a fixed seed; the
judgments are recorded in analysis/phase3/judgments.json from the sheet images alone, before the score stage.

    uv run python analysis/phase3/judge_phase3.py sheets --jobs <dir with H1/ H2/ H3/ H6/> --photos <dir> --out <dir>
    uv run python analysis/phase3/judge_phase3.py report --out <dir>      # recorded judgments + key → verdicts
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "judge_calibration"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import calibrate as C  # noqa: E402
import judge as J  # noqa: E402
import numpy as np  # noqa: E402

RINGS = {k: v[0] for k, v in C.TRIPO.items() if v[1] == "ring"}  # H1, H2, H3, H6 → photo file
SEED = 20261022


def metal_stl(job_dir: Path) -> Path:
    """The delivered cast-metal STL, as named in the job report (export's factory naming)."""
    rep = json.loads((job_dir / "job_report.json").read_text())
    return job_dir / rep["output"]["files"]["stl"]


def stage_sheets(a):
    designs = C.ensure(os.path.join(a.out, "designs"))
    C.ensure(os.path.join(a.out, "sheets"))
    comps = []
    for h, photo in RINGS.items():
        stl = metal_stl(Path(a.jobs) / h)
        key = f"job_{h}"
        rep = json.loads((Path(a.jobs) / h / "job_report.json").read_text())
        metal = rep["order"].get("gold_colour", "yellow")
        if not os.path.exists(os.path.join(designs, f"{key}_features.json")):
            C.prepare(key, J.load_mesh(str(stl)), metal, designs)
        comps.append({"stl": key, "holdout": h, "photo": photo, "metal": metal})
    random.Random(SEED).shuffle(comps)

    class Args:
        out, data = a.out, a.photos
    for i, c in enumerate(comps):
        c["id"] = f"Q{i + 1:02d}"
        mask = C.photo_mask(os.path.join(a.photos, c["photo"]))[0]
        z = np.load(os.path.join(designs, f"{c['stl']}_bank.npz"))
        bank = z["descs"], [tuple(int(x) for x in p) for p in z["params"]]
        c["silhouette"] = J.silhouette_match(bank, mask)
        C.PAIRS.setdefault(c["stl"], ("rosegold" if c["metal"] == "rose" else "", "ring", [], c["photo"], 1))
        C.sheet(Args, {**c, "photo": c["stl"]}, os.path.join(a.out, "sheets", f"{c['id']}.jpg"), c["silhouette"])
    with open(os.path.join(a.out, "key.json"), "w") as f:
        json.dump(comps, f, indent=1)
    print(len(comps), "sheets in", os.path.join(a.out, "sheets"))


def verdicts(key_path, judgments=os.path.join(HERE, "judgments.json")) -> dict:
    """holdout id → {scores, weighted, verdict, reason, silhouette_iou, judgment} from the recorded judgments."""
    comps = json.loads(Path(key_path).read_text())
    rec = J.RecordedVisionProvider(judgments)
    out = {}
    for c in comps:
        j = rec.judge([], None, key=c["id"])
        out[c["holdout"]] = {"sheet": c["id"], "scores": j.scores, "weighted": round(j.weighted, 3),
                             "judge_verdict": j.verdict, "verdict": J.rubric_verdict(j), "reason": j.reason,
                             "silhouette_iou": c["silhouette"]["iou"], "judgment": j}
    return out


def stage_report(a):
    rows = verdicts(os.path.join(a.out, "key.json"))
    print("| id | sil / motif / stones / prop / details | weighted | verdict | sheet |\n|---|---|---|---|---|")
    for h, r in sorted(rows.items()):
        s = r["scores"]
        print(f"| {h} | {s['silhouette']} / {s['motif']} / {s['stone_layout']} / {s['proportions']} / "
              f"{s['details']} | {r['weighted']:.2f} | {r['verdict']} | {r['sheet']} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["sheets", "report"])
    ap.add_argument("--jobs", default="phase3/jobs")
    ap.add_argument("--photos", default="data/holdout/photos")
    ap.add_argument("--out", default="phase3/judge")
    a = ap.parse_args()
    {"sheets": stage_sheets, "report": stage_report}[a.stage](a)


if __name__ == "__main__":
    main()
