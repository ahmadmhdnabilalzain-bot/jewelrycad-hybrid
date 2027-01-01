"""Self-check for engine/inlays.py on a photo of a pair (issue #193 part 2, CB17 panther earrings).

The figurative dome of test_inlays.py (two cabochon eye lumps, raised black stripes) and its mirror image stand side
by side as two separate bodies, and one synthetic photo shows both, eyes green and stripes black. One pose cannot
fit two pieces; `run_copies` must split the photo and the mesh into the two copies, give each body its own photo
object and pose, and find both eyes and the stripe cells on EACH copy:
- each copy's two seats within 0.3 mm of its planted eyes
- black cells on both copies
- the reading's counts shared out per copy (the photo's 6 drops are 3 per earring), a face keeps its 2 eyes
- a single body, or a photo with one object, is not split (None: the caller runs on the whole)
- a copy whose head shows one eye borrows the other from its partner (`pair_map`: the pair's mirror registration),
  within 0.3 mm of where it was; a body of another design lends nothing
- one polished plaque the photo reads red at its edge and black in its mirror-like centre is one lacquer cell
- an onyx region the photo shows across a link's full width keeps a rim of `wall` to the link's sides (CB17's bars
  left knife rims: 8 thin tips)
Run: uv run python engine/test_inlays_pair.py"""
import numpy as np
import trimesh

import inlays
import seats
import judge as J
import photo_map
from test_inlays import SPEC, build_piece, synthetic_photo

GAP = 30.0  # mm between the two copies' centres along x (the dome is 25 mm across)
VIEW = (15.0, 30.0, 10.0)  # where the synthetic photo is taken from


def pair():
    one, eyes = build_piece()
    M = np.diag([-1.0, 1.0, 1.0, 1.0])  # the partner is the mirror image, as a pair of earrings is
    M[0, 3] = GAP
    two = one.copy()
    two.apply_transform(M)
    two.fix_normals()
    eyes2 = (np.c_[eyes, np.ones(len(eyes))] @ M.T)[:, :3]
    return trimesh.util.concatenate([one, two]), [eyes, eyes2]


def link_rim():
    """A flat 10 × 3 × 1.2 link whose whole top face the photo shows as onyx: the cell stays `wall` inside it."""
    bar = trimesh.creation.box((10.0, 3.0, 1.2))
    v, f = trimesh.remesh.subdivide_to_size(bar.vertices, bar.faces, max_edge=0.2)
    bar = trimesh.Trimesh(v, f, process=True)
    pts, nrm = J.sample_surface(bar, 200_000, 0)
    top = nrm[:, 2] > 0.99
    reg = inlays.Region("inlay", "black", np.zeros((1, 1), bool), 0, (0, 0), (0, 0), 0, 1, material="onyx")
    settings, fills = inlays.inlay_cells(bar, [inlays.InlayPlan(reg, pts[top], nrm[top])])
    wall = inlays.inlay_rules()["onyx"]["wall"]
    assert fills, "the cell is cut"
    lo, hi = np.min([seats.manifold_to_trimesh(f[3]).bounds[0] for f in fills], 0), \
        np.max([seats.manifold_to_trimesh(f[3]).bounds[1] for f in fills], 0)
    rim = min(5.0 - hi[0], lo[0] + 5.0, 1.5 - hi[1], lo[1] + 1.5)
    print(f"link rim {rim:.3f} mm (wall {wall})")
    assert rim >= wall - 0.05, rim
    assert hi[1] - lo[1] >= 3.0 - 2 * wall - 0.4, "the cell still fills the face between its rims"


def one_plaque():
    """A polished 10 × 4 plaque the photo reads red at its edge and black where it mirrors the studio (CB17's top
    bar): the two regions are one lacquer plaque, cut as one cell; read as two, each kept `wall` from the other and
    neither survived. A separate onyx plaque next to it (metal between them) stays onyx."""
    bar = trimesh.creation.box((10.0, 4.0, 1.5))
    v, f = trimesh.remesh.subdivide_to_size(bar.vertices, bar.faces, max_edge=0.2)
    bar = trimesh.Trimesh(v, f, process=True)
    pts, nrm = J.sample_surface(bar, 200_000, 0)
    top = (nrm[:, 2] > 0.99) & (np.abs(pts[:, 1]) < 1.4)
    red = top & (np.abs(pts[:, 0]) < 4.5) & (np.abs(pts[:, 1]) > 0.5)   # the red edge…
    black = top & (np.abs(pts[:, 0]) < 4.0) & (np.abs(pts[:, 1]) < 0.7)  # …and the mirrored centre
    reg = lambda c, m: inlays.Region("inlay", c, np.zeros((1, 1), bool), 0, (0, 0), (0, 0), 0, 1, material=m)  # noqa
    plan = inlays.Plan(inlays=[inlays.InlayPlan(reg("red", "lacquer"), pts[red], nrm[red]),
                               inlays.InlayPlan(reg("black", "onyx"), pts[black], nrm[black])])
    _, before = inlays.inlay_cells(bar, plan.inlays)
    inlays._merge_plaques(plan)
    assert [ip.region.material for ip in plan.inlays] == ["lacquer"], plan.notes
    _, fills = inlays.inlay_cells(bar, plan.inlays)
    area = sum(f[4] for f in fills)
    print(f"one plaque: {[(f[2], round(f[4], 2)) for f in before]} -> {[(f[2], round(f[4], 2)) for f in fills]}")
    assert {f[2] for f in fills} == {"lacquer"} and area >= 9.0 * 2.0, area
    assert sum(f[4] for f in before) < 0.5 * area, "read as two, the cells ate each other"
    # an onyx plaque 1.5 mm away (a metal wall between them) is its own plaque
    far = top & (np.abs(pts[:, 0]) < 4.0) & (np.abs(pts[:, 1]) < 0.7)
    up = red & (pts[:, 1] > 0)
    plan = inlays.Plan(inlays=[inlays.InlayPlan(reg("red", "lacquer"), pts[up], nrm[up]),
                               inlays.InlayPlan(reg("black", "onyx"), pts[far] - [0, 2.2, 0], nrm[far])])
    inlays._merge_plaques(plan)
    assert sorted(ip.region.material for ip in plan.inlays) == ["lacquer", "onyx"]


def lend(mesh, mask, rgb, spec, records):
    """Copy 2's head shows one eye only (CB17): the full pair is borrowed from copy 1 through the pair's mirror
    registration, onto the eye the AI modelled there; a body that is not the same design lends nothing."""
    import copy
    parts, _ = inlays.split_copies(mesh, mask, 2)
    _, err, mirrored = inlays.pair_map(parts[0], parts[1])[0]
    print(f"pair map: {err:.4f} of the size, mirrored {mirrored}")
    assert err <= inlays.PAIR_ERR / 4, err
    recs = [(p, r, copy.deepcopy(pl)) for p, r, pl in records]
    plan = recs[1][2]
    gone = plan.stones.pop(0)  # the eye turned away from the camera
    spec1 = inlays.per_copy(spec, 2)
    inlays._lend_pair(parts, recs, spec1, rgb)
    new = [s for s in plan.stones if s.region.source == "pair"]
    assert len(new) == 1 and len(plan.stones) == 2, [s.region.source for s in plan.stones]
    off = float(np.linalg.norm(new[0].centre - gone.centre))
    print(f"borrowed eye {off:.3f} mm from the eye it replaces; {plan.notes[-2:]}")
    assert off <= 0.3, off
    assert float(new[0].normal @ gone.normal) > 0.95
    assert len(recs[0][2].stones) == 2, "the donor is unchanged"
    # nothing to borrow from a body of another design (a plain block in copy 1's place)
    other = trimesh.creation.box(parts[0].extents)
    other.apply_translation(parts[0].centroid)
    _, err2, _ = inlays.pair_map(other, parts[1])[0]
    print(f"block vs copy 2: {err2:.4f} of the size")
    assert err2 > 2 * inlays.PAIR_ERR, err2
    recs = [(p, r, copy.deepcopy(pl)) for p, r, pl in records]
    recs[1][2].stones.pop(0)
    inlays._lend_pair([other, parts[1]], recs, spec1, rgb)
    assert len(recs[1][2].stones) == 1 and "does not register" in recs[1][2].notes[-1]


def pose_in_any_order(mesh, eyes, rgb, mask, spec):
    """The pose must not be luck of the sample points, which follow the order of the faces: six shuffles of each body,
    and the order as split, each within 5 degrees of the view the photo was taken from, its eyes within 0.3 mm."""
    parts, masks = inlays.split_copies(mesh, mask, 2)
    planted = J.view_rotation(*VIEW)
    across = [float((p.bounds.mean(0) @ planted.T)[0]) for p in parts]  # which photo object each body made
    masks = sorted(masks, key=lambda m: np.nonzero(m)[1].mean())
    masks = [masks[int(x > min(across))] for x in across]
    spec1 = inlays.per_copy(spec, 2)
    wrong = []
    for k, (part, m) in enumerate(zip(parts, masks)):
        for seed in (None, 0, 1, 2, 3, 4, 5):
            body = part
            if seed is not None:
                order = np.random.default_rng(seed).permutation(len(part.faces))
                body = trimesh.Trimesh(part.vertices.copy(), part.faces[order], process=False)
            pose = photo_map.fit_pose(body, rgb, None, mask=m)
            off = photo_map._rot_angle(pose.R, planted)
            plan = inlays.place(body, pose, inlays.detect(rgb, pose.mask, spec1), spec1, None, rgb)
            cs = np.array([s.centre for s in plan.stones])
            seat = [round(float(min(np.linalg.norm(cs - e, axis=1))), 3) for e in eyes[k]] if len(cs) == 2 else len(cs)
            print(f"body {k} order {seed}: {off:.1f} degrees off, eye seats {seat}, edge {pose.edge}", flush=True)
            if off > 5.0 or len(cs) != 2 or max(seat) > 0.3:
                wrong.append((k, seed, round(off, 1), seat))
    assert not wrong, wrong


def main():
    link_rim()
    one_plaque()
    # the reading's counts are for the photo; a face has two eyes whatever the count of copies
    spec = {**SPEC, "view": {"angle": "three_quarter", "copies": 2}, "stones": SPEC["stones"] + [
        {"role": "accent", "shape": "pear", "count": 6, "setting": "bezel", "colour": "black"},
        {"role": "accent", "shape": "baguette", "count": 6, "setting": "bezel", "colour": "black",
         "setting_detail": "onyx / red lacquer bars"}]}
    one = inlays.per_copy(spec, 2)
    assert [g["count"] for g in one["stones"]] == [2, 3, 3] and one["view"]["copies"] == 1
    # links of two materials (onyx and red lacquer bars): the red is lacquer, not left for a stone or skipped
    assert inlays.inlay_materials({**spec, "techniques": ["relief.figurative"]}) == {"black": "onyx", "red": "lacquer"}
    assert inlays.inlay_materials(SPEC) == {"black": "enamel", "blue": "enamel", "green": "enamel", "red": "enamel",
                                            "pink": "enamel", "purple": "enamel"}  # unchanged without the detail

    mesh, eyes = pair()
    assert len(mesh.split(only_watertight=False)) == 2
    rgb = synthetic_photo(mesh, np.vstack(eyes), view=VIEW, size=900)
    mask = photo_map.photo_mask(rgb, None)
    pose_in_any_order(mesh, eyes, rgb, mask, {**SPEC, "view": {"angle": "three_quarter", "copies": 2}})
    split = inlays.split_copies(mesh, mask, 2)
    assert split is not None and len(split[0]) == 2 and len(split[1]) == 2

    # not split: one body (a pair cast as one piece), or a photo where the copies touch
    single, _ = build_piece()
    assert inlays.split_copies(single, mask, 2) is None
    assert inlays.split_copies(mesh, np.ones_like(mask), 2) is None
    assert inlays.run_copies(single, rgb, None, {**SPEC, "view": {"copies": 1}}) is None

    pair_spec = {**SPEC, "view": {"angle": "three_quarter", "copies": 2}}
    res, records = inlays.run_copies(mesh, rgb, None, pair_spec, karat=18)
    for k, (pose, regions, plan) in enumerate(records):
        print(f"copy {k + 1}: pose {pose.view} photo IoU {pose.photo_iou}; "
              f"regions {[(r.kind, r.colour, int(r.area_px)) for r in regions]}")
        assert pose.photo_iou >= 0.8, pose.photo_iou  # each copy's own pose fits its own photo object
        cs = np.array([s.centre for s in plan.stones])
        assert len(cs) == 2, len(cs)
        # each body's stones are its own planted eyes (the photo objects were matched to the right bodies)
        errs = [min(np.linalg.norm(cs - e, axis=1)) for e in eyes[k]] if \
            np.linalg.norm(cs.mean(0) - eyes[k].mean(0)) < GAP / 2 else \
            [min(np.linalg.norm(cs - e, axis=1)) for e in eyes[1 - k]]
        print(f"  eye seat errors {np.round(errs, 3)} mm")
        assert max(errs) <= 0.3, errs
        assert plan.inlays, "stripe cells on every copy"
    assert len(res.stones) == 4 and len(res.report["copies"]) == 2
    assert {s["copy"] for s in res.report["stones"]} == {1, 2}
    assert res.report["inlays"]["enamel"]["cells"] >= 2
    assert all(c["inlays"] for c in res.report["copies"])
    parts = res.mesh.split(only_watertight=False)
    assert len(parts) == 2 and all(p.is_watertight for p in parts), [p.is_watertight for p in parts]
    lend(mesh, mask, rgb, pair_spec, records)
    print("test_inlays_pair: all checks passed")


if __name__ == "__main__":
    main()
