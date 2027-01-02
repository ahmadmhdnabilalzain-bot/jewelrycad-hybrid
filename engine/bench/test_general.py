"""bench.general: a rough form in, a castable body in the photo's frame out.
`uv run python engine/bench/test_general.py`"""
import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parents[1])

import numpy as np
import trimesh

from bench import clay as C
from bench import general as G

BORE = 17.0


def _form() -> C.Sketch:
    """A chunky ring as a generator hands it over: its own units, lying on its side (finger along Z, head along +X)."""
    band = trimesh.creation.torus(9.5, 1.2, major_sections=180, minor_sections=48)
    head = trimesh.creation.icosphere(subdivisions=4, radius=2.5).apply_translation((11.0, 0, 0))
    ring = trimesh.boolean.union([band, head], engine="manifold")
    return C.Sketch(ring.apply_scale(0.1).apply_translation((3.0, -2.0, 1.0)))


def test_the_body_comes_out_posed_and_sized():
    sketch = _form()
    hole = C.find_hole(sketch, (0, 0, 1))
    pose = C.stand(sketch, hole, BORE, head=(4.35, -2.0, 1.0))
    metal, report = G.general(sketch, pose, BORE)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    assert metal.bounds[1, 2] > 12.5 and -metal.bounds[0, 2] < 11.5, metal.bounds  # the head stands over +Z
    hits, _, _ = metal.ray.intersects_location([[0, 0, 0]] * 3, [[1, 0, 0], [-1, 0, 0], [0, 0, -1]],
                                               multiple_hits=False)
    assert np.allclose(np.linalg.norm(hits, axis=1), BORE / 2, atol=0.02), np.linalg.norm(hits, axis=1)
    assert report["p99_from_sketch_mm"] < 0.3 and report["sketch_missed_p99_mm"] < 0.3, report
    assert report["blemish"]["pass"], report["blemish"]


def test_a_draft_is_coarser_and_says_it_is_ungraded():
    sketch = _form()
    pose = C.stand(sketch, C.find_hole(sketch, (0, 0, 1)), BORE, head=(4.35, -2.0, 1.0))
    full, _ = G.general(sketch, pose, BORE)
    metal, report = G.general(sketch, pose, BORE, draft=True)
    assert metal.is_watertight and len(metal.faces) < 0.6 * len(full.faces), (len(metal.faces), len(full.faces))
    assert report["draft"] is True and report["blemish"] == {"graded": False}, report


def test_surface_the_form_never_had_is_refused_with_its_area_and_place():
    """A form with a hole far wider than the finger gets an inner band it never had: not the same piece."""
    wide = trimesh.creation.torus(12.0, 1.2, major_sections=180, minor_sections=48)
    wide.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    try:
        G.general(C.Sketch(wide), C.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), BORE)
    except ValueError as e:
        assert "not the sketch's shape" in str(e) and "mm2 at" in str(e), e
    else:
        raise AssertionError("delivered a band the form never had")


def test_a_loose_part_is_named_with_the_strut_that_would_join_it():
    """CB16's loose loop was joined by a strut; the refusal spoke only of blemishes."""
    loose = trimesh.creation.icosphere(subdivisions=4, radius=0.9).apply_translation((0.0, 0.0, 12.55))
    band = trimesh.creation.torus(9.5, 1.2, major_sections=180, minor_sections=48)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    try:
        G.general(C.Sketch(trimesh.util.concatenate([band, loose])), C.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), BORE)
    except ValueError as e:
        assert "loose" in str(e) and "strut" in str(e), e
    else:
        raise AssertionError("delivered with a strut the form never had")


def test_a_form_it_would_ruin_is_refused():
    sheet = C.Sketch(trimesh.creation.box((8.0, 8.0, 0.12)))
    pose = C.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0))
    try:
        G.general(sheet, pose, kind="pendant")
    except ValueError as e:
        assert "mm3" in str(e), e
    else:
        raise AssertionError("a sheet thickened to twice its metal was delivered")


def test_a_body_that_lost_a_part_of_the_form_is_refused():
    """FF-02 again, on this door: the blemish check only looks for surface the form does not have."""
    from types import SimpleNamespace
    ball = trimesh.creation.icosphere(5, 6.0)
    arm = trimesh.creation.cylinder(2.0, 10.0, sections=96)
    arm.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    arm.apply_translation((10.5, 0, 0))
    form = trimesh.util.concatenate([ball, arm])
    build = G.freeform.build
    G.freeform.build = lambda *a, **k: SimpleNamespace(mesh=ball, placed=form, report={"exact": []})
    try:
        G.general(SimpleNamespace(mesh=form), SimpleNamespace(place=lambda v: v), kind="pendant")
    except ValueError as e:
        assert "missing" in str(e), e
    else:
        raise AssertionError("a body with an arm of the form gone was handed out")
    finally:
        G.freeform.build = build


def _pendant() -> trimesh.Trimesh:
    """A loop with a drop of wire hanging to one side, rounded as a generated form is, face +Z, +Y up."""
    import manifold3d as m3d

    loop = trimesh.creation.torus(6.0, 1.3, major_sections=96, minor_sections=32)
    ball = m3d.Manifold.sphere(1.3, 48)
    drop = m3d.Manifold.batch_hull([ball.translate((2, -6, 0)), ball.translate((7, -14, 0))])
    foot = m3d.Manifold.batch_hull([ball.translate((7, -14, 0)), ball.translate((2, -14.5, 0))])
    out = (G.freeform._engine("seats").trimesh_to_manifold(loop) + drop + foot).refine_to_length(0.5).to_mesh()
    mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    return mesh.apply_translation(-mesh.bounds.mean(axis=0))


def test_a_pendant_gets_its_bail():
    pose = C.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0))
    _, report = G.general(C.Sketch(_pendant()), pose, kind="pendant")
    assert [e["detail"] for e in report["exact"] if e["element"] == "pad"] == ["bail"], report["exact"]


def test_a_closed_opening_is_named_and_a_kept_one_is_not():
    truth = _pendant()
    assert G.dropped_openings(truth, truth) == []
    assert "front" in {d["view"] for d in G.dropped_openings(truth, truth.convex_hull)}


def test_a_plain_shank_is_swept_exactly_and_joined():
    import manifold3d as m3d
    import seats

    section = m3d.CrossSection.square((0.6, 2.2), True).offset(0.4, m3d.JoinType.Round, circular_segments=64)
    ring = m3d.Manifold.revolve(section.translate((8.65 + 0.7, 0)), 360) + m3d.Manifold.sphere(2.5, 96).translate((0, 11.0, 0))
    out = ring.refine_to_length(0.25).to_mesh()
    v = np.array(out.vert_properties)[:, :3]
    r = np.hypot(v[:, 0], v[:, 1])
    v[:, :2] *= ((r + 0.08 * np.sin(33 * np.arctan2(v[:, 1], v[:, 0])) * (r > 9.3)) / r)[:, None]     # a rippled outside
    body = trimesh.Trimesh(v[:, [0, 2, 1]] * (1, -1, 1), np.asarray(out.tri_verts), process=False)    # bore along Y, head +Z
    pose = C.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0))
    metal, report = G.general(C.Sketch(body), pose, bore_mm=17.3, shank=(3.0, 1.4))
    sec = metal.section(plane_normal=(0, 1, 0), plane_origin=(0, 0, 0)).vertices
    r, deg = np.hypot(sec[:, 0], sec[:, 2]), np.degrees(np.arctan2(sec[:, 2], sec[:, 0]))
    low = r[(r > 9.4) & (deg < -20) & (deg > -160)]
    assert len(low) > 40 and np.ptp(low) < 0.02, (len(low), np.ptp(low))
    assert report["shank"] == {"width_mm": 3.0, "thickness_mm": 1.4}


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
