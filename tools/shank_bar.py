"""Track C pass bar (#290): every shank style x profile measured with the engine's own tools.

    C1 size: shank.measure_id within +-0.05 at US 5, 7, 9, 12   C2 one watertight body at every size
    C3 section T >= 1.0 (radial, every 10 deg where metal is)  C5 finish_metrics.house_level (castability not FAIL)
(C4, the designer sections, and C7, the cad.types contract, are in engine/cad/test_shanks.py; C6 is W1's judge round.)

usage: uv run python -P tools/shank_bar.py [--out analysis/shanks] [--chord 0.01] [--only plain,eye]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine" / "cad"), str(ROOT / "engine")]
import castability as CA  # noqa: E402
import finish_metrics as FM  # noqa: E402
import shank as S  # noqa: E402
import shanks as C  # noqa: E402

warnings.filterwarnings("ignore", message=".*outside designer range.*")
SIZES = (5, 7, 9, 12)
CASES = {  # name: (style, ShankParams kwargs)
    "plain flat": ("plain", {}),
    "plain d": ("plain", {"profile": "d"}),
    "plain knife": ("plain", {"profile": "knife"}),
    "plain comfort": ("plain", {"profile": "comfort", "thickness_bottom": 1.6, "thickness_top": 2.0}),
    "plain taper": ("plain", {"width_bottom": 2.0, "thickness_bottom": 1.7, "width_top": 3.6, "thickness_top": 2.3}),
    "plain pave": ("plain", {"family": "pave", "pave_mm": 1.3, "width_top": 2.2}),
    "open": ("open", {"head_gap_deg": 60}),
    "split": ("split", {}),
    "bypass": ("bypass", {"family": "thin"}),
    "crossover": ("crossover", {"family": "thin"}),
    "spiral": ("spiral", {"family": "thin", "turns": 2}),
    "multirow": ("multirow", {"family": "thin", "rows": 3}),
    "twist (H6)": ("twist", {"family": "pave", "twist_mm": 1.2}),
    "eye (H2)": ("eye", {"family": "thin", "eye_open": 3.4}),
    "cuff": ("cuff", {"family": "wide"}),
}


def min_t(m, bore_r, cuff=False):
    """The thinnest radial section over the angles where there is metal (10 deg steps; cuffs: skipped, oval)."""
    import trimesh
    if cuff:
        return None
    out = []
    for a in np.radians(np.arange(0, 360, 10)):
        u = np.array([-math.sin(a), math.cos(a), 0.0])
        segs = trimesh.intersections.mesh_plane(m, np.array([math.cos(a), math.sin(a), 0.0]), [0, 0, 0])
        P = segs.reshape(-1, 3)
        P = P[P @ u > 0]
        if len(P):
            out.append((P @ u).max() - bore_r)
    return float(min(out)) if out else None


def run(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    prev = out / "bar.json"
    res = json.loads(prev.read_text()) if a.only and prev.exists() else {}  # --only adds to the last table
    for name, (style, kw) in CASES.items():
        if a.only and not any(name.startswith(k) for k in a.only.split(",")):
            continue
        row = {"sizes": {}}
        t0 = time.time()
        for us in SIZES if style != "cuff" else (None,):
            idm = S.ring_size_to_id(us=us) if us else 50.8
            part = C.build(C.ShankParams(style, idm, **kw))[0]
            cat = "cuff" if style == "cuff" else "ring"
            m = C.to_mesh(part.shape, chord=a.chord, bore_r=None if cat == "cuff" else idm / 2)
            size = C.measure(m, cat)
            row["sizes"][us or "cuff 50.8"] = {"id_mm": round(size, 4), "err": round(size - idm, 4),
                                               "bodies": len(S.solid_bodies(m)), "watertight": bool(m.is_watertight)}
            if us in (7, None):
                row["min_t"] = min_t(m, idm / 2, cat == "cuff")
                fm = FM.measure(m, ring=cat == "ring", parts=("surface", "caps"))
                rep, _ = CA.analyse(m.triangles, kind=cat if cat == "ring" else "bangle", scale=1.0)
                hl = FM.house_level(fm, castability=rep["verdict"])
                row["finish"] = {k: v["value"] for k, v in hl["metrics"].items()}
                row["house_level"] = hl["passed"]
                row["failing"] = hl["failing"]
                row["castability"] = rep["verdict"]
                row["faces"] = int(len(m.faces))
        errs = [abs(v["err"]) for v in row["sizes"].values()]
        row["C1"] = max(errs) <= 0.05
        row["C2"] = all(v["bodies"] == 1 and v["watertight"] for v in row["sizes"].values())
        row["C3"] = row["min_t"] is None or row["min_t"] >= 1.0 - 1e-3
        row["C5"] = row["house_level"]
        row["seconds"] = round(time.time() - t0)
        res[name] = row
        print(f"{name:14s} C1 {max(errs):.4f} C2 {row['C2']} C3 {row['min_t']} C5 {row['house_level']} "
              f"{row['failing']} cast {row['castability']} {row['seconds']} s", flush=True)
        (out / "bar.json").write_text(json.dumps(res, indent=1, default=str))
    lines = ["| style | C1 worst ID err (US 5/7/9/12) | C2 one body | C3 min T | C5 house_level | castability |",
             "|---|---|---|---|---|---|"]
    for name, r in sorted(res.items(), key=lambda kv: list(CASES).index(kv[0])):
        e = max(abs(v["err"]) for v in r["sizes"].values())
        t = "—" if r["min_t"] is None else f"{r['min_t']:.3f}"
        lines.append(f"| {name} | {e:.4f} {'✅' if r['C1'] else '❌'} | {'✅' if r['C2'] else '❌'} | {t} "
                     f"{'✅' if r['C3'] else '❌'} | {'✅' if r['C5'] else '❌ ' + ', '.join(r['failing'])} | "
                     f"{r['castability']} |")
    (out / "bar.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "analysis" / "shanks"))
    ap.add_argument("--chord", type=float, default=0.01)
    ap.add_argument("--only", default="")
    run(ap.parse_args())
