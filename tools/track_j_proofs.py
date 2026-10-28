"""Track J proofs (J6): the relief and the textures of engine/cad/relief.py on a plain band and a pendant plate,
each one closed body, rendered with the repo renderer (metal only, preview, CPU) beside the build numbers.

    uv run python tools/track_j_proofs.py --out DIR [--only band_fol,plate_pierce] [--no-render]

Writes DIR/<name>.stl, DIR/<name>/<view>.png, DIR/proofs.json and DIR/proofs_sheet.jpg.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tools")]

# name: (piece, decoration, depth mm (None = the texture's own), what it shows)
PROOFS = {
    "band_fol": ("band", "fol_petals", 0.30, "flower-of-life petals raised 0.30 round a 6 mm band"),
    "band_scales": ("band", "scales", 0.30, "scales 0.30 round the band"),
    "band_pebble": ("band", "pebble", None, "pebble / bubble texture (pitch 0.9, 0.22 deep)"),
    "band_hammered": ("band", "hammered", None, "hammered dimples (pitch 2.2, 0.12 deep)"),
    "band_bark": ("band", "bark", None, "bark cracks (pitch 1.6, 0.25 deep)"),
    "plate_pierce": ("plate", "pierce", 0.0, "pendant plate pierced with the flower-of-life sheet"),
    "plate_hex": ("plate", "hex", -0.30, "pendant plate, a honeycomb sunk 0.30"),
    "plate_pebble": ("plate", "pebble", None, "pendant plate, pebble texture"),
}
VIEWS = {"band": ["hero", "top"], "plate": ["front", "hero"]}


def build(name: str):
    import seats
    from cad import relief as RL
    piece, kind, depth, _ = PROOFS[name]
    t0 = time.time()
    if piece == "band":
        man = RL.decorated_band(17.32, 6.0, 1.6, kind, depth if depth is not None else 0.0)
    else:
        man = RL.decorated_plate(9.0, 12.0, 0.9 if kind != "pierce" else 0.30, kind,
                                 depth if depth is not None else 0.0, pierce=kind == "pierce")
    from cad import dome as DM
    mesh = DM.finish_mesh(seats.manifold_to_trimesh(man))
    import io
    import trimesh
    back = trimesh.load(io.BytesIO(mesh.export(file_type="stl")), file_type="stl")   # what a factory reads
    return mesh, {"name": name, "piece": piece, "decoration": kind, "depth_mm": depth, "what": PROOFS[name][3],
                  "seconds": round(time.time() - t0, 1), "bodies": len(man.decompose()),
                  "watertight": bool(mesh.is_watertight), "stl_watertight": bool(back.is_watertight),
                  "faces": int(len(mesh.faces)),
                  "weight_18k_g": round(float(mesh.volume) * 15.5 / 1000, 2)}


def render(mesh, out: Path, kind: str, views):
    import render as R
    job = R.RenderJob(mesh, [], "gold_yellow", kind="ring" if kind == "band" else "pendant", preset="preview",
                      views=views, show_stones=False, conventional=True, name=out.name)
    return R.render(job, out, judge=False)


def sheet(out: Path, rows):
    from PIL import Image, ImageDraw
    S = 420
    W = Image.new("RGB", (S * 2, (S + 26) * len(rows)), "white")
    d = ImageDraw.Draw(W)
    for i, (rec, pngs) in enumerate(rows):
        for j, p in enumerate(pngs[:2]):
            im = Image.open(p).convert("RGB").resize((S, S))
            W.paste(im, (j * S, i * (S + 26) + 26))
        d.text((8, i * (S + 26) + 6), f"{rec['name']}: {rec['what']} | {rec['bodies']} body, watertight "
                                      f"{rec['watertight']}, {rec['weight_18k_g']} g 18k", fill="black")
    W.save(out / "proofs_sheet.jpg", quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names = [n for n in PROOFS if not a.only or n in a.only.split(",")]
    recs, rows = [], []
    for n in names:
        mesh, rec = build(n)
        mesh.export(out / f"{n}.stl")
        print(json.dumps(rec), flush=True)
        if not a.no_render:
            views = VIEWS[rec["piece"]]
            render(mesh, out / n, rec["piece"], views)
            rows.append((rec, [out / n / f"{v}.png" for v in views]))
        recs.append(rec)
    (out / "proofs.json").write_text(json.dumps(recs, indent=1))
    if rows:
        sheet(out, rows)


if __name__ == "__main__":
    main()
