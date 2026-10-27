"""Self-checks for engine/cad/quality.py (full-CAD track G, #294). Offline, plain asserts, synthetic only.

1. Known-good: track B's claw head, bezel and pavé field (cad/heads.py, every stone in a real seat) pass the stone
   checks; their contacts surround each stone and metal holds it over the girdle.
2. Planted defects, each caught by the reason it is: a stone with no seat cut (sunk), lifted off its head (floating),
   in a bezel with its lip milled off (not retained), against one side wall only (not cradled), two overlapping
   stones (clash).
3. The gate: a clean CAD band passes gauges and surface; a band with a 0.2 mm wall fails gauges; a lumpy band (the
   CAD band with 40 um noise on every vertex) fails surface; a band whose edges are rounded off fails edges against
   its crisp intent; the verdict is 'escalate' with the failing checks named.
4. The new checks (#294 done-criteria): a Tripo-like 6 um skin wobble at 0.25 mm (the AI skin, FINISH_RESULTS §1) on
   the exact band fails the polish bar where the clean band passes; the plain-share bars (POLISH) on known numbers;
   provenance: a mesh that is its own reference fails, a CAD build against a different sketch passes; missing
   seats against the intent's stone count; the job hook step_quality's verdicts.

    uv run python engine/cad/test_quality.py
"""
import sys

# engine/cad/types.py would shadow the standard library's `types` (see test_heads.py)
sys.path[:] = [p for p in sys.path if p not in ("", ".") and not p.replace("\\", "/").rstrip("/").endswith("engine/cad")]

import time  # noqa: E402
from pathlib import Path  # noqa: E402

import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seats  # noqa: E402
from cad import heads as H  # noqa: E402
from cad import quality as Q  # noqa: E402
from cad.types import Assembly, StonePlacement  # noqa: E402


def metal_of(part):
    return Assembly([part]).union()


def moved(s: StonePlacement, dz=0.0, dx=0.0) -> StonePlacement:
    p = np.asarray(s.position) + np.asarray(s.direction) * dz + np.array([dx, 0, 0])
    return StonePlacement(s.shape, s.size_mm, tuple(p), s.direction, s.setting, s.x_axis, s.material, s.part)


def good():
    out = {}
    for name, part in (("claw", H.claw_head("round", 5.0, 5.0)), ("bezel", H.bezel_head("oval", 7.0, 5.0)),
                       ("pave", H.pave_field(3.0, 4.0, 1.0))):
        rep = Q.stone_checks(metal_of(part), part.stones)
        assert rep["pass"], (name, rep["problems"][:3])
        for r in rep["rows"]:
            assert r["metal_share"] < Q.STONE["sunk"] and r["retained"] and r["max_gap_deg"] <= Q.STONE["max_gap_deg"], r
        out[name] = {"stones": rep["stones"], "max_metal_share": max(r["metal_share"] for r in rep["rows"]),
                     "max_gap_deg": max(r["max_gap_deg"] for r in rep["rows"])}
    return out


def defects():
    claw = H.claw_head("round", 5.0, 5.0)
    s = claw.stones[0]
    # no seat cut: the head without its cutters, stone body filled by a solid block
    plug = m3d.Manifold.cylinder(1.6, 2.4, 2.4, 96).translate([0, 0, -1.4])
    rep = Q.stone_checks(Assembly([claw]).union() + plug, [s])
    assert not rep["pass"] and any("sunk" in p for p in rep["problems"]), rep["problems"]
    # floating: lifted 8 mm off the head
    rep = Q.stone_checks(metal_of(claw), [moved(s, dz=8.0)])
    assert any("floating" in p for p in rep["problems"]), rep["problems"]
    # bezel with its lip milled off at the girdle: nothing over the crown
    bez = H.bezel_head("round", 5.0, 5.0)
    b = bez.stones[0]
    cut = m3d.Manifold.cube([20, 20, 10]).translate([-10, -10, b.position[2] + 0.5 * Q.GIRDLE * 5.0])
    rep = Q.stone_checks(metal_of(bez) - cut, [b])
    assert any("not retained" in p for p in rep["problems"]), rep["problems"]
    assert not any("floating" in p or "sunk" in p for p in rep["problems"]), rep["problems"]
    # one side wall: a stone resting against a block on its -x side only
    st = StonePlacement("round", (2.0,), (0.0, 0.0, 0.0), (0, 0, 1), "bezel")
    wall = m3d.Manifold.cube([1.0, 3.0, 1.2]).translate([-2.0, -1.5, -0.6])
    rep = Q.stone_checks(wall, [st])
    assert any("not cradled" in p for p in rep["problems"]), rep["problems"]
    # clash: two pavé stones on top of each other
    pv = H.pave_field(3.0, 4.0, 1.0)
    rep = Q.stone_checks(metal_of(pv), list(pv.stones) + [moved(pv.stones[0], dx=0.3)])
    assert any("overlap" in p for p in rep["problems"]), rep["problems"]
    return "5 planted defects caught"


def band(t=1.6, w=4.0, r_in=8.5, fillet=None):
    """A flat band (rectangle section), exact; fillet rounds its four edges (a soft, blurred band)."""
    import cadquery as cq
    wp = cq.Workplane("XZ").circle(r_in + t).circle(r_in).extrude(w / 2, both=True)
    if fillet:
        wp = wp.edges().fillet(fillet)
    return wp


def gate_checks():
    import trimesh
    good_man = seats.cq_to_manifold(band(), 0.005, np.radians(5))
    mesh = seats.manifold_to_trimesh(good_man)
    rep = Q.gate(mesh, [], metal=good_man, kind="ring", checks=("stones", "gauges", "surface"))
    assert rep["verdict"] == "pass", Q.summary(rep)
    thin = seats.cq_to_manifold(band(t=0.2), 0.005, np.radians(5))
    rep = Q.gate(seats.manifold_to_trimesh(thin), [], metal=thin, kind="ring", checks=("gauges",))
    assert rep["verdict"] == "escalate" and rep["failing"] == ["gauges"], Q.summary(rep)
    # lumpy: the same band with Tripo-like ripple, 80 um along the normals at a 0.3 mm wavelength (polish residual
    # 16.5 um, under the 20 um bar; the normals jitter 8.9 deg against the 4.5 bar)
    small = seats.manifold_to_trimesh(seats.cq_to_manifold(band(t=1.0, w=2.0, r_in=4.0), 0.005, np.radians(5)))
    lumpy = small.subdivide_to_size(0.06)
    v, n = lumpy.vertices, lumpy.vertex_normals
    k = 2 * np.pi / 0.3
    bump = 0.08 * np.sin(k * v[:, 0]) * np.sin(k * v[:, 1]) * np.sin(k * v[:, 2] + 1.0)
    lumpy = trimesh.Trimesh(v + bump[:, None] * n, lumpy.faces)
    rep = Q.gate(lumpy, [], checks=("surface",))
    assert rep["failing"] == ["surface"] and "normal_jitter_deg" in rep["checks"]["surface"]["failing"], Q.summary(rep)
    # crumpled: 40 um white noise on every vertex reads edge everywhere, so nothing is left to measure the polish on
    rng = np.random.default_rng(0)
    crumpled = trimesh.Trimesh(v + rng.normal(0, 0.04, v.shape), lumpy.faces)
    rep = Q.gate(crumpled, [], checks=("surface",))
    assert rep["failing"] == ["surface"] and "edge_share" in Q.summary(rep), Q.summary(rep)
    # soft edges: the band with 0.5 mm round-overs, graded against the crisp band as its intent
    soft = seats.manifold_to_trimesh(seats.cq_to_manifold(band(fillet=0.5), 0.005, np.radians(5)))
    rep = Q.gate(soft, [], intent=mesh, checks=("edges",))
    e = rep["checks"]["edges"]
    # 0.5 mm round-overs leave no edge at all (None: under 20 edge samples) where the intent's are crisp
    assert rep["failing"] == ["edges"] and (e["edge_crispness"] or 0) < e["intent"], e
    rep = Q.gate(mesh, [], intent=mesh, checks=("edges",))
    assert rep["verdict"] == "pass", rep["checks"]["edges"]
    assert Q.gate(soft, [], checks=("edges",))["checks"]["edges"]["graded"] is False  # nothing to grade against
    return {"soft_crispness": e["edge_crispness"], "intent_crispness": e["intent"]}


def new_checks():
    import trimesh
    import cadquery as cq
    wp = cq.Workplane("XZ").circle(5.0).circle(4.0).extrude(1.0, both=True)
    man = seats.cq_to_manifold(wp, 0.005, np.radians(5))
    clean = seats.manifold_to_trimesh(man)
    pc = Q.polish_check(clean)
    assert pc["graded"] and pc["pass"] and pc["bar_um"] == Q.POLISH["noise_um_broad"], pc
    # the AI skin: 6 um at 0.25 mm along the normals (Tripo's wobble is 3-8 um RMS at 0.1-0.3 mm)
    s = clean.subdivide_to_size(0.04)
    v, n = s.vertices, s.vertex_normals
    k = 2 * np.pi / 0.25
    skin = trimesh.Trimesh(v + (0.006 * np.sin(k * v[:, 0]) * np.sin(k * v[:, 1]) * np.sin(k * v[:, 2] + 1))[:, None] * n,
                           s.faces)
    ps = Q.polish_check(skin)
    assert not ps["pass"] and ps["noise_um"] > Q.POLISH["noise_um_broad"] > pc["noise_um"], (ps, pc)
    rep = Q.gate(skin, [], checks=("surface",))
    assert rep["failing"] == ["surface"] and "wobble" in Q.summary(rep), Q.summary(rep)
    # the bars on known numbers: filigree-like (little plain metal) gets the narrow bar, under 5 % is not graded
    assert Q.polish_check(None, {"noise_um": 0.95, "plain_frac": 0.20})["pass"]          # KOCANLı
    assert not Q.polish_check(None, {"noise_um": 1.30, "plain_frac": 0.15})["pass"]      # CB02 raw Tripo
    assert not Q.polish_check(None, {"noise_um": 0.935, "plain_frac": 0.31})["pass"]     # CB09 raw Tripo
    assert Q.polish_check(None, {"noise_um": 0.345, "plain_frac": 0.68})["pass"]         # fivestone
    assert Q.polish_check(None, {"noise_um": 0.74, "plain_frac": 0.003})["graded"] is False  # 1.stl
    # provenance: the sketch delivered as the piece, against a CAD build that shares none of its vertices
    pv = Q.provenance_check(clean, clean)
    assert not pv["pass"] and pv["share"] == 1.0, pv
    sketch = clean.copy()
    sketch.apply_translation([0.0, 0.0, 0.37])
    assert Q.provenance_check(clean, sketch)["share"] == 0.0
    assert Q.provenance_check(clean, None)["graded"] is False
    # missing seats: a claw head's one stone where the intent asks for three
    claw = H.claw_head("round", 5.0, 5.0)
    rep = Q.stone_checks(metal_of(claw), claw.stones, expected=3)
    assert not rep["pass"] and rep["problems"][0].startswith("missing seats: 1 of"), rep["problems"]
    assert Q.stone_checks(metal_of(claw), claw.stones, expected=1)["pass"]
    assert not Q.stone_checks(metal_of(claw), [], expected=1)["pass"]
    # the job hook: Steps convention (result, report with verdict), positional like steps.run calls it
    rep, rec = Q.step_quality(clean, [], "ring", "18k", None, None, None, None, 0, man, ("stones", "gauges", "surface"))
    assert rec["verdict"] == "pass" and rep["verdict"] == "pass", rec
    rep, rec = Q.step_quality(clean, [], "ring", 18, None, None, None, clean, None, man, ("provenance",))
    assert rec["verdict"] == "fail" and rec["failing"] == ["provenance"] and rec["checks"]["provenance"]["why"], rec
    return {"clean_um": pc["noise_um"], "skin_um": ps["noise_um"]}


def main():
    t = time.time()
    assert Q.max_angular_gap([]) == 360.0 and abs(Q.max_angular_gap(np.radians([0, 90, 180, 270])) - 90) < 1e-9
    g = good()
    d = defects()
    e = gate_checks()
    n = new_checks()
    print(f"test_quality OK {g} {d} {e} {n} ({time.time() - t:.0f} s)")


if __name__ == "__main__":
    main()
