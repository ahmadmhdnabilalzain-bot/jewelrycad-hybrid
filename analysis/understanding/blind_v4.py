"""Phase 2 exit, blind rounds v4 and v5 (#98): fresh synthetic pieces with exact truth, read under rubric v4, scored once.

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
Round v6 (rubric v6, #173) draws only pieces with a pavé field (`--round 6`, ids X01 …) and adds count_gt20 to
the summary: fields above 20 within ±20 %.
Round v5 (rubric v5) adds `--round 5` to both stages: files readings_v5.json, results_v5.json, blind_v5_cases.json,
case ids W01 …, and a fresh seed. `score --round 4 --dry` re-scores v4 under the current rules without writing.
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

ROUND = {4: "V", 5: "W", 6: "X"}
PAVE_ONLY = {6}  # round v6 (#173) scores the counted pavé grid: only pieces with a pavé field are drawn  # case-id prefix per round, so ids of different rounds never collide


def paths(rnd: int) -> tuple[Path, Path, Path]:
    """(readings, results, sealed cases) of a round."""
    return HERE / f"readings_v{rnd}.json", HERE / f"results_v{rnd}.json", HERE / f"blind_v{rnd}_cases.json"


READINGS, RESULTS, CASES = paths(4)
# three-quarter, front, top: a customer photo is one view; the round gives the reader the three a catalogue shows
VIEWS = [(35.0, 22.0, 0.0), (0.0, 0.0, 0.0), (0.0, 80.0, 0.0)]


def count_tol(truth: int) -> int:
    """Same tolerance as analysis/understanding/calibrate.py (PLAN Phase 2 exit)."""
    return 0 if truth <= 5 else max(1, round(0.1 * truth)) if truth <= 20 else round(0.2 * truth)


def draw_cases(n: int, seed: int, prefix: str = "V") -> list[dict]:
    """Stratified over the stone-bearing blocks (every head, then pavé), the rest of the config random."""
    rng = np.random.default_rng(seed)
    used = {c["seed"] for c in json.loads((ROOT / "analysis" / "synth" / "plan.json").read_text())["cases"]}
    for r in ROUND:  # nor a case of an earlier blind round
        if paths(r)[2].exists():
            used |= {c["seed"] for c in json.loads(paths(r)[2].read_text())["cases"]}
    pave_only = prefix in {ROUND[r] for r in PAVE_ONLY}
    space = [c for c in synth.valid_configs() if (c.get("pave") if pave_only else c.get("head") or c.get("pave"))]
    key_of = (lambda c: (c["piece"], c.get("head"), c["pave"])) if pave_only else (lambda c: c.get("head") or c.get("pave"))
    strata = sorted({key_of(c) for c in space}, key=str)
    cases, i = [], 0
    while len(cases) < n:
        key = strata[i % len(strata)]
        cands = [c for c in space if key_of(c) == key]
        cfg = cands[int(rng.integers(len(cands)))]
        s = int(rng.integers(2**31))
        if s in used:
            continue
        cases.append({**cfg, "id": "", "seed": s, "defect": None, "blocks": synth.config_blocks(cfg)})
        i += 1
    order = rng.permutation(len(cases))  # shuffle, so the id says nothing about the stratum
    cases = [cases[j] for j in order]
    for k, c in enumerate(cases):
        c["id"] = f"{prefix}{k + 1:02d}"
    return cases


def prepare(n: int, seed: int, out: Path, rnd: int = 4) -> None:
    from PIL import Image
    import judge as J
    import seats as S
    import trimesh
    meta = synth.load_blocks()
    out.mkdir(parents=True, exist_ok=True)
    (out / "sealed").mkdir(exist_ok=True)
    kept = []
    prefix = ROUND[rnd]
    for c in draw_cases(n + 8, seed, prefix):  # spares: a case whose build crashes is dropped, not shown
        if len(kept) == n:
            break
        try:
            b = synth.build_case(c, meta)
            tm = trimesh.util.concatenate([S.manifold_to_trimesh(b.metal)] + list(b.gems))
            imgs = J.render_mesh(tm, VIEWS, size=480, frame_R=b.frame_R, n_points=1_500_000)
        except Exception:  # noqa: BLE001 - no traceback printed: it could name the blocks
            continue
        c["id"] = f"{prefix}{len(kept) + 1:02d}"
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


def score(cases_path: Path | None = None, rnd: int = 4, dry: bool = False) -> dict:
    readings_p, results_p, cases_p = paths(rnd)
    sealed = json.loads((cases_path or cases_p).read_text())
    readings = json.loads(readings_p.read_text())["readings"]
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
               "setting": pct("setting_ok", lambda r: r["has_stones"]),
               "count_gt20": pct("count_ok", lambda r: not r["count_scored"])}  # ±20 % (count_tol), #173
    out = {"protocol": __doc__.split("\n\n")[1], "rubric": U.RUBRIC_VERSION, "summary": summary, "rows": rows}
    if dry:
        return {"summary": summary, "misses": {k: {f: r[f] for f in ("blocks", "stones", "eye_count", "settings")}
                                               for k, r in rows.items() if not (r["count_ok"] and r["setting_ok"]
                                                                                 and r["piece_ok"])}}
    results_p.write_text(json.dumps(out, indent=1))
    cases_p.write_text(json.dumps(sealed, indent=1))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--n", type=int, default=24)
    p.add_argument("--seed", type=int, default=98)
    p.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--cases", type=Path, default=None)
    s.add_argument("--dry", action="store_true", help="print the summary and misses, write nothing")
    for q in (p, s):
        q.add_argument("--round", type=int, default=4, choices=sorted(ROUND))
    a = ap.parse_args(argv)
    if a.cmd == "prepare":
        prepare(a.n, a.seed, a.out, a.round)
    else:
        print(json.dumps(score(a.cases, a.round, a.dry), indent=1))


if __name__ == "__main__":
    main()
