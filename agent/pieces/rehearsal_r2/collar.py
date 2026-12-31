"""The feathers on the front of the neck, each read off the photo by hand.

The enamel stops short of a feather's tip: the tip is bare chased gold. `feathering.chase(tip_share=)` does that.
Places are pixels of the neck's crop (it starts at shown 730, 890; one crop pixel is 290 / 1400 shown px).
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

from bench import feathering
from frame import mm

CROP = (730.0, 890.0, 290 / 1400)
G, R, B, Y = (f'enamel_{c}' for c in ('green', 'red', 'blue', 'yellow'))
# a cell as it shows: middle x, y, width, height, colour
CELLS = [
    (280, 785, 50, 90, G), (720, 835, 66, 130, G), (243, 880, 60, 205, R),
    (325, 920, 92, 200, G), (430, 893, 100, 175, G), (533, 920, 100, 135, R), (645, 925, 92, 110, G), (755, 955, 72, 130, G),
    (868, 975, 76, 170, G), (940, 925, 66, 160, G), (978, 1070, 52, 190, R),
    (220, 1070, 96, 210, G), (345, 1090, 104, 190, Y), (468, 1097, 112, 185, G), (582, 1150, 100, 175, G), (695, 1135, 92, 200, R),
    (815, 1140, 78, 175, Y), (925, 1150, 88, 210, G),
    (110, 1250, 110, 190, G), (232, 1228, 110, 105, B), (385, 1288, 116, 145, G), (500, 1285, 96, 190, G), (640, 1272, 84, 82, G),
    (775, 1312, 84, 160, G), (888, 1318, 100, 180, G), (1008, 1318, 88, 160, R), (200, 1325, 86, 90, G), (955, 1412, 60, 85, G),
    (42, 1300, 90, 110, R),
]
# the bare gold points in the torn row under the head: middle x, y, width, height
POINTS = [(262, 735, 70, 190), (345, 770, 96, 230), (455, 765, 100, 190), (520, 720, 60, 130), (735, 770, 70, 130), (815, 830, 108, 230),
          (905, 830, 84, 190), (955, 820, 60, 170)]
NOTCH = [(585, 640), (690, 690), (655, 775), (612, 850), (572, 775), (535, 690)]      # the small V under the beak
TIP_SHARE = 0.20                                         # of a feather's length: its bare gold tip
DRAWN = 1.28                                             # a cell loses its two sharp ends to the rim: drawn that much longer
LOW_ROW = 1240                                           # but not in the last row: the pearl's bed is close under it
RIM_PX, TURN = 5.3, 5.0                                  # shown px of gold round a cell (0.2 mm); degrees of uneven hand


def shown(x, y) -> np.ndarray:
    return np.array([CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]])


def _leaf(flow, x, y, wide, high, turn: float = 0.0) -> np.ndarray:
    at = shown(x, y)
    dx, dy = flow(at[None])[0]
    return feathering.leaf(at, (wide, high), np.degrees(np.arctan2(-dx, dy)) + turn)


def front(flow) -> list:
    """(material or None, outline in shown px), upper ones first."""
    hand, out = np.random.default_rng(8), [(None, np.array([shown(*p) for p in NOTCH]))]
    out += [(None, _leaf(flow, x, y, w * CROP[2], h * CROP[2], hand.uniform(-TURN, TURN))) for x, y, w, h in POINTS]
    for x, y, w, h, colour in sorted(CELLS, key=lambda c: (c[4] != B, c[1] + c[3] / 2)):
        turn = hand.uniform(-TURN, TURN)
        wide, high = w * CROP[2], h * CROP[2]
        long = ((DRAWN if y < LOW_ROW else 1.0) * high + 2 * RIM_PX) / (1 - TIP_SHARE)
        x, y = (shown(x, y) + flow(shown(x, y)[None])[0] * (long * TIP_SHARE / 2) - CROP[:2]) / CROP[2]
        out.append((colour, _leaf(flow, x, y, wide + 2 * RIM_PX, long, turn)))
    return out


# the collar's upper edge as it shows, left to right: uneven, and scooped to a lip under the beak
EDGE = [(150, 648), (236, 652), (300, 670), (392, 682), (482, 682), (532, 656), (590, 664), (648, 660), (692, 678), (742, 732), (800, 752),
        (880, 770), (968, 806), (1100, 850)]


def above() -> m3d.Manifold:
    """All that would stand over the collar's upper edge, right through the neck: cut off before the pearl's bed."""
    line = [mm(*shown(*p))[:2] for p in EDGE]
    top = line[0][1] + 6
    ring = [[line[0][0], top], *[p.tolist() for p in line], [line[-1][0], top]]
    return m3d.CrossSection([ring], m3d.FillRule.NonZero).extrude(24).translate([0, 0, -12])
