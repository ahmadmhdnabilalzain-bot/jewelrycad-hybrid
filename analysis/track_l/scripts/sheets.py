"""Side-by-side sheets (designer | ours, same camera) and 100 % crops for the README.
usage: sheets.py RENDER_ROOT OUT_DIR NAME [NAME ...]   (RENDER_ROOT/NAME/{designer,ours}/<view>.png from render_pair.py)"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 9 * len(text) + 16, 26], fill="white")
    d.text((8, 7), text, fill="black")
    return im


def busiest(img, k):
    g = np.asarray(img.convert("L").filter(ImageFilter.FIND_EDGES), float)
    ii = np.pad(g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s = ii[k:, k:] - ii[:-k, k:] - ii[k:, :-k] + ii[:-k, :-k]
    y, x = np.unravel_index(np.argmax(s[::8, ::8]), s[::8, ::8].shape)
    return x * 8, y * 8


for name in sys.argv[3:]:
    for view in ("front", "hero", "side"):
        a, b = root / name / "designer" / f"{view}.png", root / name / "ours" / f"{view}.png"
        if not (a.exists() and b.exists()):
            continue
        A, B = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
        w = 700
        A = A.resize((w, int(A.height * w / A.width)))
        B = B.resize((w, A.height))
        c = Image.new("RGB", (2 * w, A.height), "white")
        c.paste(label(A, f"designer · {view}"), (0, 0))
        c.paste(label(B, f"ours · {view}"), (w, 0))
        c.save(out / f"{name}_{view}_sbs.jpg", quality=88)
    A = Image.open(root / name / "designer" / "front.png").convert("RGB")
    B = Image.open(root / name / "ours" / "front.png").convert("RGB")
    k = min(400, A.width // 2)
    x, y = busiest(B, k)  # our busiest window, and the same window of the designer's render
    c = Image.new("RGB", (2 * k, k), "white")
    c.paste(label(A.crop((x, y, x + k, y + k)), "designer 100 %"), (0, 0))
    c.paste(label(B.crop((x, y, x + k, y + k)), "ours 100 %"), (k, 0))
    c.save(out / f"{name}_crop100.jpg", quality=90)
    print(name, "ok")
