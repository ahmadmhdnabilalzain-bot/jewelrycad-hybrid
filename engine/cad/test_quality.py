"""Self-checks for engine/cad/quality.py (full-CAD track G, #294). Offline, plain asserts, synthetic only.

1. Known-good: track B's claw head, bezel and pavé field (cad/heads.py, every stone in a real seat) pass the stone
   checks; their contacts surround each stone and metal holds it over the girdle.
2. Planted defects, each caught by the reason it is: a stone with no seat cut (sunk), lifted off its head (floating),
   in a bezel with its lip milled off (not retained), against one side wall only (not cradled), two overlapping
   stones (clash).
3. The gate: a clean CAD band passes gauges and surface; a band with a 0.2 mm wall fails gauges; a lumpy band (the
   CAD band with 40 um noise on every vertex) fails surface; a band whose edges are rounded off fails edges against
   its crisp intent; the verdict is 'escalate' with the failing checks named.
4. The founder's bar (issue #294): G3, a seeded defect set (floating stone, unseated stone, gauge under the floor,
   polish residual over the 20 um house limit, a softened crisp edge, less detail than the designer), every one caught;
   G4, every reject names its check, a place in the piece and the number against its bar; G5, a reject run through
   the job's Steps is a 'fail' record that engine/verify.py's delivery gate refuses.
5. The new checks (#294 done-criteria): a Tripo-like 6 um skin wobble at 0.25 mm (the AI skin, FINISH_RESULTS §1) on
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


def test_culet_buried():
    """STONES-02: metal in the lower pavilion alone (a post under the culet: about 1 % of the stone) fails the stone."""
    claw = H.claw_head("round", 6.5, 6.5, karat=18)
    s = claw.stones[0]
    metal = metal_of(claw)
    assert Q.stone_checks(metal, [s])["pass"]
    culet = s.position[2] - 0.44 * 6.5
    post = m3d.Manifold.cylinder(2.0, 1.2, 1.2, 48).translate([0, 0, culet - 1.2])
    rep = Q.stone_checks(metal + post, [s])
    assert rep["rows"][0]["metal_share"] < Q.STONE["sunk"]
    assert any("culet buried" in p for p in rep["problems"]), rep["problems"]


def test_metal_inside_many_stones():
    """The one cut for all stones gives each stone what its own cut gives, also where one bar runs through several, and
    is quick where it leaves thousands of separate shells (290 pavé stones hung the job in this step)."""
    rng = np.random.default_rng(0)
    stones = [m3d.Manifold.sphere(0.4, 32).translate([x, y, 0]) for x in range(12) for y in range(12)]
    centres = [np.array([x, y, 0.0]) for x in range(12) for y in range(12)]
    specks = [m3d.Manifold.tetrahedron().scale([0.004] * 3).translate((c + rng.uniform(-0.2, 0.2, 3)).tolist())
              for c in centres for _ in range(80)]
    bar = m3d.Manifold.cube([12, 0.1, 0.1]).translate([-0.5, 2.95, 0.21])
    neck = [m3d.Manifold.sphere(0.3, 32).translate([x + 0.5, 7, 0]) for x in range(11)]  # touches two stones each
    metal = m3d.Manifold.batch_boolean([bar, *neck, *specks], m3d.OpType.Add)
    t = time.time()
    got = Q.inside_volumes(metal, stones, centres)
    took = time.time() - t
    want = np.array([(s ^ metal).volume() for s in stones])
    assert np.abs(got - want).max() < 1e-5, np.abs(got - want).max()
    overlapping = [m3d.Manifold.sphere(0.6, 32).translate([x, 0, 0]) for x in range(3)]  # one shell, three stones
    got = Q.inside_volumes(m3d.Manifold.cube([4, 0.2, 0.2], True).translate([1, 0, 0]), overlapping, np.eye(3))
    want = [(s ^ m3d.Manifold.cube([4, 0.2, 0.2], True).translate([1, 0, 0])).volume() for s in overlapping]
    assert np.allclose(got, want, atol=1e-6), (got, want)
    assert took < 10, f"{took:.0f} s for {len(specks)} specks"


def moved(s: StonePlacement, dz=0.0, dx=0.0) -> StonePlacement:
    p = np.asarray(s.position) + np.asarray(s.direction) * dz + np.array([dx, 0, 0])
    return StonePlacement(s.shape, s.size_mm, tuple(p), s.direction, s.setting, s.x_axis, s.material, s.part)


def without_claws(part, keep):
    """A claw head with every claw over the girdle cut away except those `keep` picks (by the claw's (x, y))."""
    s = part.stones[0]
    L, W = part.meta["size"]
    metal = metal_of(part)
    for c in H.claw_layout(part.meta["shape"], L, W, part.meta["claws"], karat=18):
        if not keep(*c.xy):
            metal -= m3d.Manifold.cylinder(6.0, 1.0, 1.0, 48).translate([*c.xy, s.position[2]])
    return Q.stone_checks(metal, [s])


def test_retention_is_counted_round_the_stone():
    """CC-01: metal over the girdle on one side only holds nothing, however well the basket cradles the stone."""
    six = H.claw_head("round", 6.0, 6.0, 6, karat=18)
    assert Q.stone_checks(metal_of(six), six.stones)["pass"]
    one = without_claws(six, lambda x, y: y > 2.5)  # one claw of six (90 deg)
    assert any("not retained" in p for p in one["problems"]), one["problems"]
    four = H.claw_head("round", 6.0, 6.0, 4, karat=18)
    pair = without_claws(four, lambda x, y: y > 0)  # two neighbouring claws of four
    assert any("not retained" in p for p in pair["problems"]), pair["problems"]
    # two claws facing each other do hold: the points of a marquise, the point and cleft of a heart (V claws)
    marquise = H.claw_head("marquise", 8.0, 4.0, 4, karat=18)
    tips = without_claws(marquise, lambda x, y: abs(y) < 0.5)
    assert tips["pass"], tips["problems"]
    # a heart's point and cleft alone leave the stone free to rock about the line between them: no setter does that
    heart = H.claw_head("heart", 7.0, 7.0, 6, karat=18)
    ends = without_claws(heart, lambda x, y: abs(y) < 0.5)
    assert any("not retained" in p for p in ends["problems"]), ends["problems"]
    three = without_claws(heart, lambda x, y: (x > 3 and abs(y) < 0.5) or (x < -3 and abs(y) > 2.5))  # point and lobes
    assert three["pass"], three["problems"]


def test_an_open_side_near_half_a_turn_is_refused():
    """Contacts all within a half turn let the stone tip out of the open side, so the bare arc stays under 180 with
    margin: 150 (quality.STONE). Claws 1, 2 and 4 of six leave about 165."""
    six = H.claw_head("round", 6.0, 6.0, 6, karat=18)
    xy = [c.xy for c in H.claw_layout("round", *six.meta["size"], six.meta["claws"], karat=18)]
    xy.sort(key=lambda p: np.arctan2(p[1], p[0]))
    kept = [tuple(xy[i]) for i in (0, 1, 3)]
    rep = without_claws(six, lambda x, y: (x, y) in kept)
    assert 150 < rep["rows"][0]["hold_gap_deg"] < 180, rep["rows"][0]["hold_gap_deg"]
    assert any("not retained" in p for p in rep["problems"]), rep["problems"]


def _arc_of(shape, L, W, at):
    """bare_arc_deg for a stone flat at the origin, held by a small patch of metal over each point of `at`."""
    import export
    st = export.Stone(shape, (L, W), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    body = export.gem_mesh(st)
    x, y, d = Q.export_frame(st)
    patch = [(i, j) for i in (-0.05, 0.0, 0.05) for j in (-0.05, 0.0, 0.05)]
    pts = np.array([(u + i) * x + (v + j) * y + 0.6 * Q.GIRDLE * W * d for u, v in at for i, j in patch])
    return Q.bare_arc_deg(body, st, pts)


def test_a_long_stone_is_judged_by_its_outline_not_by_angles():
    """An angle seen from the centre is right for a round stone, not a long one: a 4:1 baguette with a claw on each
    corner has over 150 deg open along each long side and is held."""
    u, v = 3.7, 0.8  # just inside the corners of an 8 x 2
    limit = Q.STONE["hold_gap_deg"]
    assert _arc_of("baguette", 8.0, 2.0, [(u, v), (-u, v), (-u, -v), (u, -v)]) <= limit
    assert _arc_of("baguette", 8.0, 2.0, [(u, v), (-u, v)]) > limit, "two corners on one side"
    assert _arc_of("baguette", 8.0, 2.0, [(u, v), (-u, -v)]) > limit, "two opposite corners: it rocks about them"
    ends = [(s * u, k * v) for s in (1, -1) for k in (-1, -0.5, 0, 0.5, 1)]
    assert _arc_of("baguette", 8.0, 2.0, ends) <= limit, "both ends in bars"


def test_beads_on_one_side_hold_nothing():
    """CC-01 in pave: a stone whose beads all stand to one side of it is not held."""
    pv = H.pave_field(3.0, 4.0, 1.0, karat=18)
    s = pv.stones[0]
    x, y, z = s.position
    cut = m3d.Manifold.cube([0.9, 1.8, 2.0]).translate([x, y - 0.9, z])  # the beads on its +x side
    rep = Q.stone_checks(metal_of(pv) - cut, [s])
    assert any("not retained" in p for p in rep["problems"]), rep["problems"]


def good():
    out = {}
    for name, part in (("claw", H.claw_head("round", 5.0, 5.0, karat=18)), ("bezel", H.bezel_head("oval", 7.0, 5.0, karat=18)),
                       ("pave", H.pave_field(3.0, 4.0, 1.0, karat=18)),
                       # corner claws over a square cut (H6's princess): its outline is a square, not an ellipse
                       ("princess", H.claw_head("princess", 6.0, 6.0, karat=18))):
        rep = Q.stone_checks(metal_of(part), part.stones)
        assert rep["pass"], (name, rep["problems"][:3])
        for r in rep["rows"]:
            assert r["metal_share"] < Q.STONE["sunk"] and r["retained"] and r["max_gap_deg"] <= Q.STONE["max_gap_deg"], r
        out[name] = {"stones": rep["stones"], "max_metal_share": max(r["metal_share"] for r in rep["rows"]),
                     "max_gap_deg": max(r["max_gap_deg"] for r in rep["rows"])}
    return out


def defects():
    claw = H.claw_head("round", 5.0, 5.0, karat=18)
    s = claw.stones[0]
    # no seat cut: the head without its cutters, stone body filled by a solid block
    plug = m3d.Manifold.cylinder(1.6, 2.4, 2.4, 96).translate([0, 0, -1.4])
    rep = Q.stone_checks(Assembly([claw]).union() + plug, [s])
    assert not rep["pass"] and any("sunk" in p for p in rep["problems"]), rep["problems"]
    # floating: lifted 8 mm off the head
    rep = Q.stone_checks(metal_of(claw), [moved(s, dz=8.0)])
    assert any("floating" in p for p in rep["problems"]), rep["problems"]
    # bezel with its lip milled off at the girdle: nothing over the crown
    bez = H.bezel_head("round", 5.0, 5.0, karat=18)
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
    pv = H.pave_field(3.0, 4.0, 1.0, karat=18)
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
    assert rep["failing"] == ["surface"] and "edge_share" in str(rep["checks"]["surface"]["failing"]), Q.summary(rep)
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
    assert not Q.polish_check(None, {"noise_um": 0.442, "plain_frac": 0.45})["pass"]     # W2, the finished Tripo skin
    assert Q.polish_check(None, {"noise_um": 0.74, "plain_frac": 0.003})["graded"] is False  # 1.stl
    # provenance: the sketch delivered as the piece, against a CAD build that shares none of its vertices
    pv = Q.provenance_check(clean, clean)
    assert not pv["pass"] and pv["share"] == 1.0, pv
    sketch = clean.copy()
    sketch.apply_translation([0.0, 0.0, 0.37])
    assert Q.provenance_check(clean, sketch)["share"] == 0.0
    assert Q.provenance_check(clean, None)["graded"] is False
    # missing seats: a claw head's one stone where the intent asks for three
    claw = H.claw_head("round", 5.0, 5.0, karat=18)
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


def placed(rep, check):
    """G4: the gate escalated on `check`, and each of its rejects names a place and a number."""
    assert rep["verdict"] == "escalate" and check in rep["failing"], Q.summary(rep)
    rs = [r for r in rep["rejects"] if r["check"] == check]
    assert rs, rep["rejects"]
    for r in rs:
        assert isinstance(r["where"], list) and len(r["where"]) == 3, r
        assert isinstance(r["value"], (int, float)) and r["bar"] is not None, r
    return Q.reject_text(rs[0])


def seeded():
    """G3 + G4: every seeded defect escalates, by its own check, at its place, with its number."""
    import trimesh
    out = {}
    claw = H.claw_head("round", 5.0, 5.0, karat=18)
    s = claw.stones[0]
    metal = metal_of(claw)
    mesh = seats.manifold_to_trimesh(metal)
    rep = Q.gate(mesh, [moved(s, dz=8.0)], metal=metal, checks=("stones",))
    out["floating stone"] = placed(rep, "stones")
    assert "floating" in out["floating stone"] and abs(rep["rejects"][0]["where"][2] - (s.position[2] + 8)) < 0.01
    # hovering: its culet 0.3 mm over the top of the head, metal within the 0.5 mm search box, none touching
    dz = float(mesh.bounds[1][2] - Q.stone_body(s).bounds[0][2]) + 0.3
    rep = Q.gate(mesh, [moved(s, dz=dz)], metal=metal, checks=("stones",))
    r = next(r for r in rep["rejects"] if "floating" in r["what"])
    assert r["value"] > Q.STONE["contact_mm"], r
    plug = m3d.Manifold.cylinder(1.6, 2.4, 2.4, 96).translate([0, 0, -1.4])
    rep = Q.gate(seats.manifold_to_trimesh(metal + plug), [s], metal=metal + plug, checks=("stones",))
    out["unseated stone"] = placed(rep, "stones")
    assert "sunk" in out["unseated stone"]
    thin = seats.cq_to_manifold(band(t=0.2), 0.005, np.radians(5))
    rep = Q.gate(seats.manifold_to_trimesh(thin), [], metal=thin, kind="ring", checks=("gauges",))
    out["gauge under the floor"] = placed(rep, "gauges")
    r = next(r for r in rep["rejects"] if r["check"] == "gauges")
    assert r["value"] < r["bar"], r  # 0.2 mm against the solid-shank floor
    # polish residual over the house limit (finish_metrics.HOUSE surface_noise_um 20 um): a 0.11 mm ripple at 0.6 mm
    small = seats.manifold_to_trimesh(seats.cq_to_manifold(band(t=1.0, w=2.0, r_in=4.0), 0.005, np.radians(5)))
    sub = small.subdivide_to_size(0.06)
    v, n = sub.vertices, sub.vertex_normals
    k = 2 * np.pi / 0.6
    rough = trimesh.Trimesh(v + (0.11 * np.sin(k * v[:, 0]) * np.sin(k * v[:, 1]) * np.sin(k * v[:, 2] + 1))[:, None] * n,
                            sub.faces)
    rep = Q.gate(rough, [], checks=("surface",))
    out["noise over 20 um"] = placed(rep, "surface")
    r = next(r for r in rep["rejects"] if "surface_noise_um" in r["what"])
    assert r["value"] > 20.0 == r["bar"], r
    crisp = seats.manifold_to_trimesh(seats.cq_to_manifold(band(), 0.005, np.radians(5)))
    soft = seats.manifold_to_trimesh(seats.cq_to_manifold(band(fillet=0.5), 0.005, np.radians(5)))
    rep = Q.gate(soft, [], intent=crisp, checks=("edges",))
    out["softened crisp edge"] = placed(rep, "edges")
    # less detail than the designer: the same band tessellated at a 50 um chord and 20 deg, against the designer's
    coarse = seats.manifold_to_trimesh(seats.cq_to_manifold(band(), 0.05, np.radians(20)))
    rep = Q.gate(coarse, [], designer=crisp, checks=("detail",))
    out["less detail than the designer"] = placed(rep, "detail")
    assert Q.gate(crisp, [], designer=crisp, checks=("detail",))["verdict"] == "pass"
    return out


def delivery():
    """G5: the gate's reject, run the way the job runs a step, never delivers (engine/verify.py's delivery gate)."""
    import job as J
    import verify as V
    claw = H.claw_head("round", 5.0, 5.0, karat=18)
    metal = metal_of(claw)
    mesh = seats.manifold_to_trimesh(metal)
    steps = J.Steps()
    rep = steps.run("quality", Q.step_quality, mesh, [moved(claw.stones[0], dz=8.0)], "ring", "18k", None, None,
                    None, None, 1, metal, ("stones",), required=False, module_name="cad.quality")
    rec = steps.records[-1]
    assert rep["verdict"] == "escalate" and rec["status"] == "ok" and rec["verdict"] == "fail", rec
    why = V.undeliverable_steps(steps.records)
    assert why and "quality gate rejected" in why[0] and "floating" in why[0], why
    steps.run("quality", Q.step_quality, mesh, list(claw.stones), "ring", "18k", None, None, None, None, 1, metal,
              ("stones",), required=False, module_name="cad.quality")
    assert steps.records[-1]["verdict"] == "pass" and not V.undeliverable_steps(steps.records[-1:])
    return why[0][:120]


def main():
    t = time.time()
    assert Q.max_angular_gap([]) == 360.0 and abs(Q.max_angular_gap(np.radians([0, 90, 180, 270])) - 90) < 1e-9
    test_culet_buried()
    test_metal_inside_many_stones()
    test_retention_is_counted_round_the_stone()
    test_an_open_side_near_half_a_turn_is_refused()
    test_a_long_stone_is_judged_by_its_outline_not_by_angles()
    test_beads_on_one_side_hold_nothing()
    g = good()
    d = defects()
    e = gate_checks()
    n = new_checks()
    sd = seeded()
    for k, v in sd.items():
        print(f"  G3/G4 {k}: {v}")
    dl = delivery()
    print(f"  G5 {dl}")
    print(f"test_quality OK {g} {d} {e} {n} ({time.time() - t:.0f} s)")


if __name__ == "__main__":
    main()
