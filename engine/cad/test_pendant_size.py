"""SURFACE-07: the size of a hung piece is the order's, else the photo stone's, else a stated typical one.

    uv run python -P engine/cad/test_pendant_size.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import understand as U  # noqa: E402
from cad import pendant_size as PS  # noqa: E402


def spec(piece_type="pendant.solitaire", category="pendant", stones=()):
    return U.parse_spec({"piece": {"category": category, "type": piece_type, "subtypes": []}, "stones": list(stones)})


def stone(size_mm=5.0, size_rel=0.25, ref="piece_width"):
    return {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
            "size_mm_est": size_mm, "size_rel": size_rel, "size_ref": ref}


def test_order_wins():
    s = PS.size_of(spec(stones=[stone()]), order_mm=33.0)
    assert (s.mm, s.basis) == (33.0, "order") and "warning" not in s.as_report()
    for bad in (0.5, 900.0):
        try:
            PS.size_of(spec(), order_mm=bad)
        except ValueError as e:
            assert "size" in str(e)
        else:
            raise AssertionError(f"order {bad} accepted")


def test_stone_then_typical():
    s = PS.size_of(spec(stones=[stone(5.0, 0.25)]))
    assert (s.mm, s.basis) == (20.0, "stone"), s
    for st in (stone(ref="finger_id"), stone(5.0, 0.02)):  # not a piece ratio; a misread ratio (250 mm)
        t = PS.size_of(spec(stones=[st]))
        assert t.basis == "typical" and "warning" in t.as_report(), t
    assert PS.size_of(spec("pendant.drop")).mm == 45.0
    assert PS.size_of(spec("earring.stud", "earring")).mm == 8.0
    assert PS.size_of(spec("earring.drop", "earring")).mm == 25.0


if __name__ == "__main__":
    test_order_wins()
    test_stone_then_typical()
    print("PASS")
