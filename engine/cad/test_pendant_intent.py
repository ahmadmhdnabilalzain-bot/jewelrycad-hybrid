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


def test_every_stud_subtype_is_stud_sized():
    assert PS.typical("earring.stud.martini", "earring")[0] == 8.0


if __name__ == "__main__":
    test_oval_and_rectangle_are_not_round_and_square()
    test_a_named_outline_reaches_the_form()
    test_chain_length_is_not_its_width()
    test_every_stud_subtype_is_stud_sized()
    print("PASS")
