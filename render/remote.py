"""engine/render.py render_job on a Replicate GPU (Cycles on OptiX/CUDA) instead of the local Blender.

On the CPU sessions the Cycles views are the slow part of a job (~17 min a preview view, 45-60 min the 4000 px final
hero). With $JEWELRYCAD_RENDER=replicate, render.render_job sends its call here: the inputs go up as one zip (the
bundle), the Cog model render/replicate/predict.py (render_bundle.py) runs the SAME render_job on them (same bpy, samples, denoiser and
resolution; only the Cycles device differs), and its output tree comes back into out_dir at the paths render_job
writes. Unset (the default), nothing here runs.

The bundle (BUNDLE_VERSION 1):
    metal.npz     V (float64), F (int64): the cast mesh, exactly as passed (no trimesh processing on load)
    stones.json   the export.Stone placements (dataclasses.asdict)
    job.json      {"version", "env": {...}, "render_job": {render_job kwargs} | null,
                   "proof": {"metal", "preview": {"views", "options"}, "final_hero": bool} | null,
                   "presets": {name: preset} | null (tests only)}
    vision.json   optional: the recorded render judgments (render_judge.RecordedRenderProvider)
`render_job` is one render_job call; `proof` is tools/proof_sheets.py's set (the preview views in both options, then
the final-preset hero with stones), the benchmark's input. The result zip holds the out_dir tree, result.json (the
files render_job returned, relative to out_dir) and timing.json (seconds per view, device, GPU, samples).

Model: $JEWELRYCAD_REPLICATE_MODEL ("owner/name" or "owner/name:version"), default "<account>/jewelrycad-render" at
its latest version. Token: $REPLICATE_API_TOKEN. A prediction is created once and never retried here.
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

API = "https://api.replicate.com/v1"
MODEL_NAME = "jewelrycad-render"
BUNDLE_VERSION = 1
TIMEOUT_S = 30 * 60
POLL_S = 5.0
# read by engine/render.py at import: the renderer must see the same studio as this process
ENV_FORWARD = ("JOB_RENDER_STUDIO", "JOB_RENDER_TENT", "JEWELRY_HDRI_WEIGHT")
STONE_TUPLES = ("size_mm", "position", "direction", "x_axis")
RESULT, TIMING = "result.json", "timing.json"
LOCAL_RECORD = "replicate.json"  # out_dir: the prediction's id, metrics and timing (beside render_job's own files)


def _jsonable(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, (tuple, set)):
        return list(o)
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"not JSON: {type(o).__name__}")


# ---------------------------------------------------------------------------------------------------------
# The bundle
# ---------------------------------------------------------------------------------------------------------

def stone_dict(st) -> dict:
    return json.loads(json.dumps(dataclasses.asdict(st), default=_jsonable))


def stone_from(d: dict):
    from export import Stone
    d = dict(d)
    for k in STONE_TUPLES:
        if d.get(k) is not None:
            d[k] = tuple(d[k])
    return Stone(**d)


def make_bundle(path, mesh, gems, render_job: dict | None = None, proof: dict | None = None,
                vision_file=None, presets: dict | None = None) -> Path:
    """Write the bundle zip for one render_job call (`render_job`: its keyword arguments) and/or the proof set.
    presets: render.PRESETS entries to override on the renderer (tests only: a tiny-sample smoke render)."""
    path = Path(path)
    spec = {"version": BUNDLE_VERSION, "env": {k: os.environ[k] for k in ENV_FORWARD if os.environ.get(k)},
            "render_job": render_job, "proof": proof, "presets": presets}
    with tempfile.TemporaryDirectory() as td:
        npz = Path(td) / "metal.npz"
        np.savez(npz, V=np.asarray(mesh.vertices, np.float64), F=np.asarray(mesh.faces, np.int64))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(npz, "metal.npz")
            z.writestr("stones.json", json.dumps([stone_dict(g) for g in gems or []]))
            z.writestr("job.json", json.dumps(spec, default=_jsonable, indent=1))
            if vision_file:
                z.write(vision_file, "vision.json")
    return path


def read_bundle(path, dest) -> tuple:
    """(mesh, stones, spec) from a bundle, unpacked into dest (the renderer's side, render/replicate/render_bundle.py)."""
    import trimesh
    dest = Path(dest)
    safe_extract(path, dest)
    spec = json.loads((dest / "job.json").read_text())
    if spec.get("version") != BUNDLE_VERSION:
        raise ValueError(f"bundle version {spec.get('version')} != {BUNDLE_VERSION}")
    d = np.load(dest / "metal.npz")
    mesh = trimesh.Trimesh(vertices=d["V"], faces=d["F"], process=False)
    stones = [stone_from(s) for s in json.loads((dest / "stones.json").read_text())]
    if (dest / "vision.json").exists() and spec.get("render_job") is not None:
        spec["render_job"]["vision"] = str(dest / "vision.json")
    return mesh, stones, spec


def safe_extract(zip_path, dest) -> list[str]:
    """Unzip, refusing members that would land outside dest."""
    dest = Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        for n in names:
            t = (dest / n).resolve()
            if t != dest and dest not in t.parents:
                raise ValueError(f"zip member outside the target: {n}")
        z.extractall(dest)
    return names


def pack_results(out_dir, zip_path, result: dict, timing: dict) -> Path:
    """The renderer's output: every file under out_dir at its relative path, plus result.json and timing.json."""
    out_dir = Path(out_dir)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in out_dir.rglob("*") if p.is_file()):
            z.write(f, f.relative_to(out_dir).as_posix())
        z.writestr(RESULT, json.dumps(result, indent=1, default=_jsonable))
        z.writestr(TIMING, json.dumps(timing, indent=1, default=_jsonable))
    return Path(zip_path)


def unpack_results(zip_path, out_dir) -> tuple[dict, dict]:
    """The result zip into out_dir (render_job's own paths); returns (result, timing), which stay out of out_dir."""
    out_dir = Path(out_dir)
    with tempfile.TemporaryDirectory() as td:
        safe_extract(zip_path, td)
        result = json.loads((Path(td) / RESULT).read_text())
        timing = json.loads((Path(td) / TIMING).read_text())
        for f in Path(td).rglob("*"):
            rel = f.relative_to(td)
            if f.is_file() and rel.as_posix() not in (RESULT, TIMING):
                (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, out_dir / rel)
    return result, timing


# ---------------------------------------------------------------------------------------------------------
# Replicate's HTTP API
# ---------------------------------------------------------------------------------------------------------

class ReplicateError(RuntimeError):
    pass


class Replicate:
    """The few calls the renderer needs. `session`: a requests.Session-like object (tests pass a fake)."""

    def __init__(self, token: str | None = None, session=None, api: str = API):
        self.token = token or os.environ.get("REPLICATE_API_TOKEN")
        if not self.token:
            raise ReplicateError("REPLICATE_API_TOKEN is not set")
        if session is None:
            import requests
            session = requests.Session()
        self.s, self.api = session, api.rstrip("/")

    def _h(self, **extra) -> dict:
        return {"Authorization": f"Bearer {self.token}", **extra}

    def _json(self, r, what: str) -> dict:
        if r.status_code >= 400:
            raise ReplicateError(f"{what}: HTTP {r.status_code} {str(getattr(r, 'text', ''))[:500]}")
        return r.json()

    def account(self) -> str:
        return self._json(self.s.get(f"{self.api}/account", headers=self._h(), timeout=60), "account")["username"]

    def version(self, model: str | None = None) -> str:
        """The version id: "owner/name:version" as given, else the model's latest version."""
        model = model or os.environ.get("JEWELRYCAD_REPLICATE_MODEL") or f"{self.account()}/{MODEL_NAME}"
        if ":" in model:
            return model.split(":", 1)[1]
        m = self._json(self.s.get(f"{self.api}/models/{model}", headers=self._h(), timeout=60), f"model {model}")
        v = (m.get("latest_version") or {}).get("id")
        if not v:
            raise ReplicateError(f"model {model} has no version: push it first (.github/workflows/replicate_render.yml)")
        return v

    def upload(self, path) -> str:
        """A file for a prediction's input, through the Files API; returns its URL."""
        path = Path(path)
        with open(path, "rb") as fh:
            r = self.s.post(f"{self.api}/files", headers=self._h(),
                            files={"content": (path.name, fh, "application/zip")}, timeout=600)
        return self._json(r, "upload")["urls"]["get"]

    def predict(self, version: str, inputs: dict) -> dict:
        """Create ONE prediction (paid: never retried here)."""
        r = self.s.post(f"{self.api}/predictions", headers=self._h(**{"Content-Type": "application/json"}),
                        json={"version": version, "input": inputs}, timeout=120)
        return self._json(r, "create prediction")

    def wait(self, pred: dict, timeout: float = TIMEOUT_S, poll: float = POLL_S, sleep=time.sleep) -> dict:
        """Poll until the prediction ends; past `timeout` seconds it is cancelled and ReplicateError raised."""
        t0 = time.monotonic()
        while pred.get("status") not in ("succeeded", "failed", "canceled"):
            if time.monotonic() - t0 > timeout:
                self.cancel(pred)
                raise ReplicateError(f"prediction {pred.get('id')} cancelled after {timeout:.0f} s")
            sleep(poll)
            pred = self._json(self.s.get(pred["urls"]["get"], headers=self._h(), timeout=60), "prediction")
        return pred

    def cancel(self, pred: dict) -> None:
        url = (pred.get("urls") or {}).get("cancel") or f"{self.api}/predictions/{pred.get('id')}/cancel"
        try:
            self.s.post(url, headers=self._h(), timeout=60)
        except Exception as e:  # noqa: BLE001 — the timeout error below is the one that matters
            print(f"[remote] cancel {pred.get('id')}: {e}")

    def download(self, url: str, dest) -> Path:
        """An output file. Replicate's delivery URLs are signed; the token goes only to api.replicate.com."""
        h = self._h() if url.startswith(self.api) else {}
        r = self.s.get(url, headers=h, timeout=600, stream=True)
        if r.status_code >= 400:
            raise ReplicateError(f"download {url}: HTTP {r.status_code}")
        dest = Path(dest)
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
        return dest


def outputs(pred: dict) -> dict:
    """The prediction's output URLs by file name (the model returns [timing.json, renders.zip])."""
    out = pred.get("output") or []
    out = [out] if isinstance(out, str) else list(out.values()) if isinstance(out, dict) else out
    return {u.split("?")[0].rsplit("/", 1)[-1]: u for u in out}


def run_bundle(bundle, out_dir, client: Replicate | None = None, timeout: float = TIMEOUT_S,
               model: str | None = None) -> tuple[dict, dict, dict]:
    """Upload a bundle, run one prediction, unpack its result into out_dir. Returns (result, timing, prediction)."""
    client = client or Replicate()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    version = client.version(model)
    url = client.upload(bundle)
    pred = client.wait(client.predict(version, {"bundle": url}), timeout=timeout)
    record = {k: pred.get(k) for k in ("id", "status", "error", "metrics", "created_at", "started_at", "completed_at")}
    record["version"] = version
    if pred.get("status") != "succeeded":
        (out_dir / LOCAL_RECORD).write_text(json.dumps(record, indent=1))
        raise ReplicateError(f"prediction {pred.get('id')} {pred.get('status')}: {pred.get('error')}")
    urls = outputs(pred)
    zname = next((n for n in urls if n.endswith(".zip")), None)
    if zname is None:
        raise ReplicateError(f"prediction {pred.get('id')}: no zip in its output {list(urls)}")
    with tempfile.TemporaryDirectory() as td:
        result, timing = unpack_results(client.download(urls[zname], Path(td) / zname), out_dir)
    record["timing"] = timing
    (out_dir / LOCAL_RECORD).write_text(json.dumps(record, indent=1, default=_jsonable))
    return result, timing, pred


def render_job_kwargs(metal="yellow", karat=None, preset=None, exposure=0.0, reframe=False, turntable=0,
                      name="design", kind=None, stone_material=None, seats=None, options=None, views=None,
                      invent_stones=True, conventional=False) -> dict:
    """render_job's keyword arguments as the bundle's JSON (preset resolved here, as render_job would)."""
    if seats:
        raise ValueError("render_job_remote: detected seat objects do not travel; pass seats=None or []")
    return {"metal": metal, "karat": karat, "preset": preset or os.environ.get("JOB_RENDER_PRESET", "final"),
            "exposure": float(exposure), "reframe": bool(reframe), "turntable": int(turntable), "name": name,
            "kind": kind, "stone_material": stone_material, "seats": None if seats is None else [],
            "options": list(options) if options is not None else None, "views": list(views) if views else None,
            "invent_stones": bool(invent_stones), "conventional": bool(conventional)}


def vision_file(vision) -> str | None:
    """The recorded-judgments file to ship, or None. A live provider (anthropic, an object) cannot run remotely."""
    spec = os.environ.get("JOB_RENDER_VISION", "") if vision is None else vision
    if not spec:
        return None
    if isinstance(spec, (str, Path)) and str(spec) != "anthropic" and Path(spec).is_file():
        return str(spec)
    raise ValueError(f"render_job_remote: vision {spec!r} cannot run on the renderer (only a recorded-judgments file)")


def render_job_remote(mesh, gems, out_dir, metal: str = "yellow", karat=None, preset: str | None = None,
                      exposure: float = 0.0, reframe: bool = False, turntable: int = 0, name: str = "design",
                      kind: str | None = None, vision=None, stone_material: str | None = None, seats=None,
                      options=None, views: list | None = None, invent_stones: bool = True,
                      conventional: bool = False, client: Replicate | None = None,
                      timeout: float = TIMEOUT_S) -> list[Path]:
    """render.render_job's signature and result, rendered on Replicate: out_dir/with_stones/render_01.png …,
    out_dir/metal_only/…, out_dir/render_report.json, as the local call writes them."""
    out_dir = Path(out_dir)
    kw = render_job_kwargs(metal, karat, preset, exposure, reframe, turntable, name, kind, stone_material, seats,
                           options, views, invent_stones, conventional)
    with tempfile.TemporaryDirectory() as td:
        b = make_bundle(Path(td) / "bundle.zip", mesh, gems, render_job=kw, vision_file=vision_file(vision))
        result, timing, _ = run_bundle(b, out_dir, client=client, timeout=timeout)
    print(f"[remote] {name}: {timing.get('wall_s')} s on {timing.get('device')} {timing.get('gpu') or ''}")
    return [out_dir / f for f in result.get("render_job", {}).get("files", [])]
