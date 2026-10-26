"""Before/after sheets for analysis/RENDER_LIBRARY.md (#296): the old render (release rebuild-194, catalogue studio)
beside the render library's two options (with stones, metal only), same design, labelled.

    uv run python analysis/render_library/sheets.py OUT --title H1 --before old.png --with-stones a.png \
        --metal-only b.png [--crop x0,y0,x1,y1]   (crop: fractions of the new with-stones image, a 100 % detail)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CELL = 900


def _font(size: int):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit(im: Image.Image, cell: int) -> Image.Image:
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    im = bg.convert("RGB")
    im.thumbnail((cell, cell), Image.LANCZOS)
    out = Image.new("RGB", (cell, cell), (255, 255, 255))
    out.paste(im, ((cell - im.width) // 2, (cell - im.height) // 2))
    return out


def sheet(out: Path, title: str, panels: list[tuple[str, Image.Image]], cell: int = CELL) -> Path:
    head = 70
    W = Image.new("RGB", (cell * len(panels), cell + head), (255, 255, 255))
    d = ImageDraw.Draw(W)
    f = _font(30)
    for i, (label, im) in enumerate(panels):
        W.paste(_fit(im, cell), (i * cell, head))
        d.text((i * cell + 16, 18), f"{title}: {label}", fill=(30, 30, 30), font=f)
    out.parent.mkdir(parents=True, exist_ok=True)
    W.save(out, quality=86)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--title", required=True)
    ap.add_argument("--before")
    ap.add_argument("--with-stones")
    ap.add_argument("--metal-only")
    ap.add_argument("--crop", help="x0,y0,x1,y1 as fractions of the with-stones image: a 100 %% detail panel")
    a = ap.parse_args()
    panels = []
    if a.before:
        panels.append(("before (rebuild-194)", Image.open(a.before)))
    if a.with_stones:
        panels.append(("render library, with stones", Image.open(a.with_stones)))
    if a.metal_only:
        panels.append(("render library, metal only", Image.open(a.metal_only)))
    if a.crop and a.with_stones:
        im = Image.open(a.with_stones)
        x0, y0, x1, y1 = (float(v) for v in a.crop.split(","))
        w, h = im.size
        c = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
        panels.append(("100 % detail", c))
    sheet(Path(a.out), a.title, panels)


if __name__ == "__main__":
    main()
