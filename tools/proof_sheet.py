"""A proof sheet for one sample (the coordinator's bar, #292): the photo, the CAD in both render options (with stones
and metal only, the same preview views), and 100 % crops of the final-preset hero (4000 px, no resampling).

    uv run python tools/proof_sheet.py KEY JOB_DIR FINAL_HERO.png PHOTO OUT.jpg [--crops x,y;x,y]

The crops are 800 px squares of the final hero at its own pixels; without --crops, the subject's top third (the
head) and its lower side (the band) are taken.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import preprocess  # noqa: E402

VIEWS = ("hero", "front", "top", "three_quarter_left")
CROP = 800


def main():
    from PIL import Image, ImageDraw

    from cad.compare import subject_box
    ap = argparse.ArgumentParser()
    ap.add_argument("key")
    ap.add_argument("job_dir")
    ap.add_argument("final_hero")
    ap.add_argument("photo")
    ap.add_argument("out")
    ap.add_argument("--crops", default="")
    a = ap.parse_args()
    jd = Path(a.job_dir)
    S = 520
    rows = [[("photo", preprocess.open_photo(a.photo).convert("RGB"))]
            + [(f"with stones · {v}", Image.open(jd / "renders" / "with_stones" / f"{v}.png").convert("RGB"))
               for v in VIEWS if (jd / "renders" / "with_stones" / f"{v}.png").exists()],
            [("", None)] + [(f"metal only · {v}", Image.open(jd / "renders" / "metal_only" / f"{v}.png").convert("RGB"))
                            for v in VIEWS if (jd / "renders" / "metal_only" / f"{v}.png").exists()]]
    fin = Image.open(a.final_hero).convert("RGB")
    x0, y0, x1, y1 = subject_box(fin, pad=0.0)
    if a.crops:
        centres = [tuple(int(v) for v in c.split(",")) for c in a.crops.split(";")]
    else:
        cx = (x0 + x1) // 2
        centres = [(cx, y0 + (y1 - y0) // 6), (x0 + (x1 - x0) // 5, y0 + (y1 - y0) * 3 // 5)]
    crops = [("final hero (4000 px)", fin)]
    for cx, cy in centres:
        box = (max(0, cx - CROP // 2), max(0, cy - CROP // 2), min(fin.width, cx + CROP // 2), min(fin.height, cy + CROP // 2))
        crops.append((f"100 % crop at ({cx}, {cy})", fin.crop(box)))
    rows.append(crops)
    cols = max(len(r) for r in rows)
    W = Image.new("RGB", (S * cols, (S + 28) * len(rows) + 40), "white")
    d = ImageDraw.Draw(W)
    d.text((8, 10), f"{a.key}: photo, CAD with stones / metal only (preview), final hero and 100 % crops", fill="black")
    for j, r in enumerate(rows):
        for i, (label, im) in enumerate(r):
            if im is None:
                continue
            x, y = S * i, 40 + (S + 28) * j
            if label.startswith("100 %"):
                im = im.resize((S, S)) if im.width > S else im   # shown at 520 / 800: open the crop file for 100 %
            else:
                im = im.copy()
                im.thumbnail((S, S))
            W.paste(im, (x + (S - im.width) // 2, y + 24 + (S - im.height) // 2))
            d.text((x + 6, y + 6), label, fill="black")
    W.save(a.out, quality=92)
    out = Path(a.out)
    for k, (label, im) in enumerate(crops[1:]):   # the crops themselves at 100 %
        im.save(out.with_name(f"{out.stem}_crop{k + 1}.png"))
    print(a.out)


if __name__ == "__main__":
    main()
