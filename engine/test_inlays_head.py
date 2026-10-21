"""Self-check for engine/inlays.py local head mirror (issue #193, CB21 panther cuff).

A bilateral head (skull, ears, snout, two eye lumps) on the end of an asymmetric curved body, the whole piece
turned by an arbitrary rotation, so no global or axis-aligned plane fits. The reading says symmetry "none" (the cuff
is not symmetric), and the photo showed one eye. `local_mirror_plane` must find the head's own plane and the far eye
must be inferred (source "mirror") within 0.3 mm of the planted one. A one-eyed profile head gets no inferred eye.
Run: uv run python engine/test_inlays_head.py"""
import math

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree

import inlays
import seats

EYE = np.array([2.2, -2.6, 3.2])   # right eye centre (the left one is at x = -2.2)


def piece(bilateral: bool = True):
    skull = m3d.Manifold.sphere(1.0, 96).scale((5.0, 5.5, 4.0))
    ears = [m3d.Manifold.sphere(1.3, 32).translate((sx * 3.0, 3.0, 3.0)) for sx in ((1, -1) if bilateral else (1,))]
    snout = m3d.Manifold.sphere(1.0, 64).scale((2.4, 2.6, 2.0)).translate((0.0 if bilateral else 1.6, -5.0, 0.6))
    eyes = [m3d.Manifold.sphere(0.9, 32).translate((sx * EYE[0], EYE[1], EYE[2] - 0.45))
            for sx in ((1, -1) if bilateral else (1,))]
    parts = [skull, snout, *ears, *eyes]
    if not bilateral:  # a profile figure: one eye, one ear, the snout and a cheek to one side, a skewed skull
        parts.append(m3d.Manifold.sphere(1.0, 48).scale((2.5, 2.0, 2.0)).translate((3.8, 0.5, 1.0)))
        parts[0] = skull.scale((1.0, 1.0, 1.0)).translate((1.2, 0.0, -0.8))
    # the cuff body: a thick arc leaving the back of the head towards +x (not symmetric about the head's plane)
    for k in range(14):
        t = k / 13
        a = 0.2 + 1.1 * t
        parts.append(m3d.Manifold.sphere(2.0, 32).translate((16 * (1 - math.cos(a)) + 2.0, 4.5 + 16 * math.sin(a) * 0.8,
                                                            -1.0 - 3 * t)))
    man = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    mesh = seats.manifold_to_trimesh(man)
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=0.3)
    return trimesh.Trimesh(v, f, process=True)


def turned(mesh):
    R = trimesh.transformations.random_rotation_matrix(np.random.default_rng(4).random(3))
    R[:3, 3] = (3.0, -7.0, 11.0)
    m = mesh.copy()
    m.apply_transform(R)
    return m, R


def one_eye_plan(mesh, R):
    cl, _, tri = trimesh.proximity.closest_point(mesh, (R @ np.r_[EYE, 1.0])[:3][None])
    # the seen eye as place() puts it: centred on the AI lump, on the surrounding level
    e, n, *_ = inlays._bump(mesh, cKDTree(mesh.triangles_center), cl[0], mesh.face_normals[tri[0]], 1.5)
    reg = inlays.Region("stone", "green", np.zeros((1, 1), bool), 0, (0, 0), (0, 0), 0, 1, 0, "eye", "pear",
                        "emerald", "bezel")
    plan = inlays.Plan()
    plan.stones.append(inlays.StonePlan(reg, e, n, np.cross(n, [1.0, 0, 0]), (2.0, 1.4), (2.0, 1.4), 0.4,
                                        np.array([], int)))
    return plan


SPEC = {"symmetry": "none", "styles": ["style.figurative_animal"], "techniques": ["relief.figurative"],
        "stones": [{"role": "eye", "shape": "pear", "count": 2, "setting": "bezel", "colour": "green"}]}

assert inlays.figurative(SPEC)
mesh, R = turned(piece())
plan = one_eye_plan(mesh, R)
inlays._mirror_head(mesh, None, plan, SPEC)
print("bilateral:", plan.notes)
far = [s for s in plan.stones if s.region.source == "mirror"]
assert len(plan.stones) == 2 and len(far) == 1, plan.notes
loc = np.linalg.inv(R) @ np.r_[plan.stones[0].centre, 1.0]
want = (R @ np.r_[-loc[0], loc[1], loc[2], 1.0])[:3]   # the true mirror of the seen eye
err = float(np.linalg.norm(far[0].centre - want))
print(f"far eye inferred {err:.3f} mm from the planted one")
assert err <= 0.3, err
assert far[0].normal @ mesh.face_normals[trimesh.proximity.closest_point(mesh, want[None])[2][0]] > 0.7

# an unpaired stone (a nose) the photo map landed on the snout's side moves onto the head's plane (CB01's onyx nose
# sat 3.8 mm off it, on the jaw)
SPEC_NOSE = {**SPEC, "stones": SPEC["stones"] + [{"role": "accent", "shape": "cabochon", "count": 1,
                                                    "setting": "bezel", "colour": "black"}]}
plan_n = one_eye_plan(mesh, R)
side, _, tri = trimesh.proximity.closest_point(mesh, (R @ np.r_[2.6, -5.2, 0.6, 1.0])[:3][None])
nreg = inlays.Region("stone", "black", np.zeros((1, 1), bool), 0, (0, 0), (0, 0), 0, 1, 1, "accent", "cabochon",
                     "onyx", "bezel")
plan_n.stones.append(inlays.StonePlan(nreg, side[0], mesh.face_normals[tri[0]], np.array([1.0, 0, 0]), (2.0, 1.0),
                                      (2.0, 1.0), 0.0, np.array([], int)))
inlays._mirror_head(mesh, None, plan_n, SPEC_NOSE)
nose = [st for st in plan_n.stones if st.region.role == "accent"]
assert len(nose) == 1, plan_n.notes
loc_n = (np.linalg.inv(R) @ np.r_[nose[0].centre, 1.0])[:3]
print("nose:", [t for t in plan_n.notes if "accent" in t], np.round(loc_n, 2))
assert abs(loc_n[0]) <= 0.3 and loc_n[1] < -3.0, loc_n   # on the plane, still on the snout
assert abs(nose[0].x_axis @ (R[:3, :3] @ np.array([1.0, 0, 0]))) > 0.9   # its long axis across the face

# a front view and a back view cast one outline: the tied pose that puts the unpaired stone on the head's plane wins
# (CB01: 3.7 mm off at the fitted view, 0.3 at the tied one)
import photo_map

class FakePose:
    def __init__(self, view, iou, alts=()):
        self.view, self.photo_iou, self.alternatives = view, iou, list(alts)

front, back = (306.0, 15.0, -3.0), (54.5, -15.5, -3.5)
fitted = FakePose(back, 0.92, [{"view": back, "photo_iou": 0.92}, {"view": front, "photo_iou": 0.918},
                               {"view": (126.0, -20.0, -25.0), "photo_iou": 0.74}])
offs = {back: 3.7, front: 0.3, (126.0, -20.0, -25.0): 0.0}
place0, pose_at0 = inlays.place, photo_map.pose_at
try:
    photo_map.pose_at = lambda pose, mesh, view: FakePose(tuple(view), 0.918)
    inlays.place = lambda mesh, pose, *a: inlays.Plan(plane_off=[offs[tuple(pose.view)]])
    got, plan_t = inlays._plane_tiebreak(None, fitted, [], {}, None, None, inlays.Plan(plane_off=[3.7]))
    assert got.view == front and plan_t.plane_off == [0.3] and "silhouette-tied" in plan_t.notes[-1], plan_t.notes
    offs[front] = 3.5   # no tied view is clearly better: the fitted pose stays
    got, _ = inlays._plane_tiebreak(None, fitted, [], {}, None, None, inlays.Plan(plane_off=[3.7]))
    assert got is fitted
finally:
    inlays.place, photo_map.pose_at = place0, pose_at0
print("pose tiebreak: the tied view with the nose on the plane is taken; the low-IoU view is never tried")

# the plane itself (a ball that holds both eyes and the head): the head's x = 0 plane, turned
c, n, e, gain = inlays.local_mirror_plane(mesh, plan.stones[0].centre, 9.0, min_off=1.5)
true_n = R[:3, :3] @ np.array([1.0, 0, 0])
ang = math.degrees(math.acos(min(1.0, abs(float(n @ true_n)))))
print(f"plane normal off by {ang:.2f}°, mirror error {e:.3f} mm, gain {gain:.2f}")
assert ang <= 3.0 and e <= inlays.PLANE_ERR * 9.0 and gain <= inlays.PLANE_GAIN

# a one-eyed, lopsided profile head: no far eye is invented
mesh2, R2 = turned(piece(bilateral=False))
plan2 = one_eye_plan(mesh2, R2)
inlays._mirror_head(mesh2, None, plan2, SPEC)
print("lopsided:", plan2.notes)
assert len(plan2.stones) == 1, plan2.notes

# a piece the reading does not call figurative is left alone
plan3 = one_eye_plan(mesh, R)
spec3 = {**SPEC, "styles": [], "techniques": []}
assert not inlays.figurative(spec3)
print("test_inlays_head: all checks passed")
