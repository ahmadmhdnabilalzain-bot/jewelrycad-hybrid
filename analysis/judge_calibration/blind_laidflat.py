"""Blind re-score of the 11 laid-flat sheets of blind_complex.py after the part-type shape fix (#96).

Round A/B of blind_complex.py (analysis/JUDGE_COMPLEX.md §3) left glbr0013 and glbr0020 PARTIAL against their own
photos. Cause: judge.part_layout grouped islands by size only, so the glbr0013 rows of round, heart, emerald, pear
and oval links were one part type and the sheet drew only the round row; glbr0020's five mixed links likewise.
Part types now also need the same top-view shape (judge.PART_SHAPE_MIN), the strip shows real parts, and up to
blind_complex.MAX_CLOSEUPS close-ups are drawn.

Same comparisons and C ids as blind_complex.py (its seed 20261021), restricted to the comparisons whose candidate
is laid flat (glbr0013, glbr0020, glbr0031, Tripo H7). Same blindness protocol: re-anonymised under a
secrets-drawn seed, the sealed mapping's SHA-256 stored with the scores, scores recorded before the mapping or
key is opened.

Data (never holdout_targets.zip), as calibrate.py: orig/ (training_originals.zip: the 3 GLBR STLs and the photos
of the 11 comparisons), tripo/H7.glb, hph/001-3.jpg, bench/CB23.jpg.

Stages (python blind_laidflat.py <stage> --data <dir> --out <dir>):
  render   the 4 laid-flat candidates: calibrate.prepare + part layout + seat layout
  sheets   the 11 sheets under their blind_complex C ids → <out>/sheets, key → <out>/key.json
  shuffle / record / join   as blind_complex.py (--name judgments_laidflat.json)
"""
from __future__ import annotations

import json
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blind_complex as B  # noqa: E402

C, J = B.C, B.J
LAID_FLAT = ["glbr0013", "glbr0020", "glbr0031", "H7"]  # every candidate the A/B rounds found laid flat


def mesh_of(a, k):
    if k in C.PAIRS:
        return J.load_mesh([os.path.join(a.data, s) for s in C.PAIRS[k][2]], C.PAIRS[k][4])
    return J.load_mesh(os.path.join(a.data, "tripo", f"{k}.glb"))


def stage_render(a):
    out = C.ensure(os.path.join(a.out, "designs"))
    for k in LAID_FLAT:
        if os.path.exists(os.path.join(out, f"{k}_parts.json")) and not a.force:
            continue
        t = time.time()
        mesh = mesh_of(a, k)
        fam = C.PAIRS[k][0] if k in C.PAIRS else ""
        C.prepare(k, mesh, C.METAL.get(fam, "yellow"), out)
        pts, _ = J.sample_surface(mesh, J.SEAT_POINTS, 2)
        seats = J.seat_layout(pts)
        z = np.load(os.path.join(out, f"{k}_pts.npz"))
        lay = J.part_layout(z["pts"].astype(float))
        np.save(os.path.join(out, f"{k}_islands.npy"), lay.labels.astype(np.int32))
        with open(os.path.join(out, f"{k}_parts.json"), "w") as f:
            json.dump({"layout": lay.to_json(), "seats": seats}, f)
        print(f"{k}: parts {lay.n_parts} laid_flat={lay.laid_flat} types "
              f"{[(t['type'], t['count']) for t in lay.types]} seats {seats} {time.time() - t:.0f}s", flush=True)


def stage_sheets(a):
    out = C.ensure(os.path.join(a.out, "sheets"))
    comps = B.comparisons()
    random.Random(20261021).shuffle(comps)  # blind_complex.stage_sheets: the same C ids
    keep = []
    banks, rd = {}, B.readings()
    for i, c in enumerate(comps):
        c["id"] = f"C{i + 1:03d}"
        if c["stl"] in LAID_FLAT:
            B.sheet(a, c, os.path.join(out, f"{c['id']}.jpg"), banks, rd)
            keep.append(c)
    with open(os.path.join(a.out, "key.json"), "w") as f:  # labels: not read while judging
        json.dump(keep, f, indent=1)
    print(len(keep), "sheets")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["render", "sheets", "shuffle", "record", "join"])
    ap.add_argument("--data", default=os.environ.get("JUDGE_DATA", "data"))
    ap.add_argument("--out", default=os.environ.get("JUDGE_OUT", "judge_out"))
    ap.add_argument("--blind", default="")
    ap.add_argument("--mapping", default="")
    ap.add_argument("--scores", default="")
    ap.add_argument("--name", default="judgments_laidflat.json")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    {"render": stage_render, "sheets": stage_sheets, "shuffle": B.stage_shuffle, "record": B.stage_record,
     "join": B.stage_join}[a.stage](a)


if __name__ == "__main__":
    main()
