"""The founder's samples through the job's full-CAD path (#288): 0 Tripo credits (recorded readings and intents).

usage: uv run python tools/cad_samples.py --inputs DIR --out DIR [--keys H1,W2] [--preset preview]

DIR holds each sample's photo (H*.input.png from the phase0b-tripo-pre release, W*_photo.jpg and W*.job_report.json
from demo-web-v1: the W readings are those jobs' recorded DesignSpecs). The intents are
analysis/design_intent/<key>.intent.json. Each job goes to <out>/<key>/ (STL, 3DM, spec sheet, renders with and
without stones, job_report.json); <out>/<key>_sheet.jpg puts the photo beside the CAD renders.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine")]
import preprocess  # noqa: E402

KEYS = ("H1", "H2", "H3", "H6", "W1", "W2", "W3")


def photo_of(inputs: Path, key: str) -> Path:
    """The customer's original photo first (full resolution: H2's and H3's are 2600 px where the Tripo input is
    a 420-730 px crop), else the Tripo input."""
    originals = sorted(inputs.glob(f"{key}_photo.*"))
    for p in originals + [inputs / f"{key}.input.png", inputs / f"{key}.jpg"]:
        if p.exists():
            return p
    raise FileNotFoundError(f"no photo for {key} in {inputs}")


def reading_of(inputs: Path, key: str) -> dict:
    rep = inputs / f"{key}.job_report.json"
    if rep.exists():  # a demo job's recorded reading
        und = next(s for s in json.loads(rep.read_text())["steps"] if s["step"] == "understand")
        return {key: {"spec": und["report"]["spec"]}}
    return json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]


def sheet(job_dir: Path, photo: Path, out: Path):
    """The photo, then the CAD renders with stones, then the metal alone (hero and the next two views)."""
    from PIL import Image, ImageDraw
    S = 560
    tiles = [("photo", preprocess.open_photo(photo).convert("RGB"))]
    for sub, tag in (("renders/with_stones", "CAD, stones"), ("renders/metal_only", "CAD, metal")):
        for p in sorted((job_dir / sub).glob("render_0*.png"))[:3]:
            tiles.append((f"{tag} {p.stem[-2:]}", Image.open(p).convert("RGB")))
    W = Image.new("RGB", (S * min(len(tiles), 4), (S + 30) * ((len(tiles) + 3) // 4)), "white")
    d = ImageDraw.Draw(W)
    for i, (label, im) in enumerate(tiles):
        im.thumbnail((S, S))
        x, y = S * (i % 4), (S + 30) * (i // 4)
        W.paste(im, (x + (S - im.width) // 2, y + 30 + (S - im.height) // 2))
        d.text((x + 8, y + 8), label, fill="black")
    W.save(out, quality=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--keys", default=",".join(KEYS))
    ap.add_argument("--judge", default="session", help="photo-vs-CAD judge: session | anthropic | none")
    ap.add_argument("--preset", default="preview", help="render preset (JOB_RENDER_PRESET): preview | final")
    a = ap.parse_args()
    os.environ.setdefault("JOB_RENDER_PRESET", a.preset)
    import job
    import understand as U
    inputs, out = Path(a.inputs), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for key in a.keys.split(","):
        t = time.time()
        photo = photo_of(inputs, key)
        intent = ROOT / "analysis" / "design_intent" / f"{key}.intent.json"
        jd = out / key
        glb = inputs / f"{key}.glb"  # the cached Tripo sketch (0 credits): designed live from it, as the judge saw
        try:
            job.run_job(photo, {"id_mm": json.loads(intent.read_text())["id_mm"]}, 18, "recommended", "cz", jd,
                        spec_key=key, understand_provider=U.RecordedProvider(reading_of(inputs, key)),
                        design=key, cad=True, intent=None if glb.exists() else intent,
                        glb=[glb] if glb.exists() else None, judge=a.judge)
        except Exception as e:  # recorded in the job's report; the next sample still runs
            print(f"[samples] {key}: {type(e).__name__}: {e}", file=sys.stderr)
        r = json.loads((jd / "job_report.json").read_text())
        summary[key] = {"status": r.get("status"), "construction": r.get("construction"),
                        "compare": [s.get("report") for s in r["steps"] if s["step"].startswith("compare_")][-1:],
                        "escalation": r.get("cad_escalation"), "error": r.get("error"),
                        "output": {k: (r.get("output") or {}).get(k) for k in ("solid", "volume_mm3", "grams",
                                                                                "castability", "faces")},
                        "steps": [(s["step"], s["status"], s["verdict"], s.get("seconds")) for s in r["steps"]],
                        "seconds": round(time.time() - t)}
        if (jd / "renders").exists():
            sheet(jd, photo, out / f"{key}_sheet.jpg")
        (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
        print(f"[samples] {key}: {summary[key]['status']} {summary[key]['construction']} in {summary[key]['seconds']} s",
              file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
