"""Blind re-run of the vision-judge calibration (analysis/JUDGE_BLIND_RERUN.md).

The first run (JUDGE_CALIBRATION.md) was judged by a session that had read the pair decodings. This re-run
re-anonymises the same 94 sheets under a new random seed so that no sheet id can be linked to the first run,
records every rubric score, and only then joins the scores with the key.

Stages (python blind_rerun.py <stage> ...):
  shuffle  <sheets dir> <out dir> <sealed mapping.json>
           C01..C94 → X01..X94 under a fresh secrets-drawn seed; the old id in the sheet header is painted over.
           The X→C mapping (and the seed) go to a file that is not opened until judging is finished.
  record   <scores.txt> <judgments_blind_rerun.json>
           the judge's per-sheet scores ("X01 4 4 4 4 4 4 match | reason") → JSON, before unblinding
  join     <judgments_blind_rerun.json> <sealed mapping.json> <key.json from calibrate.py sheets>
           apply judge.rubric_verdict, add the C id and label, compare with results.json (the first run)

Run calibrate.py render + sheets first (never the holdout targets).
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import secrets
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J  # noqa: E402

LABELS = ["matched", "hard_negative", "cross_negative", "tripo"]


def shuffle(src, dst, mapping):
    os.makedirs(dst, exist_ok=True)
    seed = secrets.randbelow(2**31)
    cs = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(src, "C*.jpg")))
    random.Random(seed).shuffle(cs)
    m = {}
    for i, c in enumerate(cs):
        x = f"X{i + 1:02d}"
        im = Image.open(os.path.join(src, c + ".jpg")).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 574, 28], fill="white")
        d.text((6, 8), f"{x}   REFERENCE", fill="black")
        im.save(os.path.join(dst, x + ".jpg"), quality=90)
        m[x] = c
    with open(mapping, "w") as f:  # sealed: not opened while judging
        json.dump({"seed": seed, "x_to_c": m}, f, indent=1)
    print(len(m), "sheets re-anonymised")


def record(src, dst):
    out = {}
    for line in open(src):
        if not line.startswith("X"):
            continue
        head, reason = line.rstrip("\n").split(" | ", 1)
        f = head.split()
        out[f[0]] = {**{k: int(v) for k, v in zip(J.RUBRIC_CRITERIA, f[1:7])}, "verdict": f[7], "reason": reason}
    assert len(out) == 94, len(out)
    with open(dst, "w") as f:
        json.dump({"note": "Blind re-run: scores recorded per anonymised sheet X01..X94 before the X->C mapping "
                           "or any key was opened. Rubric: engine/judge.RUBRIC.", "judgments": out}, f, indent=1)
    print(len(out), "judgments recorded")


def join(path, mapping, key_path):
    data = json.load(open(path))
    mp = json.load(open(mapping))
    key = {c["id"]: c for c in json.load(open(key_path))}
    first = {r["id"]: r for r in json.load(open(os.path.join(HERE, "results.json")))}
    rows = []
    for x, j in sorted(data["judgments"].items()):
        c = mp["x_to_c"][x]
        vj = J.VisionJudgment({k: j[k] for k in J.RUBRIC_CRITERIA}, j["verdict"], j["reason"])
        f = first[c]
        assert (key[c]["stl"], key[c]["photo"], key[c]["label"]) == (f["stl"], f["photo"], f["label"])
        rows.append({"x": x, "id": c, "label": key[c]["label"], "stl": key[c]["stl"], "photo": key[c]["photo"],
                     "weighted": round(vj.weighted, 3), "verdict": J.rubric_verdict(vj),
                     "first_weighted": f["weighted"], "first_verdict": f["verdict"]})
    data["unblinded"] = {"seed": mp["seed"], "x_to_c": mp["x_to_c"], "rows": sorted(rows, key=lambda r: r["id"])}
    with open(path, "w") as f:
        json.dump(data, f, indent=1)
    for lab in LABELS:
        c = collections.Counter(r["verdict"] for r in rows if r["label"] == lab)
        c0 = collections.Counter(r["first_verdict"] for r in rows if r["label"] == lab)
        print(f"{lab:15s} rerun M/P/D {c['match']}/{c['partial']}/{c['different']}"
              f"   first {c0['match']}/{c0['partial']}/{c0['different']}")
    print("verdict agreement with the first run:", sum(r["verdict"] == r["first_verdict"] for r in rows), "/", len(rows))


if __name__ == "__main__":
    {"shuffle": shuffle, "record": record, "join": join}[sys.argv[1]](*sys.argv[2:])
