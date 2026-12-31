"""met450957: a 12th-13th century gold ring, cast and chased (The Metropolitan Museum of Art, 48.154.10, object
450957, Open Access). Gift of Alastair Bradley Martin, 1948.

A hexagonal table with scroll fields round a pierced quatrefoil of two interlaced dragons, a smooth dome on each
corner, carried over each shoulder by a human-headed winged figure between two beasts, on a band with chased shoulder
shields.

Sizes: the four museum views were solved together with bench.views, each camera then refitted on the build's outline
(bench.camera.refine, which also finds the lens distance); the table's layout is traced on the top view flattened to the
table (`bench.trace.unwrap`, 45 px/mm); the beasts' landmarks are measured with bench.face on sf48-154-10a.

    uv run python agent/pieces/met450957/build.py <photo folder> <out folder>

The photo folder holds the four museum views; `build(photo)` reads none of them (every number is in this file).
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))

sys.path.insert(0, str(Path(__file__).resolve().parent))

import repair  # noqa: E402
from bench import forms, solids  # noqa: E402
from bench.camera import Camera  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.forms import Ball, Limb, Shape, Stroke  # noqa: E402
from bench.piece import Piece, own_photo  # noqa: E402
from bench.prism import Prism  # noqa: E402
from bench.wires import finger_hole, one_body  # noqa: E402
from cut_photo import cut  # noqa: E402
from traced import GROUND, GROUND_LACE  # noqa: E402

BORE_MM = 21.6                       # US 12 1/4: the table's underside and the band's inside, solved from the four views
TABLE_Z = (10.8, 12.65)              # under and top face of the table
STEP_MM = 0.058
ALONG_FINGER = .955                    # the whole ring drawn in along the finger to the catalogue's depth; the hole stays round
SIMPLIFY_MM = .0004                    # the facets may leave the field by this; the file stays under DELIVER_FACES
HEX = [(12.4, 0), (7.0, 10.9), (-6.2, 10.9), (-12.4, -.1), (-6.5, -10.5), (6.8, -10.5)]     # the plate's corners, uneven as the photo's

# the photo's camera (sf48-154-10b.jpg): bench.views, then camera.refine on the build's outline (lens distance too)
CAMERA = dict(rot=[[0.99870859, 0.02908549, -0.04165554], [-0.04228083, 0.93042144, -0.36404434], [0.0281688, 0.36533544, 0.93044964]],
              dist=104.98, focal=3206.26, cx=553.67, cy=345.28, width=1140, height=893)


def rod(points, half):
    """A round stroke in any direction: its `side`, which a round section does not use, is kept off its own run."""
    p = np.asarray(points, float)
    side = np.cross(np.gradient(p, axis=0), (.53, .31, .79))
    return Limb(points, half, [tuple(v) for v in side])


# ---------------------------------------------------------------- the table

# the centre is traced on the top view laid flat (90 px a mm, the hexagon's middle at (785, 840))


def smooth(points, step=.25, closed=False):
    """A traced line as a spline, a point about every `step` mm."""
    from scipy.interpolate import splev, splprep
    p = np.asarray(points, float)
    if closed:
        p = np.r_[p, p[:1]]
    tck, _ = splprep(p.T, s=0, k=min(3, len(p) - 1), per=closed)
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    return np.stack(splev(np.linspace(0, 1, max(int(length / step), 4)), tck), 1)


# the quatrefoil frame's middle line, clockwise from the far lobe's ogee tip, read off the main photo laid flat: no two
# lobes are alike
LOBES = [
    [(.9, 8.95), (1.35, 8.55), (2.1, 8.25), (3.2, 7.4), (3.95, 6.3), (4.2, 5.4), (4.3, 4.75)],
    [(4.3, 4.75), (5.4, 4.4), (6.3, 3.85), (7.0, 3.0), (7.5, 1.9), (7.8, .9), (8.25, .3), (7.85, -.7), (7.2, -2.0),
     (6.3, -2.95), (5.2, -3.6), (4.3, -3.95)],
    [(4.3, -3.95), (4.05, -4.9), (3.5, -6.2), (2.6, -7.3), (1.4, -8.05), (.5, -8.35), (0, -8.75)],
    [(0, -8.75), (-.5, -8.4), (-1.3, -8.15), (-2.4, -7.45), (-3.25, -6.4), (-3.65, -5.2), (-3.9, -4.3)],
    [(-3.9, -4.3), (-5.0, -3.7), (-6.1, -2.85), (-6.8, -1.8), (-7.1, -.7), (-7.6, .3), (-6.85, 1.1), (-5.9, 2.55),
     (-4.8, 3.6), (-3.65, 4.25)],
    [(-3.65, 4.25), (-3.35, 5.1), (-2.85, 6.3), (-2.0, 7.35), (-.8, 8.2), (.3, 8.5), (.9, 8.95)],
]
LOBE_LINES = [smooth(lobe, .2) for lobe in LOBES]
BAND_HALF = .38                                            # the frame's flat band, half its width


def offset(points, d):
    """The line moved d mm to its left (outwards, for the lobes, which run clockwise)."""
    t = np.gradient(points, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return points + d * np.c_[-t[:, 1], t[:, 0]]


OPENING = [tuple(p) for lobe in LOBE_LINES for p in offset(lobe, -.3)[:-1]]


# the nine round piercings: (centre, length, width, turn in degrees from the x axis)
# the centre's openings and bars, traced on sf48-154-10b laid flat on the lace's face (bench.rectify.from_camera,
# 100 px/mm, s -9..9, v 10..-10): pixels of that picture
HOLES = [  # the nine plain holes: far slot, far drops, upper side pair, outer tip drops, near pair
    [(805, 282), (880, 248), (985, 222), (1010, 243), (1078, 266), (1000, 298), (885, 318), (835, 305)],
    [(692, 388), (713, 422), (700, 505), (668, 588), (622, 615), (580, 588), (596, 505), (642, 412)],
    [(1185, 332), (1233, 392), (1268, 478), (1250, 538), (1165, 548), (1118, 470), (1130, 382)],
    [(308, 828), (332, 778), (392, 722), (450, 706), (458, 772), (420, 838), (362, 853)],
    [(1342, 630), (1400, 627), (1478, 665), (1488, 700), (1440, 733), (1382, 728), (1342, 688)],
    [(200, 1002), (240, 1042), (283, 1128), (287, 1208), (250, 1228), (216, 1170), (182, 1062)],
    [(1580, 822), (1618, 882), (1618, 978), (1570, 1068), (1508, 1068), (1502, 982), (1532, 872)],
    [(690, 1530), (740, 1550), (760, 1600), (740, 1650), (690, 1670), (640, 1650), (620, 1600), (640, 1550)],
    [(1095, 1510), (1145, 1530), (1165, 1580), (1145, 1630), (1095, 1650), (1045, 1630), (1025, 1580), (1045, 1530)],
]
ALMOND_WINDOWS = [
    [(915, 408), (988, 452), (1038, 522), (1056, 600), (1046, 690), (988, 750), (900, 796), (832, 786), (778, 700),
     (768, 600), (802, 502), (860, 432)],
    [(900, 1137), (972, 1190), (1013, 1282), (1018, 1370), (978, 1448), (900, 1507), (822, 1496), (782, 1400),
     (778, 1300), (812, 1202)],
]
U_WINDOWS = [
    [(545, 952), (620, 976), (678, 1050), (713, 1150), (718, 1228), (650, 1288), (542, 1298), (452, 1258),
     (408, 1150), (416, 1042), (482, 982)],
    [(1255, 852), (1308, 930), (1328, 1050), (1308, 1158), (1220, 1198), (1122, 1198), (1048, 1130), (1055, 1090),
     (1062, 1010), (1112, 950), (1182, 882)],
]
FAR_BARS = [[(818, 503), (893, 600), (890, 640), (808, 742)], [(1008, 498), (932, 600), (940, 648), (988, 745)]]
NEAR_BARS = [[(818, 1213), (897, 1328), (978, 1442)], [(978, 1238), (897, 1328), (818, 1457)]]


U_BARS = [  # mm on the flat picture: each a bent bar, mouth up and in
    [(-2.35, -.3), (-3.2, -.75), (-3.95, -1.2), (-4.4, -1.6), (-4.45, -2.1), (-4.1, -2.5), (-3.5, -2.55), (-2.8, -2.15),
     (-1.75, -1.55)],
    [(2.35, .15), (3.1, .1), (3.7, -.2), (4.05, -.75), (4.05, -1.35), (3.65, -1.72), (3.05, -1.65), (2.4, -1.2),
     (1.75, -.75)]]


def traced(points):
    """Pixels of the flat picture -> the build's x, y, before it is drawn in along the finger."""
    return [(u / 100 - 9, (10 - v / 100) / ALONG_FINGER) for u, v in points]


LACE_TOP = 12.05                       # the lace's face, a millimetre under the frame's: it lies sunk inside its wall
FRAME_TOP = 13.0


def oval(x, y, a, b, turn, n=48):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, d = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    u, v = a * np.cos(t), b * np.sin(t)
    return np.c_[x + c * u - d * v, y + d * u + c * v]


def groove(points, half=.13, z=LACE_TOP, deep=.3):
    """A graver line in a face at height z."""
    return Stroke(line([tuple(p) for p in points], (deep, half), z + .1), 'cut', .02)


def flat(points, half, top, thick=.5):
    """A flat band lying on the lace, its face at `top`."""
    return Stroke(line([tuple(p) for p in points], (thick, half), top - thick, power=5.0), blend=.04)


def lace():
    """The centre: one flat plate sunk inside the frame and engraved all over. Nine plain holes; four windows with a
    bar across each (chevrons in the far almond, a cross in the near one, a U hook in each side oval); two straps that
    cross at the middle between a pair of curled heads; feathered wings in the side lobes."""
    z0, _ = TABLE_Z
    top = LACE_TOP
    grown = [(x * 1.02, y * 1.02) for x, y in OPENING]
    out = [Stroke(Prism(grown, z0, top, round=.15), blend=.08)]

    # the straps: each from a far quarter across the middle to the other side's near quarter
    for sx in (1, -1):
        strap = smooth([(-4.3 * sx, 4.3), (-2.5 * sx, 2.3), (-1.15 * sx, 1.15), (-.05, .4), (.95 * sx, -1.0),
                        (1.75 * sx, -2.4), (2.4 * sx, -4.2), (3.0 * sx, -5.0)], .2)
        out.append(flat(strap, .62, top + .25 + (.04 if sx > 0 else 0)))
    # the almond loops' thin bands round the far and near windows, their strands running on to the middle
    bands = [ringed(window, .34) for window in ALMOND_WINDOWS]
    for ring in bands:
        out.append(flat(ring, .34, top + .3))

    # the two curled heads flanking the crossing; what is cut on them and on the straps is the photo's own
    for sx in (1, -1):
        out.append(Stroke(oval_prism(((-1.3, .45) if sx < 0 else (1.2, .6)), 1.0, top + .34), blend=.12))
    ground = list(out)
    out.append(sunk(GROUND_LACE, lambda q: surface(ground, q)))

    # the four windows and the nine plain holes, and the dishes round the near pair
    for window in U_WINDOWS:
        out.append(groove(ringed(window, .68), .1, top, .24))        # .5 mm of rim stays between the line and the window
    for ring in ALMOND_WINDOWS + U_WINDOWS + HOLES[:-2]:
        line_ = smooth(traced(ring), .15, closed=True)
        out.append(Stroke(Prism([tuple(p) for p in line_[:-1]], z0 - 1.0, 14.0, round=.1), 'cut', .08))
    for ring in HOLES[-2:]:
        x, y = np.mean(traced(ring), 0)
        out.append(Stroke(Ball((x, y, top + .75), (1.05, 1.05, 1.0)), 'cut', .1))
        # the photo sees gold through these two: the bore narrows and slants away from the camera
        out.append(Stroke(rod([(x, y, top + .6), (x, y, top - .15), (x, y + .24, 11.4), (x, y + .42, z0 - .6)],
                              [.62, .6, .44, .33]), 'cut', .06))

    # the bars across the windows, proud of the lace
    def bar(path, half, lift=.0):
        pts = [(x, y, top - .05 + lift) for x, y in traced(path)]
        return Stroke(rod(pts, half), blend=.12)

    for path in FAR_BARS:                                           # far: two chevrons back to back  > <
        out.append(bar(path, .39))
    out.append(Stroke(Ball((*traced([(912, 620)])[0], top - .05), (.45, .5, .38)), blend=.15))   # their neck
    for k, path in enumerate(NEAR_BARS):                            # near: a true cross
        out.append(bar(path, .4, .04 * k - .02))
    for path in U_BARS:                                             # the U hooks, mouths up and in
        out.append(Stroke(line([(x, y / ALONG_FINGER) for x, y in smooth(path, .2)], (.6, .37), top + .12, power=2.6), blend=.08))
    out.append(groove([(*p,) for p in traced([(910, 575), (914, 665)])], .09, top + .33, .2))
    return out


def ringed(window, out_):
    """The closed line `out_` mm outside a traced window."""
    from shapely.geometry import Polygon

    ring = Polygon(traced(window)).buffer(out_, 8).exterior
    return np.array([ring.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, 70)])


def oval_prism(at, r, top):
    """A low round boss."""
    x, y = at
    return Prism([tuple(p) for p in oval(x, y, r, r, 0, 36)], TABLE_Z[0] + .4, top, round=.2)


def frame():
    """The quatrefoil's slim flat band; the lines beside it are the photo's own (`sunk`)."""
    out = []
    for lobe in LOBE_LINES:
        out.append(Stroke(line([tuple(p) for p in lobe], (.55, BAND_HALF), FRAME_TOP - .55, power=4.0), blend=.04))
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lobe, axis=0), axis=1))]
        for i, at in enumerate(np.arange(.4, s[-1] - .25, .56)):                          # its nicks, as uneven as the graver's
            at += .1 * np.sin(4.7 * i + s[-1])
            c, a, b = (np.array([np.interp(u, s, lobe[:, k]) for k in (0, 1)]) for u in (at, at - .2, at + .2))
            d = (b - a) / np.linalg.norm(b - a)
            n = np.array([-d[1], d[0]])
            slant = .13 * np.sin(2.9 * i + 1)
            out.append(Stroke(line([tuple(c - .5 * n - slant * d), tuple(c + .5 * n + slant * d)], [(.2, .12), (.24, .15)],
                                   FRAME_TOP + .03), 'cut', .02))
    return out


def line(points, half, z, power=2.0, side=(0, 0, 1)):
    """A stroke's form through (x, y) points at height z (one, or one per point)."""
    z = np.broadcast_to(np.asarray(z, float), (len(points),))
    if isinstance(half, tuple):                   # one section (up and down, across) for the whole line
        half = np.tile(half, (len(points), 1))
    return Limb([(x, y, h) for (x, y), h in zip(points, z)], half, side, power)


GROUND_PX = 40                          # pixels a mm of the sunk ground's own map
GROUND_DEEP = .38                       # its depth where it is wide; a fine line stays shallower
GROUND_EDGE = (.11, -.13)               # its rounded wall, from the scroll's shoulder to the floor, mm from the outline


def on_frame(points):
    """For every point: does it lie on the quatrefoil's raised band?"""
    from scipy.spatial import cKDTree

    near, _ = cKDTree(np.concatenate(LOBE_LINES)).query(points)
    return near < BAND_HALF + .06


def surface(ground, points):
    """How high the metal of `ground` stands at each (x, y) of the lace."""
    z = np.arange(LACE_TOP - .1, FRAME_TOP, .04)
    q = np.concatenate([np.c_[points, np.full(len(points), h)] for h in z])
    inside = (forms.distance(ground, q) < 0).reshape(len(z), -1)
    top = len(z) - 1 - inside[::-1].argmax(0)
    return np.where(inside.any(0), z[top], LACE_TOP)


def sunk(outlines, high):
    """The ground between the scrolls and every graver's line as one cut, from their traced outlines (traced.py). high:
    a function (x, y) -> the height of the metal that is cut there."""
    from scipy import ndimage
    from skimage.draw import polygon2mask

    half = np.array([13.0, 12.0])
    size = tuple((2 * half * GROUND_PX).astype(int))
    dark = np.zeros(size, bool)
    for ring in outlines:
        q = (np.asarray(ring) + half) * GROUND_PX
        lo = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
        n = np.minimum(np.ceil(q.max(0)).astype(int) + 2, size) - lo
        dark[lo[0]:lo[0] + n[0], lo[1]:lo[1] + n[1]] ^= polygon2mask(tuple(n), q - lo)
    away = (ndimage.distance_transform_edt(~dark) - ndimage.distance_transform_edt(dark)) / GROUND_PX
    away = ndimage.gaussian_filter(away, 1.6)
    every = 6                                                         # the height is asked for on a coarser map
    gx, gy = (np.arange(0, n, every) / GROUND_PX - h for n, h in zip(size, half))
    levels = high(np.stack(np.meshgrid(gx, gy, indexing='ij'), -1).reshape(-1, 2)).reshape(len(gx), len(gy))

    def distance(p):
        at = ((p[:, :2] + half) * GROUND_PX).T
        d = ndimage.map_coordinates(away, at, order=1, mode='nearest')
        z = ndimage.map_coordinates(levels, at / every, order=1, mode='nearest')
        t = np.clip((GROUND_EDGE[0] - d) / (GROUND_EDGE[0] - GROUND_EDGE[1]), 0, 1)
        floor = z - GROUND_DEEP * t * t * (3 - 2 * t) + .3 * np.maximum(d - GROUND_EDGE[0], 0)
        return np.maximum((floor - p[:, 2]) * .4, d - .4)

    ends = np.concatenate([np.asarray(r) for r in outlines])
    return Stroke(Shape(distance, np.array([[*(ends.min(0) - .1), LACE_TOP - .5], [*(ends.max(0) + .1), 14.0]])), 'cut', .03)


def table():
    z0, z1 = TABLE_Z
    plate = [(x * .975, y * .975) for x, y in HEX]
    out = [Stroke(Prism(plate, z0, z1, holes=(OPENING,), round=.22))]
    out += frame()
    out += lace()
    out.append(sunk(GROUND, lambda q: np.where(on_frame(q), FRAME_TOP, z1)))
    # the outer fillet's fine nicks, uneven; its lines are among the traced ones
    ring = np.array([(x * .945, y * .945) for x, y in [*HEX, HEX[0]]])
    for a, b in zip(ring, ring[1:]):
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        for i, at in enumerate(np.arange(1.3, np.linalg.norm(b - a) - 1.2, .52)):
            c = a + d * (at + .09 * np.sin(5.1 * i))
            slant = .1 * np.sin(3.3 * i + 1)
            out.append(Stroke(line([tuple(c - .3 * n - slant * d), tuple(c + .34 * n + slant * d)], [(.2, .08), (.3, .12)], z1 + .06),
                              'cut', .02))
    return out


def table_edges():
    """The six side faces: two chased lines with slanting leaf strokes between, a flat mount in the middle of the far
    and of the near side, and the six corner domes."""
    z0, z1 = TABLE_Z
    plate = np.array(HEX, float) * .975
    out = []
    for a, b in zip(plate, np.roll(plate, -1, 0)):
        d = (b - a) / np.linalg.norm(b - a)
        length = np.linalg.norm(b - a)
        for z in (z0 + .4, z1 - .4):
            out.append(Stroke(line([tuple(a + d), tuple(b - d)], .13, z), 'cut', .03))
        for at in np.arange(1.7, length - 1.6, .85):
            lean = .45 if at < length / 2 else -.45
            out.append(Stroke(line([tuple(a + d * at), tuple(a + d * (at + lean))], .12, [z0 + .55, z1 - .55]), 'cut', .03))
    for sy in (1, -1):                        # a flat trapezoid, wider below, within the plate's thickness
        y = sy * 10.42
        out.append(Stroke(Limb([(0, y, z0 + .45), (0, y, z1 - .45)], [(2.15, .42), (1.4, .42)], (1, 0, 0), 5.0),
                          blend=.04))
        face = y + sy * .42
        for sx in (1, -1):
            curl = [(sx * .2, z0 + .5), (sx * .8, z0 + .65), (sx * 1.05, z0 + 1.15), (sx * .65, z0 + 1.3)]
            out.append(Stroke(rod([(u, face, z) for u, z in curl], .12), 'cut', .03))
            out.append(Stroke(rod([(sx * 1.75, face, z0 + .25), (sx * 1.15, face, z1 - .25)], .12), 'cut', .03))
    for x, y in HEX:
        out += dome(x, y)
    return out


def dome(x, y):
    """A corner's smooth knob: a rounded cap on the corner, wrapping down over the side face, two nicks on that face.
    The two side-corner knobs are also the knobs of the capped heads below them."""
    z0, z1 = TABLE_Z
    if y == 0:                                                        # a plump knob standing on the cap, its foot in the plate
        s = np.sign(x)
        return [Stroke(Ball((s * 10.95, -.1, 13.25), (1.3, 1.3, 1.2)), blend=.08),
                Stroke(rod([(s * 10.2, -.1, z1 - .6), (s * 11.2, -.1, z1 + .1)], [1.0, 1.1]), blend=.2)]
    d = np.array([x, y, 0.0]) / np.hypot(x, y)
    t = np.array([-d[1], d[0], 0.0])
    c = np.array([x, y, 0.0]) - .55 * d            # seated on the plate's corner

    def at(out_, side, z):
        return tuple(c + out_ * d + side * t + (0, 0, z))

    # an upright block with rounded edges over the plate's whole height, its top swelling over the plate
    out = [Stroke(Limb([at(0, 0, z) for z in (z0 - .2, z0 + .35, z0 + 1.1, z1 - .1)],
                       [(1.0, .75), (1.32, 1.0), (1.4, 1.1), (1.4, 1.1)], tuple(t), 2.7), blend=.12),
           Stroke(Ball(at(0, 0, z1 - .1), (1.42, 1.15, .95), (tuple(t), tuple(d), (0, 0, 1))), blend=.15)]
    for k in (1, -1):
        out.append(Stroke(rod([at(1.08, .8 * k, z0 + 1.5), at(1.1, .3 * k, z0 + .8), at(1.02, .55 * k, z0 + .4)], .11),
                          'cut', .02))
    return out


# ---------------------------------------------------------------- what the shoulder's photo gives

# Traced on sf48-154-10a (one shoulder, seen from outside and 28 degrees above). A pixel of it and a distance from the
# finger's axis are one place; the distances were solved from the same marks on 48.154.10 (28 to 58 degrees, apart
# enough to measure depth) and held against the main photo. The other shoulder mirrors it.
SHOULDER_CAMERA = dict(rot=[[-0.17483011, 0.98439903, -0.01972421], [-0.46493705, -0.06488436, 0.88296649],
                            [0.86790599, 0.16354702, 0.46902713]],
                       dist=183.85, focal=5718.21, cx=489.06, cy=593.23, width=960, height=1105)


@lru_cache(maxsize=None)
def shoulder_ray(u, v):
    cam = Camera(**{**SHOULDER_CAMERA, 'rot': np.array(SHOULDER_CAMERA['rot'])})
    eye, way = cam.rays(np.array([float(u), float(v)]))
    return np.ravel(eye), np.ravel(way)


def place(u, v, x):
    """The design place (before the ring is drawn in along the finger) at x from the axis which the shoulder's photo
    has at pixel (u, v)."""
    eye, way = shoulder_ray(u, v)
    q = eye + way * (x - eye[0]) / way[0]
    return (float(x), float(q[1] / ALONG_FINGER), float(q[2]))


# ---------------------------------------------------------------- the band

PHI = [0, 30, 55, 72, 80, 90, 100, 112, 130]           # degrees from the bottom of the ring
R_IN = [BORE_MM / 2] * 9                              # one broad plain face inside, flush with the liners
R_OUT = [13.3, 13.3, 13.25, 13.25, 13.35, 13.5, 13.65, 13.7, 13.5]      # on its middle line
CROWN = .85                                           # the edges lie this much lower: sf48-154-10c shows them thin
HALF_WIDTH = [2.65, 2.8, 3.3, 3.8, 4.2, 5.0, 6.7, 7.9, 7.9]
TOP_Y = [0, 2.0, 3.3, 5.0, 7.6, 9.0]                  # the shield's upper edge: its height over |y|
TOP_Z = [5.7, 5.0, 4.3, 4.45, 5.1, 5.1]


def band_distance(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, z)
    phi = np.degrees(np.arctan2(np.abs(x), -z))
    r_in, r_out, hw = (np.interp(phi, PHI, t) for t in (R_IN, R_OUT, HALF_WIDTH))
    r_out = r_out - CROWN * np.minimum(np.abs(y) / hw, 1) ** 2
    half = (r_out - r_in) / 2
    u, w = np.abs(r - (r_out + r_in) / 2) / half, np.abs(y) / hw
    d = ((u ** 3.2 + w ** 3.2) ** (1 / 3.2) - 1) * np.minimum(half, hw)
    top = z - np.interp(np.abs(y), TOP_Y, TOP_Z)
    k = .35
    return np.maximum(d, top) + np.maximum(k - np.abs(d - top), 0) ** 2 / (4 * k)


# casting change: the museum ring's finger hole is open in the two upper corners, between table and shoulder. A liner
# behind each head carries the hoop round (final_check band.closed) and holds the table; the head hides it from the front
LINER_R, LINER_T, LINER_W = BORE_MM / 2, 1.35, 5.8
LINER_DEG = (22, 70)                  # from the top of the ring


def liner(sx):
    a = np.radians(np.linspace(*LINER_DEG, 12))
    r = LINER_R + LINER_T / 2
    pts = [(sx * r * np.sin(u), 0.0, r * np.cos(u)) for u in a]
    return Stroke(Limb(pts, np.tile((LINER_W / 2, LINER_T / 2), (len(pts), 1)), (0, 1, 0), 4.0), blend=.3)


def on_band(sx, y, z, lift=0.0):
    """The place on the outer face of the band's side `sx` at (y along the finger, z up), `lift` mm proud of it."""
    x = 13.0
    for _ in range(4):
        phi = np.degrees(np.arctan2(x, -z))
        r = np.interp(phi, PHI, R_OUT)
        hw = np.interp(phi, PHI, HALF_WIDTH)
        r = r - CROWN * min(abs(y) / hw, 1) ** 2
        half = (r - np.interp(phi, PHI, R_IN)) / 2
        skin = r - half + half * max(1 - min(abs(y) / hw, .98) ** 3.2, 0) ** (1 / 3.2)
        x = np.sqrt(max(skin ** 2 - z ** 2, 1.0))
    r = np.hypot(x, z) + lift
    k = r / np.hypot(x, z)
    return (sx * x * k, y, z * k)


def on_shield(sx, pixels, lift=0.0, within=1.0):
    """Pixels of the shoulder's photo laid on the band's outer face. The picture's middle line leaves the ring's a little
    below the shield (the camera's own error, measured on the tongue): taken out. within: no further out than this share
    of the band's half width, so that a raised line ends on the metal."""
    out = []
    for u, v in pixels:
        x = 13.4
        for _ in range(25):
            _, y, z = place(u, v, x)
            y -= np.interp(z, [-5.5, -2.5, 1.0], [.75, .25, -.1])
            wide = within * np.interp(np.degrees(np.arctan2(x, -z)), PHI, HALF_WIDTH)
            y = float(np.clip(y, -wide, wide))
            x += .6 * (abs(on_band(1, y, z)[0]) - x)
        out.append(on_band(sx, y, z, lift))
    return out


def chased(sx, pixels, half, lift=0.0, op='cut', blend=.04):
    return Stroke(rod(on_shield(sx, pixels, lift, .84 if op == 'add' else 1.0), half), op, blend)


def turned(u, v, r0, r1, turns, start, n=34):
    """A graver's spiral round pixel (u, v), from radius r0 to r1 (pixels)."""
    t = np.linspace(0, 1, n)
    a, r = start + t * turns * 2 * np.pi, r0 + (r1 - r0) * t
    return list(zip(u + r * np.cos(a), v + r * .92 * np.sin(a)))


def nicks(sx, one, other, count, half=.12, lift=.0):
    """Short cuts between two lines, slightly uneven, as a graver leaves them."""
    t = np.linspace(0, 1, 30)
    a, b = (np.stack([np.interp(t, np.linspace(0, 1, len(q)), [p[k] for p in q]) for k in (0, 1)], 1) for q in (one, other))
    out = []
    for i, k in enumerate(np.linspace(.03, .97, count)):
        j = k + .012 * (-1) ** i
        p, q = ([float(np.interp(m, t, c[:, w])) for w in (0, 1)] for c, m in ((a, j), (b, k + .02)))
        out.append(chased(sx, [p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), q], [half * .8, half, half * .6], lift, 'cut', .02))
    return out


def shield(sx):
    """One shoulder's chased face, traced on its photo: a standing horseshoe loop with its end turned in, nicked arcs round
    it, a spiral each side, a nicked collar over them, and under a double ridge a tongue between two scroll panels."""
    out = []
    # the loop stands more than its own thickness off the plate, round a sunk floor
    loop = [(404, 809), (424, 801), (441, 787), (448, 762), (438, 737), (413, 723), (385, 723), (364, 739), (356, 768),
            (362, 799), (378, 822), (392, 831)]
    high = np.array([.15, .3, .55, .75, .8, .8, .8, .75, .65, .45, .2, .0])
    for part, half in ((.35, .4), (1.0, .34)):
        at = [on_shield(sx, [q], h * part)[0] for q, h in zip(loop, high)]
        out.append(Stroke(rod(at, half), blend=.1))
    out.append(Stroke(Ball(on_shield(sx, [(398, 766)], .25)[0], (.95, .85, 1.0)), 'cut', .12))
    out.append(chased(sx, [(405, 752), (425, 768), (436, 756)], .11, -.45, 'cut', .02))
    # the nicked arcs that sweep round it into the ridge
    r0, r1 = [(438, 698), (458, 722), (464, 757), (455, 797), (432, 830)], [(452, 684), (479, 715), (487, 757), (474, 796), (444, 838)]
    l0, l1 = [(352, 700), (337, 722), (338, 754), (346, 782), (364, 812)], [(338, 688), (317, 712), (314, 746), (324, 778), (346, 808)]
    for line_ in (r0, r1, l0, l1):
        out.append(chased(sx, line_, [.1, .16, .17, .16, .1]))
    out += nicks(sx, r0, r1, 13) + nicks(sx, l0, l1, 9)
    # a spiral each side, an outer sweep round each
    out.append(chased(sx, turned(541, 742, 27, 5, 2.3, 2.6), .14))
    out.append(chased(sx, [(504, 772), (499, 746), (511, 723), (540, 711), (572, 716), (585, 730), (578, 762)], [.1, .15, .16, .16, .15, .12, .1]))
    out.append(chased(sx, turned(280, 712, 26, 5, 2.3, .5), .14))
    out.append(chased(sx, [(266, 683), (246, 699), (243, 726), (256, 752), (276, 768), (296, 780)], [.12, .17, .17, .15, .13, .08]))
    # the corners' curls and the stems that run in to the middle
    out.append(chased(sx, [(208, 664), (212, 653), (226, 652), (235, 664), (229, 683), (224, 700), (231, 722)], .14))
    out.append(chased(sx, [(606, 716), (592, 703), (574, 700), (561, 707), (548, 703)], .14))
    out.append(chased(sx, [(440, 690), (470, 702), (505, 706), (535, 698), (562, 694)], [.09, .15, .17, .14, .08]))
    out.append(chased(sx, [(375, 676), (345, 680), (322, 692), (306, 684)], [.09, .15, .16, .1]))
    # the collar under the openings: a line and a row of nicks along the edge
    for edge, under in (([(268, 650), (296, 666), (330, 668), (362, 660)], [(264, 662), (294, 680), (330, 682), (366, 672)]),
                        ([(430, 658), (462, 674), (505, 682), (552, 672)], [(424, 672), (458, 688), (505, 697), (558, 686)])):
        out.append(chased(sx, under, .15))
        out += nicks(sx, edge, under, 11, .13)
    # the smooth apron ends in a double ridge that dips to the middle
    for ridge, line_ in (([(276, 794), (300, 814), (345, 838), (385, 857), (408, 866)], [(270, 776), (308, 806), (352, 829), (392, 847), (414, 855)]),
                         ([(562, 805), (532, 822), (484, 844), (446, 860), (426, 866)], [(572, 788), (526, 812), (478, 833), (442, 848), (426, 854)])):
        out.append(chased(sx, ridge, [.14, .27, .3, .3, .28], .08, 'add', .1))
        out.append(chased(sx, line_, .13, .02))
        out.append(chased(sx, [(u, v + 14) for u, v in ridge], .2, .0))
    # the tongue between the panels
    out.append(chased(sx, [(424, 868), (428, 892), (432, 918), (434, 934)], [.62, .58, .55, .6], .08, 'add', .08))
    for u in (-7, 8):
        out.append(chased(sx, [(424 + u, 878), (428 + u, 897), (432 + u, 915)], .11, .62, 'cut', .03))
    for side in (((397, 874), (400, 897), (404, 916)), ((454, 868), (460, 893), (464, 916))):
        out.append(chased(sx, side, .18))
    # the panels: a scroll in each, feather lines round it
    out.append(chased(sx, turned(520, 885, 27, 5, 2.0, 3.4), .15))
    out.append(chased(sx, [(484, 862), (478, 885), (488, 908), (520, 915), (548, 905)], [.1, .16, .17, .16, .1]))
    out.append(chased(sx, [(500, 853), (530, 846), (556, 832)], .14))
    out.append(chased(sx, turned(360, 878, 20, 4, 1.8, .2), .14))
    out.append(chased(sx, [(312, 838), (338, 846), (372, 858), (388, 872)], [.1, .15, .16, .1]))
    out.append(chased(sx, [(336, 894), (360, 906), (390, 910)], [.1, .16, .1]))
    # the ledge under them and the lower field
    out.append(chased(sx, [(350, 921), (395, 922), (450, 922), (505, 922), (556, 921)], .17, .0))
    out.append(chased(sx, [(352, 935), (396, 936), (450, 937), (505, 936), (562, 934)], .32, .1, 'add', .1))
    out += nicks(sx, [(362, 930), (450, 931), (552, 929)], [(364, 943), (450, 944), (556, 942)], 12, .13, .3)
    out.append(chased(sx, turned(402, 962, 15, 3, 1.6, .4), .15))
    out.append(chased(sx, turned(496, 962, 16, 3, 1.6, 2.7), .15))
    out.append(chased(sx, [(370, 958), (384, 976), (410, 984), (440, 978), (452, 960)], [.1, .16, .17, .16, .1]))
    out.append(chased(sx, [(540, 956), (528, 974), (502, 984), (470, 980), (458, 962)], [.1, .16, .17, .16, .1]))
    return out


def hoop_point(deg, y, lift=0.0):
    a = np.radians(deg)
    r = np.interp(abs(deg), PHI, R_OUT) + lift - CROWN * min(abs(y) / np.interp(abs(deg), PHI, HALF_WIDTH), 1) ** 2
    return (r * np.sin(a), y, -r * np.cos(a))


def hoop():
    """The lower hoop's chasing: a border line each edge and a running vine, a curl and two leaves to each turn."""
    out = []
    width = lambda deg: np.interp(abs(deg), PHI, HALF_WIDTH)
    for sy in (1, -1):                                            # a notched border, no line along the edge
        for d in np.arange(-56, 57, 6.0):
            out.append(Stroke(rod([hoop_point(d - 1.2, sy * (width(d) - .95)), hoop_point(d + 1.2, sy * (width(d) - .3))],
                                  [.17, .24]), 'cut', .03))
    vine = np.linspace(-56, 56, 90)
    out.append(Stroke(rod([hoop_point(d, .75 * np.sin(np.radians(d) * np.pi / np.radians(16))) for d in vine], .23),
                      'cut', .04))
    for k, deg in enumerate(np.arange(-48, 49, 16)):
        side = 1 if k % 2 == 0 else -1
        y0 = -side * .5
        t = np.linspace(0, 1, 22)
        turn = side * (np.pi / 2 - t * 1.6 * np.pi)
        rad = .95 * (1 - .5 * t)
        pts = [hoop_point(deg + np.degrees(r * np.cos(w) / 13.2), y0 + r * np.sin(w)) for r, w in zip(rad, turn)]
        out.append(Stroke(rod(pts, .21), 'cut', .04))
        for lean_ in (-1, 1):
            out.append(Stroke(rod([hoop_point(deg + lean_ * 4.0, side * .5), hoop_point(deg + lean_ * 6.5, side * 1.2),
                                   hoop_point(deg + lean_ * 5.5, side * 1.85)], [.17, .25, .16]), 'cut', .03))
    return out


def band():
    box = np.array([[-15.0, -8.4, -13.3], [15.0, 8.4, 6.2]])
    return [Stroke(Shape(band_distance, box), blend=.15), liner(1), liner(-1)] + shield(1) + shield(-1) + hoop()


# ---------------------------------------------------------------- the figures on the shoulders

HEAD = np.array([11.75, -.15, 9.75])
HEAD_HALF = np.array([2.1, 3.5, 4.75])
CROWN_HALF = 3.15                     # the egg's half height above its middle: the cap ends under the table's dome
TILT = 0.24                           # the face looks a little upwards: the chin stands out, the brow draws back
CAP_LIFT = .32                        # the cap stands this much proud of the face under its brim


def lean(sx, x, y, z):
    """A place of a head on side sx: x out from the finger's axis before the tilt."""
    return (sx * (x + TILT * (HEAD[2] - z)), y, z)


def face_x(y, z, lift=0.0):
    """The front of the long tilted egg that is head and cap at (y, z), from the finger's axis; past its edge, the edge's
    own depth. The jaw is fuller than the egg."""
    a, b, c = HEAD_HALF
    c = CROWN_HALF if z > HEAD[2] else c
    left = max(1 - abs((y - HEAD[1]) / b) ** 2.3 - abs((z - HEAD[2]) / c) ** 2.6, 0)
    return HEAD[0] + TILT * (HEAD[2] - z) + a * left ** (1 / 2.3) + lift


def on_face(sx, pixels, lift=0.0):
    """The traced pixels laid on the face, `lift` mm proud of it."""
    out = []
    for u, v in pixels:
        x = 13.5
        for _ in range(30):
            _, y, z = place(u, v, x)
            x += .5 * (face_x(y, z, lift) - x)
        out.append((sx * x, y, z))
    return out


def head_distance(p):
    """The egg itself, and the cap as the part of it above the brim, standing proud."""
    a, b, c = HEAD_HALF
    x, y, z = np.abs(p[:, 0]), p[:, 1] - HEAD[1], p[:, 2] - HEAD[2]
    x = x - HEAD[0] - TILT * -z
    c = np.where(z > 0, CROWN_HALF, c)

    def egg(grow):
        s = (np.abs(x / (a + grow)) ** 2.3 + np.abs(y / (b + grow * .4)) ** 2.3 + np.abs(z / (c + grow * .5)) ** 2.6) ** (1 / 2.3)
        return (s - 1) * a

    brim = 11.0 + .1 * y                                        # its lower edge, a little higher on the right
    return np.minimum(egg(0.0), np.maximum(egg(CAP_LIFT), brim - p[:, 2]))


EYES = (  # left, right in the photo: brow, upper lid, lower lid, pupil
    dict(brow=[(300, 497), (320, 481), (345, 477), (364, 486)], fold=[(316, 497), (335, 491), (356, 497)],
         upper=[(310, 520), (322, 508), (338, 505), (352, 509), (362, 520)],
         lower=[(310, 522), (322, 533), (340, 536), (362, 524)], pupil=(337, 521)),
    dict(brow=[(388, 490), (408, 483), (435, 486), (456, 500)], fold=[(396, 502), (418, 497), (444, 504)],
         upper=[(391, 526), (404, 515), (422, 511), (438, 515), (452, 526)],
         lower=[(391, 528), (405, 538), (424, 541), (452, 529)], pupil=(421, 525)))


def figure(sx):
    """One shoulder: a capped head with its face, a wing each side and a serpent each side whose curled head stands
    under the table's edge."""
    egg = np.array([[-15.2, -4.2, 4.6], [15.2, 4.2, 14.7]])
    egg[1 if sx < 0 else 0, 0] = -9.2 if sx < 0 else 9.2
    out = [
        Stroke(Shape(head_distance, egg), blend=.15),
        Stroke(rod([(sx * 12.3, -.1, 7.2), (sx * 12.1, 0, 4.4)], [1.7, 1.3]), blend=.3),              # neck, into the band
        # the collar's point under the chin
        Stroke(Limb([(sx * 12.6, -.1, 5.9), (sx * 13.1, 0, 4.9), (sx * 13.5, 0, 3.9)], [(1.5, .9), (1.0, .7), (.35, .4)],
                    (0, 1, 0), 2.4), blend=.2),
        # the coif: a line round the face inside the head's outline, from the brim round under the chin
        Stroke(rod(on_face(sx, [(288, 470), (289, 510), (300, 555), (322, 596), (352, 625), (385, 634), (420, 624),
                                (450, 597), (474, 556), (486, 512), (486, 474)]), .17), 'cut', .05),
        Stroke(rod(on_face(sx, [(282, 467), (310, 465), (350, 466), (395, 467), (440, 472), (496, 475)], .08), .14),
               'cut', .05),                                                     # just clear of the brim, which stays a sound lip
        # the nose: a narrow ridge from the brow, its wings, the deep corners beside its root
        Stroke(rod(on_face(sx, [(374, 478), (376, 515), (378, 548), (379, 563)], .08),
                   [(.26, .26), (.3, .3), (.38, .4), (.42, .42)]), blend=.2),
        # the mouth: one cut between two short upright ones
        Stroke(rod(on_face(sx, [(354, 582), (367, 583), (383, 585), (398, 585)], .0), .17), 'cut', .04),
        Stroke(rod(on_face(sx, [(352, 574), (352, 590)], .04), [.1, .13]), 'cut', .03),
        Stroke(rod(on_face(sx, [(400, 577), (400, 593)], .04), [.1, .13]), 'cut', .03),
    ]
    for eye in EYES:
        out += [Stroke(rod(on_face(sx, eye['brow'], .03), [.16, .24, .24, .16]), blend=.12),
                Stroke(rod(on_face(sx, eye['fold'], .02), [.12, .22, .12]), 'cut', .05),
                Stroke(rod(on_face(sx, eye['upper'], .0), .16), blend=.06),
                Stroke(rod(on_face(sx, eye['lower'], .0), .14), blend=.06),
                Stroke(Ball(on_face(sx, [eye['pupil']], -.24)[0], (.36, .55, .3)), blend=.05),
                Stroke(Ball(on_face(sx, [eye['pupil']], .14)[0], (.14, .2, .14)), 'cut', .03)]
    # the cap: its crest folded over to one side with a deep notch, a leaf mark, a row of nicks over the brim
    crown = [((374, 392), (371, 408), (376, 428)), ((330, 394), (341, 388), (354, 396)), ((326, 409), (343, 414))]
    for path, half in zip(crown, (.17, .23, .18)):
        out.append(Stroke(rod(on_face(sx, path, CAP_LIFT), half), 'cut', .04))
    out.append(Stroke(rod(on_face(sx, [(392, 408), (404, 392), (430, 386), (458, 394), (476, 414)], CAP_LIFT + .02),
                          [.2, .32, .36, .32, .2]), blend=.15))                                               # the folded crest
    out.append(Stroke(rod(on_face(sx, [(410, 402), (420, 414), (442, 416), (470, 424)], CAP_LIFT + .06),
                          [.2, .27, .25, .15]), 'cut', .04))
    for u, v in ((304, 432), (317, 435), (331, 432), (344, 428)):
        out.append(Stroke(rod(on_face(sx, [(u, v), (u + 6, v - 4)], CAP_LIFT + .0), .15), 'cut', .02))
    for sy in (1, -1):
        out += wing(sx, sy) + serpent(sx, sy)
    return out


# (pixel of sf48-154-10a, distance from the axis); sy 1 is the photo's right
WING = {1: [((500, 556), 12.0), ((540, 592), 12.75), ((585, 632), 13.1), ((628, 668), 13.15), ((662, 692), 12.85)],
        -1: [((290, 534), 12.0), ((250, 553), 12.55), ((212, 575), 12.9), ((178, 600), 12.85), ((158, 622), 12.6)]}
WING_HALF = {1: [1.2, 1.24, 1.2, 1.05, .75], -1: [1.42, 1.32, 1.22, 1.05, .72]}


def wing(sx, sy):
    """A flat strap from behind the cheek to the serpent's bend: long grooves, a nicked upper edge."""
    p = np.array([place(*q, x) for q, x in WING[sy]]) * (sx, 1, 1)
    run = np.gradient(p, axis=0)
    run /= np.linalg.norm(run, axis=1)[:, None]
    face = np.array([.88 * sx, 0, .47])                                         # the way the photo looks at it
    across = np.cross(face, run) * sx * sy
    across /= np.linalg.norm(across, axis=1)[:, None]                            # towards the upper edge
    across *= np.sign(across[1, 2])
    normal = np.cross(run, across)
    normal *= np.sign(normal[:, :1] * sx)
    half = np.array(WING_HALF[sy])
    out = [Stroke(Limb([tuple(q) for q in p], [(h, .62) for h in half], [tuple(a) for a in across], 4.0), blend=.12)]

    def at(t, w, lift):
        """t along the strap 0..1, w across it -1..1, on its outer face."""
        k = np.linspace(0, 1, len(p))
        f = [np.array([np.interp(t, k, m[:, j]) for j in range(3)]) for m in (p, across, normal)]
        return tuple(f[0] + f[1] * w * np.interp(t, k, half) + f[2] * (.62 * (1 - abs(w) ** 4) ** .25 + lift))

    for w, t0, t1, g in ((-.62, .1, .8, .17), (-.24, .08, .9, .21), (.2, .06, .93, .2)):
        out.append(Stroke(rod([at(t, w * (1 - .25 * t), .02) for t in np.linspace(t0, t1, 7)],
                              [g * .75, g, g, g, g, g, g * .6]), 'cut', .03))
    for i, t in enumerate(np.linspace(.12, .84, 9)):
        d = .012 * (-1) ** i
        out.append(Stroke(rod([at(t + d, .5, .03), at(t + .03 + d, .72, .04), at(t + .05 + d, .92, .06)], [.1, .15, .16]),
                          'cut', .03))
    return out


# the serpent's middle line up from the wing's tip: (pixel, distance from the axis, half its width); its neck hooks over,
# outward, and closes on itself
SERPENT = {1: [((668, 676), 12.45, .75), ((668, 635), 12.5, 1.0), ((652, 585), 12.35, 1.24), ((636, 540), 12.0, 1.2),
               ((608, 498), 11.5, 1.06), ((570, 455), 10.95, .94), ((556, 424), 10.6, .84), ((565, 403), 10.55, .8),
               ((590, 396), 10.65, .8), ((611, 411), 10.85, .78), ((609, 434), 11.0, .66)],
           -1: [((160, 616), 12.35, .75), ((164, 595), 12.45, .95), ((170, 565), 12.35, 1.1), ((180, 530), 12.0, 1.14),
                ((190, 492), 11.3, 1.04), ((211, 452), 10.3, .92), ((226, 420), 9.5, .82), ((221, 395), 9.25, .78),
                ((198, 383), 9.3, .78), ((179, 397), 9.55, .76), ((180, 421), 9.8, .64)]}      # tucked under the edge: main view
SLOT_X = {1: 11.6, -1: 10.35}
SLOT = {1: [(580, 404), (577, 420), (580, 438), (592, 452), (608, 462)],
        -1: [(203, 389), (204, 408), (198, 426), (188, 440), (178, 449)]}


def serpent(sx, sy):
    """A shoulder beast: one body from the wing's tip up to the table's edge, its neck curled over into a blunt head
    with one deep slit, chased across with slanting cuts."""
    pts = np.array([place(*q, x) for q, x, _ in SERPENT[sy]]) * (sx, 1, 1)
    half = np.array([h for *_, h in SERPENT[sy]])
    out = [Stroke(rod([tuple(q) for q in pts], [(h, h * .92) for h in half]), blend=.12)]
    # the web under the table's edge: the curled head grows out of the table's side, no daylight between them
    y = pts[7][1]
    inner = (sx * (12.4 - .52 * abs(y) - .7), y, 11.45)
    out.append(Stroke(Limb([tuple(pts[7] - (0, 0, .35)), inner], [(.95, 1.0), (1.35, .72)], (0, 1, 0), 2.6), blend=.45))
    if (sx, sy) == (-1, -1):                       # main view: on this side the beast's neck closes up to the head, a pinhole left
        out.append(Stroke(Limb([tuple(pts[6]), (-10.25, -5.3, 10.6), (-10.95, -4.3, 10.6)], [(.8, .8), (.75, .8), (.6, .7)],
                               (0, 0, 1), 2.4), blend=.3))
    face = np.array([.88 * sx, 0, .47])
    slot = np.array([place(u, v, SLOT_X[sy]) for u, v in SLOT[sy]]) * (sx, 1, 1)
    out.append(Stroke(rod([tuple(q) for q in slot], [(.19, .6), (.23, .7), (.21, .6), (.16, .35), (.12, .2)]), 'cut', .06))
    line_ = rod([tuple(q) for q in pts], half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
    end = length[np.linalg.norm(line_ - pts[6], axis=1).argmin()]
    before = None
    for n, run in enumerate(np.arange(1.5, end - .7, .62)):                      # the cuts, all but on the head
        i = min(int(np.searchsorted(length, run)), len(line_) - 4)
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = face - d * (d @ face)
        out_ /= np.linalg.norm(out_)
        across = np.cross(d, out_)
        r = radius[i] * .97
        slope = (.85, .55, .95, .7)[n % 4] * (1 if n % 5 else -.6)
        a0, a1 = ((-1.35, .35), (-.5, 1.4), (-1.2, .9))[n % 3]
        arc = [p + r * (np.cos(a) * out_ + np.sin(a) * across) + d * a * slope for a in np.linspace(a0, a1, 6)]
        arc = on_skin(np.array(arc), out[0].form)
        wide = beside(arc, np.array([.12, .21, .25, .24, .19, .1]), before)
        before = arc, wide
        out.append(Stroke(rod([tuple(q) for q in arc], [*wide]), 'cut', .03))
    return out


def beside(arc, half, before):
    """A cut's half widths, thinned where it runs beside the one before it, so that .15 mm of ridge stands between them: on
    the inside of the neck's bend they ran together and left a thread. Cuts that really cross stay as they are."""
    if before is None:
        return half
    t, u = np.linspace(0, 1, len(arc)), np.linspace(0, 1, 60)
    line_ = np.stack([np.interp(u, t, before[0][:, k]) for k in range(3)], 1)
    far = np.linalg.norm(arc[:, None] - line_[None], axis=2)
    if far.min() < .15:
        return half
    return np.clip((far - np.interp(u, t, before[1])).min(1) - .15, .05, half)


def on_skin(q, body):
    """Points deeper than .04 in the body, brought up to its skin: where the neck bends sharply a graver's arc dived under
    it and left a thread of metal above the tunnel."""
    step = 1e-3 * np.eye(3)
    for _ in range(4):
        d = body.distance(q)
        up = np.stack([body.distance(q + e) - body.distance(q - e) for e in step], 1)
        up /= np.linalg.norm(up, axis=1)[:, None]
        q = q + up * np.where(d < -.04, -.02 - d, 0)[:, None]
    return q


ROOFED = .22                            # mm: a graver's line deeper under the metal than this has left its face, and ends


def graved(strokes, under=()):
    """The strokes with every cut line kept open to the outside: a graver cannot run on under a knob or a bend. What lies
    a little deep is lifted to the skin of the metal laid before it (`under`: other strokes' too), what lies deeper is left out."""
    out, laid = [], [s.form for s in under if s.op == 'add']
    for stroke in strokes:
        form = stroke.form
        if stroke.op != 'cut' or not isinstance(form, Limb):
            laid += [form] if stroke.op == 'add' else []
            out.append(stroke)
            continue
        q = np.array(form.points, float)
        half = np.array(form.half, float)
        wide = np.broadcast_to(half[..., None] if half.ndim < 2 else half, (len(q), 2)).min(1)
        t, u = np.linspace(0, 1, len(q)), np.linspace(0, 1, 25)
        line_ = np.stack(resample(form.middle, u), 1)
        wide = np.interp(u, t, wide)

        def depth(at):
            return -np.min([f.distance(at) for f in laid], 0)

        deep = depth(line_)
        if (deep < .8 * wide).all():
            out.append(stroke)
            continue
        kept = deep < wide + ROOFED
        for _ in range(4):
            d = depth(line_)
            up = -np.stack([depth(line_ + e) - depth(line_ - e) for e in 1e-3 * np.eye(3)], 1)
            up /= np.maximum(np.linalg.norm(up, axis=1), 1e-9)[:, None]
            line_ = line_ + up * np.where(kept & (d > .6 * wide), d - .5 * wide, 0)[:, None]
        for run in np.split(np.arange(len(u)), np.flatnonzero(np.diff(kept)) + 1):
            long = np.linalg.norm(np.diff(line_[run], axis=0), axis=1).sum()
            if kept[run[0]] and long > .3:
                pick = run[np.unique(np.linspace(0, len(run) - 1, min(len(run), 9)).round().astype(int))]
                out.append(Stroke(rod([tuple(q) for q in line_[pick]], [*wide[pick]]), 'cut', stroke.blend))
    return out


def resample(line_, u):
    t = np.linspace(0, 1, len(line_))
    return [np.interp(u, t, line_[:, k]) for k in range(3)]


def work():
    top = table() + table_edges()
    return graved(band()) + top + graved(figure(1), top) + graved(figure(-1), top)


@lru_cache(maxsize=2)
def cast_solid(step: float) -> trimesh.Trimesh:
    man = repair.to_manifold(forms.mesh(work(), step)).scale((1, ALONG_FINGER, 1)) - finger_hole(BORE_MM)
    casting = solids.only_body(man, 'met450957')
    return one_body(repair.from_manifold(casting.simplify(SIMPLIFY_MM)))


HOOP_WALL, TABLE_WALL = 1.0, .85       # mm the light version's beds are laid out with; measured, .1 more stays
LIGHT_FROM = 190, 350                  # deg round the finger, 270 the bottom; higher up a look along the finger sees it
# (from, to deg round the finger, from, to y mm): bore that the main view sees through the lace keeps its full metal
LIGHT_SEEN = ((183, 211, .3, 2.6), (257, 277, -1.1, .1), (326, 349, -.1, 2.6))
LIGHT_GRID = .09                       # mm


def bed(face, into, outside, wall, deepest, allowed):
    """A shallow bed to cut out of a hidden face: `face` its places (rows, columns, 3), `into` the way into the metal there.
    Everywhere `wall` mm stay to the metal's other faces (`outside`, a tree of their points)."""
    import manifold3d as m3
    from scipy.ndimage import gaussian_filter, minimum_filter

    depth = np.full(face.shape[:2], deepest)
    for deep in np.arange(deepest, -.41, -.05):                     # the deepest place that every place above it allows
        near = outside.query(face + deep * into, workers=1)[0] < wall + .03
        depth[near] = deep - .05
    depth = np.minimum(depth, allowed).clip(-.4)
    depth = gaussian_filter(minimum_filter(depth, round(.8 / LIGHT_GRID)), .4 / LIGHT_GRID, mode='constant', cval=-.4)
    n, k = depth.shape
    at = np.arange(n * k).reshape(n, k)

    def quads(a, b, c, d):
        return np.r_[np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)]

    q = at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:]
    rim = np.r_[at[:, 0], at[-1, 1:], at[-2::-1, -1], at[0, -2:0:-1]]
    under, over = np.roll(rim, -1), rim
    faces = np.r_[quads(*q), quads(*(x + n * k for x in q[::-1])), quads(under, over, over + n * k, under + n * k)]
    solid = trimesh.Trimesh(np.r_[(face + depth[..., None] * into).reshape(-1, 3), (face - 1.5 * into).reshape(-1, 3)], faces,
                            process=False)
    if solid.volume < 0:
        solid.invert()
    man = repair.to_manifold(solid)
    if man.status() != m3.Error.NoError or man.is_empty():
        raise ValueError(f'the bed is no closed solid: {man.status()}')
    return man


def lightened(metal: trimesh.Trimesh) -> trimesh.Trimesh:
    """The light version: a channel in the hoop's finger side and a bed under the table's scrolls. Every outer face, its
    chasing and every edge stay as they are."""
    from scipy.ndimage import distance_transform_edt
    from scipy.spatial import cKDTree

    r0 = BORE_MM / 2
    points, face = trimesh.sample.sample_surface(metal, 600_000, seed=1)
    normal, far = metal.face_normals[face], np.hypot(points[:, 0], points[:, 2])
    bore = ((normal * points * (1, 0, 1)).sum(1) / far < -.7) & (far < r0 + .5)              # it rounds off to its edges
    under = (normal[:, 2] < -.9) & (np.abs(points[:, 2] - TABLE_Z[0]) < .1)

    turn = np.radians(np.arange(*LIGHT_FROM, np.degrees(LIGHT_GRID / r0)))
    t, w = np.meshgrid(turn, np.arange(-7, 7, LIGHT_GRID), indexing='ij')
    out = np.stack([np.cos(t), 0 * t, np.sin(t)], -1)
    allowed = .5 * np.minimum(turn - turn[0], turn[-1] - turn)[:, None] * r0 - .4             # it runs out softly at both ends
    for a, b, low, high in LIGHT_SEEN:
        off = np.hypot(np.maximum(np.maximum(np.radians(a) - t, t - np.radians(b)) * r0, 0), np.maximum(np.maximum(low - w, w - high), 0))
        allowed = np.minimum(allowed, 1.2 * off - .4)
    hoop = bed(r0 * out + w[..., None] * (0, 1, 0), out, cKDTree(points[~bore]), HOOP_WALL, 1.6, allowed)

    x, y = np.meshgrid(np.arange(-12, 12, LIGHT_GRID), np.arange(-11, 11, LIGHT_GRID), indexing='ij')
    below = np.stack([x, y, np.full_like(x, TABLE_Z[0])], -1)
    # mm from the next place where something hangs under the table, or an opening goes through
    open_ = LIGHT_GRID * distance_transform_edt(cKDTree(points[under]).query(below, workers=1)[0] < .15)
    table_ = bed(below, np.array([0, 0, 1.]), cKDTree(points[~under]), TABLE_WALL, .8, 1.2 * open_ - .4)
    hoop -= finger_hole(BORE_MM - .02)                                                        # only what lies behind each face
    table_ = table_.trim_by_plane((0, 0, 1), TABLE_Z[0] - .01)
    man = repair.to_manifold(metal) - hoop - table_
    return one_body(repair.from_manifold(solids.only_body(man, 'met450957 light')))


PATINA_UNDER = 0.10     # mm under the metal it is cut into: from here down the sunk ground keeps its old gold


@lru_cache(maxsize=1)
def patina() -> trimesh.Trimesh:
    """The deeper gold that stays in the table's sunk ground when its scrolls are rubbed bright: a closed mesh round it."""
    import manifold3d as m3

    def area(rings):
        return m3.CrossSection([np.asarray(r, float) for r in rings], m3.FillRule.EvenOdd)

    def slab(section, top):
        return section.extrude(.62).translate((0, 0, top - PATINA_UNDER - .62))

    band = m3.CrossSection()
    for path in LOBE_LINES:
        path = np.asarray(path)
        for a, b in zip(path, path[1:]):
            d = (b - a) / max(np.linalg.norm(b - a), 1e-9) * (BAND_HALF + .06)
            n = np.array([-d[1], d[0]])
            band += m3.CrossSection([np.array([a - d - n, b + d - n, b + d + n, a - d + n])], m3.FillRule.NonZero)
    ground = area(GROUND)
    man = slab(ground - band, TABLE_Z[1]) + slab(ground ^ band, FRAME_TOP) + slab(area(GROUND_LACE), LACE_TOP + .1)
    return repair.from_manifold(man.scale((1, ALONG_FINGER, 1)))


def order() -> Order:
    return Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, design='met450957')


def build(photo: Path, light: bool = False) -> Piece:
    own_photo(photo, '1140x893:000000005b24da04dcc4d240f0b0e4b'
                   '0e250ea54e270fd5138c29d0c1b4800000000000024da249a233b0dbe054f1b4f14af15ab0c8e028c451c227124b20000')
    camera = Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])})
    metal = cast_solid(STEP_MM)
    return Piece(lightened(metal) if light else metal, [], order(), camera, [], plated=(('old_gold', patina()),))


# ---------------------------------------------------------------- pictures and the sign-off

# the other museum views' cameras (bench.views, then camera.refine), for the sheet only
OTHER_CAMERAS = {
    'sf48-154-10a.jpg': dict(rot=[[-0.17483011, 0.98439903, -0.01972421], [-0.46493705, -0.06488436, 0.88296649], [0.86790599, 0.16354702, 0.46902713]],
                             dist=183.85, focal=5718.21, cx=489.06, cy=593.23, width=960, height=1105),
    'sf48-154-10c.jpg': dict(rot=[[0.99715761, 0.01867777, 0.07293315], [-0.07261123, 0.49471379, 0.86601748], [-0.01990296, -0.86885362, 0.49466483]],
                             dist=72.13, focal=2144.32, cx=505.39, cy=576.42, width=1050, height=977),
    '48.154.10.jpg': dict(rot=[[-0.02351488, 0.99962644, -0.01387659], [-0.84890948, -0.01263, 0.52839584], [0.52801751, 0.02419888, 0.84889031]],
                             dist=82.7, focal=6847.52, cx=1227.13, cy=1849.77, width=2445, height=3172),
}
SHEET_BYTES = 150_000
SHEET_WIDTH = 1500


def pictures(piece: Piece, photos: Path, out: Path):
    """Each museum view over the build seen by the same camera, one column a view."""
    from PIL import Image

    from bench import finish, look

    columns = []
    cameras = {'sf48-154-10b.jpg': CAMERA, **OTHER_CAMERAS}
    for name, c in cameras.items():
        cam = Camera(**{**c, 'rot': np.array(c['rot'])})
        plain, brown = finish.areas(piece.metal, piece.plated)
        made = look.render(plain, [], cam, out / 'views' / Path(name).stem, views=('photo',), size=900, extras=brown)
        build_ = Image.open(made['photo']).convert('RGBA')
        photo_ = Image.open(photos / name).convert('RGB')
        flat = Image.new('RGB', build_.size, (18, 18, 18))
        flat.paste(build_, (0, 0), build_)
        height = 620
        pair = [im.resize((round(im.width * height / im.height), height)) for im in (photo_, flat)]
        columns.append(pair)
    widths = [max(a.width, b.width) for a, b in columns]
    sheet = Image.new('RGB', (sum(widths) + 8 * 3, 620 * 2 + 8), (255, 255, 255))
    x = 0
    for (a, b), w in zip(columns, widths):
        sheet.paste(a, (x, 0))
        sheet.paste(b, (x, 628))
        x += w + 8
    sheet.thumbnail((SHEET_WIDTH, SHEET_WIDTH))
    for quality in (85, 75, 65, 55, 45):
        sheet.save(out / 'sheet.jpg', quality=quality, optimize=True)
        if (out / 'sheet.jpg').stat().st_size <= SHEET_BYTES:
            return
    raise ValueError(f'met450957: the sheet is over {SHEET_BYTES} bytes at every quality')


def summary(rep: dict) -> dict:
    """What of a version's sign-off is kept beside the files: no paths of this machine."""
    return {**rep, 'files': {k: Path(v).name for k, v in rep['files'].items()}}


def main(photos: Path, out: Path) -> int:
    from bench import versions

    piece = build(photos / 'sf48-154-10b.jpg')
    out.mkdir(parents=True, exist_ok=True)
    pictures(piece, photos, out)
    cut(photos / 'sf48-154-10b.jpg').save(out / 'cut.png')
    rep = versions.two_versions(piece, out, photo=out / 'cut.png')
    std, light = rep['standard'], rep['lightweight']
    signed = summary(std) | {'lightweight': summary(light) if light else None,
                             'lightweight_reason': rep['lightweight_reason']}
    (out / 'sign_off.json').write_text(json.dumps(signed, indent=1, default=str) + '\n', encoding='utf-8')
    for name, r in (('standard', std), ('lightweight', light)):
        print(name, 'none: ' + rep['lightweight_reason'] if r is None else
              f"castable {r['castable']} {r['failing']} weight {r['weight']}")
    return 0 if std['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
