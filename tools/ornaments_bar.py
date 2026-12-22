"""Track E's pass bar (#292, the founder's E1-E6 of 2026-10-27) measured with the engine's own tools: every ornament
of engine/cad/ornaments.py built, alone and fused to a band, through castability.analyse (E2 gauges, E3 castable)
and finish_metrics.measure / house_level (E4), and compared with the designer files (E6, tools: the same caps
detector and castability's wire gauge on both sides). 0 Tripo credits, no network.

    uv run python tools/ornaments_bar.py OUT_DIR [--only rope,milgrain] [--meshes jobs/ebar/meshes]

Writes OUT_DIR/bar.json and OUT_DIR/bar.md (the table for the PR).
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

import cad.ornaments as O  # noqa: E402

ID = 17.32
BAND_W, BAND_T = 2.0, 1.4   # the test band an ornament is fused to (a plain fashion band, CONV §2)
R_IN = ID / 2
R_OUT = R_IN + BAND_T
FLOOR = {"filigree": 0.25, "lattice": 0.25, "pave_plate": 0.40, "any": 0.18}
CHORD = 0.01                # the measuring tessellation (the export's 0.005 doubles the faces, not the answers)


def crown(a0=-60.0, a1=60.0, y=0.0, lift=0.0, n=60):
    """A path round the band's outside at height `lift` over it, from a0 to a1 degrees (0 = the head)."""
    t = np.radians(np.linspace(a0, a1, n))
    r = R_OUT + lift
    return np.stack([r * np.sin(t), np.full(n, y), r * np.cos(t)], 1)


PANEL = [(0, 0), (12, 0), (12, 8), (0, 8)]
OVAL = [(6 + 6 * math.cos(a), 4 + 4 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]

# name, builder, how it meets the band ("path": built on the band already; "top": laid on the band's top), the
# family whose floor applies, and the repeated element (E4's CV) when it has one
VARIANTS = [
    ("rope 2 × 0.6 (W2)", lambda: O.rope(crown(lift=0.15), 0.6, 2), "path", "wire", "rope twist"),
    ("rope 3 × 0.5", lambda: O.rope(crown(lift=0.15), 0.5, 3), "path", "wire", "rope twist"),
    ("twisted 0.6", lambda: O.twisted(crown(lift=0.15), 0.6), "path", "wire", "twist"),
    ("wheat 1.2", lambda: O.wheat(crown(lift=0.3)), "path", "wire", "grain"),
    ("milgrain 0.5 (band edge)", lambda: O.milgrain(crown(-170, 170, BAND_W / 2 - 0.1, 0.0, 120), 0.5, closed=False),
     "path", "bead", "bead"),
    ("granule pyramid 4", lambda: O.granule_pyramid(4), "top", "bead", "granule"),
    ("filigree panel (graded)", lambda: O.filigree_panel(PANEL), "top", "filigree", "scroll"),
    ("filigree oval (graded)", lambda: O.filigree_panel(OVAL), "top", "filigree", "scroll"),
    ("lattice diamond", lambda: O.lattice_panel(PANEL, "diamond", 2.0), "top", "lattice", "cell"),
    ("leaf", lambda: O.leaf(), "top", "blade", None),
    ("flower 5", lambda: O.flower(5), "top", "blade", "petal"),
    ("flower 6 × 2 layers", lambda: O.flower(6, layers=2), "top", "blade", "petal"),
    ("butterfly (H3)", lambda: O.butterfly(bend_r=R_IN + O.BUTTERFLY["base_above_finger"])[0], "path", "pave_plate",
     "wing"),
]
GAUGE_KEYS = ("d", "wire_d", "infill_d", "frame_d", "strand_d", "bead_d", "thickness", "side", "wall_t", "pave_wall_t")


def band():
    import manifold3d as m3d
    n = 512
    b = m3d.Manifold.cylinder(BAND_W, R_OUT, R_OUT, n, True) - m3d.Manifold.cylinder(BAND_W + 1, R_IN, R_IN, n, True)
    return b.rotate([90.0, 0.0, 0.0])


def as_manifold(shape):
    import manifold3d as m3d

    import seats
    if isinstance(shape, m3d.Manifold):
        return shape
    return seats.cq_to_manifold(shape, CHORD, math.radians(5))


def on_band(m, how):
    """The ornament placed on the band: a path ornament is built there already; a flat one is laid on the top,
    sunk 0.3 into it."""
    if how == "path":
        return m
    lo, hi = np.asarray(m.bounding_box()[:3]), np.asarray(m.bounding_box()[3:])
    c = (lo + hi) / 2
    return m.translate([-c[0], -c[1], R_OUT - 0.3 - lo[2]])


def caps_pitch(mesh, seed: int = 1) -> dict:
    """finish_metrics.caps' bead detector (the same samples, quadric fit and windows), returning the beads' median
    diameter and median nearest-neighbour pitch (E6: the same tool on the designer files and on ours)."""
    import finish_metrics as FM
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    P, N, s = FM.samples(mesh, FM.CAP_SPACING, max_points=1_200_000, seed=seed)
    _, nb = cKDTree(P).query(P, FM.CAP_K, workers=-1)
    k1, k2, rr = np.zeros(len(P)), np.zeros(len(P)), np.zeros(len(P))
    for lo in range(0, len(P), 100_000):
        sl = slice(lo, lo + 100_000)
        u, v, n = FM._frames(N[nb[sl]].sum(1))
        d = P[nb[sl]] - P[sl][:, None]
        loc = np.stack([np.einsum("bkj,bj->bk", d, u), np.einsum("bkj,bj->bk", d, v),
                        np.einsum("bkj,bj->bk", d, n)], -1)
        coef, rr[sl] = FM._quadric(loc)
        k1[sl], k2[sl] = FM._principal(coef)
    cap = (k2 < -1.0 / FM.CAP_R[1]) & (k1 > -1.0 / FM.CAP_R[0]) & (k1 / np.minimum(k2, -1e-9) < FM.CAP_ANISO) \
        & (rr < FM.CAP_RES)
    idx = np.nonzero(cap)[0]
    if len(idx) < 4:
        return {"count": 0}
    pairs = cKDTree(P[idx]).query_pairs(2.5 * s, output_type="ndarray")
    g = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(idx), len(idx)))
    nc, lab = connected_components(g, directed=False)
    cnt = np.bincount(lab, minlength=nc)
    dd = 2 * np.sqrt(cnt * float(mesh.area) / len(P) / math.pi)
    cen = np.stack([np.bincount(lab, P[idx][:, j], nc) / cnt for j in range(3)], 1)
    ok = (dd >= FM.CAP_D[0]) & (dd <= FM.CAP_D[1])
    if ok.sum() < 4:
        return {"count": int(ok.sum())}
    dd, cen = dd[ok], cen[ok]
    nn = cKDTree(cen).query(cen, 2)[0][:, 1]
    return {"count": int(ok.sum()), "d_mm": round(float(np.median(dd)), 3), "pitch_mm": round(float(np.median(nn)), 3),
            "size_cv": round(float(np.std(dd) / np.mean(dd)), 3)}


def gauges(meta) -> dict:
    out = {}
    for k in GAUGE_KEYS:
        v = (meta or {}).get(k)
        if isinstance(v, (int, float)) and v > 0:
            out[k] = float(v)
    return out


def measure(name, fn, how, family, rep_el):
    import castability as C
    import finish_metrics as FM

    import seats
    t = time.time()
    part = fn()
    m = as_manifold(part.shape)
    alone = seats.manifold_to_trimesh(m)
    fused = seats.manifold_to_trimesh(band() + on_band(m, how))
    ca, _ = C.analyse(alone.triangles, kind="pendant", scale=1.0)
    cf, _ = C.analyse(fused.triangles, kind="ring", scale=1.0)
    th = ca["checks"]["thickness"]
    # house level is a finished piece's bar (calibrated on whole designer pieces): the ornament on its band. Alone,
    # a row of 0.5 beads is all curvature and its normal spread reads as jitter (milgrain alone: 6.8°)
    fm = FM.measure(fused, ring=True, parts=("surface", "caps"))
    fa = FM.measure(alone, ring=False, parts=("surface", "caps"))
    hl = FM.house_level(fm, castability=cf["verdict"])
    g = gauges(part.meta)
    floor = FLOOR.get(family, FLOOR["any"])
    gmin = min(g.values()) if g else None
    row = {
        "name": name, "family": family, "gauges_mm": g, "gauge_min_mm": gmin, "floor_mm": floor,
        "thickness_p1_mm": th["thickness_mm"]["p1"], "thickness_p5_mm": th["thickness_mm"]["p5"],
        "thin_below_fail_mm2": th["thin_area_mm2"]["below_fail"],
        "E2": bool((gmin is None or gmin >= floor - 1e-9) and th["thickness_mm"]["p1"] >= FLOOR["any"]),
        "cast_alone": ca["verdict"], "cast_fused": cf["verdict"],
        "E3": ca["verdict"] != "fail" and cf["verdict"] != "fail",
        "finish": {k: fm.get(k) for k in ("surface_noise_um", "normal_jitter_deg", "repeated_count", "repeated_d_mm",
                                         "repeated_size_cv", "repeated_spacing_cv")},
        "finish_alone": {k: fa.get(k) for k in ("surface_noise_um", "normal_jitter_deg", "repeated_count",
                                               "repeated_d_mm", "repeated_size_cv")},
        "house_level": hl["passed"], "house_failing": hl["failing"],
        "repeated": rep_el, "E4": bool(hl["passed"] and (fm.get("repeated_size_cv") is None
                                                       or fm["repeated_size_cv"] <= 0.35)),
        "meta": {k: v for k, v in (part.meta or {}).items() if k != "source"},
        "seconds": round(time.time() - t, 1),
    }
    return row, alone


# E6: the same tools on the designer files and on ours. Beads: the caps detector's median nearest-neighbour pitch
# (centre spacing is geometry; the detector's patch size depends on how far a bead stands proud, so a touching row's
# diameter is its pitch). Filigree: castability's wire-class p50 thickness (the designer pieces) against the
# builder's wire. Each row names the designer file and region it matches.
E6_DESIGNER = [
    # (row, designer file, region, what is measured)
    ("milgrain / beaded edge", "1.stl", "shank_lower_half", "pitch"),
    ("granules", "1.stl", "head_top_4mm", "pitch"),
]
E6_FILIGREE = {"011.stl": 0.246, "TAKIM 6.stl": 0.246, "1 KOCANLi.stl": 0.299}  # wire p50, castability (mm)


def designer_region(m, region):
    lo, hi = m.bounds
    z = m.triangles_center[:, 2]
    mask = z > hi[2] - 4 if region == "head_top_4mm" else z < (lo[2] + hi[2]) / 2
    return m.submesh([np.nonzero(mask)[0]], append=True)


def e6(designer_dir: Path) -> list[dict]:
    import trimesh
    rows = []
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    ours = {"milgrain / beaded edge": O.milgrain(np.c_[8 * np.cos(t), 8 * np.sin(t), 0 * t], O.GAUGE["milgrain"]),
            "granules": O.granule_pyramid(6)}
    cache = {}
    for row, f, region, what in E6_DESIGNER:
        if f not in cache:
            cache[f] = trimesh.load(designer_dir / f, force="mesh")
        d = caps_pitch(designer_region(cache[f], region))
        o = caps_pitch(O.to_mesh(ours[row].shape, chord=0.005))
        dev = o["pitch_mm"] / d["pitch_mm"] - 1
        rows.append({"row": row, "designer": f"{f} ({region})", "designer_pitch_mm": d["pitch_mm"],
                     "designer_count": d["count"], "ours_pitch_mm": o["pitch_mm"], "ours_build": ours[row].meta,
                     "dev": round(dev, 3), "E6": abs(dev) <= 0.10})
    wd = O.GAUGE["infill"]
    for f, v in E6_FILIGREE.items():
        dev = wd / v - 1
        rows.append({"row": "filigree wire", "designer": f, "designer_pitch_mm": None, "designer_wire_mm": v,
                     "ours_wire_mm": wd, "dev": round(dev, 3), "E6": abs(dev) <= 0.10})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--only", default="")
    ap.add_argument("--e6", default="", help="designer STL folder (training-data-v1: 1.stl from the originals zip)")
    ap.add_argument("--meshes", default="", help="also write each ornament's STL here (keep it out of the repo)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.e6:
        rows = e6(Path(a.e6))
        (out / "e6.json").write_text(json.dumps(rows, indent=1, default=str))
        for r in rows:
            print(json.dumps({k: v for k, v in r.items() if k != "ours_build"}, default=str))
        return
    rows = []
    for name, fn, how, fam, rep_el in VARIANTS:
        if a.only and not any(k.strip() and k.strip() in name for k in a.only.split(",")):
            continue
        try:
            row, mesh = measure(name, fn, how, fam, rep_el)
            if a.meshes:
                Path(a.meshes).mkdir(parents=True, exist_ok=True)
                mesh.export(Path(a.meshes) / (name.split(" (")[0].replace(" ", "_").replace("×", "x") + ".stl"))
        except Exception as e:  # noqa: BLE001 - a builder that fails is a row that fails, never a silent skip
            row = {"name": name, "error": f"{type(e).__name__}: {e}", "E2": False, "E3": False, "E4": False}
        rows.append(row)
        print(json.dumps({k: row.get(k) for k in ("name", "E2", "E3", "E4", "gauge_min_mm", "thickness_p1_mm",
                                                  "cast_alone", "cast_fused", "house_failing", "seconds", "error")},
                         default=str), flush=True)
        (out / "bar.json").write_text(json.dumps(rows, indent=1, default=str))
    md = ["| Ornament | gauge min / floor (mm) | thickness p1 | E2 | cast alone / fused | E3 | noise µm / jitter ° | "
          "repeated CV | house | E4 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if "error" in r:
            md.append(f"| {r['name']} | error: {r['error']} | | ✗ | | ✗ | | | | ✗ |")
            continue
        f = r["finish"]
        md.append(f"| {r['name']} | {r['gauge_min_mm']} / {r['floor_mm']} | {r['thickness_p1_mm']} | "
                  f"{'✓' if r['E2'] else '✗'} | {r['cast_alone']} / {r['cast_fused']} | {'✓' if r['E3'] else '✗'} | "
                  f"{f['surface_noise_um']} / {f['normal_jitter_deg']} | {f['repeated_size_cv']} | "
                  f"{'pass' if r['house_level'] else 'fail ' + ','.join(r['house_failing'])} | {'✓' if r['E4'] else '✗'} |")
    (out / "bar.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
