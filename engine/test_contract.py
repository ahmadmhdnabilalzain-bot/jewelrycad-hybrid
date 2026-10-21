"""Self-check for contract.py (web/ENGINE_CONTRACT.md, engine side). Offline and with no Tripo credits: a local HTTP
server stands in for the web app (photo download + callback target), the reader replays a recorded reading, the
photo gate runs for real on synthetic photos (classical mask), and the build's guarded job is a fake that writes a
delivered (or escalated) job folder the way retry.guarded_job does.

usage: cd engine && uv run python test_contract.py
"""
import base64
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

os.environ["JEWELRY_MODELS"] = tempfile.mkdtemp()  # empty: never download a model here
os.environ.pop("ANTHROPIC_API_KEY", None)
sys.path.insert(0, str(Path(__file__).parent))
import contract as C  # noqa: E402

TMP = Path(tempfile.mkdtemp())
SECRET = "test-secret"
H, W = 900, 1200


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


ring_photo().save(TMP / "ring.png")
ring_photo(blur=9.0).save(TMP / "blurry.png")


class App:
    """The web app's side: serves files, receives callbacks, ignores stale attempts (contract §2)."""
    current_attempt = {}  # (job_id, stage) → attempt the app is waiting for
    received = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        p = TMP / self.path.lstrip("/")
        if not p.is_file():
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(p.read_bytes())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("Authorization") != f"Bearer {SECRET}":
            self.send_response(401)
            self.end_headers()
            return
        cur = App.current_attempt.get((body["job_id"], body["stage"]), body["attempt"])
        stale = body["attempt"] != cur
        App.received.append({**body, "_ignored": stale})
        out = {"ok": True, **({"ignored": "stale attempt"} if stale else {})}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(out).encode())


srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
CB = f"{BASE}/callback"


def run(job_id, stage, photo, params, **kw):
    App.received.clear()
    r = C.run_stage(job_id, stage, f"{BASE}/{photo}", json.dumps(params), CB, TMP / f"work-{job_id}-{stage}",
                    secret=SECRET, publisher=C.InlinePublisher(), **kw)
    got = [b for b in App.received if b["job_id"] == job_id]
    terminal = [b for b in got if b["status"] in C.TERMINAL]
    assert len(terminal) == 1, (job_id, [b["status"] for b in got])  # exactly one terminal callback
    assert got[-1] is terminal[0], "the terminal callback is the last one"
    for b in got:
        assert b["stage"] == stage and b["attempt"] == params.get("attempt", 1), b  # echoed on every callback
        if b["status"] == "running":
            assert isinstance(b["step"], str) and 0 < len(b["step"]) <= 140, b
    return r, got, terminal[0]


RING = {"kind": "ring", "system": "EU", "value": "56", "inner_diameter_mm": 17.83, "us_size": 7.75}

# 1. analyze: the §3 result shape, from a recorded reading (development: no Anthropic key, ledger #35)
r, got, t = run("j-analyze", "analyze", "ring.png", {"stage": "analyze", "attempt": 1, "piece_type": "auto",
                                                     "size": RING, "karat": "18k", "spec_key": "rg154"},
                gate_method="classical")
assert r["error"] is None, r["error"]
assert t["status"] == "done", t
res = t["result"]
for k in ("piece_type", "summary", "has_stones", "stone_options", "weights", "needs_size"):
    assert k in res, k
assert res["piece_type"] == "ring" and res["needs_size"] is True and res["has_stones"] is True, res
assert res["summary"].startswith("A rose gold ring") and res["summary"].endswith(".") and len(res["summary"]) < 300, \
    res["summary"]
assert res["stone_options"], "a stone design gets stone options"
for o in res["stone_options"]:
    for k in ("stone_type", "name", "recommended", "price_tier", "pros", "cons"):
        assert k in o, (k, o.get("stone_type"))
    assert set(o["price_tier"]) <= {"$"}, o["price_tier"]
assert sum(bool(o["recommended"]) for o in res["stone_options"]) >= 1
assert set(res["weights"]) == {"18k", "21k", "22k", "14k"}, res["weights"].keys()
for k, v in res["weights"].items():
    for q in ("recommended", "lightest"):
        assert v[q]["lo"] <= v[q]["g"] <= v[q]["hi"] and v[q]["g"] > 0, (k, q, v[q])
assert res["weights"]["22k"]["recommended"]["g"] > res["weights"]["14k"]["recommended"]["g"]  # denser gold
assert any(b["status"] == "running" for b in got)
assert "files" not in t
print("analyze:", res["summary"], "|", [o["stone_type"] for o in res["stone_options"]][:4],
      "| 18k", res["weights"]["18k"]["recommended"])

# 2. a blurred photo: the one allowed decline, needs_attention with photo = true, no files, no reading spent
r, got, t = run("j-blur", "analyze", "blurry.png", {"stage": "analyze", "attempt": 1, "size": RING,
                                                    "spec_key": "rg154"}, gate_method="classical")
assert t["status"] == "needs_attention", t
na = t["result"]["needs_attention"]
assert na["photo"] is True and na["reasons"] and t["message"], t
assert "files" not in t and not any(b.get("step") == C.STEP_PLAIN["understand"] for b in got)
print("blurred photo:", t["message"])


# 3. build: a fake guarded job (the retry.guarded_job signature) that writes the delivered folder
def fake_guard(status):
    def guard(photo, size, karat, weight_version, stone_type, job_dir, *, glb=None, vision=None, vision_key=None,
              max_tripo_calls=3, **kw):
        assert Path(photo).exists() and size == {"id_mm": 17.83} and karat == 21, (photo, size, karat)
        assert weight_version == "lightest" and stone_type == "moissanite" and max_tripo_calls == 0
        assert kw.get("design") == "design", kw  # deliverables are design_*, never named after the download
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
        for i in range(1, 7):
            Image.new("RGB", (64, 64), (200, 160, 60)).save(d / "renders" / f"render_{i:02d}.png")
        (d / "design_metal.stl").write_bytes(b"solid x\nendsolid x\n")
        (d / "design.3dm").write_bytes(b"3dm")
        (d / "design_spec.pdf").write_bytes(b"%PDF-1.4")
        rep["output"] = {"renders": [f"renders/render_{i:02d}.png" for i in range(1, 7)],
                         "files": {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "design_spec.pdf",
                                   "previews": ["previews/front.png"]},
                         "grams": {k: {"recommended": g, "lightest": round(g * 0.8, 2)}
                                   for k, g in (("18k", 5.43), ("21k", 5.9), ("22k", 6.1), ("14k", 4.6))},
                         "castability": "pass"}
        (d / "job_report.json").write_text(json.dumps(rep))
        return {"status": "delivered", "delivered_attempt": 0,
                "attempts": [{"attempt": 0, "verify": {"passed": True, "failing": [], "checks": {
                    "castability": {"status": "pass", "reason": ""},
                    "weight": {"status": "warn", "reason": "lightest is 2 % above the estimate"}}}}]}
    return guard


BUILD = {"stage": "build", "attempt": 3, "piece_type": "ring", "size": RING, "karat": "21k",
         "weight_version": "lightest", "stone_type": "moissanite", "variation": None,
         "change_requests": ["Make the band a little thinner"], "max_tripo_calls": 0}
App.current_attempt[("j-build", "build")] = 3
r, got, t = run("j-build", "build", "ring.png", BUILD, guard=fake_guard("delivered"), vision=object())
assert r["error"] is None, r["error"]
assert t["status"] == "done" and t["attempt"] == 3 and not t.get("_ignored"), t
res = t["result"]
names = {f["name"] for f in t["files"]}
assert len(res["renders"]) == 6 and res["renders"][0] == "render_01.png", res["renders"]
assert set(res["renders"]) | set(res["deliverables"].values()) <= names, (res, names)
assert res["deliverables"] == {"stl": "design_metal.stl", "3dm": "design.3dm", "pdf": "design_spec.pdf"}
assert "job_report.json" in names and "job_report.json" not in res["deliverables"].values(), names  # #133
assert res["weights"]["18k"] == {"recommended": {"g": 5.43}, "lightest": {"g": 4.34}}, res["weights"]["18k"]
assert res["checks"]["castable"] is True and any("weight" in n for n in res["checks"]["notes"])
assert any("thinner" in n for n in res["checks"]["notes"]), "change requests are carried into the notes"
for f in t["files"]:
    assert C.NAME_RE.search(f["name"]) is None and base64.b64decode(f["data_base64"]), f["name"]
steps = [b["step"] for b in got if b["status"] == "running"]
assert C.STEP_PLAIN["export"] in steps, steps  # the step watcher reports the pipeline's own steps
print("build done:", len(t["files"]), "files,", len(steps), "running callbacks, last step:", steps[-1])

# 4. an escalated build: `finalizing`, no files, never charged (ledger #50)
r, got, t = run("j-final", "build", "ring.png", BUILD, guard=fake_guard("escalated"), vision=object())
assert t["status"] == "finalizing" and "files" not in t, t
assert t["result"]["finalizing"] == {"eta_minutes": 300, "attempts": 9}, t["result"]
assert "being finalized" in t["message"]

# 5. a stale attempt: the order moved on to attempt 4, so the app ignores attempt 3's callbacks; the engine still
#    echoes 3 on every one (run() asserts that) and sends exactly one terminal
App.current_attempt[("j-build", "build")] = 4
r, got, t = run("j-build", "build", "ring.png", BUILD, guard=fake_guard("delivered"), vision=object())
assert all(b["_ignored"] and b["attempt"] == 3 for b in got), [(b["attempt"], b["_ignored"]) for b in got]
assert all(x["http"] == 200 for x in r["log"]), r["log"]

# 6. a crash is `failed` with a plain message, still exactly one terminal; a bad stage too
def boom(*a, **k):
    raise MemoryError("manifold out of memory")


r, got, t = run("j-crash", "build", "ring.png", BUILD, guard=boom, vision=object())
assert t["status"] == "failed" and t["message"] == C.FAILED_MESSAGE and "MemoryError" in r["error"], (t, r["error"])
assert "Traceback" not in t["message"] and "manifold" not in t["message"]
r, got, t = run("j-badstage", "render", "ring.png", {"attempt": 1})
assert t["status"] == "failed", t

# 6b. variations: variations.run_job's result through variations.to_contract (the run itself is a fake: concept
#     images are Tripo image edits, paid; variations.py has its own self-check)
def fake_variations(job, client=None):
    assert job["spec"]["piece"]["type"] == "ring.fashion.motif" and job["request"] == "emerald stones", job
    out = Path(job["out_dir"])
    out.mkdir(parents=True, exist_ok=True)
    vs = []
    for i, (attr, title) in enumerate((("metal_colour", "Yellow gold"), ("stone_colour", "Emerald stones"),
                                       ("engraving", "Engraved band")), 1):
        img = out / f"v{i}.png"
        Image.new("RGB", (64, 64), (40 * i, 120, 60)).save(img)
        vs.append({"id": f"v{i}", "attribute": attr, "title": title, "change": f"{title.lower()} instead",
                   "image": str(img) if i < 3 else None})
    return {"stage": "variations", "variations": vs}


r, got, t = run("j-var", "variations", "ring.png", {"stage": "variations", "attempt": 2, "spec_key": "rg154",
                                                    "change_requests": ["emerald stones"]}, vrun=fake_variations)
assert t["status"] == "done", (t, r["error"])
vs = t["result"]["variations"]
assert [v["id"] for v in vs] == ["v1", "v2"] and all(v["description"].endswith(".") for v in vs), vs  # no image: left out
assert {v["image"] for v in vs} == {f["name"] for f in t["files"]} == {"variation_v1.png", "variation_v2.png"}

# 7. contract plumbing: sizes, names, the bearer secret, the 4 MB body cap
assert C.size_of({"size": RING}) == {"id_mm": 17.83}
assert C.size_of({"size": {"kind": "ring", "system": "US", "value": "7"}}) == {"us": 7.0}
assert C.size_of({"size": {"kind": "length", "value": 18, "unit": "cm", "length_mm": 180}}) == {"length_mm": 180.0}
assert C.size_of({"size": {"kind": "length", "value": 7, "unit": "in"}}) == {"length_mm": 7 * 25.4}
assert C.size_of({"size": {"kind": "none"}}) is None and C.size_of({}) is None
assert C.karat_of({"karat": "22k"}) == "22k" and C.karat_of({}) == "18k"
try:
    C.karat_of({"karat": "9k"})
    raise AssertionError("9k is not offered")
except ValueError:
    pass
assert C.safe_name("my render (1).png") == "my_render__1_.png" and len(C.safe_name("a" * 300 + ".png")) == 120
assert C.safe_name("a" * 300 + ".png").endswith(".png")
cb = C.Callbacks(CB, "j-x", "build", 1, secret="wrong")
cb.running("x")
assert cb.log[-1]["http"] == 401, cb.log
cb = C.Callbacks(CB, "j-x", "build", 1, secret=SECRET)
try:
    cb.send("done", result={"blob": "x" * (C.MAX_BODY + 1)})
    raise AssertionError("a body over 4 MB is refused")
except ValueError:
    pass
print("contract plumbing ok")

srv.shutdown()
print("test_contract: all checks passed")
