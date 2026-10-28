"""Track K: measure a bracelet mesh (designer or engine) with the SAME tools, one file per run (they are big).

    python analysis/track_k/measure.py KIND MESH.stl OUT.json [--shift-x DX] [--castability]

KIND: bangle_half (an EE half / an engine half, oval in XZ centred at the origin, inner 60.3 × 50.8), strip
(91 / the engine's curb strip, along X, flat), link (20's oval link). Reports:

- metal: volume (manifold3d), weight 18k (15.5 g/cm³), bodies, watertight (trimesh), non-manifold and open
  edges, the longest edge and the slivers (triangles with an aspect ratio > 50 and an edge > 3 mm);
- gauges from planar sections (shapely polygons; the short side of each member's minimum rectangle, or a round
  member's equivalent diameter): plates, wrist rails / lattice, runner (bangles); rails, rungs (strips);
- castability (engine/castability.py): verdict, reasons, and the local-thickness percentiles per zone (the skin
  of a bangle: its strands; a strip's links; a link's walls);
- smoothness: finish_surface.curvature_noise (the quality gate's polish measure), µm.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
INNER = (60.3, 50.8)
G18 = 15.5e-3


def load(path, shift_x=0.0):
    m = trimesh.load(path, process=False, force="mesh")
    m = trimesh.Trimesh(m.vertices, m.faces, process=True)  # merge duplicate vertices (STL soup)
    if shift_x:
        m.apply_translation([shift_x, 0, 0])
    return m


def metal(m: trimesh.Trimesh) -> dict:
    import manifold3d as m3d
    out = {"faces": int(len(m.faces))}
    try:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.array(m.vertices, np.float32),
                                    tri_verts=np.array(m.faces, np.uint32)))
        ok = man.status() == m3d.Error.NoError
    except Exception:  # noqa: BLE001
        ok = False
    if ok:
        bodies = [b for b in man.decompose() if abs(b.volume()) > 1e-6]
        out["volume_mm3"] = round(man.volume(), 2)
        out["bodies"] = len([b for b in bodies if b.volume() > 0.1])
        out["sealed_voids"] = len([b for b in bodies if b.volume() < -0.1])
    else:
        out["volume_mm3"] = round(float(abs(m.volume)), 2)
        out["manifold3d"] = "rejected"
    out["weight_18k_g"] = round(out["volume_mm3"] * G18, 2)
    e = m.edges_sorted
    _, counts = np.unique(e, axis=0, return_counts=True)
    out["open_edges"] = int((counts == 1).sum())
    out["non_manifold_edges"] = int((counts > 2).sum())
    out["watertight"] = bool(m.is_watertight)
    L = m.edges_unique_length
    out["edge_median_mm"] = round(float(np.median(L)), 4)
    out["edge_max_mm"] = round(float(L.max()), 2)
    tri = m.triangles
    a = np.linalg.norm(tri[:, 1] - tri[:, 0], axis=1)
    b = np.linalg.norm(tri[:, 2] - tri[:, 1], axis=1)
    c = np.linalg.norm(tri[:, 0] - tri[:, 2], axis=1)
    lmax = np.maximum(np.maximum(a, b), c)
    area = m.area_faces
    aspect = lmax ** 2 / np.maximum(2 * area, 1e-12)  # longest edge over the height to it
    out["slivers"] = int(((aspect > 50) & (lmax > 3.0)).sum())
    out["degenerate_faces"] = int((area < 1e-10).sum())
    out["extents_mm"] = np.round(m.extents, 2).tolist()
    return out


def _rect_short(poly: Polygon) -> float:
    r = poly.minimum_rotated_rectangle
    xy = np.asarray(r.exterior.coords)[:4]
    s = np.linalg.norm(np.diff(np.r_[xy, xy[:1]], axis=0), axis=1)
    return float(min(s))


def _pct(v, q=(10, 25, 50, 75, 90)):
    v = np.asarray(v, float)
    return {f"p{k}": round(float(np.percentile(v, k)), 3) for k in q} | {"n": int(len(v))} if len(v) else {"n": 0}


def bangle_sections(m, top: bool):
    a, b = INNER[0] / 2, INNER[1] / 2
    plates, wrist, runner, skin_poly = [], [], [], []
    degs = np.arange(25, 156, 2.5)
    for deg in degs:
        t = math.radians(deg if top else -deg)
        p = np.array([a * math.cos(t), 0, b * math.sin(t)])
        T = np.array([-a * math.sin(t), 0, b * math.cos(t)])
        T /= np.linalg.norm(T)
        N = np.array([b * math.cos(t), 0, a * math.sin(t)])
        N /= np.linalg.norm(N)
        s = m.section(plane_origin=p, plane_normal=T)
        if s is None:
            continue
        for e in s.discrete:
            if len(e) < 4 or np.linalg.norm(e.mean(0) - p) > 15:
                continue
            q = np.c_[e[:, 1], (e - p) @ N]
            P = Polygon(q).buffer(0)
            if P.is_empty or P.area < 0.01:
                continue
            h, w = np.ptp(q[:, 1]), np.ptp(q[:, 0])
            if q[:, 1].max() < -0.5:
                runner.append(2 * math.sqrt(P.area / math.pi))
            elif h > 2.0 and w < 1.2:
                plates.append(_rect_short(P))
            elif q[:, 1].max() < 1.4 and abs(q[:, 0].mean()) < 4.4:
                wrist.append(_rect_short(P))
            else:
                skin_poly.append(_rect_short(P))
    return {"plate": _pct(plates), "wrist_rail": _pct(wrist), "runner_d": _pct(runner),
            "skin_member_short_side": _pct(skin_poly)}


def strip_sections(m):
    rails, rungs = [], []
    for x in np.arange(-80, 71, 6.5):
        s = m.section(plane_origin=[x, 0, 0], plane_normal=[1, 0, 0])
        if s is None:
            continue
        for e in s.discrete:
            if len(e) < 4:
                continue
            P = Polygon(e[:, 1:]).buffer(0)
            if abs(e[:, 1].mean()) > 6.8 and P.area > 0.2:
                rails.append(2 * math.sqrt(P.area / math.pi))
    for y in (-6.3, 6.3):
        s = m.section(plane_origin=[0, y, 0], plane_normal=[0, 1, 0])
        if s is None:
            continue
        for e in s.discrete:
            if len(e) < 4:
                continue
            P = Polygon(e[:, [0, 2]]).buffer(0)
            if 0.3 < P.area < 3.0 and abs(e[:, 0].mean()) < 80:
                rungs.append(2 * math.sqrt(P.area / math.pi))
    return {"rail_d": _pct(rails), "rung_d": _pct(rungs)}


def castability(m, kind):
    import castability as CA
    t = time.time()
    rep, F = CA.analyse(np.asarray(m.triangles, np.float64), kind="bracelet")
    out = {"verdict": rep.get("verdict"), "reason": rep.get("reason"), "seconds": round(time.time() - t, 1)}
    checks = rep.get("checks") or {}
    out["checks"] = {k: (v or {}).get("verdict") for k, v in checks.items()}
    out["reasons"] = {k: (v or {}).get("reasons") for k, v in checks.items() if (v or {}).get("verdict") != "pass"}
    if F is None:
        return out
    P, T = F["P"], F["T"]
    if kind == "bangle_half":
        a, b = INNER[0] / 2, INNER[1] / 2
        rho = np.hypot(P[:, 0] / a, P[:, 2] / b)
        th = np.arctan2(P[:, 2] / b, P[:, 0] / a)
        r = (rho - 1) * np.hypot(a * np.cos(th), b * np.sin(th))      # ≈ height over the inner oval
        zones = {"skin (strands)": (r > 2.2) & (np.abs(P[:, 1]) < 6), "wrist (rails, lattice)": (r > -0.2) & (r < 1.4),
                 "runner": r < -2.0}
    elif kind == "strip":
        zones = {"links": (np.abs(P[:, 1]) < 5.5) & (np.abs(P[:, 0]) < 75), "rails": np.abs(P[:, 1]) > 6.8}
    else:
        zones = {"all": np.ones(len(P), bool)}
    out["local_thickness"] = {k: _pct(T[z]) for k, z in zones.items() if z.any()}
    out["extremes"] = {k: v for k, v in (rep.get("extremes") or {}).items()}
    out["_report"] = rep
    return out


def quality_gate(m, cast_rep):
    """engine/cad/quality.py's gate (gauges on the castability report above, surface, edges)."""
    from cad import quality as Q
    rep = Q.gate(m, (), kind=None, karat=18, castability=cast_rep, checks=("gauges", "surface", "edges"))
    return {"verdict": rep["verdict"], "failing": rep["failing"], "summary": Q.summary(rep),
            "checks": Q._brief(rep["checks"])}


def smoothness(m):
    """Both of the quality gate's surface reads: finish_surface's plain-metal wobble (polish_check) and
    finish_metrics' quadric residual (surface_check: house bar 20 µm)."""
    import finish_metrics as FM
    import finish_surface as FS
    n = FS.curvature_noise(m)
    out = {k: n.get(k) for k in ("noise_um", "noise_p90_um", "plain_frac", "noise_coarse_um")}
    f = FM.measure(m, parts=("surface",))
    out.update({"surface_noise_um": f.get("surface_noise_um"), "edge_share": f.get("edge_share")})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=("bangle_half", "strip", "link"))
    ap.add_argument("mesh")
    ap.add_argument("out")
    ap.add_argument("--shift-x", type=float, default=0.0)
    ap.add_argument("--bottom", action="store_true", help="a bangle's bottom half (z < 0)")
    ap.add_argument("--castability", action="store_true")
    ap.add_argument("--gate", action="store_true", help="also the quality gate (engine pieces)")
    a = ap.parse_args(argv)
    t = time.time()
    m = load(a.mesh, a.shift_x)
    rep = {"mesh": Path(a.mesh).name, "kind": a.kind, "metal": metal(m)}
    if a.kind == "bangle_half":
        rep["sections"] = bangle_sections(m, not a.bottom)
    elif a.kind == "strip":
        rep["sections"] = strip_sections(m)
    rep["smoothness"] = smoothness(m)
    if a.castability or a.gate:
        rep["castability"] = castability(m, a.kind)
        cr = rep["castability"].pop("_report", None)
        if a.gate and cr is not None:
            rep["quality_gate"] = quality_gate(m, cr)
    rep["seconds"] = round(time.time() - t, 1)
    Path(a.out).write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps(rep, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
