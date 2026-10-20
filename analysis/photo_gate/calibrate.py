"""Calibration of engine/photo_gate.py on real photos (analysis/PHOTO_GATE.md).

Data (never the holdout targets):
  release training-data-v1: training_originals.zip → every image in it (top level and sub-folders; images inside
    the nested vendor zips are not opened)
  release blind-holdout-v1: holdout_photos.zip ONLY → the 7 holdout photos

Rules:
  - every training and holdout photo must PASS
  - degraded copies of the 36 reference photos (the 29 decoded pairs + the 7 holdouts) must FAIL with the
    right reason: downscaled → resolution, blurred → sharpness, dark → exposure_dark, blown out →
    exposure_bright, cut by the frame → framing, synthetic hand → visibility, six items → single

Stages (run from engine/):
  python ../analysis/photo_gate/calibrate.py run --zip training_originals.zip --holdout <dir> --shard i/n --out <dir>
  python ../analysis/photo_gate/calibrate.py report --out <dir>     # joins shard_*.json → results.json + report.md
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import os
import sys
import time
import zipfile

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "engine"))
import photo_gate as G  # noqa: E402
import preprocess as P  # noqa: E402

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")
# the reference photos of the 29 decoded pairs (analysis/judge_calibration/calibrate.py PAIRS), by base name
PAIR_PHOTOS = [
    "1-154-@R-viwe4.png", "1-158-@R-viwe4.png", "1-168-@R-viwe4.png", "1-173-@R-viwe4.png", "1-180-@R-viwe4.png",
    "1-188-@R-viwe2.png", "1-190-@R-viwe2.png", "1-193-@R-viwe2.png", "1-230-@R-viwe2.png", "Ring008A.png",
    "Ring021.png", "Rg112A.png", "Five-Stone-Bar-Ring-Ready-for-printable-3D-Model-28.png",
    "Inked{E9B2991B-96D4-455E-BCDF-33B86738EA88}.png_LI.jpg", "Stark_Ring.jpg", "08.png", "1 (1).jpg",
    "03c2b934-d270-4dbc-a571-7c00d794006f.png", "1.jpg", "لقطة-الشاشة-2023-11-17-191205.jpg", "Dn2A.png", "f1.jpg",
    "present.png", "122-3.jpg", "GLBR-0013-01@R-viwe4.png", "GLBR-0020-01@R-viwe4.png", "GLBR-0031-01@R-viwe4.png",
    "GPD-0006@R-viwe1.png", "12-10010P-01@R-viwe1.png",
]
DEGRADATIONS = {  # name: expected reason
    "downscaled": "resolution", "blurred": "sharpness", "dark": "exposure_dark", "blown_out": "exposure_bright",
    "cropped": "framing", "hand": "visibility", "six_items": "single",
}


def to_img(rgb: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def degrade(name: str, rgb: np.ndarray, res: G.GateResult, seed: int) -> Image.Image:
    """A degraded copy of a photo (flat RGB on white). Uses the original's piece box to size the damage."""
    H, W = rgb.shape[:2]
    x0, y0, x1, y1 = res.info["crop_xyxy"]
    bw, bh = x1 - x0, y1 - y0
    long_px = max(bw, bh)
    im = to_img(rgb)
    if name == "downscaled":  # piece long side ≈ 150 px
        f = min(0.5, 150 / long_px)
        return im.resize((max(8, round(W * f)), max(8, round(H * f))), Image.BILINEAR)
    if name == "blurred":  # σ = 6 px at the gate's working scale
        s = 6.0 * max(1.0, long_px / G.WORK_PX)
        return to_img(ndimage.gaussian_filter(rgb, (s, s, 0)))
    if name == "dark":
        return to_img(rgb * 0.06)
    if name == "blown_out":
        return to_img(rgb * 2.5 + 0.1)
    if name == "cropped":  # the frame cuts through the largest object (one earring of a pair) so that 45% of its AREA
        # is outside: area-weighted, so on a necklace the cut goes through the pendant, not just the thin chain
        lab, k = ndimage.label(res.pre.mask)
        big = 1 + int(np.argmax(ndimage.sum(res.pre.mask, lab, range(1, k + 1)))) if k else 0
        cols = np.cumsum((lab == big).sum(0)) if k else np.cumsum(res.pre.mask.sum(0))
        cut = int(np.searchsorted(cols, 0.55 * cols[-1]))
        return im.crop((0, 0, max(8, cut), H))
    if name == "hand":  # a smooth, softly shaded skin ellipse over the centre of the piece, with slight skin noise
        yy, xx = np.mgrid[0:H, 0:W]
        cy, cx = (y0 + y1) / 2, (x0 + x1) / 2
        e = ((yy - cy) / (0.42 * bh)) ** 2 + ((xx - cx) / (0.45 * bw)) ** 2
        t = np.clip((yy - cy) / (0.42 * bh), -1, 1)
        skin = np.stack([0.86 - 0.06 * t, 0.66 - 0.06 * t, 0.56 - 0.05 * t], 2)
        skin = skin + np.random.default_rng(seed).normal(0, 0.006, skin.shape)
        a = np.clip((1 - e) * 8, 0, 1)[..., None]  # soft edge
        return to_img(rgb * (1 - a) + skin * a)
    if name == "six_items":  # six cut-out copies, at different sizes, on a white table
        cut = res.pre.image  # RGBA, piece centred
        canvas = Image.new("RGB", (max(W, 1200), max(H, 900)), (240, 240, 240))
        cw, ch = canvas.size
        for k, (fx, fy) in enumerate([(i, j) for j in range(2) for i in range(3)]):
            side = round(min(cw / 3, ch / 2) * (0.9 - 0.08 * k))
            tile = cut.resize((side, side), Image.LANCZOS).rotate(37 * k, expand=False)
            canvas.paste(tile, (round(fx * cw / 3), round(fy * ch / 2)), tile)
        return canvas
    raise ValueError(name)


def sources(zip_path: str, holdout_dir: str) -> list[dict]:
    out = []
    with zipfile.ZipFile(zip_path) as zf:
        for n in sorted(zf.namelist()):
            if n.lower().endswith(IMG_EXT) and not n.endswith("/") and "__MACOSX" not in n:
                b = os.path.basename(n)
                out.append({"set": "training", "name": n, "reference": b in PAIR_PHOTOS})
    for p in sorted(glob.glob(os.path.join(holdout_dir, "**", "*"), recursive=True)):
        if p.lower().endswith(IMG_EXT):
            out.append({"set": "holdout", "name": os.path.relpath(p, holdout_dir), "path": p, "reference": True})
    return out


def row(src: dict, deg: str | None, r: G.GateResult, secs: float) -> dict:
    exp = DEGRADATIONS.get(deg) if deg else None
    return {"set": src["set"], "name": src["name"], "degradation": deg, "expected": exp,
            "ok": r.ok, "reasons": r.reasons, "right": (r.ok if deg is None else (not r.ok and exp in r.reasons)),
            "values": {c.name: c.value for c in r.checks}, "method": r.info.get("method"), "secs": round(secs, 1)}


def run(a):
    i, n = (int(x) for x in a.shard.split("/"))
    srcs = sources(a.zip, a.holdout)
    # balance: references cost 8 gate runs, the rest 1; deal them round-robin by cost
    order = sorted(range(len(srcs)), key=lambda k: (not srcs[k]["reference"], k))
    mine = [srcs[k] for j, k in enumerate(order) if j % n == i]
    rows = []
    zf = zipfile.ZipFile(a.zip)
    for s in mine:
        im = Image.open(io.BytesIO(zf.read(s["name"]))) if s["set"] == "training" else Image.open(s["path"])
        im.load()
        t = time.time()
        try:
            r = G.check(im, method=a.method)
        except Exception as e:  # a crash is a calibration failure, recorded, never skipped
            rows.append({"set": s["set"], "name": s["name"], "degradation": None, "ok": False, "right": False,
                         "reasons": [f"crash: {e!r}"], "values": {}})
            continue
        rows.append(row(s, None, r, time.time() - t))
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
        if not s["reference"] or r.pre is None:
            continue
        rgb, alpha = P.load(im)
        flat = P.composite(rgb, alpha) if alpha is not None else rgb
        for k, deg in enumerate(DEGRADATIONS):
            t = time.time()
            try:
                rd = G.check(degrade(deg, flat, r, k), method=a.method)
                rows.append(row(s, deg, rd, time.time() - t))
            except Exception as e:
                rows.append({"set": s["set"], "name": s["name"], "degradation": deg, "expected": DEGRADATIONS[deg],
                             "ok": False, "right": False, "reasons": [f"crash: {e!r}"], "values": {}})
            print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"shard_{i}.json"), "w") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)


def report(a):
    rows = []
    for p in sorted(glob.glob(os.path.join(a.out, "**", "shard_*.json"), recursive=True)):
        rows += json.load(open(p))
    rows.sort(key=lambda r: (r["set"], r["name"], r["degradation"] or ""))
    json.dump(rows, open(os.path.join(a.out, "results.json"), "w"), ensure_ascii=False, indent=1)
    orig = [r for r in rows if r["degradation"] is None]
    degr = [r for r in rows if r["degradation"]]
    L = ["# Photo gate calibration (generated by analysis/photo_gate/calibrate.py)", ""]
    for st in ("training", "holdout"):
        o = [r for r in orig if r["set"] == st]
        L.append(f"- {st} photos passing: **{sum(r['ok'] for r in o)}/{len(o)}**")
    for deg, exp in DEGRADATIONS.items():
        d = [r for r in degr if r["degradation"] == deg]
        L.append(f"- {deg}: failed with `{exp}` **{sum(r['right'] for r in d)}/{len(d)}**")
    L += ["", "## Margins: each check's value on the real photos vs on the degradation aimed at it", "",
          "| check | limit | real photos: worst | degraded: least degraded | degraded caught |", "|---|---|---|---|---|"]
    worst = {"framing_cut": max, "framing_run": max, "resolution": min, "sharpness": max, "exposure_dark": min, "exposure_bright": max, "single": max,
             "framing": max, "visibility": max}
    limits = {"resolution": f">= {G.MIN_LONG_PX}", "sharpness": f"<= {G.MAX_BLUR_SIGMA}", "exposure_dark": f"lum >= {G.MIN_MEAN_LUM}",
              "exposure_bright": f"white <= {G.MAX_CLIP_WHITE}", "single": f"<= {G.MAX_OBJECTS}",
              "framing": f"<= {G.MAX_EDGE_TOUCH}", "framing_run": f"<= {G.MAX_EDGE_RUN}", "framing_cut": f"<= {G.MAX_CUT_THICK}", "visibility": f"skin <= {G.MAX_SKIN_COVER}"}
    for deg, exp in list(DEGRADATIONS.items()) + [("cropped", "framing_run"), ("cropped", "framing_cut")]:
        vo = [r["values"][exp] for r in orig if exp in r.get("values", {}) and r["values"][exp] is not None]
        vd = [r["values"][exp] for r in degr if r["degradation"] == deg and exp in r.get("values", {})]
        f = worst[exp]
        least = (max if f is min else min)
        d = [r for r in degr if r["degradation"] == deg]
        L.append(f"| {exp} | {limits[exp]} | {f(vo) if vo else '-'} | {least(vd) if vd else '-'} | "
                 f"{sum(r['right'] for r in d)}/{len(d)} |")
    L += ["", "## Real photos that FAIL (must be none)", ""]
    bad = [r for r in orig if not r["ok"]]
    L += [f"- {r['set']} `{r['name']}`: {r['reasons']} {r['values']}" for r in bad] or ["- none"]
    L += ["", "## Degraded copies NOT caught with the right reason", ""]
    miss = [r for r in degr if not r["right"]]
    L += [f"- `{r['name']}` {r['degradation']}: ok={r['ok']} reasons={r['reasons']} {r['values']}" for r in miss] or ["- none"]
    L += ["", "## All real photos", "", "| set | photo | ok | resolution | blur σ | lum | white | objects | edge | edge run | edge cut | skin |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in orig:
        v = r.get("values", {})
        L.append(f"| {r['set']} | `{r['name'][-60:]}` | {'✅' if r['ok'] else '❌ ' + ','.join(r['reasons'])} | "
                 f"{v.get('resolution')} | {v.get('sharpness')} | {v.get('exposure_dark')} | {v.get('exposure_bright')} | "
                 f"{v.get('single')} | {v.get('framing')} | {v.get('framing_run')} | {v.get('framing_cut')} | {v.get('visibility')} |")
    md = "\n".join(L) + "\n"
    open(os.path.join(a.out, "report.md"), "w").write(md)
    print(md)
    ok = not bad and not miss
    print("CALIBRATION", "PASS" if ok else "FAIL")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["run", "report"])
    ap.add_argument("--zip")
    ap.add_argument("--holdout")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--method", default="auto")
    ap.add_argument("--out", default="photo_gate_out")
    a = ap.parse_args()
    run(a) if a.stage == "run" else report(a)
