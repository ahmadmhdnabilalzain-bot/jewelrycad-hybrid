"""Compare the background-removal methods of engine/preprocess.py (analysis/PHASE0B_RESULTS.md §1).

Ground truth: the designers' RGBA studio renders in training-data-v1 (14 images; holdout photos are not
used for tuning). Their alpha holds the piece (opaque) plus a translucent floor reflection/shadow halo.
  truth  = preprocess.alpha_matte(alpha) >= 0.5   (the piece only)
  input  = the render flattened onto a white or a light-grey studio background, halo included, as a user's
           screenshot of the page would be
Metrics per method: IoU with the truth, halo leak (share of the floor-halo zone kept), seconds per image.

usage: uv run python analysis/phase0b/compare_preprocess.py <dir with the training photos> <out dir>
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
import preprocess as P  # noqa: E402

STUDIO = ["1-154-@R-viwe4.png", "1-158-@R-viwe4.png", "1-168-@R-viwe4.png", "1-173-@R-viwe4.png",
          "1-180-@R-viwe4.png", "1-188-@R-viwe2.png", "1-190-@R-viwe2.png", "1-193-@R-viwe2.png",
          "1-230-@R-viwe2.png", "12-10010P-01@R-viwe1.png", "GLBR-0013-01@R-viwe4.png",
          "GLBR-0020-01@R-viwe4.png", "GLBR-0031-01@R-viwe4.png", "GPD-0006@R-viwe1.png"]
BACKGROUNDS = {"white": (1.0, 1.0, 1.0), "grey": (0.86, 0.86, 0.87)}
METHODS = ["classical", "u2net", "isnet", "birefnet-lite", "birefnet"]
WORK = 1024  # evaluation resolution (long side)


def main(src, out):
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in STUDIO:
        im = Image.open(src / name).convert("RGBA")
        s = WORK / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        rgb, alpha = P.load(im)
        truth = P.alpha_matte(alpha) >= 0.5
        for bg_name, bg in BACKGROUNDS.items():
            flat = P.composite(rgb, alpha, bg)
            for m in METHODS:
                t = time.time()
                matte = P.classical_matte(flat) if m == "classical" else P.model_matte(flat, m)
                dt = time.time() - t
                mask = P.clean_mask(matte)
                rows.append({"image": name, "background": bg_name, "method": m, "iou": round(P.iou(mask, truth), 4),
                             "halo_leak": round(P.halo_leak(mask, alpha), 4), "seconds": round(dt, 2)})
                print(json.dumps(rows[-1]), flush=True)
    (out / "preprocess_comparison.json").write_text(json.dumps(rows, indent=0))
    print("\n| method | IoU median | IoU min | halo leak median | halo leak max | s/image |\n|---|---|---|---|---|---|")
    for m in METHODS:
        r = [x for x in rows if x["method"] == m]
        i, h, t = (np.array([x[k] for x in r]) for k in ("iou", "halo_leak", "seconds"))
        print(f"| {m} | {np.median(i):.3f} | {i.min():.3f} | {np.median(h):.3f} | {h.max():.3f} | {np.median(t):.1f} |")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
