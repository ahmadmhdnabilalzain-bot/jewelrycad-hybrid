"""Run: uv run python engine/test_job_finish.py  (offline, synthetic, a few minutes)

job.step_finish (#312): the house finish (engine/finish.py) runs on the metal that is still the Tripo skin and
leaves the CAD alone. A wobbly AI-like ring band (the AI form) gets a CAD seat cut into its top and a CAD bead
block added on a shoulder; the step must:
- tell the skin from the CAD (job.on_skin, exact near its threshold);
- leave every CAD face and the metal round the stone where it was;
- polish the skin (the wobble goes), keep the finger hole (±job.FINISH_ID_MM, checked by the cheap bore bound, then
  re-measured exactly here) and the volume;
- skip a piece that is all CAD (a whole-ring rebuild).
"""
from types import SimpleNamespace

import manifold3d as m3
import numpy as np
import trimesh
from skimage.measure import marching_cubes

import finish_surface as FM
import job

R_IN, R_OUT, HALF_W = 6.0, 7.3, 1.1  # ring band, mm (finger axis Y, ID 12)


def band(X, Y, Z, r=0.35):
    """Rounded rectangular-section band (SDF, negative inside)."""
    rad = np.hypot(X, Z)
    mid, half = 0.5 * (R_IN + R_OUT), 0.5 * (R_OUT - R_IN)
    q = np.stack([np.abs(rad - mid) - (half - r), np.abs(Y) - (HALF_W - r)], -1)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def sdf_mesh(f, lo, hi, pitch):
    ax = [np.arange(a, b + pitch / 2, pitch) for a, b in zip(lo, hi)]
    X, Y, Z = np.meshgrid(*ax, indexing="ij")
    v, faces, _, _ = marching_cubes(f(X, Y, Z), 0.0, spacing=(pitch,) * 3, allow_degenerate=False)
    m = trimesh.Trimesh(v + np.array(lo), faces[:, ::-1], process=True)
    if m.volume < 0:
        m.invert()
    return m


def wobble(m, amp=0.008, wl=0.3, seed=0):
    rng = np.random.default_rng(seed)
    V = np.asarray(m.vertices, float)
    h = np.zeros(len(V))
    for _ in range(12):
        k = rng.normal(size=3)
        k *= 2 * np.pi / (wl * (0.7 + 0.6 * rng.random())) / np.linalg.norm(k)
        h += np.sin(V @ k + rng.random() * 6.28)
    h *= amp / np.sqrt(6)
    return trimesh.Trimesh(V + h[:, None] * m.vertex_normals, m.faces, process=False)


def to_m3(t):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(t.vertices, np.float32),
                               tri_verts=np.asarray(t.faces, np.uint32)))


def to_tm(man):
    g = man.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


L = R_OUT + 0.2
ai = wobble(sdf_mesh(band, (-L, -HALF_W - 0.2, -L), (L, HALF_W + 0.2, L), 0.09))
assert ai.is_watertight

# CAD: a seat cut into the top of the band (a 1.6 mm stone) and a bead block welded onto a side shoulder
gem = SimpleNamespace(position=(0.0, 0.0, R_OUT - 0.4), dims=(1.6, 1.6, 1.0))
seat = m3.Manifold.cylinder(2.0, 0.75, 0.75, 48).translate([0, 0, R_OUT - 0.6])
block = m3.Manifold.cube([0.8, 0.8, 0.8], True).translate([R_OUT * 0.7071 + 0.2, 0, R_OUT * 0.7071 + 0.2])
mesh = to_tm((to_m3(ai) - seat) + block)
assert mesh.is_watertight

# --- on_skin: the AI form's own surface yes, a point 0.1 mm off it no ------------------------------------------------
skin = job.on_skin(ai)
P, fi = trimesh.sample.sample_surface(ai, 2000, seed=1)
assert skin(P).all(), "points on the AI form read as skin"
assert not skin(P + 0.1 * ai.face_normals[fi]).any(), "points 0.1 mm off the AI form read as CAD"

# --- the step ---------------------------------------------------------------------------------------------------
spec = {"ring": True, "symmetry": None}
id_target = float(job.module('shank').measure_id(mesh))
out, rep = job.step_finish(mesh, ai, spec, gems=[gem], target_id=id_target)
print({k: rep.get(k) for k in ("applied", "kept_up_to", "protected_faces", "faces_in", "faces_out", "skin_share",
                               "tries", "volume_change", "seconds", "verdict", "why")})
assert rep["applied"], rep.get("why") or rep.get("ladder")
assert 0.5 < rep["skin_share"] < 0.99, "most of the band is skin; the seat, block and stone zone are not"
assert rep["protected_faces"] > 0
assert all(t["id_check"] == "bound" for t in rep["tries"] if t["applied"]), rep["tries"]  # no exact re-measure
assert "before" not in rep and "after" not in rep, "the job does not score the finish (job.FINISH_MEASURE)"
id_out = float(job.module('shank').measure_id(out))
assert abs(id_out - id_target) <= job.FINISH_ID_MM, (id_target, id_out)
assert abs(out.volume / mesh.volume - 1) < 0.01 and out.is_watertight

# CAD and the stone zone stay put: every output vertex there lies on the input surface
cad_pts = out.vertices[np.linalg.norm(out.vertices - np.array(gem.position), axis=1) < 0.5 * 1.6 + job.SEAT_GUARD_MM - 0.1]
blk = out.vertices[np.all(np.abs(out.vertices - [R_OUT * 0.7071 + 0.2, 0, R_OUT * 0.7071 + 0.2]) < 0.41, axis=1)
                   & (np.hypot(out.vertices[:, 0], out.vertices[:, 2]) > R_OUT + 0.1)]  # the block, not the band's skin
for name, pts in (("seat", cad_pts), ("block", blk)):
    assert len(pts) >= (20 if name == "seat" else 4), name  # the block is protected, so refine_local leaves its corners
    _, d, _ = trimesh.proximity.closest_point(mesh, pts)
    assert d.max() < 2e-3, f"{name}: CAD moved by {d.max():.4f} mm"

# the skin is polished: the wobble reads lower on the finished band
n0 = FM.curvature_noise(mesh)["noise_um"]
n1 = FM.curvature_noise(out)["noise_um"]
print(f"skin noise {n0} → {n1} µm")
assert n1 < 0.7 * n0, (n0, n1)

# --- all CAD: nothing to finish ------------------------------------------------------------------------------------
other = trimesh.creation.box((30, 30, 30))
try:
    job.step_finish(mesh, other, spec, target_id=id_target)
    raise AssertionError("a piece with no Tripo skin must be skipped")
except job.Skip:
    pass
print("test_job_finish: OK")
