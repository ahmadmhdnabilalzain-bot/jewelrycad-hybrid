"""tools/judge_sheets.py, the independent API judge (judge.yml), with a fake API client: 0 calls, $0.

    cd tools && uv run python test_judge_sheets.py
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]

import judge_sheets as JS  # noqa: E402
from cad import compare as C  # noqa: E402


def _answers(head="motif"):
    side = {k: (0 if v[0] == "int" else "none" if v[0] == "str" else v[0][0]) for k, v in C.QUESTIONS.items()}
    return {"photo": {**side, "head": head}, "cad": {**side, "head": "none"}, "notes": "the head is missing",
            "rubric": {"piece_type": 4, "silhouette": 2, "motif": 1, "stone_layout": 4, "proportions": 3,
                       "details": 1, "legibility": 4, "signature": 2, "signature_elements": ["filigree petals"],
                       "extraneous_geometry": False, "parts": [], "verdict": "partial", "reason": "plain band"}}


class FakeClient:
    """Records every request; answers with the schema's shape, or a refusal for one design."""

    def __init__(self, refuse=()):
        self.calls, self.refuse = [], set(refuse)
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        stop = "refusal" if any(d in str(len(self.calls)) for d in self.refuse) else "end_turn"
        return NS(id=f"msg_{len(self.calls)}", stop_reason=stop, model=kw["model"],
                  usage=NS(input_tokens=9000, output_tokens=3000),
                  content=[NS(type="thinking", thinking=""), NS(type="text", text=json.dumps(_answers()))])


def _sheets(tmp: Path, n: int) -> Path:
    """n jobs that stopped on a compare request, as engine/cad/compare writes them, packed."""
    import numpy as np
    from PIL import Image
    a = np.full((300, 300, 3), 255, np.uint8)
    a[80:220, 60:240] = 120
    photo = tmp / "photo.png"
    Image.fromarray(a).save(photo)
    for k in range(n):
        jd = tmp / f"job{k}"
        sheet, _ = C.sheet(photo, [photo, photo, photo], jd / "compare" / "round_0" / "sheet.jpg")
        req = C.request(f"D{k}", 0, sheet.relative_to(jd), f"sha{k}", "session_builder")
        (jd / "compare" / "request.json").write_text(json.dumps(req))
    out = tmp / "compare_sheets.zip"
    assert JS.pack([tmp / f"job{k}" for k in range(n)], out) == n
    return out


def test_tiles_and_request():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        z = _sheets(tmp, 1)
        entries, base = JS.load_sheets(z)
        t_ = JS.tiles(base / entries[0]["sheet"])
        assert len(t_["photo"]) == 1 and len(t_["renders"]) == 3 and len(t_["photo_zooms"]) == 4 \
            and len(t_["cad_zooms"]) == 4, {k: len(v) for k, v in t_.items()}
        kw, ntok = JS.build_request(base / entries[0]["sheet"])
        assert kw["model"] == "claude-opus-5-6" and kw["thinking"] == {"type": "adaptive"}
        assert kw["output_config"]["effort"] == "high" and "json_schema" == kw["output_config"]["format"]["type"]
        sch = kw["output_config"]["format"]["schema"]
        assert set(sch["required"]) == {"photo", "cad", "notes", "rubric"}
        assert set(sch["properties"]["photo"]["required"]) == set(C.QUESTIONS)
        imgs = [c for c in kw["messages"][0]["content"] if c["type"] == "image"]
        assert len(imgs) == 12 and ntok > 12 * 300, ntok  # 1 photo + 3 renders + 8 zooms
        assert "rubric" in kw["system"].lower() and "front_lines" in kw["system"]


def test_dry_run_costs_nothing():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        z = _sheets(tmp, 3)
        fake = FakeClient()
        s = JS.run(z, tmp / "out" / "judgments.json", max_calls=10, dry_run=True, client=fake)
        assert fake.calls == [] and s["calls"] == 0 and s["usage"]["usd"] == 0
        assert s["calls_planned"] == 3 and s["estimate"]["usd"] > 0
        assert json.loads((tmp / "out" / "judgments.json").read_text()) == {}


def test_run_cap_format_and_merge():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        z = _sheets(tmp, 4)
        fake = FakeClient()
        s = JS.run(z, tmp / "j.json", max_calls=3, client=fake, run_id="r1")
        assert len(fake.calls) == 3 and s["calls"] == 3 and s["over_cap_skipped"] == ["D3/sha3"]  # the cap holds
        assert s["usage"] == {"input_tokens": 27000, "output_tokens": 9000, "usd": round(JS.cost(JS.MODEL, 27000, 9000), 4)}
        j = json.loads((tmp / "j.json").read_text())
        rec = j["D0"]["sha0"]
        # answers.json format, marked anthropic-v3, with the engine's own rubric v3 verdict
        assert rec["judge"] == "anthropic-v3" and rec["judge_id"] == "anthropic-v3:claude-opus-5-6:r1"
        assert rec["photo"]["head"] == "motif" and rec["cad"]["head"] == "none" and rec["rubric_version"] == 3
        assert rec["rubric"]["engine_verdict"] == "partial" and rec["rubric"]["weighted"] == 2.15  # 0.25*2+0.3*1+0.2*4+0.15*3+0.1*1
        assert C.mismatches(rec)  # the job reads it like any answer
        ok, why = C.accepted(rec, "session_builder")
        assert ok, why
        # the hard cap holds whatever is asked
        fake2 = FakeClient()
        s2 = JS.run(z, tmp / "j2.json", max_calls=10_000, dry_run=True, client=fake2)
        assert s2["cap"] == JS.HARD_CAP
        # merge into an answers.json that holds a migrated answer: the job then accepts the API judgment
        ans = tmp / "answers.json"
        ans.write_text(json.dumps({"D0": {"sha0": {**_answers(), "judge": "unverified-self", "judge_id": None}}}))
        assert JS.merge(tmp / "j.json", ans) == 3
        P = C.SessionProvider(ans, builder_id="session_builder")
        assert P.answer("D0", 0, "sheet.jpg", "sha0")["judge"] == "anthropic-v3"
        # a refused sheet is reported, never filled in by another model
        fake3 = FakeClient(refuse=("2",))
        s3 = JS.run(z, tmp / "j3.json", max_calls=4, client=fake3, run_id="r3")
        assert [f["error"] for f in s3["failed"]] == ["refusal"] and s3["judged"] == 3


class BadAnswers(FakeClient):
    """Four paid calls: good, cut off (thinking only), not JSON, then the run is killed."""

    def create(self, **kw):
        resp = super().create(**kw)
        n = len(self.calls)
        if n == 2:
            resp.stop_reason, resp.content = "max_tokens", resp.content[:1]
        if n == 3:
            resp.content = [NS(type="text", text='{"photo": ')]
        if n == 4:
            raise KeyboardInterrupt
        return resp


def test_a_bad_answer_never_loses_the_paid_ones():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        try:
            JS.run(_sheets(tmp, 4), tmp / "j.json", client=BadAnswers(), run_id="r")
        except KeyboardInterrupt:
            pass
        assert list(json.loads((tmp / "j.json").read_text())) == ["D0"]
        s = json.loads((tmp / "j_summary.json").read_text())
        assert [f["design"] for f in s["failed"]] == ["D1", "D2"] and s["failed"][0]["error"] == "max_tokens", s["failed"]
        assert s["calls"] == 3 and s["judged"] == 1 and s["usage"]["output_tokens"] == 9000  # failures cost too


if __name__ == "__main__":
    test_tiles_and_request()
    test_dry_run_costs_nothing()
    test_run_cap_format_and_merge()
    test_a_bad_answer_never_loses_the_paid_ones()
    print("PASS")
