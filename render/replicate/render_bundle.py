"""The renderer behind the Cog model (predict.py): engine/render.py render_job (or tools/proof_sheets.py's proof set)
on a bundle, without Cog, so the tests and a local run use the very same code.

Input: a bundle zip from render/remote.py make_bundle. Output: [timing.json, renders.zip], renders.zip being the
out_dir tree as the local call writes it plus result.json and timing.json (render/remote.py unpack_results).
The render code is imported, not copied: render/replicate/stage.py lays engine/, render/ and tools/ beside this file
in the build context, with the same bpy (render/requirements.txt). Cycles runs on the GPU ($JEWELRY_CYCLES_DEVICE=GPU:
OptiX, else CUDA, else the CPU); samples, denoiser and resolution are the presets' own.

Local run (no Cog, no GPU: the CPU fallback):
    JEWELRY_BPY_PYTHON=render/.venv/bin/python uv run python render/replicate/render_bundle.py bundle.zip --out DIR
"""
from __future__ import annotations

import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE if (HERE / "engine").is_dir() else HERE.parents[1]  # the staged build context, or the repo
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "render"), str(ROOT / "tools")]


def gpu_names() -> list[str]:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                             text=True, timeout=30)
        return [n.strip() for n in out.stdout.splitlines() if n.strip()]
    except (OSError, subprocess.SubprocessError):
        return []


def bpy_version() -> str | None:
    """The bpy wheel's version: in this interpreter (the Cog image), else in the one render.find_blender runs."""
    try:
        return importlib.metadata.version("bpy")
    except importlib.metadata.PackageNotFoundError:
        pass
    py = os.environ.get("JEWELRY_BPY_PYTHON") or str(ROOT / "render" / ".venv" / "bin" / "python")
    try:
        out = subprocess.run([py, "-c", "import importlib.metadata as m; print(m.version('bpy'))"],
                             capture_output=True, text=True, timeout=60)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def timing_of(out: pathlib.Path, passes: list[dict], wall: float) -> dict:
    """timing.json: seconds per view (option/view, per pass), device, GPU and each preset's Cycles settings."""
    import render as R
    views, device = {}, None
    for p in passes:
        p["options"] = {}
        for rep_f in sorted((out / p["dir"]).glob("*/render_report.json")) if p["dir"] != "." else \
                sorted(out.glob("*/render_report.json")):
            rep = json.loads(rep_f.read_text())
            opt = rep_f.parent.name
            device = device or rep.get("device")
            secs = {v["view"]: v.get("seconds") for v in rep.get("views", [])}
            p["options"][opt] = {"render_s": rep.get("render_s"), "scene_build_s": rep.get("scene_build_s"),
                                 "views": secs}
            for v, s in secs.items():
                views[f"{p['pass']}/{opt}/{v}"] = s
        preset = R.PRESETS.get(p["preset"], {})
        p["cycles"] = {k: preset.get(k) for k in ("samples", "adaptive_threshold", "size", "denoise", "max_bounces",
                                                  "clamp_indirect")}
    gpus = gpu_names() or (device or {}).get("gpus") or []
    return {"device": (device or {}).get("device", "CPU"), "compute": (device or {}).get("compute"),
            "gpu": ", ".join(gpus) or None, "cycles_device": device, "bpy": bpy_version(),
            "wall_s": round(wall, 1), "render_s": round(sum(s or 0 for s in views.values()), 1),
            "seconds_per_view": views, "passes": passes}


def run(bundle, work) -> tuple[pathlib.Path, pathlib.Path]:
    """Render a bundle into work/out; returns (renders.zip, timing.json)."""
    import remote
    pin_bpy_libs()  # idempotent; setup() already did it on Replicate
    work = pathlib.Path(work)
    t0 = time.time()
    mesh, stones, spec = remote.read_bundle(bundle, work / "in")
    os.environ.update(spec.get("env") or {})
    os.environ.pop("JEWELRYCAD_RENDER", None)  # here render_job renders: never send it back to Replicate
    import render as R
    for k, v in (spec.get("presets") or {}).items():  # tests only (a tiny-sample smoke render)
        R.PRESETS[k] = {**R.PRESETS.get(k, {}), **v}
    out = work / "out"
    out.mkdir(parents=True, exist_ok=True)
    result, passes = {}, []
    kw = spec.get("render_job")
    if kw is not None:
        kw = {k: v for k, v in kw.items() if not (k == "options" and v is None)}
        files = R.render_job(mesh, stones, out, **kw)
        result["render_job"] = {"files": [pathlib.Path(f).relative_to(out).as_posix() for f in files]}
        passes.append({"pass": "render_job", "dir": ".", "preset": kw.get("preset") or "final"})
    pf = spec.get("proof")
    if pf is not None:
        import proof_sheets as PS
        pre = pf.get("preview") or {}
        t = time.time()
        PS.render(mesh, stones, pf["metal"], out / "proof_preview", "preview", tuple(pre.get("views") or PS.VIEWS),
                  tuple(pre.get("options") or R.OPTIONS))
        passes.append({"pass": "preview", "dir": "proof_preview", "preset": "preview", "wall_s": round(time.time() - t, 1)})
        if pf.get("final_hero"):
            t = time.time()
            PS.render(mesh, stones, pf["metal"], out / "proof_final", "final", ("hero",), ("with_stones",))
            passes.append({"pass": "final_hero", "dir": "proof_final", "preset": "final",
                           "wall_s": round(time.time() - t, 1)})
        result["proof"] = {"dirs": [p["dir"] for p in passes if p["pass"] != "render_job"]}
    timing = timing_of(out, passes, time.time() - t0)
    tj = work / "timing.json"
    tj.write_text(json.dumps(timing, indent=1))
    z = remote.pack_results(out, work / "renders.zip", result, timing)
    print(f"[predict] {timing['render_s']} s of views, {timing['wall_s']} s wall on {timing['device']} "
          f"{timing['gpu'] or ''}", flush=True)
    return z, tj


SELF_CHECK = r"""
import bpy
print("bpy", bpy.app.version_string)
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        print(kind, [(d.name, d.type) for d in prefs.devices if d.type == kind])
    except Exception as e:
        print(kind, "error:", type(e).__name__, e)
"""


SELF_CHECK_FAILED = "self-check exit"
SELF_CHECK_PASSED = "self-check passed: bpy imports"  # render/replicate/verify.py looks for this line


def self_check() -> str:
    """Import bpy and list Cycles' OptiX/CUDA devices in a subprocess (as render/scene.py runs): its output, for the
    logs, whatever goes wrong (a missing library shows as the import's traceback)."""
    import render as R
    cmd = R.find_blender()
    if cmd is None:
        return "no Blender (bpy) found"
    if "-b" in cmd:  # a Blender binary, not a python with the bpy wheel
        return f"Blender binary {cmd[0]}: self-check skipped"
    try:
        p = subprocess.run([cmd[0], "-c", SELF_CHECK], capture_output=True, text=True, timeout=300)
        return (p.stdout + p.stderr).strip() + (f"\n{SELF_CHECK_FAILED} {p.returncode}" if p.returncode else "")
    except (OSError, subprocess.SubprocessError) as e:
        return f"self-check failed: {e}"


def pin_bpy_libs() -> list[str]:
    """Put bpy's own lib/ first on LD_LIBRARY_PATH for the Blender subprocesses. bpy finds its bundled TBB, OpenVDB …
    through RUNPATH ($ORIGIN), which LD_LIBRARY_PATH outranks: in the Replicate image an older libtbb.so.12 on it won
    and `import bpy` failed (libopenvdb: undefined symbol tbb::detail::r1::get_thread_reference_vertex, prediction
    dxa6cxttrdrmt0d1g8j9cs0nsg). Returns the other libtbb.so.12 it now shadows, for the logs."""
    import importlib.util
    spec = importlib.util.find_spec("bpy")
    if spec is None or not spec.origin:
        return []
    lib = str(pathlib.Path(spec.origin).parent / "lib")
    dirs = [d for d in os.environ.get("LD_LIBRARY_PATH", "").split(":") if d and d != lib]
    shadowed = [str(pathlib.Path(d) / "libtbb.so.12") for d in dirs if (pathlib.Path(d) / "libtbb.so.12").exists()]
    os.environ["LD_LIBRARY_PATH"] = ":".join([lib] + dirs)
    return shadowed


def setup() -> None:
    """The model's one-time setup: Cycles on the GPU unless $JEWELRY_CYCLES_DEVICE says otherwise, and the bpy
    self-check printed to the logs."""
    os.environ.setdefault("JEWELRY_CYCLES_DEVICE", "GPU")
    shadowed = pin_bpy_libs()
    print(f"[predict] LD_LIBRARY_PATH {os.environ.get('LD_LIBRARY_PATH')} (bpy's lib/ first; shadows {shadowed})",
          flush=True)
    print(f"[predict] bpy {bpy_version()}, GPUs {gpu_names()}, Cycles device {os.environ['JEWELRY_CYCLES_DEVICE']}",
          flush=True)
    check = self_check()
    for line in check.splitlines():  # one line per print: Cog files single lines under the setup's logs
        print(f"[predict] self-check | {line}", flush=True)
    if SELF_CHECK_FAILED in check or "bpy " not in check:  # bpy cannot load: fail the setup before any render
        raise RuntimeError(f"bpy does not import in the renderer's environment:\n{check[-3000:]}")
    print(f"[predict] {SELF_CHECK_PASSED}", flush=True)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="run the Replicate renderer locally (Cycles on the CPU unless "
                                             "JEWELRY_CYCLES_DEVICE is set)")
    ap.add_argument("bundle")
    ap.add_argument("--out", required=True, help="work dir: out/ (the render tree), renders.zip, timing.json")
    a = ap.parse_args(argv)
    work = pathlib.Path(a.out)
    if work.exists():
        shutil.rmtree(work)
    z, tj = run(a.bundle, work)
    print(z, tj)


if __name__ == "__main__":
    main()
