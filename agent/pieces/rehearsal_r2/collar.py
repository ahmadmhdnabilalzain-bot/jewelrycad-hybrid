"""The feathers on the front of the neck, each read off the photo by hand.

Mostly enamel, as in the photo: long drops lying close, each in a narrow gold rim that is drawn outwards from the cell.
Places are pixels of the neck's crop (it starts at shown 730, 890; one crop pixel is 290 / 1400 shown px).
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

from bench import feathering
from frame import PX_PER_MM, mm

CROP = (730.0, 890.0, 290 / 1400)
G, R, B, Y = (f'enamel_{c}' for c in ('green', 'red', 'blue', 'yellow'))
# a cell as it shows: middle x, y, width, height, colour. The narrowest are drawn up to 84 wide: less holds no enamel in a rim
CELLS = [
    (284, 790, 84, 130, G), (720, 835, 84, 150, G), (240, 880, 84, 210, R),
    (328, 920, 98, 215, G), (432, 893, 108, 195, G), (535, 925, 104, 165, R), (645, 925, 98, 150, G), (755, 955, 88, 165, G),
    (866, 975, 88, 190, G), (948, 930, 84, 180, G), (980, 1085, 84, 200, R),
    (222, 1075, 100, 215, G), (345, 1095, 108, 205, Y), (466, 1095, 116, 200, G), (582, 1150, 104, 195, G), (695, 1135, 100, 220, R),
    (812, 1142, 90, 200, Y), (906, 1160, 92, 215, G),
    (108, 1252, 112, 200, G), (234, 1232, 112, 135, B), (385, 1268, 116, 150, G), (500, 1268, 102, 170, G), (640, 1278, 96, 130, G),
    (765, 1312, 94, 180, G), (882, 1322, 104, 190, G), (1010, 1318, 92, 175, R), (186, 1335, 92, 125, G), (962, 1420, 84, 130, G),
    (40, 1300, 92, 140, R),
]
# the bare gold points in the torn row under the head: middle x, y, width, height
POINTS = [(262, 735, 70, 190), (345, 770, 96, 230), (455, 765, 100, 190), (520, 720, 60, 130), (735, 770, 70, 130), (815, 830, 108, 230),
          (905, 830, 84, 190), (955, 820, 60, 170)]
NOTCH = [(585, 640), (690, 690), (655, 775), (612, 850), (572, 775), (535, 690)]      # the small V under the beak
RIM_MM, WALL_MM = 0.22, 0.30                             # gold round a cell, and the one ridge that two cells share
GROWN, TURN = 1.10, 4.0                                  # the photo's cells reach to the top of their rims, ours to the foot of it
LONG = 0.40                                              # the ground is shared out in a space pressed together by this along the neck:
#                                                          two long feathers side by side part down their length
# a long drop: round shoulders near its root, drawn out to a point; x across, y along, the root first
DROP = ((0, -.5), (.30, -.44), (.46, -.26), (.50, -.06), (.47, .10), (.34, .28), (.13, .46), (0, .5), (-.13, .46), (-.34, .28), (-.47, .10),
        (-.50, -.06), (-.46, -.26), (-.30, -.44))


def shown(x, y) -> np.ndarray:
    return np.array([CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]])


def _leaf(flow, x, y, wide, high, turn: float = 0.0) -> np.ndarray:
    at = shown(x, y)
    dx, dy = flow(at[None])[0]
    return feathering.leaf(at, (wide, high), np.degrees(np.arctan2(-dx, dy)) + turn)


def _cells(flow, hand) -> list[tuple[str, np.ndarray, m3d.CrossSection]]:
    """(colour, root, cell) in shown px: each a drop, cut back where it meets its neighbours to half of the ridge they share."""
    drops = []
    for x, y, w, h, colour in CELLS:
        at = shown(x, y)
        dx, dy = flow(at[None])[0]
        a = np.arctan2(-dx, dy) + np.radians(hand.uniform(-TURN, TURN))
        q = at + (np.array(DROP) * (w * CROP[2] * GROWN, h * CROP[2] * GROWN)) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
        drops.append((colour, at, w * CROP[2], q))
    press, half, far = np.array([1.0, LONG]), WALL_MM * PX_PER_MM / 2, 200.0
    out = []
    for i, (colour, at, w, q) in enumerate(drops):
        cell = feathering._shape(q)
        for k, (_, other, wo, qo) in enumerate(drops):
            if k == i or (feathering._grown(feathering._shape(qo), 2 * half) ^ cell).is_empty():
                continue
            way = (other - at) * press
            middle = at + (other - at) * w / (w + wo)
            n = way * press                              # the line of equal distance, square to the way in the pressed space
            n = n / np.linalg.norm(n)
            along = np.array([-n[1], n[0]]) * far
            edge = middle - n * half
            cell = cell ^ feathering._shape(np.array([edge - along, edge + along, edge + along - n * far, edge - along - n * far]))
        out.append((colour, q[0], cell))
    return out


def front(flow) -> list:
    """(material or None, outline in shown px), upper ones first. The bare points of gold lie under the cells, between them."""
    hand, out = np.random.default_rng(8), [(None, np.array([shown(*p) for p in NOTCH]))]
    for colour, root, cell in sorted(_cells(flow, hand), key=lambda c: c[2].bounds()[3]):
        line = max(feathering._grown(cell, RIM_MM * PX_PER_MM).to_polygons(), key=len)
        out.append((colour, np.roll(line, -int(np.linalg.norm(line - root, axis=1).argmin()), axis=0)))
    return out + [(None, _leaf(flow, x, y, w * CROP[2], h * CROP[2], hand.uniform(-TURN, TURN))) for x, y, w, h in POINTS]


# the collar's upper edge as it shows, left to right: uneven, and scooped to a lip under the beak
EDGE = [(150, 648), (236, 652), (300, 670), (392, 682), (482, 682), (532, 656), (590, 664), (648, 660), (692, 678), (742, 732), (800, 752),
        (880, 770), (968, 806), (1100, 850)]


def above() -> m3d.Manifold:
    """All that would stand over the collar's upper edge, right through the neck: cut off before the pearl's bed."""
    line = [mm(*shown(*p))[:2] for p in EDGE]
    top = line[0][1] + 6
    ring = [[line[0][0], top], *[p.tolist() for p in line], [line[-1][0], top]]
    return m3d.CrossSection([ring], m3d.FillRule.NonZero).extrude(24).translate([0, 0, -12])
