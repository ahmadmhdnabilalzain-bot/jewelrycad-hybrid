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
    (108, 1252, 112, 200, G), (234, 1232, 112, 135, B), (385, 1290, 116, 165, G), (500, 1290, 102, 200, G), (640, 1278, 96, 130, G),
    (765, 1312, 94, 180, G), (882, 1322, 104, 190, G), (1010, 1318, 92, 175, R), (186, 1352, 92, 130, G), (962, 1420, 84, 130, G),
    (40, 1300, 92, 140, R),
]
# the bare gold points in the torn row under the head: middle x, y, width, height
POINTS = [(262, 735, 70, 190), (345, 770, 96, 230), (455, 765, 100, 190), (520, 720, 60, 130), (735, 770, 70, 130), (815, 830, 108, 230),
          (905, 830, 84, 190), (955, 820, 60, 170)]
NOTCH = [(585, 640), (690, 690), (655, 775), (612, 850), (572, 775), (535, 690)]      # the small V under the beak
RIM_PX, TURN = 0.25 * PX_PER_MM, 5.0                     # shown px of gold round a cell: of two feathers that lap, one rim stays
# a long drop: round shoulders near its root, drawn out to a point; x across, y along, the root first
DROP = ((0, -.5), (.26, -.40), (.42, -.24), (.50, -.06), (.48, .10), (.38, .26), (.20, .42), (0, .5), (-.20, .42), (-.38, .26), (-.48, .10),
        (-.50, -.06), (-.42, -.24), (-.26, -.40))


def shown(x, y) -> np.ndarray:
    return np.array([CROP[0] + x * CROP[2], CROP[1] + y * CROP[2]])


def _leaf(flow, x, y, wide, high, turn: float = 0.0) -> np.ndarray:
    at = shown(x, y)
    dx, dy = flow(at[None])[0]
    return feathering.leaf(at, (wide, high), np.degrees(np.arctan2(-dx, dy)) + turn)


def _feather(flow, x, y, wide, high, turn: float) -> np.ndarray:
    """A feather round a cell: the drop with a rim of even width all round, its root first."""
    at = shown(x, y)
    dx, dy = flow(at[None])[0]
    a = np.arctan2(-dx, dy) + np.radians(turn)
    drop = at + (np.array(DROP) * (wide, high)) @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    grown = feathering._grown(feathering._shape(drop), RIM_PX).to_polygons()[0]
    return np.roll(grown, -int((grown @ (drop[0] - at)).argmax()), axis=0)


def front(flow) -> list:
    """(material or None, outline in shown px), upper ones first."""
    hand, out = np.random.default_rng(8), [(None, np.array([shown(*p) for p in NOTCH]))]
    out += [(None, _leaf(flow, x, y, w * CROP[2], h * CROP[2], hand.uniform(-TURN, TURN))) for x, y, w, h in POINTS]
    for x, y, w, h, colour in sorted(CELLS, key=lambda c: (c[4] != B, c[1] + c[3] / 2)):
        out.append((colour, _feather(flow, x, y, w * CROP[2], h * CROP[2], hand.uniform(-TURN, TURN))))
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
