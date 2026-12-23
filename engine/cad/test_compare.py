"""cad/compare.py: the photo-vs-CAD judge finds what the reading missed, and its corrections redesign the ring.
Plain asserts; run from engine/ with `python -P` (cad/types.py shadows the stdlib module otherwise).

    uv run python -P engine/cad/test_compare.py
"""
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engine")]

import design_spec as D  # noqa: E402
from cad import compare as C  # noqa: E402
from cad import intent as I  # noqa: E402

# W1's reading (demo-web-v1's recorded DesignSpec) without the words that name its construction: the reading alone
# then says "shank.split, four bands", which the template builds as four arms forking out of one band
W1 = {"piece": {"category": "ring", "type": "ring.fashion.motif", "subtypes": ["ring.band.wide", "ring.bypass"]},
      "motifs": ["custom:five_petal_flower"],
      "stones": [{"role": "accent", "shape": "round", "count": 90, "arrangement": "row", "setting": "pave",
                  "size_rel": 0.07, "size_ref": "finger_id", "colour": "colourless",
                  "setting_detail": "single bead-set row along each of the four wire bands"},
                 {"role": "accent", "shape": "round", "count": 30, "arrangement": "cluster", "setting": "pave",
                  "size_rel": 0.07, "size_ref": "finger_id", "colour": "colourless",
                  "setting_detail": "five flowers, each 5 petals of 1 stone + 1 centre stone, shared beads"}],
      "shank": {"style": "shank.split", "profile": "profile.flat", "width_class": "wide", "taper": "none", "open": True},
      "head": {"style": "head.none_openwork", "height_class": "low"}, "symmetry": "none",
      "notes": "Wide open ring: four thin pave bands round the finger; five small five-petal pave flowers."}

# what the judge (the session, development) answered for the sheet of that first build
ANSWERS = {"photo": {"front_lines": 5, "band_layout": "spiral", "head": "motif", "centre_stones": 0, "motifs": 5,
                     "motif_kind": "flower", "petals": 5, "stones_per_petal": 3, "pave": "rows", "head_height": "low",
                     "head_vs_band": "wider"},
           "cad": {"front_lines": 4, "band_layout": "split", "head": "motif", "centre_stones": 0, "motifs": 5,
                   "motif_kind": "flower", "petals": 5, "stones_per_petal": 1, "pave": "rows", "head_height": "low",
                   "head_vs_band": "wider"},
           "notes": "the photo's wire coils round the finger; the CAD's four arms join into one band at the sides"}


def spec():
    s = D.from_dict(json.loads(json.dumps(W1)))
    return D.finalize(s)


def test_mismatches_and_corrections():
    found = C.mismatches(ANSWERS)
    assert {m["key"] for m in found} == {"front_lines", "band_layout", "stones_per_petal"}, found
    ov, open_ = C.corrections(found, ANSWERS["photo"])
    assert ov == {"layout": "spiral", "turns": 4, "petal_line": 3}, ov
    assert not open_, open_
    # a head that stands too high takes the photo's height class
    ov2, _ = C.corrections([{"key": "head_height", "photo": "low", "cad": "high"}], ANSWERS["photo"])
    assert ov2 == {"head_height": "low"}, ov2
    # a cluster outline no builder can redraw yet: escalated, never dropped
    ov3, open3 = C.corrections([{"key": "head_outline", "photo": "marquise", "cad": "cross"}], ANSWERS["photo"])
    assert not ov3 and open3 and open3[0]["key"] == "head_outline"
    # a centre the photo shows kite-set: the intent turns it (DesignSpec orientation)
    ov4, open4 = C.corrections([{"key": "centre_orientation", "photo": "kite", "cad": "north_south"}],
                               {**ANSWERS["photo"], "centre_orientation": "kite"})
    assert ov4 == {"orientation": "kite"} and not open4, (ov4, open4)
    # a known question whose answer corrects nothing (an unreadable size, a band class with no rule) stays open
    for m in ({"key": "pave_size", "photo": "unclear", "cad": "tiny"}, {"key": "band_width", "photo": "medium", "cad": "wide"}):
        ov5, open5 = C.corrections([m], {**ANSWERS["photo"], m["key"]: m["photo"]})
        assert not ov5 and open5 == [m], (ov5, open5)


def test_the_judge_is_told_which_tiles_are_the_photo():
    """Row 2 of the sheet is the photo's own zooms: the prompt may not call them our CAD."""
    sent = {}

    class Client:
        class messages:  # noqa: N801
            @staticmethod
            def create(**kw):
                sent.update(kw)
                side = json.dumps({"photo": {}, "cad": {}, "notes": ""})
                return SimpleNamespace(content=[SimpleNamespace(type="text", text=side)], id="r", stop_reason="end_turn")
    with tempfile.TemporaryDirectory() as tmp:
        img = Path(tmp) / "s.jpg"
        img.write_bytes(b"x")
        C.AnthropicProvider(client=Client()).answer("d", 0, img, "0")
    text = sent["messages"][0]["content"][1]["text"]
    assert "the others are renders" not in text and "'photo zoom ...': the customer's photo again" in text, text


def test_a_judge_that_is_down_is_asked_again():
    class Down:
        def __init__(self, *errors):
            self.errors, self.asked = list(errors), 0

        def answer(self, *a):
            self.asked += 1
            if self.errors:
                raise self.errors.pop(0)
            return ANSWERS
    slept = []
    j = Down(ConnectionError("no route"), json.JSONDecodeError("cut off", "", 0))
    assert C.ask(j, "d", 0, "s.jpg", "0", waits=(1, 2, 3), sleep=slept.append) == ANSWERS and slept == [1, 2]
    for err, asked in ((C.Refused("no"), 1), (C.Pending({"sheet": "s.jpg"}), 1), (ConnectionError("no route"), 3)):
        j = Down(*[err] * 9)
        try:
            C.ask(j, "d", 0, "s.jpg", "0", waits=(1, 2), sleep=slept.append)
            raise AssertionError("no answer was passed on as one")
        except type(err):
            assert j.asked == asked, (err, j.asked)
    source = (ROOT / "engine" / "job.py").read_text()
    assert "C.ask(" in source and "C.provider(judge).answer(" not in source  # the job asks through it


def test_the_reading_alone_is_wrong_and_the_judge_fixes_it():
    before = I.design_intent(spec(), None, id_mm=17.32)
    sh = next(e for e in before.elements if e.name == "shank")
    assert sh.params.get("layout") is None and sh.params.get("fork_deg"), "without the words the reading builds a split"
    ov, _ = C.corrections(C.mismatches(ANSWERS), ANSWERS["photo"])
    after = I.design_intent(spec(), None, id_mm=17.32, overrides=ov)
    sh = next(e for e in after.elements if e.name == "shank")
    passes = [e for e in after.elements if e.name.startswith("arm_")]
    assert sh.params["layout"] == "spiral" and sh.params["turns"] == 4 and len(passes) == 5, sh.params
    # one wire: every pass ends at the back where the next begins
    for a, b in zip(passes, passes[1:]):
        assert abs(a.path["y"][-1] - b.path["y"][0]) < 1e-6
    flowers = [e for e in after.elements if e.template == "ornament.flower"]
    assert len(flowers) == 5 and all(f.params["petal_line"] == 3 for f in flowers)
    per = [sum(1 for s in after.stones if s.part == f.name) for f in flowers]
    assert per == [16] * 5, per  # 5 petals x 3 stones + the centre


def test_session_provider_waits_then_answers():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "answers.json"
        P = C.SessionProvider(path, builder_id="cse_builder")
        try:
            P.answer("W1", 0, "sheet.jpg", "abc")
        except C.Pending as p:
            assert p.request["sheet_sha"] == "abc" and set(p.request["questions"]) == set(C.QUESTIONS)
            assert p.request["builder_id"] == "session_builder"  # the judging session must differ from it
        else:
            raise AssertionError("no answer recorded: the session must be asked")
        C.SessionProvider.record("W1", "abc", ANSWERS, path, judge_id="session_judge", builder_id="session_builder")
        got = P.answer("W1", 0, "sheet.jpg", "abc")
        assert {k: got[k] for k in ANSWERS} == ANSWERS and got["judge"] == "session" \
            and got["judge_id"] == "session_judge"
        try:
            P.answer("W1", 1, "sheet2.jpg", "def")  # a rebuilt ring is a new sheet: never judged by old answers
        except C.Pending:
            pass
        else:
            raise AssertionError("an older build's answers judged a new sheet")


def test_no_agent_grades_its_own_build():
    """Rule R2 (ledger #66): an answer with no judge id, an unverified one, or one judged by the building session is
    refused (the job stops with a request); a separate session's or the API judge's answer is accepted."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "answers.json"
        # the building session cannot record its own answers ...
        try:
            C.SessionProvider.record("W1", "abc", ANSWERS, path, judge_id="session_X", builder_id="cse_X")
        except ValueError as e:
            assert "building session" in str(e)
        else:
            raise AssertionError("the builder judged its own build")
        try:  # ... nor answers with no judge id
            C.SessionProvider.record("W1", "abc", ANSWERS, path, judge_id=None, builder_id="session_X")
        except ValueError as e:
            assert "no judge id" in str(e)
        else:
            raise AssertionError("an answer without a judge id was recorded")
        # answers already on file: pre-R2 (no judge), migrated, the builder's own, another session's, the API's
        recs = {"a": dict(ANSWERS), "b": {**ANSWERS, "judge": "session", "judge_id": "session_X"},
                "c": {**ANSWERS, "judge": "session", "judge_id": "session_Y"},
                "d": {**ANSWERS, "judge": "anthropic-v3", "judge_id": "anthropic-v3:claude-opus-5-5:run1"},
                "e": {**ANSWERS, "judge": "session", "judge_id": ""}}
        path.write_text(json.dumps({"W1": recs}))
        assert C.migrate_unverified(path) == 1  # only the one without a judge
        data = json.loads(path.read_text())["W1"]
        assert data["a"]["judge"] == "unverified-self" and data["a"]["judge_id"] is None
        assert data["a"]["photo"] == ANSWERS["photo"]  # backward compatible: the answers themselves untouched
        P = C.SessionProvider(path, builder_id="cse_X")  # the building session, as the job runs it
        for sha, why in (("a", "unverified"), ("b", "building session"), ("e", "no judge id")):
            try:
                P.answer("W1", 0, "sheet.jpg", sha)
            except C.Pending as p:
                assert why in p.request["refused"], p.request
            else:
                raise AssertionError(f"{sha}: refused answer accepted")
        assert P.answer("W1", 0, "sheet.jpg", "c")["judge_id"] == "session_Y"
        assert P.answer("W1", 0, "sheet.jpg", "d")["judge"] == "anthropic-v3"
        assert C.norm_id("cse_01AB") == C.norm_id("session_01AB") == "session_01AB"
    # every answer in the repository is either migrated or carries its judge (none decides a build unverified)
    for design, recs in json.loads(C.ANSWERS.read_text()).items():
        for sha, rec in recs.items():
            assert rec.get("judge") in C.JUDGES and "judge_id" in rec, (design, sha)


def test_zooms_and_detail():
    """The sheet's zoom rows are the photo's own pixels (a crop, never invented), and a photo too coarse to count
    its melee asks for a closer one."""
    import numpy as np
    from PIL import Image
    from types import SimpleNamespace as NS
    with tempfile.TemporaryDirectory() as tmp:
        a = np.full((400, 600, 3), 255, np.uint8)
        a[100:300, 150:450] = 90  # the piece: 300 px wide
        a[150, 200] = 0           # one dark pixel: it must survive the crop exactly
        p = Path(tmp) / "photo.png"
        Image.fromarray(a).save(p)
        im = Image.open(p)
        x0, y0, x1, y1 = C.subject_box(im, pad=0)
        assert (x0, y0, x1, y1) == (150, 100, 449, 299), (x0, y0, x1, y1)
        z = C.zooms(im)
        assert len(z) == 4 and any((np.asarray(q) == 0).all(axis=2).any() for q in z)
        out, _ = C.sheet(p, [p, p], Path(tmp) / "sheet.jpg", size=200)
        assert Image.open(out).size == (200 * 4, (200 + 28) * 3)  # photo + 2 renders, 4 photo zooms, 4 CAD zooms
        spec = NS(stones=[NS(size_mm_est=None, size_rel=0.07, size_ref="finger_id")])
        small = np.full((400, 600, 3), 255, np.uint8)
        small[100:300, 200:440] = 90  # 240 px (+4 % pad) over a 20.9 mm ring: ~12 px/mm, 0.8 mm melee ~10 px
        Image.fromarray(small).save(p)
        coarse = C.detail(p, spec, 17.32)
        assert coarse["verdict"] == "warn" and "closer" in coarse["request"], coarse
        big = np.full((800, 1200, 3), 255, np.uint8)
        big[200:600, 300:900] = 90
        Image.fromarray(big).save(p)
        assert C.detail(p, spec, 17.32)["verdict"] == "pass"


if __name__ == "__main__":
    test_zooms_and_detail()
    test_mismatches_and_corrections()
    test_the_judge_is_told_which_tiles_are_the_photo()
    test_session_provider_waits_then_answers()
    test_no_agent_grades_its_own_build()
    test_a_judge_that_is_down_is_asked_again()
    test_the_reading_alone_is_wrong_and_the_judge_fixes_it()
    print("PASS")
