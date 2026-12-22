"""Offline self-check for variations.py (no network: Tripo is a fake session). Run: python test_variations.py"""
import glob
import io
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw

import variations as V

HERE = os.path.dirname(os.path.abspath(__file__))


def solitaire(**kw):
    s = {"piece": {"category": "ring", "type": "ring.solitaire", "subtypes": []},
         "view": {"angle": "three_quarter", "copies": 1, "photo_kind": "studio_render"},
         "styles": [], "motifs": [], "techniques": [],
         "stones": [{"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
                     "size_rel": 0.38, "size_ref": "finger_id", "prongs": 4, "colour": "colourless"}],
         "shank": {"style": "shank.plain", "profile": "profile.d_shape", "width_class": "medium", "taper": "none",
                   "open": False},
         "head": {"style": "head.prong_4", "gallery": "gallery.open", "height_class": "high"},
         "symmetry": "mirror", "openwork": False,
         "metal": {"colour": "yellow", "secondary": None, "finish": ["high_polish"]},
         "findings": [], "brand_markers": [], "concept": [], "variable": [], "confidence": 0.8, "notes": ""}
    s.update(kw)
    return s


def test_plan_locks_concept():
    src = solitaire()
    concept, variable = V.classify(src)
    assert "piece_type" in concept and "metal_colour" in variable and "size" not in variable
    for n, want in ((1, 3), (4, 4), (10, 6)):
        p = V.plan_variations(src, n)
        assert len(p.variations) == want, (n, len(p.variations))
        attrs = [v.attribute for v in p.variations]
        assert len(set(attrs)) == len(attrs), attrs  # one attribute per variation
        for v in p.variations:
            assert v.attribute in variable
            assert all(e.attribute in variable for e in v.edits)
            V.assert_concept_kept(src, v.spec, v.attribute)
            assert v.spec != src
    p = V.plan_variations(src, 3)
    assert p.variations[0].attribute == "metal_colour" and p.variations[0].method == "recolour"
    assert p.family == "ring.solitaire"
    # the family's own order: solitaire varies the stone shape first (variation_grammar families)
    assert p.variations[1].attribute == "stone_shape" and p.variations[1].spec["stones"][0]["shape"] == "oval"
    assert src["stones"][0]["shape"] == "round"  # the source spec is never mutated
    pr = p.variations[1].prompt
    assert "Change ONLY this" in pr and "oval cut" in pr and "solitaire ring" in pr
    json.dumps(p.to_dict())


def test_concept_lock_error():
    a, b = solitaire(), solitaire()
    b["piece"]["type"] = "ring.halo"
    try:
        V.assert_concept_kept(a, b)
        raise AssertionError("piece type change not caught")
    except V.ConceptLockError:
        pass
    b = solitaire()
    b["stones"][0]["count"] = 3  # focal count is concept (3-stone stays 3, solitaire stays 1)
    try:
        V.assert_concept_kept(a, b, "stone_count")
        raise AssertionError("focal count change not caught")
    except V.ConceptLockError:
        pass


def test_family_locks():
    crossover = solitaire(shank={"style": "shank.crossover", "width_class": "medium", "taper": "none", "open": False})
    assert "shank_style" in V.classify(crossover)[0]
    six = solitaire(head={"style": "head.prong_6", "gallery": None, "height_class": "high"})
    assert "setting_style" in V.classify(six)[0]
    signet = solitaire(piece={"category": "ring", "type": "ring.signet", "subtypes": []}, stones=[])
    c, v = V.classify(signet)
    assert "shank_style" in c and not any(x.startswith("stone_") for x in v)
    for p in (V.plan_variations(crossover, 6), V.plan_variations(six, 6), V.plan_variations(signet, 6)):
        assert 3 <= len(p.variations) <= 6
        for x in p.variations:
            assert x.attribute in p.variable


def test_requests_never_refused():
    src = solitaire()
    p = V.plan_variations(src, 4, "emerald stones and a hammered finish")
    assert [v.attribute for v in p.variations][1:3] == ["stone_colour", "texture_finish"], \
        [v.attribute for v in p.variations]
    p = V.plan_variations(src, 3, "turn it into a pendant")
    assert p.declined and p.declined[0]["attribute"] == "piece_type" and "new" in p.declined[0]["offer"]
    assert len(p.variations) == 3  # still offers variations
    p = V.plan_variations(src, 3, {"attribute": "silhouette", "value": "heart"})
    assert p.declined and p.declined[0]["attribute"] == "silhouette"
    p = V.plan_variations(src, 3, [{"attribute": "stone_colour", "value": "ruby red"}, "rose gold please"])
    sc = next(v for v in p.variations if v.attribute == "stone_colour")
    assert sc.spec["stones"][0]["colour"] == "ruby red"
    assert p.variations[0].spec["metal"]["colour"] == "rose"
    crossover = solitaire(shank={"style": "shank.crossover", "width_class": "medium", "taper": "none", "open": False})
    p = V.plan_variations(crossover, 3, "a twisted shank")
    assert any(d["attribute"] == "shank_style" for d in p.declined)


def test_brand_flag_carried():
    p = V.plan_variations(solitaire(brand_markers=["tiffany.setting"]), 3)
    assert p.flags and all(v.flags == p.flags for v in p.variations)
    assert "never blocks" in p.flags[0]


def test_repo_specs_plan():
    files = sorted(glob.glob(os.path.join(HERE, "..", "analysis", "variations", "specs", "*.json")))
    assert len(files) == 13, files
    for f in files:
        with open(f, encoding="utf-8") as fh:
            spec = json.load(fh)["spec"]
        p = V.plan_variations(spec, 3)
        assert len(p.variations) == 3, f
        m = p.variations[0]
        assert m.attribute == "metal_colour" and (m.method == "recolour") == V.can_recolour(spec), f
        for v in p.variations:
            V.assert_concept_kept(spec, v.spec, v.attribute)


def test_calibration_fixes():
    # warm-coloured stones would be recoloured with the metal: the image model does it instead
    warm = solitaire()
    warm["stones"][0]["colour"] = "orange citrine"
    assert not V.can_recolour(warm) and V.plan_variations(warm, 3).variations[0].method == "image_edit"
    assert V.can_recolour(solitaire()) and not V.can_recolour(solitaire(metal={"colour": "white"}))
    # a stone-colour edit names every other stone group as staying
    halo = solitaire(piece={"category": "ring", "type": "ring.halo", "subtypes": []})
    halo["stones"].append({"role": "halo", "shape": "round", "count": 10, "arrangement": "halo", "setting": "pave",
                           "colour": "colourless"})
    sc = V.plan_variations(halo, 6, "emerald").variations[1]
    assert sc.attribute == "stone_colour" and "10 halo stones stay exactly" in sc.change
    sh = next(v for v in V.plan_variations(halo, 6).variations if v.attribute == "stone_shape")
    assert "no corners" in sh.change and "shown empty" in sh.prompt


def gold_image(colour=(212, 168, 74)):
    im = Image.new("RGB", (200, 200), "white")
    d = ImageDraw.Draw(im)
    d.ellipse((30, 30, 170, 170), fill=colour)
    d.ellipse((80, 80, 120, 120), fill=(235, 238, 242))  # a colourless stone
    return im


def test_recolour_metal():
    src = gold_image()
    for target in ("rose", "white", "yellow"):
        out = np.asarray(V.recolour_metal(src, target)).astype(int)
        a = np.asarray(src).astype(int)
        assert (out[5, 5] == a[5, 5]).all() and (abs(out[100, 100] - a[100, 100]) <= 2).all()  # bg, stone kept
    rose = np.asarray(V.recolour_metal(src, "rose")).astype(int)[50, 100]
    white = np.asarray(V.recolour_metal(src, "white")).astype(int)[50, 100]
    assert rose[0] - rose[2] > 60 and rose[1] < 160, rose  # warm pinkish
    assert max(white) - min(white) < 25, white  # nearly neutral
    try:
        V.recolour_metal(gold_image((200, 200, 205)), "rose")
        raise AssertionError("white metal must not be recoloured")
    except ValueError:
        pass


def test_budget_books_a_task_once():
    b = V.CreditBudget(None, cap=100)
    b.record(task_id="t1", credits=40)
    b.record(task_id="t1", credits=40)  # a resumed task
    assert b.spent == 40 and len(b.data["calls"]) == 1


def test_budget():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "credits.json")
        b = V.CreditBudget(path, cap=20, default_estimate=10)
        b.reserve("a")
        b.record(task_id="t1", credits=10)
        b.reserve("b")
        b.record(task_id="t2", credits=10)
        try:
            b.reserve("c")
            raise AssertionError("cap not enforced")
        except V.BudgetExceeded:
            pass
        b2 = V.CreditBudget(path, cap=100)  # persisted; a later, larger cap never raises the stored one
        assert b2.spent == 20 and b2.data["cap"] == 20 and len(b2.data["calls"]) == 2


class FakeResp:
    def __init__(self, status, body=None, content=b""):
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)


class FakeTripo:
    """Fake Tripo V3: the first region rejects the key; image-to-image takes one poll; usage reports 5 credits."""

    def __init__(self):
        self.calls, self.polls, self.n, self.models = [], {}, 0, []
        buf = io.BytesIO()
        gold_image((90, 160, 90)).save(buf, "PNG")
        self.png = buf.getvalue()

    def request(self, method, url, headers=None, timeout=None, **kw):
        self.calls.append((method, url))
        ok = lambda data: FakeResp(200, {"code": 0, "data": data})  # noqa: E731
        if ".ai/" in url:
            return FakeResp(401, {"code": 1002, "message": "auth"})
        if url.endswith("/account/balance"):
            return ok({"balance": 500.0, "frozen": 0})
        if url.endswith("/files"):
            assert "file" in kw["files"]
            return ok({"file_token": "ft-1"})
        if url.endswith("/generation/image-to-image"):
            body = kw["json"]
            assert body["input"] == "ft-1" and body["model"] in V.IMAGE_MODELS and body["prompt"]
            self.models.append(body["model"])
            self.n += 1
            return ok({"task_id": f"task-{self.n}"})
        if "/tasks/" in url:
            tid = url.rsplit("/", 1)[1]
            self.polls[tid] = self.polls.get(tid, 0) + 1
            if self.polls[tid] < 2:
                return ok({"status": "running"})
            return ok({"status": "success", "output": {"generated_image_url": f"https://img/{tid}.png"}})
        if url.endswith("/account/usage"):
            return ok({"items": [{"task_id": f"task-{i}", "credits_consumed": 5} for i in range(1, self.n + 1)]})
        raise AssertionError(url)

    def get(self, url, timeout=None):
        return FakeResp(200, None, self.png)


def test_generate_and_handoff():
    with tempfile.TemporaryDirectory() as d:
        photo = os.path.join(d, "src.png")
        gold_image().save(photo)
        fake = FakeTripo()
        client = V.TripoImageClient("k", session=fake, sleep=lambda s: None)
        assert client.connect()["balance"] == 500.0 and client.base.endswith(".com/v3")  # region fallback
        budget = V.CreditBudget(os.path.join(d, "credits.json"), cap=100)
        job = {"spec": solitaire(), "photo": photo, "out_dir": os.path.join(d, "out"), "n": 3}
        res = V.run_job(job, client, budget)
        json.dumps(res)
        assert res["stage"] == "variations" and len(res["variations"]) == 3
        assert all(v["image_status"] == "ok" and os.path.exists(v["image"]) for v in res["variations"])
        assert budget.spent == 10 and budget.data["price_per_image"] == 5  # 2 paid edits, metal colour is local
        n_submit = sum(1 for m, u in fake.calls if u.endswith("image-to-image"))
        res2 = V.run_job(job, client, budget)  # rerun: nothing is paid twice
        assert sum(1 for m, u in fake.calls if u.endswith("image-to-image")) == n_submit
        assert all(v["image_status"] == "exists" for v in res2["variations"])
        cres, files = V.to_contract(res)
        assert [x["image"] for x in cres["variations"]] == ["variation_v1.png", "variation_v2.png", "variation_v3.png"]
        assert all(os.path.exists(f["path"]) and f["name"].startswith("variation_") for f in files)
        assert V.variation_spec(job["spec"], "v2", 3) == res["variations"][1]["spec"]  # deterministic re-plan
        h = V.choose(res, "v2")
        assert h["stage"] == "image_to_3d" and h["image"].endswith("v2.png")
        assert h["spec"]["stones"][0]["shape"] == "oval" and h["variation"]["attribute"] == "stone_shape"
        # a tight budget stops paid calls before they happen
        tight = V.CreditBudget(None, cap=4, default_estimate=5)
        res3 = V.run_job({**job, "out_dir": os.path.join(d, "out3")}, client, tight)
        st = [v["image_status"] for v in res3["variations"]]
        assert st[0] == "ok" and st[1:] == ["budget", "budget"], st
        assert sum(1 for m, u in fake.calls if u.endswith("image-to-image")) == n_submit
        try:
            V.choose(res3, "v2")
            raise AssertionError("handoff without an image")
        except ValueError:
            pass
        # no client and no key: the plan still comes back, paid images are skipped
        os.environ.pop("TRIPO_API_KEY", None)
        res4 = V.run_job({**job, "out_dir": os.path.join(d, "out4")})
        assert [v["image_status"] for v in res4["variations"]] == ["ok", "skipped", "skipped"]


class UnclearTripo(FakeTripo):
    """`lost`: a paid request gets no answer; `refuses`: what is asked about a started task is refused (a free GET)."""
    lost = refuses = False

    def request(self, method, url, **kw):
        if self.lost and "/generation/" in url:
            self.calls.append((method, url))
            raise requests.ReadTimeout("no answer")
        if self.refuses and "/tasks/" in url:
            return FakeResp(403, {"code": 2010, "message": "no"})
        if "/account/usage/history" in url:
            return FakeResp(404, {"code": 1, "message": "no"})
        return super().request(method, url, **kw)

    @property
    def paid(self):
        return sum(1 for _m, u in self.calls if u.endswith("image-to-image"))


class PaidSet:
    """run_job on one work folder: a local recolour and two paid edits, two candidates each."""

    def __init__(self, d):
        self.dir, self.photo, self.out = d, os.path.join(d, "src.png"), Path(d) / "out"
        gold_image().save(self.photo)
        self.fake, self.budget = UnclearTripo(), V.CreditBudget(None, cap=1000)

    def run(self):
        client = V.TripoImageClient("k", session=self.fake, sleep=lambda s: None)
        client.connect()
        res = V.run_job({"spec": solitaire(), "photo": self.photo, "out_dir": str(self.out), "n": 3,
                         "max_candidates": 2}, client, self.budget)
        return ["ok" if v["image_status"] == "exists" else v["image_status"] for v in res["variations"]]


def test_lost_paid_request_buys_nothing_more():
    """ORCH-02: no second candidate, no other variation, no back-fill, and no rerun pays beside it."""
    with tempfile.TemporaryDirectory() as d:
        job = PaidSet(d)
        job.fake.lost = True
        assert job.run() == ["ok", "waiting", "waiting"] and job.fake.paid == 1, job.fake.paid
        job.fake.lost = False
        assert job.run() == ["ok", "waiting", "waiting"] and job.fake.paid == 1, job.fake.paid
        assert job.budget.spent == job.budget.default_estimate  # perhaps charged: counted once
        # a person finds the task: the next run fetches it, and only then buys the other image
        (job.out / "v2.c1.started.json").unlink()
        (job.out / "v2.c1.task.json").write_text('{"task_id": "task-9"}')
        assert job.run() == ["ok", "ok", "ok"] and job.fake.paid == 2


def test_refused_status_call_is_not_a_refused_purchase():
    with tempfile.TemporaryDirectory() as d:
        job = PaidSet(d)
        job.fake.refuses = True
        assert job.run() == ["ok", "waiting", "waiting"] and job.fake.paid == 1, job.fake.paid
        job.fake.refuses = False
        assert job.run() == ["ok", "ok", "ok"] and job.fake.paid == 2, job.fake.paid


def test_every_lost_request_is_booked():
    with tempfile.TemporaryDirectory() as d:
        job = PaidSet(d)
        job.fake.lost = True
        job.run()
        (job.out / "v2.c1.started.json").unlink()  # sent again by hand, and lost again: perhaps charged twice
        job.run()
        job.run()
        assert job.fake.paid == 2 and job.budget.spent == 2 * job.budget.default_estimate, job.budget.data


def test_calibration_keeps_every_paid_record():
    sys.path.insert(0, os.path.join(HERE, "..", "analysis", "variations"))
    import calibrate as C
    with tempfile.TemporaryDirectory() as d:
        kept, work = Path(d) / "repo", Path(d) / "work"
        kept.mkdir()
        (kept / "v1.c1.started.json").write_text("old")
        (kept / "v2.c1.task.json").write_text("known")
        C.seed_paid(kept, work, C.paid_candidates(kept))
        assert (work / "v1.c1.started.json").exists() and (work / "v2.c1.task.json").exists()
        (work / "v1.c1.started.json").rename(work / "v1.c1.task.json")  # found
        (work / "v2.c1.task.json").unlink()  # failed
        (work / "v3.c2.started.json").write_text("lost")
        C.keep_paid(kept, work, C.paid_candidates(kept, work))
        assert sorted(f.name for f in kept.iterdir()) == ["v1.c1.task.json", "v3.c2.started.json"]
        C.seed_paid(kept, work, C.paid_candidates(kept))
        assert not (work / "v1.c1.started.json").exists()


def test_variation_verdict():
    base = {"piece_type": 4, "silhouette": 4, "motif": 4, "stone_layout": 4, "proportions": 4, "details": 1,
            "edit_visible": 4}
    assert V.variation_verdict(base, "pattern_swap")["passed"]  # details may change
    assert not V.variation_verdict({**base, "edit_visible": 2}, "stone_colour")["passed"]
    assert not V.variation_verdict({**base, "silhouette": 2}, "stone_colour")["concept_kept"]
    assert V.variation_verdict({**base, "stone_layout": 2}, "stone_shape")["passed"]
    assert not V.variation_verdict({**base, "stone_layout": 2}, "stone_colour")["passed"]
    assert V.variation_verdict({**base, "proportions": 0}, "proportions")["passed"]
    assert not V.variation_verdict({**base, "unrequested_major": True}, "metal_colour")["passed"]
    assert V.set_verdict([{"passed": True}] * 3) and not V.set_verdict([{"passed": True}, {"passed": False}])


def test_grammar_family_locks():
    # a figurative piece (any category) keeps its eye stones' shape: stone_shape is bounded and not in the
    # ring.figurative surface list; colour (free) stays variable; "pave on/off" is not a setting-style swap
    cuff = solitaire(piece={"category": "bracelet", "type": "bracelet.cuff", "subtypes": []},
                     styles=["style.figurative_animal"], shank={})
    cuff["stones"][0].update(role="eye", count=2, arrangement="pair")
    concept, variable = V.classify(cuff)
    assert V.spec_family(cuff) == "ring.figurative"
    assert "stone_shape" in concept and "setting_style" in concept and "stone_colour" in variable
    assert all(v.attribute not in ("stone_shape", "setting_style") for v in V.plan_variations(cuff, 6).variations)
    # a solitaire's own surface list keeps stone_shape variable
    assert "stone_shape" in V.classify(solitaire())[1]
    # tennis bracelets may not change their link (shank) style: bounded, not in the family surface
    tennis = solitaire(piece={"category": "bracelet", "type": "bracelet.tennis", "subtypes": []})
    assert "proportions" in V.classify(tennis)[0]
    # the lock also applies to a spec that carries its own concept/variable lists (design_spec.finalize)
    trusted = {**cuff, "variable": ["stone_shape", "stone_colour", "metal_colour"], "concept": ["piece_type"]}
    assert V.classify(trusted)[1] == ["stone_colour", "metal_colour"]
    # a colour the stones already have is not offered (green eyes -> not "emerald green")
    cuff["stones"][0]["colour"] = "green"
    sc = next(v for v in V.plan_variations(cuff, 3).variations if v.attribute == "stone_colour")
    assert sc.edits[0].new == "ruby red"


def test_prompts_per_model():
    halo = solitaire(piece={"category": "ring", "type": "ring.halo", "subtypes": []})
    halo["stones"].append({"role": "halo", "shape": "round", "count": 10, "arrangement": "halo", "setting": "pave",
                           "colour": "colourless"})
    ch = "make the centre stone an emerald green gemstone"
    b, c, sd = (V.image_prompt(halo, ch, "stone_colour", m) for m in V.IMAGE_MODELS)
    assert b.startswith("Edit this") and "Change ONLY" in b
    assert c.index("Keep EXACTLY") < c.index("Make only")  # chat_image: keep-list first
    assert sd.startswith("The same studio product photo")  # seedream: describes the target
    assert all("the 10 halo stones" in p for p in (b, c, sd))  # every stone group is named
    assert "rejected because: halo removed" in V.image_prompt(halo, ch, "stone_colour", hint="halo removed")
    assert "keeps its exact colour" in V.image_prompt(halo, "make the metal rose gold", "metal_colour")
    assert V.model_ladder("stone_shape")[1] == V.CHAT_IMAGE and V.model_ladder("engraving", "seedream_v5")[0] == "seedream_v5"


def test_screen_candidate():
    src = gold_image()
    assert not V.screen_candidate(src, src.copy(), "stone_colour")["ok"]  # nothing changed
    # re-framing alone is not a failure: the same object zoomed into a square comes back in its own frame
    zoom = src.crop((20, 20, 180, 180)).resize((400, 400))
    assert V.screen_candidate(src, zoom, "stone_colour")["iou"] > 0.9
    assert V.screen_candidate(src, gold_image((90, 160, 90)), "metal_colour")["ok"]
    moved = Image.new("RGB", (200, 200), "white")
    ImageDraw.Draw(moved).polygon([(10, 190), (25, 190), (190, 10), (175, 10)], fill=(212, 168, 74))  # redrawn
    r = V.screen_candidate(src, moved, "stone_colour")
    assert not r["ok"] and "outline" in r["reason"]


def test_screen_patterned_backdrop():
    """JUDGE-08: a redrawn piece on a busy backdrop was let through (its overlap was set to 1)."""
    busy = Image.fromarray(np.random.default_rng(0).integers(0, 255, (200, 200, 3), np.uint8), "RGB")

    def on(shape, box, colour):
        im = busy.copy()
        getattr(ImageDraw.Draw(im), shape)(box, fill=colour)
        return im

    ring, bar = on("ellipse", (40, 40, 160, 160), (212, 168, 74)), on("rectangle", (10, 95, 190, 105), (30, 160, 40))
    ring2 = on("ellipse", (42, 42, 162, 162), (230, 170, 150))
    masks = {im.tobytes(): np.abs(np.asarray(im, int) - np.asarray(busy, int)).sum(-1) > 0 for im in (ring, bar, ring2)}
    by_model = lambda im: masks[im.tobytes()]  # noqa: E731
    assert not V.plain_backdrop(ring)
    r = V.screen_candidate(ring, bar, "metal_colour", segment=by_model)
    assert not r["ok"] and "outline" in r["reason"], r
    assert V.screen_candidate(ring, ring2, "metal_colour", segment=by_model)["ok"]

    def missing(im):
        raise FileNotFoundError("model")
    r = V.screen_candidate(ring, bar, "metal_colour", segment=missing)
    assert r["ok"] and r["iou"] is None and "model" in r["unmeasured"]  # said, and the judge decides


def test_build_route():
    p = V.plan_variations(solitaire(), 6)
    route = {v.attribute: V.build_route(v) for v in p.variations}
    assert route["metal_colour"] == "source_3d" and route["stone_colour"] == "source_3d"
    assert route["stone_shape"] == "bounded_3d" and route["milgrain_edges"] == "sculpt_3d"
    assert route.get("engraving", "source_3d") == "source_3d"  # hand engraving is post-cast
    band = solitaire(piece={"category": "ring", "type": "ring.band.wide", "subtypes": []}, stones=[],
                     motifs=["motif.scroll"])
    rb = {v.attribute: V.build_route(v) for v in V.plan_variations(band, 6).variations}
    assert rb["pattern_swap"] == "sculpt_3d" and rb["texture_finish"] == "source_3d"  # sculpted motif vs texture
    assert V.set_castable(["WARN", "pass"]) and not V.set_castable(["PASS", "FAIL"]) and not V.set_castable([None])


def test_judge_filter_and_backfill():
    with tempfile.TemporaryDirectory() as d:
        photo = os.path.join(d, "src.png")
        gold_image().save(photo)
        fake = FakeTripo()
        client = V.TripoImageClient("k", session=fake, sleep=lambda s: None)
        client.connect()
        budget = V.CreditBudget(os.path.join(d, "credits.json"), cap=100)
        out = os.path.join(d, "out")
        ok = {k: 4 for k in V.VARIATION_CRITERIA + ("edit_visible",)}
        # v2 (stone shape): c1 rejected, c2 rejected -> withheld; v3 passes; the back-fill v4 is a FREE second
        # gold colour (local recolour), tried before any further paid edit
        rec = {"out/v1.c1": ok, "out/v2.c1": {**ok, "edit_visible": 1, "reason": "outline unchanged"},
               "out/v2.c2": {**ok, "edit_visible": 2}, "out/v3.c1": ok, "out/x_metal_colour_white.c1": ok}
        res = V.run_job({"spec": solitaire(), "photo": photo, "out_dir": out, "n": 3, "max_candidates": 2},
                        client, budget, judge=V.RecordedVariationJudge(rec))
        st = {v["id"]: (v["attribute"], v["image_status"]) for v in res["variations"]}
        assert st["v2"][0] == "stone_shape" and st["v2"][1] == "withheld", st
        assert res["withheld"] == ["stone_shape"] and st["x_metal_colour_white"] == ("metal_colour", "ok"), st
        assert res["variations"][3]["method"] == "recolour" and res["variations"][3]["spec"]["metal"]["colour"] == "white"
        assert fake.models[:2] == ["banana", V.CHAT_IMAGE]  # the retry used the next model of the ladder
        cand2 = res["variations"][1]["candidates"][1]
        assert "outline unchanged" in cand2["prompt"]  # the judge's reason reached the retry prompt
        shown = [v["id"] for v in V.to_contract(res)[0]["variations"]]
        assert shown == ["v1", "v3", "x_metal_colour_white"]  # the rejected variation is never presented
        assert budget.data["prices"]["banana"] == 5 and budget.spent == 15  # v2.c1, v2.c2, v3.c1; both gold colours are local
        # budget reached after a rejected candidate: withheld (and back-filled), never left half-done
        tight = V.CreditBudget(None, cap=0)
        res3 = V.run_job({"spec": solitaire(), "photo": photo, "out_dir": out + "_b", "n": 3, "max_candidates": 2},
                         client, tight, judge=V.RecordedVariationJudge({"out_b/v1.c1": ok}))
        assert [v["image_status"] for v in res3["variations"]] == ["ok", "budget", "budget"]
        # an unjudged candidate (no recording yet) is held back, never shown, and it fills its slot: no back-fill
        # is paid while judgments are pending
        res2 = V.run_job({"spec": solitaire(), "photo": photo, "out_dir": os.path.join(d, "o2"), "n": 3},
                         client, budget, judge=V.RecordedVariationJudge({}))
        assert all(v["image"] is None for v in res2["variations"][1:])
        assert len(res2["variations"]) == 3 and all(v["image_status"] == "pending" for v in res2["variations"][1:])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("variations: all self-checks passed")
