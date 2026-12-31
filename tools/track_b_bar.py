"""Track B pass bar (#289, the founder's bar of 2026-10-27): every head type × every cut × 3 stone sizes, built by
engine/cad/heads.py and measured on the built solid.

    B1  seated stones:   every stone bears on metal from ≥ 3 of 8 sides just under its girdle (within 0.05 mm) and is
                         held at its girdle from ≥ 3 sides (claws, beads, wall within 0.15 mm); 0 floating (the stone's
                         nearest metal farther than 0.05 mm)
    B2  not buried:      gem ∩ metal ≤ 6 % of each gem's volume
    B3  prongs:          claw / bead Ø inside the CONVENTIONS §3 range for the stone size (seats.prong_diameter's
                         brackets; beads 0.43–0.65), and the retainer's top 0.6–1.0 mm above the seat (stones < 3 mm:
                         above the seat plane, as the designer cups are measured; larger stones: above the girdle top,
                         since the claw first climbs the pavilion)
    B4  seats:           rim Ø, bore Ø and cone depth of every seat with a closed cup (halo, cluster, pavé) within
                         0.06 mm of the designer files measured in analysis/SEATS_RESULTS.md (rg180's cups for halo and
                         cluster seats, rg154's pavé for pavé), scaled to the stone (ratios × D)
    B5  gem proportions: export.CUTS against the published ranges (GIA Excellent for the round brilliant, the trade's
                         ideal ranges for the fancy cuts), see CUT_STANDARDS
    B6  one clean body:  one watertight solid, castability.analyse never FAIL, finish_metrics.house_level passed

    uv run python tools/track_b_bar.py [--only claw,halo] [--sizes S,M,L] [--jobs 4] [--json out.json]
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:] = [p for p in sys.path if not p.replace("\\", "/").rstrip("/").endswith("engine/cad")]
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "analysis" / "seats"))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

# trade-standard length / width of each fancy cut (GIA / trade charts: oval 1.33–1.66, pear 1.45–1.75, marquise
# 1.85–2.10, emerald 1.30–1.50, radiant 1.20–1.30, cushion 1.0–1.2)
RATIO = {"round": 1.0, "oval": 1.4, "pear": 1.55, "marquise": 2.0, "cushion": 1.1, "princess": 1.0,
         "emerald": 1.4, "radiant": 1.25, "asscher": 1.0}
SIZES = {  # stone width W (mm) per head family: small, medium, large
    "claw": (3.0, 6.0, 9.0), "bezel": (3.0, 6.0, 9.0), "halo": (4.0, 6.5, 9.0),
    "cluster": (1.5, 2.5, 4.0), "pave": (1.0, 1.5, 2.0), "pave_band": (1.0, 1.5, 2.0),
}
FAMILIES = tuple(SIZES)
ROUND_ONLY = ("pave", "pave_band")  # melee pavé is round by definition

# B5: published proportion ranges, fractions of the width (depth = crown + girdle + pavilion). Round: GIA Excellent
# (table 52–62 %, crown angle 31.5–36.5°, pavilion angle 40.6–41.8°, total depth 57.5–63 %; Tolkowsky 53 / 34.5° /
# 40.75° / 59.3 %). Fancy cuts: the trade's ideal ranges (GIA-graded fancy-shape guides: oval / pear / marquise table
# 53–63 % and depth 58–62 %; cushion 58–68 / 61–68; princess 64–75 / 64–75; emerald 61–69 / 61–67; radiant 61–69 /
# 61–67; asscher 61–68 / 60–68). Girdle thin to slightly thick: 2–4.5 %.
CUT_STANDARDS = {
    "round": {"table": (0.52, 0.62), "depth": (0.575, 0.63), "crown_deg": (31.5, 36.5), "pavilion_deg": (40.6, 41.8)},
    "oval": {"table": (0.53, 0.63), "depth": (0.58, 0.62)}, "pear": {"table": (0.53, 0.63), "depth": (0.58, 0.62)},
    "marquise": {"table": (0.53, 0.63), "depth": (0.58, 0.62)}, "cushion": {"table": (0.58, 0.68), "depth": (0.61, 0.68)},
    "princess": {"table": (0.64, 0.75), "depth": (0.64, 0.75)}, "emerald": {"table": (0.61, 0.69), "depth": (0.61, 0.67)},
    "radiant": {"table": (0.61, 0.69), "depth": (0.61, 0.67)}, "asscher": {"table": (0.61, 0.68), "depth": (0.60, 0.68)},
}
GIRDLE = (0.02, 0.045)
# the faceting each cut is rendered with (render_gems.cut_mesh): only the emerald and the asscher are step cuts
FACETING = {**dict.fromkeys(("round", "oval", "pear", "marquise", "cushion", "princess", "radiant"), "brilliant"),
            "emerald": "step", "asscher": "step"}

# B4: the designer seats (analysis/seats/results.json, SEATS_RESULTS.md) as ratios of the stone
DESIGNER = {"cup": {"file": "1 (180).stl", "D": 1.5, "rim": 0.729, "bore": 0.411, "depth": 0.184 / 1.5},
            "pave": {"file": "1 (154).stl", "D": 0.9, "rim": 0.559 / 0.9, "bore": 0.443, "depth": 0.12 / 0.9}}
TOL_B4 = 0.06
OVERLAP_MAX = 0.06
GAP_FLOAT = 0.05
TIP_RANGE = (0.6, 1.0)
BEAD_D = (0.43, 0.65)
BEZEL_WALL = (0.5, 0.6)  # CONVENTIONS §3 / heads.HEAD_RULES bezel_wall (18k; the karat floor may raise it)
BEZEL_LIP = (0.15, 0.5)  # the wall over the girdle top that the setter burnishes over the crown (collet lip 0.25)


def b5() -> list[dict]:
    import export
    import render_gems
    from cad import heads as H
    rows = []
    for sh, std in CUT_STANDARDS.items():  # the cuts the heads build, and the renderer's stone of the same cut
        t, c, g, p = H.CUTS[sh]
        depth = c + g + p
        r = {"cut": sh, "table": t, "crown": c, "girdle": g, "pavilion": p, "depth": round(depth, 3), "fails": []}
        if not std["table"][0] <= t <= std["table"][1]:
            r["fails"].append(f"table {t:.3f} not in {std['table']}")
        if not std["depth"][0] <= depth <= std["depth"][1]:
            r["fails"].append(f"depth {depth:.3f} not in {std['depth']}")
        if not GIRDLE[0] <= g <= GIRDLE[1]:
            r["fails"].append(f"girdle {g:.3f} not in {GIRDLE}")
        if "crown_deg" in std:
            r["crown_deg"] = round(math.degrees(math.atan2(c, (1 - t) / 2)), 2)
            r["pavilion_deg"] = round(math.degrees(math.atan2(p, 0.5)), 2)
            for k in ("crown_deg", "pavilion_deg"):
                if not std[k][0] <= r[k] <= std[k][1]:
                    r["fails"].append(f"{k} {r[k]} not in {std[k]}")
        r["faceting"] = "brilliant" if sh in render_gems.BRILLIANTS else "step"
        if sh in FACETING and r["faceting"] != FACETING[sh]:
            r["fails"].append(f"rendered as a {r['faceting']} cut, the standard {sh} is a {FACETING[sh]}")
        if export.CUTS.get(sh, export.CUTS["round"]) != H.CUTS[sh]:
            r["fails"].append(f"the rendered stone (export.CUTS {export.CUTS.get(sh)}) is not the seated one")
        r["ok"] = not r["fails"]
        rows.append(r)
    return rows


# ------------------------------------------------------------------------------------------------ the variants

def variants(families=FAMILIES, sizes=(0, 1, 2)) -> list[dict]:
    from cad import heads as H
    out = []
    for fam in families:
        cuts = ("round",) if fam in ROUND_ONLY else H.SHAPES
        for cut in cuts:
            for i in sizes:
                W = SIZES[fam][i]
                out.append({"family": fam, "cut": cut, "size": "SML"[i], "W": W, "L": round(W * RATIO[cut], 3)})
    return out


def _cluster_spec(cut, L, W):
    """A seven-stone flower: a round centre of W and six petals of the cut, length radial, 0.2 mm girdle gaps."""
    R = W / 2 + L / 2 + 0.2
    spec = [{"shape": "round", "L": W, "W": W, "x": 0.0, "y": 0.0, "angle": 0.0}]
    for k in range(6):
        a = 2 * math.pi * k / 6
        spec.append({"shape": cut, "L": L, "W": W, "x": R * math.cos(a), "y": R * math.sin(a),
                     "angle": math.degrees(a)})
    return spec


def build(v):
    """The Assembly of one variant, and the kind of seat B4 compares it with (or None)."""
    from cad import heads as H
    from cad.types import Assembly
    fam, cut, L, W = v["family"], v["cut"], v["L"], v["W"]
    if fam == "claw":
        return Assembly([H.claw_head(cut, L, W, karat=18)]), None
    if fam == "bezel":
        return Assembly([H.bezel_head(cut, L, W, karat=18)]), None
    if fam == "halo":
        return Assembly([H.claw_head(cut, L, W, karat=18), H.halo_head(cut, L, W, karat=18)]), "cup"
    if fam == "cluster":
        return Assembly([H.cluster_head(_cluster_spec(cut, L, W), karat=18)]), "cup"
    if fam == "pave":
        return Assembly([H.pave_field(max(4.0, 3.5 * W), max(8.0, 6 * W), W, karat=18)]), "pave"
    if fam == "pave_band":
        return Assembly([H.pave_band(17.3, 1.8, max(4.5, 3.2 * W), 140, W, karat=18)]), "pave"
    raise ValueError(fam)


# ------------------------------------------------------------------------------------------------ measuring

def _stone_frame(s):
    d = np.asarray(s.direction, float)
    x = np.asarray(s.x_axis if s.x_axis is not None else (1.0, 0, 0), float)
    if abs(x @ d) > 0.9:
        x = np.array([0.0, 1.0, 0.0])
    x = x - d * (x @ d)
    x /= np.linalg.norm(x)
    return np.c_[x, np.cross(d, x), d]


@functools.lru_cache(maxsize=64)
def _gem_local(shape, L, W):
    import seats
    from cad import heads as H
    m = seats.manifold_to_trimesh(seats.cq_to_manifold(H.gem_solid(shape, L, W), 0.005, math.radians(5)))
    m.vertices = m.vertices - [0, 0, H.proportions(shape, W)["girdle"] / 2]
    return m


def gem_mesh(s):
    """The placed gem (heads.gem_solid) as a trimesh: girdle centre at s.position."""
    L, W = (s.size_mm * 2)[:2] if len(s.size_mm) == 1 else s.size_mm
    m = _gem_local(s.shape, float(L), float(W)).copy()
    m.vertices = m.vertices @ _stone_frame(s).T + np.asarray(s.position)
    return m


class Owners:
    """Which stone a metal point retains: the stone whose gem surface is nearest (a centre stone's own claws are not
    a neighbouring melee's beads, whatever the centre's outline)."""

    def __init__(self, stones):
        from scipy.spatial import cKDTree
        pts, ids = [], []
        for k, s in enumerate(stones):
            g = gem_mesh(s)
            p = np.vstack([g.vertices, np.asarray(g.sample(max(200, int(g.area / 0.05 ** 2))))])
            pts.append(p)
            ids.append(np.full(len(p), k))
        self.tree, self.ids = cKDTree(np.vstack(pts)), np.concatenate(ids)
        self.index = {id(s): k for k, s in enumerate(stones)}

    def of(self, P):
        return self.ids[self.tree.query(P)[1]]


def _sectors(pts, c, R):
    if not len(pts):
        return 0
    q = (pts - c) @ R
    return len(set((np.degrees(np.arctan2(q[:, 1], q[:, 0])) // 45).astype(int)))


def _crop(mt, c, reach):
    keep = np.linalg.norm(mt.triangles_center - c, axis=1) < reach
    return mt.submesh([np.flatnonzero(keep)], append=True) if keep.any() else None


def _distances(mesh, P, near=0.3, chunk=1000):
    """Distance from each point to the mesh surface, exact where it matters (B1 reads ≤ 0.15 mm). A KD-tree on a
    dense sampling of the surface bounds every distance from above; only points within `near` of a sample get
    trimesh's exact query, in chunks (one 8000-point query on a production-chord crop took 8.6 GB and 49 s)."""
    from scipy.spatial import cKDTree
    n = int(min(3e6, max(2e5, mesh.area / 0.03 ** 2)))
    S = np.vstack([np.asarray(mesh.sample(n)), mesh.vertices])
    dist, _ = cKDTree(S).query(P)
    idx = np.flatnonzero(dist < near)
    for k in range(0, len(idx), chunk):
        sel = idx[k:k + chunk]
        dist[sel] = trimesh.proximity.closest_point(mesh, P[sel])[1]
    return dist


def _outside_outline(shape, L, W, xy):
    """How far each point lies outside the girdle outline, along its ray from the centre (mm; negative inside). The
    real outline, so a princess's corner claws and a bezel's corners count (an ellipse missed them: a flat bezel top
    has vertices only at its corners)."""
    from cad import heads as H
    o = H.outline_points(shape, L, W, 720)
    a_o = np.arctan2(o[:, 1], o[:, 0])
    k = np.argsort(a_o)
    a_o, r_o = a_o[k], np.hypot(o[k, 0], o[k, 1])
    a = np.arctan2(xy[:, 1], xy[:, 0])
    r_at = np.interp(a, a_o, r_o, period=2 * np.pi)
    return np.hypot(xy[:, 0], xy[:, 1]) - r_at


def measure_stone(s, metal, mt, owners=None, part_kind=None, own_mt=None):
    """B1, B2, B3 of one stone. own_mt: the metal of the stone's own setting part (its retainers; a halo melee's
    beads, not the centre head's claw posts beside it), where the retainer tops are measured."""
    import seats
    from cad import heads as H
    W = min(s.size_mm)
    Lm = max(s.size_mm)
    c, R = np.asarray(s.position, float), _stone_frame(s)
    d = R[:, 2]
    g = gem_mesh(s)
    gm = seats.trimesh_to_manifold(g)
    overlap = (gm ^ metal).volume() / gm.volume()
    local = _crop(mt, c, Lm / 2 + 2.0)
    P = np.asarray(g.sample(8000))
    h = (P - c) @ d
    dist = _distances(local, P)
    gap = float(dist.min())
    ring = P[np.abs(h) < 0.12 * Lm]
    held = _sectors(ring[dist[np.abs(h) < 0.12 * Lm] < 0.15], c, R)
    pav_sel = (h < -0.03 * W) & (h > -0.35 * W)
    bearing = _sectors(P[pav_sel][dist[pav_sel] < GAP_FLOAT], c, R)
    # retainer tops: the highest metal over the stone's girdle ring (lateral ≤ outline + 0.6 mm)
    pr = H.proportions(s.shape, W)
    seat_h = -(H.girdle_z(s.shape, W) + pr["girdle"] / 2)  # the seat plane, relative to the girdle centre
    top_h = pr["girdle"] / 2  # the girdle top
    if own_mt is not None:
        local = _crop(own_mt, c, Lm / 2 + 2.0)
    V = np.asarray(local.vertices) - c
    q = V @ R
    near = (_outside_outline(s.shape, Lm, W, q[:, :2]) < 0.6) & (q[:, 2] > top_h - 0.05)
    if owners is not None:  # only this stone's own retainers: metal whose nearest gem is this one
        near &= owners.of(np.asarray(local.vertices)) == owners.index[id(s)]
    tip = float(q[near, 2].max()) if near.any() else None
    ref = seat_h if W < H.SMALL_STONE and part_kind != "bezel" else top_h  # heads.retainer_top's rule
    return {"overlap": float(overlap), "gap": gap, "held": held, "bearing": bearing,
            "tip_above": None if tip is None else tip - ref, "tip_ref": "seat" if W < H.SMALL_STONE else "girdle_top",
            "W": W, "L": Lm}


def measure_seat(s, mt, kind):
    """B4: rim Ø, bore Ø, cone depth of one closed seat, measured like analysis/seats/compare_seats.py."""
    import compare_seats as CS
    from cad import heads as H
    W = min(s.size_mm)
    pr = H.proportions(s.shape, W)
    c, R = np.asarray(s.position, float), _stone_frame(s)
    seat = c - R[:, 2] * (H.girdle_z(s.shape, W) + pr["girdle"] / 2)
    F = np.eye(4)
    F[:3, :3], F[:3, 3] = R, seat
    local = CS.to_local(mt, F, reach=W + 2.0)
    # where the designer's rim is measured: a cup's at its top (the metal surface, rg180), pavé's 0.05 under the
    # surface (rg154). The metal surface is found from the seat: the first closed loop round the seat axis going down
    top = None
    for z in np.arange(0.4, -0.6, -0.0025):
        if CS.loops(local, z):
            top = float(z)
            break
    if top is None:
        return {"rim": None, "bore": None, "cone_depth": None, "D": W}
    rim_z = top - (0.05 if kind == "pave" else 0.004)
    ref = DESIGNER[kind]
    prof = CS.seat_profile(local, bore_z=rim_z - 1.4 * ref["depth"] * W - 0.05, rim_z=rim_z)
    if prof.get("cone_depth") is not None:
        prof["cone_depth"] += top  # from the metal surface, as compare_seats measures both designer files
    return {k: prof.get(k) for k in ("rim", "bore", "cone_depth")} | {"D": W}


def run_variant(v):
    import castability
    import finish_metrics as FM
    import seats
    t0 = time.time()
    out = dict(v)
    try:
        asm, seat_kind = build(v)
        metal = asm.union(0.005, 5.0)
        mt = seats.manifold_to_trimesh(metal)
        bodies = len(metal.decompose())
        out["B6_body"] = {"bodies": bodies, "watertight": bool(mt.is_watertight), "status": metal.status().name}
        stones = asm.stones()
        sample = stones if len(stones) <= 16 else [stones[i] for i in np.linspace(0, len(stones) - 1, 16).astype(int)]
        owners = Owners(stones) if len(stones) > 1 else None
        own = {}
        if len(asm.parts) > 1:
            from cad.types import Assembly
            own = {p.name: seats.manifold_to_trimesh(Assembly([p]).union(0.005, 5.0)) for p in asm.parts if p.stones}
        per = [measure_stone(s, metal, mt, owners, v["family"], own.get(s.part)) for s in sample]
        out["stones"], out["sampled"] = len(stones), len(sample)
        seated = [p["bearing"] >= 3 and p["held"] >= 3 for p in per]
        out["B1"] = {"seated_pct": round(100 * sum(seated) / len(per), 1),
                     "floating": sum(p["gap"] > GAP_FLOAT for p in per),
                     "min_bearing_sides": min(p["bearing"] for p in per), "min_held_sides": min(p["held"] for p in per),
                     "max_gap_mm": round(max(p["gap"] for p in per), 4)}
        out["B1"]["ok"] = out["B1"]["seated_pct"] == 100.0 and out["B1"]["floating"] == 0
        mo = max(p["overlap"] for p in per)
        out["B2"] = {"max_overlap_pct": round(100 * mo, 2), "ok": mo <= OVERLAP_MAX}
        # B3: the retainer gauges the builder used, and the measured tops
        meta = {}
        for p in asm.parts:
            meta |= p.meta
        fails = []
        bezel = v["family"] == "bezel"
        for p in per:
            if bezel:  # a bezel: its wall (CONVENTIONS §3 0.5–0.6) and its lip over the girdle (burnished, 0.15–0.5)
                lo_w, hi_w = BEZEL_WALL
                if not lo_w - 1e-6 <= meta.get("wall", 0) <= hi_w + 1e-6:
                    fails.append(f"bezel wall {meta.get('wall')} not in {BEZEL_WALL}")
                if p["tip_above"] is None or not BEZEL_LIP[0] - 1e-3 <= p["tip_above"] <= BEZEL_LIP[1] + 1e-3:
                    fails.append(f"bezel lip {p['tip_above']} over the girdle top not in {BEZEL_LIP}")
                continue
            if p["tip_above"] is None or not TIP_RANGE[0] - 1e-3 <= p["tip_above"] <= TIP_RANGE[1] + 1e-3:
                fails.append(f"top {p['tip_above'] if p['tip_above'] is None else round(p['tip_above'], 3)} "
                             f"above the {p['tip_ref']} (W {p['W']})")
        pd = meta.get("prong_d")
        Wc = min(asm.stones()[0].size_mm)
        if pd is not None:
            want = seats.prong_diameter(Wc)
            lo, hi = ((0.85, 1.08) if Wc >= 5 else (max(0.53, 0.35 * Wc), max(0.53, 0.38 * Wc) + 1e-6) if Wc <= 1.6
                      else (want - 0.02, want + 0.02))
            if not lo <= pd <= hi + 1e-6:
                fails.append(f"prong Ø {pd} not in ({lo:.2f}, {hi:.2f}) for a {Wc} stone")
        bd = meta.get("bead_d") or (seats.bead_diameter(meta["melee_d"]) if "melee_d" in meta else None)
        if bd is not None and not BEAD_D[0] - 1e-6 <= bd <= BEAD_D[1] + 1e-6:
            fails.append(f"bead Ø {bd} not in {BEAD_D}")
        tops = [p["tip_above"] for p in per if p["tip_above"] is not None]
        out["B3"] = {"prong_d": pd, "bead_d": bd, "top_min": round(min(tops), 3) if tops else None,
                     "top_max": round(max(tops), 3) if tops else None, "fails": sorted(set(fails))[:6],
                     "ok": not fails}
        # B4
        ref = DESIGNER.get(seat_kind)
        if seat_kind and any(s.shape == "round" and max(s.size_mm) <= 2 * ref["D"] + 0.2 for s in stones):
            # the designer seats are round cups / pavé of 0.9–1.6 mm stones: compared on round seats up to 2 × that
            melee = [s for s in stones if s.shape == "round" and max(s.size_mm) <= 2 * ref["D"] + 0.2
                     and (v["family"] != "halo" or s.setting == "halo")]
            pick = melee if len(melee) <= 8 else [melee[i] for i in np.linspace(0, len(melee) - 1, 8).astype(int)]
            ms = [measure_seat(s, mt, seat_kind) for s in pick]
            worst = {}
            for k, rk in (("rim", "rim"), ("bore", "bore"), ("cone_depth", "depth")):
                errs = [abs(m[k] / m["D"] - ref[rk]) * m["D"] for m in ms if m.get(k)]
                missing = sum(1 for m in ms if not m.get(k))
                worst[k] = {"max_err_mm": round(max(errs), 3) if errs else None, "unmeasured": missing,
                            "ratio": round(float(np.median([m[k] / m["D"] for m in ms if m.get(k)])), 3) if errs else None,
                            "designer": round(ref[rk], 3)}
            out["B4"] = {"vs": ref["file"], **worst,
                         "ok": all(w["max_err_mm"] is not None and w["max_err_mm"] <= TOL_B4 and not w["unmeasured"]
                                   for w in worst.values())}
        else:
            out["B4"] = {"vs": None, "ok": None,
                         "note": "no designer seat of this kind and size (claws / bezel on a centre stone, cups > 3.2 mm)"}
        # B6: castability and the house-level finish
        rep, _F = castability.analyse(np.asarray(mt.triangles, np.float64), kind="component", scale=1.0, max_points=600_000)
        fm = FM.measure(mt, ring=False, parts=("surface", "caps"))
        hl = FM.house_level(fm, castability=rep["verdict"])
        out["B6"] = {"bodies": bodies, "watertight": bool(mt.is_watertight), "castability": rep["verdict"],
                     "noise_um": fm.get("surface_noise_um"), "jitter_deg": fm.get("normal_jitter_deg"),
                     "house_level": hl["passed"], "failing": hl["failing"],
                     "cast_fails": [k for k, c in rep.get("checks", {}).items() if c.get("verdict") == "fail"]}
        out["B6"]["ok"] = bodies == 1 and bool(mt.is_watertight) and rep["verdict"] != "fail" and hl["passed"]
    except Exception as e:  # noqa: BLE001  a variant that does not build is a failing row, never a crash
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"
        out["trace"] = traceback.format_exc()[-1500:]
    out["seconds"] = round(time.time() - t0, 1)
    return out


def ok_cell(r, k):
    if "error" in r:
        return "ERR"
    c = r.get(k) or {}
    return "n/a" if c.get("ok") is None else ("✅" if c["ok"] else "❌")


def table(rows, b5_rows) -> str:
    lines = ["| head | cut | size | W×L | stones | B1 seated / floating | B2 max in metal | B3 prong / bead / top | "
             "B4 vs designer | B6 body / cast / finish |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if "error" in r:
            lines.append(f"| {r['family']} | {r['cut']} | {r['size']} | {r['W']}×{r['L']} | | ERR: {r['error'][:80]} "
                         "| | | | |")
            continue
        b1, b2, b3, b4, b6 = (r.get(k, {}) for k in ("B1", "B2", "B3", "B4", "B6"))
        b4s = "n/a" if b4.get("ok") is None else (
            f"{ok_cell(r, 'B4')} rim {b4['rim']['max_err_mm']} bore {b4['bore']['max_err_mm']} "
            f"depth {b4['cone_depth']['max_err_mm']}")
        lines.append(
            f"| {r['family']} | {r['cut']} | {r['size']} | {r['W']}×{r['L']} | {r['stones']} | "
            f"{ok_cell(r, 'B1')} {b1['seated_pct']} % / {b1['floating']} | {ok_cell(r, 'B2')} {b2['max_overlap_pct']} % | "
            f"{ok_cell(r, 'B3')} {b3['prong_d']} / {b3['bead_d'] and round(b3['bead_d'], 3)} / "
            f"{b3['top_min']}–{b3['top_max']} | {b4s} | {ok_cell(r, 'B6')} {b6['bodies']} / {b6['castability']} / "
            f"{'pass' if b6['house_level'] else 'FAIL ' + ','.join(b6['failing'])} |")
    lines += ["", "| cut | table | crown | girdle | pavilion | depth | crown° | pavilion° | faceting | B5 |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in b5_rows:
        lines.append(f"| {r['cut']} | {r['table']} | {r['crown']} | {r['girdle']} | {r['pavilion']} | {r['depth']} | "
                     f"{r.get('crown_deg', '')} | {r.get('pavilion_deg', '')} | {r['faceting']} | {'✅' if r['ok'] else '❌ ' + '; '.join(r['fails'])} |")
    return "\n".join(lines)


def summary(rows, b5_rows) -> dict:
    s = {}
    for k in ("B1", "B2", "B3", "B4", "B6"):
        graded = [r for r in rows if "error" not in r and (r.get(k) or {}).get("ok") is not None]
        s[k] = f"{sum(r[k]['ok'] for r in graded)}/{len(graded)}"
    s["B5"] = f"{sum(r['ok'] for r in b5_rows)}/{len(b5_rows)}"
    s["errors"] = sum("error" in r for r in rows)
    return s


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="head families, comma separated: " + ",".join(FAMILIES))
    ap.add_argument("--cuts", help="cuts, comma separated")
    ap.add_argument("--sizes", default="S,M,L")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    fams = tuple(a.only.split(",")) if a.only else FAMILIES
    vs = variants(fams, tuple("SML".index(x) for x in a.sizes.split(",")))
    if a.cuts:
        vs = [v for v in vs if v["cut"] in a.cuts.split(",")]
    t0 = time.time()
    b5_rows = b5()
    if a.jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(a.jobs, maxtasksperchild=4) as pool:
            rows = []
            for r in pool.imap(run_variant, vs):
                rows.append(r)
                print(f"[{len(rows)}/{len(vs)}] {r['family']} {r['cut']} {r['size']}: "
                      + (r.get("error") or " ".join(f"{k}={ok_cell(r, k)}" for k in ("B1", "B2", "B3", "B4", "B6")))
                      + f" ({r['seconds']} s)", flush=True)
    else:
        rows = []
        for v in vs:
            r = run_variant(v)
            rows.append(r)
            print(f"[{len(rows)}/{len(vs)}] {r['family']} {r['cut']} {r['size']}: "
                  + (r.get("error") or " ".join(f"{k}={ok_cell(r, k)}" for k in ("B1", "B2", "B3", "B4", "B6")))
                  + f" ({r['seconds']} s)", flush=True)
    print(table(rows, b5_rows))
    s = summary(rows, b5_rows)
    print("summary:", s, f"in {time.time() - t0:.0f} s")
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": s, "rows": rows, "B5": b5_rows}, indent=1, default=str))
    failed = s["errors"] or any(not v.startswith(v.split("/")[1] + "/") for v in s.values() if isinstance(v, str))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
