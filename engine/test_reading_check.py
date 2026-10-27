"""Reading confidence (#337): a low-confidence reading is read again with more views before any Tripo spend, and
either accepted or escalated; Tripo never runs on an unaccepted reading.

Run: uv run python engine/test_reading_check.py (offline: recorded readings, a synthetic photo, a Tripo stub that
fails the test if it is ever called)."""
import copy
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import design_spec as D  # noqa: E402
import job  # noqa: E402
import understand as U  # noqa: E402

BASE = {"piece": {"category": "ring", "type": "ring.solitaire"},
        "view": {"angle": "three_quarter", "copies": 1, "photo_kind": "studio_render"},
        "stones": [{"role": "centre", "shape": "oval", "count": 1, "arrangement": "single", "setting": "prong",
                    "size_rel": 0.4, "prongs": 4, "colour": "pink"}],
        "shank": {"style": "shank.plain", "profile": "profile.d_shape", "width_class": "medium", "taper": "none"},
        "head": {"style": "head.prong_4", "gallery": "gallery.open", "height_class": "high"},
        "metal": {"colour": "yellow"}, "confidence": 0.8, "notes": "synthetic"}


def reading(conf=0.8, field=None, stone=None):
    d = copy.deepcopy(BASE)
    d["confidence"] = conf
    if field is not None:
        d["field_confidence"] = field
    if stone is not None:
        d["stones"][0]["confidence"] = stone
    return d


# 1. per-field confidence: a field without its own value falls back to the overall confidence
s = U.parse_spec(reading(0.8))
assert D.reading_confidence(s) == {"piece": 0.8, "metal": 0.8, "stones[0] centre oval": 0.8}, D.reading_confidence(s)
s = U.parse_spec(reading(0.8, field={"metal": 0.4}, stone=0.3))
assert D.reading_confidence(s) == {"piece": 0.8, "metal": 0.4, "stones[0] centre oval": 0.3}
assert U.low_fields(s) == {"metal": 0.4, "stones[0] centre oval": 0.3}, U.low_fields(s)
assert U.low_fields(U.parse_spec(reading(U.READ_CONFIDENCE_MIN))) == {}  # the threshold itself is accepted
for bad, why in ((reading(field={"shank": 0.5}), "not one of"), (reading(field={"piece": 1.5}), "piece outside"),
                 (reading(stone=-0.1), "stones[0].confidence")):
    try:
        U.parse_spec(bad)
        raise AssertionError(f"accepted {bad}")
    except ValueError as e:
        assert why in str(e), e
sch = D.json_schema()
assert "field_confidence" in sch["required"] and "confidence" in sch["properties"]["stones"]["items"]["properties"]

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    photo, side, back = tmp / "front.png", tmp / "side.png", tmp / "mv_back.png"
    for p in (photo, side, back):
        Image.new("RGB", (64, 64), "white").save(p)
    low, high = reading(0.8, stone=0.35), reading(0.85, stone=0.8)
    rec = U.RecordedProvider({"sure": {"spec": reading(0.8)},
                              "unsure": {"spec": low},
                              "views_fix": {"spec": low, "rereads": {"views": high}},
                              "mv_fix": {"spec": low, "rereads": {"views": low, "multiview": high}},
                              "never": {"spec": low, "rereads": {"views": low, "multiview": low}}})

    def check(key, **kw):
        return U.check_reading(rec.read(key=key), rec, key=key, photo=photo, **kw)

    # 2. a sure reading is accepted as it is, nothing re-read
    spec, r = check("sure", extra_views=[side], multiview=[back])
    assert r["accepted"] == "first" and r["rereads"] == [] and r["verdict"] == "pass", r
    # 3. unsure, the customer's extra view clears it: that reading is the spec
    spec, r = check("views_fix", extra_views=[side], multiview=[back])
    assert r["accepted"] == "views" and U.low_fields(spec) == {}, r
    assert r["rereads"][0]["images"] == ["front.png", "side.png"], r["rereads"]
    # 4. unsure after the views, the multiview reading clears it; no extra view: the views rung is n/a
    spec, r = check("mv_fix", extra_views=[side], multiview=lambda: [back])
    assert r["accepted"] == "multiview" and [x["status"] for x in r["rereads"]] == ["still low", "accepted"], r
    spec, r = check("mv_fix", multiview=[back])
    assert r["accepted"] == "multiview" and r["rereads"][0]["status"].startswith("n/a"), r
    # 5. still unsure after every rung, or nothing to re-read with: no spec, the job escalates
    for key, kw in (("never", {"extra_views": [side], "multiview": [back]}), ("unsure", {}),
                    ("unsure", {"extra_views": [side]})):
        spec, r = check(key, **kw)
        assert spec is None and r["verdict"] == "fail" and "stones[0] centre oval" in r["reason"], (key, r)
    spec, r = check("unsure", multiview=lambda: (_ for _ in ()).throw(RuntimeError("no Tripo credits")))
    assert spec is None and "multiview views failed" in r["rereads"][1]["status"], r
    # a provider that cannot re-read (no read_views) escalates instead of building on the unsure reading
    blind = type("Blind", (), {"name": "blind", "read": lambda self, image=None, key=None: U.parse_spec(low)})()
    spec, r = U.check_reading(blind.read(), blind, photo=photo, extra_views=[side], multiview=[back])
    assert spec is None and all(x["status"].startswith("unavailable") for x in r["rereads"]), r

    # 6. the job: an unsure reading escalates before image_to_3d (reason 'reading', 0 credits); a re-read that
    # clears it becomes the job's reading. The photo gate is stubbed out (quality is not the cause here)
    readings = tmp / "readings.json"
    readings.write_text(json.dumps({"readings": rec.data}))
    tripo = []

    def no_tripo(*a, **k):
        tripo.append(a)
        raise AssertionError("Tripo must not run on an unaccepted reading")

    gate, prep = job.step_photo_gate, job.step_preprocess
    job.step_photo_gate = lambda photos, views: (_ for _ in ()).throw(job.Skip("skipped: gate stubbed in test"))
    job.step_preprocess = lambda photo, job_dir, pre=None: ((photo, None), {"file": photo.name})  # no matting model
    try:
        d = job.run_job(photo, 7, 18, "recommended", "cz", tmp / "j_never", spec_key="never",
                        understand_provider=U.RecordedProvider(readings), extra_photos=[side],
                        multiview_views=[back], generate=no_tripo)
        r = json.loads((d / "job_report.json").read_text())
        assert r["status"] == "escalated" and r["escalation"]["reason"] == "reading", r
        assert r["escalation"]["step"] == "reading_check" and "re-read" in r["error"], r
        assert [x["step"] for x in r["steps"]][-2:] == ["understand", "reading_check"], r["steps"]
        assert not tripo and not list(d.rglob("*.stl")) and not list(d.rglob("*.glb"))
        assert "requests" not in r  # never a photo request: the gate is the only one that may ask

        def stop_at_tripo(*a, **k):  # the accepted reading reaches image-to-3D; the test stops there
            tripo.append(a)
            raise RuntimeError("test stops at image_to_3d")

        try:
            d = job.run_job(photo, 7, 18, "recommended", "cz", tmp / "j_fix", spec_key="views_fix",
                            understand_provider=U.RecordedProvider(readings), extra_photos=[side],
                            generate=stop_at_tripo)
        except RuntimeError as e:
            assert "image_to_3d" in str(e), e
        d = tmp / "j_fix"
        assert len(tripo) == 1, tripo
        r = json.loads((d / "job_report.json").read_text())
        steps = {x["step"]: x for x in r["steps"]}
        assert steps["reading_check"]["report"]["accepted"] == "views", steps["reading_check"]
        und = steps["understand"]["report"]
        assert und["reread"] == "views" and und["spec"]["confidence"] == 0.85 and und["first_spec"]["confidence"] == 0.8
        assert "recommend" in steps, list(steps)  # the job went on past the reading with the re-read spec
        assert r.get("escalation", {}).get("reason") != "reading", r.get("escalation")
    finally:
        job.step_photo_gate, job.step_preprocess = gate, prep

print("test_reading_check: OK")
