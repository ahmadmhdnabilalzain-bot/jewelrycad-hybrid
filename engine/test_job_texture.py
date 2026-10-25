"""Run: uv run python engine/test_job_texture.py  (offline, synthetic, about a minute)

The job's texture step (job.step_texture → texture.step_texture, #141/#143): a hammered band with a stone set on its
top. The texture is cut on the band, the metal round the stone's seat (girdle radius + job.SEAT_GUARD_MM) is left
exactly as it was, the bore is untouched and the result is one closed solid. Without stones the whole band is cut; an inlay cell is guarded like a seat.
"""
import manifold3d as m3d
import numpy as np
import trimesh

import export
import job
import texture as T


def band(ri=8.66, ro=10.46, w=4.0, seg=96):
    """A plain CAD band, canonical ring frame: finger axis Y, bore at the origin (as in test_texture)."""
    o = m3d.Manifold.cylinder(w, ro, ro, seg).translate((0, 0, -w / 2))
    i = m3d.Manifold.cylinder(w + 2, ri, ri, seg).translate((0, 0, -w / 2 - 1))
    m = (o - i).rotate((90, 0, 0)).to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


B = band()

hammered = {"piece": {"category": "ring", "type": "ring.band.wide"}, "shank": {"width_class": "wide"},
            "techniques": ["texture.hammered"], "metal": {"finish": ["high_polish"]}, "notes": "hammered gold band"}
assert [p["kind"] for p in T.plan_from_spec(hammered)] == ["hammered"]

top = np.array([0.0, 0.0, 10.46])     # the band's top (finger axis Y, bore at the origin)
gem = export.Stone("round", (3.0,), tuple(top))
guard = 0.5 * 3.0 + job.SEAT_GUARD_MM

out, rep = job.step_texture(B, hammered, 17.32, [gem])
assert out is not B and rep["verdict"] == "pass", rep
assert T.solid_ok(out), "one closed solid"
h = out.metadata["texture_h"]
V = np.asarray(out.vertices)
d = np.linalg.norm(V - top, axis=1)
for m in (0.0, 0.2):
    print(f"  |h| within guard - {m}: {np.abs(h[d < guard - m]).max():.5f} mm")
print(f"with a stone: {len(out.faces)} faces, |h| max {np.abs(h).max():.3f} mm")
# the weight smoothing fades the texture ≤ 0.2 mm into the guard: the metal ≤ 0.6 mm round the girdle is untouched
assert np.abs(h[d < guard - 0.2]).max() < 1e-6, "the metal round the stone's seat is never textured"
assert np.abs(h[d > guard + 1.0]).max() > 0.05, "the band away from the stone is hammered"
r = np.hypot(V[:, 0], V[:, 2])
assert abs(r.min() - np.hypot(B.vertices[:, 0], B.vertices[:, 2]).min()) < 0.01, "the ring size is kept"

bare, rep0 = job.step_texture(B, hammered, 17.32)
h0 = bare.metadata["texture_h"]
d0 = np.linalg.norm(np.asarray(bare.vertices) - top, axis=1)
assert np.abs(h0[d0 < guard - 0.1]).max() > 0.05, "without stones the top is hammered too"

# an inlay cell (enamel, onyx; job step `inlays`) is guarded like a seat: its solid's extent + SEAT_GUARD_MM
cell = trimesh.creation.box((2.0, 2.0, 0.6))
cell.apply_translation(top)
inl, _ = job.step_texture(B, hammered, 17.32, (), [('enamel cell 1', cell, {'material': 'enamel'})])  # as step_inlays
hi = inl.metadata["texture_h"]
di = np.linalg.norm(np.asarray(inl.vertices) - top, axis=1)
assert np.abs(hi[di < 1.0 + job.SEAT_GUARD_MM - 0.2]).max() < 1e-6, "the metal round an inlay cell is never textured"
print("job texture: all checks passed")

# a float32 pinch left by a seat / gallery boolean (one edge on 4 faces; manifold3d still accepts the solid, as on
# CB07's gate mesh) must not veto the texture: the layer is kept when it opens no new edge
c1 = trimesh.creation.box((1, 1, 1))
c1.apply_translation((0.5, 12.0, 0.5))
c2 = trimesh.creation.box((1, 1, 1))
c2.apply_translation((-0.5, 12.0, -0.5))
pV = np.vstack([B.vertices, c1.vertices, c2.vertices])
n1, n2 = len(B.vertices), len(B.vertices) + len(c1.vertices)
pF = np.vstack([B.faces, c1.faces + n1, c2.faces + n2])
for j in range(len(c2.vertices)):   # weld c2's two corners on the shared edge onto c1's: one edge on 4 faces
    k = np.flatnonzero(np.linalg.norm(c1.vertices - c2.vertices[j], axis=1) < 1e-9)
    if len(k):
        pF[pF == n2 + j] = n1 + k[0]
pinched = trimesh.Trimesh(pV, pF, process=False)
assert T.bad_edges(pinched) == 1 and not pinched.is_watertight and T.solid_ok(pinched)
assert T.keeps_solid(pinched, pinched), "a pinch the input already had is no reason to drop the texture"
assert not T.keeps_solid(B, pinched), "a pinch the texture made is"
out, rep = T.step_texture(pinched, hammered, 17.32, check_castability=False)
print(f"pinched input: {rep['verdict']}, broken edges {T.bad_edges(pinched)} → {T.bad_edges(out)}")
assert out is not pinched and rep["verdict"] == "pass" and T.keeps_solid(pinched, out), rep.get("kept")
print("job texture: pinch checks passed")
