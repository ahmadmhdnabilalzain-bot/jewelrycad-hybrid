"""Track M: a reading → cad.intent.design_intent → cad.plan.build → to_mesh, for the filigree rings (0 credits, no
sketch). Writes <out>/<key>.intent.json, <key>.build.json and <key>.stl.

    uv run python tools/track_m_build.py --key 011 --out OUT            (analysis/track_m/readings.json)
    uv run python tools/track_m_build.py --key sunflower --out OUT      (analysis/understanding/readings.json)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine")]

import design_spec as D  # noqa: E402
from cad import intent as I  # noqa: E402
from cad import plan as P  # noqa: E402

READINGS = (ROOT / "analysis" / "track_m" / "readings.json", ROOT / "analysis" / "understanding" / "readings.json")
ID_MM = {"011": 20.0, "sunflower": 18.93}   # the designer files' finger (A1 notes; pairs/sunflower.md)


def reading(key: str):
    for f in READINGS:
        r = json.loads(f.read_text())["readings"]
        if key in r:
            return D.from_dict(r[key]["spec"])
    raise KeyError(key)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--id", type=float)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    spec = reading(a.key)
    t = time.time()
    it = I.design_intent(spec, None, id_mm=a.id or ID_MM.get(a.key), karat=18)
    d = it.to_dict()
    (out / f"{a.key}.intent.json").write_text(json.dumps(d, indent=1))
    asm, rep = P.build(d)
    mesh = P.to_mesh(asm)
    mesh.export(out / f"{a.key}.stl")
    bodies = len(mesh.split(only_watertight=False))
    res = {"key": a.key, "archetype": d.get("archetype"), "elements": [e["template"] for e in d["elements"]],
           "report": rep["report"], "faces": len(mesh.faces), "watertight": bool(mesh.is_watertight),
           "bodies": bodies, "volume_mm3": round(float(mesh.volume), 2), "area_mm2": round(float(mesh.area), 1),
           "grams_18k": round(float(mesh.volume) * 15.5 / 1000, 2), "extents": [round(float(x), 2) for x in mesh.extents],
           "debris_mm3": asm.meta.get("debris_mm3"), "seconds": round(time.time() - t, 1)}
    (out / f"{a.key}.build.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "report"}, indent=1, default=str))


if __name__ == "__main__":
    main()
