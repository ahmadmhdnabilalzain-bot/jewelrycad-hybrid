"""Calibration of the pavé seat floor check on rings and sculpted pieces (#78 item 2): judge.pave_seat_layout and
judge.compare_pave_seats, against known answers.

Three sets, every one with a known answer and none from the blind holdout:
  synth     engine/synth.py cases of analysis/synth/plan.json (no planted defect), built here: the true stones
            and settings are the ground-truth DesignSpec. Every pavé, halo and cluster case, plus 3 of every other
            block mix (negatives: plain, engraved, lattice, pierced, bezel, prong, tension).
  designer  the training designer STLs (release training-data-v1, training_originals.zip): the seat counts the
            pair analysts measured (analysis/understanding/truth.json stone_count_stl) and the recorded blind
            readings (analysis/understanding/readings_r2.json), which is what the judge compares against.
  tripo     the repaired raw Tripo meshes of the complex benchmark (release bench-complex-v1,
            bench_repaired_stl.zip) with their recorded readings (analysis/bench_complex/readings.json): image-to-3D
            makes pavé as bumps, never as cut seats, so a design read with a pavé field must come out DIFFERENT.

Each model is measured once (judge.SEAT_POINTS samples); the verdicts are then:
  matched     the model vs its own stones (synth truth, designer reading): must never be DIFFERENT
  tripo       the uncut Tripo mesh vs its reading: a pavé field read should be DIFFERENT
  crossed     each reading with >= PAVE_SEAT_MIN_READ seat-set stones vs every model whose truth has no seat-set
              stones: must not be MATCH

usage: uv run python analysis/judge_calibration/pave_seats.py measure --set synth|designer|tripo [--data DIR]
           [--only ID,ID] [--out analysis/judge_calibration/pave_seats.jsonl]
       uv run python analysis/judge_calibration/pave_seats.py report [--out ...jsonl] → pave_seats.json + a table
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import judge as J  # noqa: E402

OUT = ROOT / "analysis/judge_calibration/pave_seats.jsonl"
DESIGNER = {  # pair id → STL in training_originals.zip
    "panther": "03.stl", "rg154": "1 (154).stl", "rg158": "1 (158).stl", "rg168": "1 (168).stl",
    "rg173": "1 (173).stl", "rg180": "1 (180).stl", "rg188": "1 (188).stl", "rg190": "1 (190).stl",
    "rg193": "1 (193).stl", "rg230": "1 (230).stl", "ring008": "Ring008A1.stl", "ring021": "Ring021.stl",
    "rg112": "Rg112Nf.stl", "dragon": "dragon.stl", "scrollband": "drnGNf.stl", "pavedome": "a1.stl",
    "glbr0013": "GLBR-0013.stl", "glbr0020": "GLBR-0020.stl", "glbr0031": "GLBR-0031.stl",
    "gpd0006": "GPD-0006.stl", "neck10010": "12#10010P.stl",
}
PAVEDOME_HOLES = 57  # analysis/pairs/pavedome.json: "about 55-60 visible holes"; truth.json has no count for it


def seat_set(stones) -> int:
    return sum(int(g.get("count") or 0) for g in stones if str(g.get("setting", "")).lower() in J.PAVE_SEAT_SETTINGS)


def measure(mesh: trimesh.Trimesh) -> dict:
    pts, _ = J.sample_surface(mesh, J.SEAT_POINTS)
    return J.pave_seat_layout(pts)


def synth_cases(only=None):
    import synth as S
    plan = json.loads((ROOT / "analysis/synth/plan.json").read_text())
    groups: dict = {}
    for c in plan["cases"]:
        if not c.get("defect"):
            groups.setdefault((c["piece"], c.get("head"), c.get("pave")), []).append(c)
    for (piece, head, pave), cs in sorted(groups.items(), key=str):
        for c in cs if pave or head in ("head.halo", "head.cluster") else cs[:3]:
            if only and c["id"] not in only:
                continue
            b = S.build_case(c)
            m = b.metal.to_mesh()
            yield c["id"], trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False), {
                "blocks": c["blocks"], "stones": b.spec.get("stones", []),
                "truth_seat_set": seat_set(b.spec.get("stones", []))}


def designer_cases(data: Path, only=None):
    truth = json.loads((ROOT / "analysis/understanding/truth.json").read_text())["pairs"]
    reads = json.loads((ROOT / "analysis/understanding/readings_r2.json").read_text())["readings"]
    for pid, stl in DESIGNER.items():
        if only and pid not in only:
            continue
        t = truth.get(pid, {})
        sp = reads.get(pid, {}).get("spec", {})
        yield pid, trimesh.load(data / stl, force="mesh"), {
            "stones": sp.get("stones", []), "truth_stones": t.get("stone_count_stl"),
            "truth_settings": t.get("setting_types", []),
            "truth_seat_set": PAVEDOME_HOLES if pid == "pavedome" else None}


def tripo_cases(data: Path, only=None):
    reads = json.loads((ROOT / "analysis/bench_complex/readings.json").read_text())
    reads = reads.get("readings", reads)
    for p in sorted(data.glob("CB*_repaired.stl")):
        cid = p.name.split("_")[0]
        if only and cid not in only:
            continue
        sp = reads.get(cid, {}).get("design_spec", {})
        yield cid, trimesh.load(p, force="mesh"), {"stones": sp.get("stones", []), "uncut": True}


def cmd_measure(a):
    only = set(a.only.split(",")) if a.only else None
    gen = {"synth": lambda: synth_cases(only), "designer": lambda: designer_cases(Path(a.data), only),
           "tripo": lambda: tripo_cases(Path(a.data), only)}[a.set]()
    with open(a.out, "a") as f:
        for cid, mesh, meta in gen:
            t = time.time()
            lay = measure(mesh)
            row = {"set": a.set, "id": cid, **meta, "extent_mm": np.round(np.ptp(mesh.vertices, 0), 2).tolist(),
                   "layout": lay, "seconds": round(time.time() - t, 1)}
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(cid, lay.get("count"), lay.get("field"), seat_set(meta["stones"]), flush=True)


def cmd_report(a):
    rows = {}
    for line in open(a.out):
        r = json.loads(line)
        rows[(r["set"], r["id"])] = r  # the last measurement of a model wins
    rows = list(rows.values())
    out = {"thresholds": {k: getattr(J, k) for k in ("PIT_PX_MM", "PIT_DETREND_MM", "PIT_DEPTH_MM",
                                                     "PIT_DYNAMIC_MM", "PIT_D_RANGE_MM", "PIT_MAX_ELONG",
                                                     "PIT_MIN_SOLIDITY", "PAVE_SEAT_SETTINGS",
                                                     "PAVE_SEAT_MIN_READ", "PAVE_SEAT_FLOOR")},
           "matched": [], "tripo": [], "crossed": {}}
    for r in sorted(rows, key=lambda r: (r["set"], r["id"])):
        fm = J.compare_pave_seats(r["layout"], r["stones"])
        rec = {"set": r["set"], "id": r["id"], "measured": r["layout"].get("count"), "field": r["layout"].get("field"),
               "read_seat_set": seat_set(r["stones"]), "truth_seat_set": r.get("truth_seat_set"),
               "verdict": fm.verdict if fm else None}
        out["tripo" if r.get("uncut") else "matched"].append(rec)
    negatives = [r for r in rows if not r.get("uncut") and (
        (r["set"] == "synth" and r["truth_seat_set"] == 0)
        or (r["set"] == "designer" and not (set(r.get("truth_settings") or []) & {"pave", "channel", "flush"})))]
    readers = [r for r in rows if not r.get("uncut") and seat_set(r["stones"]) >= J.PAVE_SEAT_MIN_READ]
    tally = {J.MATCH: 0, J.PARTIAL: 0, J.DIFFERENT: 0}
    worst = []
    for rd in readers:
        for ng in negatives:
            if ng["id"] == rd["id"]:
                continue
            v = J.compare_pave_seats(ng["layout"], rd["stones"]).verdict
            tally[v] += 1
            if v == J.MATCH:
                worst.append(f"{ng['id']} ({ng['layout']['count']} pits) vs {rd['id']} ({seat_set(rd['stones'])} read)")
    out["crossed"] = {"pairs": sum(tally.values()), **tally, "match_examples": worst[:20]}
    m = [x for x in out["matched"] if x["verdict"]]
    out["summary"] = {
        "matched_checked": len(m), "matched_different": sum(x["verdict"] == J.DIFFERENT for x in m),
        "matched_match": sum(x["verdict"] == J.MATCH for x in m),
        "tripo_checked": sum(1 for x in out["tripo"] if x["verdict"]),
        "tripo_different": sum(x["verdict"] == J.DIFFERENT for x in out["tripo"])}
    Path(a.out).with_suffix(".json").write_text(json.dumps(out, indent=1) + "\n")
    print("| set | model | seat-set stones (truth / read) | seat pits measured | verdict vs its reading |")
    print("|---|---|---|---|---|")
    for x in out["matched"] + out["tripo"]:
        if x["read_seat_set"] or x["truth_seat_set"]:
            print(f"| {x['set']} | {x['id']} | {x['truth_seat_set'] if x['truth_seat_set'] is not None else '–'} / "
                  f"{x['read_seat_set']} | {x['measured']} ({x['field']}) | {x['verdict'] or 'n/a (< 6 read)'} |")
    print(json.dumps(out["summary"]), json.dumps({k: v for k, v in out["crossed"].items() if k != "match_examples"}))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure")
    m.add_argument("--set", required=True, choices=("synth", "designer", "tripo"))
    m.add_argument("--data", default=".")
    m.add_argument("--only")
    m.add_argument("--out", default=str(OUT))
    r = sub.add_parser("report")
    r.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    {"measure": cmd_measure, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
