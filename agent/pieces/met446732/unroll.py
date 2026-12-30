"""The two museum views laid on the unrolled skin of the kada's head, with a grid in mm: the maps that face.py's outlines are traced on.

    python agent/pieces/met446732/unroll.py view1.jpg view2.jpg out/        # face_2.png (view 2), wrist_1.png (view 1); 20 seconds

x runs from the collar to the muzzle along the head's axis, h round the head from the middle of the face, down to the wrist side.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import map_coordinates

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

import build as kada
import face

SCALE = 75                      # px per mm
TOP = -4.                       # the first h, mm
WARP = [-9, 0, 2.2, 4.9, 6.4, 15.54], [-9.8, -.8, 1.6, 6., 7.9, 16.34]   # h read on view 1 -> h on the rough head
LENGTHS, ROUNDS = 160, 180


def points(x: np.ndarray, h: np.ndarray, side: int, length: float) -> np.ndarray:
    """The skin's points at x mm along and h mm round, on the side that view `side` shows."""
    skin = kada.rough_head(LENGTHS, ROUNDS).vertices[:LENGTHS * ROUNDS].reshape(LENGTHS, ROUNDS, 3)
    skin = np.concatenate([skin, skin[:, :1]], 1)
    y = -h + face.MIDDLE if side == 2 else np.interp(h, *WARP)
    at = np.array([x / length * (LENGTHS - 1), (y / face.ROUND % (2 * np.pi)) / (2 * np.pi) * ROUNDS])
    return np.stack([map_coordinates(skin[..., k], at, order=1) for k in range(3)], -1)


def unrolled(photo: str, side: int) -> Image.Image:
    length = kada._length(kada.head_axis(400)[0])[-1]
    x, h = np.meshgrid(np.arange(0, length, 1 / SCALE), np.arange(TOP, face.HALF, 1 / SCALE))
    camera, moved = (kada.view_2(), kada.AT_2) if side == 2 else (kada.view_1(), 0)
    px = camera.project(points(x.ravel(), h.ravel(), side, length) - moved)[0] - .5
    shot = np.asarray(Image.open(photo).convert('RGB'), float)
    flat = np.stack([map_coordinates(shot[..., k], [px[:, 1], px[:, 0]], order=1, mode='nearest') for k in range(3)], -1)
    image = Image.fromarray(flat.reshape(*x.shape, 3).clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    for mm in range(int(length) + 1):
        draw.line([(mm * SCALE, 0), (mm * SCALE, image.height)], fill=(0, 140, 255) if mm % 5 == 0 else (120, 170, 200))
        draw.text((mm * SCALE + 2, 2), str(mm), fill=(255, 0, 0))
    for mm in range(int(TOP), int(face.HALF) + 1):
        draw.line([(0, (mm - TOP) * SCALE), (image.width, (mm - TOP) * SCALE)], fill=(0, 140, 255) if mm % 5 == 0 else (120, 170, 200))
        draw.text((2, (mm - TOP) * SCALE + 1), str(mm), fill=(255, 0, 0))
    return image


if __name__ == '__main__':
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    unrolled(sys.argv[2], 2).save(out / 'face_2.png')
    unrolled(sys.argv[1], 1).save(out / 'wrist_1.png')
