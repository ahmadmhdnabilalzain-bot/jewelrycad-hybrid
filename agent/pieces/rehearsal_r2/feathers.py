"""The enamelled feathers: cells read off the photo by colour and cut into the finished gold mount.

On the back, which the photo hides, the pearl's field gets rows of the same leaf cells (a decision, see NOTES.md).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from matplotlib.colors import rgb_to_hsv
from matplotlib.path import Path as Outline
from PIL import Image, ImageDraw
from scipy import ndimage

from bench import clay as clays
from bench import photo_cells
from frame import SHOWN

DEPTH = 0.3             # mm, champleve cell
WALL = 0.25             # mm of gold between two cells
LEAST = 0.28           # mm, narrowest cell that takes enamel
# hue ranges (turns), least saturation: read on 7x zooms of the collar
COLOURS = {'enamel_green': ((0.18, 0.48), 0.30), 'enamel_red': ((0.90, 0.035), 0.32), 'enamel_blue': ((0.52, 0.75), 0.10)}
FEATHERED_PX = (590, 1030, 1050, 1625)          # box (u0, v0, u1, v1) of the bird's enamel above its legs
LEAF_PX, LEAF_PITCH_PX = (13, 30), (25, 34)     # a leaf cell on the hidden back: size and spacing


def _polygon_mask(size: tuple, outline_px: list) -> np.ndarray:
    im = Image.new('1', size)
    ImageDraw.Draw(im).polygon([(u / SHOWN, v / SHOWN) for u, v in outline_px], fill=1)
    return np.array(im)


def colour_masks(photo: Path, within: list) -> dict[str, np.ndarray]:
    """One mask per enamel colour, in the photo's own pixels, inside the outlines `within`."""
    image = Image.open(photo).convert('RGB')
    hsv = rgb_to_hsv(ndimage.gaussian_filter(np.asarray(image, float) / 255, (1.0, 1.0, 0)))
    u0, v0, u1, v1 = (int(q / SHOWN) for q in FEATHERED_PX)
    region = np.zeros(hsv.shape[:2], bool)
    region[v0:v1, u0:u1] = True
    region &= np.any([_polygon_mask(image.size, o) for o in within], 0)
    out = {}
    for name, ((h0, h1), saturation) in COLOURS.items():
        hue = hsv[..., 0]
        in_hue = (hue >= h0) & (hue <= h1) if h0 < h1 else (hue >= h0) | (hue <= h1)
        out[name] = ndimage.binary_opening(region & in_hue & (hsv[..., 1] >= saturation), iterations=1)
    return out


def back_leaves(size: tuple, field_px: list) -> dict[str, np.ndarray]:
    """Rows of leaf cells over `field_px`, colours in the photo's proportion: mostly green."""
    ims = {name: Image.new('1', size) for name in COLOURS}
    field = Outline(field_px)
    order = ['enamel_green'] * 4 + ['enamel_red', 'enamel_green', 'enamel_blue']
    us, vs = np.array(field_px).T
    count = 0
    for row, v in enumerate(np.arange(vs.min(), vs.max(), LEAF_PITCH_PX[1])):
        for u in np.arange(us.min() + (row % 2) * LEAF_PITCH_PX[0] / 2, us.max(), LEAF_PITCH_PX[0]):
            if not field.contains_point((u, v)):
                continue
            a, b = LEAF_PX[0] / 2, LEAF_PX[1] / 2
            leaf = [(u, v - b), (u + a, v - b / 3), (u + a * .7, v + b / 2), (u, v + b), (u - a * .7, v + b / 2),
                    (u - a, v - b / 3)]
            ImageDraw.Draw(ims[order[count % len(order)]]).polygon([(x / SHOWN, y / SHOWN) for x, y in leaf], fill=1)
            count += 1
    return {name: np.array(im) for name, im in ims.items()}


def _colour_of(body: trimesh.Trimesh, cam, masks: dict) -> str:
    px = np.round(cam.project(body.vertices)[0]).astype(int)
    votes = {name: int(mask[px[:, 1], px[:, 0]].sum()) for name, mask in masks.items()}
    return max(votes, key=votes.get)


def cut(metal: trimesh.Trimesh, cam, masks: dict, spare=()) -> tuple[trimesh.Trimesh, list]:
    """(metal with the cells, [(enamel material, fill mesh)]). spare: manifolds where nothing is cut."""
    union = np.any(list(masks.values()), 0)
    mm = photo_cells.signed_mm(union, cam, wall=WALL, least=LEAST)
    pad = 1.0
    solid = clays._from_mesh(metal, 0.08, np.array([metal.bounds[0] - pad, metal.bounds[1] + pad]))
    carved, fill = photo_cells.exact_cells(metal, solid, cam, mm, depth=DEPTH, spare=spare, least_web=0.25)
    near = {name: ndimage.binary_dilation(mask, iterations=4) for name, mask in masks.items()}
    fills = [(_colour_of(b, cam, near), b) for b in fill.split(only_watertight=False) if abs(b.volume) > 0.01]
    return carved, fills
