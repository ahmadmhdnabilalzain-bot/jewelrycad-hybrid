"""The photo-vs-CAD rounds of the samples without the rest of the job (engine/cad/compare.py): build, render beside
the photo, judge, correct, rebuild. 0 Tripo credits (recorded readings and intents).

usage:
  uv run python tools/cad_compare.py run --inputs DIR --out DIR [--keys W1,H3]
      each sample's rounds; a round the judge has not answered stops with <out>/<key>/compare/request.json
  uv run python tools/cad_compare.py record KEY SHEET_SHA ANSWERS.json --request REQUEST.json [--judge-id ID]
      a JUDGING session's answers for one sheet into analysis/compare/answers.json (then `run` again). Rule R2: the
      judging session is not the one that built the ring; the request's builder_id is checked against the judge id
      (default: this session's id) and the same id is refused
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]


def run(a):
    import cad_samples as CS
    import job
    import understand as U
    out = Path(a.out)
    summary = {}
    for key in a.keys.split(","):
        jd = out / key
        jd.mkdir(parents=True, exist_ok=True)
        photo = CS.photo_of(Path(a.inputs), key)
        intent = ROOT / "analysis" / "design_intent" / f"{key}.intent.json"
        d = json.loads(intent.read_text())
        spec = U.understand(photo, key=key, provider=U.RecordedProvider(CS.reading_of(Path(a.inputs), key)))
        steps = job.Steps()
        colour = spec.metal.colour if spec.metal.colour in job.GOLD_COLOURS else "yellow"
        glb = Path(a.inputs) / f"{key}.glb"  # the cached Tripo sketch (0 credits): designed live from it, as a job
        mesh = job.load_glb(glb) if glb.exists() else None
        (pre, mask), _ = job.step_preprocess(photo, jd)  # the piece on a clean background at its own pixels
        det, _ = job.step_photo_detail(pre, mask, spec, d["id_mm"])
        steps.records.append({"step": "photo_detail", "status": "ok", "verdict": det["verdict"], "report": det})
        job.cad_geometry(steps, lambda n, m: m, mesh, spec, None, f"{d['karat']}k", True, d["id_mm"], pre, jd,
                         None if mesh is not None else intent, a.judge, key, colour)
        rounds = [r for r in steps.records if r["step"].startswith("compare_")]
        last = rounds[-1] if rounds else None
        summary[key] = {"steps": [(r["step"], r["status"], r["verdict"]) for r in steps.records],
                        "records": steps.records,
                        "last": last and {k: last.get("report") for k in ("report",)}["report"]}
        print(f"[compare] {key}: " + ", ".join(f"{s}:{st}/{v}" for s, st, v in summary[key]["steps"]), flush=True)
    (out / "compare_summary.json").write_text(json.dumps(summary, indent=1, default=str))


def record(a):
    from cad import compare as C
    ans = json.loads(Path(a.answers).read_text())
    for side in ("photo", "cad"):
        missing = set(C.QUESTIONS) - set(ans.get(side) or {})
        if missing:
            raise SystemExit(f"{side}: no answer for {sorted(missing)}")
    req = json.loads(Path(a.request).read_text()) if a.request else {}
    builder = a.builder_id or req.get("builder_id")
    if not builder:
        raise SystemExit("no builder id: pass --request (compare/request.json) or --builder-id")
    judge_id = a.judge_id or C.session_id()
    try:
        C.SessionProvider.record(a.key, a.sha, ans, judge_id=judge_id, judge="session", builder_id=builder)
    except ValueError as e:
        raise SystemExit(str(e))
    print(f"recorded {a.key} {a.sha}: mismatches {C.mismatches(ans)}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--inputs", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--keys", default="H1,H2,H3,H6,W1,W2,W3")
    r.add_argument("--judge", default="session")
    w = sub.add_parser("record")
    w.add_argument("key")
    w.add_argument("sha")
    w.add_argument("answers")
    w.add_argument("--request", help="the job's compare/request.json (carries the building session's id)")
    w.add_argument("--builder-id")
    w.add_argument("--judge-id", help="the judging session's id (default: this session)")
    a = ap.parse_args()
    run(a) if a.cmd == "run" else record(a)


if __name__ == "__main__":
    main()
