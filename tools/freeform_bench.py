"""Proof of brief 01: the general body (engine/cad/freeform.py) on cached training sketches of every kind.

    uv run python tools/freeform_bench.py fetch SKETCH_DIR            # the sketches, from the repo's releases
    uv run python tools/freeform_bench.py run SKETCH_DIR OUT [ID ...] # one process per piece: build, check, picture
    uv run python tools/freeform_bench.py table OUT                   # the results as a Markdown table

No paid call: only cached meshes are read. None of the sealed pieces H1-H7 is in the list. Every piece is checked on
the delivered STL, read back: closed, the right number of bodies, engine/castability.py. A picture puts the sketch
(left) beside the delivered body (right).
"""
from __future__ import annotations

import gc
import json
import math
import resource
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

MANIFEST = Path(__file__).with_suffix(".json")   # id -> release, asset, kind, order
REPO = "ahmadmhdnabilalzain-bot/jewelrycad-hybrid"
PIECE_TIMEOUT_S = 1800
PICTURE_PX = 420
VIEWS = ((0, 1, 2), (0, 2, 1), (1, 2, 0))        # (right, up, towards the eye) axes


def manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def fetch(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    assets: dict = {}  # release -> {asset name: id}; the REST API, because `gh release` asks GraphQL
    for pid, e in manifest().items():
        if (folder / f"{pid}.glb").exists():
            continue
        if e["release"] not in assets:
            got = subprocess.run(["gh", "api", f"repos/{REPO}/releases/tags/{e['release']}"], check=True,
                                 capture_output=True, text=True).stdout
            assets[e["release"]] = {a["name"]: a["id"] for a in json.loads(got)["assets"]}
        part = folder / f"{pid}.part"
        with open(part, "wb") as sink:
            subprocess.run(["gh", "api", "-H", "Accept: application/octet-stream",
                            f"repos/{REPO}/releases/assets/{assets[e['release']][e['asset']]}"], check=True, stdout=sink)
        part.rename(folder / f"{pid}.glb")
        print("fetched", pid, flush=True)


def request_for(pid: str, entry: dict):
    from cad.freeform import FingerHole, Request
    hole = FingerHole(entry["id_mm"]) if "id_mm" in entry else None
    return Request(part=pid, kind=entry["kind"], size_mm=entry.get("size_mm"), finger_hole=hole,
                   bodies=entry.get("bodies", 1), symmetry=entry.get("symmetry"))


def _shade(mesh, view) -> np.ndarray:
    """A z-buffered, lit splat picture of the surface seen along one axis (no renderer needed)."""
    import trimesh
    pts, faces = trimesh.sample.sample_surface(mesh, 900_000, seed=0)
    nrm = mesh.face_normals[faces]
    a, b, c = view
    centre = mesh.bounds.mean(axis=0)
    scale = (PICTURE_PX - 20) / mesh.extents.max()
    x = ((pts[:, a] - centre[a]) * scale + PICTURE_PX / 2).astype(int).clip(0, PICTURE_PX - 1)
    y = (PICTURE_PX / 2 - (pts[:, b] - centre[b]) * scale).astype(int).clip(0, PICTURE_PX - 1)
    order = np.argsort(pts[:, c])                # far first, near last wins
    n = nrm[order]
    n = n * np.where(n[:, c] < 0, -1.0, 1.0)[:, None]
    light = np.zeros(3)
    light[a], light[b], light[c] = -0.4, 0.5, 0.77
    lit = 40 + 200 * np.clip(n @ light, 0, 1) ** 1.4
    img = np.full((PICTURE_PX, PICTURE_PX), 255, np.uint8)
    img[y[order], x[order]] = lit.astype(np.uint8)
    return img


def picture(sketch, body, path: Path, title: str) -> None:
    from PIL import Image, ImageDraw
    rows = [np.concatenate([_shade(sketch, v), np.zeros((PICTURE_PX, 3), np.uint8), _shade(body, v)], axis=1)
            for v in VIEWS]
    img = Image.fromarray(np.concatenate(rows, axis=0))
    ImageDraw.Draw(img).text((8, 6), f"{title}   left: sketch (never delivered)   right: delivered body", fill=0)
    img.save(path, quality=85)


def check_stl(path: Path, bodies: int, placed, stones=(), band=None) -> dict:
    """The delivered file read back: closed, no pinch edge (engine/export.py), the named number of bodies,
    castability, and the job's blemish gate against the placed sketch (cad.freeform_blemish)."""
    from cad import freeform_blemish
    import castability
    import export
    import trimesh
    mesh = trimesh.load(str(path), force="mesh")
    mesh.merge_vertices()
    pinches = len(export.pinch_edges(mesh))
    solid = castability.exact_solid(mesh.triangles)
    closed = bool(mesh.is_watertight and mesh.is_winding_consistent)
    found = len(solid.decompose()) if solid is not None else 0
    rep, _ = castability.analyse(path, max_points=1_200_000)
    checks = {k: {"verdict": v["verdict"], "reasons": v.get("reasons", [])[:3]} for k, v in rep["checks"].items()}
    blemish = freeform_blemish.check(mesh, placed, stones, band=band)
    return {"closed": closed, "pinch_edges": pinches, "bodies_read": found, "bodies_wanted": bodies, "castability": rep["verdict"],
            "checks": checks, "blemish": blemish, "ok": closed and not pinches and found == bodies and blemish["pass"] and rep["verdict"] != "fail"}


def run_one(pid: str, folder: Path, out: Path) -> None:
    import trimesh
    from cad import freeform as FF
    entry = manifest()[pid]
    t0 = time.time()
    rec: dict = {"id": pid, "kind": entry["kind"]}
    try:
        sketch = FF.load_sketch(folder / f"{pid}.glb")
        request = request_for(pid, entry)
        result = FF.build(sketch, request)
        rec["build"] = result.report
        rec["build_s"] = round(time.time() - t0, 1)
        rec["build_peak_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
        stl = out / f"{pid}.stl"
        result.mesh.export(stl)
        placed, stones = result.placed, [s.to_export() for s in result.stones]
        band = result.band
        del result                             # the checks read the file: the build's meshes (GBs) are not needed
        gc.collect()
        t_gate = time.time()
        rec["stl"] = check_stl(stl, request.bodies, placed, stones, band)
        rec["gate_s"] = round(time.time() - t_gate, 1)
        picture(placed, trimesh.load(str(stl), force="mesh"), out / f"{pid}.jpg", pid)
        rec["status"] = "solid" if rec["stl"]["ok"] else "refused"
    except Exception as e:  # noqa: BLE001 - the bench records every stop; nothing is hidden
        rec["status"] = "stop"
        rec["error"] = f"{type(e).__name__}: {e}"
        rec["trace"] = traceback.format_exc()[-2000:]
    rec["total_s"] = round(time.time() - t0, 1)
    (out / f"{pid}.json").write_text(json.dumps(rec, indent=1, default=float))


def run(folder: Path, out: Path, ids: list[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for pid in ids or list(manifest()):
        try:
            subprocess.run([sys.executable, __file__, "one", str(folder), str(out), pid], timeout=PIECE_TIMEOUT_S,
                           check=True)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
            (out / f"{pid}.json").write_text(json.dumps(
                {"id": pid, "kind": manifest()[pid]["kind"], "status": "stop", "error": str(e)[:300]}))
        rec = json.loads((out / f"{pid}.json").read_text())
        print(pid, rec["status"], rec.get("total_s"), rec.get("error", ""), flush=True)


def table(out: Path) -> str:
    rows = ["| Sketch | Kind | File | Bodies | Castability | Max from sketch mm (p99) | Build s | Peak GB |",
            "|---|---|---|---|---|---|---|---|"]
    for pid in manifest():
        p = out / f"{pid}.json"
        if not p.exists():
            continue
        r = json.loads(p.read_text())
        if "stl" not in r:
            rows.append(f"| {pid} | {r['kind']} | STOP: {r.get('error', '')[:90]} | | | | | |")
            continue
        b, s = r["build"], r["stl"]
        bad = ",".join(k for k, v in s["checks"].items() if v["verdict"] == "fail")
        rows.append(f"| {pid} | {r['kind']} | {'closed' if s['closed'] and not s['pinch_edges'] else 'OPEN'} | {s['bodies_read']}/"
                    f"{s['bodies_wanted']} | {s['castability']}{' (' + bad + ')' if bad else ''} | "
                    f"{b['max_from_sketch_mm']} ({b['p99_from_sketch_mm']}) | {r['build_s']} | {r['build_peak_gb']} |")
    return "\n".join(rows)


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "fetch" and len(argv) == 2:
        fetch(Path(argv[1]))
    elif cmd == "run" and len(argv) >= 3:
        run(Path(argv[1]), Path(argv[2]), argv[3:])
    elif cmd == "one" and len(argv) == 4:
        run_one(argv[3], Path(argv[1]), Path(argv[2]))
    elif cmd == "table" and len(argv) == 2:
        print(table(Path(argv[1])))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
