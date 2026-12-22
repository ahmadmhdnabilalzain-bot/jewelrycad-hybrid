"""Self-check for engine/baked_stones.py (#337 part 2: W2's pink ovals that Tripo baked into flat gold plates).

A ring with a cluster head of three flat oval plates (the stones as Tripo models them when it melts them into the
metal) and a photo that shows no stone colour at all (W2's pale morganites under warm light read as gold). The
reading says three pink ovals in prongs. From that alone:
- the photo pass finds nothing (the failure this fixes), and the mesh pass finds the three plates
- each becomes a prong seat at its plate (within 0.3 mm), an oval of a calibrated size near the plate's
- the piece stays one watertight body, with 3 gems for the 3DM; job.step_inlays reports them
- the job's stone rows pass the stone policy, the inlay stones included, and the final gate finds the reading's three
  stones, each seated and held in the metal
- a design whose photo shows all its stones adds nothing from the mesh
- plates far off the reading's stone size (W2's melted-cluster facets) seat nothing
Run: uv run python engine/test_baked_stones.py"""
import tempfile
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh
from PIL import Image

import baked_stones as B
import design_spec as DS
import final_check
import inlays
import job
import judge as J
import seats
import verify

ID = 17.32
R_IN, R_OUT, BAND_W = ID / 2, ID / 2 + 1.6, 2.4
PLATE_L, PLATE_W, PLATE_H = 5.0, 3.6, 0.35
XS = (-4.2, 0.0, 4.2)
TOP = R_OUT + 2.0          # the head block's top, where the plates stand
GOLD = np.array([0.93, 0.76, 0.42])

SPEC = {"piece": {"category": "ring", "type": "ring.cluster"}, "view": {"angle": "three_quarter"},
        "symmetry": "mirror", "shank": {"style": "shank.plain", "profile": "profile.d_shape"},
        "stones": [{"role": "side", "shape": "oval", "count": 3, "arrangement": "cluster", "setting": "prong",
                    "size_rel": PLATE_W / ID, "size_ref": "finger_id", "colour": "pink"}]}


def build_ring():
    band = cq.Workplane("XZ").circle(R_OUT).circle(R_IN).extrude(BAND_W / 2, both=True)
    head = cq.Workplane("XY").workplane(offset=R_OUT - 0.6).rect(14.0, 5.0).extrude(TOP - R_OUT + 0.6)
    ring = band.union(head)
    for x in XS:
        ring = ring.union(cq.Workplane("XY").workplane(offset=TOP).center(x, 0)
                          .ellipse(PLATE_W / 2, PLATE_L / 2).extrude(PLATE_H))
    mesh = seats.manifold_to_trimesh(seats.cq_to_manifold(ring, 0.01, 0.2))
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=0.25)
    return trimesh.Trimesh(v, f, process=True)


def gold_photo(mesh, view=(20.0, 35.0, 0.0), size=640):
    """The ring rendered all gold: the stones' colour is not in the photo."""
    pts, nrm = J.sample_surface(mesh, 1_000_000, 0)
    img, _ = J.render_points(pts, nrm, J.view_rotation(*view), size)
    img = img.astype(float) / 255.0
    lit = img.mean(axis=2, keepdims=True)
    obj = (img < 0.995).any(axis=2, keepdims=True)
    return np.where(obj, np.clip(lit * GOLD * 1.1, 0, 1), 1.0)


def main():
    mesh = build_ring()
    rgb = gold_photo(mesh)

    # the photo alone finds no pink stone: nothing would be set (W2 before this change)
    res0, pose, regions, plan0 = inlays.run(mesh, rgb, None, SPEC, karat=18, baked=False)
    assert not [r for r in regions if r.kind == "stone"] and not res0.stones, regions
    assert B.short_groups(SPEC, plan0) == {0: 3}

    res, _, _, plan = inlays.run(mesh, rgb, None, SPEC, karat=18, pose=pose)
    assert len(res.stones) == 3, (len(res.stones), plan.notes, plan.missing)
    got = sorted(plan.stones, key=lambda s: s.centre[0])
    for st, x in zip(got, XS):
        assert abs(st.centre[0] - x) < 0.3 and abs(st.centre[1]) < 0.3, st.centre
        assert abs(st.centre[2] - (TOP + PLATE_H)) < 0.1, st.centre   # on the plate (the flattened table)
        assert st.normal[2] > 0.98 and abs(abs(st.x_axis[1]) - 1) < 0.05, (st.normal, st.x_axis)
        assert st.region.shape == "oval" and st.region.source.startswith("mesh_"), st.region
        assert abs(st.size[0] - PLATE_L) <= 1.0 and abs(st.size[1] - PLATE_W) <= 0.8, (st.size, st.measured)
    rows = res.report["stones"]
    assert all(r["setting"] == "prong" and r["shape"] == "oval" and r["source"].startswith("mesh_") for r in rows), rows
    assert not plan.missing, plan.missing
    out = res.mesh
    assert out.is_watertight and len(seats.trimesh_to_manifold(out).decompose()) == 1
    assert abs(out.volume - mesh.volume) > 1.0, "the seats are cut and the prongs added"

    # the job step, and the job check on its stone rows
    with tempfile.TemporaryDirectory() as d:
        photo = Path(d) / "photo.png"
        Image.fromarray((rgb * 255).astype(np.uint8)).save(photo)
        spec = DS.from_dict(SPEC)
        (m2, gems, _, keep, _), rep = job.step_inlays(mesh, spec, photo, "18k")
        assert rep["verdict"] == "pass" and rep["gems_added"] == 3 and len(gems) == 3 and len(keep) == 3, rep
        report = {"order": {"stone_type": "cz", "karat": "18k"},
                  "steps": [{"step": "stone_options", "status": "ok", "report": {"chosen": "cz"}},
                            {"step": "seats", "status": "ok", "verdict": "pass",
                             "report": {"stones": [{"role": "side", "shape": "oval", "count": 3,
                                                    "size_mm": [5.0, 4.0], "setting": "prong",
                                                    "cast_in_place": True}]}},
                            {"step": "inlays", "status": "ok", "verdict": "pass", "report": rep}]}
        verdict, msg, data = verify.stone_rows_answer(verify.JobView(d, report=report, mesh=m2))
        assert verdict == verify.PASS, msg
        assert len(data["inlay_stones"]) == 3, data
        measured = final_check.check_stones(m2, gems, [final_check.ReadStones("side", "oval", 3, None)])
        assert all(r.ok for r in measured), [r.line() for r in measured if not r.ok]

    # every stone shown by the photo: the mesh adds none
    plan_full = inlays.Plan()
    plan_full.stones = list(plan.stones)
    assert B.complete(mesh, SPEC, plan_full) == 0 and len(plan_full.stones) == 3
    # plates far smaller than the stones the reading names are facets, not stones (W2's melted cluster: the fit's
    # scale pins at 0.5): nothing is seated from the mesh, the stones stay missing
    big = {**SPEC, "stones": [{**SPEC["stones"][0], "size_rel": 2.2 * PLATE_W / ID}]}
    plan_big = inlays.Plan()
    assert B.complete(mesh, big, plan_big) == 0 and not plan_big.stones, plan_big.notes
    assert plan_big.missing and "not found" in plan_big.missing[-1]["why"], (plan_big.notes, plan_big.missing)
    print(f"baked stones: photo 0/3, mesh plates 3/3 at {[round(float(s.centre[0]), 2) for s in got]}, "
          f"sizes {[s.size for s in got]}, one watertight body, three seated stones measured")


if __name__ == "__main__":
    main()
