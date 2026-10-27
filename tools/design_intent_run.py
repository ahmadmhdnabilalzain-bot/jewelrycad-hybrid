"""Design intent from a photo's reading and its cached Tripo sketch (tracks F + H, #293 / #295): 0 credits.

usage: uv run python tools/design_intent_run.py --key W2 --readings readings.json [--glb W2.glb | --fit W2.fit.json]
                                               [--photo W2.jpg]
                                               [--us 7] --out analysis/design_intent

The sketch goes through the job's own steps (job.load_glb → step_repair → step_canonicalise: the frame and the
scale every job uses), then engine/cad/fit.py measures it and engine/cad/intent.py designs the piece. Without
--glb the intent is the reading's alone (no sketch). Writes <out>/<key>.intent.json (the intent, its report and
expectations) and <out>/<key>.fit.json (what the sketch gave); --mesh-out keeps the canonical sketch.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine")]
warnings.filterwarnings("ignore", category=RuntimeWarning)

import design_spec as D  # noqa: E402
from cad import fit as F  # noqa: E402
from cad import intent as I  # noqa: E402
from cad.types import Ref  # noqa: E402


def sketch(glb: str, spec, id_mm: float, mesh_out: str | None = None):
    import job
    import trimesh
    if glb.endswith((".ply", ".stl")):  # already canonical (a --mesh-out of an earlier run)
        return trimesh.load(glb, force="mesh"), {"from": glb}
    m = job.load_glb(glb)
    m, rep_r = job.step_repair(m, None)
    m, rep_c = job.step_canonicalise(m, id_mm, spec)
    if mesh_out:
        m.export(mesh_out)
    return m, {"repair": {k: v for k, v in rep_r.items() if not isinstance(v, (list, dict))}, "canonicalise": rep_c}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--readings", default=str(ROOT / "analysis" / "understanding" / "readings.json"))
    ap.add_argument("--glb")
    ap.add_argument("--fit", help="a stored <key>.fit.json in place of --glb: what the sketch gave, re-designed")
    ap.add_argument("--photo")
    ap.add_argument("--us", type=float, default=7.0)
    ap.add_argument("--karat", type=int, default=18)
    ap.add_argument("--out", default=str(ROOT / "analysis" / "design_intent"))
    ap.add_argument("--mesh-out")
    a = ap.parse_args()
    spec = D.from_dict(json.loads(Path(a.readings).read_text())["readings"][a.key]["spec"])
    id_mm = 11.63 + 0.8128 * a.us
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t = time.time()
    f, prep = None, {}
    if a.glb:
        mesh, prep = sketch(a.glb, spec, id_mm, a.mesh_out)
        bore = (prep.get("canonicalise") or {}).get("id_after_scale_mm") or id_mm
        f = F.fit(Ref(spec=spec, mesh=mesh, photo=a.photo, id_mm=float(bore)))
        (out / f"{a.key}.fit.json").write_text(json.dumps({"prep": prep, "fit": f.to_dict()}, indent=1))
    elif a.fit:  # the sketch's measurements kept from an earlier run (the sketch itself need not be at hand)
        f = F.Fit.from_dict(json.loads(Path(a.fit).read_text())["fit"])
    it = I.design_intent(spec, f, id_mm=id_mm, karat=a.karat)
    d = it.to_dict()
    d["inputs"] = {"key": a.key, "glb": Path(a.glb).name if a.glb else None,
                   "fit": Path(a.fit).name if a.fit and not a.glb else None,
                   "photo": Path(a.photo).name if a.photo else None, "us": a.us,
                   "sketch_used": f is not None, "seconds": round(time.time() - t, 1)}
    (out / f"{a.key}.intent.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
    print(f"{a.key}: {len(it.elements)} elements, {len(it.stones)} stones, expect {it.expect}, {time.time() - t:.0f}s")
    for r in it.report:
        print(f"  {r['element']}: {r['intent']}")


if __name__ == "__main__":
    main()
