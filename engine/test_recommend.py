"""Self-check for engine/recommend.py. Run: cd engine && uv run python test_recommend.py"""
import json
import math

import design_spec as D
import recommend as R
import understand as U


def spec(d):
    return D.finalize(D.from_dict(d))


SOLITAIRE = {"piece": {"category": "ring", "type": "ring.solitaire", "subtypes": []},
             "stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single",
                         "setting": "prong", "size_rel": 0.37}],
             "shank": {"style": "shank.plain", "profile": "profile.flat", "width_class": "medium", "taper": "none"},
             "head": {"style": "head.prong_4", "gallery": "gallery.open", "height_class": "high"}}
FASHION = {"piece": {"category": "ring", "type": "ring.fashion.motif", "subtypes": []},
           "stones": [{"role": "accent", "shape": "round", "count": 11, "arrangement": "row", "setting": "pave",
                       "size_rel": 0.055}],
           "shank": {"style": "shank.plain", "profile": "profile.flat", "width_class": "thin", "taper": "none"},
           "head": {"style": "head.none_openwork"}}


def test_every_value_names_rule_and_source():
    p = U.RecordedProvider()
    for k in p.keys():
        rec = R.recommend(p.read(key=k), us_size=7)
        vals = list(rec.every_value())
        assert vals, k
        for path, v in vals:
            assert v.rule and v.source, (k, path)
        json.dumps(rec.to_dict(), default=str)


def test_ring_size_conversion():
    assert abs(float(R.ring_id(us_size=7)) - 17.32) < 0.01  # CONVENTIONS §2: US 7 = 17.32
    assert abs(float(R.ring_id(us_size=10)) - 19.758) < 0.01
    assert abs(float(R.ring_id(eu_size=54)) - 54 / math.pi) < 1e-3
    assert float(R.ring_id(id_mm=18.0)) == 18.0
    assert "US 7" in R.ring_id().rule  # no size → designer model size


def test_stone_snapping():
    assert R.snap_stone("round", 1.12)["width"] in (1.1, 1.15)  # calibrated melee step
    s = R.snap_stone("round", 6.4)
    assert s["carat"] == 1.0 and abs(s["width"] - 6.45) < 0.02  # 1 ct round = 6.45 (seats CENTRE_SOURCE)
    s = R.snap_stone("round", 6.4, colourless=False)
    assert s["width"] in (6.0, 6.5) and "COL-" in s["source"]  # coloured: calibrated mm sizes
    s = R.snap_stone("pear", 11.5)
    assert (s["length"], s["width"]) in ((16, 12), (14, 12)) and "COL-" in s["source"]
    s = R.snap_stone("princess", 5.1)
    assert s["width"] == s["length"] == 5
    s = R.snap_stone("emerald", 4.1)
    assert (s["length"], s["width"]) == (6, 4)


def test_solitaire_rules():
    rec = R.recommend(spec(SOLITAIRE), us_size=7)
    st = rec.stones[0]
    assert st["size"]["carat"] == 1.0  # 0.37 x 17.32 = 6.41 → 1 ct
    assert abs(st["setting"]["prong_d"].value - 1.08) < 1e-9  # ≥ 5 mm → 0.17 x stone clamped to 0.85-1.08
    assert st["setting"]["n_prongs"].value == 6  # unseen prong count: 6 at ≥ 0.5 ct
    assert rec.shank["family"].value == "classic"
    w = float(rec.shank["width_bottom"])
    assert abs(w - 0.171 * 17.32) < 0.01  # solitaire flat band W/ID
    assert 1.7 <= float(rec.shank["thickness_bottom"]) <= 2.1
    assert abs(float(rec.head["width"]) - (st["size"]["width"] + 1.0)) < 1e-9
    kw = rec.shank_kwargs()
    assert set(kw) == {"id_mm", "profile_family", "width_bottom", "thickness_bottom", "width_top",
                       "thickness_top", "edge_round"}
    assert 0.33 <= rec.construction["coverage"].value <= 0.40


def test_fashion_and_pave_rules():
    rec = R.recommend(spec(FASHION), us_size=7)
    assert rec.shank["family"].value == "thin"
    assert float(rec.shank["width_bottom"]) == 1.43 and float(rec.shank["thickness_bottom"]) == 1.0
    st = rec.stones[0]
    d = st["size"]["width"]
    assert 0.9 <= d <= 1.0
    s = st["setting"]
    assert abs(s["pitch"].value - (d + 0.05)) < 1e-9 and s["plate"].value == 0.40
    assert 0.43 <= s["bead_d"].value <= 0.65 and s["layout"].value == "rail"
    assert 0.30 <= s["hole_ratio"].value <= 0.50
    plan = rec.settings()
    assert plan[0]["builder"] == "pave_field" and plan[0]["count"] == 11


def test_floors_never_broken():
    p = U.RecordedProvider()
    for k in p.keys():
        rec = R.recommend(p.read(key=k), us_size=4)
        if rec.shank:
            assert float(rec.shank["thickness_bottom"]) >= 1.0 and float(rec.shank["thickness_top"]) >= 1.0, k
        for g in rec.stones:
            s = g["setting"]
            if "prong_d" in s:
                assert s["prong_d"].value >= 0.53, k  # designer minimum prong (B C14)
            if "bead_d" in s:
                assert s["bead_d"].value >= 0.35, k


def test_signet_bracelet_pendant():
    signet = {"piece": {"category": "ring", "type": "ring.signet.mens", "subtypes": []},
              "shank": {"style": "shank.reverse_tapered", "profile": "profile.d_shape", "width_class": "wide",
                        "taper": "reverse_tapered"}, "head": {"style": "head.signet_table"}}
    rec = R.recommend(spec(signet), us_size=10)
    assert rec.shank["family"].value == "wide" and rec.shank["hollow_back_depth"].value == 1.6
    assert abs(float(rec.shank["width_bottom"]) - 0.257 * float(rec.size["id_mm"])) < 0.01
    tennis = {"piece": {"category": "bracelet", "type": "bracelet.tennis", "subtypes": []},
              "stones": [{"role": "station", "shape": "princess", "count": 30, "arrangement": "line",
                          "setting": "prong", "size_ref": "link_width", "size_mm_est": 5.0}]}
    rec = R.recommend(spec(tennis), wrist_mm=160)
    c = rec.construction
    assert c["length"].value == 179 and c["link_count"].value == int(179 // c["link_pitch"].value)
    assert c["hinge_clearance"].value == 0.3 and not rec.shank
    pend = {"piece": {"category": "pendant", "type": "pendant.solitaire", "subtypes": []},
            "stones": [{"role": "centre", "shape": "princess", "count": 1, "arrangement": "single",
                        "setting": "prong", "size_ref": "piece_width", "size_mm_est": 5.0}],
            "findings": [{"type": "bail.v_rabbit_ear"}, {"type": "chain.cable"}]}
    rec = R.recommend(spec(pend))
    assert rec.construction["bail_id"].source.endswith("FCW-030")
    assert "chain.cable" in rec.construction["bought_findings"].value
    assert rec.metal["karat"].value == 18 and "#40" in rec.metal["karat"].source


def test_halo_rule():
    halo = dict(SOLITAIRE, piece={"category": "ring", "type": "ring.halo", "subtypes": []})
    halo["stones"] = SOLITAIRE["stones"] + [{"role": "halo", "shape": "round", "count": 16, "arrangement": "halo",
                                             "setting": "pave", "size_rel": 0.07}]
    rec = R.recommend(spec(halo), us_size=7)
    c, h = rec.stones[0]["size"]["width"], rec.stones[1]["size"]["width"]
    assert abs(rec.construction["halo_od"].value - (c + 2 * h + 0.2)) < 1e-6


def test_karat_and_metal():
    rec18 = R.recommend(spec(SOLITAIRE), us_size=7)
    assert rec18.metal["density"].value == 15.5 and "gold_production" in rec18.metal["density"].source
    rec22 = R.recommend(spec(SOLITAIRE), us_size=7, karat=22)
    assert rec22.metal["density"].value > 17
    # soft 22k: structural parts never get thinner, and at least one grows
    p18, p22 = rec18.stones[0]["setting"]["prong_d"].value, rec22.stones[0]["setting"]["prong_d"].value
    t18, t22 = float(rec18.shank["thickness_bottom"]), float(rec22.shank["thickness_bottom"])
    assert p22 >= p18 and t22 >= t18 and (p22 > p18 or t22 > t18)
    assert "karat.py" in rec22.stones[0]["setting"]["prong_d"].source or p22 == p18
    try:
        R.recommend(spec(SOLITAIRE), karat=9)
        raise AssertionError("9k must be refused (always gold 18/21/22/14)")
    except ValueError:
        pass


def test_soft_karat_keeps_each_shank_family():
    """JUDGE-03: 21k/22k scales every family's own 18k thickness by the karat multiplier; only the classic family has
    the classic 1.7 mm floor (a 1.20 pave band became 2.35 in 22k)."""
    melee = {"role": "melee", "shape": "round", "count": 22, "arrangement": "row", "setting": "pave", "size_rel": 0.07}
    pave = dict(SOLITAIRE, stones=SOLITAIRE["stones"] + [melee], shank={"style": "shank.pave", "taper": "none"})
    openwork = dict(SOLITAIRE, shank={"style": "shank.wire_bundle", "taper": "none"})
    seen = {}
    for design in (SOLITAIRE, pave, openwork):
        by_karat = {k: R.recommend(spec(design), us_size=7, karat=k).shank for k in (18, 21, 22)}
        fam = by_karat[18]["family"].value
        t18 = float(by_karat[18]["thickness_bottom"])
        seen[fam] = [float(by_karat[k]["thickness_bottom"]) for k in (18, 21, 22)]
        for k, mult in ((21, 1.24), (22, 1.36)):
            t = float(by_karat[k]["thickness_bottom"])
            floor = 1.0 if fam != "classic" else {21: 2.15, 22: 2.35}[k]
            assert t >= t18 * mult - 1e-9, (fam, k, t)
            assert t <= max(floor, t18 * mult + 0.051), (fam, k, t18, t)
    assert {"classic", "pave", "openwork"} <= set(seen), seen


def test_small_fancy_stones_are_not_enlarged():
    """DOCS-02: a width the calibrated table does not reach is kept, never pulled to the smallest listed size."""
    shapes = ("princess", "cushion", "emerald", "marquise", "heart", "oval", "pear", "asscher", "radiant", "trillion",
              "baguette", "tapered_baguette")
    for shape in shapes:
        smallest = min(w for _, w, _ in R.calibrated_table()[shape])
        for w in (1.0, 1.5, 2.0):
            s = R.snap_stone(shape, w)
            if w < 0.9 * smallest:
                assert s["width"] == w and not s["calibrated"], (shape, w, s)
            assert s["width"] <= w / 0.9 + 1e-9 and s["length"] >= s["width"] - 1e-9, (shape, w, s)
        big = 1.2 * max(w for _, w, _ in R.calibrated_table()[shape])
        assert abs(R.snap_stone(shape, big)["width"] - big) <= 0.051, shape
    assert R.snap_stone("round", 14.0)["width"] == 14.0  # above the 5 ct standard weight
    small = dict(SOLITAIRE, stones=[{**SOLITAIRE["stones"][0], "shape": "princess", "size_rel": 0.08}])
    rec = R.recommend(spec(small), us_size=7)
    assert any("not a calibrated size" in w for w in rec.warnings), rec.warnings


def test_shape_names_find_their_own_table():
    """NOTESB-01/05: square, octagon, radiant and tapered baguette rows are found by the DesignSpec's names, in the
    recommendation and in the inlays' lookup."""
    import inlays

    assert [R.snap_stone(s, 5.0)["length"] for s in ("princess", "asscher")] == [5.0, 5.0]
    assert [R.snap_stone(s, 5.0)["length"] for s in ("emerald", "radiant")] == [7.0, 7.0]
    assert R.snap_stone("tapered_baguette", 2.2)["width"] == 2.25
    assert inlays.snap_size("princess", 4, 4) == (4.0, 4.0)
    assert inlays.snap_size("emerald", 7, 5) == (7.0, 5.0)
    assert inlays.snap_size("tapered_baguette", 7, 2.2) == (7.0, 2.25)
    assert inlays.snap_size("marquise", 2.0, 1.2) == (2.0, 1.2)  # a figurative eye: custom cut
    try:
        R.snap_stone("hexagon", 4.0)
    except ValueError:
        return
    raise AssertionError("a shape without a table must be refused, not sized as a round")


def test_shank_kwargs_build_a_real_shank():
    import shank

    rec = R.recommend(spec(SOLITAIRE), us_size=6)
    mesh = shank.make_shank(**rec.shank_kwargs())
    assert mesh.is_watertight
    assert abs(shank.measure_id(mesh) - float(rec.size["id_mm"])) <= 0.05  # PLAN Phase 1: ID ±0.05


def test_measured_seat_beats_photo_ratio():
    sp = spec(SOLITAIRE)  # photo: 0.37 x 17.32 = 6.41 mm
    photo = R.recommend(sp, us_size=7).stones[0]["size"]
    seat = R.recommend(sp, us_size=7, seat_mm={0: 5.2}).stones[0]["size"]
    assert seat["raw_mm"] == 5.2 and "seat measured" in seat["how"] and "photo" in seat["how"]
    assert seat["width"] < photo["width"]
    wild = R.recommend(sp, us_size=7, seat_mm={0: 14.0})  # > 2x the photo size: a wrong seat, photo kept
    assert wild.stones[0]["size"]["raw_mm"] == photo["raw_mm"]
    assert any("measured seat" in w for w in wild.warnings)
    no_photo = dict(SOLITAIRE, stones=[{**SOLITAIRE["stones"][0], "size_rel": None}])
    assert R.recommend(spec(no_photo), us_size=7, seat_mm={0: 5.2}).stones[0]["size"]["raw_mm"] == 5.2


def test_stone_type_changes_holders():
    sol = spec(SOLITAIRE)
    opal = R.recommend(sol, karat=18, stone_type="opal")
    st = opal.stones[0]["setting"]
    assert st["setting_changed_to"].value == "bezel" and st["cast_in_place"].value is False  # fragile cabochon
    cz = R.recommend(sol, karat=18, stone_type="cz")
    assert cz.stones[0]["setting"]["cast_in_place"].value is True  # heat-safe: cast in place
    assert R.recommend(sol, karat=18).stones[0]["setting"].get("stone_type") is None  # only when chosen
    for rec in (opal, cz, R.recommend(sol, karat=22, stone_type="moissanite")):
        for path, v in rec.every_value():
            assert v.rule and v.source, path


def test_pave_shank_under_a_solitaire():
    """A solitaire or halo on a pave shank gets the designers' pave band (B C12: 0.95-1.2 thick), not the plain
    solitaire 1.7-2.1; a thin reading narrows it to the 2.0 that still carries the melee row (#81)."""
    melee = {"role": "melee", "shape": "round", "count": 22, "arrangement": "row", "setting": "pave",
             "size_rel": 0.07}
    for width_class, w_expect in (("thin", 2.0), ("medium", 0.171 * 17.32)):
        s = dict(SOLITAIRE, stones=SOLITAIRE["stones"] + [melee],
                 shank={"style": "shank.pave", "profile": "profile.d_shape", "width_class": width_class,
                        "taper": "none"})
        rec = R.recommend(spec(s), us_size=7)
        assert rec.shank["family"].value == "pave", width_class
        assert abs(float(rec.shank["width_bottom"]) - w_expect) < 0.01, width_class
        assert float(rec.shank["thickness_bottom"]) == 1.20
        assert 1.0 <= float(rec.shank["thickness_top"]) <= 1.6
        assert float(rec.shank["width_top"]) >= float(rec.shank["width_bottom"])
    # a plain solitaire shank stays classic
    assert R.recommend(spec(SOLITAIRE), us_size=7).shank["family"].value == "classic"



if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all recommend checks passed")

