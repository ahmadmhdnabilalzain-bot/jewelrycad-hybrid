"""Run: uv run python engine/test_texture.py  (offline, synthetic known-answer shapes, about a minute)

engine/texture.py (#141 texture.surface, #143 engraving.groove) on shapes whose right answer is known:
- refine: a coarse CAD band is split conformingly (watertight, every edge in the region ≤ the target);
- every modelled texture on a ring band: the cut reaches its gauge depth, never deeper than the rule, the bore is
  untouched (ring size exact), the result is a closed valid solid;
- the castability cap: a thin wall keeps ≥ the floor behind the cut;
- grooves: measured width and depth match the gauge, webs between strokes ≥ 0.35; the scroll generator's webs;
- finishes (satin, sandblast) are notes, never geometry (brushed is cut: test_texture_geometry); the plan from a DesignSpec reading; the job hook.
"""
import math

import manifold3d as m3d
import numpy as np
import trimesh

import texture as T


def band(ri=8.66, ro=10.46, w=4.0, seg=96):
    """A plain CAD band (coarse manifold3d tessellation), canonical ring frame: finger axis Y, bore at the origin."""
    o = m3d.Manifold.cylinder(w, ro, ro, seg).translate((0, 0, -w / 2))
    i = m3d.Manifold.cylinder(w + 2, ri, ri, seg).translate((0, 0, -w / 2 - 1))
    m = (o - i).rotate((90, 0, 0)).to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


B = band()
assert B.is_watertight
CHART = T.BandChart(radius=10.46)
BORE = 8.66

# --- 1. refine: a coarse CAD band is refined to the target, stays one solid; a fine (AI) mesh is left alone -----
outer = T.region_weight(B, "outer", CHART, True, bore_r=BORE)
fm = (outer[B.faces] > 0).any(1)
R, fm2, used = T.refine(B, fm, 0.2)
print(f"refine: {len(B.faces)} → {len(R.faces)} faces at {used} mm; mean edge {R.edges_unique_length.mean():.3f}")
assert used == 0.2 and R.is_watertight and T.solid_ok(R), "refinement keeps a closed solid"
assert R.edges_unique_length.mean() <= 0.2, "the region edges at the target"
assert abs(R.volume - B.volume) < 1e-4 * B.volume, "refinement does not move the surface"
assert len(fm2) == len(R.faces) and fm2.any() and not fm2.all()
R2, _, used2 = T.refine(R, np.ones(len(R.faces), bool), 0.3)
assert used2 is None and R2 is R, "an already fine mesh is not refined again"
# an AI mesh (> 100 k even triangles): only the region is bisected, conformingly
S = trimesh.creation.icosphere(6, radius=8.0)                     # 81 920 faces → subdivided once: 327 680
S = trimesh.Trimesh(*trimesh.remesh.subdivide(S.vertices, S.faces))
cap = S.triangles_center[:, 2] > 6.0
L0 = S.edges_unique_length.mean()
R3, cap3, _ = T.refine(S, cap, 0.5 * L0)
E3 = np.sort(R3.faces[cap3][:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), 1)
print(f"local bisection: {len(S.faces)} → {len(R3.faces)} faces")
assert R3.is_watertight and T.solid_ok(R3)
assert np.linalg.norm(R3.vertices[E3[:, 0]] - R3.vertices[E3[:, 1]], axis=1).max() <= 0.5 * L0 + 1e-9
far = R3.triangles_center[:, 2] < 4.0
assert far.sum() == (S.triangles_center[:, 2] < 4.0).sum(), "faces away from the region are untouched"
cl, crep = T.clean_region(B, outer)
assert cl is B and not crep["applied"], "a CAD surface is never smoothed (its edges stay exact)"

# --- 2. every texture on the band ----------------------------------------------------------------------------
for kind in ("hammered", "florentine", "rigato", "bark", "diamond_cut", "scale", "fur"):
    out, rep = T.apply_layers(B, [{"kind": kind, "region": "outer"}], ring=True, chart=CHART, bore_r=BORE,
                              max_faces=800_000)
    h = out.metadata["texture_h"]
    V = np.asarray(out.vertices)
    g = T.check_layer(kind, {})
    r = np.hypot(V[:, 0], V[:, 2])
    print(f"{kind}: depth {rep['depth_mm']} (gauge {g['depth']}), faces {rep['refine']['faces']}, "
          f"{rep['seconds']} s")
    assert out.is_watertight and T.solid_ok(out), f"{kind}: a closed, valid solid"
    assert rep["depth_mm"]["max"] <= g["depth"] + 1e-6, f"{kind}: never deeper than its gauge"
    assert rep["depth_mm"]["max"] >= 0.9 * g["depth"], f"{kind}: the full gauge depth is reached"
    assert np.abs(h[r < BORE + 0.05]).max() == 0.0, f"{kind}: the bore is untouched (ring size exact)"
    assert (h <= 1e-12).all(), f"{kind}: a texture only cuts (no undercut, no metal added)"
    base = T.base_of(out)
    assert abs(np.hypot(*out.vertices[:, [0, 2]].T).min() - np.hypot(*base.vertices[:, [0, 2]].T).min()) < 1e-9
    if "width" in g:
        assert g["width"] >= T.STROKE_MIN and g["depth"] <= T.ASPECT_MAX * g["width"] + 1e-9
    if kind in ("florentine", "rigato", "fur"):
        assert g["pitch"] - g["width"] >= T.WEB_MIN - 1e-9, f"{kind}: webs ≥ 0.35 between graver lines"
        m = T.measure(T.base_of(out), out, CHART, weight=(h < -0.01).astype(float), window=(-2, 2, -1.5, 1.5))
        print(f"  measured: {m}")
        assert abs(m["depth_mm"]["max"] - g["depth"]) < 0.01
        assert m["raster"]["stroke_width_mm"]["p50"] <= g["width"] + 0.04, "the lines come back at their width"
    assert T.TEXTURES[kind]["source"]

# the band closes seamlessly: the hammered dimple lattice tiles 2πR a whole number of times
p = T.seamless(2.5, CHART.period)
assert abs(CHART.period / p - round(CHART.period / p)) < 1e-9 and abs(p - 2.5) < 0.1

# --- 3. a wall too thin to cut: the texture is raised instead, no wall gets thinner --------------------------------
thin = band(ri=9.6, ro=10.46)               # 0.86 thick: under the 1.0 band floor on the shank, 0.8 + 0.06 on the head
out, rep = T.apply_layers(thin, [{"kind": "bark", "region": "outer"}], ring=True, chart=CHART, bore_r=9.6,
                          max_faces=600_000)
h = out.metadata["texture_h"]
print(f"thin band: {rep['layers'][0]['mode']}, capped if cut {rep['layers'][0]['capped_share_if_cut']}, "
      f"raised {rep.get('raised_mm')}, depth {rep['depth_mm']}")
assert rep["layers"][0]["mode"] == "raised" and (h >= -1e-12).all(), "nothing is cut into a wall under its floor"
assert abs(h.max() - T.TEXTURES["bark"]["depth"]) < 0.01, "the pattern stands proud by its gauge"
assert np.abs(h[np.hypot(*T.base_of(out).vertices[:, [0, 2]].T) < 9.6 + 0.05]).max() == 0.0, "the bore stays exact"
assert np.abs(h[T.bore_zone(T.base_of(out), CHART, 9.6)]).max() == 0.0, "nor its edge chamfers (the ID reads them)"
assert out.is_watertight and T.solid_ok(out)
m = T.measure(T.base_of(out), out, CHART, weight=(np.abs(h) > 0.01).astype(float))
assert m["raised_mm"] > 0.2 and m["depth_mm"]["max"] > 0.2, "a raised texture reads back from the mesh"
# an engraving is always cut (capped by the wall, never raised)
out, rep = T.apply_layers(thin, [{"kind": "groove", "region": "outer", "width": 0.3, "depth": 0.25,
                                  "polylines": [np.stack([np.linspace(-3, 3, 30), np.zeros(30)], 1)]}],
                          ring=True, chart=CHART, bore_r=9.6, max_faces=600_000)
assert rep["layers"][0]["mode"] == "cut" and (out.metadata["texture_h"] <= 1e-12).all()

# a cuff (axis along x): the bangle chart finds its axis and never touches the inside
cuff = band(ri=29.0, ro=31.0, w=12.0, seg=128)
cuff.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [0, 0, 1]))
ch = T.bangle_chart(cuff)
print(f"bangle chart: axis {np.round(ch.axis, 3)}, radius {ch.radius:.2f}")
assert abs(abs(ch.axis[0]) - 1) < 1e-3 and getattr(ch, "bangle", False)
out, rep = T.apply_layers(cuff, [{"kind": "hammered", "region": "outer"}], ring=False, chart=ch, max_faces=900_000)
r_in = np.hypot(*T.base_of(out).vertices[:, [1, 2]].T)
assert np.abs(out.metadata["texture_h"][r_in < 29.0 + 0.05]).max() == 0.0, "a bangle's inside is never textured"
assert rep["depth_mm"]["max"] > 0.1 and T.solid_ok(out)

# --- 4. grooves: gauge width and depth, read back from the mesh -------------------------------------------------
lines = [np.stack([np.linspace(-3, 3, 50), np.full(50, y)], 1) for y in (-0.8, 0.0, 0.8)]
out, rep = T.apply_layers(B, [{"kind": "groove", "region": "outer", "polylines": lines, "width": 0.3, "depth": 0.25}],
                          ring=True, chart=CHART, bore_r=BORE, max_faces=800_000)
h = out.metadata["texture_h"]
print(f"grooves: depth {rep['depth_mm']}, refine {rep['refine']}")
assert abs(rep["depth_mm"]["max"] - 0.25) < 0.02, "groove depth at the gauge"
V = np.asarray(out.vertices)
st = CHART(V)
near = (np.abs(st[:, 0]) < 2.5)
for y in (-0.8, 0.0, 0.8):
    band_v = near & (np.abs(st[:, 1] - y) < 0.4)
    cut = band_v & (h < -0.125)                     # half depth: a V groove is half its width wide there
    wid = st[cut, 1].max() - st[cut, 1].min()
    assert 0.12 <= wid <= 0.18, f"groove at {y}: half-depth width {wid:.3f} (0.15 for a 0.3 V)"
    top = band_v & (h < -0.005)
    wt = st[top, 1].max() - st[top, 1].min()
    assert 0.26 <= wt <= 0.32, f"groove at {y}: top width {wt:.3f} (gauge 0.30)"
# a groove narrower than the floor or deeper than wide is clamped, never cut
g = T.check_layer("groove", {"width": 0.1, "depth": 0.6})
assert g["width"] == T.STROKE_MIN and g["depth"] <= T.ASPECT_MAX * g["width"]
g = T.check_layer("channel", {})
assert g["width"] == 0.4 and g["depth"] == 0.4 and g["profile"] == "flat"

# --- 5. the scroll: seamless, webs ≥ 0.35, curls on a wide band, a vine on a narrow one -------------------------
for t0, t1 in ((-3.4, 3.4), (-1.2, 1.2)):
    lines, P, info = T.scroll_band(CHART.period, t0, t1)
    assert abs(CHART.period / P - round(CHART.period / P)) < 1e-9
    web = T.stroke_webs(lines, 0.3, CHART.period, joints=info["joints"])
    print(f"scroll {t1 - t0:.1f} mm band: {len(lines)} strokes, web ≥ {web:.3f}, curl r {info['curl_r_mm']}")
    assert web >= T.WEB_MIN - 1e-6
    assert all(((q[:, 1] >= t0) & (q[:, 1] <= t1)).all() for q in lines)
    assert (info["curl_r_mm"] is not None) == (t1 - t0 > 5)
# webs between two strokes too close are caught
assert T.stroke_webs([np.array([[0, 0], [5, 0]]), np.array([[0, 0.5], [5, 0.5]])], 0.3) < T.WEB_MIN

# --- 6. finishes are notes, the plan from a reading, the hook -----------------------------------------------------
out, rep = T.apply_layers(B, [{"kind": "satin", "region": "outer"}, {"kind": "sandblast", "region": "flanks"}],
                          ring=True, chart=CHART, bore_r=BORE)
assert out is B and len(rep["notes"]) == 2 and rep["finishes"] == ["satin", "sandblast"], "a finish is never geometry"
cb07 = {"piece": {"category": "ring", "type": "ring.band.wide"}, "shank": {"width_class": "very_wide"},
        "techniques": ["openwork.motif_frame", "engraving.hand", "milgrain"], "motifs": ["custom:leaf_openwork"],
        "metal": {"finish": ["high_polish", "satin"]},
        "notes": "Wide band: two yellow-gold engraved (rigato) rails, between them a pierced leaf openwork"}
plan = T.plan_from_spec(cb07)
# brief 08 item 4: CB07 names milgrain, which is now a modelled bead layer (it was dropped from the plan)
assert [p["kind"] for p in plan] == ["rigato", "milgrain", "satin"] and plan[0]["region"] == "rails", plan
n8 = {"piece": {"category": "bracelet", "type": "bracelet.cuff"}, "techniques": ["pave.bead_set"],
      "metal": {"finish": ["hammered"]}, "notes": "hammered gold cuff"}
assert [p["kind"] for p in T.plan_from_spec(n8, ring=False)] == ["hand_hammered"], "stones: no guessed field"
cuff_h = {"piece": {"category": "bracelet", "type": "bracelet.cuff"}, "techniques": ["texture.hammered"],
          "metal": {"finish": ["hammered"]}, "notes": "plain hammered gold cuff"}
assert [p["kind"] for p in T.plan_from_spec(cuff_h, ring=False)] == ["hammered"]
out, rep = T.apply_layers(B, [{"kind": "hand_fur", "region": "head"}], ring=True, chart=CHART, bore_r=BORE)
assert out is B and "by hand" in rep["notes"][0]
band_scroll = {"piece": {"category": "ring", "type": "ring.band.wide"}, "shank": {"width_class": "wide"},
               "techniques": ["engraving.hand"], "motifs": ["motif.acanthus"], "metal": {"finish": ["high_polish"]}}
assert [p["kind"] for p in T.plan_from_spec(band_scroll)] == ["scroll"]
serpent = {"piece": {"category": "ring", "type": "ring.figurative"}, "techniques": ["pave.bead_set", "texture.scale"],
           "metal": {"finish": ["high_polish"]}}
assert T.plan_from_spec(serpent) == [], "a pavé serpent's scales are tiles (construction), not a chased texture"
lion = {"piece": {"category": "ring", "type": "ring.figurative"}, "techniques": ["relief.figurative", "engraving.hand"],
        "metal": {"finish": ["high_polish"]}, "notes": "two lions, chased fur all over"}
assert [(p["kind"], p["region"]) for p in T.plan_from_spec(lion)] == [("hand_fur", "head")], \
    "a figure's fur is chased by hand on the figure, never cut into the AI sculpt or its shank"
w = T.region_weight(B, "head", CHART, True, bore_r=BORE)
zc = np.asarray(B.vertices)[:, 2]
assert w[zc < 0].max() == 0 and w[zc > 0.6 * BORE + 0.5].max() > 0.99
plain = {"piece": {"category": "ring", "type": "ring.solitaire"}, "techniques": [], "metal": {"finish": ["high_polish"]}}
out, rep = T.step_texture(B, lion, 17.32, check_castability=False)
assert out is B and rep["verdict"] == "warn" and any("by hand" in n for n in rep["notes"]), rep
assert "fur" in rep["why"] and "not built" in rep["why"], rep      # SF-05: a smooth piece is no pass
out, rep = T.step_texture(B, plain, 17.32, check_castability=False)
assert out is B and rep["verdict"] == "pass" and not rep["layers"]
out, rep = T.step_texture(B, band_scroll, 17.32, check_castability=False)
print(f"hook: {rep['verdict']}, layers {[ly['kind'] for ly in rep['layers']]}, depth {rep.get('depth_mm')}")
assert rep["verdict"] == "pass" and T.solid_ok(out) and rep["layers"][0]["kind"] == "scroll"
assert abs(np.hypot(out.vertices[:, 0], out.vertices[:, 2]).min() - np.hypot(B.vertices[:, 0], B.vertices[:, 2]).min()) \
    < 0.01, "the ring size is kept"
print("texture: all checks passed")
