"""The CAD quality gate (analysis/FULL_CAD.md track G, issue #294): what a piece must pass before it is delivered.

A fail escalates (engine/escalate.py) and is never delivered (ledger #50). The gate composes the engine's calibrated
measures; it adds the stone geometry checks no other module made:

    stones      every stone sits in a real seat (export.gem_mesh's faceted body against the metal):
                - sunk: metal fills more than STONE['sunk'] of the stone's volume: no seat was cut (a "fake" stone
                  painted onto metal, the melted Tripo stone the founder saw);
                - floating: no metal within STONE['contact_mm'] of the stone: nothing holds it;
                - not cradled: the metal touches it from one side only (the contacts' widest angular gap about the
                  table normal is over STONE['max_gap_deg']: a stone a side wall touches falls out the other way);
                - not retained: no metal over the girdle (prong tip, bead, bezel lip, channel lip, tension notch);
                - clash: two stone bodies overlap.
    gauges      engine/castability.py: a FAIL (thickness under the designer floors, open shells, debris, a nested
                shell) is not a castable piece. Flow WARNs stay warnings, as everywhere in the engine.
    surface     engine/finish_metrics.house_level: polish residual and normal jitter at the house bar (lumps).
    detail      engine/detail_metrics: printer_ready (every region), and against the designer file of the same design
                when one exists (not_worse), else the median designer floor (floor_check) without the face density:
                exact CAD needs few facets on a flat face, so the density is read on curved detail (detail_edge_mm,
                resolvable_mm), not per mm² (#57).
    edges       soft edges where the intent is crisp: the delivered mesh's edge crispness against its own exact-CAD
                union (`intent`, e.g. Assembly.to_mesh() before finish / lighten / repair) and against the designer
                file's (PART_C.md: crispness is design-dependent, so it is only graded against the same design).

    gate(mesh, stones, ...) → {'verdict': 'pass' | 'escalate', 'failing': [check, ...], 'checks': {...}}
    gate_assembly(asm, ...) → the same on an Assembly (its own union is the intent).

Every check can be skipped (checks=...) or given a precomputed report (castability=...), so a job that already ran
castability does not run it twice.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from scipy.spatial import cKDTree

STONE = {
    "sunk": 0.08,          # share of the stone's volume inside metal: prongs and beads bite the crown edge (≈ 1-4 %
    #                        on a designer pavé seat), a stone with no seat cut is ≈ 40-60 % in metal
    "contact_mm": 0.06,    # metal this close to the stone's surface touches it (a seat's fit tolerance)
    "max_gap_deg": 150.0,  # the contacts must surround the stone: their widest angular gap about its axis
    "spacing_mm": 0.02,    # sampling of the stone surface and of the metal near it
    "clash_mm3": 1e-3,     # two stone bodies overlapping by more than this clash
    "wall_rise_mm": 0.05,  # a wall setting's wall must rise this far past the girdle top to be closed over it
}
GIRDLE = 0.03  # girdle thickness / W (export.CUTS)
WALL_SETTINGS = ("bezel", "flush", "channel", "tension")  # the wall past the girdle holds the stone
# soft edges: the delivered piece may lose at most this share of its intent's / the designer's edge crispness
CRISP_KEEP = 0.85
EDGE_SHARE_MAX = 0.9
CHECKS = ("stones", "gauges", "surface", "detail", "edges")


def _export_stone(s):
    return s.to_export() if hasattr(s, "to_export") else s


def stone_body(s) -> trimesh.Trimesh:
    """The faceted body of a StonePlacement (or export.Stone): girdle centre at `position`, table along `direction`."""
    import export
    return export.gem_mesh(_export_stone(s))


def export_frame(s):
    """(x, y, d): the stone's length axis, width axis and table normal, as export.gem_mesh builds it."""
    import export
    return export._frame(s)


def _metal_near(metal: trimesh.Trimesh, lo, hi, spacing: float):
    """Surface samples of the metal in the box lo..hi (the faces whose centres fall in it)."""
    c = metal.triangles_center
    sel = np.all((c >= lo) & (c <= hi), axis=1)
    if not sel.any():
        return np.zeros((0, 3))
    sub = metal.submesh([np.nonzero(sel)[0]], append=True)
    n = int(np.clip(sub.area / spacing ** 2, 200, 400_000))
    return np.asarray(trimesh.sample.sample_surface_even(sub, n, seed=0)[0]) if sub.area > 0 else np.zeros((0, 3))


def max_angular_gap(angles_rad) -> float:
    """The widest gap (degrees) between angles on the circle; 360 for none or one."""
    a = np.sort(np.mod(np.asarray(angles_rad, float), 2 * math.pi))
    if len(a) < 2:
        return 360.0
    gaps = np.diff(np.r_[a, a[0] + 2 * math.pi])
    return float(np.degrees(gaps.max()))


def stone_checks(metal_man, stones, rules: dict = STONE) -> dict:
    """Every stone against the metal (a manifold3d Manifold). {'pass', 'stones', 'problems', 'rows'}."""
    import seats
    stones = list(stones)
    if not stones:
        return {"pass": True, "stones": 0, "problems": [], "rows": []}
    metal = seats.manifold_to_trimesh(metal_man)
    bodies = [stone_body(s) for s in stones]
    mans = [seats.trimesh_to_manifold(b) for b in bodies]
    rows, problems = [], []
    for k, (s, b, sm) in enumerate(zip(stones, bodies, mans)):
        se = _export_stone(s)
        vol = float(sm.volume())
        inside = float((sm ^ metal_man).volume()) if vol > 0 else 0.0
        lo, hi = b.bounds[0] - 0.5, b.bounds[1] + 0.5
        M = _metal_near(metal, lo, hi, rules["spacing_mm"])
        n = int(np.clip(b.area / rules["spacing_mm"] ** 2, 300, 60_000))
        S = np.asarray(trimesh.sample.sample_surface_even(b, n, seed=0)[0])
        # the metal touching the stone: within contact_mm of its surface, or inside it (a prong tip biting the crown)
        touch = np.zeros(len(M), bool)
        if len(M):
            touch = cKDTree(S).query(M)[0] <= rules["contact_mm"]
            if inside > 0:
                touch |= b.contains(M)
        T = M[touch]
        x, y, d = export_frame(se)
        rel = T - np.asarray(se.position, float)
        h = rel @ d
        L, W = se.dims
        rho = np.hypot((rel @ x) / (L / 2), (rel @ y) / (W / 2))  # 1 on the girdle outline (an ellipse: rounds, ovals;
        #                                                            an envelope for fancies)
        gap = max_angular_gap(np.arctan2(rel @ y, rel @ x)[rho > 0.3]) if len(T) else 360.0
        # retained: metal over the crown, inside the girdle outline (prong tip, bead, a lip over the crown). A seat
        # wall standing beside the girdle (rho >= 1) holds nothing up, except in a wall setting (bezel, flush,
        # channel, tension), where the CAD wall rising past the girdle is what the setter burnishes or closes over it.
        girdle_half = 0.5 * GIRDLE * W
        over = rho < 1.0 - rules["contact_mm"] / (W / 2)
        if se.setting in WALL_SETTINGS:
            over |= (h > girdle_half + rules["wall_rise_mm"]) & (rho < 1.0 + (rules["contact_mm"] + 0.1) / (W / 2))
        retained = bool(np.any((h > girdle_half) & over))
        row = {"stone": k, "shape": se.shape, "size_mm": list(se.size_mm), "setting": se.setting,
               "metal_share": round(inside / vol, 4) if vol > 0 else None, "contacts": int(len(touch)),
               "max_gap_deg": round(gap, 1), "retained": retained}
        why = []
        if vol > 0 and inside / vol > rules["sunk"]:
            why.append(f"sunk: {100 * inside / vol:.0f} % of the stone inside metal (no seat cut)")
        if not len(touch):
            why.append("floating: no metal touches it")
        else:
            if gap > rules["max_gap_deg"]:
                why.append(f"not cradled: the metal touches one side only (gap {gap:.0f}°)")
            if not retained:
                why.append("not retained: no metal over the girdle")
        row["problems"] = why
        rows.append(row)
        problems += [f"stone {k} ({se.shape} {'×'.join(f'{x:g}' for x in se.size_mm)} {se.setting}): {w}" for w in why]
    # clashes: stone bodies overlapping each other (neighbours only)
    P = np.array([b.centroid for b in bodies])
    R = np.array([0.5 * float(np.max(b.extents)) for b in bodies])
    clashes = []
    for i, j in sorted(cKDTree(P).query_pairs(2 * float(R.max()))):
        if np.linalg.norm(P[i] - P[j]) >= R[i] + R[j]:
            continue
        ov = float((mans[i] ^ mans[j]).volume())
        if ov > rules["clash_mm3"]:
            clashes.append((i, j, round(ov, 4)))
            problems.append(f"stones {i} and {j} overlap ({ov:.3f} mm³)")
    return {"pass": not problems, "stones": len(stones), "problems": problems, "rows": rows,
            "clashes": clashes}


def gauge_check(mesh: trimesh.Trimesh, kind=None, karat=None, report=None, solid=None) -> dict:
    """castability's verdict: FAIL is not castable; WARN passes (flow warnings, as in every engine step)."""
    if report is None:
        import castability as CA
        report, _ = CA.analyse(np.asarray(mesh.triangles), kind=kind, karat=karat, solid=solid)
    checks = report.get("checks") or {}
    fails = [k for k, c in checks.items() if (c or {}).get("verdict") == "fail"]
    if report.get("verdict") == "fail" and not fails:
        fails = [report.get("reason") or "fail"]
    return {"pass": report.get("verdict") != "fail", "verdict": report.get("verdict"), "failing": fails,
            "reason": report.get("reason")}


def surface_check(mesh: trimesh.Trimesh, measured: dict | None = None) -> dict:
    import finish_metrics as FM
    m = measured or FM.measure(mesh, parts=("surface",))
    h = FM.house_level(m)
    failing = list(h["failing"])
    # house_level skips what it cannot measure; a surface that is edge nearly everywhere has no face to read the
    # polish on: a crumpled mesh, not a CAD piece (designer files read edge on 4-40 % of the surface)
    if m.get("surface_noise_um") is None and (m.get("edge_share") or 0) > EDGE_SHARE_MAX:
        failing.append(f"edge_share {m.get('edge_share')} > {EDGE_SHARE_MAX}: no smooth surface to polish")
    return {"pass": not failing, "failing": failing, "metrics": h["metrics"], "measured": m}


def detail_check(mesh: trimesh.Trimesh, designer: trimesh.Trimesh | None = None, measured: dict | None = None,
                 regions: dict | None = None) -> dict:
    import detail_metrics as DM
    m = measured or DM.measure(mesh, regions=regions)
    pr = DM.printer_ready(m)
    out = {"printer": pr, "measured": {k: v for k, v in m.items() if k != "regions"}}
    fails = list(pr["fails"])
    if designer is not None:
        nw = DM.not_worse(m, DM.measure(designer))
        out["vs_designer"] = nw
        fails += [f"{k} {a:g} vs designer {b:g}" for k, (a, b) in nw["worse"].items()]
    else:
        fl = DM.floor_check(m, {k: v for k, v in DM.DESIGNER.items() if k != "faces_per_mm2"})
        out["designer_floor"] = fl
        fails += [f"{k} {a:g} vs the median designer {b:g}" for k, (a, b) in fl["worse"].items()]
    return out | {"pass": not fails, "failing": fails}


def edge_check(mesh: trimesh.Trimesh, intent: trimesh.Trimesh | None = None,
               designer: trimesh.Trimesh | None = None, keep: float = CRISP_KEEP, measured: dict | None = None) -> dict:
    """Soft edges where the intent is crisp: crispness at least `keep` × the intent's (the piece's own exact CAD)
    and the designer's. With neither, nothing to grade against (crispness is design-dependent): pass, ungraded."""
    import finish_metrics as FM
    if intent is None and designer is None:
        return {"pass": True, "graded": False}
    m = measured or FM.measure(mesh, parts=("surface",))
    got = m.get("edge_crispness")
    out, fails = {"graded": True, "edge_crispness": got}, []
    for tag, ref in (("intent", intent), ("designer", designer)):
        if ref is None:
            continue
        want = FM.measure(ref, parts=("surface",)).get("edge_crispness")
        out[tag] = want
        if want is not None and (got is None or got < keep * want):
            fails.append(f"edge crispness {got} under {keep:g} × the {tag}'s {want}")
    return out | {"pass": not fails, "failing": fails}


def gate(mesh: trimesh.Trimesh, stones=(), *, metal=None, kind=None, karat=None, intent=None, designer=None,
         castability=None, regions=None, checks=CHECKS) -> dict:
    """Grade a delivered piece. mesh: the metal (trimesh, mm); stones: StonePlacements / export.Stones; metal: its
    manifold3d Manifold when the caller has one. Returns {'verdict': 'pass' | 'escalate', 'failing', 'checks'}."""
    import seats
    out = {}
    if metal is None and ("stones" in checks or "gauges" in checks):
        metal = seats.trimesh_to_manifold(mesh)
    if "stones" in checks:
        out["stones"] = stone_checks(metal, stones)
    if "gauges" in checks:
        out["gauges"] = gauge_check(mesh, kind, karat, castability, solid=metal)
    if "surface" in checks or "edges" in checks:
        import finish_metrics as FM
        fm = FM.measure(mesh, parts=("surface",))
        if "surface" in checks:
            out["surface"] = surface_check(mesh, fm)
        if "edges" in checks:
            out["edges"] = edge_check(mesh, intent, designer, measured=fm)
    if "detail" in checks:
        out["detail"] = detail_check(mesh, designer, regions=regions)
    failing = [k for k, c in out.items() if not c["pass"]]
    return {"verdict": "escalate" if failing else "pass", "failing": failing, "checks": out}


def gate_assembly(asm, **kw) -> dict:
    """gate() on an engine/cad Assembly: its mesh at production tessellation, its stones; the intent is its own union
    unless the caller passes the processed mesh as `mesh` (then the assembly's union is the intent)."""
    mesh = kw.pop("mesh", None)
    union = asm.to_mesh()
    if mesh is None:
        return gate(union, asm.stones(), **kw)
    kw.setdefault("intent", union)
    return gate(mesh, asm.stones(), **kw)


def summary(rep: dict) -> str:
    if rep["verdict"] == "pass":
        return "quality gate: pass"
    parts = []
    for k in rep["failing"]:
        c = rep["checks"][k]
        why = c.get("problems") or c.get("failing") or []
        parts.append(f"{k}: " + "; ".join(map(str, why[:2])))
    return "quality gate: escalate (" + " | ".join(parts) + ")"
