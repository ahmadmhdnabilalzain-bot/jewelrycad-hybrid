"""Run: uv run python engine/cad/test_bracelet_job.py: a bracelet order through cad.categories — the ordered size
reaches the metal, the bench list and the cast solids are declared, and no 3D sketch is asked for."""
import json
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import design_spec  # noqa: E402
import nonring  # noqa: E402
import recommend  # noqa: E402
from cad import categories, intent as I, plan  # noqa: E402
from cad.bracelets import sizing  # noqa: E402
from cad.bracelets.model import Order  # noqa: E402
from cad.types import PlanGap  # noqa: E402

READINGS = ENGINE.parent / "analysis/understanding/readings_r2.json"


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
