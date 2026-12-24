"""Run: uv run python engine/test_pave_groups.py  (offline, synthetic, about a minute)

A pavé group of several fields, as complex_seats builds it: every field is seated or named with the reason it was left
bare (STONES-14), one stone alone can pass its measurement (STONES-15), a field keeps its back and its lattice when it
is paved again (STONES-11, STONES-06), thinning a dense form moves nothing the print could show (STONES-05), and the
same piece gives the same finger hole on every run (STONES-16).
"""
import math

import numpy as np
import trimesh

import complex_seats as CS
import manifold3d as m3d
import seat_detect as sd
import seats
import surface_pave as sp


def plate(w, h, thick=2.0, edge=0.35):
    man = m3d.Manifold.cube((w, h, thick), center=True).translate((0, 0, -thick / 2))
    return seats.manifold_to_trimesh(man.refine_to_length(edge))


def field(mesh, x, y, size):
    c = mesh.triangles_center
    mask = (mesh.face_normals[:, 2] > 0.9) & (np.abs(c[:, 0] - x) < size / 2) & (np.abs(c[:, 1] - y) < size / 2)
    return sd.PaveField(mask, float(mesh.area_faces[mask].sum()), 1.1, 1.0, np.zeros((0, 3)), c[mask].mean(0),
                        np.array([0, 0, 1.0]), [None] * 3)


def group(n, width):
    return {"group": 0, "role": "melee", "shape": "round", "count": None, "arrangement": "pave_field",
            "setting": "pave", "found": "pave_fields", "fields": list(range(n)), "width_mm": width}


def test_many_small_fields():
    mesh = plate(34, 12)
    fields = [field(mesh, x, y, 3.6) for x in np.linspace(-14, 14, 7) for y in (-3, 3)] + [field(mesh, 0, 0, 1.0)]
    det = sd.Detection(fields, [], [group(15, 1.0)])
    skipped = []
    sts, _ = CS.pave_settings(mesh, det, det.groups[0], "cz", 18, skipped=skipped)
    assert sorted(s.meta["field"] for s in sts) == list(range(14)), [s.meta["field"] for s in sts]
    assert [f["field"] for f in skipped] == [14] and "2 stones' area" in skipped[0]["reason"], skipped
    assert CS._bare_fields(skipped, sts) == [], "0.6 % of the group is not a problem"
    skipped = []
    sts, _ = CS.pave_settings(mesh, det, det.groups[0], "cz", 18, max_fields=10, skipped=skipped)
    assert len(sts) == 10 and len(skipped) == 5
    (problem,) = CS._bare_fields(skipped, sts)
    assert "more than 10 fields" in problem and "left without stones" in problem, problem


def test_field_says_it_is_set_after_casting():
    """surface_pave cuts setter-set seats only (audit SP-02): the row and every gem must say so, though the policy
    would set a CZ pavé in the wax."""
    mesh = plate(10, 10)
    out = CS.build(mesh, sd.Detection([field(mesh, 0, 0, 5.0)], [], [group(1, 1.2)]), None, stone_type="cz", karat=18,
                   guard=False)
    row = out.rows[0]
    assert row["seats_cut"] >= 4 and row["cast_in_place"] is False, row
    assert "after casting" in row["seat"], row["seat"]
    assert out.gems and not any(g.extra["cast_in_place"] for g in out.gems)


def test_job_pave_passes_the_agents_gate():
    """Audit SP-09: the job path's pave is held to bench.pave.check, and surface_pave lays it to pass: every stone set
    stands on three beads of its own and clear of its neighbours, and one that cannot is left out by name and place."""
    from bench import pave
    left = 0
    for size, patch, d in ((10, 5.0, 1.2), (10, 6.0, 1.0), (16, 12.0, 1.0), (14, 9.0, 2.0)):
        mesh = plate(size, size)
        out = CS.build(mesh, sd.Detection([field(mesh, 0, 0, patch)], [], [group(1, d)]), None, stone_type="cz",
                       karat=18, guard=False)
        row = out.rows[0]
        assert pave.check(seats.trimesh_to_manifold(out.metal), out.gems) == [], (size, d)
        # a few 2 mm stones read a pitch under the rule on so small a field: the layout's own measure, not a hold
        assert all(p.startswith("pitch") for p in row["measured"]["problems"]), (size, d, row["measured"]["problems"])
        for one in row["left_out_unheld"]:
            assert len(one["at"]) == 3 and one["size_mm"] > 0, one
        if row["left_out_unheld"]:
            assert f"{len(row['left_out_unheld'])} left out" in row["seat"], row["seat"]
        left += len(row["left_out_unheld"])
        assert len(row["left_out_unheld"]) <= 0.1 * row["count"] + 2, (size, d, row["left_out_unheld"])
    assert left, "the 2.0 mm field has places no three beads fit"


def test_a_third_bead_on_the_line_of_two_does_not_hold():
    """A stone on three beads in a straight line tips off that line, so the third does not count; neither does a bead
    that touches one already there (the two hold as one)."""
    import numpy as np
    two = [np.array([0.0, 0, 0]), np.array([1.0, 0, 0])]
    d = 0.4
    assert not sp.own_place(np.array([2.0, 0.05, 0]), two, d)
    assert not sp.own_place(np.array([1.2, 0.1, 0]), two, d)
    assert sp.own_place(np.array([0.5, 0.8, 0]), two, d)
    assert sp.own_place(np.array([0.0, 0.9, 0]), two[:1], d)


def test_beads_the_finish_shaves_off_get_the_row_refused():
    """The customer gets the finished mesh, so the holding check reads that one: a finish that takes the bead tops
    off must not pass on the strength of the mesh before it."""
    real = CS.finish

    def shaving(metal):
        done, info = real(metal)
        man = seats.trimesh_to_manifold(done)
        top = done.bounds[1][2]
        slab = m3d.Manifold.cube([40, 40, 2]).translate([-20, -20, top - 0.5])  # down to the girdles (-0.25; bead tops +0.23)
        return seats.manifold_to_trimesh(man - slab), info

    mesh = plate(10, 10)
    CS.finish = shaving
    try:
        out = CS.build(mesh, sd.Detection([field(mesh, 0, 0, 5.0)], [], [group(1, 1.2)]), None, stone_type="cz",
                       karat=18, guard=False)
    finally:
        CS.finish = real
    measured = out.rows[0]["measured"]
    assert not measured["ok"], measured
    assert any("not retained" in p or "beads hold" in p for p in measured["problems"]), measured["problems"]


def test_count_refit_never_moves_a_stone_against_the_count():
    """Audit SP-04: a 3 mm field is outside the melee table's 0.8-2.0; whichever way its count is off, the refit must
    not cut it down to 2.0."""
    for placed in (14, 30):
        for photo in (3.0, None):
            got = CS.fit_count({"count": 20, "width_mm": 3.0}, placed, photo)
            assert got is None or (got - 3.0) * (placed - 20) > 0, (placed, photo, got)
    assert CS.fit_count({"count": 100, "width_mm": 1.0}, 150, 1.1) > 1.0  # an ordinary refit still steps


def test_one_stone_alone():
    mesh = plate(8, 8)
    det = sd.Detection([field(mesh, 0, 0, 2.6)], [], [group(1, 1.5)])
    out = CS.build(mesh, det, None, stone_type="cz", karat=18, guard=False)
    row = out.rows[0]
    assert row["seats_cut"] == 1 and row["measured"]["ok"], row


def test_paving_again_keeps_the_back_and_the_lattice():
    mesh = plate(10, 10)
    det = sd.Detection([field(mesh, 0, 0, 6.0)], [], [group(1, 1.0)])
    regions = CS.Regions(mesh)
    first, _ = CS.pave_settings(mesh, det, det.groups[0], "cz", 18, back="keep", regions=regions)
    assert first[0].meta["back"] == "keep"
    packed = sp.best_hex_pack
    sp.best_hex_pack = lambda *a, **k: (_ for _ in ()).throw(AssertionError("the lattice was packed again"))
    try:
        again, _ = CS.pave_settings(mesh, det, det.groups[0], "cz", 18, back="open", regions=regions)
    finally:
        sp.best_hex_pack = packed
    fresh, _ = CS.pave_settings(mesh, det, det.groups[0], "cz", 18, back="open")
    a, b = (np.array(s[0].meta["seat_frames"]) for s in (again, fresh))
    assert again[0].meta["back"] == "open" and np.array_equal(a, b)


def test_thinning_a_dense_form():
    ball = trimesh.creation.icosphere(subdivisions=8, radius=9.0)  # 1.3 M faces
    solid = CS.working_solid(ball)
    assert len(solid.faces) < 0.2 * len(ball.faces) and solid.is_watertight
    r = np.linalg.norm(np.vstack([solid.vertices, solid.triangles_center]), axis=1)
    assert np.abs(r - 9.0).max() < 0.01, np.abs(r - 9.0).max()
    small = trimesh.creation.icosphere(subdivisions=5, radius=9.0)
    assert CS.working_solid(small) is small
    cap = ball.triangles_center[:, 2] > 8.0
    patch = sp._shell_patch(sp.SurfaceRegion(ball, cap, smooth=1.2))
    assert len(patch[2]) < 0.5 * cap.sum(), (len(patch[2]), cap.sum())
    mid = np.linalg.norm(patch[0][patch[2]].mean(1), axis=1)
    assert np.abs(mid - 9.0).max() < 0.01, np.abs(mid - 9.0).max()


def test_ring_bore_is_repeatable():
    ring = trimesh.creation.torus(major_radius=9.5, minor_radius=1.2, major_sections=96, minor_sections=32)
    a, b = CS.ring_bore(ring, "ring"), CS.ring_bore(ring, "ring")
    assert a["radius"] == b["radius"] and np.array_equal(a["center"], b["center"]) and np.array_equal(a["axis"], b["axis"])
    assert math.isclose(a["radius"], 8.3, abs_tol=0.3)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all pave group checks passed")
