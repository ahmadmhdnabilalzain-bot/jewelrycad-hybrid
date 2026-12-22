"""The shared stone rules (engine/seat_rules.py): one answer for the CAD path, the mesh path, the recommendation and the
stone policy, read from the knowledge base (STONES-04, DOCS-03, KNOWDATA-02, KNOWDATA-03)."""

import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import karat as K
import recommend as R
import seat_rules as SR
import seats as S
import stone_policy as P

SIZES = (0.9, 1.5, 2.5, 3.0, 4.0, 4.99, 5.0, 6.5, 8.0, 8.1, 9.3, 11.3, 14.0)


def test_one_prong_diameter_everywhere():
    for w in SIZES:
        assert S.prong_diameter(w) == SR.prong_diameter(w) == float(R.prong_d(w)), w
        for karat in (14, 18, 21, 22):
            for st, fragile in (("cz", False), ("emerald", True)):
                h = P.construction_rules(st, "round", w, karat, "prong")["holder_params"]
                assert h["prong_d"] == SR.prong_diameter(w, karat=karat, fragile=fragile), (w, karat, st)


def test_prong_diameter_values():
    want = {1.0: 0.53, 1.5: 0.555, 3.0: 0.60, 4.0: 0.70, 5.0: 0.85, 6.5: 1.08, 8.0: 1.08, 8.1: 1.2, 11.3: 1.469}
    for w, d in want.items():
        assert abs(SR.prong_diameter(w) - d) < 1e-3, (w, SR.prong_diameter(w))
    ds = [SR.prong_diameter(w / 10) for w in range(8, 160)]
    assert all(b >= a - 1e-9 for a, b in zip(ds, ds[1:])), "a bigger stone never gets a thinner prong"
    assert all(SR.prong_diameter(w) >= 1.2 for w in (8.01, 8.1, 9.0, 12.0))  # PR-069
    assert SR.prong_diameter(5.0, "princess") == 1.07 and SR.prong_diameter(4.0, "princess") == 0.70
    assert SR.prong_diameter(6.5, karat=22) == K.scale_part("prong", 1.08, 22)
    for bad in (0, -1, float("nan"), float("inf")):
        try:
            SR.prong_diameter(bad)
        except ValueError:
            continue
        raise AssertionError(f"stone width {bad} must be refused")


def test_prong_count():
    assert [SR.prong_count(w) for w in (3.0, 5.0, 5.2, 9.0)] == [4, 4, 6, 6]  # 0.5 ct is 5.12 mm
    assert SR.prong_count(9.0, photo=4) == 4, "the photo's count wins"
    assert SR.prong_count(7.0, "pear", 10.0) == 5 and SR.prong_count(7.0, "emerald", 9.0) == 4
    assert SR.prong_count(5.0, "oval", 7.0) == 6 and SR.prong_count(4.0, "oval", 5.0) == 4
    # the policy raises a photo's 4 only where the stone or the metal needs it, not on a tough stone in 18k
    assert P.construction_rules("diamond_lab", "round", 6.5, 18, "prong")["holder_params"]["prong_min"] == 4
    assert P.construction_rules("diamond_lab", "round", 6.5, 22, "prong")["holder_params"]["prong_min"] == 6
    assert P.construction_rules("diamond_lab", "round", 6.5, 18, "prong")["holder_params"]["prong_count"] == 6


def test_bezel_walls():
    for w, walls in ((3.0, (0.45, 0.25)), (5.0, (0.45, 0.25)), (6.5, (0.625, 0.3)), (8.0, (0.8, 0.3)), (9.0, (0.8, 0.4))):
        assert SR.bezel_walls(w) == walls, (w, SR.bezel_walls(w))
        for karat in (18, 22):
            h = P.construction_rules("cz", "round", w, karat, "bezel")["holder_params"]
            assert (h["bezel_wall_base"], h["bezel_wall_lip"]) == SR.bezel_walls(w, karat)
    assert SR.bezel_walls(3.0, 22)[0] == K.part_minimum("bezel_wall", 22)


def test_beads_and_tips():
    for w in (0.8, 1.0, 1.2, 1.5, 2.0):
        assert S.bead_diameter(w) == SR.bead_diameter(w)
    assert (SR.bead_diameter(0.8), SR.bead_diameter(1.2), SR.bead_diameter(2.0)) == (0.43, 0.6, 0.65)
    assert (SR.bead_diameter(0.8, True), SR.bead_diameter(1.5, True)) == (0.35, 0.45)
    for w in SIZES:
        top, crown = S.seat_levels("round", w)
        assert SR.prong_tip(w, top, crown) >= SR.prong_tip_set(w, top, SR.prong_diameter(w)) - 1e-9


def test_the_numbers_come_from_the_knowledge_base():
    rules = yaml.safe_load(SR.BENCH.read_text(encoding="utf-8"))
    rules["prong_head"]["prong_diameter"]["table"][-1]["min"] = 2.0
    with tempfile.TemporaryDirectory() as d:
        path, orig = Path(d) / "engine_defaults.yaml", SR.BENCH
        path.write_text(yaml.safe_dump(rules, allow_unicode=True), encoding="utf-8")
        SR.bench.cache_clear()
        SR.BENCH = path
        try:
            assert SR.prong_diameter(9.0) == 2.0
        finally:
            SR.BENCH = orig
            SR.bench.cache_clear()
    assert SR.prong_diameter(9.0) == 1.2


def test_carats():
    """Trade weights: a 6.5 mm round diamond is 1.0 ct, a 7 x 5 emerald cut about 1 ct; CZ is 1.65 x a diamond."""
    assert abs(SR.carat_weight("round", 6.5, 6.5) - 1.02) < 0.02
    known = {("emerald", 6.68, 4.95): 1.0, ("princess", 5.5, 5.5): 1.0, ("oval", 7.7, 5.7): 1.0,
             ("pear", 8.5, 5.5): 1.0, ("marquise", 10.0, 5.0): 1.0}
    for (cut, L, W), ct in known.items():
        assert abs(SR.carat_weight(cut, L, W) - ct) < 0.15, (cut, SR.carat_weight(cut, L, W))
    cz = P.construction_rules("cz", "round", 6.5, 18)["export_stone"]["extra"]["density"]
    assert abs(SR.carat_weight("round", 6.5, 6.5, cz) / SR.carat_weight("round", 6.5, 6.5) - 5.8 / 3.52) < 1e-9
    try:
        SR.carat_weight("hexagon", 3, 3)
    except ValueError:
        return
    raise AssertionError("an unknown cut has no weight")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all seat rule checks passed")
