"""Run: uv run python engine/cad/test_bracelet_job.py: a bracelet order through cad.categories — the ordered size
reaches the metal, the bench list and the cast solids are declared, and no 3D sketch is asked for."""
import json
import math
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import numpy as np
import rhino3dm
import trimesh

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import design_spec  # noqa: E402
import export  # noqa: E402
import final_check  # noqa: E402
import nonring  # noqa: E402
import recommend  # noqa: E402
import seats  # noqa: E402
import verify  # noqa: E402
from cad import categories, intent as I, plan  # noqa: E402
from cad import quality as Q  # noqa: E402
from cad.bracelets import sizing  # noqa: E402
from cad.bracelets.model import Order  # noqa: E402
from cad.types import PlanGap  # noqa: E402

READINGS = ENGINE.parent / "analysis/understanding/readings_r2.json"
COMPLEX = ENGINE.parent / "analysis/bench_complex/readings.json"


def spec_of(key):
    return design_spec.from_dict(json.loads(READINGS.read_text())["readings"][key]["spec"])


def test_the_row_asks_for_the_ordered_size_and_no_sketch():
    row = categories.of("bracelet")
    assert row.sized_by_order and not row.needs_sketch and not row.on_finger
    assert categories.of("ring").needs_sketch and not categories.of("ring").sized_by_order


def test_a_bangle_goes_round_the_ordered_hand():
    for length in (170.0, 200.0, 230.0):
        d, _how = sizing.round_inner(Order(length_mm=length))
        assert abs(math.pi * d - length) < 0.01, (length, d)
        (major, minor), _how = sizing.oval_inner(Order(length_mm=length))
        import bracelet as B
        assert major > minor and abs(B.ellipse_perimeter(major / 2, minor / 2) - length) < 0.2, (length, major, minor)


def test_the_mesh_path_reads_the_ordered_bangle_size():
    spec = spec_of("CB20")
    rec = recommend.recommend(spec, 18, length_mm=210.0)
    assert nonring.bracelet_target(spec, rec) == ("inner", 210.0)
    assert abs(nonring.bracelet_target(spec, recommend.recommend(spec, 18))[1] - 210.0) > 1  # no order: the oval


def test_an_order_becomes_a_built_piece_with_its_bench_list():
    it = I.design_intent(spec_of("CB20"), None, karat=18, order={"length_mm": 200.0})
    assert it.category == "bracelet" and it.id_mm is None and not it.missing, it.missing
    assert it.cast_bodies == 2 and len(it.stones) == 16
    asm, rep = plan.build(json.loads(it.to_json()))
    mesh = plan.to_mesh(asm)
    assert mesh.is_watertight and len(mesh.split(only_watertight=False)) == 2
    checked = rep["report"][0]["checked"]
    assert abs(checked["target_mm"] - sizing.oval_inner(Order(length_mm=200.0))[0][0]) < 0.01, checked
    assert [b["item"] for b in rep["bought"]] == ["hinge pin wire", "safety catch"], rep["bought"]


def test_a_beaded_box_head_is_built_and_only_then_claimed():
    raw = json.loads(COMPLEX.read_text())["readings"]["N7"]["design_spec"]
    it = I.design_intent(design_spec.from_dict(raw), None, karat=18, order={"length_mm": 180.0})
    assert not it.missing, it.missing
    assert not any("granulation" in n for n in it.notes), it.notes
    asm, _rep = plan.build(json.loads(it.to_json()))
    mesh = plan.to_mesh(asm)
    assert mesh.is_watertight
    metal = seats.trimesh_to_manifold(mesh)
    checked = Q.stone_checks(metal, asm.stones(), expected=4)
    assert checked["pass"], checked["problems"]
    for stone in asm.stones():
        p, up, x = (np.asarray(v, float) for v in (stone.position, stone.direction, stone.x_axis))
        y, r = np.cross(up, x), min(stone.size_mm) / 2
        for a, b in ((1, 1), (1, -1), (-1, 1), (-1, -1)):  # past a claw's skin, inside a bead's
            at = p + (a * x + b * y) * (r + 0.46) / math.sqrt(2) + 0.35 * up
            probe = m3d.Manifold.sphere(0.08, 24).translate([float(c) for c in at])
            assert (metal ^ probe).volume() > 0.9 * probe.volume(), f"no bead at corner {a}, {b}: {at}"
    for plain in ("", "claw head"):  # without the box read, the claw basket is built and nothing is claimed
        raw["stones"][0]["setting_detail"] = plain
        missing = {m["key"] for m in I.design_intent(design_spec.from_dict(raw), None, karat=18).missing}
        assert missing == {"head.style", "technique:granulation"}, missing


def test_a_tilted_round_gem_is_found_in_its_3dm():
    stone = export.Stone("round", (2.2, 2.2), (10.0, 0.0, 20.0), (0.35, 0.0, 0.94), "flush")
    gem = rhino3dm.File3dm()
    layer = rhino3dm.Layer()
    layer.Name = "Stones"
    at = rhino3dm.ObjectAttributes()
    at.LayerIndex = gem.Layers.Add(layer)
    gem.Objects.AddBrep(export.gem_brep(stone), at)
    with tempfile.TemporaryDirectory() as tmp:
        gem.Write(f"{tmp}/g.3dm", 7)
        boxes = final_check.read_3dm(f"{tmp}/g.3dm").gems
    assert final_check._gems_match(boxes, [stone]).status == final_check.PASS
    moved = export.Stone("round", (2.2, 2.2), (10.2, 0.0, 20.0), (0.35, 0.0, 0.94), "flush")
    assert final_check._gems_match(boxes, [moved]).status == final_check.FAIL


def test_the_casting_answer_of_a_cad_job_is_yes_or_no():
    """It is read from the stones the CAD build placed, not from what the policy would allow."""
    for rows, want in (([{"cast_in_place": True}, {"cast_in_place": False}], True), ([{"cast_in_place": False}], False),
                       ([], None), (None, None)):
        report = {"stone_rows": rows}
        view = SimpleNamespace(step_report=lambda name: report if name == "cad_build" else None)
        assert verify.stones_cast_in_place(view) is want, (rows, want)


def band(perimeter, opening_deg=0.0):
    """A rigid band 8 mm wide and 2 mm thick whose oval inside is `perimeter` round, `opening_deg` cut out of it."""
    (major, minor), _how = sizing.oval_inner(Order(length_mm=perimeter))
    ring = m3d.CrossSection.circle(1.0, 720).scale((major / 2 + 2, minor / 2 + 2))
    solid = (ring - m3d.CrossSection.circle(1.0, 720).scale((major / 2, minor / 2))).extrude(8.0)
    if opening_deg:
        half = math.radians(opening_deg) / 2
        wedge = [[0, 0], [99 * math.sin(half), -99 * math.cos(half)], [-99 * math.sin(half), -99 * math.cos(half)]]
        solid -= m3d.CrossSection([wedge[::-1]], m3d.FillRule.Positive).extrude(8.0)
    mesh = solid.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def test_the_final_check_measures_the_inside_of_a_bangle():
    for metal in (band(200.0), band(200.0, 60.0)):
        assert abs(final_check.inside_perimeter(metal) - 200.0) < 0.6
        (ok,) = final_check.check_bracelet_size(metal, final_check.Expected("bracelet", 1, bangle=True, length_mm=200.0))
        assert ok.status == final_check.PASS, ok.line()
        (bad,) = final_check.check_bracelet_size(metal, final_check.Expected("bracelet", 1, bangle=True, length_mm=180.0))
        assert bad.status == final_check.FAIL, bad.line()


def test_the_final_check_holds_a_bracelet_to_the_ordered_length():
    def check(**kw):
        return final_check.check_bracelet_size(None, final_check.Expected("bracelet", 20, **kw))[0].status
    assert check(length_mm=180.0, built_length_mm=179.2) == final_check.PASS
    assert check(length_mm=180.0, built_length_mm=170.0) == final_check.FAIL
    assert check(length_mm=180.0) == final_check.WARN
    assert check(built_length_mm=180.0) == final_check.WARN


def test_an_intent_without_the_bracelet_element_is_a_named_gap():
    try:
        plan.build({"category": "bracelet", "elements": [], "stones": []})
    except PlanGap as e:
        assert "bracelet" in str(e), e
        return
    raise AssertionError("an empty bracelet intent was built")


if __name__ == "__main__":
    for test in [v for k, v in list(globals().items()) if k.startswith("test_")]:
        test()
        print("ok", test.__name__)
    print("test_bracelet_job: OK")
