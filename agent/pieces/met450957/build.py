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
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))

import repair  # noqa: E402
from bench import forms  # noqa: E402
from bench.camera import Camera  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.forms import Ball, Limb, Shape, Stroke  # noqa: E402
from bench.piece import Piece  # noqa: E402
from bench.prism import Prism  # noqa: E402
from bench.wires import finger_hole, one_body  # noqa: E402

BORE_MM = 21.6                       # US 12 1/4: the table's underside and the band's inside, solved from the four views
TABLE_Z = (10.8, 12.65)              # under and top face of the table
STEP_MM = 0.065
ALONG_FINGER = .955                    # the whole ring drawn in along the finger to the catalogue's depth; the hole stays round
SIMPLIFY_MM = .0004                    # the facets may leave the field by this; the file stays under DELIVER_FACES
HEX = [(12.5, 0), (6.75, 10.7), (-6.75, 10.7), (-12.5, 0), (-6.75, -10.7), (6.75, -10.7)]     # knob middles

# the photo's camera (sf48-154-10b.jpg): bench.views, then camera.refine on the build's outline (lens distance too)
CAMERA = dict(rot=[[0.99870859, 0.02908549, -0.04165554], [-0.04228083, 0.93042144, -0.36404434], [0.0281688, 0.36533544, 0.93044964]],
              dist=104.98, focal=3206.26, cx=553.67, cy=345.28, width=1140, height=893)


def mirrored(points):
    return [(-x, y) for x, y in points]


def rod(points, half):
    """A round stroke in any direction: its `side`, which a round section does not use, is kept off its own run."""
    p = np.asarray(points, float)
    side = np.cross(np.gradient(p, axis=0), (.53, .31, .79))
    return Limb(points, half, [tuple(v) for v in side])


# ---------------------------------------------------------------- the table

# the centre is traced on the top view laid flat (90 px a mm, the hexagon's middle at (785, 840))
def mm(points):
    return [((u - 785) / 90, (840 - v) / 90) for u, v in points]


def smooth(points, step=.25, closed=False):
    """A traced line as a spline, a point about every `step` mm."""
    from scipy.interpolate import splev, splprep
    p = np.asarray(points, float)
    if closed:
        p = np.r_[p, p[:1]]
    tck, _ = splprep(p.T, s=0, k=min(3, len(p) - 1), per=closed)
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    return np.stack(splev(np.linspace(0, 1, max(int(length / step), 4)), tck), 1)


# the quatrefoil frame's middle line, clockwise from the far lobe's ogee tip: its right half, mirrored
UPPER = [(0, 8.9), (.45, 8.45), (1.15, 8.2), (2.2, 7.7), (3.25, 6.75), (3.9, 5.5), (4.25, 4.1)]
SIDE = [(4.25, 4.1), (5.6, 3.6), (6.9, 2.6), (7.65, 1.45), (7.95, .55), (8.35, 0), (7.95, -.55), (7.65, -1.45),
        (6.9, -2.6), (5.6, -3.6), (4.25, -4.1)]
LOWER = [(4.25, -4.1), (3.9, -5.5), (3.25, -6.75), (2.2, -7.7), (1.15, -8.2), (.45, -8.45), (0, -8.9)]
LOBES = [UPPER, SIDE, LOWER, mirrored(LOWER[::-1]), mirrored(SIDE[::-1]), mirrored(UPPER[::-1])]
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
    [(1255, 852), (1308, 930), (1328, 1050), (1308, 1158), (1220, 1198), (1122, 1198), (1048, 1130), (1062, 1050),
     (1112, 962), (1182, 882)],
]
FAR_BARS = [[(818, 503), (893, 600), (890, 640), (808, 742)], [(1008, 498), (932, 600), (940, 648), (988, 745)]]
NEAR_BARS = [[(818, 1213), (897, 1328), (978, 1442)], [(978, 1238), (897, 1328), (818, 1457)]]
def u_hook(bend, along, arm=200, half_gap=78, sign=1):
    """A sideways U, pixels of the flat picture: from one arm's end round the bend to the other's. bend: the centre of
    the bend's half circle; along: the way the mouth looks."""
    c, d = np.array(bend, float), np.array(along, float) / np.linalg.norm(along)
    n = np.array([-d[1], d[0]]) * sign
    out = [c - n * half_gap + d * arm * f for f in (1.0, .5)]
    out += [c - half_gap * (n * np.cos(a) + d * np.sin(a)) for a in np.linspace(0, np.pi, 7)]
    out += [c + n * half_gap + d * arm * f for f in (.5, 1.0)]
    return [tuple(map(float, p)) for p in out]


U_BARS = [u_hook((520, 1180), (.84, -.55)), u_hook((1245, 1130), (-.86, -.51), sign=-1)]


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
        strap = smooth([(-4.7 * sx, 4.55), (-2.6 * sx, 2.45), (-1.1 * sx, 1.0), (0, 0), (1.15 * sx, -1.35),
                        (2.2 * sx, -2.6), (2.9 * sx, -4.4), (3.6 * sx, -5.0)], .2)
        out.append(flat(strap, .62, top + .25 + (.04 if sx > 0 else 0)))
    # the almond loops' thin bands round the far and near windows, their strands running on to the middle
    bands = [ringed(window, .34) for window in ALMOND_WINDOWS]
    for ring in bands:
        out.append(flat(ring, .34, top + .3))
    for ring in bands:
        out.append(groove(ring, .09, top + .3, .2))
    for sx in (1, -1):
        for off in (-.4, .4):
            strap = smooth([(-4.5 * sx, 4.35), (-2.6 * sx, 2.45), (-1.1 * sx, 1.0), (-.3 * sx, .28)], .2)
            d = np.gradient(strap, axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
            out.append(groove(strap + off * n, .1, top + .27, .25))
            tail = smooth([(.3 * sx, -.35), (1.15 * sx, -1.35), (2.2 * sx, -2.6), (2.9 * sx, -4.4)], .2)
            d = np.gradient(tail, axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
            out.append(groove(tail + off * n, .1, top + .27, .25))

    # the two curled heads flanking the crossing, a comb of short cuts running up each strap, the leaf between them
    for sx in (1, -1):
        out.append(Stroke(oval_prism((1.55 * sx, .55), 1.05, top + .36), blend=.1))
        out.append(groove(spiral(1.55 * sx, .55, .88, 1.6, np.pi / 2, hand=sx), .14, top + .36, .34))
        along = np.array([sx * .71, .71])
        across = np.array([-along[1], along[0]])
        for k in range(5):
            c = np.array([2.05 * sx, 1.5]) + along * .42 * k
            out.append(groove([c - across * .55, c + across * .55], .12, top + .3, .3))
    for k in (1, -1):
        out.append(groove([(0, .7), (.42 * k, 1.35), (0, 2.0)], .11, top, .28))
    out.append(groove([(0, .85), (0, 1.85)], .09, top, .2))

    # the upper quarters: long parallel cuts running out from the middle, a few short cuts across them
    for sx in (1, -1):
        for k, (a, b) in enumerate((((2.3, 3.5), (3.7, 5.0)), ((3.0, 1.75), (5.0, 3.7)), ((3.6, 1.55), (5.6, 2.2)),
                                    ((2.0, 2.9), (2.35, 4.6)))):
            a, b = np.array([sx * a[0], a[1]]), np.array([sx * b[0], b[1]])
            out.append(groove([a, b], .1, top, .24))
            d = (b - a) / np.linalg.norm(b - a)
            n = np.array([-d[1], d[0]])
            for at in np.arange(.4, np.linalg.norm(b - a) - .2, .62):
                c = a + d * at + n * .24
                out.append(groove([c - n * .16 - d * .12, c + n * .2 + d * .12], .09, top, .2))
    # the lower quarters and the far tip, cut the same way: no plain metal is left
    for sx in (1, -1):
        for a, b in (((2.3, -3.5), (3.45, -5.3)), ((3.0, -2.85), (4.5, -4.4)), ((3.9, -2.65), (5.35, -3.2)),
                     ((1.05, -5.25), (1.25, -6.7)), ((.45, 6.95), (1.7, 7.05))):
            a, b = np.array([sx * a[0], a[1]]), np.array([sx * b[0], b[1]])
            out.append(groove([a, b], .1, top, .24))
            d = (b - a) / np.linalg.norm(b - a)
            n = np.array([-d[1], d[0]])
            for at in np.arange(.3, np.linalg.norm(b - a) - .15, .55):
                c = a + d * at - n * sx * .26
                out.append(groove([c - n * .18 - d * .1, c + n * .18 + d * .1], .09, top, .2))
    # the wings in the side lobes: three upright rows of leaf-shaped feather cuts, curving with the frame
    for sx in (1, -1):
        for x, y0, y1, bow in ((5.55, -2.9, 2.0, .3), (6.15, -2.55, 1.9, .45), (6.75, -1.7, 1.45, .45)):
            y = np.linspace(y0, y1, 4)
            xs = x + bow * (1 - ((y - (y0 + y1) / 2) / ((y1 - y0) / 2)) ** 2) - bow / 2
            for i in range(3):
                a, b = np.array([xs[i] * sx, y[i]]), np.array([xs[i + 1] * sx, y[i + 1]])
                m = (a + b) / 2
                for k in (1, -1):
                    out.append(groove([a, m + (.22 * k * sx, -.05 * k), b], .09, top, .22))
    # the near tip: a fan of long cuts
    for x in (-1.3, -.55, 0, .55, 1.3):
        out.append(groove([(0, -8.35), (x * .6, -7.2), (x, -5.9 + .3 * abs(x))], .1, top, .24))
    # punched marks: three points beside the near almond, matting to match
    for sx in (1, -1):
        for dx, dy in ((0, 0), (.42, -.12), (.18, -.45)):
            out.append(Stroke(Ball((sx * (2.05 + dx), -2.0 + dy - (.2 if sx > 0 else 0), top + .02), (.19, .19, .2)),
                              'cut', .02))

    # the four windows and the nine plain holes, and the dishes round the near pair
    for window in U_WINDOWS:
        out.append(groove(ringed(window, .42), .1, top, .24))
    for ring in ALMOND_WINDOWS + U_WINDOWS + HOLES:
        line_ = smooth(traced(ring), .15, closed=True)
        out.append(Stroke(Prism([tuple(p) for p in line_[:-1]], z0 - 1.0, 14.0, round=.1), 'cut', .08))
    for ring in HOLES[-2:]:
        x, y = np.mean(traced(ring), 0)
        out.append(Stroke(Ball((x, y, top + .75), (1.05, 1.05, 1.0)), 'cut', .1))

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
        out.append(Stroke(line(traced(path), (.6, .5), top + .1, power=3.2), blend=.08))
    out.append(groove([(*p,) for p in traced([(910, 575), (914, 665)])], .09, top + .33, .2))
    out.append(groove(traced(U_BARS[0][:3]), .08, top + .7, .18))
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
    """The quatrefoil's slim flat band with fine cross nicks, a fine line outside it and a spur between the lobes."""
    out = []
    for lobe in LOBE_LINES:
        out.append(Stroke(line([tuple(p) for p in lobe], (.55, BAND_HALF), FRAME_TOP - .55, power=4.0), blend=.04))
    for lobe in LOBE_LINES:
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(lobe, axis=0), axis=1))]
        for at in np.arange(.35, s[-1] - .2, .55):
            c = np.array([np.interp(at, s, lobe[:, k]) for k in (0, 1)])
            d = np.array([np.interp(at + .2, s, lobe[:, k]) - np.interp(at - .2, s, lobe[:, k]) for k in (0, 1)])
            d /= np.linalg.norm(d)
            n = np.array([-d[1], d[0]])
            out.append(Stroke(line([tuple(c - .45 * n - .05 * d), tuple(c + .45 * n + .05 * d)], .11, FRAME_TOP + .02),
                              'cut', .02))
        out.append(Stroke(line([tuple(p) for p in offset(lobe, .78)[2:-2]], .15, 12.68), blend=.03))
    for sx in (1, -1):
        for sy in (1, -1):
            tip = [(sx * 4.35, sy * 4.25), (sx * 4.8, sy * 4.7), (sx * 5.4, sy * 5.25)]
            out.append(Stroke(line(tip, [(.35, .42), (.3, .22), (.25, .08)], 12.6), blend=.08))
    return out


def line(points, half, z, power=2.0, side=(0, 0, 1)):
    """A stroke's form through (x, y) points at height z (one, or one per point)."""
    z = np.broadcast_to(np.asarray(z, float), (len(points),))
    if isinstance(half, tuple):                   # one section (up and down, across) for the whole line
        half = np.tile(half, (len(points), 1))
    return Limb([(x, y, h) for (x, y), h in zip(points, z)], half, side, power)


def spiral(x, y, r, turns, start, hand=1, n=28):
    t = np.linspace(0, 1, n)
    a = start + hand * turns * 2 * np.pi * t
    rad = r * (1 - 0.72 * t)
    return [(x + u * np.cos(w), y + u * np.sin(w)) for u, w in zip(rad, a)]


# engraved scrolls of the four fields, left side, pixels of the flattened top view (45 px/mm, middle 575, 557)
def q(X, Y):
    """A place traced on the flattened photo at 77 px/mm, its origin at (1002, 925)."""
    return (X - 1002) / 77, (925 - Y) / 77


# the left fields' running S stems and their curls (the right fields are their mirror): each a flat leaf band
UPPER_FIELD = [
    [(235, 885), (300, 800), (370, 730), (420, 640), (440, 560), (455, 480), (492, 405), (548, 350), (598, 355),
     (610, 398), (575, 422)],
    [(455, 485), (503, 538), (547, 520), (550, 470), (522, 458)],
    [(425, 620), (370, 590), (330, 540), (335, 490), (375, 485), (388, 515)],
    [(345, 755), (285, 750), (250, 712), (260, 665), (298, 660), (305, 692)],
    [(575, 345), (645, 290), (700, 235), (690, 215), (668, 232)],
]
LOWER_FIELD = [
    [(240, 1010), (265, 1110), (320, 1185), (392, 1250), (448, 1335), (472, 1420), (540, 1500), (640, 1555),
     (740, 1600), (840, 1625), (900, 1610), (890, 1585)],
    [(318, 1185), (358, 1135), (345, 1095), (305, 1095), (295, 1125)],
    [(448, 1330), (505, 1300), (512, 1240), (470, 1222), (452, 1250)],
    [(495, 1462), (432, 1468), (395, 1428), (410, 1385), (448, 1388)],
    [(640, 1555), (642, 1495), (602, 1462), (567, 1482), (577, 1512)],
]
LEAF_HALF = .7


def leaf_paths(traced):
    """(places, half widths) along each traced band: full in its run, narrower at its curled end."""
    for k, path in enumerate(traced):
        p = smooth([q(*at) for at in path], .1)
        t = np.linspace(0, 1, len(p))
        yield p, np.interp(t, [0, .12, .55, 1], [.3, LEAF_HALF, LEAF_HALF * (1 if k == 0 else .9), .2])


def scrolls():
    """Flat ground, flat bands: a V groove round each band's outline and a matted comma core within it."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    z1 = TABLE_Z[1]
    frame_line = Polygon([tuple(p) for lobe in LOBE_LINES for p in offset(lobe, 1.0)[:-1]]).buffer(0)
    room = Polygon([(x * .876, y * .876) for x, y in HEX]).difference(frame_line)
    out = []
    for sx in (1, -1):
        for traced in (UPPER_FIELD, LOWER_FIELD):
            bands, cores = [], []
            for p, w in leaf_paths(traced):
                p = p * (sx, 1)
                bands += [unary_union([Point(*p[i]).buffer(w[i], 8), Point(*p[i + 1]).buffer(w[i + 1], 8)]).convex_hull
                          for i in range(len(p) - 1)]
                n = len(p)
                cores.append((p[int(.22 * n):int(.82 * n)], w[int(.22 * n):int(.82 * n)]))
            whole = unary_union(bands).intersection(room).simplify(.025)
            for part in getattr(whole, 'geoms', [whole]):
                for ring in [part.exterior, *part.interiors]:
                    if ring.length < 1.0:
                        continue
                    n = max(int(ring.length / .16), 8)
                    pts = [tuple(ring.interpolate(ring.length * i / n).coords[0]) for i in range(n + 1)]
                    out.append(Stroke(line(pts, (.6, .23), z1 + .1), 'cut', .02))
            for p, w in cores:
                pts = [tuple(at) for at in p[::3]]
                if len(pts) > 3:
                    out.append(Stroke(line(pts, (.5, .26), z1 + .08), 'cut', .02))
                    for i in range(1, len(pts) - 1, 2):
                        d = np.subtract(pts[i + 1], pts[i - 1])
                        side = np.array([-d[1], d[0]]) / np.linalg.norm(d) * .2
                        out.append(Stroke(Ball((*(np.array(pts[i]) + side), z1 + .02), (.11, .11, .2)), 'cut', .02))
    return out


def table():
    z0, z1 = TABLE_Z
    plate = [(x * .975, y * .975) for x, y in HEX]
    out = [Stroke(Prism(plate, z0, z1, holes=(OPENING,), round=.22))]
    out += frame()
    out += lace()
    out += scrolls()
    # the outer fillet: two incised lines with fine nicks between them
    for scale in (.89, .945):
        ring = [(x * scale, y * scale) for x, y in HEX]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            out.append(Stroke(line([a, b], (.35, .12), z1 + .1), 'cut', .02))
    ring = np.array([(x * .917, y * .917) for x, y in HEX] + [(HEX[0][0] * .917, HEX[0][1] * .917)])
    for a, b in zip(ring, ring[1:]):
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]])
        for at in np.arange(.6, np.linalg.norm(b - a) - .4, .8):
            c = a + d * at
            out.append(Stroke(line([tuple(c - .28 * n - .06 * d), tuple(c + .28 * n + .06 * d)], (.3, .1), z1 + .1),
                              'cut', .02))
    # the double lines that part the four fields: at the far and near points and at the two side points
    for a, b in (((0, 9.05), (0, 9.95)), ((0, -9.05), (0, -9.95)), ((8.6, 0), (11.2, 0)), ((-8.6, 0), (-11.2, 0))):
        d = np.subtract(b, a)
        n = np.array([-d[1], d[0]]) / np.linalg.norm(d) * .24
        for side in (n, -n):
            out.append(Stroke(line([tuple(a + side), tuple(b + side)], (.38, .12), z1 + .1), 'cut', .02))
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
    d = np.array([x, y, 0.0]) / np.hypot(x, y)
    t = np.array([-d[1], d[0], 0.0])
    c = np.array([x, y, 0.0]) - (.1 if y == 0 else .55) * d            # seated on the plate's corner
    g = 1.22 if y == 0 else 1.0                                       # the side corners' knobs are the biggest

    def at(out_, side, z):
        return tuple(c + out_ * d + side * t + (0, 0, z))

    axes = (tuple(d), tuple(t), (0, 0, 1))
    drop = [at(-1.55, 0, z1 - .45), at(-.75, 0, z1 - .25), at(.05, 0, z1 - .2), at(.45, 0, z1 - .25)]
    out = [Stroke(Limb(drop, [(a * g, b * g) for a, b in ((.6, .55), (1.1, .85), (1.62, 1.05), (1.42, .95))], tuple(t)),
                  blend=.25),
           Stroke(rod([at(.15, 0, z0 + .85), at(.05, 0, z1 - .35)], [.85, 1.05]), blend=.4)]
    for k in (1, -1):
        out.append(Stroke(rod([at(1.3, .75 * k, z0 + 1.2), at(1.34, .3 * k, z0 + .7), at(1.25, .5 * k, z0 + .45)], .11),
                          'cut', .02))
    return out


# ---------------------------------------------------------------- the band

PHI = [0, 30, 55, 72, 80, 90, 100, 112, 130]           # degrees from the bottom of the ring
R_IN = [BORE_MM / 2] * 9                              # one broad plain face inside, flush with the liners
R_OUT = [13.3, 13.3, 13.25, 13.2, 13.2, 13.2, 13.35, 13.4, 13.4]
HALF_WIDTH = [2.65, 2.8, 3.2, 3.9, 4.6, 5.8, 7.0, 7.9, 7.9]
TOP_Y = [0, 2.0, 3.3, 5.0, 7.6, 9.0]                  # the shield's upper edge: its height over |y|
TOP_Z = [5.7, 4.5, 3.6, 3.9, 5.1, 5.1]


def band_distance(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, z)
    phi = np.degrees(np.arctan2(np.abs(x), -z))
    r_in, r_out, hw = (np.interp(phi, PHI, t) for t in (R_IN, R_OUT, HALF_WIDTH))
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
        half = (r - np.interp(phi, PHI, R_IN)) / 2
        skin = r - half + half * max(1 - min(abs(y) / hw, .98) ** 3.2, 0) ** (1 / 3.2)
        x = np.sqrt(max(skin ** 2 - z ** 2, 1.0))
    r = np.hypot(x, z) + lift
    k = r / np.hypot(x, z)
    return (sx * x * k, y, z * k)


def chased(sx, yz, half, lift, op='cut', blend=.05):
    pts = [on_band(sx, y, z, lift) for y, z in yz]
    return Stroke(rod(pts, half), op, blend)


def curl(sx, y, z, r, turns, start, hand, half=.18, lift=.02, op='cut'):
    return chased(sx, spiral(y, z, r, turns, start, hand=hand), half, lift, op, .05)


def shield(sx):
    """One shoulder's chased face, as the three-quarter view shows it (y along the finger, z up, mm): the ringed loop
    in the middle, a curl each side, a tongue below it between two framed scroll panels, a cross band, a lower field."""
    out = []
    # the hatched ring and the loop hanging in it, its end turned in
    ring = [(2.15 * np.cos(a), 1.45 + 2.0 * np.sin(a)) for a in np.linspace(-1.25, 2 * np.pi - 1.9, 40)]
    out.append(chased(sx, ring, .34, .0, 'add', .12))
    for a in np.linspace(-.9, 2 * np.pi - 2.3, 15):
        inner, outer = ((r * np.cos(a), 1.45 + .93 * r * np.sin(a)) for r in (1.85, 2.42))
        out.append(chased(sx, [inner, outer], .12, .32, 'cut', .03))
    loop = [(-1.15, 1.05), (-1.2, 1.9), (-.6, 2.65), (.4, 2.7), (1.1, 2.05), (1.15, 1.05), (.6, .35), (-.15, .25),
            (-.45, .55)]
    out.append(chased(sx, loop, .43, .5, 'add', .08))
    out.append(Stroke(Ball(on_band(sx, 0, 1.5, .15), (.45, .62, .75)), 'cut', .15))
    # a spiral to the right of it, a ringed eye to the left, a small curl at each end
    out.append(curl(sx, 4.0, 2.55, 1.2, 1.9, np.pi / 2, 1))
    for r, z_ in ((1.15, .17), (.55, .15)):
        circle = [(-3.95 + r * np.cos(a), 2.75 + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi - .2, 30)]
        out.append(chased(sx, circle, z_, .02))
    out.append(Stroke(Ball(on_band(sx, -3.95, 2.75), (.28, .28, .28)), 'cut', .03))
    for sy in (1, -1):
        out.append(curl(sx, sy * 5.7, 3.9, .75, 1.3, -np.pi / 2, -sy, .15))
        # the leaf-stems that sweep round the ring to the tongue
        out.append(chased(sx, [(sy * 5.9, 2.7), (sy * 4.3, .9), (sy * 2.6, .1), (sy * 1.4, -.55), (sy * .75, -.8)],
                          .2, .0))
        out.append(chased(sx, [(sy * 5.0, 1.0), (sy * 3.3, .35), (sy * 2.75, -.05)], .14, .02))
        # the beaded upper edge
        edge = [(sy * y, np.interp(y, TOP_Y, TOP_Z) - .75) for y in (.4, 2.0, 3.3, 5.0, 6.6)]
        out.append(chased(sx, edge, .26, .02, 'add', .05))
        for y in np.arange(.8, 6.4, .7):
            z = np.interp(y, TOP_Y, TOP_Z) - .75
            out.append(chased(sx, [(sy * y, z - .35), (sy * (y + .1), z + .4)], .12, .24, 'cut', .03))
        # the framed panel: a raised rim, a scroll with two leaves in it
        rim = [(sy * .95, -1.0), (sy * 3.9, -.75), (sy * 3.35, -3.0), (sy * .95, -3.0), (sy * .95, -1.0)]
        for p, q in zip(rim, rim[1:]):
            out.append(chased(sx, [p, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), q], .24, .02, 'add', .08))
        out.append(curl(sx, sy * 2.15, -2.0, .72, 1.45, np.pi if sy > 0 else 0, -sy, .17, -.02))
        out.append(chased(sx, [(sy * 1.3, -2.7), (sy * 1.45, -1.7), (sy * 2.2, -1.25), (sy * 3.3, -1.15)], .15, -.02))
        out.append(chased(sx, [(sy * 2.5, -2.75), (sy * 3.0, -2.25), (sy * 3.05, -1.6)], .15, -.02))
        # the lower field
        out.append(curl(sx, sy * 1.45, -5.0, .82, 1.5, np.pi / 2, sy, .18, .0))
        out.append(chased(sx, [(sy * .3, -4.4), (sy * 1.6, -4.0), (sy * 2.8, -4.5), (sy * 2.6, -5.4)], .16, .0))
        out.append(chased(sx, [(sy * .35, -5.9), (sy * 1.2, -6.2), (sy * 2.4, -6.0)], .16, .0))
    # the tongue under the ring: a bead, a flat bar, chased across
    out.append(Stroke(Ball(on_band(sx, 0, -.85, .05), (.6, .72, .55)), blend=.15))
    out.append(chased(sx, [(0, -1.1), (0, -2.1), (0, -3.3)], .55, .12, 'add', .12))
    for z in (-1.45, -2.95):
        out.append(chased(sx, [(-.62, z), (0, z), (.62, z)], .12, .68, 'cut', .03))
    out.append(chased(sx, [(0, -1.75), (0, -2.65)], .12, .68, 'cut', .03))
    # the cross band with its notches
    out.append(chased(sx, [(-3.3, -3.55), (-1.6, -3.55), (0, -3.6), (1.6, -3.55), (3.3, -3.55)], .34, .06, 'add', .08))
    for y in np.arange(-2.7, 2.8, .9):
        out.append(chased(sx, [(y - .15, -3.9), (y + .15, -3.2)], .12, .38, 'cut', .03))
    return out


def hoop_point(deg, y, lift=0.0):
    a = np.radians(deg)
    r = np.interp(abs(deg), PHI, R_OUT) + lift
    return (r * np.sin(a), y, -r * np.cos(a))


def hoop():
    """The lower hoop's chasing: a border line each edge and a running vine, a curl and two leaves to each turn."""
    out = []
    width = lambda deg: np.interp(abs(deg), PHI, HALF_WIDTH)
    for sy in (1, -1):                                            # a notched border, no line along the edge
        for d in np.arange(-56, 57, 6.0):
            out.append(Stroke(rod([hoop_point(d - 1.2, sy * (width(d) - .95)), hoop_point(d + 1.2, sy * (width(d) - .3))],
                                  .15), 'cut', .03))
    vine = np.linspace(-56, 56, 90)
    out.append(Stroke(rod([hoop_point(d, .75 * np.sin(np.radians(d) * np.pi / np.radians(16))) for d in vine], .19),
                      'cut', .04))
    for k, deg in enumerate(np.arange(-48, 49, 16)):
        side = 1 if k % 2 == 0 else -1
        y0 = -side * .5
        t = np.linspace(0, 1, 22)
        turn = side * (np.pi / 2 - t * 1.6 * np.pi)
        rad = .95 * (1 - .5 * t)
        pts = [hoop_point(deg + np.degrees(r * np.cos(w) / 13.2), y0 + r * np.sin(w)) for r, w in zip(rad, turn)]
        out.append(Stroke(rod(pts, .16), 'cut', .04))
        for lean_ in (-1, 1):
            out.append(Stroke(rod([hoop_point(deg + lean_ * 4.0, side * .5), hoop_point(deg + lean_ * 6.5, side * 1.2),
                                   hoop_point(deg + lean_ * 5.5, side * 1.85)], [.14, .2, .11]), 'cut', .03))
    return out


def band():
    box = np.array([[-15.0, -8.4, -13.3], [15.0, 8.4, 6.2]])
    return [Stroke(Shape(band_distance, box), blend=.15), liner(1), liner(-1)] + shield(1) + shield(-1) + hoop()


# ---------------------------------------------------------------- the figures on the shoulders

HEAD = np.array([12.25, 0.0, 7.5])
HEAD_HALF = np.array([2.15, 3.2, 3.75])
FACE = (1.18, 1.1)                   # the features spread with the head: along the finger, up and down
TILT = 0.32                           # the face looks a little upwards: the chin stands out, the brow draws back


def lean(sx, x, y, z):
    """A place of a head on side sx: x out from the finger's axis before the tilt."""
    return (sx * (x + TILT * (HEAD[2] - z)), y, z)


CAP_AT, CAP_HALF = (11.8, 10.45), (2.3, 3.2, 1.7)   # the cap: its middle (from the axis, height) and half sizes


def face_x(y, z, lift=0.0, at=(HEAD[0], HEAD[2]), half=HEAD_HALF):
    """The front of a tilted ball (the skull, or the cap) at (y, z), from the finger's axis; past its edge, the
    edge's own depth."""
    a, b, c = half
    middle = at[0] + TILT * (HEAD[2] - at[1])
    k, h, n2 = TILT, z - at[1], 1 + TILT ** 2
    qa = 1 / a ** 2 + k ** 2 / c ** 2
    qb = 2 * k * h * (1 / a ** 2 - 1 / c ** 2)
    qc = (k * h / a) ** 2 + (h / c) ** 2 - n2 * (1 - (y / b) ** 2)
    return middle + (-qb + np.sqrt(max(qb ** 2 - 4 * qa * qc, 0))) / (2 * qa) + lift


def on_face(sx, yz, lift=0.0):
    spread = [(y * FACE[0], HEAD[2] + (z - HEAD[2]) * FACE[1]) for y, z in yz]
    return [(sx * face_x(y, z, lift), y, z) for y, z in spread]


def figure(sx):
    """One shoulder: a capped head with its face, a wing each side and a serpent each side whose head bites the table."""
    tilted = ((1, 0, sx * TILT), (0, 1, 0), (-sx * TILT, 0, 1))
    out = [
        Stroke(Ball(lean(sx, HEAD[0], 0, HEAD[2]), tuple(HEAD_HALF), tilted), blend=.12),
        Stroke(Ball(lean(sx, 12.35, 0, 6.95), (1.6, 1.6, 2.1), tilted), blend=.5),              # jaw and chin
        Stroke(rod([(sx * 12.6, 0, 6.3), (sx * 12.2, 0, 4.4)], [1.45, 1.3]), blend=.3),          # neck, into the band
        Stroke(Ball(lean(sx, CAP_AT[0], 0, CAP_AT[1]), CAP_HALF, tilted), blend=.1),          # the cap
        Stroke(Ball(lean(sx, 12.2, 1.5, 11.05), (.95, 1.05, .8)), blend=.1),
        Stroke(Ball(lean(sx, 12.2, -1.5, 11.05), (.95, 1.05, .8)), blend=.1),
        Stroke(rod([(sx * 11.6, -3.2, 10.35)] + on_face(sx, [(-2.0, 10.3), (-1.0, 10.4), (0, 10.45), (1.0, 10.4),
                   (2.0, 10.3)], .05) + [(sx * 11.6, 3.2, 10.35)], .36), blend=.05),                       # its brim
        Stroke(rod(on_face(sx, [(0, 9.6), (0, 8.55)], .05) + on_face(sx, [(0, 7.6)], .2),
                   [(.2, .2), (.26, .26), (.48, .36)]), blend=.15),                                        # the nose
        Stroke(rod(on_face(sx, [(-.85, 6.5), (0, 6.42), (.85, 6.5)]), .19), 'cut', .06),          # the mouth
        Stroke(rod(on_face(sx, [(-.55, 5.9), (0, 5.82), (.55, 5.9)]), .24), blend=.15),           # the lower lip
    ]
    for sy in (1, -1):
        upper = [(.35, 8.85), (.75, 9.18), (1.3, 9.24), (1.85, 9.08), (2.25, 8.8)]
        lower = [(.35, 8.85), (.9, 8.6), (1.45, 8.56), (2.25, 8.8)]
        out += [Stroke(rod(on_face(sx, [(sy * y, z) for y, z in upper]), .25), blend=.1),        # the heavy upper lid
                Stroke(rod(on_face(sx, [(sy * y, z) for y, z in lower]), .17), blend=.08),
                Stroke(Ball(on_face(sx, [(sy * 1.25, 8.86)])[0], (.3, .3, .26)), blend=.05),
                Stroke(Ball(on_face(sx, [(sy * 1.25, 8.86)], .26)[0], (.13, .13, .13)), 'cut', .02),
                Stroke(rod(on_face(sx, [(sy * .3, 9.45), (sy * 1.3, 9.85), (sy * 2.35, 9.4)], .02), .2), blend=.12)]
        out += wing(sx, sy) + serpent(sx, sy)
    # the cap's chasing: its crest folded over to one side, and two short strokes
    for path, half in (([(-.4, 12.5), (.15, 11.9), (.9, 11.55), (2.0, 11.35)], .17), ([(-2.1, 11.2), (-1.4, 11.8)], .14),
                       ([(-1.45, 10.95), (-.8, 11.45)], .14), ([(1.3, 12.2), (1.9, 11.85)], .13)):
        pts = [(sx * face_x(y, z - .6, -.02, CAP_AT, CAP_HALF), y, z - .6) for y, z in path]
        out.append(Stroke(rod(pts, half), 'cut', .04))
    return out


def wing(sx, sy):
    mid = [(12.75, 2.6, 8.6), (13.25, 4.1, 7.4), (13.15, 5.7, 6.05), (12.6, 7.35, 4.75)]
    pts = [(sx * (x - .35), sy * y, z) for x, y, z in mid]
    side = (0, sy * .61, .79)                                   # across the wing, in the face's plane
    out = [Stroke(Limb(pts, [(1.2, .7), (1.5, .78), (1.55, .78), (1.25, .7)], side, 3.6), blend=.1)]
    def offset(u, lift):
        return [(x + sx * lift, y + u * side[1], z + u * side[2]) for x, y, z in pts]
    for u in (-.55, .05, .55):
        out.append(Stroke(rod(offset(u, .74), .15), 'cut', .03))
    p = np.array(offset(.95, .66))
    for t in np.linspace(.12, .9, 8):
        at = np.array([np.interp(t, np.linspace(0, 1, len(p)), p[:, k]) for k in range(3)])
        tip = at + np.array([0, sy * (.61 * .5 + .35), .79 * .5 - .25])
        out.append(Stroke(rod([tuple(at), tuple(tip)], .11), 'cut', .03))
    return out


def serpent(sx, sy):
    """A shoulder beast: one solid S-curved serpent chased with chevrons, its blunt curled head pressed up under the
    table's edge, its tail running down to a point on the band."""
    body = [(11.45, 5.65, 11.1), (12.25, 6.55, 10.2), (12.75, 7.55, 8.8), (12.7, 7.95, 6.9), (12.45, 7.55, 5.0),
            (13.05, 7.1, 3.0), (13.3, 6.1, 1.0), (13.3, 4.9, -.6)]
    half = [.95, .9, 1.02, 1.12, 1.05, .8, .5, .2]
    pts = [(sx * (x - .35 - (1.0 if sy < 0 else 0)), sy * y, z - (.6 if sy < 0 else 0)) for x, y, z in body]

    back, down = (1.45, .8) if sy < 0 else (0.0, 0.0)                    # the lower pair sits back under the table

    def at(x, y, z):
        return (sx * (x - back), sy * y, z - down)

    out = [
        Stroke(rod(pts, half), blend=.15),
        # the head, placed on the main camera's photo: skull under a brow ridge, one big eye, a long blunt muzzle
        # down and in toward the bezel, and the lower jaw parted from it by the mouth
        Stroke(Ball(at(11.90, 6.45, 11.1), (1.45, 1.25, 1.15), power=2.4), blend=.2),
        Stroke(rod([at(11.05, 6.00, 11.4), at(9.4, 5.4, 11.7)], [.8, .65]), blend=.2),                       # to the plate
        Stroke(Limb([at(11.90, 5.85, 11.25), at(11.45, 5.10, 11.3), at(11.00, 4.25, 11.2)],
                    [(1.05, .9), (.9, .82), (.72, .7)], [at(.85, -.53, 0)] * 3, 3.0), blend=.1),           # muzzle
        Stroke(rod([at(13.1, 5.75, 10.9), at(12.65, 4.9, 11.05), at(11.95, 4.1, 11.05)], [.55, .46, .38]),
               blend=.06),                                                                                  # the jaw
        Stroke(rod([at(12.75, 5.75, 11.95), at(12.1, 5.0, 11.95), at(11.45, 4.1, 11.7), at(11.2, 3.65, 11.3)], .34),
               'cut', .02),                                                                                 # the mouth
        Stroke(rod([at(12.55, 5.1, 11.45), at(12.0, 4.4, 11.3), at(11.55, 3.75, 11.2)], [.3, .34, .34]), 'cut', .02),
        Stroke(rod([at(10.70, 6.15, 11.95), at(11.40, 6.75, 12.3), at(12.40, 6.75, 12.3), at(13.15, 6.00, 11.8)],
                   [.22, .38, .38, .22]), blend=.05),                                                        # the brow
        Stroke(rod([at(10.75, 5.75, 12.15), at(11.55, 6.25, 12.45), at(12.45, 6.30, 12.4), at(13.10, 5.65, 12.0)], .17),
               'cut', .02),                                                                                 # under it
        Stroke(Ball(at(12.00, 5.75, 12.0), (.58, .5, .48)), blend=.02),                                    # the eye
        Stroke(rod([at(12.0 + .64 * np.cos(a), 5.75 + .56 * np.sin(a), 12.15) for a in np.linspace(0, 2 * np.pi, 15)],
                   .14), 'cut', .02),
        Stroke(Ball(at(12.00, 5.75, 12.5), (.22, .22, .22)), 'cut', .02),                                  # its pupil
        Stroke(Ball(at(10.90, 4.40, 11.95), (.22, .26, .25)), 'cut', .02),                                  # nostril
        Stroke(rod([at(10.45, 5.05, 11.8), at(11.00, 4.85, 12.15), at(11.55, 4.50, 11.95)], .12), 'cut', .02),  # snout fold
        Stroke(rod([at(12.45, 6.95, 11.9), at(12.90, 7.45, 12.2)], [.34, .12]), blend=.08),                  # the ear
    ]
    # the neck, broad and blunt, rising past the head and cross-scored; the lower beasts' stops short
    run_ = [at(11.9, 6.7, 10.7), at(12.4, 7.8, 10.5), at(12.55, 8.85, 9.8), at(12.5, 9.55, 8.7), at(12.3, 9.6, 7.5)]
    size = [(1.0, 1.0), (1.45, .9), (1.4, .8), (1.15, .75), (.85, .65)]
    if sy < 0:
        run_, size = run_[:3], [(1.0, 1.0), (1.2, .85), (.85, .7)]
    horn = Limb(run_, size, [(1.0, 0.0, 0.0)] * len(run_), 2.4)        # it arches back and down the shoulder
    out.append(Stroke(horn, blend=.12))
    mid = horn.middle
    wide, tall = (np.interp(np.linspace(0, 1, len(mid)), np.linspace(0, 1, len(size)), [h[k] for h in size])
               for k in (0, 1))
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]
    for place in np.arange(.9, run[-1] - .8, .62):
        k = int(np.searchsorted(run, place))
        d = mid[min(k + 3, len(mid) - 1)] - mid[max(k - 3, 0)]
        d = d / np.linalg.norm(d)
        across = np.cross(d, (0, 0, 1.0))
        across /= np.linalg.norm(across)
        for lean_ in (1, -1):
            up = np.cross(across, d)
            up *= np.sign(up[2] + 1e-9)
            cut = [mid[k] + wide[k] * .97 * np.sin(a) * across + up * tall[k] * .97 * np.cos(a)
                   + d * lean_ * .42 * a for a in sx * np.array([.05, .4, .75, 1.15])]
            out.append(Stroke(rod([tuple(q) for q in cut], .13), 'cut', .02))
    line_ = rod(pts, half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
    for run in np.arange(1.7, length[-1] - 1.4, .95):            # chevrons, each two graver strokes meeting on the back
        i = min(int(np.searchsorted(length, run)), len(line_) - 4)
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = np.array([.6 * sx, 0.0, .8])
        out_ = out_ - d * (d @ out_)
        out_ /= np.linalg.norm(out_)
        across = np.cross(d, out_)
        r = radius[i] * .98
        arc = [p + r * (np.cos(a) * out_ + np.sin(a) * across) + d * (abs(a) * .65) for a in (-1.2, -.6, 0, .6, 1.2)]
        out.append(Stroke(rod([tuple(v) for v in arc], .15), 'cut', .03))
    return out


def work():
    return band() + table() + table_edges() + figure(1) + figure(-1)


@lru_cache(maxsize=2)
def cast_solid(step: float) -> trimesh.Trimesh:
    man = repair.to_manifold(forms.mesh(work(), step)).scale((1, ALONG_FINGER, 1)) - finger_hole(BORE_MM)
    parts = sorted(man.decompose(), key=lambda m: -m.volume())
    loose = [m for m in parts[1:] if m.volume() > .05]
    if loose:
        where = '; '.join(f'{m.volume():.2f} mm3 at {repair.from_manifold(m).centroid.round(1).tolist()}' for m in loose)
        raise ValueError(f'met450957: {len(loose)} loose parts or hollows beside the ring: {where}')
    return one_body(repair.from_manifold(parts[0].simplify(SIMPLIFY_MM)))


def order() -> Order:
    return Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, design='met450957')


def build(photo: Path, step: float = STEP_MM) -> Piece:
    camera = Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])})
    return Piece(cast_solid(step), [], order(), camera, [])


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

    from bench import look

    columns = []
    cameras = {'sf48-154-10b.jpg': CAMERA, **OTHER_CAMERAS}
    for name, c in cameras.items():
        cam = Camera(**{**c, 'rot': np.array(c['rot'])})
        made = look.render(piece.metal, [], cam, out / 'views' / Path(name).stem, views=('photo',), size=900)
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


def lighter_piece(piece: Piece) -> Piece | None:
    """The engine's open back, turned by 20 microradians (0.3 um at the rim). Its flat floors lie along the overlap
    check's ray lattice, where a ray through an edge miscounts and reports overlapping shells in empty space (winding
    number 0 there); the turned solid is measured by the same, unchanged check. None: the engine finds nothing to take."""
    from bench import versions

    metal, _ = versions.lighter_metal(piece)
    if metal is None:
        return None
    c, s = np.cos(2e-5), np.sin(2e-5)
    turned = trimesh.Trimesh(metal.vertices @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]]), metal.faces, process=False)
    return replace(piece, metal=turned)


def main(photos: Path, out: Path) -> int:
    from bench import versions

    piece = build(photos / 'sf48-154-10b.jpg')
    out.mkdir(parents=True, exist_ok=True)
    pictures(piece, photos, out)
    rep = versions.two_versions(piece, out, lighter=lighter_piece(piece))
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
