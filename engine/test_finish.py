"""Run: uv run python engine/test_finish.py  (offline, synthetic known-answer shapes, a few minutes)

engine/finish.py + engine/finish_surface.py on shapes whose right answer is known:
- a sharp-edged block with an AI-like wobble: polish removes the noise and keeps the edges;
- the same block with soft (rounded) edges: sharpen re-cuts them; a sphere (uniform curvature) is not faceted;
- a row of uneven beads on a plate: regularise evens their size and pitch;
- a lopsided symmetric ring: exact_mirror makes it exactly symmetric; an asymmetric one is left alone;
- apply: gauges kept (volume restored, watertight), non-watertight input refused, protect mask honoured.
"""
import numpy as np
import trimesh
from skimage.measure import marching_cubes

import finish as Fi
import finish_surface as FM


def sdf_mesh(f, lo, hi, pitch):
    """Watertight mesh of the zero set of an SDF f(x, y, z) (negative inside) on a grid."""
    ax = [np.arange(a, b + pitch / 2, pitch) for a, b in zip(lo, hi)]
    X, Y, Z = np.meshgrid(*ax, indexing="ij")
    v, faces, _, _ = marching_cubes(f(X, Y, Z), 0.0, spacing=(pitch,) * 3, allow_degenerate=False)
    m = trimesh.Trimesh(v + np.array(lo), faces[:, ::-1], process=True)
    if m.volume < 0:
        m.invert()
    return m


def rounded_box(r, half=(2.0, 1.5, 1.0)):
    h = np.array(half) - r
    def f(X, Y, Z):
        q = np.stack([np.abs(X) - h[0], np.abs(Y) - h[1], np.abs(Z) - h[2]], -1)
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r
    return f


def wobble(m, amp=0.006, wl=0.25, seed=0):
    """AI-like surface noise: a sum of random plane waves along the normals (amp RMS-ish, wavelength wl)."""
    rng = np.random.default_rng(seed)
    V = np.asarray(m.vertices, float)
    h = np.zeros(len(V))
    for _ in range(12):
        k = rng.normal(size=3)
        k *= 2 * np.pi / (wl * (0.7 + 0.6 * rng.random())) / np.linalg.norm(k)
        h += np.sin(V @ k + rng.random() * 6.28)
    h *= amp / np.sqrt(6)
    return trimesh.Trimesh(V + h[:, None] * m.vertex_normals, m.faces, process=False)


# --- 1. polish: noise down, edges kept --------------------------------------------------------------------------
block = sdf_mesh(rounded_box(0.03), (-2.3, -1.8, -1.3), (2.3, 1.8, 1.3), 0.03)
noisy = wobble(block)
n_clean = FM.curvature_noise(block)["noise_um"]
n_noisy = FM.curvature_noise(noisy)["noise_um"]
pol, rp = Fi.polish(noisy)
n_pol = FM.curvature_noise(pol)["noise_um"]
e_noisy, e_pol = FM.edge_crispness(noisy)["edge_radius_mm"], FM.edge_crispness(pol)["edge_radius_mm"]
print(f"polish: noise clean {n_clean} / noisy {n_noisy} / polished {n_pol} µm; edge radius {e_noisy} → {e_pol} mm; {rp}")
assert n_noisy > 3 * n_clean, "the wobble must read as noise"
assert n_pol < 0.5 * n_noisy, "polish removes most of the noise"
assert e_pol <= 1.25 * e_noisy, "polish does not soften the sharp edges"
assert rp["max_move_mm"] <= Fi.POLISH_CAP + 1e-9
assert abs(pol.volume / noisy.volume - 1) < 0.03 and pol.is_watertight  # apply() restores the volume exactly

# --- 2. sharpen: soft edges re-cut; a sphere stays round ---------------------------------------------------------
# Tripo's soft edge: a crisp edge blurred (curvature peaked at the edge, flat flanks), not a circular fillet (a
# fillet has uniform curvature and is indistinguishable from an intended round edge, so it is left alone)
soft = block.copy()
trimesh.smoothing.filter_taubin(soft, lamb=0.5, nu=-0.53, iterations=15)
e_soft = FM.edge_crispness(soft)["edge_radius_mm"]
def crisp(m):
    """The crisp-detail stage as apply runs it: two-flank snap, then the unsharp mask."""
    a, ra = Fi.sharpen(m)
    b, rb = Fi.unsharp(a)
    return b, {"sharpen": ra, "unsharp": rb}


sh, rs = crisp(soft)
e_sh = FM.edge_crispness(sh)["edge_radius_mm"]
print(f"sharpen: edge radius soft {e_soft} → {e_sh} mm (crisp block {FM.edge_crispness(block)['edge_radius_mm']}); {rs}")
assert e_sh < 0.88 * e_soft, "the soft edges come back crisper"
assert sh.is_watertight
sphere = trimesh.creation.icosphere(subdivisions=6, radius=1.2)
sp, rsp = crisp(sphere)
moved = np.abs(np.linalg.norm(sp.vertices, axis=1) - 1.2).max()
print(f"sharpen on a sphere: {rsp['sharpen']['edge_faces']} edge faces, max radial change {moved:.4f} mm")
assert rsp["sharpen"]["edge_frac"] < 0.01 and moved < 0.01, "uniform curvature is not faceted"

# --- 2b. thin walls keep their gauge (a fin, a wire, a toe: both skins are feature regions) --------------------
fin = trimesh.creation.box((5.0, 5.0, 0.35))
fin, _ = Fi.subdivide_to(fin, 0.04)
fin = wobble(fin, amp=0.01, wl=0.2)
w0 = Fi.wall_thickness(fin)
inner = (np.abs(fin.vertices[:, 0]) < 2.0) & (np.abs(fin.vertices[:, 1]) < 2.0)
f3, rf = Fi.apply(fin, {"ring": False, "symmetry": None}, check_castability=False, measure=False,
                  steps=("polish", "sharpen"))
assert rf["applied"]
w3 = Fi.wall_thickness(f3)
t0, t3 = np.percentile(w0[inner], 2), np.percentile(w3[inner], 2)
print(f"thin wall: p2 {t0:.3f} → {t3:.3f} mm")
assert t3 >= 0.9 * t0, "finishing never thins a wall by more than 10 %"

# --- 3. regularise: uneven beads → one size, even pitch ----------------------------------------------------------
rng = np.random.default_rng(3)
xs = np.cumsum(0.75 + rng.uniform(-0.16, 0.16, 12))
xs -= xs.mean()
rad = 0.3 * (1 + rng.uniform(-0.18, 0.18, 12))
def beads_sdf(X, Y, Z):
    d = np.maximum(np.abs(Z) - 0.5, np.maximum(np.abs(X) - 5.5, np.abs(Y) - 1.2))  # plate 11 x 2.4 x 1
    for x, r in zip(xs, rad):
        d = np.minimum(d, np.sqrt((X - x) ** 2 + Y ** 2 + (Z - 0.5 + 0.4 * r) ** 2) - r)
    return d
plate = sdf_mesh(beads_sdf, (-5.8, -1.5, -0.8), (5.8, 1.5, 1.1), 0.025)
before = FM.regularity(FM.family(FM.find_elements(plate, "beads")))
reg, rr = Fi.regularise(plate)
after = FM.regularity(FM.family(FM.find_elements(reg, "beads")))
print(f"regularise: before {before}\n            after  {after}\n            {rr['beads']}")
assert before["n"] >= 10 and before["cv_size"] > 0.05 and before["cv_spacing"] > 0.08
assert after["n"] >= 10
assert after["cv_size"] < 0.6 * before["cv_size"] and after["cv_spacing"] < 0.6 * before["cv_spacing"]
assert reg.is_watertight
assert rr["beads"]["clipped_share"] <= Fi.MAX_CLIPPED and rr["beads"]["flipped_share"] <= Fi.MAX_FLIPPED
# a family the cap model cannot reach (here a cap far below the beads' moves) is left as it is, not folded (#312)
stuck, rs = Fi.regularise(plate, cap=0.01)
print(f"regularise, cap 0.01 mm: {rs['beads'].get('why')}")
assert not rs["beads"]["applied"] and rs["beads"]["clipped_share"] > Fi.MAX_CLIPPED
assert np.array_equal(np.asarray(stuck.vertices), np.asarray(plate.vertices))
T0 = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
T1 = T0.copy()
T1[2] = [0, -1, 0]  # the first triangle's apex pulled across its base: turned over; the second only stretched
assert Fi._flipped(T0, T1, np.array([[0, 1, 2], [1, 3, 2]]), np.arange(4)) == 0.5

# --- 4. exact mirror symmetry -----------------------------------------------------------------------------------
def ring(head_x=0.0, lump=0.0):
    band = trimesh.creation.torus(major_radius=9.6, minor_radius=1.0, major_sections=128, minor_sections=32)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    head = trimesh.creation.icosphere(subdivisions=4, radius=2.4)
    head.apply_translation([head_x, 0, 11.0])
    parts = [band, head]
    if lump:
        k = trimesh.creation.icosphere(subdivisions=3, radius=lump)
        k.apply_translation([2.0, 0, 10.6])
        parts.append(k)
    import manifold3d as m3
    man = None
    for p in parts:
        q = m3.Manifold(m3.Mesh(vert_properties=np.asarray(p.vertices, np.float32), tri_verts=np.asarray(p.faces, np.uint32)))
        man = q if man is None else man + q
    o = man.to_mesh()
    return trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
lop = ring(head_x=0.15, lump=0.9)            # one shoulder fatter: Tripo's lopsidedness, motifs on both sides
sym_before = FM.symmetry_error(lop)["symmetry_rms_mm"]
mir, rm = Fi.exact_mirror(lop, "mirror", ring=True)
sym_after = FM.symmetry_error(mir)["symmetry_rms_mm"]
print(f"mirror: rms {sym_before} → {sym_after} mm; applied {rm['applied']}, harm {rm.get('harm')}")
assert rm["applied"] and sym_after < 0.5 * sym_before and mir.is_watertight
off, ro = Fi.exact_mirror(ring(head_x=3.5), "none", ring=True)
assert not ro["applied"] and off.faces.shape == ring(head_x=3.5).faces.shape, "an asymmetric reading is never mirrored"

# a half with no noise at all is the best half, not an unmeasured one (CADLIB-25)
real_noise, first = FM.curvature_noise, []
FM.curvature_noise = lambda m, **k: first.append(1) or {"noise_um": 0.0 if len(first) == 1 else 5.0}
try:
    _, rz = Fi.exact_mirror(lop, "mirror", ring=True)
finally:
    FM.curvature_noise = real_noise
assert rz["keep_side"] == 1, rz

# mirroring never moves protected CAD (SURFACE-15): a 3 mm seat 0.2 mm off the plane keeps its place and its width
import manifold3d as m3d  # noqa: E402
q = lop.copy()
seat = m3d.Manifold.cylinder(4.0, 1.5, 1.5, 64).translate([0.2, 0, 11.5])
o = (m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(q.vertices, np.float32), tri_verts=np.asarray(q.faces, np.uint32)))
     - seat).to_mesh()
seated = trimesh.Trimesh(np.asarray(o.vert_properties)[:, :3], np.asarray(o.tri_verts), process=False)
in_seat = lambda C: (np.hypot(C[:, 0] - 0.2, C[:, 1]) < 1.51) & (C[:, 2] > 11.4)
width = lambda m: np.ptp(m.vertices[(np.abs(np.hypot(m.vertices[:, 0] - 0.2, m.vertices[:, 1]) - 1.5) < 0.45)
                                    & (m.vertices[:, 2] > 11.49) & (m.vertices[:, 2] < 12.3)][:, 0])
kw = dict(check_castability=False, measure=False, steps=("polish", "symmetry"), max_edge=0.3)
kept, rk = Fi.apply(seated, {"ring": True, "symmetry": "mirror"}, protect=in_seat, **kw)
assert not rk["steps"]["symmetry"]["applied"] and abs(width(kept) - width(seated)) < 0.005, rk["steps"]["symmetry"]
free, rf = Fi.apply(seated, {"ring": True, "symmetry": "mirror"}, **kw)
assert rf["steps"]["symmetry"]["applied"], rf["steps"]["symmetry"]   # the same ring without protection is mirrored

# a mirror that fails a guard costs the symmetry only: the polish is kept (CADLIB-25)
real_mirror = Fi.exact_mirror
Fi.exact_mirror = lambda m, *a, **k: (trimesh.Trimesh(m.vertices * 1.2, m.faces, process=False), {"applied": True})
try:
    pol, rp = Fi.apply(lop, {"ring": True, "symmetry": "mirror"}, **kw)
finally:
    Fi.exact_mirror = real_mirror
assert rp["applied"] and rp["kept_up_to"] == "polish" and not rp["steps"]["symmetry"]["applied"], rp

# --- 5. apply: guards ---------------------------------------------------------------------------------------------
out, rep = Fi.apply(noisy, {"ring": False, "symmetry": None}, check_castability=False, measure=False)
print(f"apply: applied {rep['applied']}, volume change {rep['volume_change']}, steps {list(rep['steps'])}")
assert rep["applied"] and abs(rep["volume_change"]) <= Fi.MAX_VOLUME_CHANGE and out.is_watertight
assert FM.curvature_noise(out)["noise_um"] < 0.5 * n_noisy
broken = trimesh.Trimesh(noisy.vertices, noisy.faces[:-10], process=False)
same, rb = Fi.apply(broken, {"ring": False}, check_castability=False, measure=False)
assert same is broken and not rb["applied"], "a non-watertight input is returned unchanged"
# a reading that names no repeated elements skips regularise (H1, H6: ~1-2 min refused every time, #312);
# no reading (no `techniques`) runs it, and one that names milgrain does
assert Fi.names_repeated({"ring": False}) is None
assert Fi.names_repeated({"techniques": []}) is False and Fi.names_repeated({"techniques": ["milgrain"]}) is True
_, rsk = Fi.apply(noisy, {"ring": False, "symmetry": None, "techniques": ["engraving.hand"]}, check_castability=False,
                  measure=False)
assert rsk["applied"] and rsk["steps"]["regularise"] == {
    "applied": False, "why": "the reading names no beads, milgrain, granulation or scales"}
keep = noisy.triangles_center[:, 0] > 0.5
prot, rpr = Fi.apply(noisy, {"ring": False, "symmetry": None}, protect=keep, check_castability=False, measure=False,
                     steps=("polish", "sharpen"))
fv = np.unique(noisy.faces[keep].ravel())
if rpr["subdivided"] == 0:
    assert np.allclose(prot.vertices[fv], noisy.vertices[fv], atol=0.002), "protected faces stay where they were"
# the printer bar no worse (#312): CB08's clean skin read turn 4.49 deg before the finish and 7.71 after
ok_m = {"chord_um": {"p95": 3.8}, "detail_edge_mm": {"p95": 0.04}, "turn_deg": 24.0, "turn_surface_deg": 4.49}
rough = ok_m | {"turn_surface_deg": 7.71}
assert Fi.printer_not_worse(ok_m, ok_m) == (True, [])
okp, why = Fi.printer_not_worse(ok_m, rough)
assert not okp and why == ["printer turn p95 7.71 deg > 5.0 (passed before)"], why
assert Fi.printer_not_worse(rough, rough | {"turn_surface_deg": 9.0})[0], "a grade failed before may stay failed"
real = Fi.D.measure
try:  # every rung roughens a passing turn: the ladder refuses each and the input comes back
    Fi.D.measure = lambda m, *a, **k: ok_m if m is noisy else rough
    same2, rpt = Fi.apply(noisy, {"ring": False, "symmetry": None}, check_castability=False, measure=False,
                          check_printer=True)
finally:
    Fi.D.measure = real
assert same2 is noisy and not rpt["applied"] and rpt["printer_input"]["turn"], rpt.get("why")
assert all("printer turn" in p for t in rpt["ladder"] for p in t["problems"]), rpt["ladder"]
# baseline (#312): step_finish's two tries share the input's castability and printer measure, measured once
calls = []
real_c = Fi.castability
try:
    Fi.D.measure = lambda m, *a, **k: calls.append(("printer", m is noisy)) or ok_m
    Fi.castability = lambda m, ring=True: calls.append(("cast", m is noisy)) or {"verdict": "warn", "checks": {}}
    base = {}
    for _ in range(2):
        _, rbl = Fi.apply(noisy, {"ring": False, "symmetry": None}, measure=False, steps=("polish",), baseline=base)
        assert rbl["applied"] and rbl["castability_input"]["verdict"] == "warn", rbl.get("why")
finally:
    Fi.D.measure, Fi.castability = real, real_c
assert calls.count(("cast", True)) == 1 and calls.count(("printer", True)) == 1, calls
assert set(base) == {"castability", "printer"} and calls.count(("cast", False)) == 2, calls
# SF-10: a groove at the casting floor (0.3 wide; 0.15 to 0.2 deep) keeps its depth through the whole finish. Finer lines
# soften (0.15 x 0.05 keeps 68 %): they are under the floor and as small as the AI's wobble, which polish removes.
for depth in (0.15, 0.2):
    def hatched(X, Y, Z, depth=depth):
        slab = np.maximum.reduce([np.abs(X) - 3, np.abs(Y) - 1.2, np.abs(Z) - 0.6])
        cut = (Z - (0.6 - depth)) - np.abs((X + 0.3) % 0.6 - 0.3) * depth / 0.15
        return np.maximum(slab, np.where(np.abs(X) < 2.4, cut, -10))
    grooved = sdf_mesh(hatched, (-3.2, -1.4, -0.8), (3.2, 1.4, 0.8), 0.02)
    finished, rg = Fi.apply(grooved, {"ring": False, "symmetry": None}, check_castability=False, measure=False)

    def deep(m):
        at = np.c_[np.arange(-1.8, 1.81, 0.01), np.full(361, 0.013), np.full(361, 5.0)]
        hit, _, _ = m.ray.intersects_location(at, np.tile((0, 0, -1.0), (361, 1)), multiple_hits=False)
        return float(np.ptp(hit[:, 2]))
    assert rg["applied"] and deep(finished) >= 0.9 * deep(grooved), (depth, deep(grooved), deep(finished), rg.get("why"))

print("ok")
