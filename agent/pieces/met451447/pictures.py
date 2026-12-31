"""The met451447 armlet's pictures, drawn from the WRITTEN standard STL: the museum's photo beside the build from the same
camera (sheet.jpg: the whole, and the clasp enlarged), the outline score, and the customer's pictures.

    python agent/pieces/met451447/pictures.py photo.jpg metal.stl out/      # from the repository's root; about 8 minutes
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as armlet
from bench import look

SIDE = 1800                     # px, one side of the sheet
CUSTOMER = 3000                 # px
SHEET = 3200                    # px on a sheet's long side at most
CLASP = (1200, 1200, 2650, 2560)                 # the clasp in the photo, px
PURE = 0.25                     # how pure a colour counts as gold: the ground is blue grey, its shadow too


def crop(cam, box: tuple, width: int):
    """The same camera, showing one box of the photo `width` px wide."""
    x0, y0, x1, y1 = box
    k = width / (x1 - x0)
    return replace(cam, focal=cam.focal * k, cx=(cam.cx - x0) * k, cy=(cam.cy - y0) * k, width=width, height=round((y1 - y0) * k))


def filled(mask: np.ndarray) -> np.ndarray:
    """The largest body of the mask, without the small gaps that ornament and dark patina leave."""
    parts, _ = ndimage.label(ndimage.binary_closing(mask, iterations=4))
    body = parts == np.bincount(parts.ravel())[1:].argmax() + 1
    holes, _ = ndimage.label(~body)
    small = np.bincount(holes.ravel()) < .003 * mask.size
    return body | (small[holes] & (holes > 0))


def fit(sheet: Image.Image) -> Image.Image:
    """No side over SHEET."""
    sheet.thumbnail((SHEET, SHEET), Image.LANCZOS)
    return sheet


def main(photo: str, stl: str, out: str) -> None:
    out = Path(out)
    metal, cam, shot = trimesh.load(stl, force='mesh'), armlet.photo_camera(), look.on_white(photo)
    small = shot.resize((1500, round(1500 * shot.height / shot.width)))
    rgb = np.asarray(small, float)
    gold, ours = filled((rgb[..., 0] - rgb[..., 2]) > PURE * rgb.max(-1)), filled(look.silhouette(cam, metal, 1500))
    seen = np.full((*ours.shape, 3), 255, np.uint8)                              # red: only the photo; blue: only the build
    seen[gold & ours], seen[gold & ~ours], seen[ours & ~gold] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(seen).save(out / 'outline.png')
    print(json.dumps({'outline overlap': round(float((gold & ours).sum() / (gold | ours).sum()), 4)}), flush=True)
    rows = []
    for name, box in (('whole', (0, 0, shot.width, shot.height)), ('clasp', CLASP)):
        c = crop(cam, box, SIDE)
        made = look.render(metal, [], c, out / name, views=('photo',), size=SIDE, room=look.photo_room(photo))
        rows.append(np.concatenate([np.asarray(im.resize((c.width, c.height), Image.LANCZOS))
                                    for im in (shot.crop(box), look.on_white(made['photo']))], 1))
        fit(Image.fromarray(rows[-1])).save(out / f'sheet_{name}.jpg', quality=93)
    fit(Image.fromarray(np.concatenate(rows))).save(out / 'sheet.jpg', quality=88)
    made = look.render(metal, [], cam, out / 'customer', views=('photo', 'front', 'side', 'back'), size=CUSTOMER, room='tent')
    for name, png in made.items():
        look.on_white(png).save(out / 'customer' / f'{name}.jpg', quality=93)


if __name__ == '__main__':
    main(*sys.argv[1:4])
