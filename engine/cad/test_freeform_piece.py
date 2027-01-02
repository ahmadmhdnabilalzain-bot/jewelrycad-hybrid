"""cad/freeform_piece.py: the general body takes over a whole piece the exact CAD cannot.
`uv run python engine/cad/test_freeform_piece.py`"""
import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parents[1])  # not engine/cad: cad/coverage.py would shadow numba's `coverage`

import numpy as np
import trimesh

from cad import freeform_piece as P
from cad.freeform_types import FreeformError
from design_spec import DesignSpec, Head, Piece, Shank, StoneGroup


def _ring() -> trimesh.Trimesh:
    """A sketch: a plain band with a flat table on top, finger axis Y, head +Z."""
    band = trimesh.creation.torus(9.6, 1.0, major_sections=200, minor_sections=48)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    table = trimesh.creation.box((7.0, 5.0, 1.6))
    table.apply_translation((0, 0, 10.6))
    return trimesh.boolean.union([band, table], engine="manifold")


def _spec(stones=()) -> DesignSpec:
    return DesignSpec(piece=Piece(category="ring", type="ring.fashion.motif"), stones=list(stones))


def test_open_shank_keeps_its_finger_size():
    """Seen on rg173 (bypass): an open shank got neither a finger hole nor a size."""
    spec = _spec()
    spec.shank = Shank(style="shank.bypass", profile="profile.d_shape", open=True)
    assert P.request_for(spec, 17.3, None, 18).finger_hole.id_mm == 17.3


def test_verify_reads_the_general_body_step():
    """Without this the delivery check does not know the pair count or how the general body's stones are cast."""
    import verify
    report = {"steps": [{"step": "cad_build", "status": "failed", "report": "PlanGap: x"},
                        {"step": "general_body", "report": {"cast_bodies": 2, "stone_rows": [{"cast_in_place": True}]}}]}
    view = verify.JobView(Path("."), report=report)
    assert verify.cast_bodies(view) == 2 and verify.stones_cast_in_place(view) is True


def test_takeover_only_on_a_named_gap():
    gap = [{"step": "cad_intent", "report": {}}, {"step": "cad_build", "report": "PlanGap: no builder"}]
    crash = [{"step": "cad_build", "report": "BuildCrash: the CAD kernel crashed"}]
    assert P.is_gap(gap) and not P.is_gap(crash) and not P.is_gap([])


def test_only_what_was_measured_is_claimed_as_built():
    """A plain band with a ball was reported as carrying an owl, openwork, enamel and a hammered texture (FF-01)."""
    from cad import content
    ball = trimesh.creation.icosphere(subdivisions=3, radius=2.0)
    ball.apply_translation((0, 0, 11.0))
    mesh = trimesh.boolean.union([_ring(), ball], engine="manifold")
    spec = _spec()
    spec.shank, spec.head = Shank(style="shank.plain", profile="profile.d_shape"), Head(style="head.figurative")
    spec.motifs, spec.techniques, spec.openwork = ["custom:owl"], ["enamel.champleve", "texture.hammered"], True
    claims, _ = P._claims(spec, mesh, [], mesh)
    assert {"shank.style", "head.style"} <= set(claims), claims  # carried by the sketch
    unbuilt = {"motif:custom:owl", "openwork", "technique:enamel.champleve", "technique:texture.hammered"}
    assert not unbuilt & set(claims), claims
    failing = content.check(mesh, [], spec, claims=claims)["failing"]
    assert all(any(f.startswith(f"not built: {k}") for f in failing) for k in unbuilt), failing


def _through_the_job(spec, order):
    """job.cad_geometry on a non-ring whose exact CAD stops by name: (what the general body got, cad_info)."""
    import job
    placed, got = trimesh.creation.box((4, 4, 4)), {}

    class PlanGap(Exception):
        pass

    def gap(*a):
        raise PlanGap("no builder")

    def body(*a):
        got["order"] = a[6]
        return (trimesh.creation.box((5, 5, 5)), [], [], placed), {"stone_places": {}}

    keep = job.step_cad_intent, P.step_general_body
    job.step_cad_intent, P.step_general_body = gap, body
    try:
        out = job.cad_geometry(job.Steps(), lambda n, m: m, trimesh.creation.box((1, 1, 1)), spec, {}, "18k", True,
                               None, None, Path("."), order=order)
    finally:
        job.step_cad_intent, P.step_general_body = keep
    return got, out[5], placed


def test_a_non_ring_general_body_is_compared_with_its_placed_sketch():
    """It was compared with nothing, so a chain built as a solid rod passed (FF-02)."""
    spec = DesignSpec(piece=Piece(category="pendant", type="pendant.figure"))
    _, info, placed = _through_the_job(spec, None)
    assert info["rebuilt_from"] is placed, info["rebuilt_from"]


def test_the_order_reaches_the_general_body():
    """An ordered bracelet length was dropped and every bracelet was built at 65 mm (FF-08)."""
    spec = DesignSpec(piece=Piece(category="bracelet", type="bracelet.bangle"))
    got, _, _ = _through_the_job(spec, {"length_mm": 200.0})
    assert got["order"] == {"length_mm": 200.0}, got


def test_no_sketch_stops_by_name():
    try:
        P.step_general_body(_spec(), None, None, None, 17.3, "18", {}, lambda c: c)
    except FreeformError as e:
        assert "3D sketch" in str(e), e
    else:
        raise AssertionError("built without a sketch")


def test_stones_are_laid_on_the_head_without_overlap():
    body = _ring()
    pts, nrm = P._face_candidates(body, ring=True)
    rows = P._lay(pts, nrm, 4, 1.3, [])
    where = np.array([p for p, _ in rows])
    assert (where[:, 2] > 0).all(), where  # never the inside of the band under the finger
    gaps = [np.linalg.norm(a - b) for i, a in enumerate(where) for b in where[i + 1:]]
    assert min(gaps) >= 1.3 * P.STONE_GAP - 1e-6, gaps


def test_a_centre_stone_stands_in_the_middle_of_a_flat_top():
    """The highest point of a flat table is roughness: a centre stone was set 3.4 mm off, at the table's edge."""
    body = _ring()
    rough = body.subdivide_to_size(0.4)
    rough.vertices = rough.vertices + np.random.default_rng(0).normal(0.0, 0.004, rough.vertices.shape)
    for piece in (body, rough):
        (at, _), = P._lay(*P._face_candidates(piece, ring=True), 1, 1.3, [])
        assert np.hypot(at[0], at[1]) < 0.4, at


def test_the_first_stone_goes_to_the_middle_of_a_flat_top_not_its_rim():
    """The highest sample of a fitted flat top is a corner: a stone there had no metal under it."""
    table = trimesh.creation.box((7.0, 5.0, 1.6))
    table.apply_translation((0, 0, 10.6))
    table = table.subdivide_to_size(0.5)
    table.vertices[np.argmax(table.vertices @ [1.0, 1.0, 1.0])] += (0, 0, 0.05)  # one corner stands proud
    seats, _ = P.seats_for(_spec([StoneGroup(role="centre", shape="round", count=1, arrangement="solitaire", setting="bezel")]), [(2.6,)],
                           None, [], table, ring=True)
    assert np.hypot(*seats[0].position[:2]) < 0.4, seats[0].position


def test_bead_stones_on_bare_wire_get_prong_heads_and_say_so():
    """Seen on rg168: a bead pin beside a stone laid on openwork falls off the body."""
    wire = trimesh.creation.torus(9.6, 0.4, major_sections=200, minor_sections=24)
    wire.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    stone = StoneGroup(role="accent", shape="round", count=3, arrangement="row", setting="bead")
    seats, places = P.seats_for(_spec([stone]), [(1.0,)], None, [], wire, ring=True)
    assert {s.setting for s in seats} == {"prong"} and "prong heads in place of bead" in places[0], places


def test_a_measured_stone_facing_the_finger_is_laid_on_the_head():
    """rg230: the sketch's one stone was read with its table looking into the finger."""
    from types import SimpleNamespace
    stone = StoneGroup(role="accent", shape="round", count=1, arrangement="single", setting="bezel")
    read = SimpleNamespace(group=0, position=(0.0, -0.59, 8.78), direction=(0.0, -0.68, -0.73), x_axis=None)
    seats, places = P.seats_for(_spec([stone]), [(1.2,)], None, [read], _ring(), ring=True)
    assert seats[0].direction[2] > 0 and "faced the finger" in places[0], (seats, places)
    out = SimpleNamespace(group=0, position=(0.0, -0.59, 8.78), direction=(0.0, -0.68, 0.73), x_axis=None)
    assert P.seats_for(_spec([stone]), [(1.2,)], None, [out], _ring(), ring=True)[1] == {0: "sketch"}


def test_whole_ring_with_a_stone():
    """The finished solid: closed, one body, the hole at the size, the stone seated, the report naming the path."""
    stone = StoneGroup(role="centre", shape="round", count=1, arrangement="solitaire", setting="bezel", size_rel=0.15)
    mesh, _, stones, rep = P.isolated(_spec([stone]), _ring(), id_mm=17.3, karat=18)
    assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1
    assert len(stones) == 1 and rep["stone_places"] == {"stones[0]": "laid on the face"}
    hits, _, _ = mesh.ray.intersects_location([[0, 0, 0]] * 4, [[1, 0, 0], [-1, 0, 0], [0, 0, -1], [0, 0, 1]],
                                              multiple_hits=False)
    assert np.allclose(np.linalg.norm(hits, axis=1), 17.3 / 2, atol=0.02), np.linalg.norm(hits, axis=1)
    assert rep["report"][0]["built"] == "general body from the 3D sketch"


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
