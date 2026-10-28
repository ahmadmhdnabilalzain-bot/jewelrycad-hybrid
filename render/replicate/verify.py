"""The $0 proof of the exact Cog image before anything on Replicate is billed (.github/workflows/replicate_render.yml,
mode verify; render/replicate/VERIFY.md says what each check catches).

    python render/replicate/verify.py tiny --bundle B.zip --out tiny.zip
        the paid bundle's own mesh, stones, views, options and final hero, at the TINY presets
    python render/replicate/verify.py container --image jewelrycad-render:verify --bundle tiny.zip --out DIR
        runs THAT image on this machine's CPU (docker run, Cog's coglet HTTP server, JEWELRY_CYCLES_DEVICE=CPU),
        waits for its setup (the bpy self-check), POSTs one prediction with the tiny bundle and saves what it returns
        (--url http://127.0.0.1:PORT instead of --image: a coglet server already running, for local tests)
    python render/replicate/verify.py local --bundle tiny.zip --out DIR
        renders the same bundle with render_bundle.run outside Docker (this checkout's renderer)
    python render/replicate/verify.py report --bundle tiny.zip --container DIR --local DIR --out DIR [--image TAG]
        checks both trees (every expected view, its pixel size, timing.json), compares them view by view
        (mean |diff| and SSIM within TOLERANCE), writes report.json, report.md and side-by-side images; exit 1 on fail

The tiny bundle is make_bundle.py --tiny: the real sample's mesh, stones, views, options and final hero, at the
TINY presets, so the scene is the paid run's scene at a few samples.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "render"), str(ROOT / "engine"), str(HERE)]

from make_bundle import TINY  # noqa: E402  (the tiny presets: long side px and Cycles samples)
# the container (Cog image, CPU) against this checkout's renderer (CPU), same bundle, same bpy and seed: identical up
# to floating-point differences between the two builds of the Python stack
TOLERANCE = {"mean_abs_diff_255": 2.0, "ssim_min": 0.98}
PORT = 5055
SETUP_TIMEOUT_S = 900
PREDICT_TIMEOUT_S = 3600


def _get(url: str, timeout: float = 10) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def _post(url: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def image_identity(image: str) -> dict:
    """The local image's config id and its filesystem layers (what a push must reproduce)."""
    out = subprocess.run(["docker", "image", "inspect", image], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)[0]
    return {"image": image, "id": d["Id"], "layers": d["RootFS"]["Layers"], "repo_digests": d.get("RepoDigests", []),
            "size_bytes": d.get("Size")}


def wait_ready(base: str, timeout: float = SETUP_TIMEOUT_S) -> dict:
    """Poll Cog's /health-check until setup ends; returns the last health document."""
    t0, last = time.time(), {}
    while time.time() - t0 < timeout:
        try:
            last = _get(f"{base}/health-check")
            if last.get("status") in ("READY", "SETUP_FAILED", "DEFUNCT"):
                return last
        except (urllib.error.URLError, ConnectionError, OSError, json.JSONDecodeError):
            pass
        time.sleep(3)
    return {**last, "status": last.get("status") or "TIMEOUT"}


def save_outputs(pred: dict, out: Path) -> list[str]:
    """The prediction's outputs (data URIs when the server has no upload URL) as files; renders.zip unpacked."""
    import remote
    names = []
    for o in pred.get("output") or []:
        m = re.match(r"data:([^;,]+)(;base64)?,(.*)", o, re.S)
        if not m:
            continue
        data = base64.b64decode(m.group(3)) if m.group(2) else m.group(3).encode()
        name = "renders.zip" if "zip" in m.group(1) else "timing.json"
        (out / name).write_bytes(data)
        names.append(name)
    if (out / "renders.zip").exists():
        remote.unpack_results(out / "renders.zip", out / "renders")
    return names


def container(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cid = None
    base = a.url
    rec = {"image": a.image, "url": a.url}
    try:
        if a.image:
            rec["identity"] = image_identity(a.image)
            cid = subprocess.run(["docker", "run", "-d", "-p", f"127.0.0.1:{a.port}:5000",
                                  "-e", "JEWELRY_CYCLES_DEVICE=CPU", a.image],
                                 capture_output=True, text=True, check=True).stdout.strip()
            rec["container"] = cid
            base = f"http://127.0.0.1:{a.port}"
        health = wait_ready(base)
        rec["health"] = health
        setup_logs = (health.get("setup") or {}).get("logs") or ""
        rec["setup_status"] = health.get("status")
        print(f"[verify] setup {health.get('status')}\n{setup_logs[-4000:]}", flush=True)
        if health.get("status") != "READY":
            return 1
        b64 = base64.b64encode(Path(a.bundle).read_bytes()).decode()
        t = time.time()
        pred = _post(f"{base}/predictions", {"input": {"bundle": f"data:application/zip;base64,{b64}"}},
                     timeout=PREDICT_TIMEOUT_S)
        rec["predict_wall_s"] = round(time.time() - t, 1)
        rec["status"] = pred.get("status")
        rec["error"] = pred.get("error")
        rec["logs_tail"] = "\n".join((pred.get("logs") or "").splitlines()[-150:])
        rec["outputs"] = save_outputs(pred, out)
        print(f"[verify] prediction {pred.get('status')} in {rec['predict_wall_s']} s: {rec['outputs']}"
              f"{' ' + str(pred.get('error')) if pred.get('error') else ''}", flush=True)
        return 0 if pred.get("status") == "succeeded" else 1
    finally:
        if cid:
            logs = subprocess.run(["docker", "logs", cid], capture_output=True, text=True)
            (out / "container.log").write_text(logs.stdout + logs.stderr)
            subprocess.run(["docker", "rm", "-f", cid], capture_output=True)
        (out / "container.json").write_text(json.dumps(rec, indent=1, default=str))


def tiny(a) -> int:
    """The verify bundle from the paid one: everything kept, the presets overridden with TINY."""
    import remote
    with tempfile.TemporaryDirectory() as td:
        mesh, stones, spec = remote.read_bundle(a.bundle, td)
        if spec.get("render_job") is not None:
            raise SystemExit("verify takes a proof bundle (make_bundle.py); this one is a render_job bundle")
        remote.make_bundle(a.out, mesh, stones, proof=spec["proof"], presets=TINY)
    print(json.dumps({"tiny": a.out, "faces": len(mesh.faces), "stones": len(stones), "presets": TINY}))
    return 0


def local(a) -> int:
    import remote
    import render_bundle
    out = Path(a.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    z, tj = render_bundle.run(a.bundle, out / "work")
    shutil.copyfile(tj, out / "timing.json")
    remote.unpack_results(z, out / "renders")
    return 0


# ---------------------------------------------------------------------------------------------------------
# Checks and comparison
# ---------------------------------------------------------------------------------------------------------

def expected_views(spec: dict) -> dict:
    """{(dir, option): ([views], long side px)} the bundle must produce, from its own job.json."""
    pf = spec.get("proof") or {}
    presets = spec.get("presets") or {}
    import render as R
    size = lambda p: int((presets.get(p) or {}).get("size") or R.PRESETS[p]["size"])  # noqa: E731
    pre = pf.get("preview") or {}
    views = list(pre.get("views") or ("hero", "front", "top"))
    want = {("proof_preview", o): (views, size("preview")) for o in (pre.get("options") or R.OPTIONS)}
    if pf.get("final_hero"):
        want[("proof_final", "with_stones")] = (["hero"], size("final"))
    return want


def check_tree(root: Path, spec: dict) -> tuple[list[str], dict]:
    """Every expected view present at its size, and timing.json complete. Returns (problems, {key: png path})."""
    from PIL import Image
    problems, pngs = [], {}
    for (d, opt), (views, side) in expected_views(spec).items():
        rep_f = root / "renders" / d / opt / "render_report.json"
        if not rep_f.exists():
            problems.append(f"missing {d}/{opt}/render_report.json")
            continue
        rep = json.loads(rep_f.read_text())
        got = {v["view"]: v for v in rep.get("views", [])}
        for v in views:
            if v not in got:
                problems.append(f"{d}/{opt}: view {v} not rendered")
                continue
            png = rep_f.parent / got[v]["png"]
            if not png.exists():
                problems.append(f"{d}/{opt}/{got[v]['png']} missing")
                continue
            w, h = Image.open(png).size
            if max(w, h) != side:
                problems.append(f"{d}/{opt}/{png.name}: {w}x{h}, long side {max(w, h)} != {side}")
            pngs[f"{d}/{opt}/{v}"] = png
    tj = root / "timing.json"
    if not tj.exists():
        problems.append("timing.json missing")
    else:
        t = json.loads(tj.read_text())
        for k in ("device", "bpy", "wall_s", "render_s", "seconds_per_view", "passes"):
            if t.get(k) in (None, "", {}, []):
                problems.append(f"timing.json: {k} empty")
        n = sum(len(v) for v, _ in expected_views(spec).values())
        if len(t.get("seconds_per_view") or {}) < n:
            problems.append(f"timing.json: {len(t.get('seconds_per_view') or {})} views timed, {n} expected")
    return problems, pngs


def compare(a: Path, b: Path) -> dict:
    import numpy as np
    from PIL import Image
    from skimage.metrics import structural_similarity
    x = np.asarray(Image.open(a).convert("RGB"), np.float64)
    y = np.asarray(Image.open(b).convert("RGB"), np.float64)
    if x.shape != y.shape:
        return {"shape": [list(x.shape), list(y.shape)], "pass": False}
    mad = float(np.abs(x - y).mean())
    ssim = float(structural_similarity(x, y, channel_axis=2, data_range=255.0))
    ok = mad <= TOLERANCE["mean_abs_diff_255"] and ssim >= TOLERANCE["ssim_min"]
    return {"mean_abs_diff_255": round(mad, 4), "max_abs_diff_255": int(np.abs(x - y).max()), "ssim": round(ssim, 5),
            "pass": ok}


def side_by_side(a: Path, b: Path, out: Path, label: str) -> Path:
    """container | local | |diff| x8, one strip per view."""
    import numpy as np
    from PIL import Image, ImageDraw
    x, y = Image.open(a).convert("RGB"), Image.open(b).convert("RGB").resize(Image.open(a).size)
    d = np.clip(np.abs(np.asarray(x, np.int16) - np.asarray(y, np.int16)) * 8, 0, 255).astype(np.uint8)
    w, h = x.size
    im = Image.new("RGB", (w * 3, h + 18), "white")
    for i, p in enumerate((x, y, Image.fromarray(d))):
        im.paste(p, (i * w, 18))
    ImageDraw.Draw(im).text((4, 3), f"{label}: container | local | |diff| x8", fill="black")
    im.save(out)
    return out


def report(a) -> int:
    import remote
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        _, _, spec = remote.read_bundle(a.bundle, td)
    cdir, ldir = Path(a.container), Path(a.local)
    crec = json.loads((cdir / "container.json").read_text()) if (cdir / "container.json").exists() else {}
    cprob, cpng = check_tree(cdir, spec)
    lprob, lpng = check_tree(ldir, spec)
    import render_bundle
    setup_logs = ((crec.get("health") or {}).get("setup") or {}).get("logs") or ""
    clog = (cdir / "container.log").read_text(errors="replace") if (cdir / "container.log").exists() else ""
    if a.server_log:
        clog += Path(a.server_log).read_text(errors="replace")
    self_check = [ln for ln in (setup_logs + "\n" + clog).splitlines() if "self-check" in ln]
    checks = {
        "container_setup_ready": crec.get("setup_status") == "READY",
        "self_check_bpy_imports": any(render_bundle.SELF_CHECK_PASSED in ln for ln in self_check),
        "container_prediction_succeeded": crec.get("status") == "succeeded",
        "container_tree_complete": not cprob,
        "local_tree_complete": not lprob,
    }
    views, sbs = {}, []
    (out / "side_by_side").mkdir(exist_ok=True)
    for k in sorted(set(cpng) | set(lpng)):
        if k in cpng and k in lpng:
            views[k] = compare(cpng[k], lpng[k])
            sbs.append(side_by_side(cpng[k], lpng[k], out / "side_by_side" / (k.replace("/", "__") + ".png"), k).name)
        else:
            views[k] = {"pass": False, "missing_in": "container" if k not in cpng else "local"}
    checks["views_match_within_tolerance"] = bool(views) and all(v["pass"] for v in views.values())
    ident = crec.get("identity") or (image_identity(a.image) if a.image else {})
    ctiming = json.loads((cdir / "timing.json").read_text()) if (cdir / "timing.json").exists() else {}
    rep = {"passed": all(checks.values()), "checks": checks, "tolerance": TOLERANCE, "tiny_presets": TINY,
           "problems": {"container": cprob, "local": lprob}, "views": views, "image": ident,
           "container": {k: crec.get(k) for k in ("status", "error", "predict_wall_s", "setup_status")},
           "container_timing": {k: ctiming.get(k) for k in ("device", "bpy", "wall_s", "render_s",
                                                             "seconds_per_view")},
           "self_check": self_check[-20:], "side_by_side": sbs}
    if a.cost:
        rep["paid_cost_estimate"] = json.loads(Path(a.cost).read_text())
    (out / "report.json").write_text(json.dumps(rep, indent=1, default=str))
    md = [f"## Replicate render verify ($0): {'PASSED' if rep['passed'] else 'FAILED'}", "",
          f"image `{ident.get('image')}` id `{ident.get('id')}` ({len(ident.get('layers') or [])} layers)", "",
          "| check | ok |", "|---|---|"] + [f"| {k} | {'yes' if v else '**no**'} |" for k, v in checks.items()]
    md += ["", f"tolerance: mean |diff| <= {TOLERANCE['mean_abs_diff_255']}/255 and SSIM >= {TOLERANCE['ssim_min']}",
           "", "| view | mean abs diff /255 | max | SSIM | ok |", "|---|---|---|---|---|"]
    md += [f"| {k} | {v.get('mean_abs_diff_255')} | {v.get('max_abs_diff_255')} | {v.get('ssim')} | "
           f"{'yes' if v['pass'] else '**no**'} |" for k, v in views.items()]
    if cprob or lprob:
        md += ["", "problems: " + "; ".join(cprob + lprob)]
    if rep.get("paid_cost_estimate"):
        md += ["", "paid run estimate: " + json.dumps(rep["paid_cost_estimate"])]
    (out / "report.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 0 if rep["passed"] else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("container")
    c.add_argument("--image")
    c.add_argument("--url")
    c.add_argument("--port", type=int, default=PORT)
    c.add_argument("--bundle", required=True)
    c.add_argument("--out", required=True)
    ti = sub.add_parser("tiny")
    ti.add_argument("--bundle", required=True)
    ti.add_argument("--out", required=True)
    lo = sub.add_parser("local")
    lo.add_argument("--bundle", required=True)
    lo.add_argument("--out", required=True)
    r = sub.add_parser("report")
    r.add_argument("--bundle", required=True)
    r.add_argument("--container", required=True)
    r.add_argument("--local", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--image")
    r.add_argument("--cost", help="JSON file: the paid run's cost estimate (bench.py estimate)")
    r.add_argument("--server-log", help="with container --url: the coglet server's own log (docker logs otherwise)")
    a = ap.parse_args(argv)
    if a.cmd == "container" and not (a.image or a.url):
        ap.error("--image or --url")
    return {"tiny": tiny, "container": container, "local": local, "report": report}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
