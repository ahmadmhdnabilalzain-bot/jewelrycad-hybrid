"""Self-check for engine/design_spec.py and engine/understand.py. Run: cd engine && uv run python test_design_spec.py"""
import json

import design_spec as D
import understand as U


def minimal_ring(**kw):
    d = {"piece": {"category": "ring", "type": "ring.solitaire", "subtypes": []},
         "stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
                     "size_rel": 0.37, "prongs": 6}],
         "shank": {"style": "shank.plain", "profile": "profile.flat", "width_class": "medium", "taper": "none"},
         "head": {"style": "head.prong_6", "gallery": "gallery.open", "height_class": "high"},
         "metal": {"colour": "yellow", "finish": ["high_polish"]}}
    d.update(kw)
    return d


def test_vocabulary_loads_from_knowledge_base():
    v = D.vocabulary()
    assert "ring.halo" in v["piece_type"] and "bracelet.tennis" in v["piece_type"]
    assert "shank.bypass" in v["shank"] and "head.cluster" in v["head"] and "profile.flat" in v["profile"]
    assert "motif.acanthus" in v["motif"] and "filigree" in v["technique"] and "style.art_deco" in v["style"]
    assert "bail.v_rabbit_ear" in v["finding"] and "chain.cable" in v["finding"] and "clasp.lobster" in v["finding"]
    assert "stone_count" in D.ATTRIBUTES and "piece_type" in D.ATTRIBUTES


def test_round_trip_and_derived_facts():
    spec = D.finalize(D.from_dict(minimal_ring()))
    assert D.validate(spec) == [], D.validate(spec)
    again = D.from_dict(json.loads(spec.to_json()))
    assert again == spec
    assert spec.stone_count == 1 and spec.setting_types == ["prong"]
    c = spec.compare_dict()
    assert c["piece_type"] == "ring" and c["stone_pattern"] == "single"


def test_net_reading_round_trips_and_validates():
    # #146: an openwork dome's net (envelope region); counts and vocabulary are checked
    net = {"pattern": "grid", "holes_along": 11, "holes_across": 13, "profile": "brightcut", "skew_deg": 0.0}
    spec = D.from_dict(minimal_ring(openwork=True, net=net))
    assert D.validate(spec) == [] and spec.net.holes_across == 13
    assert D.from_dict(json.loads(spec.to_json())) == spec
    assert D.from_dict(minimal_ring()).net is None
    bad = D.from_dict(minimal_ring(net=dict(net, pattern="spiral", holes_along=0)))
    assert len(D.validate(bad)) == 2, D.validate(bad)
    assert "net" in D.json_schema()["properties"]


def test_a_brooch_is_read_as_a_pendant_that_keeps_its_type():
    """Its type is in the vocabulary, so a reader may answer it: a category must take it."""
    brooch = minimal_ring(piece={"category": "pendant", "type": "brooch.pin", "subtypes": []}, shank=None)
    assert not [e for e in D.validate(D.from_dict(brooch)) if "piece." in e], D.validate(D.from_dict(brooch))
    assert {D.piece_category(t) for t in D.vocabulary()["piece_type"]} == set(D.CATEGORIES)


def test_validation_catches_bad_ids():
    bad = minimal_ring(piece={"category": "ring", "type": "pendant.solitaire", "subtypes": []})
    errs = D.validate(D.from_dict(bad))
    assert any("is not a ring" in e for e in errs), errs
    bad = minimal_ring()
    bad["stones"][0]["setting"] = "glue"
    bad["stones"][0]["shape"] = "blob"
    bad["shank"]["style"] = "shank.spaghetti"
    errs = D.validate(D.from_dict(bad))
    assert len(errs) == 3, errs
    no_shank = minimal_ring(shank=None)
    assert "a ring needs a shank" in D.validate(D.from_dict(no_shank))
    assert D.validate(D.from_dict(minimal_ring(motifs=["custom:butterfly", "motif.scroll"]))) == []


def test_concept_variable_split_follows_variation_grammar():
    spec = D.finalize(D.from_dict(minimal_ring()))
    for k in ("piece_type", "layout_topology", "signature_motif", "symmetry"):
        assert k in spec.concept
    for k in ("metal_colour", "stone_colour", "stone_size", "engraving"):
        assert k in spec.variable
    assert "size" not in spec.variable  # size comes from the order, never a variation
    # six-prong solitaire: the setting is the signature (tiffany.setting example)
    assert "setting_style" in spec.concept and "setting_style" not in spec.variable
    # bypass shank is concept-level
    byp = minimal_ring(piece={"category": "ring", "type": "ring.bypass", "subtypes": []},
                       shank={"style": "shank.bypass", "profile": "profile.flat", "width_class": "thin",
                              "taper": "none", "open": True})
    byp["head"]["style"] = "head.cluster"
    s = D.finalize(D.from_dict(byp))
    assert "shank_style" in s.concept
    # no stones → no stone variations; non-rings have no shank variation
    pend = {"piece": {"category": "pendant", "type": "pendant.geometric", "subtypes": []}}
    s = D.finalize(D.from_dict(pend))
    assert not {"stone_count", "stone_colour", "shank_style"} & set(s.variable)
    assert D.grammar_family("ring.eternity.half") is None or D.grammar_family("ring.eternity.half").startswith("ring")
    assert D.grammar_family("ring.halo.double") == "ring.halo"


def test_json_schema_covers_every_field():
    sch = D.json_schema()
    fields = set(sch["properties"])
    for k in ("piece", "view", "stones", "shank", "head", "symmetry", "metal", "findings", "motifs",
              "techniques", "brand_markers"):
        assert k in fields
    stone = sch["properties"]["stones"]["items"]
    assert set(stone["required"]) == set(stone["properties"])
    json.dumps(sch)


def test_recorded_readings_all_valid():
    p = U.RecordedProvider()
    keys = p.keys()
    train = [k for k in keys if p.record(k)["split"] == "training"]
    hold = [k for k in keys if p.record(k)["split"] == "holdout"]
    assert len(train) == 29 and len(hold) == 7, (len(train), len(hold))
    for k in keys:
        spec = p.read(key=k)
        assert D.validate(spec) == [], (k, D.validate(spec))
        assert spec.concept and spec.variable
    try:
        p.read(key="nope")
        raise AssertionError("missing key must raise")
    except KeyError:
        pass


def test_anthropic_provider_builds_request_offline():
    from PIL import Image

    prov = U.AnthropicProvider(client=object())  # never called
    req = prov.build_request(Image.new("RGB", (64, 64), "white"))
    assert req["system"] == U.READING_RUBRIC and req["model"].startswith("claude-")
    assert req["output_config"]["format"]["schema"] == D.json_schema()
    assert req["messages"][0]["content"][0]["type"] == "image"
    for word in ("count_visible", "size_rel", "setting family", "BRAND"):
        assert word in U.READING_RUBRIC


def test_second_reader_readings_all_valid():
    p = U.RecordedProvider(U.READINGS.parent / "readings_r2.json")
    splits = [p.record(k)["split"] for k in p.keys()]
    assert (splits.count("training"), splits.count("bench-complex-v1"), splits.count("holdout")) == (29, 21, 7)
    for k in p.keys():
        assert D.validate(p.read(key=k)) == [], k


def test_blind_v4_round_readings_valid_and_scores_recorded():
    """Round v4 (#98, UNDERSTANDING_CALIBRATION.md §11): every reading parses under rubric v4, the readings were
    committed for exactly the sealed cases, and the recorded summary matches its rows."""
    import json
    assert U.RUBRIC_VERSION >= 4 and "13. SETTING FAMILY" in U.READING_RUBRIC
    here = U.READINGS.parent
    p = U.RecordedProvider(here / "readings_v4.json")
    sealed = json.loads((here / "blind_v4_cases.json").read_text())["cases"]
    assert sorted(p.keys()) == sorted(c["id"] for c in sealed) and len(sealed) == 24
    for k in p.keys():
        assert D.validate(p.read(key=k)) == [], k
    res = json.loads((here / "results_v4.json").read_text())
    rows = res["rows"].values()
    assert res["summary"]["setting"] == {"ok": sum(r["setting_ok"] for r in rows if r["has_stones"]),
                                         "n": sum(r["has_stones"] for r in rows)}
    assert res["summary"]["setting"]["ok"] / res["summary"]["setting"]["n"] >= 0.9


def test_blind_v5_round_meets_the_phase2_exit():
    """Round v5 (#98, UNDERSTANDING_CALIBRATION.md §12): readings committed for exactly the sealed cases, all valid
    under rubric v5, and the recorded summary (rows re-counted here) meets every Phase 2 exit target."""
    import json
    assert U.RUBRIC_VERSION >= 5
    here = U.READINGS.parent
    p = U.RecordedProvider(here / "readings_v5.json")
    sealed = json.loads((here / "blind_v5_cases.json").read_text())["cases"]
    assert sorted(p.keys()) == sorted(c["id"] for c in sealed) and len(sealed) == 24
    v4_seeds = {c["seed"] for c in json.loads((here / "blind_v4_cases.json").read_text())["cases"]}
    assert not v4_seeds & {c["seed"] for c in sealed}
    for k in p.keys():
        assert D.validate(p.read(key=k)) == [], k
    res = json.loads((here / "results_v5.json").read_text())
    rows, s = list(res["rows"].values()), res["summary"]
    assert s["piece"] == {"ok": sum(r["piece_ok"] for r in rows), "n": len(rows)}
    assert s["count_le20"] == {"ok": sum(r["count_ok"] for r in rows if r["count_scored"]),
                               "n": sum(r["count_scored"] for r in rows)}
    assert s["setting"] == {"ok": sum(r["setting_ok"] for r in rows if r["has_stones"]),
                            "n": sum(r["has_stones"] for r in rows)}
    assert s["piece"]["ok"] == s["piece"]["n"] and s["count_le20"]["ok"] == s["count_le20"]["n"]
    assert s["setting"]["ok"] / s["setting"]["n"] >= 0.9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all design_spec/understand checks passed")
