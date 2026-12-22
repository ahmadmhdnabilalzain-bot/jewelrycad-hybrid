"""uv run python engine/bench/test_edges.py

A plate with two raised wires and a groove, seen face on. The photo is painted here in 2D from the same millimetres, not
rendered from the mesh, with uneven light, two highlights and grain.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, edges

PX_PER_MM, SIZE = 40, 720
CAM = camera.facing((SIZE, SIZE), 1 / PX_PER_MM, (SIZE / 2, SIZE / 2))
PLATE = (-7, -7, 7, 7)
WIRE_UP, WIRE_DOWN, WIRE_NEW = (-5, 3, 5, 4), (-5, -4, 5, -3), (-5, 0, -1, 1)
GROOVE = (2, -1.5, 3, 1.5)


def px(x, y):
    return SIZE / 2 + x * PX_PER_MM, SIZE / 2 - y * PX_PER_MM


def rect(box):
    (a, b), (c, d) = px(box[0], box[3]), px(box[2], box[1])
    return [a, b, c, d]


def photo() -> Image.Image:
    yy, xx = np.mgrid[:SIZE, :SIZE] / SIZE
    grey = Image.fromarray((150 + 50 * xx - 20 * yy).astype(np.uint8))        # uneven light
    d = ImageDraw.Draw(grey)
    for box in (WIRE_UP, WIRE_DOWN, GROOVE):
        d.rectangle(rect(box), fill=20)
    lum = np.asarray(grey, float)
    for (x, y), radius, gain in (((-3, -1.5), 0.5, 90), ((1, 3.5), 0.8, 120)):   # a spot on the plate, a soft one on a wire
        cx, cy = px(x, y)
        r2 = (xx * SIZE - cx) ** 2 + (yy * SIZE - cy) ** 2
        lum += gain * np.exp(-r2 / (radius * PX_PER_MM) ** 2)
    rng = np.random.default_rng(1)
    lum += gaussian_filter(rng.normal(0, 14, lum.shape), 0.8)                  # grain
    alpha = Image.new('L', (SIZE, SIZE))
    ImageDraw.Draw(alpha).rectangle(rect(PLATE), fill=255)
    out = Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8)).convert('RGBA')
    out.putalpha(alpha)
    return out


def slab(box, z0, z1) -> trimesh.Trimesh:
    x0, y0, x1, y1 = box
    return trimesh.creation.box(bounds=[[x0, y0, z0], [x1, y1, z1]])


def build(wires=(WIRE_UP, WIRE_DOWN), groove=True) -> trimesh.Trimesh:
    x0, y0, x1, y1 = PLATE
    if groove:
        a, b, c, d = GROOVE
        parts = [slab((x0, y0, a, y1), 0, 1), slab((c, y0, x1, y1), 0, 1), slab((a, y0, c, b), 0, 1),
                 slab((a, d, c, y1), 0, 1), slab(GROOVE, 0, 0.4)]
    else:
        parts = [slab(PLATE, 0, 1)]
    return trimesh.util.concatenate(parts + [slab(w, 1, 1.6) for w in wires])


def marks(line: edges.Line, box) -> bool:
    """The line lies on the outline of `box` (mm)."""
    a, b, c, d = rect(box)
    x0, y0, x1, y1 = line.box
    return x0 >= a - 8 and y0 >= b - 8 and x1 <= c + 8 and y1 <= d + 8


def main() -> None:
    im = photo()
    good = edges.compare(im, CAM, build())
    print('identical', good.score, good.photo_found, good.build_found)
    assert good.score > 0.95 and not good.missing and not good.extra, (good.missing, good.extra)

    for name, mesh, box in (('missing wire', build(wires=(WIRE_UP,)), WIRE_DOWN),
                            ('missing groove', build(groove=False), GROOVE)):
        r = edges.compare(im, CAM, mesh)
        print(name, r.score, r.photo_found, r.build_found)
        assert r.photo_found < good.photo_found - 0.05 and r.build_found > 0.95 and not r.extra, r
        assert r.missing and all(marks(q, box) for q in r.missing), r.missing
        x, y = r.missing[0].at
        assert r.image.getpixel((x, y)) == (230, 0, 0), 'the picture does not mark the missing line red'

    r = edges.compare(im, CAM, build(wires=(WIRE_UP, WIRE_DOWN, WIRE_NEW)))
    print('extra wire', r.score, r.photo_found, r.build_found)
    assert r.build_found < good.build_found - 0.05 and r.photo_found > 0.95 and not r.missing, r
    assert r.extra and all(marks(q, WIRE_NEW) for q in r.extra), r.extra
    assert r.image.getpixel(r.extra[0].at) == (0, 60, 255), 'the picture does not mark the extra line blue'

    for wrong, words in ((im.resize((360, 360)), 'camera was found on'),):
        try:
            edges.compare(wrong, CAM, build())
        except ValueError as e:
            assert words in str(e), e
        else:
            raise AssertionError('a photo of another size was accepted')
    print('ok')


if __name__ == '__main__':
    main()
