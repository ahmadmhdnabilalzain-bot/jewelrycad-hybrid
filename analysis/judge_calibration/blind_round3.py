"""Third blind calibration round of the vision judge, rubric v2 (analysis/JUDGE_RUBRIC_V2.md).

Same blindness protocol as the re-run (JUDGE_BLIND_RERUN.md): the 94 sheets from `calibrate.py sheets` are
re-anonymised Y01..Y94 under a fresh secrets-drawn seed, every score is recorded and committed, and only then
are the sheets joined with the key. New here: the sealed mapping's SHA-256 is printed at shuffle time and
stored with the scores, so the committed scores prove which (still unopened) mapping they were judged under.

Stages (python blind_round3.py <stage> ...):
  shuffle  <sheets dir> <out dir> <sealed mapping.json>
  record   <scores.txt> <judgments_round3.json> <sealed mapping.json>
           lines: "Y01 4 4 4 4 4 4 x=0 match | reason"                   (piece_type silhouette motif
                   stone_layout proportions details, extraneous_geometry 0/1, the judge's own call)
              or: "Y01 parts link:4,4,4,4,4,4;clasp:4,3,4,4,4,2 x=0 match | reason"   (laid-flat parts)
           only the mapping file's hash is read here, never its content
  join     <judgments_round3.json> <sealed mapping.json> <key.json> [<judgments_blind_rerun.json>]
           rule verdicts (judge.rubric_verdict), confusion matrix, margin, threshold sweep, agreement with
           the first run (results.json) and the re-run (by C id)
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import random
import secrets
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import judge as J

LABELS = ["matched", "hard_negative", "cross_negative", "tripo"]


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def shuffle(src, dst, mapping):
    os.makedirs(dst, exist_ok=True)
    seed = secrets.randbelow(2**31)
    cs = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(src, "C*.jpg")))
    random.Random(seed).shuffle(cs)
    m = {}
    for i, c in enumerate(cs):
        y = f"Y{i + 1:02d}"
        im = Image.open(os.path.join(src, c + ".jpg")).convert("RGB")
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 574, 28], fill="white")  # paint over the C id
        d.text((6, 8), f"{y}   REFERENCE", fill="black")
        im.save(os.path.join(dst, y + ".jpg"), quality=90)
        m[y] = c
    with open(mapping, "w") as f:  # sealed: not opened while judging
        json.dump({"seed": seed, "y_to_c": m}, f, indent=1)
    print(len(m), "sheets re-anonymised; sealed mapping sha256", sha256(mapping))


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_line(line):
    head, reason = line.rstrip("\n").split(" | ", 1)
    f = head.split()
    rec = {"verdict": f[-1], "reason": reason}
    assert f[-2] in ("x=0", "x=1"), line
    rec["extraneous_geometry"] = f[-2] == "x=1"
    if f[1] == "parts":
        rec["parts"] = []
        for chunk in f[2].split(";"):
            name, vals = chunk.split(":")
            rec["parts"].append({"part": name, **{k: int(v) for k, v in zip(J.RUBRIC_CRITERIA, vals.split(","))}})
        rec.update({k: round(v, 3) for k, v in J.aggregate_parts(rec["parts"]).items()})
    else:
        rec.update({k: int(v) for k, v in zip(J.RUBRIC_CRITERIA, f[1:7])})
    J.parse_judgment(rec)  # validates
    return f[0], rec


def record(src, dst, mapping):
    with open(src, encoding="utf-8") as fh:
        out = dict(parse_line(line) for line in fh if line.startswith("Y"))
    assert len(out) == 94, len(out)
    with open(dst, "w") as f:
        json.dump({"note": "Third blind round, rubric v2: scores recorded per anonymised sheet Y01..Y94 before the "
                           "Y->C mapping or any key was opened. Rubric: engine/judge.RUBRIC (RUBRIC_VERSION 2).",
                   "rubric_version": J.RUBRIC_VERSION, "sealed_mapping_sha256": sha256(mapping),
                   "judgments": out}, f, indent=1)
    print(len(out), "judgments recorded")


def _vj(j):
    return J.parse_judgment(j)


def join(path, mapping, key_path, rerun_path=None):
    data = _load(path)
    assert sha256(mapping) == data["sealed_mapping_sha256"], "the mapping changed after the scores were recorded"
    mp = _load(mapping)
    key = {c["id"]: c for c in _load(key_path)}
    first = {r["id"]: r for r in _load(os.path.join(HERE, "results.json"))}
    rerun = {}
    if rerun_path:
        rr = _load(rerun_path)
        rerun = {r["id"]: r for r in rr["unblinded"]["rows"]}
    rows = []
    for y, j in sorted(data["judgments"].items()):
        c = mp["y_to_c"][y]
        vj = _vj(j)
        f = first[c]
        assert (key[c]["stl"], key[c]["photo"], key[c]["label"]) == (f["stl"], f["photo"], f["label"])
        r = {"y": y, "id": c, "label": key[c]["label"], "stl": key[c]["stl"], "photo": key[c]["photo"],
             "weighted": round(vj.weighted, 3), "verdict": J.rubric_verdict(vj), "judge_verdict": vj.verdict,
             "extraneous_geometry": vj.extraneous_geometry, "parts": len(vj.parts),
             "scores": {k: round(v, 3) for k, v in vj.scores.items()},
             "first_weighted": f["weighted"], "first_verdict": f["verdict"], "first_scores": f["scores"]}
        if c in rerun:
            r["rerun_weighted"], r["rerun_verdict"] = rerun[c]["weighted"], rerun[c]["verdict"]
        rows.append(r)
    rows.sort(key=lambda r: r["id"])
    data["unblinded"] = {"seed": mp["seed"], "y_to_c": mp["y_to_c"], "rows": rows}
    with open(path, "w") as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)

    for lab in LABELS:
        c = collections.Counter(r["verdict"] for r in rows if r["label"] == lab)
        print(f"{lab:15s} M/P/D {c['match']}/{c['partial']}/{c['different']}")
    tr = [r for r in rows if r["label"] != "tripo"]
    pos = [r["weighted"] for r in tr if r["label"] == "matched"]
    neg = [r["weighted"] for r in tr if r["label"] != "matched"]
    print(f"lowest matched {min(pos):.2f}  highest negative {max(neg):.2f}  gap {min(pos) - max(neg):+.2f}")
    print("binary accuracy:", sum((r["verdict"] == "match") == (r["label"] == "matched") for r in tr), "/", len(tr))
    for t in (2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1, 3.25, 3.5, 3.75):
        def m(r, t=t):
            return r["weighted"] >= t and r["scores"]["motif"] >= 3 and r["scores"]["stone_layout"] >= 2 \
                and not r["extraneous_geometry"] and r["scores"]["piece_type"] > 0
        print(f"  MATCH >= {t:.2f}: matched {sum(m(r) for r in tr if r['label'] == 'matched')}/29,"
              f" negatives {sum(m(r) for r in tr if r['label'] != 'matched')}/58")
    print("same verdict as run 1:", sum(r["verdict"] == r["first_verdict"] for r in rows), "/ 94")
    if rerun:
        print("same verdict as run 2:", sum(r["verdict"] == r.get("rerun_verdict") for r in rows), "/ 94")
        print("all three agree:", sum(r["verdict"] == r["first_verdict"] == r.get("rerun_verdict") for r in rows), "/ 94")
    for r in rows:
        if r["label"] == "tripo":
            print(r["stl"], r["verdict"], r["weighted"], r["scores"], "x" if r["extraneous_geometry"] else "",
                  "run1", r["first_verdict"], "run2", r.get("rerun_verdict"))


if __name__ == "__main__":
    {"shuffle": shuffle, "record": record, "join": join}[sys.argv[1]](*sys.argv[2:])
