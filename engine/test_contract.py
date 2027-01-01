"""Self-check for contract.py (web/ENGINE_CONTRACT.md, engine side). Offline and with no credits:
tools/contract_loopback.py stands in for the web app, the reader replays a recorded reading, the photo gate runs for
real on synthetic photos, and the build's guarded job is a fake that writes the folder retry.guarded_job would.

usage: cd engine && uv run python test_contract.py
"""
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

os.environ["JEWELRY_MODELS"] = tempfile.mkdtemp()  # empty: never download a model here
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
import contract as C  # noqa: E402
import deadline as D  # noqa: E402
from contract_loopback import LoopbackApp  # noqa: E402

TMP = Path(tempfile.mkdtemp())
H, W = 900, 1200
FINAL = ("done", "failed", "finalizing", "needs_attention", "unchanged")


def ring_photo(blur=0.0):
    """A gold band with a head on a light background (the photo gate's own synthetic recipe)."""
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(yy - 480, xx - 600)
    mask = ((r > 150) & (r < 200)) | (np.hypot(yy - 270, xx - 600) < 70)
    shade = 0.55 + 0.35 * np.sin(xx / 23.0) * np.cos(yy / (23.0 * 1.35))
    metal = np.stack([0.95 * shade + 0.05, 0.75 * shade + 0.03, 0.30 * shade], 2)
    rgb = np.where(mask[..., None], metal, 0.88)
    if blur:
        rgb = ndimage.gaussian_filter(rgb, (blur, blur, 0))
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def png(image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


PHOTO, BLURRY = png(ring_photo()), png(ring_photo(blur=9.0))
APP = LoopbackApp()
NO_WAIT = (0, 0, 0)
C.say = lambda event, **fields: None  # the public log has its own check (7)


def run(stage, params, photo=PHOTO, dev=None, plan=None, **kw):
    """One run -> (final report, every report, run_stage's answer, the work folder)."""
    run_id = APP.offer(stage, photo, params)
    for what, statuses in (plan or {}).items():
        APP.answer(what, *statuses)
    os.environ["ENGINE_DEV_PARAMS"] = json.dumps(dev or {})
    work = Path(tempfile.mkdtemp(dir=TMP))
    app = C.App(run_id, APP.url, APP.secret, work, waits=NO_WAIT)
    r = C.run_stage(app, work, **kw)
    finals = [b for b in APP.reports if b["status"] in FINAL]
    assert len(finals) == 1 and APP.reports[-1] is finals[0], [b["status"] for b in APP.reports]
    assert json.loads((work / "report.json").read_text())["accepted"] is True
    for b in APP.reports:
        assert b["status"] != "running" or 0 < len(b["step"]) <= 140, b
    return finals[0], list(APP.reports), r, work


RING = {"kind": "ring", "system": "EU", "value": "56", "inner_diameter_mm": 17.83, "us_size": 7.75}
READ = {"spec_key": "rg154"}

# 1. analyze: the result shape, from a recorded reading (development: no reader key, ledger #35)
t, got, r, _ = run("analyze", {"piece_type": "auto", "size": RING, "karat": "18k"}, dev=READ, gate_method="classical")
assert t["status"] == "done" and r["error"] is None, (t, r["error"])
res = t["result"]
assert res["piece_type"] == "ring" and res["needs_size"] is True and res["has_stones"] is True, res
assert res["summary"].startswith("A rose gold ring") and res["summary"].endswith("."), res["summary"]
assert res["gold_colour"] == "rose" and res["spec"]["piece"]["category"] == "ring"  # JUDGE-07: the build's reading
assert res["stone_options"] and any(o["recommended"] for o in res["stone_options"])
for o in res["stone_options"]:
    assert {"stone_type", "name", "recommended", "price_tier", "pros", "cons"} <= set(o), o
    assert set(o["price_tier"]) <= {"$"}, o["price_tier"]
assert set(res["weights"]) == {"18k", "21k", "22k", "14k"}, res["weights"].keys()
for k, v in res["weights"].items():
    for q in ("recommended", "lightest"):
        assert v[q]["lo"] <= v[q]["g"] <= v[q]["hi"] and v[q]["g"] > 0, (k, q, v[q])
assert res["weights"]["22k"]["recommended"]["g"] > res["weights"]["14k"]["recommended"]["g"]  # denser gold
SPEC = res["spec"]
print("analyze:", res["summary"], "| 18k", res["weights"]["18k"]["recommended"])

# WEB-26: the customer said what the piece is, so the live reader is told
class Reader:
    name, notes = "live", []

    def build_request(self, image, order_note=""):
        return order_note

    def _ask(self, note):
        self.notes.append(note)
        return C._module("understand").parse_spec(SPEC)


kept, C.live_reader = C.live_reader, Reader
run("analyze", {"piece_type": "pendant", "size": {"kind": "none"}}, gate_method="classical")
C.live_reader = kept
assert Reader.notes == ["the piece is a pendant"], Reader.notes

# a paid reading is booked as soon as it is bought: the next run of the design reads it there and asks nobody
Reader.notes = []
kept, C.live_reader = C.live_reader, Reader
ASK = {"piece_type": "pendant", "size": {"kind": "none"}}
first, *_ = run("analyze", ASK, gate_method="classical")
booked = APP.booked[-1]
assert list(booked) == ["ledger.json"] and len(Reader.notes) == 1, booked
APP.offer("analyze", PHOTO, ASK, records=booked)
work = Path(tempfile.mkdtemp(dir=TMP))
os.environ["ENGINE_DEV_PARAMS"] = json.dumps({"gate_method": "classical"})
C.run_stage(C.App(APP.order["run_id"], APP.url, APP.secret, work, waits=NO_WAIT), work)
assert len(Reader.notes) == 1, "the reading was bought twice"
assert APP.reports[-1]["result"]["spec"] == first["result"]["spec"]
C.live_reader = kept
print("analyze: a reading is bought once")

# 2. a blurred photo: the one allowed decline, before any reading
t, got, r, _ = run("analyze", {"size": RING}, photo=BLURRY, dev=READ, gate_method="classical")
assert t["status"] == "needs_attention" and t["message"] and t["result"]["needs_attention"]["photo"] is True, t
assert not any(b.get("step") == C.STEP_PLAIN["understand"] for b in got)
print("blurred photo:", t["message"])


# 3. build
def fake_guard(status, asked=None, castable="pass", changes=None, pictures=6):
    """retry.guarded_job as the contract sees it: writes the job folder and notes what it was `asked` to build."""
    asked = {} if asked is None else asked

    def guard(photo, size, karat, weight_version, stone_type, job_dir, *, glb=None, vision=None, vision_key=None,
              max_tripo_calls=3, **kw):
        assert Path(photo).exists() and kw["design"] == "design", kw  # files are design_*, never named after the photo
        asked.update(kw, size=size, karat=karat, weight_version=weight_version, stone_type=stone_type)
        print("customer detail in the engine's own output")
        adir = Path(job_dir) / "attempts" / "00"
        adir.mkdir(parents=True, exist_ok=True)
        rep = {"steps": []}
        for s in ("photo_gate", "understand", "image_to_3d", "seats", "render", "export"):
            rep["steps"].append({"step": s, "status": "ok"})
            (adir / "job_report.json").write_text(json.dumps(rep))
        if status != "delivered":
            return {"status": "escalated", "attempts": [{"attempt": 0}] * 9, "eta_minutes": 300}
        d = Path(job_dir) / "delivery"
        (d / "renders").mkdir(parents=True, exist_ok=True)
        for i in range(1, pictures + 1):
            Image.new("RGB", (64, 64), (200, 160, 60)).save(d / "renders" / f"render_{i:02d}.png")
        (d / "design_metal.stl").write_bytes(b"solid x\nendsolid x\n")
        (d / "design.3dm").write_bytes(b"3dm")
        (d / "design_spec.pdf").write_bytes(b"%PDF-1.4")
        rep["output"] = {"renders": [f"renders/render_{i:02d}.png" for i in range(1, pictures + 1)],
                         "files": {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "design_spec.pdf",
                                   "previews": ["previews/front.png"]},
                         "grams": {k: {"recommended": g, "lightest": round(g * 0.8, 2)}
                                   for k, g in (("18k", 5.43), ("21k", 5.9), ("22k", 6.1), ("14k", 4.6))},
                         "castability": castable}
        rep["changes"] = changes or []
        (d / "job_report.json").write_text(json.dumps(rep))
        report = {"status": "delivered", "delivered_attempt": 0,
                "attempts": [{"attempt": 0, "verify": {"passed": True, "failing": [], "checks": {
                    "castability": {"status": castable, "reason": ""},
                    "weight": {"status": "warn", "reason": "lightest is 2 % above the estimate"}}}}]}
        (Path(job_dir) / "job_report.json").write_text(json.dumps(report))
        return report
    return guard


BUILD = {"piece_type": "ring", "size": RING, "karat": "21k", "gold_colour": None, "weight_version": "lightest",
         "stone_type": "moissanite", "stone_types": ["cz", "moissanite", "diamond_lab"], "spec": SPEC, "variation": None}
asked = {}
t, got, r, work = run("build", BUILD, guard=fake_guard("delivered", asked), vision=object())
assert t["status"] == "done", (t, r["error"])
res, names = t["result"], {f["name"] for f in t["files"]}
assert len(res["renders"]) == 6 and res["renders"][0] == "render_01.png", res["renders"]
assert res["deliverables"] == {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "design_spec.pdf"}
assert set(res["renders"]) | set(res["deliverables"].values()) | {"job_report.json"} <= names, names
assert set(res["previews"]) == set(res["renders"]) and set(res["previews"].values()) <= names, res["previews"]  # WEB-22
assert Image.open(io.BytesIO(APP.files["small_render_01.webp"])).format == "WEBP"
assert res["weights"]["18k"] == {"recommended": {"g": 5.43}, "lightest": {"g": 4.34}}, res["weights"]["18k"]
assert res["checks"]["castable"] is True and any("weight" in n for n in res["checks"]["notes"])
assert "changes" not in res and all(len(APP.files[f["name"]]) == f["size"] for f in t["files"])
assert (asked["size"], asked["karat"], asked["weight_version"], asked["stone_type"]) == \
    ({"id_mm": 17.83}, 21, "lightest", "moissanite"), asked
assert asked["max_seconds"] == C.NEW_ATTEMPT_SECONDS and "resume" not in asked  # WEB-13, ORCH-14
assert abs(asked["deadline"].started - time.time()) < 60  # a build always has its hour
assert C.STEP_PLAIN["export"] in [b.get("step") for b in got]  # the pipeline's own steps are followed
progress = [b["progress"] for b in got if b["status"] == "running"]
assert progress == sorted(progress), progress
print("build done:", len(names), "files, steps:", len(progress))

# JUDGE-07: the build makes the design the customer chose, from its own edited reading and picture
emerald = json.loads(json.dumps(SPEC))
emerald["stones"][0]["colour"] = "emerald green"
APP.public["v1"] = png(Image.new("RGB", (64, 64), (0, 120, 60)))
run("build", {**BUILD, "variation": {"id": "v1", "title": "Emerald", "spec": emerald, "image_url": f"{APP.url}/v1"}},
    guard=fake_guard("delivered", asked), vision=object())
assert asked["understand_provider"].read(key=asked["spec_key"]).stones[0].colour == "emerald green"

# 4. what may not be sold, and what broke, goes to a person with the work so far (ledger #50, ORCH-11, ORCH-12)
def exits(*a, **k):
    raise SystemExit("no credits for customer 77")


def crashes(*a, job_dir=None, **k):
    raise MemoryError("manifold out of memory")


for why, guard in (("escalated", fake_guard("escalated")), ("not castable", fake_guard("delivered", castable="fail")),
                   ("too few pictures", fake_guard("delivered", pictures=C.MIN_RENDERS - 1)),
                   ("a helper's sys.exit", exits), ("a crash", crashes)):
    t, got, r, work = run("build", BUILD, guard=guard, vision=object())
    assert t["status"] == "finalizing" and t["result"]["finalizing"]["eta_minutes"] in (240, 300), (why, t)
    assert "engine.log" in {f["name"] for f in t["files"]}, (why, t)
    assert "customer" not in (t.get("message") or "") and "manifold" not in (t.get("message") or ""), (why, t)
    if why == "escalated":
        assert t["result"]["finalizing"] == {"eta_minutes": 300, "attempts": 9}, t
        assert "attempts/00/job_report.json" in zipfile.ZipFile(io.BytesIO(APP.files["work.zip"])).namelist()
t, got, r, _ = run("analyze", {"size": RING}, gate_method="classical")  # no reader at all: the other stages can simply be started again
assert t["status"] == "failed" and r["error"].startswith("RuntimeError at contract.py:"), (t, r["error"])
assert f"MIN_RENDERS = {C.MIN_RENDERS};" in (Path(__file__).parent.parent / "web/lib/engineReports.ts").read_text()
print("unfinished builds go to a person")

# ORCH-34, WEB-13: the run that is started again for an unfinished build gets the last one's work back, and the hour
# that the workflow started
t, got, r, work = run("build", BUILD, guard=fake_guard("escalated"), vision=object())
APP.public["work"] = APP.files["work.zip"]
SAVED = [{"name": "work.zip", "url": f"{APP.url}/work?sig=secret", "sha256": hashlib.sha256(APP.public["work"]).hexdigest()}]


def goes_on(photo, size, karat, weight_version, stone_type, job_dir, *, resume=False, deadline=None, **kw):
    assert resume and deadline.started == 1000.0
    assert (Path(job_dir) / "attempts/00/job_report.json").exists()
    return fake_guard("delivered")(photo, size, karat, weight_version, stone_type, job_dir, **kw)


os.environ["ENGINE_STARTED_AT"] = "1000"
for saved, status in ((SAVED, "done"), ([{**SAVED[0], "sha256": "0" * 64}], "finalizing")):
    work = Path(tempfile.mkdtemp(dir=TMP))
    app = C.App(APP.offer("build", PHOTO, BUILD, saved_files=saved), APP.url, APP.secret, work, waits=NO_WAIT)
    assert C.run_stage(app, work, guard=goes_on, vision=object())["report"]["status"] == status, (saved, APP.reports)
del os.environ["ENGINE_STARTED_AT"]
print("an unfinished build goes on where it was")


# ORCH-02: a variations run that ends without enough pictures saves the records of its paid requests, those without an
# answer too, and a run that is given them back finds them
def lost_variations(job, client=None, judge=None):
    record = Path(job["out_dir"]) / "v2.c1.started.json"
    seen.append(record.exists())
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("{}")
    return {"stage": "variations", "variations": []}


seen, saved = [], []
for _ in range(2):
    work = Path(tempfile.mkdtemp(dir=TMP))
    app = C.App(APP.offer("variations", PHOTO, {"spec": SPEC}, saved_files=saved), APP.url, APP.secret, work, waits=NO_WAIT)
    assert C.run_stage(app, work, vrun=lost_variations, judge=object())["report"]["status"] == "failed"
    APP.public["work"] = APP.files["work.zip"]
    saved = [{"name": "work.zip", "url": f"{APP.url}/work", "sha256": hashlib.sha256(APP.public["work"]).hexdigest()}]
assert seen == [False, True], seen
print("a paid request without an answer is kept between runs")

# ORCH-12: the person's finished build is delivered to the waiting run, with the same checks
work = Path(tempfile.mkdtemp(dir=TMP))
fake_guard("delivered")(TMP, RING, 21, "lightest", "cz", work / "fixed", design="design")
app = C.App(APP.offer("build", PHOTO, BUILD), APP.url, APP.secret, work, waits=NO_WAIT)
C.deliver(app, work / "fixed", work)
assert [b["status"] for b in APP.reports] == ["done"] and "design_metal.stl" in APP.files
fake_guard("delivered", castable="fail")(TMP, RING, 21, "lightest", "cz", work / "bad", design="design")
app = C.App(APP.offer("build", PHOTO, BUILD), APP.url, APP.secret, work, waits=NO_WAIT)
try:
    C.deliver(app, work / "bad", work)
    raise AssertionError("a build that is not castable was delivered")
except SystemExit:
    assert APP.reports == []


# 5. JUDGE-05, JUDGE-06, WEB-06: every requested change is made, or the customer is told that it was not
def change(text, latest=True, i=1):
    return {"id": f"c{i}", "text": text, "latest": latest}


def planned(*changes, **over):
    order, wishes, outcomes = C.plan_changes({**BUILD, "changes": list(changes), **over})
    return {k: order[k] for k in C.ORDER_FIELDS if order.get(k) != {**BUILD, **over}.get(k)}, wishes, outcomes


for text, want in {
        "Please make it in white gold": {"gold_colour": "white"},
        "yellow gold instead of rose": {"gold_colour": "yellow"},
        "change from rose gold to white gold": {"gold_colour": "white"},
        "18k white gold": {"karat": "18k", "gold_colour": "white"},
        "22 karat": {"karat": "22k"}, "I'd like cubic zirconia": {"stone_type": "cz"},
        "change the stones to lab-grown diamonds": {"stone_type": "diamond_lab"},
        "a bit heavier": {"weight_version": "recommended"},
        "size 58": {"size": {"kind": "ring", "system": "EU", "value": "58"}},
        "change the size to 57": {"size": {"kind": "ring", "system": "EU", "value": "57"}},
        "US size 7.5 please": {"size": {"kind": "ring", "system": "US", "value": "7.5"}}}.items():
    order, wishes, outcomes = planned(change(text))
    assert order == want and not wishes and [o["applied"] for o in outcomes] == [True], (text, order, wishes, outcomes)
for text in ("white gold prongs", "make the band lighter", "lighter stones", "a lighter colour gold",
             "yellow and white gold", "don't make it white gold", "engrave 18k inside", "the small stones in moissanite",
             "platinum", "white stones", "make the band a little thinner", "one stone in cz"):
    order, wishes, outcomes = planned(change(text))
    assert order == {} and [w["text"] for w in wishes] == [text] and outcomes == [], (text, order, wishes, outcomes)
for text, note in {"make it 9k": None, "10k gold": "we work in", "size 99": "US or EU",
                   "rose gold": "already like that", "lighter": "already our lightest", "natural diamond": "doesn't suit"}.items():
    order, wishes, outcomes = planned(change(text))
    assert order == {}, (text, order)
    assert note is None or (outcomes[0]["applied"] is False and note in outcomes[0]["note"]), (text, outcomes)
order, wishes, outcomes = planned(change("white gold", latest=False), change("rose gold, and engrave Sara", i=2))
assert order == {"gold_colour": "rose"} and [o["text"] for o in outcomes] == ["rose gold"], (order, outcomes)
assert wishes == [{"id": "c2", "text": "engrave Sara", "latest": True}], wishes

CHANGED = {**BUILD, "changes": [change("White gold and engrave Sara")]}
t, *_ = run("build", CHANGED, guard=fake_guard("delivered", asked), vision=object())
assert asked["gold_colour"] == "white" and "changes" not in asked, asked
assert t["result"]["order"] == {"gold_colour": "white"}, t["result"]["order"]
assert t["result"]["changes"] == [{"text": "White gold", "applied": True}, {"text": "engrave Sara", "applied": False}]
t, *_ = run("build", {**BUILD, "changes": [change("engrave Sara")]}, guard=crashes)  # nothing to do: nothing is built
assert t["status"] == "unchanged" and t["result"]["changes"] == [{"text": "engrave Sara", "applied": False}], t
# what engine/changes.py reads goes to run_job, which answers in its job_report.json; "engrave Sara" is not read
t, *_ = run("build", {**BUILD, "changes": [change("White gold, a thinner band and engrave Sara")]},
            guard=fake_guard("delivered", asked, changes=[
                {"text": "a thinner band", "applied": True, "note": "the band: 2.4 mm wide (it was 3.0)"}]), vision=object())
assert asked["changes"] == [{"id": "c1", "text": "a thinner band", "latest": True}], asked["changes"]
assert {c["text"]: c["applied"] for c in t["result"]["changes"]} == {"White gold": True, "a thinner band": True,
                                                                     "engrave Sara": False}, t["result"]["changes"]
assert any(c.get("note", "").startswith("the band") for c in t["result"]["changes"])
assert asked["cad"] is True and asked["cad_only"] is True  # ORCH-18
print("requested changes: made or answered")


# 6. JUDGE-08: variations come with their edited reading, and only pictures somebody checked are shown
def fake_variations(job, client=None, judge=None):
    assert job["spec"] == SPEC, "the order's own reading"
    out = Path(job["out_dir"])
    out.mkdir(parents=True, exist_ok=True)
    vs = []
    for i, (method, title) in enumerate((("recolour", "Yellow gold"), ("recolour", "White gold"),
                                         ("image_edit", "Emerald stones"), ("image_edit", "Engraved band")), 1):
        img = out / f"v{i}.png"
        Image.new("RGB", (64, 64), (40 * i, 120, 60)).save(img)
        vs.append({"id": f"v{i}", "method": method, "title": title, "change": f"{title.lower()} instead",
                   "spec": {"n": i}, "image": str(img) if i < 4 else None})
    return {"stage": "variations", "variations": vs}


for judge, ids in ((None, ["v1", "v2"]), (object(), ["v1", "v2", "v3"])):
    t, got, r, _ = run("variations", {"spec": SPEC}, vrun=fake_variations, judge=judge)
    assert t["status"] == "done", (t, r["error"])
    vs = t["result"]["variations"]
    assert [v["id"] for v in vs] == ids and vs[0]["spec"] == {"n": 1} and vs[0]["description"].endswith("."), vs
    assert {v["image"] for v in vs} == {f["name"] for f in t["files"]} == set(APP.files)

# 7. TOOLS-01: the public log holds no customer data, whatever the engine prints
script = f"""
import sys, subprocess
sys.path.insert(0, {str(Path(__file__).parent)!r})
import contract as C
def guard(photo, *a, **k):
    print("SECRET-print")
    print("SECRET-err", file=sys.stderr)
    subprocess.run([sys.executable, "-c", "print('SECRET-child')"])
    raise ValueError("SECRET-text")
C._module("retry").guarded_job = guard
sys.exit(C.main(["run", "--work", sys.argv[1]]))
"""
import subprocess  # noqa: E402
work = Path(tempfile.mkdtemp(dir=TMP))
run_id = APP.offer("build", PHOTO, {**BUILD, "changes": [change("white gold for SECRET-name")]})
APP.order["params"]["changes"] = [change("white gold")]
env = {**os.environ, "ENGINE_APP_URL": APP.url, "ENGINE_CALLBACK_SECRET": APP.secret, "RUN_ID": run_id,
       "ENGINE_DEV_PARAMS": "{}", "GITHUB_ACTIONS": "true"}
env.pop("PYTHONUNBUFFERED", None)  # set on some machines: it hides a line that was not yet written when the log went up
p = subprocess.run([sys.executable, "-c", script, str(work)], env=env, capture_output=True, text=True, check=False)
assert p.returncode == 0, p
printed = (p.stdout + p.stderr).splitlines()
assert any(x.startswith(f"::add-mask::{APP.url}/photo?sig=") for x in printed), printed    # the photo's signed link
public = "\n".join(x for x in printed if not x.startswith("::add-mask::"))     # the runner's own command: it shows ***
assert "SECRET" not in public and "sig=" not in public and "white gold" not in public, public
assert "ValueError at" in public and run_id in public, public
kept_log = APP.files["engine.log"].decode()
assert all(f"SECRET-{x}" in kept_log for x in ("print", "err", "child", "text")), kept_log
assert APP.reports[-1]["status"] == "finalizing"


# 8. ORCH-10, WEB-03, WEB-04: reports arrive, also when the app is away for a moment
t, *_ = run("build", BUILD, guard=fake_guard("delivered"), vision=object(),
            plan={"final": [503, 429, 500], "files": [502], "put": [500], "order": [503], "report": [500]})
assert t["status"] == "done"
t, *_ = run("build", BUILD, guard=fake_guard("delivered"), vision=object(), plan={"final": [422]})
assert t["status"] == "finalizing"  # refused for what it says: a person looks at it, and the customer keeps waiting


def cli(command, work, **env):
    os.environ.update({"ENGINE_APP_URL": APP.url, "ENGINE_CALLBACK_SECRET": APP.secret, **env})
    return C.main([command, "--work", str(work)])


waits, C.RETRY_WAITS = C.RETRY_WAITS, NO_WAIT
C.App.__init__.__defaults__ = (None, None, None, NO_WAIT)
assert 540 <= sum(waits) <= 900  # an app redeploy, or a short outage of its storage
work = Path(tempfile.mkdtemp(dir=TMP))
C._module("retry").guarded_job = fake_guard("escalated")
run_id = APP.offer("build", PHOTO, BUILD)
APP.answer("final", *[503] * 4)
assert cli("run", work, RUN_ID=run_id) == 1 and not [b for b in APP.reports if b["status"] in FINAL]
assert json.loads((work / "report.json").read_text())["accepted"] is False
assert cli("close", work) == 0 and APP.reports[-1]["result"]["finalizing"]["attempts"] == 9  # the same report, not a new one
n = len(APP.reports)
assert cli("close", work) == 0 and len(APP.reports) == n  # and only once
APP.answer("order", 401)
assert cli("run", work) == 1 and APP.seen[-1] == "order"  # a wrong secret does not get better by waiting
# a stage cut off without a word (out of time, out of memory)
work = Path(tempfile.mkdtemp(dir=TMP))
run_id = APP.offer("build", PHOTO, BUILD)
assert cli("close", work, RUN_ID=run_id) == 0 and APP.reports[-1]["status"] == "finalizing"

# 9. a run the customer moved on from spends nothing and ends quietly
run_id = APP.offer("build", PHOTO, BUILD)
APP.current = False
os.environ["GITHUB_OUTPUT"] = str(TMP / "output")
assert cli("start", work, RUN_ID=run_id) == 0 and (TMP / "output").read_text() == "current=false\nstage=\n"
work = Path(tempfile.mkdtemp(dir=TMP))
assert cli("run", work) == 0 and APP.reports == [] and not (work / "build").exists()
APP.current = True
assert cli("start", work) == 0 and (TMP / "output").read_text().endswith("current=true\nstage=build\n")
assert APP.reports[-1] == {"status": "running", "step": "Starting", "progress": 0.01}
assert "ENGINE_CALLBACK_SECRET" not in os.environ  # nothing the stage starts can read it
del os.environ["GITHUB_OUTPUT"]

# 10. WEB-04, ORCH-15: a long step keeps saying that it is alive, also one this list has never heard of
app = C.App(APP.offer("build", PHOTO, BUILD), APP.url, APP.secret)
adir = TMP / "beat" / "attempts" / "00"
adir.mkdir(parents=True)
(adir / "job_report.json").write_text(json.dumps({"steps": [{"step": "render"}]}))
with C.Progress(app, every=0.02, heartbeat=0.1) as progress:
    progress.watch(TMP / "beat")
    time.sleep(0.5)
    assert [b["step"] for b in APP.reports][:3] == [C.STEP_PLAIN["render"]] * 3, APP.reports
    (adir / "job_report.json").write_text(json.dumps({"steps": [{"step": "brand_new"}]}))
    time.sleep(0.2)
assert APP.reports[-1]["step"] == C.OTHER_STEP and C.HEARTBEAT_S < 45 * 60 / 3

# an agent's job has no step reports: its first hand-over is what says the piece is being checked
app = C.App(APP.offer("build", PHOTO, BUILD), APP.url, APP.secret)
with C.Progress(app, every=0.02, heartbeat=0.1) as progress:
    progress.step("Designing your piece", 0.1, "building")
    progress.watch(TMP / "agent")
    (TMP / "agent" / "handover" / "try_1").mkdir(parents=True)
    time.sleep(0.3)
assert APP.reports[0]["stage"] == "building", APP.reports
assert APP.reports[-1] == {"status": "running", "step": "Checking the piece", "progress": 0.5, "stage": "checks"}, APP.reports

# a machine may be lost before it says goodbye: after a turn the agent paid for, its job folder goes to the app
app = C.App(APP.offer("build", PHOTO, BUILD), APP.url, APP.secret)
lost = Path(tempfile.mkdtemp(dir=TMP))
job = lost / "build" / "agent"
job.mkdir(parents=True)
with C.Progress(app, every=0.02, heartbeat=60, save_every=0) as progress:
    progress.step("Designing your piece", 0.1, "building")
    progress.watch(job, lost)
    for turns in (1, 2):
        (job / "state.json").write_text(json.dumps({"turns": turns}))
        time.sleep(0.4)
saved = [b["files"][0]["name"] for b in APP.reports if b.get("files")]
assert saved == ["work-1.zip", "work-2.zip"], APP.reports
(lost / "next").mkdir()
(lost / "work-2.zip").write_bytes(APP.files["work-2.zip"])
C.saved_work.restore("build", lost / "next", lost / "work-2.zip", {})
assert json.loads((lost / "next" / "build" / "agent" / "state.json").read_text()) == {"turns": 2}

# 11. a large file goes up in parts
APP.offer("build", PHOTO, BUILD)
APP.multipart, big = True, os.urandom(2500)
(TMP / "big.stl").write_bytes(big)
limits, (C.MULTIPART_OVER, C.PART_BYTES) = (C.MULTIPART_OVER, C.PART_BYTES), (2000, 1000)
app = C.App(APP.order["run_id"], APP.url, APP.secret)
app.upload([{"name": "big.stl", "path": TMP / "big.stl"}])
assert APP.files["big.stl"] == big and len(APP.parts) == 3
(C.MULTIPART_OVER, C.PART_BYTES), APP.multipart = limits, False

for url in ("", "http://shop.example"):  # not set, or an address that would send the secret in the open
    os.environ["ENGINE_APP_URL"] = url
    try:
        C.App("0" * 36, secret="x")
        raise AssertionError(f"ENGINE_APP_URL {url!r} was accepted")
    except ValueError:
        pass

# 12. sizes, names, karats
assert C.size_of({"size": RING}) == {"id_mm": 17.83}
assert C.size_of({"size": {"kind": "ring", "system": "US", "value": "7"}}) == {"us": 7.0}
assert C.size_of({"size": {"kind": "length", "value": 18, "unit": "cm", "length_mm": 180}}) == {"length_mm": 180.0}
assert C.size_of({"size": {"kind": "length", "value": 7, "unit": "in"}}) == {"length_mm": 7 * 25.4}
assert C.size_of({"size": {"kind": "none"}}) is None and C.size_of({}) is None
assert C.karat_of({"karat": "22k"}) == "22k"
try:
    C.karat_of({})
    raise AssertionError("a metal was guessed")
except ValueError as refused:
    assert "karat" in str(refused)
try:
    C.karat_of({"karat": "9k"})
    raise AssertionError("9k is not offered")
except ValueError:
    pass
assert C.safe_name("my render (1).png") == "my_render__1_.png" and len(C.safe_name("a" * 300 + ".png")) == 120
assert C.safe_name("a" * 300 + ".png").endswith(".png")

# 13. WEB-19, TOOLS-01, TOOLS-21: the workflow gets one opaque id, writes nothing and keeps secrets to their steps
import yaml  # noqa: E402
flow = yaml.safe_load((Path(__file__).parent.parent / ".github/workflows/engine.yml").read_text())
assert list(flow[True]) == ["workflow_dispatch"] and list(flow[True]["workflow_dispatch"]["inputs"]) == ["run_id"]
assert flow["permissions"] == {"contents": "read"} and list(flow["jobs"]) == ["stage"]
job = flow["jobs"]["stage"]
assert "secrets." not in json.dumps({k: v for k, v in job.items() if k != "steps"}) + json.dumps(flow.get("env") or {})
for step in job["steps"]:
    text = json.dumps(step)
    assert "upload-artifact" not in text and "gh release" not in text, step
    assert "secrets." not in text or "engine/contract.py" in step["run"], step
longest = next(s for s in job["steps"] if "contract.py run" in s.get("run", ""))
# #114: the agent's job has no total time of its own; money and turns end it
from jeweller.loop import Limits  # noqa: E402
assert not hasattr(Limits, 'minutes') and Limits.dollars == 25 and Limits.turns == 400
# WEB-13: the engine ends itself (the design time, the last pictures, the upload) before the workflow cuts it off
assert 0 <= longest["timeout-minutes"] * 60 - (D.LIMIT_SECONDS + D.PICTURES_SECONDS + D.UPLOAD_SECONDS) <= 15 * 60
assert longest["timeout-minutes"] * 60 < job["timeout-minutes"] * 60 - sum(waits)
assert "ENGINE_STARTED_AT=$(date +%s)" in job["steps"][0]["run"]  # the clock begins before the install
assert longest["env"]["TRIPO_CACHE"] == "off"  # a customer's mesh never goes to the public cache
assert longest["env"]["JOB_RENDER_VISION"] == "anthropic"  # JUDGE-09
# JB-07: with the agent on, the runner has its sandbox before the stage runs, and lets it have the memory it asks for
steps = job["steps"]
walls = next(s for s in steps if "bubblewrap" in s.get("run", ""))
assert steps.index(walls) < steps.index(longest) and "ENGINE_AGENT_BUILD == 'on'" in walls["if"], walls
from jeweller import workshop  # noqa: E402
assert f'= on ]; then ulimit -v {workshop.MEMORY_GB * 2**20};' in longest["run"], longest["run"]
# and the sandbox is tried, with Blender, under that limit, after it is installed and before the paid stage
tried = next(s for s in steps if "-m jeweller.workshop blender" in s.get("run", ""))
assert steps.index(walls) < steps.index(tried) < steps.index(longest) and tried["if"] == walls["if"], tried
assert f'ulimit -v {workshop.MEMORY_GB * 2**20}' in tried["run"], tried["run"]

APP.server.shutdown()
print("test_contract: all checks passed")
