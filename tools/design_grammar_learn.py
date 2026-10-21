"""Learn the design grammar from the designer files (track H, issue #295): how the band runs around the finger,
how big the head is, how many wires, how crisp the edges, measured on every training ring with the SAME
measurement the reference fitting uses on a Tripo sketch (engine/cad/fit.py), so the intent compares like with like.

usage: uv run python tools/design_grammar_learn.py --data <training-data-v1 dir> --out knowledge/design_grammar/rings.json

Data (never the holdout targets): release training-data-v1, training_originals.zip → <data>/orig, with the nested
zips of the pairs under <data>/ext (the paths of analysis/judge_calibration/calibrate.py PAIRS), and
training_designer_stl.zip → <data>/stl (the 11 designer files).

Per ring (canonical frame of pipeline.canonicalise: bore at the origin, finger axis Y, head +Z):
- `curve`: around the finger, at |θ| = 0, 10, ..., 180 deg (both sides averaged): W / W_bottom, T / T_bottom,
  the outer radius over the ID, the axial centre offset over the ID, and the wires (arms) crossing that angle
- `bottom`: W / ID and T / ID at the bottom; the bore's roundness (r_in spread over the ID)
- `head`: angular extent, top above the finger / ID, footprint across and along the finger / ID
- `symmetry`: left-right and front-back mirror scores; `holes`: through-holes in the front / side / top views
- `crisp`: sharp-edge density, mm of edge with a dihedral > 35 deg per mm² of surface, head vs shank: how sharp
  the designer leaves the edges (the founder: "how sharp the surface and smooth it is")
- `spec`: the recorded reading of the pair's photo (analysis/understanding/readings.json), when one exists,
  and its archetype (engine/recommend.py), so the intent finds the designer files of a design family
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "engine"), str(ROOT / "analysis" / "judge_calibration")]
import design_spec as D  # noqa: E402
import pipeline  # noqa: E402
import recommend  # noqa: E402
from cad import fit as F  # noqa: E402

ANGLES = list(range(0, 181, 10))
SHARP_DEG = 35.0
ID_VALID = (12.0, 25.0)  # a measured bore outside this is not a finger hole (struts, a missed bore)
# the designer files that are rings, beside the photo pairs (analysis/A1_designer_large, A2_designer_sets notes)
DESIGNER_RINGS = {"011": ("stl/011.stl", "filigree openwork cocktail ring, solid sizing segment"),
                  "5_7": ("stl/5 (7).stl", "openwork dome ring, double-wall shank"),
                  "takim6r": ("stl/TAKIM 6 R.stl", "lattice band ring, relieved bore")}


def pair_rings():
    import calibrate
    return {k: v[2] for k, v in calibrate.PAIRS.items() if v[1] == "ring"}


def crisp(mesh, id_mm, head):
    """Sharp-edge density (mm per mm²) in the head sector and on the shank."""
    mesh = mesh.copy()
    mesh.merge_vertices()  # STL soups have no shared edges until welded
    ang = np.degrees(mesh.face_adjacency_angles)
    e = mesh.face_adjacency_edges
    v = mesh.vertices
    mid = 0.5 * (v[e[:, 0]] + v[e[:, 1]])
    length = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
    th = np.degrees(np.arctan2(mid[:, 0], mid[:, 2]))
    in_head = (th <= max(head.left_deg, 1)) & (th >= -max(head.right_deg, 1))
    fc = mesh.triangles_center
    fth = np.degrees(np.arctan2(fc[:, 0], fc[:, 2]))
    f_head = (fth <= max(head.left_deg, 1)) & (fth >= -max(head.right_deg, 1))
    sharp = ang > SHARP_DEG
    out = {}
    for k, em, fm in (("head", in_head, f_head), ("shank", ~in_head, ~f_head)):
        area = float(mesh.area_faces[fm].sum())
        out[k] = round(float(length[sharp & em].sum()) / area, 4) if area > 1 else None
    return out


def measure(mesh):
    mesh, rep = pipeline.canonicalise(mesh)
    pts, nrm, _ = F.samples(mesh)
    id_mm = rep["id_mm"]
    prof = F.profile(pts, id_mm)
    head = F.head_sector(prof, pts)
    arms = F.arms(pts, prof, head)
    fit = F.Fit(id_mm, prof, head, arms, {}, {}, [])
    wb, tb = prof.bottom("w"), prof.bottom("t")
    curve = []
    for a in ANGLES:
        vals = {}
        for key in ("w", "t", "r_out", "y_mid"):
            both = [prof.at(key, a), prof.at(key, -a)]
            vals[key] = float(np.nanmean(both)) if np.isfinite(both).any() else float("nan")
        curve.append({"theta": a, "w_rel": vals["w"] / wb, "t_rel": vals["t"] / tb, "r_out_id": vals["r_out"] / id_mm,
                      "y_off_id": vals["y_mid"] / id_mm,
                      "arms": max(fit.arms_at(a), fit.arms_at(-a)) if 0 < a < 180 else fit.arms_at(179 if a else 1)})
    r_in = np.asarray(prof.r_in, float)
    sil = {k: F.silhouette(pts, list(ax)) for k, ax in F.VIEWS.items()}
    return {"id_mm": id_mm, "frame": rep["source"],
            "bottom": {"w_id": wb / id_mm, "t_id": tb / id_mm, "w_mm": wb, "t_mm": tb,
                       "bore_spread_id": float(np.nanpercentile(r_in, 95) - np.nanpercentile(r_in, 5)) / id_mm},
            "curve": curve,
            "head": {"left_deg": head.left_deg, "right_deg": head.right_deg, "top_id": head.top_mm / id_mm,
                     "x_id": head.width_x_mm / id_mm, "y_id": head.width_y_mm / id_mm},
            "symmetry": {"x": F.mirror_score(pts, 0, id_mm), "y": F.mirror_score(pts, 1, id_mm)},
            "holes": {k: v["holes"] for k, v in sil.items()},
            "crisp": crisp(mesh, id_mm, head)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default=str(ROOT / "knowledge" / "design_grammar" / "rings.json"))
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    data = Path(a.data)
    readings = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]
    todo = {k: (stls, None) for k, stls in pair_rings().items()}
    todo |= {k: ([p], note) for k, (p, note) in DESIGNER_RINGS.items()}
    out = json.loads(Path(a.out).read_text()) if Path(a.out).exists() else {}
    for k, (stls, note) in todo.items():
        if a.only and k not in a.only:
            continue
        paths = [data / s for s in stls]
        if not all(p.exists() for p in paths):
            print(f"{k}: missing {[str(p) for p in paths if not p.exists()]}", flush=True)
            continue
        t = time.time()
        try:
            mesh = trimesh.util.concatenate([pipeline.load(str(p)) for p in paths])
            m = measure(mesh)
        except Exception as e:
            print(f"{k}: FAILED {type(e).__name__}: {e}", flush=True)
            continue
        if not ID_VALID[0] <= m["id_mm"] <= ID_VALID[1]:  # 5 (7): its sacrificial strut spider fills the bore
            print(f"{k}: bore {m['id_mm']:.2f} mm is not a finger hole; not learned", flush=True)
            out.pop(k, None)
            Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True))
            continue
        if k in readings:
            spec = D.from_dict(readings[k]["spec"])
            centre = spec.main_stone()
            c_mm = centre.size_rel * m["id_mm"] if centre and centre.size_rel else None
            m["spec"] = {"type": spec.piece.type, "shank": spec.shank.style if spec.shank else None,
                         "profile": spec.shank.profile if spec.shank else None,
                         "head": spec.head.style if spec.head else None,
                         "archetype": recommend.archetype(spec, c_mm), "openwork": spec.openwork,
                         "stones": [[g.role, g.shape, g.count, g.setting] for g in spec.stones]}
        else:
            m["spec"] = {"note": note, "archetype": "openwork"}
        out[k] = F._jsonable(m)
        print(f"{k}: id {m['id_mm']:.2f} W/ID {m['bottom']['w_id']:.3f} T/ID {m['bottom']['t_id']:.3f} "
              f"head {m['head']['left_deg']:.0f}/{m['head']['right_deg']:.0f} deg top/ID {m['head']['top_id']:.2f} "
              f"crisp {m['crisp']} {time.time() - t:.0f}s", flush=True)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
