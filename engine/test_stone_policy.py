"""Self-check for engine/stone_policy.py (offline, no network, < 1 s without the seats geometry run).

Checks: the founder's verdicts per stone type, how the choice changes the construction and the
deliverables, karat scaling, that every cited rule id exists in the knowledge CSVs, and that the
seats_kwargs are accepted by engine/seats.py (one real prong head is built and booleaned)."""

import csv
import inspect
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stone_policy as P

ROOT = Path(__file__).resolve().parent.parent
EXPERT = ROOT / "knowledge" / "expert"


def all_rule_ids() -> set[str]:
    ids = set()
    for f in EXPERT.rglob("*.csv"):
        with open(f, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("id"):
                    ids.add(row["id"].strip())
    return ids


def check_knowledge_table():
    path = P.KNOWLEDGE / "rules.csv"
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    assert len(rows) >= 60, f"only {len(rows)} rows in {path}"
    seen = set()
    for r in rows:
        assert r["id"] not in seen, f"duplicate id {r['id']}"
        seen.add(r["id"])
        assert r["source_url"].startswith("http"), f"{r['id']}: no source url"
        assert r["confidence"] in ("H", "M", "L"), f"{r['id']}: confidence {r['confidence']!r}"
        assert r["verdict"] in ("AGREES", "CONFLICTS", "NEW"), f"{r['id']}: verdict {r['verdict']!r}"
        for k in ("value_min", "value_max"):
            if r[k]:
                float(r[k])
        if r["value_min"] and r["value_max"]:
            assert float(r["value_min"]) <= float(r["value_max"]), f"{r['id']}: min > max"
    missing = P.cited_ids() - all_rule_ids()
    assert not missing, f"cited ids not found in any knowledge CSV: {sorted(missing)}"
    return len(rows)


def check_founder_verdicts():
    # Founder's starting points, verified in knowledge/expert/stone_types/README.md.
    expect = {"cz": True, "moissanite": True, "diamond_lab": True, "diamond_natural": True,
              "lab_corundum": True, "emerald": False, "opal": False, "amethyst": False, "topaz": False,
              "peridot": False, "tanzanite": False}
    for st, cip in expect.items():
        r = P.construction_rules(st, "round", 1.5, 18, "pave")
        assert r["cast_in_place"] is cip, f"{st} 1.5 mm pavé: cast_in_place {r['cast_in_place']} != {cip}"
    # Large diamond centre stones are set after casting; CZ and moissanite can still be cast in place.
    assert not P.construction_rules("diamond_natural", "round", 6.5, 18, "prong")["cast_in_place"]
    assert P.construction_rules("cz", "round", 6.5, 18, "prong")["cast_in_place"]
    # Forcing setter-set always wins; asking for CIP on emerald is refused with a reason.
    assert not P.construction_rules("cz", "round", 1.5, 18, cast_in_place=False)["cast_in_place"]
    r = P.construction_rules("emerald", "round", 1.5, 18, cast_in_place=True)
    assert not r["cast_in_place"] and any("refused" in n for n in r["notes"])


def check_heat_sensitive_colours():
    """JUDGE-04: tsavorite and demantoid (green garnet) are never cast in place (CIP-075); red garnet may be."""
    green = P.construction_rules("garnet", "round", 1.5, 18, "pave", stone_colour="green")
    assert not green["cast_in_place"] and any("not heat safe" in n for n in green["notes"]), green["notes"]
    assert P.construction_rules("garnet", "round", 1.5, 18, "pave", stone_colour="red")["cast_in_place"]
    forced = P.construction_rules("garnet", "round", 1.5, 18, "pave", cast_in_place=True, stone_colour="green")
    assert not forced["cast_in_place"] and any("refused" in n for n in forced["notes"])
    for colour, cip in (("green", "none"), ("red", "all")):
        opts = P.options_for({"category": "ring", "stones": [{"role": "melee", "size_mm": 1.5, "setting": "pave",
                                                               "colour": colour}]})
        assert next(o for o in opts if o["stone_type"] == "garnet")["cast_in_place"] == cip, colour


def check_flask_temperatures():
    """KNOWDATA-11: the flask follows the alloy's colour and the heaviest section, as the knowledge rows say."""
    want = {(18, "yellow", 0.4): (593, 704), (18, "yellow", 1.0): (600, 650), (18, "yellow", 2.0): (427, 538),
            (18, "white", 0.4): (660, 720), (18, "white", 1.0): (580, 650), (18, "white", 2.0): (460, 600),
            (14, "white", 2.0): (510, 538), (18, "rose", 2.0): (480, 510), (14, "rose", 1.0): (480, 510)}
    for (karat, colour, section), flask in want.items():
        r = P.construction_rules("emerald", "round", 3.0, karat, gold_colour=colour, section_mm=section)["casting"]
        assert r["flask_c"] == flask, (karat, colour, section, r["flask_c"])
        assert set(r["src"]) <= all_rule_ids()


def check_casting_sheet():
    """DOCS-01: one stone in the resin puts the whole flask on the stone-in-place schedule, in words for the caster."""
    row = {"shape": "round", "size_mm": [1.5, 1.5], "setting": "pave", "cast_in_place": True, "colour": "colourless"}
    centre = {**row, "size_mm": [6.5, 6.5], "setting": "prong", "cast_in_place": False}
    s = P.casting_sheet("diamond_lab", [centre, row], 18)
    text = " ".join(s["lines"])
    assert s["process"] == "stone-in-place" and s["burnout_max_c"] == 630 and s["flask_max_c"] == 530
    assert "630" in text and "stone-in-place" in text and "never quench hot" in text and "530" in text
    plain = P.casting_sheet("diamond_lab", [centre], 18, section_mm=2.0)
    assert plain["process"] == "standard" and plain["flask_c"] == (427, 538) and "630" not in " ".join(plain["lines"])
    try:
        P.casting_sheet("emerald", [row], 18)
    except ValueError as e:
        assert "emerald" in str(e)
    else:
        raise AssertionError("a row cast in place against the policy must stop the sheet")


def check_construction_changes():
    cz = P.construction_rules("cz", "round", 1.5, 18, "prong")
    em = P.construction_rules("emerald", "round", 6.0, 18, "prong")
    di = P.construction_rules("diamond_natural", "round", 6.0, 18, "prong")
    # CIP vs setter-set seats differ: fit, girdle gap, blind seats, cutter.
    s_cip, s_set = cz["seat_params"], P.construction_rules("cz", "round", 1.5, 18, "prong",
                                                           cast_in_place=False)["seat_params"]
    assert s_cip["mode"] == "cast_in_place" and s_set["mode"] == "setter_set"
    assert s_cip["fit_mm"] > s_set["fit_mm"] and s_cip["girdle_gap_mm"] > s_set["girdle_gap_mm"]
    assert not s_cip["blind_allowed"] and s_set["blind_allowed"]
    assert s_cip["hole_ratio"] is not None and "prong_overhang_mm" in s_cip
    # Fragile stones: thicker prongs, ≥ 6 on large stones, no tension.
    assert em["holder_params"]["prong_d"] > di["holder_params"]["prong_d"]
    assert em["holder_params"]["prong_count"] >= 6 and "tension" in em["holder_params"]["forbidden"]
    t = P.construction_rules("emerald", "round", 6.0, 18, "tension")
    assert t["setting"] == "bezel", t["setting"]
    assert P.construction_rules("opal", "cabochon", 8.0, 18, "prong")["setting"] == "bezel"
    assert P.construction_rules("cz", "round", 6.0, 18, "tension")["setting"] == "prong"
    assert P.construction_rules("moissanite", "round", 6.0, 18, "tension")["setting"] == "tension"
    assert P.construction_rules("moissanite", "round", 6.0, 22, "tension")["setting"] != "tension"
    # Coloured stones are cut deeper → narrower cone and deeper pavilion than diamond.
    sa = P.construction_rules("sapphire", "round", 6.0, 18, "prong")["seat_params"]
    assert sa["cone_half_angle_deg"] < di["seat_params"]["cone_half_angle_deg"]
    assert sa["total_depth_mm"] > di["seat_params"]["total_depth_mm"]
    # Diamond keeps the designer cone (seats.py 50°) within 1°.
    assert abs(di["seat_params"]["cone_half_angle_deg"] - 50.0) <= 1.0
    # Deliverables and casting schedule follow the decision.
    assert "CAST IN PLACE" in cz["deliverables"]["spec_sheet"][0]
    assert "SET AFTER CASTING" in di["deliverables"]["spec_sheet"][0]
    assert cz["casting"]["process"] == "stone-in-place" and cz["casting"]["burnout_max_c"] <= 630
    assert "no boric acid" in cz["casting"]["investment"].lower()
    d_cip = P.construction_rules("diamond_lab", "round", 1.2, 18, "pave")["casting"]
    assert d_cip["flask_max_c"] <= 530 and "boric acid by weight" in d_cip["investment"]
    # The spec-sheet carat estimate uses the stone's own density.
    assert cz["export_stone"]["extra"]["density"] > 5.0


def check_karat():
    assert P.karat_scale(18) == 1.0 and P.karat_scale(14) == 1.0
    assert 1.1 < P.karat_scale(21) < P.karat_scale(22) < 1.3
    for kt in P.KARATS:
        r = P.construction_rules("diamond_lab", "round", 2.5, kt, "prong")
        assert r["holder_params"]["prong_d"] >= r["holder_params"]["prong_d_designer"] - 1e-9
        lo, hi = r["casting"]["pour_c"]
        assert 900 <= lo < hi <= 1150
    # Never below the designer prong floor (CONVENTIONS §3, B C14: 0.53).
    for st in P.STONE_TYPES:
        for d in (0.9, 1.5, 3.0, 6.5):
            assert P.construction_rules(st, "round", d, 18)["holder_params"]["prong_d"] >= 0.53


def check_options():
    spec = {"category": "ring", "stones": [
        {"role": "centre", "cut": "round", "size_mm": 6.5, "setting": "prong", "colour": "colourless"},
        {"role": "melee", "cut": "round", "size_mm": 1.2, "count": 24, "setting": "pave"}]}
    opts = P.options_for(spec)
    keys = [o["stone_type"] for o in opts]
    for k in ("cz", "diamond_natural", "diamond_lab", "moissanite"):
        assert k in keys, f"{k} missing from colourless options {keys}"
    assert "emerald" not in keys and "ruby" not in keys
    assert sum(o["recommended"] for o in opts) == 1
    assert set(keys[:4]) == {"cz", "moissanite", "diamond_lab", "diamond_natural"}, keys
    for o in opts:
        assert o["pros"] and o["cons"] and o["labels"] and o["price_tier"] in P.PRICE_ORDER
    green = P.options_for({"category": "ring", "stones": [{"role": "centre", "size_mm": 7.0,
                                                           "setting": "prong", "colour": "green"}]})
    em = next(o for o in green if o["stone_type"] == "emerald")
    assert em["cast_in_place"] == "none" and em["changes"], em
    assert any("occasional wear" in c for c in em["cons"])
    # The stone the photo shows comes first when the reader identified it.
    spec["stones"][0]["stone_type"] = "moissanite"
    assert P.options_for(spec)[0]["stone_type"] == "moissanite"
    assert P.options_for({"stones": []}) == []


def check_seats_api():
    """Every key in seats_kwargs must be a real parameter of the matching seats.py function, and a
    head built with them must boolean into one watertight body."""
    import numpy as np
    import seats as S
    for st in ("cz", "emerald", "diamond_natural"):
        r = P.construction_rules(st, "round", 3.0, 22, "prong")
        for fn, kw in r["seats_kwargs"].items():
            params = inspect.signature(getattr(S, fn)).parameters
            bad = set(kw) - set(params)
            assert not bad, f"{st}: seats.{fn} has no parameter(s) {bad}"
    import manifold3d as m3d
    r = P.construction_rules("cz", "round", 3.0, 18, "prong")
    plate = m3d.Manifold.cube([8, 8, 1.5]).translate([-4, -4, -1.5])
    head = S.prong_head(3.0, S.frame_at([0, 0, 0], [0, 0, 1]), **r["seats_kwargs"]["prong_head"])
    out = S.apply_settings(plate, [head])
    tm = S.manifold_to_trimesh(out)
    assert tm.is_watertight and len(tm.split(only_watertight=False)) == 1
    assert head.meta["n_prongs"] == r["holder_params"]["prong_count"]


def check_seats_modes():
    """Issue #37: every setting mode is built from seats_kwargs alone, with no remaining seats_gaps
    for faceted stones, and comes out watertight; cast-in-place stones are clear of metal."""
    import manifold3d as m3d
    import seats as S

    def frame(x, y):
        return S.frame_at([x, y, 0.0], [0, 0, 1], [1, 0, 0])

    built = []
    for st, size, karat, setting, fn in (
            ("cz", 3.0, 18, "prong", "prong_head"),             # cast in place
            ("diamond_natural", 3.0, 22, "prong", "prong_head"),  # cast in place, soft-gold prongs
            ("emerald", 3.0, 22, "prong", "prong_head"),         # setter-set, fragile, low-RI cone
            ("sapphire", 2.0, 18, "cluster", "cluster_head"),
            ("cz", 1.0, 18, "pave", "pave_field"),               # cast-in-place hex pitch D + 0.10
            ("moissanite", 1.5, 21, "channel", "seat_only"),
            ("emerald", 7.0, 22, "bezel", "collet_setting")):  # thickened collet walls
        r = P.construction_rules(st, "round", size, karat, setting)
        assert r["seats_gaps"] == [], f"{st} {setting}: {r['seats_gaps']}"
        kw = r["seats_kwargs"][fn]
        x = 10.0 * len(built)
        if fn == "prong_head":
            s = S.prong_head(size, frame(x, 0), **kw)
            assert abs(s.meta["prong_d"] - r["holder_params"]["prong_d"]) < 1e-9
        elif fn == "cluster_head":
            s = S.cluster_head([(size, S.offset_frame(frame(x, 0), dz=1.0)),
                                (size, S.offset_frame(frame(x + size + 0.3, 0), dz=1.0)),
                                (size, S.offset_frame(frame(x + (size + 0.3) / 2, 0.87 * (size + 0.3)), dz=1.0))],
                               **kw)
        elif fn == "pave_field":
            patch = S.SurfacePatch("plane", frame(x, 0), 3.5, 3.5)
            s = S.pave_field(patch, size, layout="hex", **kw)
            p = s.meta["seat_frames"]
            assert abs(np.linalg.norm(p[1][:3, 3] - p[0][:3, 3]) - (size + 0.10)) < 1e-6
        elif fn == "seat_only":
            s = S.seat_only(size, S.offset_frame(frame(x, 0), dz=-0.3), 1.2, **kw)
        else:
            s = S.collet_setting(size, frame(x, 0), host_depth=2.0, **kw)
            assert s.meta["base_wall"] > 0.5 and s.meta["lip_wall"] > 0.25
        assert s.meta.get("cast_in_place", False) == r["cast_in_place"], (st, setting)
        built.append(s)
    assert sum(bool(s.meta.get("cast_in_place")) for s in built) >= 3
    plate = m3d.Manifold.cube([10.0 * len(built) + 4, 14, 1.5]).translate([-7, -7, -1.5])
    out = S.apply_settings(plate, built)
    tm = S.manifold_to_trimesh(out)
    assert out.status() == m3d.Error.NoError and tm.is_watertight
    for s in built:
        gems = S.stone_solids([s])
        assert all(g.metadata["stone_type"] == s.stones[0].stone_type for g in gems)
        if s.meta.get("cast_in_place"):
            clash = sum((out ^ S.trimesh_to_manifold(g)).volume() for g in gems)
            assert clash < 1e-4, f"{s.kind}: cast-in-place stone overlaps metal by {clash} mm³"


def main():
    n = check_knowledge_table()
    check_founder_verdicts()
    check_heat_sensitive_colours()
    check_flask_temperatures()
    check_casting_sheet()
    check_construction_changes()
    check_karat()
    check_options()
    check_seats_api()
    check_seats_modes()
    print(f"stone_policy self-check OK: {len(P.STONE_TYPES)} stone types, {n} cited knowledge rows, "
          f"karats {P.KARATS}")


if __name__ == "__main__":
    main()
