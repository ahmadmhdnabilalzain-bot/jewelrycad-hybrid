"""The signed metal beside the Met's originals, from the photos' own cameras: view 1 and view 2, whole and the left head.

    .venv/bin/python analysis/opus_sculptor/sheet.py view1.jpg view2.jpg out/standard.stl sheet.jpg      # view1: 15_95_33.jpg, view2: 15_95_33_2.jpg
"""
from __future__ import annotations

import sys
import tempfile

import numpy as np
import trimesh
from PIL import Image, ImageDraw

import whole
from bench import look
from bench.camera import Camera

WIDE = 1600                                                                       # px of one picture
BOXES = ((0, (170, 170, 2050, 1950)), (0, (451, 180, 1066, 718)), (1, (700, 1000, 2900, 2250)), (1, (968, 1494, 1779, 2139)))


def main(photo_1: str, photo_2: str, metal: str, out: str) -> None:
    body = trimesh.load(metal)
    seen = body, trimesh.Trimesh(body.vertices - whole.old.AT_2, body.faces, process=False)      # view 2's camera looks at AT_2
    photos, cams = [Image.open(p).convert('RGB') for p in (photo_1, photo_2)], (whole.old.view_1(), whole.old.view_2())
    rows = []
    for view, (x0, y0, x1, y1) in BOXES:
        k, c = WIDE / (x1 - x0), cams[view]
        high = int((y1 - y0) * k)
        cam = Camera(c.rot, c.dist, c.focal * k, (c.cx - x0) * k, (c.cy - y0) * k, WIDE, high)
        with tempfile.TemporaryDirectory() as tmp:
            made = look.on_white(look.render(seen[view], [], cam, tmp, views=('photo',), size=WIDE, samples=24)['photo']).convert('RGB')
        rows.append((photos[view].crop((x0, y0, x1, y1)).resize((WIDE, high), Image.LANCZOS), made.resize((WIDE, high))))
    sheet = Image.new('RGB', (2 * WIDE, sum(a.height for a, _ in rows) + 50), 'white')
    draw, y = ImageDraw.Draw(sheet), 50
    draw.text((16, 10), 'Metropolitan Museum of Art 15.95.33, public domain', fill='black', font_size=28)
    draw.text((WIDE + 16, 10), 'model, 18k yellow, polished; no hand finishing shown', fill='black', font_size=28)
    for pair in rows:
        for i, picture in enumerate(pair):
            sheet.paste(picture, (i * WIDE, y))
        y += pair[0].height
    sheet.save(out, quality=88)


if __name__ == '__main__':
    main(*sys.argv[1:5])
