"""Phase 2 exit, blind round v4 (#98): fresh synthetic pieces with exact truth, read under rubric v4, scored once.

Why synthetic: every one of the 29 training photos taught the rules (UNDERSTANDING_CALIBRATION.md §4), the holdout
truth is sealed (never download holdout_targets.zip) and bench-complex-v1 has no designer STLs. engine/synth.py
builds pieces from the engine's own building blocks, so the truth (piece, stone count, setting family per group) is
exact and nobody has seen these cases.

Protocol (the reader never sees a case's blocks, parameters or truth before its reading is committed):
  1. prepare  draws N fresh cases (new seeds, not in analysis/synth/plan.json), stratified over the stone-bearing
              blocks, renders 3 preview views per case to <out>/V01.png …, and writes the case list ONLY to
              <out>/sealed/cases.json. It prints ids and nothing else.
  2. The reader (a Claude session, ledger #35) reads the PNGs into analysis/understanding/readings_v4.json and
     commits it before step 3.
  3. score    rebuilds each case from the sealed list (truth is regenerated from its seed), scores with the Phase 2
              tolerances of calibrate.py, and writes analysis/understanding/results_v4.json. The sealed list is
              committed with the scores (analysis/understanding/blind_v4_cases.json) so anyone can reproduce them.

usage (from the repo root):
  uv run python analysis/understanding/blind_v4.py prepare --n 24 --seed 98 --out <scratch dir>
  uv run python analysis/understanding/blind_v4.py score --cases <scratch dir>/sealed/cases.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(HERE))
import synth  # noqa: E402
import understand as U  # noqa: E402

READINGS = HERE / "readings_v4.json"
RESULTS = HERE / "results_v4.json"
CASES = HERE / "blind_v4_cases.json"
# three-quarter, front, top: a customer photo is one view; the round gives the reader the three a catalogue shows
VIEWS = [(35.0, 22.0, 0.0), (0.0, 0.0, 0.0), (0.0, 80.0, 0.0)]


def count_tol(truth: int) -> int:
    """Same tolerance as analysis/understanding/calibrate.py (PLAN Phase 2 exit)."""
    return 0 if truth <= 5 else max(1, round(0.1 * truth)) if truth <= 20 else round(0.2 * truth)


def draw_cases(n: int, seed: int) -> list[dict]:
    """Stratified over the stone-bearing blocks (every head, then pavé), the rest of the config random."""
    rng = np.random.default_rng(seed)
    used = {c["seed"] for c in json.loads((ROOT / "analysis" / "synth" / "plan.json").read_text())["cases"]}
    space = [c for c in synth.valid_configs() if c.get("head") or c.get("pave")]
    strata = sorted({c.get("head") or c.get("pave") for c in space})
    cases, i = [], 0
    while len(cases) < n:
        key = strata[i % len(strata)]
        cands = [c for c in space if (c.get("head") or c.get("pave")) == key]
        cfg = cands[int(rng.integers(len(cands)))]
        s = int(rng.integers(2**31))
        if s in used:
            continue
        cases.append({**cfg, "id": "", "seed": s, "defect": None, "blocks": synth.config_blocks(cfg)})
        i += 1
    order = rng.permutation(len(cases))  # shuffle, so the id says nothing about the stratum
    cases = [cases[j] for j in order]
    for k, c in enumerate(cases):
        c["id"] = f"V{k + 1:02d}"
    return cases


def prepare(n: int, seed: int, out: Path) -> None:
    from PIL import Image
    import judge as J
    import seats as S
    import trimesh
    meta = synth.load_blocks()
    out.mkdir(parents=True, exist_ok=True)
    (out / "sealed").mkdir(exist_ok=True)
    kept = []
    for c in draw_cases(n + 8, seed):  # spares: a case whose build crashes is dropped, not shown
        if len(kept) == n:
            break
        try:
            b = synth.build_case(c, meta)
            tm = trimesh.util.concatenate([S.manifold_to_trimesh(b.metal)] + list(b.gems))
            imgs = J.render_mesh(tm, VIEWS, size=480, frame_R=b.frame_R, n_points=1_500_000)
        except Exception:  # noqa: BLE001 - no traceback printed: it could name the blocks
            continue
        c["id"] = f"V{len(kept) + 1:02d}"
        Image.fromarray(np.concatenate(imgs, axis=1)).save(out / f"{c['id']}.png")
        kept.append(c)
        print(c["id"], flush=True)
    (out / "sealed" / "cases.json").write_text(json.dumps({"seed": seed, "views": VIEWS, "cases": kept}, indent=1))


def _sets(spec: dict) -> set:
    return {g.get("setting") for g in spec.get("stones", [])} - {None}


def score_one(reading: dict, truth: dict) -> dict:
    rc = sum(int(g.get("count", 0)) for g in reading.get("stones", []))
    tc = sum(int(g.get("count", 0)) for g in truth.get("stones", []))
    sr, st = _sets(reading), _sets(truth)
    return {"piece_ok": reading.get("piece", {}).get("category") == truth["piece"]["category"],
            "type": [reading.get("piece", {}).get("type"), truth["piece"]["type"]],
            "stones": [rc, tc], "count_ok": abs(rc - tc) <= count_tol(tc), "count_scored": tc <= 20,
            "settings": [sorted(sr), sorted(st)], "setting_ok": sr == st, "has_stones": bool(st)}


def score(cases_path: Path) -> dict:
    sealed = json.loads(cases_path.read_text())
    readings = json.loads(READINGS.read_text())["readings"]
    meta = synth.load_blocks()
    rows = {}
    for c in sealed["cases"]:
        if c["id"] not in readings:
            continue
        b = synth.build_case(c, meta)
        raw = readings[c["id"]]["spec"]
        # scored as the engine sees it: parse_spec derives pavé counts from field_rel (rule 12, engine/stone_count.py)
        parsed = {"piece": raw["piece"], "stones": [{"count": g.count, "setting": g.setting}
                                                    for g in U.parse_spec(raw).stones]}
        rows[c["id"]] = {"blocks": c["blocks"], **score_one(parsed, b.spec),
                         "eye_count": sum(int(g.get("count", 0)) for g in raw.get("stones", []))}

    def pct(k, sel=lambda r: True):
        rs = [r for r in rows.values() if sel(r)]
        return {"ok": sum(r[k] for r in rs), "n": len(rs)}
    summary = {"piece": pct("piece_ok"),
               "count_le20": pct("count_ok", lambda r: r["count_scored"]),
               "setting": pct("setting_ok", lambda r: r["has_stones"])}
    out = {"protocol": __doc__.split("\n\n")[1], "summary": summary, "rows": rows}
    RESULTS.write_text(json.dumps(out, indent=1))
    CASES.write_text(json.dumps(sealed, indent=1))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--n", type=int, default=24)
    p.add_argument("--seed", type=int, default=98)
    p.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--cases", type=Path, default=CASES)
    a = ap.parse_args(argv)
    if a.cmd == "prepare":
        prepare(a.n, a.seed, a.out)
    else:
        print(json.dumps(score(a.cases), indent=1))


if __name__ == "__main__":
    main()
