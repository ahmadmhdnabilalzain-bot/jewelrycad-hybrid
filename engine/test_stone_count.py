"""Self-check for engine/stone_count.py (issue #91). Run: cd engine && uv run python test_stone_count.py"""
import itertools
import math

import design_spec as D
import seats as S
import stone_count as SC
import understand as U


def _layout_extent(d, u, v):
    """True count and edge-to-edge extent of the field seats.pave_field lays on a u × v patch."""
    p = S.pave_pitch(d)
    if v < p * (1 + math.sqrt(3) / 2):
        stones = S._rail_layout(d, u)[0]
    else:
        stones = S._hex_layout(d, u, v, d / 2)[0]
    us, vs = [s[0] for s in stones], [s[1] for s in stones]
    return len(stones), max(us) - min(us) + d, max(vs) - min(vs) + d


def test_pitch_rule_is_seats_rule():
    assert SC.PAVE_GAP == S.RULES["pave_gap"]
    for d in (0.8, 1.0, 1.3, 2.0):
        assert abs(SC.pitch(d) - S.pave_pitch(d)) < 1e-12


def test_derived_count_equals_built_count():
    """Measuring the built field edge to edge and deriving gives back exactly the count pave_field builds."""
    checked = 0
    for d, u, v in itertools.product((0.8, 0.9, 1.0, 1.15, 1.3, 1.5), (3.0, 6.5, 10.2, 19.5), (1.2, 2.7, 4.1, 8.3)):
        n, eu, ev = _layout_extent(d, u, v)
        got = SC.row_count(eu, d) if ev < 1.5 * d else SC.field_count(eu, ev, d)
        assert got == n, (d, u, v, n, got)
        checked += 1
    assert checked == 96


def test_count_robust_to_extent_error():
    """A 5 % misread of either extent keeps the count within the Phase 2 tolerance (±10 %) on fields of
    20+ stones."""
    for d, u, v in itertools.product((0.9, 1.15, 1.4), (10.0, 14.0, 19.5), (2.7, 4.1, 8.3)):
        n, eu, ev = _layout_extent(d, u, v)
        if n < 20:
            continue
        for a, b in itertools.product((0.95, 1.05), repeat=2):
            got = SC.row_count(eu * a, d) if ev < 1.5 * d else SC.field_count(eu * a, ev * b, d)
            assert abs(got - n) <= max(1, round(0.10 * n)), (d, u, v, a, b, n, got)


def test_fill_fraction_scales_the_rectangle():
    full = SC.field_count(10.0, 6.0, 1.0)
    assert SC.field_count(10.0, 6.0, 1.0, fill=0.785) == round(full * 0.785)


def test_halo_count():
    # PR #100's halo_head lays melee on r = (c + m)/2 + 0.05 at the pavé pitch.
    assert SC.halo_count(4.0, 0.8) == math.floor(2 * math.pi * 2.45 / 0.85)
    assert SC.halo_count(2.0, 0.95) == 9
    assert SC.halo_count(6.5, 1.5) >= 15


def _ring(groups, notes=""):
    return {"piece": {"category": "ring", "type": "ring.signet", "subtypes": []}, "stones": groups,
            "shank": {"style": "shank.plain", "profile": "profile.flat", "width_class": "wide", "taper": "none"},
            "metal": {"colour": "yellow", "finish": ["high_polish"]}, "notes": notes}


def test_parse_spec_derives_pave_field_count():
    # C0120 (synthetic): a 1.0 mm pavé signet table 11.0 × 8.3 mm on a 17.32 mm ID; the eye read 60, truth 90.
    idmm = 17.3196
    n, eu, ev = _layout_extent(1.0, 12.7 - 1.2, 9.9 - 1.2)
    assert n == 90
    g = {"role": "melee", "shape": "round", "count": 60, "arrangement": "pave_field", "setting": "pave",
         "size_rel": 1.0 / idmm, "field_rel": [eu / idmm, ev / idmm]}
    spec = U.parse_spec(_ring([g], notes="flat table fully paved"))
    assert spec.stones[0].count == 90, spec.stones[0].count
    assert spec.notes.startswith("flat table fully paved Derived counts: melee count 60 → 90 (hex field")
    row = dict(g, arrangement="row", count=30, field_rel=[40.0 / idmm])
    assert U.parse_spec(_ring([row])).stones[0].count == SC.row_count(40.0, 1.0) == 38


def test_short_row_keeps_the_eye_count():
    """Rubric v5 (#98): round v4's V11 bar, 5 stones counted one by one; the reader measured the plate (margin
    included), which derives 6. A short single row keeps the eye count; the measurement is only noted."""
    g = {"role": "accent", "shape": "round", "count": 5, "arrangement": "row", "setting": "pave",
         "size_rel": 0.08, "field_rel": [0.46]}
    assert SC.derive(D.from_dict(_ring([g])).stones[0])[0] == 6
    spec = U.parse_spec(_ring([g]))
    assert spec.stones[0].count == 5 and "Eye counts kept: accent row counted 5, measured 6" in spec.notes
    agree = dict(g, field_rel=[0.38])
    assert SC.derive(D.from_dict(_ring([agree])).stones[0])[0] == 5
    assert "Eye counts kept" not in U.parse_spec(_ring([agree])).notes
    # 21 stones is past ROW_EYE_MAX: derived; a 2-D field is always derived whatever the eye count
    long = dict(g, count=21, field_rel=[2.07])
    assert U.parse_spec(_ring([long])).stones[0].count == SC.derive(D.from_dict(_ring([long])).stones[0])[0] == 25
    field = dict(g, count=5, arrangement="pave_field", field_rel=[0.46, 0.3])
    assert U.parse_spec(_ring([field])).stones[0].count == SC.derive(D.from_dict(_ring([field])).stones[0])[0] != 5


def test_halo_and_unmeasured_groups_keep_the_read_count():
    """Halos and fields without field_rel are left as read: real halos vary in gap and stations (H4 is three
    halos in one group), and the recorded calibration readings must not change."""
    centre = {"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
              "size_rel": 0.3, "prongs": 4}
    halo = {"role": "halo", "shape": "round", "count": 42, "arrangement": "halo", "setting": "pave",
            "size_rel": 0.06}
    spec = U.parse_spec(_ring([centre, halo]))
    assert spec.stones[1].count == 42 and "Derived" not in spec.notes
    p = U.RecordedProvider()
    for k in p.keys():
        rec = p.record(k)
        raw = sum(g["count"] for g in rec.get("spec", rec)["stones"])
        assert p.read(key=k).stone_count == raw, k


def _grid(d, u, v):
    """(rows, per_row) of the field seats.pave_field lays on a u × v patch."""
    p = S.pave_pitch(d)
    stones = S._rail_layout(d, u)[0] if v < p * (1 + math.sqrt(3) / 2) else S._hex_layout(d, u, v, d / 2)[0]
    rows = len({round(float(s[1]), 6) for s in stones})
    return rows, len(stones) // rows


def test_counted_grid_and_implied_melee_size():
    """Rubric v6 (#173): every row of a built field has the same count, so rows × per_row is the count, and the
    row's length gives back the melee size exactly (the read size was 25-45 % small on the large-field misses)."""
    for d, u, v in itertools.product((0.8, 1.0, 1.15, 1.3, 1.5), (6.5, 10.2, 19.5, 27.0), (1.2, 2.7, 4.1, 8.3)):
        n, eu, ev = _layout_extent(d, u, v)
        rows, per_row = _grid(d, u, v)
        assert SC.grid_count(rows, per_row) == n, (d, u, v)
        assert abs(SC.implied_stone_mm(eu, per_row, rows) - d) < 1e-9, (d, u, v)
        if rows > 1:  # counted rows override the rows a misread width would give
            assert SC.field_count(eu, ev * 1.4, d, rows=rows) == n
    assert SC.grid_count(4, 10, fill=0.785) == 31


def test_counted_grid_wins_over_misread_field():
    """Round v4's V24: a bead-set shoulder of ONE row of 15 × 1.4 mm stones (21.7 mm) was read as a 26 × 2.1 mm
    field of 0.87 mm melee, which derives 84 per shoulder. With the counted grid the engine lays 15 and notes why
    the measurement disagrees."""
    g = {"role": "melee", "shape": "round", "count": 30, "arrangement": "pave_field", "setting": "pave",
         "size_rel": 0.05, "field_rel": [1.5, 0.12]}
    assert U.parse_spec(_ring([dict(g)])).stones[0].count == 84
    spec = U.parse_spec(_ring([dict(g, rows=1, per_row=15)]))
    assert spec.stones[0].count == 15
    assert "melee count 30 → 15 (counted grid 1 × 15)" in spec.notes
    assert "grid counted 15, measured 28 (row 26.0 mm of 0.87 mm melee" in spec.notes  # rows=1: a row
    assert "melee size read 0.87 mm, the counted row implies 1.68 mm" in spec.notes
    # fill scales a counted grid too; a grid on a non-pave group is ignored
    assert U.parse_spec(_ring([dict(g, rows=4, per_row=10, field_rel=[1.5, 0.3, 0.785])])).stones[0].count == 31
    prong = dict(g, setting="prong", arrangement="row", count=7, field_rel=None, rows=1, per_row=9)
    assert U.parse_spec(_ring([prong])).stones[0].count == 7


def test_blind_v6_round_large_fields():
    """Round v6 (#173, UNDERSTANDING_CALIBRATION.md §13): 16 fresh pavé pieces read under rubric v6 before the sealed
    list was opened. Done-criterion: fields above 20 within ±20 % in >= 80 % of cases, no exit regression."""
    import json
    here = U.READINGS.parent
    p = U.RecordedProvider(here / "readings_v6.json")
    sealed = json.loads((here / "blind_v6_cases.json").read_text())["cases"]
    assert sorted(p.keys()) == sorted(c["id"] for c in sealed) and len(sealed) == 16
    for r in (4, 5):
        old = {c["seed"] for c in json.loads((here / f"blind_v{r}_cases.json").read_text())["cases"]}
        assert not old & {c["seed"] for c in sealed}
    res = json.loads((here / "results_v6.json").read_text())
    rows, s = res["rows"], res["summary"]
    for k, r in rows.items():  # the scored count is what the engine parses from the recorded reading today
        assert p.read(key=k).stone_count == r["stones"][0], k
        assert D.validate(p.read(key=k)) == [], k
    big = [r for r in rows.values() if not r["count_scored"]]
    assert s["count_gt20"] == {"ok": sum(r["count_ok"] for r in big), "n": len(big)}
    assert s["count_gt20"]["ok"] >= 0.8 * s["count_gt20"]["n"] and s["count_gt20"]["n"] >= 10
    assert s["piece"]["ok"] == s["piece"]["n"] and s["count_le20"]["ok"] == s["count_le20"]["n"]
    assert s["setting"]["ok"] / s["setting"]["n"] >= 0.9


def test_validation_and_schema():
    g = {"role": "melee", "shape": "round", "count": 10, "arrangement": "pave_field", "setting": "pave",
         "size_rel": 0.06, "field_rel": [0.5, 0.3, 1.5]}
    errs = D.validate(D.from_dict(_ring([g])))
    assert any("field_rel" in e for e in errs), errs
    stone = D.json_schema()["properties"]["stones"]["items"]
    assert "field_rel" in stone["properties"] and "field_rel" in stone["required"]
    assert "field_rel" in U.READING_RUBRIC and U.RUBRIC_VERSION >= 6 and "per_row" in U.READING_RUBRIC
    assert {"rows", "per_row"} <= set(stone["required"])
    bad = dict(g, field_rel=[0.5, 0.3], rows=0)
    assert any("rows must be >= 1" in e for e in D.validate(D.from_dict(_ring([bad]))))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
