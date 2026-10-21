"""Self-check for engine/hidden_sides.py (issue #75, synthetic part).

1. Signet seen from the top: the AI mesh has a face over a thin invented shank (1.0 thick, like CB08). The
   convention completes it: 'wide' 4.0 × 1.6 at the bottom, the ID kept, one watertight body, marked inferred.
2. Bilateral head seen from one side: the AI mesh lost the far ear (an occluded part, like CB09's leaf). With
   `symmetry: mirror` the far half of the head becomes the mirror of the near half: the ear is back.
3. A ring whose shank the photo shows is left alone.
Run: uv run python engine/test_hidden_sides.py"""
import manifold3d as m3d
import numpy as np
import trimesh

import hidden_sides as H
import judge as J
import photo_map
import seats
import shank as S

ID = 17.3
# shank.make_shank builds the finger axis along +Y through the origin; passing the hole skips measuring it
# (shank.find_finger_hole, ≈ 10 s a call, is checked by its own self-check)
HOLE = S.FingerHole(ID, np.array([0, 1.0, 0]), np.zeros(3), np.array([0, 0, 1.0]))


def photo(mesh, view, size=640):
    pts, nrm = J.sample_surface(mesh, 1_000_000, 0)
    img, _ = J.render_points(pts, nrm, J.view_rotation(*view), size)
    return img.astype(float) / 255.0


def union(*ms):
    return seats.manifold_to_trimesh(m3d.Manifold.batch_boolean([seats.trimesh_to_manifold(m) for m in ms],
                                                                 m3d.OpType.Add))


def signet():
    thin = S.make_shank(ID, "thin")  # finger axis +Y, head at +Z
    face = trimesh.creation.cylinder(radius=1.0, height=2.6, sections=96)
    face.apply_scale((12.0, 5.5, 1.0))  # 24 across: a signet face covers the shank seen from the top
    face.apply_translation((0, 0, ID / 2 + 1.5))
    # an asymmetric motif on the face so the pose is not ambiguous
    motif = trimesh.creation.box((3.0, 1.2, 0.6))
    motif.apply_translation((2.5, 1.0, ID / 2 + 2.95))
    return union(thin, face, motif)


def scooped_signet():
    """The signet face over a thin arch that does not close under the finger (no finger hole)."""
    arch = S.make_shank(ID, "thin", open_top_angle_deg=200)  # opening at +Z ...
    arch.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0]))  # ... turned to the bottom
    face = trimesh.creation.box((24.0, 11.0, 2.6))  # a broad cushion face, as CB08's, over the whole shank
    face.apply_translation((0, 0, ID / 2 + 1.5))
    motif = trimesh.creation.box((3.0, 1.2, 0.6))
    motif.apply_translation((2.5, 1.0, ID / 2 + 2.95))
    return union(arch, face, motif)


def bilateral():
    base = S.make_shank(ID, "classic")
    head = trimesh.creation.icosphere(4, 4.5)
    head.apply_scale((1.3, 1.0, 0.8))
    head.apply_translation((0, 0, ID / 2 + 3.8))
    near_ear = trimesh.creation.icosphere(3, 1.6)
    near_ear.apply_translation((4.6, 0, ID / 2 + 6.4))
    snout = trimesh.creation.icosphere(3, 1.3)
    snout.apply_translation((0, 3.6, ID / 2 + 4.4))
    full_far = trimesh.creation.icosphere(3, 1.6)
    full_far.apply_translation((-4.6, 0, ID / 2 + 6.4))
    return union(base, head, near_ear, snout), union(base, head, near_ear, snout, full_far)


def bodies(mesh):
    """Solid bodies as repair.drop_debris counts them (≥ 0.3 mm³; a float32 round trip leaves 0-volume slivers)."""
    return sum(p.volume() >= 0.3 for p in seats.trimesh_to_manifold(mesh).decompose())


def bore_id(mesh):
    """Bore Ø around the known finger axis (+Y through the origin, as shank.make_shank builds it)."""
    pts, _ = J.sample_surface(mesh, 200_000, 4)
    return 2 * float(np.hypot(pts[:, 0], pts[:, 2]).min())


def bottom_section(mesh, hole):
    pts, _ = J.sample_surface(mesh, 200_000, 2)
    phi, r, z, _ = S._polar(pts, hole)
    m = np.abs(np.abs(np.degrees(phi)) - 180) < 4  # opposite the head
    return float(np.ptp(z[m])), float(r[m].max() - hole.id_mm / 2)


def main():
    # 1. signet from the top
    mesh = signet()
    spec = {"piece": {"category": "ring", "type": "ring.signet"}, "view": {"angle": "top"}, "symmetry": "none"}
    rgb = photo(mesh, (8.0, 12.0, 0.0))
    pose = photo_map.fit_pose(mesh, rgb, None)
    out, rep = H.complete(mesh, pose, spec, hole=HOLE)
    cov = rep["coverage"]["parts"]
    print("signet coverage", cov, rep["coverage"]["ring"])
    assert cov["shank"]["arc_seen"] < H.SHANK_ARC
    assert rep["inferred"] and rep["inferred"][0]["rule"].startswith("hidden shank"), rep
    hole = S.FingerHole(bore_id(out), np.array([0, 1.0, 0]), np.zeros(3), np.array([0, 0, 1.0]))
    w, t = bottom_section(out, hole)
    print(f"signet: inferred {rep['inferred'][0]}; ID {hole.id_mm:.3f}; bottom section {w:.2f} × {t:.2f}")
    assert abs(hole.id_mm - ID) < 0.1, hole.id_mm
    assert abs(w - 4.0) < 0.25 and abs(t - 1.6) < 0.15, (w, t)
    assert out.is_watertight and bodies(out) == 1
    assert out.volume > mesh.volume  # the 1.0 thin band became a 1.6–2.4 signet shank

    # 1b. the same face over an open scoop (no finger hole at all, like CB08): the hole comes from the face
    face_only = scooped_signet()
    rgb = photo(face_only, (2.0, 3.0, 0.0))  # straight from the top, as CB08's photo: the shank is behind the face
    pose = photo_map.fit_pose(face_only, rgb, None)
    measure, H._hole = H._hole, lambda m: None  # no hole to find (shank.find_finger_hole searches ≈ 1 min first)
    try:
        out, rep = H.complete(face_only, pose, spec)
    finally:
        H._hole = measure
    inf = rep["inferred"][0] if rep["inferred"] else {}
    print("scooped signet", rep["coverage"]["ring"], {k: v for k, v in inf.items() if k != "src"})
    assert inf.get("rule", "").startswith("face without a shank"), rep
    assert H.ID_CLAMP[0] <= inf["id_mm"] <= H.ID_CLAMP[1]
    w, t = bottom_section(out, S.FingerHole(inf["id_mm"], np.array([0, 1.0, 0]), np.zeros(3), np.array([0, 0, 1.0])))
    print(f"scooped signet: bottom section {w:.2f} × {t:.2f}")
    assert out.is_watertight and bodies(out) == 1
    assert out.volume > face_only.volume

    # 2. bilateral head, far ear lost
    ai, truth = bilateral()
    spec = {"piece": {"category": "ring", "type": "ring.figurative"}, "view": {"angle": "side"},
            "symmetry": "mirror"}
    rgb = photo(truth, (60.0, 15.0, 0.0))  # the camera sees the +x side (near ear)
    pose = photo_map.fit_pose(ai, rgb, None)
    out, rep = H.complete(ai, pose, spec, hole=HOLE)
    print("bilateral", [{k: v for k, v in i.items() if k != "src"} for i in rep["inferred"]])
    mir = [i for i in rep["inferred"] if i["rule"].startswith("bilateral")]
    assert mir, rep
    ear = np.array([-4.6, 0, ID / 2 + 6.4])
    d_ai = trimesh.proximity.closest_point(ai, [ear + [-1.6, 0, 0]])[1][0]
    d_out = trimesh.proximity.closest_point(out, [ear + [-1.6, 0, 0]])[1][0]
    print(f"far ear tip: {d_ai:.2f} mm from the AI mesh, {d_out:.2f} mm after completion")
    assert d_out < 0.2 < d_ai
    assert out.is_watertight and bodies(out) == 1
    assert abs(bore_id(out) - ID) < 0.1

    # 3. shank in view: nothing to infer
    rgb = photo(truth, (25.0, -35.0, 0.0))
    spec = {"piece": {"category": "ring", "type": "ring.figurative"}, "view": {"angle": "front"}, "symmetry": "none"}
    pose = photo_map.fit_pose(truth, rgb, None)
    out, rep = H.complete(truth, pose, spec, hole=HOLE)
    print("shank in view", rep["coverage"]["parts"].get("shank"), rep["inferred"])
    assert not rep["changed"]
    print("test_hidden_sides: ok")


if __name__ == "__main__":
    main()
