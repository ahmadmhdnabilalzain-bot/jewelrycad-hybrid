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
    (284, 776, 84, 110, G), (721, 822, 84, 115, G), (226, 912, 84, 160, R),
    (328, 924, 92, 185, G), (430, 898, 104, 170, G), (533, 932, 104, 150, R), (644, 922, 98, 125, G), (770, 962, 88, 130, G),
    (864, 962, 88, 185, G), (948, 938, 84, 155, G), (980, 1085, 84, 200, R),
    (222, 1075, 100, 215, G), (345, 1095, 108, 205, Y), (466, 1095, 116, 200, G), (582, 1150, 104, 195, G), (695, 1135, 100, 220, R),
    (812, 1142, 90, 200, Y), (906, 1160, 92, 215, G),
    (112, 1246, 128, 210, G), (234, 1232, 112, 135, B), (385, 1268, 116, 150, G), (500, 1268, 102, 170, G), (640, 1278, 96, 130, G),
    (765, 1312, 94, 180, G), (882, 1322, 104, 190, G), (1010, 1318, 92, 175, R), (194, 1362, 116, 165, G), (966, 1440, 104, 170, G),
    (8, 1330, 92, 160, R),
]
# bare chased gold, by hand: middle x, y, width, height; the torn row under the head, narrow strokes that run down to a point
POINTS = [(190, 742, 50, 190), (238, 735, 58, 230), (300, 712, 46, 150), (352, 760, 66, 240), (412, 748, 54, 200), (462, 770, 60, 210),
          (512, 724, 44, 140), (752, 760, 48, 130), (800, 826, 60, 210), (850, 838, 54, 230), (898, 836, 52, 200), (944, 826, 46, 170), (1000, 850, 50, 180)]
# the two flaps folded over the pearl that meet in the V under the beak
FLAPS = [((560, 628), (604, 640), (634, 690), (628, 768), (606, 838), (580, 772), (556, 700)),
         ((700, 640), (652, 640), (626, 690), (624, 768), (614, 838), (656, 782), (690, 710))]
# the fringe along the lower edge, under the last cells
FRINGE = [(70, 1440, 50, 170), (150, 1452, 48, 150), (262, 1400, 54, 190), (322, 1400, 50, 180), (440, 1392, 52, 190), (560, 1400, 54, 190), (640, 1400, 50, 160),
          (700, 1420, 50, 190), (822, 1440, 50, 190), (900, 1462, 46, 150), (1030, 1470, 48, 170)]
RIM_MM, TURN = 0.245, 4.0                                # gold round a cell; drawn 0.22 left 0.236 standing, 0.25 is asked between two
WIDER, LONGER, TOP = 1.10, 62, 1000                      # a feather runs on under those above it, this many crop px; over TOP there are none
SIDE = 0.62                                              # two cells lie side by side when their middles are nearer than this share of their length
# a lancet: blunt at its root, drawn out to a point; x across, y along, the root first
LANCET = ((0, -.5), (.26, -.47), (.42, -.37), (.50, -.20), (.48, -.02), (.37, .18), (.20, .36), (0, .5), (-.20, .36), (-.37, .18), (-.48, -.02),
          (-.50, -.20), (-.42, -.37), (-.26, -.47))


def shown(x, y) -> np.ndarray:
    return np.array([CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]])


def _lancet(flow, x, y, wide, high, turn: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(outline, its root first, in shown px; its middle; the way it points). x, y, wide, high: crop px."""
    at = shown(x, y)
    dx, dy = flow(at[None])[0]
    a = np.arctan2(-dx, dy) + np.radians(turn)
    spin = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    return at + (np.array(LANCET) * (wide * CROP[2], high * CROP[2])) @ spin, at, np.array([-np.sin(a), np.cos(a)])


def _cells(flow, hand) -> list[tuple[str, np.ndarray, m3d.CrossSection]]:
    """(colour, root, cell) in shown px. Rows lap like scales, so a cell is longer than it shows; two side by side part down
    their length."""
    drops = []
    for x, y, w, h, colour in CELLS:
        more = LONGER * (y > TOP)
        line, at, way = _lancet(flow, x, y - more / 2, w * WIDER, h + more, hand.uniform(-TURN, TURN))
        drops.append((colour, at, way, w, h * CROP[2], line))
    half, far = (RIM_MM + feathering.STEP_CLEAR_MM) * PX_PER_MM / 2, 200.0
    out = []
    for i, (colour, at, way, w, h, line) in enumerate(drops):
        cell = feathering._shape(line)
        for k, (_, other, way_2, w_2, h_2, line_2) in enumerate(drops):
            if k == i or abs((other - at) @ way) > SIDE * (h + h_2) / 2:
                continue
            if (feathering._grown(feathering._shape(line_2), 2 * half) ^ cell).is_empty():
                continue
            along = way + way_2
            along = along / np.linalg.norm(along)
            n = np.array([-along[1], along[0]])
            n = n * np.sign((other - at) @ n)
            edge = at + n * ((other - at) @ n * w / (w + w_2) - half)
            cell = cell ^ feathering._shape(np.array([edge - along * far, edge + along * far, edge + along * far - n * far, edge - along * far - n * far]))
        out.append((colour, line[0], cell))
    return out


def front(flow) -> list:
    """(material or None, outline in shown px), upper ones first. The strokes of bare gold lie under the cells, between them."""
    hand = np.random.default_rng(8)
    strokes = lambda rows: [(None, _lancet(flow, *row, hand.uniform(-TURN, TURN))[0]) for row in rows]
    out = [(None, np.array([shown(*p) for p in flap])) for flap in FLAPS]
    for colour, root, cell in sorted(_cells(flow, hand), key=lambda c: c[2].bounds()[3]):
        line = max(feathering._grown(cell, RIM_MM * PX_PER_MM).to_polygons(), key=len)
        out.append((colour, np.roll(line, -int(np.linalg.norm(line - root, axis=1).argmin()), axis=0)))
    return out + strokes(POINTS) + strokes(FRINGE)


# the collar's upper edge as it shows, left to right: uneven, and scooped to a lip under the beak
EDGE = [(150, 648), (236, 652), (300, 670), (392, 682), (482, 682), (532, 656), (590, 664), (648, 660), (692, 678), (742, 732), (800, 752),
        (880, 770), (968, 806), (1100, 850)]


def above() -> m3d.Manifold:
    """All that would stand over the collar's upper edge, right through the neck: cut off before the pearl's bed."""
    line = [mm(*shown(*p))[:2] for p in EDGE]
    top = line[0][1] + 6
    ring = [[line[0][0], top], *[p.tolist() for p in line], [line[-1][0], top]]
    return m3d.CrossSection([ring], m3d.FillRule.NonZero).extrude(24).translate([0, 0, -12])
