"""The bird's plumage: rows of raised enamel leaves (bench.feathering) over the collar, the mount, the thighs and the
tail. Each leaf's enamel is read off the photo at its middle; where the photo does not tell (or hides it), a mostly green
cycle. All sizes are shown px (frame.py).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import seats
import trimesh
from matplotlib.colors import rgb_to_hsv
from PIL import Image
from scipy import ndimage

from bench import feathering
from frame import SHOWN, mm

LEAF_PX, PITCH_PX = (23, 35), (24, 28)          # 0.9 x 1.3 mm, rows lapping like feathers (photo cells 0.5 x 1.0)
RIM_MM = 0.18                  # cell walls stay over the 0.18 mm plate floor
# hue (turns) and least saturation, read on 7x zooms of the collar; gold itself sits at 0.10-0.17
HUES = {'enamel_green': ((0.19, 0.48), 0.30), 'enamel_red': ((0.90, 0.035), 0.35), 'enamel_blue': ((0.52, 0.75), 0.12)}
CYCLE = ['enamel_green', 'enamel_green', 'enamel_red', 'enamel_green', 'enamel_blue', 'enamel_green', 'enamel_yellow']


def _photo_colour(hsv: np.ndarray, at_px: np.ndarray) -> str | None:
    u, v = (at_px / SHOWN).astype(int)
    patch = hsv[v - 7:v + 8, u - 5:u + 6].reshape(-1, 3)
    votes = {}
    for name, ((h0, h1), saturation) in HUES.items():
        hue = patch[:, 0]
        hit = (hue >= h0) & (hue <= h1) if h0 < h1 else (hue >= h0) | (hue <= h1)
        votes[name] = int((hit & (patch[:, 1] >= saturation)).sum())
    best = max(votes, key=votes.get)
    return best if votes[best] > 0.3 * len(patch) else None


def leaves(photo: Path, regions: list) -> list:
    """(enamel, outline in photo px) for every (region, holes) pair."""
    hsv = rgb_to_hsv(ndimage.gaussian_filter(np.asarray(Image.open(photo).convert('RGB'), float) / 255, (1, 1, 0)))
    out = []
    for region, holes in regions:
        for outline in feathering.rows(region, LEAF_PX, PITCH_PX, holes):
            name = _photo_colour(hsv, outline.mean(0)) or CYCLE[len(out) % len(CYCLE)]
            out.append((name, outline / SHOWN))
    return out


def below(v_px: float, z_from: float):
    """A spare block: everything under shown row v and in front of z (perch and feet stay as they are)."""
    top = mm(0, v_px)[1]
    box = trimesh.creation.box((80, 40, 20))
    box.apply_translation((0, top - 20, z_from + 10))
    return seats.trimesh_to_manifold(box)


def cut(metal: trimesh.Trimesh, cam, laid: list, spare=()) -> tuple[trimesh.Trimesh, list]:
    return feathering.chase(metal, cam, laid, rim_mm=RIM_MM, spare=spare)
