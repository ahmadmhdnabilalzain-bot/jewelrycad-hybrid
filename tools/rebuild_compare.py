"""#194 / ledger #54: each rebuilt blind ring against the DESIGNER's own file for that photo, measured the same way.

usage (only inside .github/workflows/rebuild.yml stage `score`, after the targets are revealed in the runner):
    uv run python tools/rebuild_compare.py phase3/jobs data/holdout/targets --out phase3/compare

Axes (ours must be no worse than the designer's on each):
- surface:  plain-metal roughness, the median angle (deg) between a surface normal and the mean normal within
            0.2 mm, on the points whose 0.5 mm neighbourhood is smooth (no seat, bead or edge there; 0.5 mm so a
            1.5 mm band has some). Tripo leaves 0.5-2°; a polished CAD surface is near 0.
- seats:    seats found (engine/seat_stones.py), and how even the melee seats are: the median, over the seats, of
            the size spread (coefficient of variation) among each seat and its 6 nearest melee seats. Machine-even
            neighbours are near 0; a deliberate graduation or two sizes of stone in two places is not unevenness.
- beads:    the same local spread of the tips (beads, claw tips): ledger #54 "machine-even beads and prong tips".
An axis where either file gives no reading (no plain metal, fewer than 4 melee seats) is reported n/a: it is
neither passed nor failed.
- castability: engine/castability.py verdict.
- grams:    18k, union volume, at the designer's ring size (ours corrected by the band's bottom section, as
            tools/score_phase3.py does).
- render:   the hero view of each through render.render_job (both options, a stone in every detected seat): the
            #194 catalogue bar (resolution, piece px, fill, contrast ranges) and the seat check.
Only numbers leave the runner (COMPARE.md / compare.json): the sealed targets are never published as images.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "tools"))
import judge as J  # noqa: E402

RINGS = ("H1", "H2", "H3", "H6")
GOLD_18K = 15.5


def roughness(mesh, n=400_000) -> float:
    pts, nrm = J.sample_surface(mesh, n)
    tree = cKDTree(pts)
    sub = np.arange(0, len(pts), max(1, len(pts) // 20_000))
    out = []
    for i in sub:
        far = tree.query_ball_point(pts[i], 0.5)
        nf = nrm[far]
        if len(far) < 20 or np.degrees(np.arccos(np.clip((nf @ nf.mean(0) / np.linalg.norm(nf.mean(0))).min(), -1, 1))) > 20:
            continue  # a seat, bead, edge or tight curve: not plain metal
        near = tree.query_ball_point(pts[i], 0.2)
        m = nrm[near].mean(0)
        m /= np.linalg.norm(m)
        out.append(math.degrees(math.acos(np.clip(nrm[i] @ m, -1, 1))))
    return round(float(np.median(out)), 3) if out else None


def seat_stats(mesh) -> dict:
    import seat_stones as SS
    seats = SS.detect_seats(mesh)
    small = np.array([s.d for s in seats if s.d < 2.6])
    pts, _ = J.sample_surface(mesh, 3_000_000)
    found = [t for fd in SS._fields(pts) for t in SS._tips(fd)]  # (point, diameter)
    tp = np.array([t[0] for t in found]).reshape(-1, 3)
    tips = np.array([t[1] for t in found])
    sp = np.array([s.position for s in seats if s.d < 2.6])
    return {"seats": len(seats), "melee": int(len(small)), "melee_cv": local_cv(sp, small), "tips": int(len(tips)),
            "tip_cv": local_cv(tp, tips)}


def local_cv(pos, size, k: int = 6):
    """Median over the items of the coefficient of variation of the size among each item and its k nearest."""
    if len(size) < 4:
        return None
    kk = min(k + 1, len(size))
    _, idx = cKDTree(pos).query(pos, k=kk)
    grp = size[idx]
    return round(float(np.median(grp.std(1) / grp.mean(1))), 3)


def grams(mesh) -> float:
    import castability
    rep, _ = castability.analyse(np.asarray(mesh.triangles, np.float64))
    return float(rep["checks"]["weight"]["volume_mm3"]) * GOLD_18K / 1000, rep.get("verdict")


def render_hero(mesh, out: Path, name: str) -> dict:
    import render as R
    R.render_job(mesh, [], out, metal="yellow", karat="18k", preset="final", name=name, kind="ring",
                 stone_material="diamond", views=["hero"])
    summ = json.loads((out / "render_report.json").read_text())
    ws = json.loads((out / "with_stones" / "render_report.json").read_text())
    v = ws["views"][0]
    return {"verdict": v["verdict"], "failures": v.get("failures", []), "metrics": v.get("metrics"),
            "precheck": v.get("catalogue_precheck"), "seats": summ["seats"]["seats_found"],
            "empty_seats": summ["seats"]["empty_seats"]}


def compare(jobs: Path, targets: Path, out: Path) -> list:
    """targets: the revealed holdout folder (score_phase0 resolves each ring's file in it)."""
    import shank
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for h in RINGS:
        jd = jobs / h
        stl = next(jd.glob("*_mm.stl"), None)
        if stl is None:
            rows.append({"design": h, "error": "missing job"})
            continue
        import score_phase0 as S0  # the sealed targets are found and loaded the way the Phase 0/3 scores do
        ours = trimesh.load(stl, force="mesh")
        theirs = S0.load_target(S0.TARGET[h])
        row = {"design": h}
        for who, m in (("ours", ours), ("designer", theirs)):
            g, cast = grams(m)
            row[who] = {"roughness_deg": roughness(m), **seat_stats(m), "grams_18k": round(g, 2),
                        "castability": cast, "id_mm": round(float(shank.measure_id(m)), 3)}
            import tempfile  # the renders stay in the runner: only their numbers are published
            row[who]["render"] = render_hero(m, Path(tempfile.mkdtemp()) / f"{h}_{who}", f"{h}_{who}")
        # grams at the designer's size: ours corrected by the band's bottom section (score_phase3's rule)
        try:
            import score_phase3 as SP
            A = SP.bottom_section_mm2(ours)
            dv = A * math.pi * (row["designer"]["id_mm"] - row["ours"]["id_mm"])
            row["ours"]["grams_18k_at_designer_size"] = round(row["ours"]["grams_18k"] + dv * GOLD_18K / 1000, 2)
        except Exception as e:  # noqa: BLE001
            row["ours"]["grams_18k_at_designer_size"] = None
            row["grams_note"] = f"{type(e).__name__}: {e}"
        o, d = row["ours"], row["designer"]
        def le(a, b, tol):  # None (no reading on either side): n/a
            return None if a is None or b is None else bool(a <= b + tol)
        row["no_worse"] = {
            "surface": None if o["roughness_deg"] is None or d["roughness_deg"] is None
            else bool(o["roughness_deg"] <= d["roughness_deg"] * 1.1),
            "seats": le(o["melee_cv"], d["melee_cv"], 0.02),
            "beads": le(o["tip_cv"], d["tip_cv"], 0.02),
            "castability": {"pass": 0, "warn": 1, "fail": 2}.get(o["castability"], 3)
            <= {"pass": 0, "warn": 1, "fail": 2}.get(d["castability"], 3),
            "grams": o.get("grams_18k_at_designer_size") is not None
            and abs(o["grams_18k_at_designer_size"] / d["grams_18k"] - 1) <= 0.20,
            "render": o["render"]["verdict"] == "catalogue" and o["render"]["empty_seats"] == 0,
        }
        rows.append(row)
        print(h, json.dumps(row["no_worse"]), flush=True)
    (out / "compare.json").write_text(json.dumps(rows, indent=1))
    lines = ["| ring | axis | ours | designer | no worse |", "|---|---|---|---|---|"]
    for r in rows:
        if "error" in r:
            lines.append(f"| {r['design']} | — | {r['error']} | | |")
            continue
        o, d, nw = r["ours"], r["designer"], r["no_worse"]
        for axis, a, b in (("surface roughness (deg)", o["roughness_deg"], d["roughness_deg"]),
                           ("melee seat size CV", o["melee_cv"], d["melee_cv"]),
                           ("bead / tip size CV", o["tip_cv"], d["tip_cv"]),
                           ("castability", o["castability"], d["castability"]),
                           ("grams 18k (designer size)", o.get("grams_18k_at_designer_size"), d["grams_18k"]),
                           ("hero render", o["render"]["verdict"], d["render"]["verdict"])):
            key = {"surface roughness (deg)": "surface", "melee seat size CV": "seats", "bead / tip size CV": "beads",
                   "castability": "castability", "grams 18k (designer size)": "grams", "hero render": "render"}[axis]
            lines.append(f"| {r['design']} | {axis} | {a} | {b} | {'n/a' if nw[key] is None else '✅' if nw[key] else '❌'} |")
    (out / "COMPARE.md").write_text("\n".join(lines) + "\n")
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs")
    ap.add_argument("targets")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    compare(Path(a.jobs), Path(a.targets), Path(a.out))
