"""The design-content check on the 7 CAD samples (H1 H2 H3 H6 W1 W2 W3), built the way the job builds them: the
intent designed from the recorded reading (and the sketch's stored fit), cad.plan, then cad.content.check with the
reading and, where the release holds it, the Tripo sketch (0 credits: cached files). The same path as
tools/quality_gate_samples.py; no castability (the content check does not need it).

    uv run python -P analysis/content/samples.py --inputs DIR [--keys H1,W3] --out rows.jsonl

DIR: the samples' inputs as tools/cad_samples.py takes them (W*.job_report.json, photos) plus <key>.glb sketches
(phase0b-tripo-pre: H*.glb; demo-web-v1 W*_job.zip: tripo/tripo.glb, none for W2).
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]


def main(argv=None):
    import cad_samples as CS
    import design_spec as D
    import job
    from cad import content as C
    from cad import fit as F
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--keys", default=",".join(CS.KEYS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    inputs = Path(a.inputs)
    for key in a.keys.split(","):
        t = time.time()
        raw = CS.reading_of(inputs, key)[key]["spec"]
        spec = D.from_dict(raw)
        fj = ROOT / "analysis" / "design_intent" / f"{key}.fit.json"
        fit = F.Fit.from_dict(json.loads(fj.read_text())["fit"]) if fj.exists() else None
        with tempfile.TemporaryDirectory() as tmp:
            d, _ = job.step_cad_intent(spec, fit, 17.32, "18k", Path(tmp))
        d = job.colour_stones(d, spec, "cz")
        (mesh, gems, _rows), build = job.step_cad_build(d, "18k", None)
        glb = inputs / f"{key}.glb"
        sketch = job.load_glb(glb) if glb.exists() else None
        rep = C.check(mesh, gems, raw, sketch=sketch)
        row = {"key": key, "pass": rep["pass"], "grades": rep["grades"], "failing": rep["failing"],
               "measured": rep["measured"], "needs": rep["needs"], "stones_placed": len(gems),
               "intent_stones": len(d.get("stones") or []), "built": build.get("report"),
               "sketch": glb.name if sketch is not None else None, "seconds": round(time.time() - t, 1)}
        with open(a.out, "a") as f:
            f.write(json.dumps(row, default=str) + "\n")
        print(key, json.dumps({k: row[k] for k in ("pass", "grades", "failing", "measured", "stones_placed")},
                              default=str), flush=True)


if __name__ == "__main__":
    main()
