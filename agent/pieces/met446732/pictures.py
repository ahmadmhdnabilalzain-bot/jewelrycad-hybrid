"""The met446732 kada's pictures, drawn from the WRITTEN standard STL: the museum's views 1 and 2 beside the build from the same
cameras (sheet.jpg), the outline score of both, and the customer's pictures.

    python agent/pieces/met446732/pictures.py view1.jpg view2.jpg metal.stl out/      # from the repository's root; about 4 minutes
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as kada
import repair
from bench import look

CUSTOMER = 3000                 # px
SHEET = 3200                    # px on a sheet's long side at most


def gold_in(shot: Image.Image, pure: tuple) -> np.ndarray:
    """Where the photo shows gold: by its colour, for the matte of engine/preprocess.py keeps the grey contact shadow."""
    rgb = np.asarray(shot.convert('RGB'), float)
    limit = np.where(np.arange(len(rgb)) < pure[0] * len(rgb), pure[1], pure[2])[:, None]     # view 2: shadow lies below, tarnish above
    mask = (rgb[..., 0] - rgb[..., 2]) > limit * rgb.max(-1)
    parts, _ = ndimage.label(ndimage.binary_closing(mask, iterations=4))
    return parts == np.bincount(parts.ravel())[1:].argmax() + 1


def whole(mask: np.ndarray) -> np.ndarray:
    """The outline alone: the openings of the pierced tube filled, the opening for the wrist kept."""
    holes, n = ndimage.label(~mask)
    small = np.bincount(holes.ravel()) < .005 * mask.size
    return mask | (small[holes] & (holes > 0))


def fit(sheet: Image.Image) -> Image.Image:
    """No side over SHEET."""
    sheet.thumbnail((SHEET, SHEET), Image.LANCZOS)
    return sheet


def main(view_1: str, view_2: str, stl: str, out: str) -> None:
    out = Path(out)
    metal = trimesh.load(stl, force='mesh')
    clasp, hinge = kada.clasp_pin() + kada.clasp_ball(), kada.hinge_joint().body('pin').solid
    x, y = kada.on_plane(kada.CLASP_AT)
    other_way = clasp.translate((-x, -y, -kada.CLASP_LOW)).rotate((180, 0, 0)).translate((x, y, kada.CLASP_LOW))       # it goes in from either side: the museum's
    pins, pins_2 = (repair.from_manifold(hinge + m) for m in (clasp, other_way))            # view 2 shows its ball below, view 1 its button
    rows, score = [], {}
    for n, photo, cam, at, held, pure in ((1, view_1, kada.view_1(), np.zeros(3), pins, (0, .38, .38)), (2, view_2, kada.view_2(), kada.AT_2, pins_2, (.65, .30, .48))):
        body, pin = (trimesh.Trimesh(m.vertices - at, m.faces, process=False) for m in (metal, held))
        shot = look.on_white(photo)
        made = look.render(body, [], cam, out / f'view_{n}', views=('photo',), size=shot.width, extras=[('yellow', pin)], room=look.photo_room(photo))
        rows.append(np.concatenate([np.asarray(shot), np.asarray(look.on_white(made['photo']).resize(shot.size, Image.LANCZOS))], 1))
        gold = whole(gold_in(shot.resize((1500, round(1500 * shot.height / shot.width))), pure))
        ours = whole(look.silhouette(cam, trimesh.util.concatenate([body, pin]), 1500))
        gold = gold[:len(ours)]
        seen = np.full((*ours.shape, 3), 255, np.uint8)                          # red: only the photo; blue: only the build
        seen[gold & ours], seen[gold & ~ours], seen[ours & ~gold] = (205, 205, 205), (230, 40, 40), (40, 80, 230)
        Image.fromarray(seen).save(out / f'outline_{n}.png')
        score[f'view {n}'] = round(float((gold & ours).sum() / (gold | ours).sum()), 4)
        fit(Image.fromarray(rows[-1])).save(out / f'sheet_{n}.jpg', quality=93)
    print(json.dumps({'outline overlap': score}), flush=True)
    wide = rows[1].shape[1]
    first = Image.fromarray(rows[0]).resize((wide, round(rows[0].shape[0] * wide / rows[0].shape[1])), Image.LANCZOS)
    fit(Image.fromarray(np.concatenate([np.asarray(first), rows[1]]))).save(out / 'sheet.jpg', quality=92)
    made = look.render(metal, [], kada.view_1(), out / 'customer', views=('photo', 'front', 'side', 'back'), size=CUSTOMER, extras=[('yellow', pins)], room='tent')
    for name, png in made.items():
        look.on_white(png).save(out / 'customer' / f'{name}.jpg', quality=93)


if __name__ == '__main__':
    main(*sys.argv[1:5])
