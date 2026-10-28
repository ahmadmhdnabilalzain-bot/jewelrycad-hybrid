"""The Replicate render benchmark's API steps (.github/workflows/replicate_render.yml). Token: $REPLICATE_API_TOKEN.

    python render/replicate/bench.py owner                    → the token's account name (stdout)
    python render/replicate/bench.py ensure-model             → creates <owner>/jewelrycad-render (private, L40S) once
    python render/replicate/bench.py run --bundle B --out DIR → ONE prediction on the model's latest version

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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("owner")
    sub.add_parser("ensure-model")
    r = sub.add_parser("run")
    r.add_argument("--bundle", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--timeout", type=float, default=RM.TIMEOUT_S)
    r.add_argument("--model", help="owner/name[:version] (default: <account>/jewelrycad-render, latest version)")
    a = ap.parse_args(argv)
    c = RM.Replicate()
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
