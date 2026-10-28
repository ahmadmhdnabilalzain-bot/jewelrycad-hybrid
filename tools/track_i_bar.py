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
    return trimesh.load(path, force="mesh")   # STL triangles welded into one mesh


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


FILE_TO_RENDER = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])   # file (bail +y, face +z) -> standing, face to camera


def _standing(m, x_at):
    """A flat pendant file (bail +y, face +z) stood up facing the camera (-Y), its box centred on x = x_at."""
    m = m.copy()
    m.vertices = m.vertices @ FILE_TO_RENDER.T
    lo, hi = m.bounds
    m.vertices -= [(lo[0] + hi[0]) / 2 - x_at, (lo[1] + hi[1]) / 2, 0.0]
    return m


def _flat_to_camera(m, x_at):
    """A dome / head (crown +z) seen as it sits: crown up, centred on x = x_at."""
    m = m.copy()
    lo, hi = m.bounds
    m.vertices -= [(lo[0] + hi[0]) / 2 - x_at, (lo[1] + hi[1]) / 2, 0.0]
    return m


def window(m, centre, half):
    """The piece cut to a box (a 100 % crop of the same place on both pieces), through manifold3d."""
    import manifold3d as m3d

    import seats
    M = seats.trimesh_to_manifold(m)
    c = np.asarray(centre, float)
    box = m3d.Manifold.cube([2 * half, 2 * half, 40.0], True).translate([c[0], c[1], 0.0])
    return seats.manifold_to_trimesh(M ^ box)


def _render(mesh, d, name, views, preset):
    import render as R
    job = R.RenderJob(mesh, [], R.metal_key("yellow"), kind="pendant", preset=preset, views=views, name=name,
                      show_stones=False, conventional=True)
    return R.render(job, d, judge=False)


def render(a):
    """engine/render.py on both pieces in ONE scene (KOCANLi left, ours right: the same camera and light), metal
    only, on CPU; then a 7 mm window round the same place on each (a 100 % crop of the nodes), side by side."""
    import trimesh
    out = Path(a.out)
    parts = a.parts.split(",")
    if "pair" in parts:
        ours, des = load(out / "ours_leaf.stl"), load(Path(a.designer) / DESIGNER)
        gap = 28.0
        pair = trimesh.util.concatenate([_standing(des, -gap / 2), _standing(ours, gap / 2)])
        _render(pair, out / "render" / "pair", "KOCANLi | ours", a.views.split(","), a.preset)
        print("pair rendered", flush=True)
        c, h = (-4.0, 4.0), 3.5
        crop = trimesh.util.concatenate([_standing(window(des, c, h), -h - 0.5), _standing(window(ours, c, h), h + 0.5)])
        _render(crop, out / "render" / "crop", "KOCANLi | ours (7 mm window)", ["front"], a.preset)
        print("crop rendered", flush=True)
    if "dome" in parts and (Path(a.designer) / "011.stl").exists() and (out / "ours_dome.stl").exists():
        # I6: 011's lattice hemisphere (the head's centre, its top 4.6 mm) beside our dome, one camera
        r11 = load(Path(a.designer) / "011.stl")
        lo, hi = r11.bounds
        c = (lo + hi) / 2
        T = r11.triangles_center
        near = (np.abs(T[:, 0] - c[0]) < 4.2) & (np.abs(T[:, 1] - c[1]) < 4.2)
        top = T[near, 2].max()                     # the dome's crown, under the petal tips
        keep = near & (T[:, 2] > top - 4.6)
        d11 = r11.submesh([np.nonzero(keep)[0]], append=True)
        del r11
        dome = load(out / "ours_dome.stl")
        dome.vertices[:, 2] -= dome.bounds[0][2]
        d11.vertices -= [c[0], c[1], d11.bounds[0][2]]
        pair = trimesh.util.concatenate([_flat_to_camera(d11, -5.0), _flat_to_camera(dome, 5.0)])
        _render(pair, out / "render" / "dome_pair", "011 dome | ours", ["front", "high"], a.preset)
        print("dome pair rendered", flush=True)
    for nm in ("dome", "panel"):
        if "proofs" in parts and (out / f"ours_{nm}.stl").exists():
            m = load(out / f"ours_{nm}.stl")
            m.vertices = m.vertices @ FILE_TO_RENDER.T   # the dome's crown / the panel's outside to the camera
            _render(m, out / "render" / nm, nm, ["front", "hero"], a.preset)
            print(nm, "rendered", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "measure", "render"))
    ap.add_argument("out")
    ap.add_argument("--designer", default=None)
    ap.add_argument("--faces", type=int, default=500_000)
    ap.add_argument("--preset", default="preview")
    ap.add_argument("--views", default="front,hero,side")
    ap.add_argument("--parts", default="pair,dome,proofs", help="render: the KOCANLi pair (+ crop), the 011 dome pair, "
                                                                "our dome / shank-panel proofs")
    a = ap.parse_args()
    {"build": build, "measure": measure, "render": render}[a.cmd](a)


if __name__ == "__main__":
    main()
