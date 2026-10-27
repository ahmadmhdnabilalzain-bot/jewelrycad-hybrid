"""The track G quality gate (engine/cad/quality.py) on the samples' full-CAD builds, the way the job runs it: the
intent designed from the reading (and the sketch's stored fit when there is one), built by cad.plan, castability,
then job.step_quality. 0 Tripo credits.

    uv run python tools/quality_gate_samples.py --inputs DIR [--keys W3,H1] [--override head_height=low] [--json out]

DIR holds <key>.job_report.json for the W samples (their recorded readings); H readings come from
analysis/understanding/readings.json and their fits from analysis/design_intent/<key>.fit.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]


def main(argv=None):
    import cad_samples as CS
    import design_spec as D
    import job
    from cad import fit as F
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--keys", default="W3,H1")
    ap.add_argument("--override", action="append", default=[], help="an intent correction, key=value")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    overrides = dict(o.split("=", 1) for o in a.override) or None
    out, failed = {}, False
    for key in a.keys.split(","):
        spec = D.from_dict(CS.reading_of(Path(a.inputs), key)[key]["spec"])
        fj = ROOT / "analysis" / "design_intent" / f"{key}.fit.json"
        fit = F.Fit.from_dict(json.loads(fj.read_text())["fit"]) if fj.exists() else None
        with tempfile.TemporaryDirectory() as tmp:
            d, _ = job.step_cad_intent(spec, fit, 17.32, "18k", Path(tmp), overrides=overrides)
        d = job.colour_stones(d, spec, "cz")
        (mesh, gems, _rows), build = job.step_cad_build(d, "18k", None)
        cast, _ = job.step_castability(mesh)
        q, _ = job.step_quality(mesh, gems, "18k", {"cad_mesh": mesh, "expected_stones": len(d["stones"])}, cast)
        stones = q.get("checks", {}).get("stones", {})
        bad = [r for r in stones.get("rows", []) if r.get("problems")]
        out[key] = {"verdict": q.get("verdict"), "bodies": build["bodies"], "stones": len(gems),
                    "castability": cast.get("verdict"),
                    "checks": {k: v.get("pass") for k, v in (q.get("checks") or {}).items()},
                    "stone_problems": [f"{r['stone']} {r['shape']} {r['size_mm']} {r['setting']}: {r['problems']}"
                                       for r in bad][:12],
                    "rejects": (q.get("rejects") or [])[:12]}
        failed |= q.get("verdict") not in ("pass", "warn")
        print(key, json.dumps(out[key], default=str)[:1500], flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=str))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
