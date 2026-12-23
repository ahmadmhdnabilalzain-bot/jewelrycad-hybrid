"""Run: uv run python engine/test_texture_geometry.py  (offline, synthetic, about five minutes, peak 4 GB)

engine/texture.py on the finished solid:
- the six textures a design can ask for (hammered, brushed, bark, scales, milgrain, engraved) are true geometry a
  polish leaves: from the DesignSpec, one closed body, depth (or proud height) measured on the mesh ≥ TEXTURE_MIN;
- SURFACE-16: a flat pendant is textured on its face, not its rim, and fails under half the visible front;
- SURFACE-17: "not hammered", "further" and "bark-free" ask for nothing;
- SURFACE-18: a signet keeps its shank textures, and no stroke enters a stone's zone;
- SURFACE-25: a clean result costs one castability run, a known input none for itself;
- a narrow region (rails) textures a coarse CAD band.
"""
import manifold3d as m3d
import numpy as np
import trimesh

import texture as T


def mesh_of(man):
    o = man.to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties[:, :3], float), np.asarray(o.tri_verts), process=True)


RI, RO = 8.66, 10.46


def band_man(w=4.0, seg=96):
    o = m3d.Manifold.cylinder(w, RO, RO, seg).translate((0, 0, -w / 2))
    i = m3d.Manifold.cylinder(w + 2, RI, RI, seg).translate((0, 0, -w / 2 - 1))
    return (o - i).rotate((90, 0, 0))


B = mesh_of(band_man())


def one_closed_body(mesh):
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    assert mesh.is_watertight and man.status() == m3d.Error.NoError, "closed"
    assert len(man.decompose()) == 1, f"one body, not {len(man.decompose())}"


def surface_points(mesh, n=400_000):
    """Area samples of a textured band's outer skin: s round the band (mm), t across it, r from the finger axis."""
    P, _ = trimesh.sample.sample_surface(mesh, n, seed=1)
    r = np.hypot(P[:, 0], P[:, 2])
    keep = r > RI + 0.6
    return np.arctan2(P[keep, 0], P[keep, 2]) * RO, P[keep, 1], r[keep]


def design(*technique, finish=("high_polish",), notes=""):
    return {"piece": {"category": "ring", "type": "ring.band.wide"}, "shank": {"width_class": "wide"},
            "techniques": list(technique), "metal": {"finish": list(finish)}, "notes": notes}


# --- the six textures, from the design to the finished solid -----------------------------------------------------
SIX = (("hammered", design("texture.hammered")),
       ("brushed", design(finish=("brushed",))),
       ("bark", design("texture.bark", notes="bark textured band")),
       ("scale", design("texture.scale")),
       ("rigato", design("engraving.hand")),           # engraved: graver lines on the rails
       ("scroll", design("engraving.hand", notes="an engraved acanthus band")))
for kind, spec in SIX:
    src = mesh_of(band_man(w=7.0)) if kind == "scroll" else B
    out, rep = T.step_texture(src, spec, 2 * RI, check_castability=False)
    assert rep["verdict"] == "pass" and [ly["kind"] for ly in rep["layers"]] == [kind], (kind, rep)
    one_closed_body(out)
    _, t, r = surface_points(out)
    inside = np.abs(t) < np.abs(np.asarray(src.vertices)[:, 1]).max() - 0.05
    depth = RO - r[inside]
    deep = float(np.percentile(depth, 99.8))  # a V groove is at full depth only along its tip line
    print(f"{kind}: depth on the solid p99.8 {deep:.3f} mm, max {depth.max():.3f}, share at or over the floor "
          f"{(depth > T.SURVIVE_MIN - 0.006).mean():.0%}")
    assert deep >= T.SURVIVE_MIN - 0.006, f"{kind}: at least SURVIVE_MIN deep (0.006: the CAD band chord sag)"
    assert depth.max() <= 0.31, f"{kind}: not deeper than the texture class"
    assert abs(np.hypot(out.vertices[:, 0], out.vertices[:, 2]).min()
               - np.hypot(src.vertices[:, 0], src.vertices[:, 2]).min()) < 0.01, "ring size kept"

# brushed is separate lines: across the band at one angle, grooves 0.6 apart run all round
out, _ = T.step_texture(B, design(finish=("brushed",)), 2 * RI, check_castability=False)
s, t, r = surface_points(out, 1_500_000)
at = (np.abs(s) < 0.6) & (np.abs(t) < 1.5)
profile = np.array([(RO - r[at & (np.abs(t - y) < 0.02)]).mean() for y in np.arange(-1.5, 1.5, 0.04)])
lines = int((np.diff((profile > 0.05).astype(int)) == 1).sum())
print(f"brushed: {lines} grooves across 3 mm")
assert 4 <= lines <= 6
# satin stays a finish; "satin brushed" is satin
for spec in (design(finish=("satin",)), design("texture.satin_brushed", finish=("satin",), notes="satin brushed")):
    out, rep = T.step_texture(B, spec, 2 * RI, check_castability=False)
    assert out is B and [ly["build"] for ly in rep["layers"]] == ["finish"], rep

# milgrain: beads along both edges, proud of the band and distinct from their neighbours
spec = design("milgrain")
assert [(p["kind"], p["region"]) for p in T.plan_from_spec(spec)] == [("milgrain", "rails")]
out, rep = T.step_texture(B, spec, 2 * RI, check_castability=False)
lr = rep["layers"][0]
one_closed_body(out)
for side in (-1.0, 1.0):
    cut = out.section(plane_origin=(0, side * 1.697, 0), plane_normal=(0, 1, 0))   # the exact profile along the row
    pts = np.vstack([np.linspace(e[i], e[i + 1], 20) for e in cut.discrete for i in range(len(e) - 1)])
    ang, rad = np.arctan2(pts[:, 0], pts[:, 2]) * RO, np.hypot(pts[:, 0], pts[:, 2])
    top = np.array([rad[(np.abs(ang - x) < 0.01) & (rad > RI + 0.6)].max() for x in np.arange(-3, 3, 0.02)])
    print(f"milgrain row {side:+.0f}: proud {top.max() - RO:.3f} mm, crease between beads {top.max() - top.min():.3f}")
    assert top.max() - RO >= T.TEXTURE_MIN and top.max() - top.min() >= T.TEXTURE_MIN
assert lr["beads"] >= 2 * 2 * np.pi * RO / 0.5 and lr["proud_mm"] >= 0.2, lr
assert np.hypot(out.vertices[:, 0], out.vertices[:, 2]).min() >= np.hypot(*B.vertices[:, [0, 2]].T).min() - 1e-3
# a milgrain edge does not take the rails' engraving away
assert [p["kind"] for p in T.plan_from_spec(design("engraving.hand", "milgrain"))] == ["milgrain", "rigato"]
# under 0.4 a note; a stone's zone gets no bead
assert T.milgrain_layer(B, {"bead_d": 0.3}, T.BandChart(radius=RO))[1]["build"] == "finish"
top_pt = np.array([0.0, 0.0, RO])
zone = lambda P: np.linalg.norm(P - top_pt, axis=1) < 2.5   # noqa: E731
kept, rk = T.step_texture(B, spec, 2 * RI, protect=zone, check_castability=False)
assert rk["layers"][0]["beads"] < lr["beads"]
ball = m3d.Manifold.sphere(2.0, 48).translate(tuple(top_pt))


def volume_in(mesh, where):
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    return (man ^ where).volume()


assert abs(volume_in(kept, ball) - volume_in(B, ball)) < 1e-3, "no bead in the stone's zone"

# a flat pendant's milgrain runs round its face
disc = mesh_of(m3d.Manifold.cylinder(2.0, 12.5, 12.5, 128))
flat = {"piece": {"category": "pendant", "type": "pendant"}, "techniques": ["milgrain"], "metal": {"finish": []}}
out, rep = T.step_texture(disc, flat, check_castability=False)
one_closed_body(out)
print(f"pendant milgrain: {rep['layers'][0]['beads']} beads, top z {out.vertices[:, 2].max():.3f}")
assert out.vertices[:, 2].max() >= 2.0 + T.TEXTURE_MIN and rep["layers"][0]["beads"] > 100

# --- SURFACE-16: the face of a flat pendant, not its rim ---------------------------------------------------------
pend = {"piece": {"category": "pendant", "type": "pendant"}, "techniques": ["texture.hammered"],
        "metal": {"finish": ["hammered"]}}
out, rep = T.step_texture(disc, pend, check_castability=False)
one_closed_body(out)
h = out.metadata["texture_h"]
base = T.base_of(out)
V, N = base.vertices, base.vertex_normals
rad = np.hypot(V[:, 0], V[:, 1])
front = (N[:, 2] > 0.9) & (V[:, 2] > 1.999)
share = float((np.abs(h[front & (rad < 12)]) > 0.01).mean())
rim = (np.abs(N[:, 2]) < 0.2) & (rad > 12.4) & (V[:, 2] < 1.8)     # the border fade stays at the edge
print(f"disc pendant: front textured {share:.0%}, front_share {rep['front_share']:.0%}, rim moved "
      f"{(np.abs(h[rim]) > 0.01).mean():.0%}")
assert rep["verdict"] == "pass" and share >= 0.6 and rep["front_share"] >= 0.6
assert np.abs(h[rim]).max() < 1e-9, "the rim is not textured"
quarter = np.asarray(disc.vertices)[:, 0] < -6          # the texture reaches only a corner of the face
disc_fine = T.refine(disc, np.ones(len(disc.faces), bool), 0.4)[0]
out, rep = T.step_texture(disc_fine, pend, layers=[{"kind": "hammered", "region": (
    disc_fine.vertices[:, 0] < -6).astype(float)}], check_castability=False)
print(f"partial face: {rep['verdict']}, {rep.get('why')}")
assert rep["verdict"] == "fail" and rep["front_share"] < 0.5

# --- SURFACE-17: whole words, not denied --------------------------------------------------------------------------
for note in ("not hammered, smooth polished band", "further detail", "fully furnished", "bark-free", "embarked",
             "no milgrain", "a smooth band without any hammering", "never brushed"):
    assert T.plan_from_spec({"piece": {"category": "ring"}, "notes": note}) == [], note
for note, kind in (("hammered band", "hammered"), ("no stones, hammered band", "hammered"),
                   ("bark textured", "bark"), ("brushed band", "brushed"), ("millgrain edges", "milgrain")):
    assert [p["kind"] for p in T.plan_from_spec({"piece": {"category": "ring"}, "notes": note})] == [kind], note

# --- SURFACE-18: a signet's shank keeps its textures; stones are not cut into --------------------------------------
shank = m3d.Manifold.cylinder(6, 11, 11, 96).translate((0, 0, -3)).rotate((90, 0, 0))
head = m3d.Manifold.cube((10, 8, 3.5), True).translate((0, 0, 10.5))
bore = m3d.Manifold.cylinder(20, RI, RI, 96).translate((0, 0, -10)).rotate((90, 0, 0))
signet = mesh_of((shank + head) - bore)
spec = {"piece": {"category": "ring", "type": "ring.signet"}, "head": {"style": "head.signet"},
        "techniques": ["texture.hammered", "enamel.champleve"], "metal": {"finish": ["hammered", "satin"]}}
side = np.array([11.0, 0.0, 0.0])        # a stone beside the shank
table = np.array([4.0, 0.0, 12.25])      # and one on the table's edge, across the enamel channel
zones = lambda P: (np.linalg.norm(P - side, axis=1) < 2.3) | (np.linalg.norm(P - table, axis=1) < 1.5)  # noqa: E731
out, rep = T.step_texture(signet, spec, 2 * RI, protect=zones, check_castability=False)
one_closed_body(out)
kinds = [ly["kind"] for ly in rep["layers"]]
print(f"signet: {rep['verdict']}, layers {kinds}, volume {signet.volume:.1f} → {out.volume:.1f}")
assert rep["verdict"] == "pass" and {"groove", "hammered", "satin"} <= set(kinds)
for c, rr in ((side, 2.0), (table, 1.2)):
    ball = m3d.Manifold.sphere(rr, 48).translate(tuple(c))
    assert abs(volume_in(out, ball) - volume_in(signet, ball)) < 2e-3, f"the stone zone at {c} is untouched"
free, _ = T.step_texture(signet, spec, 2 * RI, check_castability=False)
ball = m3d.Manifold.sphere(1.2, 48).translate(tuple(table))
assert volume_in(signet, ball) - volume_in(free, ball) > 0.02, "without the stone the channel crosses there"
P, _ = trimesh.sample.sample_surface(out, 400_000, seed=1)
low = P[(P[:, 2] < -5) & (np.hypot(P[:, 0], P[:, 2]) > RI + 1.0) & (np.abs(P[:, 1]) < 2.5)]
assert np.percentile(11 - np.hypot(low[:, 0], low[:, 2]), 99) >= T.TEXTURE_MIN, "the shank is hammered"

# --- SF-04: an engraving refused for thin metal is not a pass -----------------------------------------------------
thin = trimesh.creation.box([14, 11, 0.8])
thin.apply_translation((0, 0, 10))
spec_thin = {"piece": {"category": "ring", "type": "ring.signet"}, "head": {"style": "head.signet"},
             "shank": {}, "techniques": ["enamel.champleve"]}
_, rep = T.step_texture(thin, spec_thin, check_castability=False)
assert [ly["verdict"] for ly in rep["layers"]] == ["fail"] and rep["verdict"] == "fail", rep
print("thin signet table: the refused channel is a fail")

# --- SURFACE-25: castability runs only where they decide something ------------------------------------------------
calls = []
real = T.castability_of
T.castability_of = lambda m, ring: calls.append(m is B) or ("pass", [])
out, rep = T.step_texture(B, design("texture.hammered"), 2 * RI)
assert calls == [False] and rep["castability"]["runs"] == 1, "a clean result needs no input run"
verdicts = iter([("warn", ["thin"])])
calls.clear()
T.castability_of = lambda m, ring: calls.append(m is B) or next(verdicts)
out, rep = T.step_texture(B, design("texture.hammered"), 2 * RI, baseline={"verdict": "warn", "failing": ["thin"]})
assert out is not B and calls == [False] and rep["castability"]["before"] == "warn", "the caller's baseline is used"
T.castability_of = real

# --- a narrow region on a coarse CAD band is textured -------------------------------------------------------------
out, rep = T.apply_layers(B, [{"kind": "rigato", "region": "rails"}], ring=True, max_faces=800_000)
print(f"rails on a CAD band: {rep['depth_mm']}")
assert rep["depth_mm"]["max"] >= T.SURVIVE_MIN - 0.006
one_closed_body(out)
print("texture geometry: all checks passed")
