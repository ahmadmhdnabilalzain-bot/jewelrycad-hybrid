"""Nothing the reading names is lost without a word (cad/coverage.py, cad/rows.py): every recorded reading is either laid
in full or listed as missing, and cad.plan refuses a design with anything missing. Plain asserts; run from engine/ with
`python -P`."""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import design_spec as D  # noqa: E402
from cad import categories, coverage, intent as I, plan, rows as RW, shanks as SH  # noqa: E402
from cad.types import Assembly, PlanGap  # noqa: E402

ID = 17.32
READINGS = json.loads((ROOT / "analysis" / "understanding" / "readings.json").read_text())["readings"]


def ring(stones=(), shank=None, head=None, **kw):
    return D.from_dict({"piece": {"category": "ring", "type": kw.pop("type", "ring.fashion"), **kw.pop("piece", {})},
                        "shank": shank or {"style": "shank.plain", "profile": "profile.d_shape", "width_class": "medium"},
                        "head": head or {"style": "head.none_band"}, "stones": list(stones), "symmetry": "mirror", **kw})


def refused(call, *words):
    try:
        call()
    except PlanGap as e:
        assert all(w in str(e) for w in words), f"{e!s} does not name {words}"
        return
    raise AssertionError(f"built without a word; expected a PlanGap naming {words}")


def angles(stones):
    return np.sort([math.degrees(math.atan2(s.position[0], s.position[2])) for s in stones])


def test_every_recorded_reading_is_accounted_for():
    for key, rec in READINGS.items():
        spec = D.from_dict(rec["spec"])
        if spec.piece.category not in categories.BUILDERS:
            refused(lambda s=spec: I.design_intent(s, id_mm=ID), "piece.category", spec.piece.category)
            continue
        if spec.piece.category != "ring":
            continue                      # each kind's own planner test holds its readings (test_pendant_intent, ...)
        it = I.design_intent(spec, id_mm=ID)
        claimed = {k for e in it.elements for k in e.covers}
        named = {m["key"] for m in it.missing}
        for ask in coverage.asks(I.reimagine(spec, [])):
            assert ask.key in claimed | named, f"{key}: {ask} is lost"
        for c in it.counts:
            assert c["laid"] >= c["asked"] - coverage.allowed_loss(c) or f"stones[{c['group']}]" in named, f"{key}: {c}"
        if named:
            refused(lambda it=it: plan.build(it), *sorted(named)[:1])


def test_shapes_with_no_builder_are_named():
    for key, words in (("rg112", "calligraphy"), ("stark", "wolf_head"), ("scrollband", "acanthus")):
        it = I.design_intent(D.from_dict(READINGS[key]["spec"]), id_mm=ID)
        assert any(words in m["what"] for m in it.missing), (key, it.missing)


def test_two_fields_on_one_strip_of_band_are_a_gap():
    stone = lambda group, x: I.StoneIntent("round", (1.0,), (x, 0.0, 0.0), (0.0, 0.0, 1.0), "pave", "shank", group)
    rows = [{"asked": 1, "shape": "round", "role": "accent"}, {"asked": 1, "shape": "round", "role": "melee"}]
    gaps = coverage.clash_gaps([stone(0, 0.0), stone(1, 0.5)], rows)
    assert [(m["key"], "on top of stones[0]" in m["why"]) for m in gaps] == [("stones[1]", True)], gaps
    assert not coverage.clash_gaps([stone(0, 0.0), stone(1, 1.2)], rows)


def test_the_mermaid_fields_share_the_band():
    it = I.design_intent(D.from_dict(READINGS["mermaid"]["spec"]), id_mm=ID)
    laid = {c["group"]: (c["laid"], c["asked"]) for c in it.counts}
    assert laid[1] == (30, 30) and laid[2] == (120, 120), laid
    assert not coverage.clash_gaps(it.stones, it.counts), coverage.clash_gaps(it.stones, it.counts)


def test_a_figure_and_a_centre_stone_are_both_kept():
    it = I.design_intent(D.from_dict(READINGS["mermaid"]["spec"]), id_mm=ID)
    assert {"centre_setting", "motif"} <= {e.name for e in it.elements}, [e.name for e in it.elements]


def test_row_counts():
    pave = {"role": "accent", "shape": "round", "arrangement": "row", "setting": "pave", "size_rel": 0.07}
    centre = {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong", "size_rel": 0.35,
              "prongs": 4}
    sh = {"style": "shank.pave", "profile": "profile.flat", "width_class": "medium"}
    for n in (5, 14, 19):
        it = I.design_intent(ring([{**pave, "count": n}], sh), id_mm=ID)
        a = angles(it.stones)
        assert len(a) == n and np.allclose(a, -a[::-1], atol=0.2), (n, a)        # centred, symmetric ...
        assert (np.abs(a).min() < 0.2) == bool(n % 2), (n, a)                    # ... an odd count has a stone at the top
        it = I.design_intent(ring([centre, {**pave, "count": n}], sh, {"style": "head.prong_4"}), id_mm=ID)
        assert sum(s.part == "shank" for s in it.stones) == n and not it.missing, (n, it.missing)
    it = I.design_intent(ring([{**pave, "count": 40, "arrangement": "eternity"}], sh), id_mm=ID)
    a = angles(it.stones)
    assert len(a) == 40 and np.ptp(np.diff(np.r_[a, a[0] + 360])) < 0.1, a       # all the way round, one spacing


def test_a_row_uses_the_judges_recount():
    pave = {"role": "accent", "shape": "round", "count": 14, "arrangement": "row", "setting": "pave", "size_rel": 0.06}
    centre = {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong", "size_rel": 0.3}
    it = I.design_intent(ring([centre, pave], {"style": "shank.pave", "profile": "profile.flat"},
                              {"style": "head.prong_4"}), id_mm=ID, overrides={"pave_per_side": 9})
    assert it.expected_stones == 19 and it.counts[1]["read"] == 14 and it.counts[1]["by"] == "correction", it.counts


def test_split_is_exact():
    for n in range(1, 30):
        for k in range(1, 6):
            assert sum(RW.split(n, k)) == n and max(RW.split(n, k)) - min(RW.split(n, k)) <= 1


def test_a_stone_wider_than_the_band_ends():
    """A pitch no chord of the band reaches ends the row short instead of marching for ever; a pitch, size or count
    that is no positive number is refused by name."""
    from cad import ornaments as O
    r = ID / 2
    path = {"theta": [0.0, 180.0], "w": [2.0] * 2, "t": [1.6] * 2, "y": [0.0] * 2, "r_in": [r] * 2, "mirror": True}
    track = RW.Track(path)
    wide = 2 * (r + 1.6) + 5.0                                       # wider than the band's outside diameter
    assert len(RW.lay(track, 5, wide)) <= 1 and len(RW.lay(track, 5, wide, start=20.0)) <= 2
    assert RW.lay(track, 5, wide, full=True) == []
    assert RW.fitting_pitch(track, 5, wide, 0.85) < wide             # it steps down to a pitch that fits
    for bad in (math.inf, math.nan, 0.0, -1.0):
        refused(lambda b=bad: RW.lay(track, 5, b), "pitch")
        refused(lambda b=bad: RW.fitting_pitch(track, 5, b, 0.85), "pitch")
        refused(lambda b=bad: O.butterfly_pave(22, b), "stone")
    refused(lambda: O.butterfly_pave(-1, 1.0), "count")
    assert O.butterfly_pave(22, 500.0)[1]                            # a huge read size steps down as well


def test_every_profile_has_its_own_section():
    known = {plan.band_section(p) for p in D.vocabulary()["profile"]}
    assert len(known) == len(D.vocabulary()["profile"]), known
    areas = {}
    for s in known:
        q = np.asarray(SH._profile_points(3.0, 1.8, s, 0.12)[0], float)
        areas[s] = abs(0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
    assert min(np.diff(sorted(areas.values()))) > 0.05, areas
    refused(lambda: plan.band_section("profile.star"), "profile.star")


def test_a_lost_stone_stops_the_build():
    row = {"group": 0, "role": "side", "melee": False, "asked": 3, "laid": 3}
    stones = [{"part": "shank", "group": 0}] * 3
    refused(lambda: plan.check_counts([row], stones, Assembly()), "shank", "0 of its 3")
    melee = {"group": 0, "role": "accent", "melee": True, "asked": 40, "laid": 40}
    refused(lambda: plan.check_counts([melee], [{"part": "shank", "group": 0}] * 40, Assembly()), "0 of its 40")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("test_coverage: all checks passed")
