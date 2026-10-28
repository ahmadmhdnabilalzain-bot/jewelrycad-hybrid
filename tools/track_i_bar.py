"""Track I's bar (ledger #65, the founder's I1-I6): the organic lattice generator (engine/cad/organic.py) against
KOCANLı, the designer's leaf drop, measured with the same tools on both meshes. 0 Tripo / Replicate credits.

    uv run python tools/track_i_bar.py build OUT_DIR                       # our KOCANLı-family pendant + I6 proofs
    uv run python tools/track_i_bar.py measure OUT_DIR --designer DIR      # I2-I5 on ours and on the designer file
    uv run python tools/track_i_bar.py render OUT_DIR --designer DIR       # side-by-side renders, same camera

Tools, the same on both meshes:
- I2 wire gauge: planar sections every SECTION_STEP mm across both in-plane axes; every section polygon under
  1 mm^2 (a wire cut at any angle) gives its minimum-rectangle short side, which is the round wire's diameter
  (analysis/A1_designer_large/wires.py's method). p10 / p50 / p90 over all of them.
- I3 smoothness: finish_surface.curvature_noise (the quality gate's plain-metal wobble, analysis/QUALITY_GATE.md).
- I4 castability.analyse (kind pendant) and cad.quality.gate (metal-only checks).
- I5 weight: manifold3d volume x 15.5 g/cm^3 (18k yellow), the designer's volume read the same way.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import numpy as np  # noqa: E402

DESIGNER = "1 KOCANLi.stl"
DENSITY_18K = 15.5e-3          # g / mm^3
SECTION_STEP = 0.5             # mm between section planes
WIRE_AREA_MAX = 1.0            # mm^2: a wire's section (the 1.7 runner, 2.27 mm^2, is not a lattice wire)


def load(path):
    import trimesh
    return trimesh.load(path, force="mesh", process=False)


def wire_gauge(m, step: float = SECTION_STEP) -> dict:
    """Section-polygon short sides (mm) of every wire cut, over planes across x and y."""
    from shapely.ops import unary_union
    lo, hi = m.bounds
    w = []
    for ax in (0, 1):
        n = np.eye(3)[ax]
        for off in np.arange(lo[ax] + step / 2, hi[ax], step):
            o = np.zeros(3)
            o[ax] = off
            s = m.section(plane_origin=o, plane_normal=n)
            if s is None:
                continue
            keep = [i for i in range(3) if i != ax]
            M = np.zeros((4, 4))
            M[0, keep[0]] = M[1, keep[1]] = M[2, ax] = M[3, 3] = 1
            M[2, 3] = -off
            try:
                s2, _ = s.to_2D(to_2D=M)
                polys = s2.polygons_full
            except Exception:
                continue
            P = unary_union([p.buffer(0) for p in polys]) if polys else None
            if P is None:
                continue
            for g in getattr(P, "geoms", [P]):
                if 0.005 < g.area < WIRE_AREA_MAX:
                    xy = np.asarray(g.minimum_rotated_rectangle.exterior.coords)
                    w.append(min(np.linalg.norm(xy[1] - xy[0]), np.linalg.norm(xy[2] - xy[1])))
    w = np.asarray(w)
    return {"n": int(len(w)), "p10": round(float(np.percentile(w, 10)), 3),
            "p50": round(float(np.percentile(w, 50)), 3), "p90": round(float(np.percentile(w, 90)), 3),
            "hist_edges": [0, .2, .25, .3, .35, .4, .5, .6, .7, .8, 1.0, 1.4],
            "hist": np.histogram(w, bins=[0, .2, .25, .3, .35, .4, .5, .6, .7, .8, 1.0, 1.4])[0].tolist()}


def volume(m) -> float:
    import seats
    return float(seats.trimesh_to_manifold(m).volume())


def measure_one(path: Path, label: str) -> dict:
    import castability as C
    import finish_surface as FS

    from cad import quality as Q
    m = load(path)
    t = time.time()
    row = {"label": label, "file": path.name, "faces": len(m.faces), "watertight": bool(m.is_watertight),
           "bodies": len(m.split(only_watertight=False)), "bbox_mm": np.round(m.extents, 2).tolist()}
    v = volume(m)
    row.update({"volume_mm3": round(v, 2), "g_18k": round(v * DENSITY_18K, 3)})
    row["wire"] = wire_gauge(m)
    n = FS.curvature_noise(m, coarse=None)
    row["smooth"] = {"noise_um": n.get("noise_um"), "plain_frac": n.get("plain_frac")}
    cr, _ = C.analyse(str(path), kind="pendant")
    row["castability"] = {"verdict": cr["verdict"],
                          "checks": {k: {"verdict": c.get("verdict"), "reasons": c.get("reasons")}
                                     for k, c in cr["checks"].items()},
                          "thickness": {k: v for k, v in cr["checks"]["thickness"].items() if k != "locations"}}
    g = Q.gate(m, (), kind="pendant", castability=cr, checks=("gauges", "surface", "detail", "edges"))
    row["quality"] = {"verdict": g["verdict"], "failing": g.get("failing"),
                      "checks": {k: c.get("pass") for k, c in g["checks"].items()}}
    row["seconds"] = round(time.time() - t, 1)
    return row


# --------------------------------------------------------------------------------------------------------------

KOCANLI_PARAMS = {"kind": "leaf", "runner": True, "runner_side": -1}   # every other value: organic.LEAF_DEFAULT


def build(a):
    from cad import organic as G
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = {}
    b = G.from_params(KOCANLI_PARAMS, faces=a.faces)
    b.mesh.export(out / "ours_leaf.stl")
    rows["leaf"] = b.meta
    print("leaf", json.dumps(b.meta, default=str), flush=True)
    d = G.dome_lattice(faces=a.faces // 4)
    d.mesh.export(out / "ours_dome.stl")
    rows["dome"] = d.meta
    print("dome", json.dumps(d.meta, default=str), flush=True)
    p = G.panel_lattice(faces=a.faces // 4)
    p.mesh.export(out / "ours_panel.stl")
    rows["panel"] = p.meta
    print("panel", json.dumps(p.meta, default=str), flush=True)
    (out / "build.json").write_text(json.dumps(rows, indent=1, default=str))


def measure(a):
    out = Path(a.out)
    rows = [measure_one(out / "ours_leaf.stl", "ours"), measure_one(Path(a.designer) / DESIGNER, "KOCANLi")]
    ours, des = rows
    bar = {}
    bar["I2"] = {k: round(ours["wire"][k] / des["wire"][k] - 1, 3) for k in ("p10", "p50", "p90")}
    bar["I2_pass"] = all(abs(v) <= 0.10 for v in bar["I2"].values())
    bar["I3_pass"] = (ours["smooth"]["noise_um"] or 0) <= (des["smooth"]["noise_um"] or 0)
    bar["I4_pass"] = (ours["watertight"] and ours["bodies"] == 1 and ours["quality"]["verdict"] == "pass"
                      and ours["castability"]["verdict"] in ("pass", "warn"))
    bar["I5"] = round(ours["g_18k"] / des["g_18k"] - 1, 3)
    bar["I5_pass"] = abs(bar["I5"]) <= 0.15
    (out / "bar.json").write_text(json.dumps({"rows": rows, "bar": bar}, indent=1, default=str))
    print(json.dumps(bar, indent=1))


def render(a):
    """Both meshes through engine/render.py (metal_only, preview preset on CPU), the same pendant cameras; the
    designer's mesh is posed exactly like ours (both are laid in the same frame first)."""
    import render as R
    import trimesh
    out = Path(a.out)
    for label, path in (("ours", out / "ours_leaf.stl"), ("KOCANLi", Path(a.designer) / DESIGNER)):
        m = load(path)
        d = out / "render" / label
        R.render_job(m, [], d, metal="yellow", preset=a.preset, name=label, kind="pendant",
                     options=("metal_only",), views=a.views.split(","), invent_stones=False)
        print(label, "rendered", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "measure", "render"))
    ap.add_argument("out")
    ap.add_argument("--designer", default=None)
    ap.add_argument("--faces", type=int, default=800_000)
    ap.add_argument("--preset", default="preview")
    ap.add_argument("--views", default="front,hero,side")
    a = ap.parse_args()
    {"build": build, "measure": measure, "render": render}[a.cmd](a)


if __name__ == "__main__":
    main()
