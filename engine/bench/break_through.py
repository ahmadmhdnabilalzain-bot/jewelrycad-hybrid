"""A hole that breaks through the outside of the metal: the build sees through where the photo shows closed metal.

    found = check(piece, photo)            # photo: cut out (its alpha), or on a plain ground, which is then cut out here
    found['problems']                      # ['hole of 0.62 mm at (312, 375) px, 0.4 mm from stone 3 (round 1.20 mm): ..', ..]
    checklist.sign_off(.., holes=found)    # problems fail the sign-off, notes say what was not settled

bench.openings compares the large openings (from 0.3 % of the piece's pixels, about 1 mm on a ring) and their size. This
finds every see-through hole of the metal down to `smallest_mm`, stones and bought parts in place, and asks the photo:

- the cut-out is clear there: the hole belongs to the piece, whatever its size (that is bench.openings' question);
- it is closed, and no colour there could be the ground seen through a hole: a problem;
- it is closed, but something there has the ground's colour, is grey or dark: a hole or a reflection. Cut-outs do close
  real openings (preprocess.FILL_HOLE fills all under 0.2 % of the piece's box, 1 mm on a ring; a dark one is taken for
  metal), so the place is named in a note: look at it. A drill in quiet yellow or rose metal fails, one in white metal or
  among reflections is nearly always such a note.

NOT measured, because one photo cannot show it: a side the photo does not show; a hole behind a stone or behind other
metal; a drill that opens the outside into a hollow or a seat with metal behind it (dark, but not see-through); a notch in
the outline; a hole so slanted to the sight line that nothing shines through.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage

from . import cutout, look, openings
from .camera import photo_mask
from .piece import Piece, as_photographed

FILLS_MM = 0.2      # a narrower gap closes in the casting (settings_pave_channel.csv AL001), so it is no hole
PHOTO_PX = 4        # a hole must be this wide in the photo before its colour can be read apart from its blurred rim
FINE_PX = 10        # the smallest hole is drawn at least this wide, or the outline of the drawing eats it
NEAR_MM = 0.2       # how far the fitted camera may put a hole beside the photo's; two holes cannot stand closer (AL001)
OPEN_SHARE = 0.25   # of the hole's area: this much ground in the photo may be an opening, less is a speck
SPOT = 0.15         # colour distance (RGB 0..1) under which two colours are the same tone
DARK = 0.15         # brightness under which a colour has no hue left


@dataclass(frozen=True)
class Photo:
    rgb: np.ndarray          # 0..1
    clear: np.ndarray        # bool: the ground, round the piece and in its openings
    ground: np.ndarray       # its colour round the piece


def read(photo) -> Photo:
    """Raises cutout.NotPlain when the piece cannot be told from its ground."""
    im = photo if isinstance(photo, Image.Image) else Image.open(photo)
    if 'A' not in im.getbands():
        im = cutout.cut(im).image
    rgb, piece = np.asarray(im.convert('RGB')), photo_mask(im)
    if piece.all() or not piece.any():
        raise ValueError(f'break_through: {_name(photo)}: the cut-out holds no {"ground" if piece.any() else "piece"}')
    black = (rgb == 0).all(-1)                   # some shop cut-outs paint the ground behind openings pure black
    return Photo(rgb / 255, ~piece | black, np.median(rgb[~piece], 0) / 255)


def smallest_mm(px_per_mm: float) -> float:
    """The narrowest hole that is judged on a photo of this scale."""
    return max(FILLS_MM, PHOTO_PX / px_per_mm)


def check(piece: Piece, photo) -> dict:
    """{'problems': [..], 'notes': [..]}: see the top of the file."""
    try:
        seen = read(photo)
    except cutout.NotPlain as e:
        return _not_checked(f'{_name(photo)}: {e}')
    laid = as_photographed(piece.shown())
    cam, (high, wide) = laid.camera, seen.clear.shape
    if abs(cam.height * wide / cam.width - high) > 1:
        return _not_checked(f'{_name(photo)} is {wide} x {high} px, the camera of {piece.order.design} was fitted on '
                            f'{cam.width} x {cam.height}')
    scale = cam.px_per_mm * wide / cam.width
    problems, unsettled = [], []
    for hole in _holes(laid, wide, scale):
        said = _photo_says(seen, hole, scale)
        if said == 'closed':
            problems.append(f'{_where(hole, laid, wide)}: the build sees through, the photo shows closed metal')
        elif said == 'a spot':
            unsettled.append(_where(hole, laid, wide))
    notes = [f'holes through the outside: checked from {smallest_mm(scale):.2f} mm where the photo looks through them, nowhere else']
    if unsettled:
        notes.append('look at the photo: hole or reflection? The build sees through at: ' + '; '.join(unsettled))
    return {'problems': problems, 'notes': notes}


def _not_checked(why: str) -> dict:
    return {'problems': [], 'notes': [f'holes through the outside were not checked: {why}']}


def _name(photo) -> str:
    return Path(getattr(photo, 'filename', None) or 'the photo').name if isinstance(photo, Image.Image) else Path(photo).name


def _covers(piece: Piece) -> list[trimesh.Trimesh]:
    """What covers a hole of the metal in the photo: a stone lies over its own drill, a chain runs through the bail."""
    more = [m for _, m in (*piece.findings, *piece.fills)]
    return [*look.gems(piece.stones), *more]


@dataclass(frozen=True)
class Hole:
    ys: np.ndarray           # its pixels in the photo
    xs: np.ndarray
    area_px: float           # in photo pixels
    width_mm: float          # of the largest circle that fits in

    @property
    def centre(self) -> np.ndarray:
        return np.array([self.xs.mean(), self.ys.mean()])


def _holes(piece: Piece, wide: int, scale: float) -> list[Hole]:
    """The see-through holes of the build that are wide enough to judge, widest first."""
    fine = int(np.ceil(max(1, FINE_PX / (smallest_mm(scale) * scale))))
    through = openings.enclosed(look.silhouette(piece.camera, piece.metal, width=wide * fine))[0] > 0
    if covers := _covers(piece):
        through &= ~look.silhouette(piece.camera, trimesh.util.concatenate(covers), width=wide * fine)
    parts, _ = ndimage.label(through)
    found = []
    for i, box in enumerate(ndimage.find_objects(parts), 1):
        inside = parts[box] == i
        width = 2 * ndimage.distance_transform_edt(np.pad(inside, 1)).max() / (fine * scale)
        if width >= smallest_mm(scale):
            ys, xs = np.nonzero(inside)
            found.append(Hole((ys + box[0].start) // fine, (xs + box[1].start) // fine, len(ys) / fine ** 2, float(width)))
    return sorted(found, key=lambda h: -h.width_mm)


def _photo_says(photo: Photo, hole: Hole, scale: float) -> str:
    """'open', 'closed' or 'a spot' (closed in the cut-out, but something there may be the ground)."""
    across = hole.width_mm * scale
    margin = int(np.ceil(max(NEAR_MM * scale, across))) + 1
    y0, x0 = max(hole.ys.min() - margin, 0), max(hole.xs.min() - margin, 0)
    window = np.s_[y0:hole.ys.max() + margin + 1, x0:hole.xs.max() + margin + 1]
    clear, rgb = photo.clear[window], photo.rgb[window]
    inside = np.zeros(clear.shape, bool)
    inside[np.minimum(hole.ys - y0, clear.shape[0] - 1), np.minimum(hole.xs - x0, clear.shape[1] - 1)] = True
    away = ndimage.distance_transform_edt(~inside)
    if (clear & (away <= NEAR_MM * scale)).sum() >= OPEN_SHARE * hole.area_px:
        return 'open'
    near, metal = away <= NEAR_MM * scale, ~clear
    round_it = metal & (away > 0) & (away <= max(NEAR_MM * scale, across))
    tone = np.median(rgb[round_it if round_it.any() else metal], 0)
    spot = _may_be_ground(rgb, photo.ground, tone) & near & metal
    return 'a spot' if spot.sum() >= OPEN_SHARE * hole.area_px else 'closed'


def _may_be_ground(rgb: np.ndarray, ground: np.ndarray, tone: np.ndarray) -> np.ndarray:
    """Pixels as a ground seen through a hole may look: its colour, too dark to say, or a grey that is not the metal's."""
    light = rgb.mean(-1)
    hue = np.linalg.norm(rgb / (light[..., None] + 1e-4) - 1, axis=-1)                # 0 = grey
    grey = hue < np.where(light < .7, cutout.TINT_SHADOW, cutout.TINT_LIT)            # in shadow it takes on the gold's
    return (_apart(rgb, ground) < SPOT) | (light < DARK) | (grey & (_apart(rgb, tone) >= SPOT))


def _apart(rgb: np.ndarray, colour: np.ndarray) -> np.ndarray:
    return np.linalg.norm(rgb - colour, axis=-1)


def _where(hole: Hole, piece: Piece, wide: int) -> str:
    x, y = hole.centre
    said = f'hole of {hole.width_mm:.2f} mm at ({x:.0f}, {y:.0f}) px'
    if not len(piece.stones):
        return said
    k = wide / piece.camera.width
    at = piece.camera.project([s.position for s in piece.stones])[0] * k
    gap = np.linalg.norm(at - hole.centre, axis=1) / (piece.camera.px_per_mm * k)
    i = int(np.argmin(gap))
    return f'{said}, {gap[i]:.1f} mm from stone {i + 1} ({piece.stones[i].name})'
