"""#113 calibration: the main stone measured on the AI mesh vs the photo-ratio reading, against the designer truth.

For every training pair that has both a cached Tripo GLB (releases gate-meshes, complex-multiview: 0 credits) and a
designer stone size (analysis/understanding/truth.json), the ring job's own steps run up to the seat detector:
load_glb → repair → canonicalise at the designer's ID → job.step_seat_detect (seat_detect.detect with the
preprocessed photo, then recommend(seat_mm=…)). The main stone's width is scored three ways against the truth:
  read      recommend from the photo alone (what the job had before #113)
  measured  the width seat_detect measured on the mesh (None when nothing was found)
  used      what the job now uses (recommend keeps a measured width only within 0.5–2× of the photo's)

Truth: the largest designer stone for a centre, the smallest for any other main role (calibrate.py's rule).

usage:
  uv run python tools/seat_width_calibration.py one DESIGN --glb-dir DIR --out DIR    # one design, one process
  uv run python tools/seat_width_calibration.py report --out DIR [--json analysis/seat_width/results.json]
DIR holds DESIGN.glb, DESIGN.input.png (the preprocessed RGBA Tripo input) per design.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "analysis" / "understanding"))
import preprocess  # noqa: E402

# training rings with a cached GLB and a designer stone size (gate-meshes; mermaid/panther: complex-multiview -single)
DESIGNS = ("fivestone", "mermaid", "panther", "pavedome", "rg154", "rg168", "rg173", "rg193", "rg230", "scrollband")
WITHIN = 0.10      # done criterion: main stone within 10 %
PHOTO_ONLY_MEDIAN = 0.17   # UNDERSTANDING_CALIBRATION §3, end to end from the photo


def truth_main(t: dict, role: str) -> float | None:
    from calibrate import num
    sz = [num(s.get("size_mm")) for s in t.get("stones", []) if num(s.get("size_mm"))]
    if not sz:
        return None
    return max(sz) if role == "centre" else min(sz)


def rel(a, b):
    return None if a is None or not b else round(abs(a - b) / b, 3)


def run_one(design: str, glb_dir: Path, out: Path) -> dict:
    import job
    import understand as U
    truth = json.loads((ROOT / "analysis/understanding/truth.json").read_text())["pairs"][design]
    spec = U.understand(None, key=design, provider=U.RecordedProvider())
    main = spec.main_stone()
    i = spec.stones.index(main)
    id_mm = float(truth["id_mm"])
    t0 = time.time()
    rec, _ = job.step_recommend(spec, {"id_mm": id_mm}, "18k")
    stones, _ = job.step_stone_options(spec, rec, "18k", "cz")
    photo = glb_dir / f"{design}.input.png"
    import trimesh
    alpha = np.asarray(preprocess.open_photo(photo).convert("RGBA"))[..., 3] > 127
    canon = out / f"{design}.canon.ply"   # the framed mesh, kept so a detector change re-runs in seconds
    if canon.exists():
        mesh, rep_c = trimesh.load(canon, process=False), {"id_after_scale_mm": id_mm, "cached": True}
    else:
        mesh, _ = job.step_repair(job.load_glb(glb_dir / f"{design}.glb"), True)
        mesh, rep_c = job.step_canonicalise(mesh, id_mm, spec, photo, alpha)
        out.mkdir(parents=True, exist_ok=True)
        mesh.export(canon)
    (det, rec2, _), rep = job.step_seat_detect(mesh, spec, rec, stones, {"id_mm": id_mm}, "18k", "cz",
                                               (photo, alpha))
    row = next(r for r in rep["stone_sizes"] if r["group"] == i)
    tm = truth_main(truth, main.role)
    res = {"design": design, "role": main.role, "shape": main.shape, "count": main.count, "truth_mm": tm,
           "read_mm": row["read_mm"], "measured_mm": row["measured_mm"], "used_mm": row["used_mm"],
           "err_read": rel(row["read_mm"], tm), "err_measured": rel(row["measured_mm"], tm),
           "err_used": rel(row["used_mm"], tm),
           "found": next((g.get("found") for g in det.groups if g["group"] == i), None),
           "groups": det.report.get("groups"), "domes": det.report.get("domes"),
           "fields": det.report.get("fields"), "warnings": rep.get("warnings"),
           "id_after_scale_mm": rep_c.get("id_after_scale_mm"), "seconds": round(time.time() - t0, 1)}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{design}.json").write_text(json.dumps(res, indent=1, default=float))
    return res


SYNTH_HEADS = ("head.prong", "head.bezel")


def synth_case(head: str, seed: int) -> dict:
    import synth
    c = {"piece": "piece.ring", "shank": "shank.classic", "head": head, "pave": None, "ornament": None,
         "finding": None, "resize": False}
    return {"id": f"S-{head.split('.')[1]}-{seed}", "seed": 1000 + seed, **c, "defect": None,
            "blocks": synth.config_blocks(c)}


def run_synth(head: str, seed: int, out: Path) -> dict:
    """A synth ring (engine/synth.py, exact stone) in the image-to-3D style: the stone fused into the metal, the
    way Tripo returns a set stone (a dome of metal). Framed and sized by the job's canonicalise, then detected."""
    import design_spec as D
    import job
    import seat_detect as SD
    import synth
    import trimesh
    case = synth_case(head, seed)
    b = synth.build_case(case)
    metal = b.metal
    for g in b.gems:
        metal = metal + _manifold(g)
    mm = metal.to_mesh()
    fused = trimesh.Trimesh(mm.vert_properties[:, :3], mm.tri_verts, process=False)
    id_mm = float(b.truth["id_mm"])
    mesh, _ = job.step_canonicalise(fused, id_mm)
    spec = D.from_dict(b.spec)
    main = spec.main_stone()
    i = spec.stones.index(main)
    det = SD.detect(mesh, spec)
    tm = float(synth.sample_params(case)["head"]["stone_d"])
    meas = SD.seat_mm(det).get(i)
    res = {"design": case["id"], "role": main.role, "shape": main.shape, "count": main.count, "truth_mm": tm,
           "read_mm": None, "measured_mm": meas, "used_mm": meas, "err_read": None,
           "err_measured": rel(meas, tm), "err_used": rel(meas, tm),
           "found": next((g.get("found") for g in det.groups if g["group"] == i), None),
           "groups": det.report.get("groups"), "domes": det.report.get("domes")}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{case['id']}.json").write_text(json.dumps(res, indent=1, default=float))
    return res


def _manifold(t):
    import manifold3d as m3d
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                                 tri_verts=np.asarray(t.faces, np.uint32)))


def summarize(rows: list[dict]) -> dict:
    def share(key):
        ok = [r for r in rows if r[key] is not None]
        return [sum(r[key] <= WITHIN for r in ok), len(ok)]

    def med(key):
        v = [r[key] for r in rows if r[key] is not None]
        return round(st.median(v), 3) if v else None
    s = {"n": len(rows), "within_10pct": {k: share(f"err_{k}") for k in ("read", "measured", "used")},
         "median_rel_err": {k: med(f"err_{k}") for k in ("read", "measured", "used")},
         "photo_only_reference_median": PHOTO_ONLY_MEDIAN}
    w = s["within_10pct"]["used"]
    s["exit_main_stone_80pct"] = bool(rows) and w[0] >= 0.8 * len(rows)
    m = s["median_rel_err"]
    s["exit_beats_photo"] = None if None in (m["used"], m["read"]) else m["used"] < m["read"]
    return s


def table(rows: list[dict]) -> str:
    def f(x):
        return "–" if x is None else f"{x:.2f}" if isinstance(x, float) else str(x)

    def p(x):
        return "–" if x is None else f"{100 * x:.0f} %"
    out = ["| design | main | truth mm | read mm (err) | measured mm (err) | used mm (err) | found |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['design']} | {r['role']} {r['shape']} ×{r['count']} | {f(r['truth_mm'])} | "
                   f"{f(r['read_mm'])} ({p(r['err_read'])}) | {f(r['measured_mm'])} ({p(r['err_measured'])}) | "
                   f"{f(r['used_mm'])} ({p(r['err_used'])}) | {r['found']} |")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("one", "synth", "report"))
    ap.add_argument("design", nargs="?")
    ap.add_argument("--glb-dir", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--n", type=int, default=4, help="synth: seeds per head")
    a = ap.parse_args(argv)
    if a.cmd == "synth":
        rows = [run_synth(h, k, a.out / "synth") for h in SYNTH_HEADS for k in range(a.n)]
        print(table(rows))
        print(json.dumps(summarize(rows), indent=1))
        return
    if a.cmd == "one":
        r = run_one(a.design, a.glb_dir, a.out)
        print(json.dumps({k: r[k] for k in ("design", "truth_mm", "read_mm", "measured_mm", "used_mm", "found",
                                            "seconds")}))
        return
    rows = [json.loads((a.out / f"{d}.json").read_text()) for d in DESIGNS if (a.out / f"{d}.json").exists()]
    s = summarize(rows)
    print(table(rows))
    print(json.dumps(s, indent=1))
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps({"summary": s, "rows": rows}, indent=1, default=float))


if __name__ == "__main__":
    main()
