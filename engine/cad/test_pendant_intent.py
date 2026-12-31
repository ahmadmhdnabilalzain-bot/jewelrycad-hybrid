"""The words and findings of a reading that shape a pendant: outline, chain width, and the size rules around them.

    uv run python -P engine/cad/test_pendant_intent.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import understand as U  # noqa: E402
from cad import pendant_intent as PI  # noqa: E402
from cad import pendant_size as PS  # noqa: E402


def spec(ptype="pendant.drop", notes="", findings=()):
    return U.parse_spec({"piece": {"category": "pendant", "type": ptype, "subtypes": []}, "stones": [],
                         "findings": list(findings), "notes": notes})


def body(notes, ptype="pendant.drop") -> dict:
    return next(e for e in PI.pendant_intent(spec(ptype, notes)).elements if e.name == "body").params


def test_oval_and_rectangle_are_not_round_and_square():
    for notes, narrow in (("oval disc", True), ("rectangular plate", True), ("square plate", False)):
        p = body(notes)
        assert (p["width"] < p["length"]) == narrow, (notes, p)


def test_a_named_outline_reaches_the_form():
    assert body("an oval medallion", "pendant.medallion")["outline"] == "oval"
    assert body("a round locket", "pendant.locket")["outline"] == "round"
    assert "outline" not in body("a medallion", "pendant.medallion")


def test_chain_length_is_not_its_width():
    for detail, width in (("450 mm cable chain, 1.2 mm wide", 1.2), ("450 mm chain", PI.CHAIN_DEFAULT_MM)):
        got = PI.chain_width(spec(findings=[{"type": "chain.cable", "detail": detail}]))
        assert got == width, (detail, got)


def elements(stones, ptype="pendant.geometric", notes="") -> dict:
    s = U.parse_spec({"piece": {"category": "pendant", "type": ptype, "subtypes": []}, "stones": stones,
                      "notes": notes})
    return {e.name: e for e in PI.pendant_intent(s).elements}


def pave(**kw) -> dict:
    return {"role": "melee", "shape": "round", "count": 49, "setting": "pave", "arrangement": "pave_field", **kw}


def halo(**kw) -> list:
    return [{"role": "centre", "shape": "round", "count": 1, "setting": "prong", "arrangement": "single", **kw},
            {"role": "halo", "shape": "round", "count": 26, "setting": "prong", "arrangement": "halo"}]


def test_a_counted_grid_fills_a_rectangular_plate():
    grid = {"rows": 7, "per_row": 7, "size_mm_est": 1.3, "size_rel": 0.12, "size_ref": "piece_width"}
    p = elements([pave(**grid, field_rel=[0.9, 0.6])])["body"].params
    assert p["outline"] == "square" and abs(p["width"] / p["length"] - 1.5) < 1e-6, p
    assert elements([pave(**grid)], notes="teardrop plate")["body"].params["outline"] == "teardrop"
    assert elements([pave(**grid, field_rel=[0.9, 0.9, 0.785])])["body"].params["outline"] == "teardrop"


def test_unsized_pave_is_melee_not_a_centre_stone():
    assert elements([pave()], "pendant.medallion")["pave"].params["size_mm"] == PI.PAVE_DEFAULT_MM


def test_a_halo_disc_is_the_head_and_its_unsized_centre_holds_the_halo():
    els = elements(halo(), "pendant.solitaire", "halo disc")
    assert els["body"].template == "pendant.head" and "setting" not in els, list(els)
    p = els["body"].params
    from cad import heads as H
    assert len(H.halo_head("round", p["size_mm"], p["size_mm"], melee_d=p["melee_mm"], count=26, karat=18).stones) == 26
    assert "derived from the stones" in PI.design(U.parse_spec(
        {"piece": {"category": "pendant", "type": "pendant.solitaire", "subtypes": []}, "stones": halo()})).report[1]["why"]
    # a centre size the reading gives is never widened
    assert elements(halo(size_mm_est=5.0), "pendant.solitaire")["body"].params["size_mm"] == 5.0


def test_every_stud_subtype_is_stud_sized():
    assert PS.typical("earring.stud.martini", "earring")[0] == 8.0


if __name__ == "__main__":
    test_oval_and_rectangle_are_not_round_and_square()
    test_a_named_outline_reaches_the_form()
    test_chain_length_is_not_its_width()
    test_every_stud_subtype_is_stud_sized()
    test_a_counted_grid_fills_a_rectangular_plate()
    test_unsized_pave_is_melee_not_a_centre_stone()
    test_a_halo_disc_is_the_head_and_its_unsized_centre_holds_the_halo()
    print("PASS")
