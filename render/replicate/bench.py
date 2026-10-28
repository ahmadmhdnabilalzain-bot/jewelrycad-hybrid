"""The Replicate render benchmark's API steps (.github/workflows/replicate_render.yml). Token: $REPLICATE_API_TOKEN.

    python render/replicate/bench.py owner                    → the token's account name (stdout)
    python render/replicate/bench.py model                    → read-only: the model's visibility, hardware, latest version
    python render/replicate/bench.py ensure-model             → creates <owner>/jewelrycad-render (private, L40S) once
    python render/replicate/bench.py run --bundle B --out DIR → ONE prediction on the model's latest version
    python render/replicate/bench.py push-check --verified ID.json --pushed IMAGE
                                                              → the pushed image is the verified one (its layers) and
                                                                Replicate's newest version is that push; prints the version
    python render/replicate/bench.py estimate --out cost.json  → the paid run's cost estimate (no API call)

`run` creates exactly one prediction and never retries it; past --timeout (30 min) it is cancelled. DIR gets
prediction.json (id, status, metrics: predict_time, total_time; cost when the API reports one, else a list-price
estimate), timing.json and renders/ (the result zip unpacked: the images at render_job's paths).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # render/
import remote as RM  # noqa: E402

HARDWARE = "gpu-l40s"
# Replicate's public list price for the L40S (USD per second), for the estimate only: what is billed is on the
# account's dashboard (a private model is also billed for its boot/setup time)
L40S_USD_PER_S = 0.000975
LOG_TAIL = 150  # lines of a failed prediction's logs printed to the job log (the artifact keeps them all)
# the H6 proof set as measured on run 6 (40676165086, prediction x1ds1z03m9rmt0d1g8sv9zr394): predict 170.9 s, total
# 234.8 s (the difference is queue + boot/setup, which a private model is billed for); idle after the run is billed
# too and its timeout is not published ("a few minutes": render/replicate/README.md), budgeted at IDLE_BUDGET_S
MEASURED = {"predict_s": 170.9, "total_s": 234.8, "run": 40676165086}
IDLE_BUDGET_S = 300


def ensure_model(c: RM.Replicate, owner: str) -> dict:
    r = c.s.get(f"{c.api}/models/{owner}/{RM.MODEL_NAME}", headers=c._h(), timeout=60)
    if r.status_code == 200:
        m = r.json()
        print(f"model {owner}/{RM.MODEL_NAME} exists ({m.get('visibility')})")
        return m
    if r.status_code != 404:
        raise RM.ReplicateError(f"model lookup: HTTP {r.status_code} {str(r.text)[:300]}")
    body = {"owner": owner, "name": RM.MODEL_NAME, "visibility": "private", "hardware": HARDWARE,
            "description": "JewelryCAD Hybrid: Blender/Cycles catalogue renders (engine/render.py render_job) on GPU"}
    m = c._json(c.s.post(f"{c.api}/models", headers=c._h(**{"Content-Type": "application/json"}), json=body,
                         timeout=60), "create model")
    print(f"created model {owner}/{RM.MODEL_NAME} (private, {HARDWARE})")
    return m


def run(c: RM.Replicate, bundle: Path, out: Path, timeout: float, model: str | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    version = c.version(model)
    url = c.upload(bundle)
    pred = c.predict(version, {"bundle": url})  # the one paid call
    print(f"prediction {pred.get('id')} on version {version}", flush=True)
    rec = {"version": version}
    try:
        pred = c.wait(pred, timeout=timeout)
    except RM.ReplicateError as e:
        rec["error"] = str(e)
    for k in ("id", "status", "error", "metrics", "logs", "created_at", "started_at", "completed_at"):
        if pred.get(k) is not None:
            rec[k] = pred[k]
    m = pred.get("metrics") or {}
    if m.get("predict_time") is not None and "cost" not in m:
        rec["cost_estimate_usd"] = {"predict_time_x_list_price": round(m["predict_time"] * L40S_USD_PER_S, 3),
                                    "usd_per_s": L40S_USD_PER_S, "note": "list price; boot/setup time not included"}
    if pred.get("status") == "succeeded":
        urls = RM.outputs(pred)
        zname = next(n for n in urls if n.endswith(".zip"))
        with tempfile.TemporaryDirectory() as td:
            result, timing = RM.unpack_results(c.download(urls[zname], Path(td) / zname), out / "renders")
        (out / "timing.json").write_text(json.dumps(timing, indent=1))
        rec["result"] = result
    (out / "prediction.json").write_text(json.dumps(rec, indent=1, default=str))
    return rec


def estimate() -> dict:
    """The paid run's cost: active (predict) + setup (total - predict, upper bound: includes queueing) + idle budget,
    at the L40S list price. Billed amounts are on the account's dashboard."""
    setup = MEASURED["total_s"] - MEASURED["predict_s"]
    parts = {"predict_s": MEASURED["predict_s"], "setup_s_upper": round(setup, 1), "idle_s_budget": IDLE_BUDGET_S}
    usd = {k.replace("_s", "_usd").replace("_upper", "").replace("_budget", ""): round(v * L40S_USD_PER_S, 3)
           for k, v in parts.items()}
    return {**parts, **usd, "total_usd_upper": round(sum(usd.values()), 3), "usd_per_s": L40S_USD_PER_S,
            "basis": f"run {MEASURED['run']} (H6 proof set) at the gpu-l40s list price; README.md for the rules"}


def push_check(c: RM.Replicate, owner: str, verified: dict, pushed: str) -> str:
    """The image cog push just sent is the verified one, and the model's newest version is that push. Returns the
    version id (the pushed manifest digest) for `run --model owner/name:version`; raises otherwise, before any
    prediction exists."""
    import subprocess
    d = json.loads(subprocess.run(["docker", "image", "inspect", pushed], capture_output=True, text=True,
                                  check=True).stdout)[0]
    layers, vlayers = d["RootFS"]["Layers"], verified["layers"]
    if layers != vlayers:
        raise RM.ReplicateError(f"pushed image {pushed} is not the verified one: {len(layers)} layers vs "
                                f"{len(vlayers)}, first differing at {next((i for i, (a, b) in enumerate(zip(layers, vlayers)) if a != b), min(len(layers), len(vlayers)))}")
    digests = [r.split("@sha256:", 1)[1] for r in d.get("RepoDigests", []) if r.startswith("r8.im/") and "@sha256:" in r]
    if not digests:
        raise RM.ReplicateError(f"pushed image {pushed} has no r8.im digest: {d.get('RepoDigests')}")
    latest = (c._json(c.s.get(f"{c.api}/models/{owner}/{RM.MODEL_NAME}", headers=c._h(), timeout=60), "model")
              .get("latest_version") or {}).get("id")
    if latest not in digests:
        raise RM.ReplicateError(f"the model's newest version {latest} is not the pushed image {digests}")
    print(f"pushed = verified: same {len(layers)} layers (image id {d['Id']}, verified {verified['id']}); "
          f"version {latest}")
    return latest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("owner")
    sub.add_parser("model")
    sub.add_parser("ensure-model")
    r = sub.add_parser("run")
    r.add_argument("--bundle", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--timeout", type=float, default=RM.TIMEOUT_S)
    r.add_argument("--model", help="owner/name[:version] (default: <account>/jewelrycad-render, latest version)")
    pc = sub.add_parser("push-check")
    pc.add_argument("--verified", required=True, help="verify.py's image identity JSON (report.json's image)")
    pc.add_argument("--pushed", required=True, help="the local tag cog push sent, r8.im/<owner>/jewelrycad-render")
    e = sub.add_parser("estimate")
    e.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "estimate":
        est = estimate()
        Path(a.out).write_text(json.dumps(est, indent=1))
        print(json.dumps(est))
        return
    c = RM.Replicate()
    if a.cmd == "push-check":
        v = json.loads(Path(a.verified).read_text())
        print(push_check(c, c.account(), v.get("image", v), a.pushed))
        return
    if a.cmd == "model":  # GET only (verify mode creates nothing)
        owner = c.account()
        r = c.s.get(f"{c.api}/models/{owner}/{RM.MODEL_NAME}", headers=c._h(), timeout=60)
        m = r.json() if r.status_code == 200 else {}
        print(json.dumps({"model": f"{owner}/{RM.MODEL_NAME}", "http": r.status_code,
                          "visibility": m.get("visibility"), "hardware": m.get("hardware"),
                          "latest_version": (m.get("latest_version") or {}).get("id")}))
        return
    if a.cmd == "owner":
        print(c.account())
    elif a.cmd == "ensure-model":
        ensure_model(c, c.account())
    else:
        rec = run(c, Path(a.bundle), Path(a.out), a.timeout, a.model)
        print(json.dumps({k: rec.get(k) for k in ("id", "status", "error", "metrics", "cost_estimate_usd")}, indent=1))
        t = json.loads((Path(a.out) / "timing.json").read_text()) if (Path(a.out) / "timing.json").exists() else {}
        if t:  # the job log is readable where the artifact is not
            print(json.dumps({k: t.get(k) for k in ("device", "compute", "gpu", "bpy", "wall_s", "render_s",
                                                    "seconds_per_view")}, indent=1))
            print(json.dumps({p["pass"]: p.get("cycles") for p in t.get("passes", [])}))
            print("fallbacks:", (t.get("cycles_device") or {}).get("fallbacks"))
        if rec.get("status") != "succeeded":
            logs = (rec.get("logs") or "").splitlines()
            print(f"--- prediction logs (last {min(LOG_TAIL, len(logs))} of {len(logs)} lines) ---")
            print("\n".join(logs[-LOG_TAIL:]))
            sys.exit(1)


if __name__ == "__main__":
    main()
