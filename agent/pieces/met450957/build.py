"""met450957: a 12th-13th century gold ring, cast and chased (The Metropolitan Museum of Art, 48.154.10, object
450957, Open Access). Gift of Alastair Bradley Martin, 1948.

A hexagonal table with scroll fields round a pierced quatrefoil of two interlaced dragons, an animal head at each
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
CAMERA = dict(rot=[[0.99938568, 0.02966579, -0.0188365], [-0.03492119, 0.89838973, -0.43781884], [0.00394305, 0.43819835, 0.89886615]],
              dist=102.24, focal=3097.21, cx=548.2, cy=336.26, width=1140, height=893)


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


# the quatrefoil: four lobes, clockwise from the upper left cusp; cusp to cusp
LOBES = [
    [(420, 430), (455, 330), (500, 195), (620, 110), (775, 85), (920, 100), (1070, 180), (1125, 270), (1170, 430)],
    [(1170, 430), (1310, 465), (1420, 550), (1485, 660), (1505, 800), (1470, 940), (1390, 1050), (1280, 1125), (1170, 1140)],
    [(1170, 1140), (1130, 1260), (1060, 1400), (920, 1510), (780, 1545), (630, 1510), (500, 1400), (430, 1280), (400, 1170)],
    [(400, 1170), (290, 1135), (165, 1050), (95, 930), (85, 800), (140, 680), (250, 545), (340, 480), (420, 430)],
]


def smooth(points, step=.25, closed=False):
    """A traced line as a spline, a point about every `step` mm."""
    from scipy.interpolate import splev, splprep
    p = np.asarray(points, float)
    if closed:
        p = np.r_[p, p[:1]]
    tck, _ = splprep(p.T, s=0, k=min(3, len(p) - 1), per=closed)
    length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
    return np.stack(splev(np.linspace(0, 1, max(int(length / step), 4)), tck), 1)


LOBE_LINES = [smooth(mm(lobe)) for lobe in LOBES]
OPENING = [tuple(p) for line_ in LOBE_LINES for p in line_[:-1]]


def offset(points, d):
    """The line moved d mm to its left (outwards, for the lobes, which run clockwise)."""
    t = np.gradient(points, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return points + d * np.c_[-t[:, 1], t[:, 0]]


# the pierced places, as the photo shows them dark
HOLES_PX = [
    [(690, 115), (770, 95), (900, 108), (860, 145), (760, 150)],
    [(470, 340), (490, 245), (555, 195), (595, 250), (550, 345), (495, 365)],
    [(985, 185), (1045, 160), (1105, 240), (1060, 305), (995, 280)],
    [(700, 265), (785, 225), (860, 265), (775, 355)],
    [(640, 375), (690, 372), (730, 440), (660, 520), (635, 450)],
    [(815, 425), (880, 340), (925, 415), (900, 495), (840, 515)],
    [(690, 580), (765, 480), (830, 565), (760, 610)],
    [(200, 615), (290, 520), (350, 500), (365, 565), (300, 645), (215, 645)],
    [(1190, 450), (1290, 465), (1350, 525), (1285, 575), (1200, 550)],
    [(95, 800), (170, 860), (185, 950), (130, 975), (90, 890)],
    [(1350, 800), (1410, 660), (1465, 680), (1460, 775), (1400, 860), (1350, 855)],
    [(300, 830), (370, 745), (455, 725), (530, 765), (440, 800), (330, 880)],
    [(390, 960), (450, 890), (550, 815), (575, 860), (475, 965), (410, 995)],
    [(440, 1055), (585, 985), (610, 1040), (530, 1085), (460, 1085)],
    [(1000, 730), (1100, 670), (1180, 750), (1165, 790), (1060, 735)],
    [(975, 810), (1065, 815), (1140, 870), (1135, 900), (1035, 885)],
    [(915, 915), (1010, 965), (1070, 1005), (990, 1010), (925, 965)],
    [(690, 985), (750, 915), (825, 955), (750, 1030)],
    [(640, 1070), (690, 1045), (735, 1135), (655, 1175)],
    [(815, 1090), (875, 1045), (910, 1150), (830, 1170)],
    [(705, 1265), (772, 1175), (835, 1245), (765, 1290)],
    [(525, 1345), (575, 1320), (625, 1370), (590, 1420), (540, 1400)],
    [(915, 1350), (970, 1320), (1010, 1370), (965, 1420), (920, 1400)],
]

# by their number in HOLES_PX: the small round ones of the ring as they are, those behind curls and saltires smaller
HOLE_SIZE = {**{k: .84 for k in (3, 4, 5, 6, 17, 18, 19, 20)}, **{k: .74 for k in (11, 12, 13, 14, 15, 16)},
             **{k: 1.08 for k in (1, 2, 7, 8, 21, 22)}}
FLOOR_Z = 11.35                       # the sheet under the dragons, 1.6 mm below the frame's top
FRAME_TOP = 13.3


def ribbon(px, half_w, z, half_h=.6, power=2.6):
    """A dragon's body or limb: (u, v) points, half width (mm, one or per point) and the height of its middle."""
    pts = mm(px)
    w = np.broadcast_to(np.asarray(half_w, float), (len(pts),))
    z = np.broadcast_to(np.asarray(z, float), (len(pts),))
    return Stroke(Limb([(x, y, h) for (x, y), h in zip(pts, z)], np.c_[w, np.full(len(w), half_h)],
                       tuple(_across(pts)), power), blend=.08)


def _across(pts):
    d = np.gradient(np.asarray(pts, float), axis=0)
    n = np.c_[-d[:, 1], d[:, 0], np.zeros(len(d))]
    return [tuple(v) for v in n / np.linalg.norm(n, axis=1)[:, None]]


def chisel(px, offsets=(), feather=None, z=12.45, r=.13, deep=.22):
    """The graver on a ribbon whose top is at z: lines along it, and slanting feather strokes (spacing, reach in mm).
    The cutter is tall, so that it still bites where the ribbon's round back falls away."""
    out = []
    q = smooth(mm(px), .15)
    d = np.gradient(q, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.c_[-d[:, 1], d[:, 0]]
    z = np.interp(np.linspace(0, 1, len(q)), np.linspace(0, 1, len(np.atleast_1d(z))), np.atleast_1d(z))
    z = z + .35 - deep
    for off in offsets:
        out.append(Stroke(line([tuple(p) for p in q + off * n], (.35, r), z), 'cut', .04))
    if feather:
        pitch, reach = feather
        at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        for u in np.arange(.4, at[-1] - .3, pitch):
            i = int(np.searchsorted(at, u))
            for k in (1, -1):
                tip = q[i] + reach * k * n[i] + .6 * d[i]
                out.append(Stroke(line([tuple(q[i] + .1 * k * n[i]), tuple(tip)], (.35, r), [z[i], z[i] - .08]),
                                  'cut', .03))
    return out


def lace():
    """The two interlaced dragons: a low pierced floor, their wings and bodies standing on it, one over the other,
    the heads curled at the crossing; then the piercings, and across them the tail loops and the two saltires."""
    from matplotlib.path import Path as Outline
    z0, _ = TABLE_Z
    grown = [(x * 1.03, y * 1.03 - .01) for x, y in OPENING]
    out = [Stroke(Prism(grown, z0, FLOOR_Z, round=.2), blend=.1)]

    wing_r = [(1120, 470), (1215, 610), (1290, 760), (1300, 940), (1200, 1085), (1090, 1140)]
    wing_l = [(440, 470), (320, 640), (225, 740), (225, 870), (300, 1010), (440, 1130), (540, 1180)]
    out += [ribbon(wing_r, [.6, .9, 1.15, 1.1, .85, .5], [11.75, 11.8, 11.85, 11.85, 11.75, 11.65]),
            ribbon(wing_l, [.5, .75, .9, .9, .8, .6, .35], [11.75, 11.8, 11.85, 11.85, 11.75, 11.65, 11.6])]
    # the wings' roots: the masses between the arms and the wings, and under the crossing
    for px, w in (([(1110, 560), (1010, 650), (930, 740)], [.75, .7, .55]),
                  ([(1150, 1020), (1050, 960), (960, 880)], [.7, .65, .5]),
                  ([(420, 570), (520, 660), (620, 740)], [.6, .65, .55]),
                  ([(990, 1180), (920, 1290), (850, 1400)], [.65, .6, .4]),
                  ([(560, 1180), (630, 1300), (710, 1400)], [.45, .5, .4])):
        out.append(ribbon(px, w, 11.75, .55))
        out += chisel(px, offsets=(-.25, .2), feather=(.48, .55), z=12.3)
    # the wing feathers fill each lobe inside the frame; the floor left between is picked over with the graver
    for lobe in LOBE_LINES:
        rib = offset(lobe, -.8)[3:-3]
        out.append(Stroke(line([tuple(p) for p in rib], (.55, .48), 11.45, power=2.4), blend=.15))
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rib, axis=0), axis=1))]
        for at in np.arange(.35, run[-1] - .2, .46):
            c = np.array([np.interp(at, run, rib[:, k]) for k in (0, 1)])
            d = np.array([np.interp(at + .2, run, rib[:, k]) - np.interp(at - .2, run, rib[:, k]) for k in (0, 1)])
            d /= np.linalg.norm(d)
            n = np.array([-d[1], d[0]])
            out.append(Stroke(line([tuple(c - .5 * n), tuple(c), tuple(c + .5 * n + .42 * d)], (.34, .12),
                                   [11.85, 11.98, 11.85]), 'cut', .03))
    inner = Outline(np.asarray(OPENING))
    for i, x in enumerate(np.arange(-7.2, 7.3, .62)):
        for j, y in enumerate(np.arange(-8.0, 8.1, .62)):
            p = np.array([x + .31 * (j % 2), y])
            if inner.contains_point(p):
                a = (i + 2 * j) % 4 * np.pi / 4
                d = .2 * np.array([np.cos(a), np.sin(a)])
                out.append(Stroke(line([tuple(p - d), tuple(p + d)], .13, FLOOR_Z + .02), 'cut', .03))
    # the two bodies: pointed ovals above and below, and the arms that cross between them
    top = [(775, 180), (665, 262), (615, 400), (660, 545), (775, 660)]
    bottom = [(775, 875), (665, 975), (630, 1100), (665, 1260), (775, 1450)]
    for side in (top, bottom):
        other = [(1550 - u, v) for u, v in side]
        for px in (side, other):
            out.append(ribbon(px, .39, [12.0, 12.15, 12.2, 12.15, 12.0]))
    nw_se = [(390, 420), (530, 560), (660, 690), (775, 765), (890, 860), (1010, 990), (1135, 1125)]
    ne_sw = [(1180, 420), (1040, 560), (900, 690), (775, 765), (660, 870), (545, 1000), (425, 1140)]
    out += [ribbon(nw_se, [1.05, 1.08, 1.0, .72, .82, .9, .75], [11.9, 12.05, 12.3, 12.45, 12.2, 12.0, 11.85], .65),
            ribbon(ne_sw, [1.05, 1.08, 1.0, .68, .82, .9, .75], [11.9, 12.05, 12.15, 11.95, 12.05, 12.0, 11.85], .65)]
    # chasing
    out += chisel(wing_r, offsets=(-.15, .35), feather=(.45, 1.0), z=[12.35, 12.4, 12.45, 12.45, 12.35, 12.25])
    out += chisel(wing_l, offsets=(-.35, .15), feather=(.45, .85), z=[12.35, 12.4, 12.45, 12.45, 12.35, 12.25, 12.2])
    out += chisel(nw_se[:4], offsets=(-.6, -.2, .2, .6), z=[12.5, 12.65, 12.9, 13.05])
    out += chisel(ne_sw[:4], offsets=(-.6, -.2, .2, .6), z=[12.5, 12.65, 12.75, 12.55])
    out += chisel(nw_se[3:], offsets=(0,), feather=(.48, .7), z=[13.0, 12.8, 12.6, 12.45])
    out += chisel(ne_sw[3:], offsets=(0,), feather=(.48, .7), z=[12.55, 12.65, 12.6, 12.45])
    for side in (top, bottom):
        for px in (side, [(1550 - u, v) for u, v in side]):
            out += chisel(px, offsets=(0,), z=[12.6, 12.75, 12.8, 12.75, 12.6], deep=.18)
    # the combs beside the heads: short bars across each upper arm
    for base, top_z in (((545, 590), 12.95), ((990, 590), 12.75)):
        sx = 1 if base[0] < 775 else -1
        for k in range(4):
            u, v = base[0] + sx * 32 * k, base[1] + 34 * k
            out += chisel([(u - sx * 45, v + 45), (u + sx * 30, v - 30)], offsets=(0,), z=top_z - .12, r=.12)
    # the two heads, curled at the crossing: a swelling, the curl of the snout, an eye
    for (u, v), hand in (((635, 765), 1), ((915, 765), -1)):
        (x, y), = mm([(u, v)])
        out.append(Stroke(Ball((x, y + .1, 12.2), (1.05, 1.2, .85), power=2.4), blend=.15))
        out.append(Stroke(line(spiral(x, y + .1, .85, 1.45, np.pi / 2, hand=hand), .15, 13.03), 'cut', .04))
        out.append(Stroke(Ball((x - hand * .05, y + .05, 13.0), (.22, .22, .22)), 'cut', .03))
    for u, v in ((655, 885), (700, 885), (670, 935)):                  # three punched marks under the left head
        (x, y), = mm([(u, v)])
        out.append(Stroke(Ball((x, y, 12.45), (.17, .17, .35)), 'cut', .02))
    # the piercings go right through
    for k, hole in enumerate(HOLES_PX):
        px = np.asarray(hole, float)
        px = px.mean(0) + HOLE_SIZE.get(k, 1.0) * (px - px.mean(0))
        ring = [tuple(p) for p in smooth(mm(px), .15, closed=True)]
        out.append(Stroke(Prism(ring, z0 - 1.0, 14.0, round=.1), 'cut', .15))
    # the tail loops and the saltires hang across the openings
    left = [(575, 830), (475, 840), (390, 885), (340, 955), (370, 1020), (460, 1030), (565, 985)]
    right = [(925, 800), (1020, 750), (1120, 770), (1165, 840), (1115, 915), (1025, 930), (945, 900)]
    for px in (left, right):
        out.append(ribbon(px, [.45, .52, .58, .6, .58, .52, .45], [12.05, 12.1, 12.2, 12.25, 12.2, 12.1, 12.05], .55, 2.3))
        out += chisel(px, offsets=(0,), z=12.76, r=.14, deep=.22)
    for y_top, y_low in ((305, 525), (1045, 1220)):
        for u0, u1, lift in ((685, 865, .12), (865, 685, -.12)):
            out.append(ribbon([(u0, y_top), (775, (y_top + y_low) / 2), (u1, y_low)], .29,
                              [11.75, 11.95 + lift, 11.75], .42, 2.6))
    return out


def frame():
    """The bold hatched frame of the quatrefoil, a groove, and a thin raised line outside it."""
    out = []
    for lobe in LOBE_LINES:
        mid = offset(lobe, .52)
        out.append(Stroke(line([tuple(p) for p in mid], (.65, .72), FRAME_TOP - .65, power=4.0), blend=.05))
    for lobe in LOBE_LINES:
        mid = offset(lobe, .52)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]
        for at in np.arange(.45, s[-1] - .25, .72):
            c = np.array([np.interp(at, s, mid[:, k]) for k in (0, 1)])
            d = np.array([np.interp(at + .2, s, mid[:, k]) - np.interp(at - .2, s, mid[:, k]) for k in (0, 1)])
            d /= np.linalg.norm(d)
            n = np.array([-d[1], d[0]])
            out.append(Stroke(line([tuple(c - .3 * n - .08 * d), tuple(c + .8 * n + .08 * d)], .15, FRAME_TOP + .0),
                              'cut', .03))
        out.append(Stroke(line([tuple(p) for p in offset(lobe, 1.36)], .18, 12.66), 'cut', .04))
        out.append(Stroke(line([tuple(p) for p in offset(lobe, 1.76)], .23, 12.7), blend=.05))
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
SCROLLS_PX = [
    [(345, 200), (300, 195), (270, 230), (290, 262), (322, 250), (312, 225)],
    [(362, 222), (350, 285), (300, 330), (262, 385), (248, 445), (205, 470), (165, 500)],
    [(300, 328), (248, 292), (215, 312), (226, 350), (254, 345)],
    [(262, 385), (192, 368), (165, 398), (180, 432), (210, 420)],
    [(390, 128), (450, 145), (510, 125), (548, 103)],
    [(368, 185), (420, 160), (480, 165), (505, 145), (480, 132)],
    [(170, 560), (215, 620), (232, 690), (290, 722), (332, 700), (315, 678)],
    [(232, 690), (236, 765), (290, 805), (332, 772), (318, 750)],
    [(300, 724), (355, 790), (392, 858), (448, 900), (495, 915)],
    [(310, 868), (375, 925), (455, 938), (512, 958), (548, 975)],
    [(352, 962), (420, 948), (432, 968)],
    [(250, 540), (190, 540), (150, 560), (162, 590), (188, 580)],
]


SUNK = .3                              # mm, the fields' ground under the table's top
# curls that fill the two side points (same pixels as SCROLLS_PX)
MORE_PX = [
    [(105, 540), (120, 490), (165, 475), (190, 500), (170, 515)],
    [(115, 600), (140, 640), (185, 650), (200, 622), (180, 610)],
    [(200, 330), (170, 385), (135, 425), (105, 465)],
    [(160, 720), (185, 770), (215, 815)],
]


def flat_px(p):
    return ((p[0] - 575) / 45, (557 - p[1]) / 45)


def ground():
    """The fields' worked ground: short graver strokes, turned this way and that, wherever no leaf or frame lies."""
    from matplotlib.path import Path as Outline
    taken = [np.asarray([flat_px(p) for p in scroll]) for scroll in SCROLLS_PX]
    taken = np.concatenate([smooth(t, .15) for t in taken])
    taken = np.concatenate([taken, taken * (-1, 1)])
    frame_line = np.concatenate([offset(lobe, 1.95) for lobe in LOBE_LINES])
    inner = Outline(np.asarray(OPENING))
    field_ = Outline(np.asarray(HEX, float) * .83)
    out, z1 = [], TABLE_Z[1]
    for i, x in enumerate(np.arange(-10.5, 10.6, .72)):
        for j, y in enumerate(np.arange(-8.6, 8.7, .72)):
            p = np.array([x + .36 * (j % 2), y])
            if (not field_.contains_point(p) or inner.contains_point(p)
                    or np.linalg.norm(frame_line - p, axis=1).min() < .75 or np.linalg.norm(taken - p, axis=1).min() < .6):
                continue
            a = (i * 2 + j) % 4 * np.pi / 4
            d = .17 * np.array([np.cos(a), np.sin(a)])
            out.append(Stroke(line([tuple(p - d), tuple(p + d)], .13, z1 - SUNK + .02), 'cut', .03))
    return out


def table():
    z0, z1 = TABLE_Z
    plate = [(x * .975, y * .975) for x, y in HEX]
    out = [Stroke(Prism(plate, z0, z1, holes=(OPENING,), round=.22))]
    out += frame()
    out += lace()
    # the notched rim along the outer edge
    closed = [(x * .915, y * .915) for x, y in HEX]
    closed += closed[:1]
    ring = [tuple(p) for a, b in zip(closed, closed[1:])
            for p in np.linspace(a, b, max(int(np.hypot(b[0] - a[0], b[1] - a[1]) / .5), 1), endpoint=False)]
    ring += ring[:1]
    out.append(Stroke(line(ring, .4, z1 - .02), blend=.05))
    p = np.array(ring)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    for at in np.arange(.3, s[-1], .95):
        c = np.array([np.interp(at, s, p[:, k]) for k in (0, 1)])
        d = np.array([np.interp(at + .2, s, p[:, k]) - np.interp(at - .2, s, p[:, k]) for k in (0, 1)])
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        out.append(Stroke(line([tuple(c - .48 * n - .14 * d), tuple(c + .48 * n + .14 * d)], .14, z1 + .34), 'cut', .03))
    # the four fields: their ground sunk, the leaf scrolls standing up from it, a fine line run down every leaf
    border = [tuple(p) for lobe in LOBE_LINES for p in offset(lobe, 2.0)[:-1]]
    out.append(Stroke(Prism([(x * .84, y * .84) for x, y in HEX], z1 - SUNK, z1 + 1.0, holes=(border,), round=.1),
                      'cut', .08))
    for sx in (1, -1):
        for scroll in SCROLLS_PX + MORE_PX:
            pts = np.array([(sx * flat_px(p)[0], flat_px(p)[1]) for p in scroll])
            d = np.gradient(pts, axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
            out.append(Stroke(line([tuple(p) for p in pts], .29, z1 - .2), blend=.06))
            out.append(Stroke(line([tuple(p) for p in pts], .11, z1 + .1), 'cut', .03))
            tendril = [tuple(p) for p in pts + sx * .62 * n]
            out.append(Stroke(line(tendril, .26, z1 - .25), blend=.06))
            if len(tendril) > 3:
                out.append(Stroke(line(tendril[1:-1], .1, z1 + .02), 'cut', .03))
    out += ground()
    # the double line that frames each field, along the four slanting sides and the two long ones
    hexagon = np.array(HEX, float)
    for a, b in zip(hexagon, np.roll(hexagon, -1, 0)):
        for scale in (.845,):
            p, q = a * scale, b * scale
            out.append(Stroke(line([tuple(p + (q - p) * .12), tuple(p + (q - p) * .88)], .16, z1 + .02), 'cut', .04))
    return out


def table_edges():
    """The six side faces: two chased lines with slanting leaf strokes between, a bud in the middle of the two long
    sides, and the six corner knobs."""
    z0, z1 = TABLE_Z
    plate = np.array(HEX, float) * .975
    out = []
    for a, b in zip(plate, np.roll(plate, -1, 0)):
        d = (b - a) / np.linalg.norm(b - a)
        length = np.linalg.norm(b - a)
        for z in (z0 + .4, z1 - .4):
            out.append(Stroke(line([tuple(a + d), tuple(b - d)], .13, z), 'cut', .03))
        for k, at in enumerate(np.arange(1.7, length - 1.6, .85)):
            lean = .45 if at < length / 2 else -.45
            out.append(Stroke(line([tuple(a + d * at), tuple(a + d * (at + lean))], .12, [z0 + .55, z1 - .55]), 'cut', .03))
    for sy in (1, -1):                            # the mount in the middle of each long side, two curls chased on it
        y = sy * 10.55
        out.append(Stroke(Limb([(0, y, z0 + .2), (0, y, z1 - .1)], [(1.55, .55), (.7, .5)], (1, 0, 0), 3.0), blend=.1))
        out.append(Stroke(Ball((0, y - sy * .1, z1), (1.0, .75, .5)), blend=.1))
        for sx in (1, -1):
            curl = [(sx * .15, z0 + .55), (sx * .55, z0 + .8), (sx * .75, z0 + 1.35), (sx * .45, z0 + 1.55)]
            out.append(Stroke(rod([(u, y + sy * .55, z) for u, z in curl], .12), 'cut', .03))
    for x, y in HEX:
        # over a face the head is smaller and set back, so that the capped head below it stands in front
        out += beast(x, y) if y else beast(x * .945, y, BEAST * .84)
    return out


BEAST = .98


def beast(x, y, size_=BEAST):
    """A corner's animal head, its jaws shut on the edge of the table: the rounded skull and long muzzle lie on the
    top, two eyes and two ears, the lower jaw under the plate, the mouth cut round between them."""
    z0, z1 = TABLE_Z
    d = np.array([x, y, 0.0]) / np.hypot(x, y)
    t = np.array([-d[1], d[0], 0.0])
    corner = np.array([x, y, 0.0])

    k_ = size_                                    # its size, about the middle of the plate's edge

    def at(out_, side, z):
        return tuple(corner + k_ * out_ * d + k_ * side * t + (0, 0, z1 - .7 + k_ * (z - z1 + .7)))

    def size(*half):
        return tuple(k_ * h for h in half)

    def bar(points, half):
        return rod(points, list(np.multiply(half, k_)) if isinstance(half, list) else half * k_)

    axes = (tuple(d), tuple(t), (0, 0, 1))
    out = [
        Stroke(Ball(at(.2, 0, z1 - .7), size(1.1, 1.38, 1.25), axes, 3.0), blend=.15),                    # the face, outwards
        Stroke(Ball(at(.05, 0, z1 + .2), size(1.42, 1.45, .92), axes, 2.3), blend=.25),                     # the skull
        Stroke(bar([at(-.2, 0, z1 + .4), at(-1.0, 0, z1 + .35), at(-1.75, 0, z1 + .1)], [1.1, .82, .5]), blend=.25),
        Stroke(bar([at(-.1, 0, z0 + .1), at(-.7, 0, z0), at(-1.25, 0, z0 + .05)], [.65, .55, .38]), blend=.2),
    ]
    for k in (1, -1):
        out += [
            Stroke(Ball(at(-.25, .82 * k, z1 + .62), size(.48, .42, .42), axes), blend=.08),             # the eye
            Stroke(bar([at(.0, .8 * k, z1 + .98), at(-.35, 1.02 * k, z1 + .96), at(-.68, .85 * k, z1 + .75)], .12),
                   'cut', .03),                                                                     # its lid
            Stroke(Ball(at(-.3, 1.15 * k, z1 + .72), size(.18, .18, .18)), 'cut', .02),                  # its pupil
            Stroke(bar([at(.55, .75 * k, z1 + .65), at(.95, .98 * k, z1 + .7)], [.36, .3]), blend=.15),   # the ear
            Stroke(bar([at(-1.55, .5 * k, z1 - .12), at(-.6, 1.05 * k, z1 - .45), at(.3, 1.34 * k, z1 - .55),
                        at(1.05, .9 * k, z1 - .75), at(1.3, .3 * k, z1 - 1.05)], .17), 'cut', .06),   # the mouth
            Stroke(bar([at(1.25, .72 * k, z1 - .15), at(1.33, .42 * k, z1 + .05), at(1.3, .2 * k, z1 - .25)], .14),
                   'cut', .03),                                                                     # the nostril
        ]
    out.append(Stroke(bar([at(.55, 0, z1 + 1.02), at(-.4, 0, z1 + 1.12), at(-1.5, 0, z1 + .7)], .13), 'cut', .05))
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

HEAD = np.array([12.25, 0.0, 8.1])
HEAD_HALF = np.array([2.15, 3.3, 3.95])
FACE = (1.1, 1.1)                   # the features spread with the head: along the finger, up and down
TILT = 0.32                           # the face looks a little upwards: the chin stands out, the brow draws back


def lean(sx, x, y, z):
    """A place of a head on side sx: x out from the finger's axis before the tilt."""
    return (sx * (x + TILT * (HEAD[2] - z)), y, z)


CAP_AT, CAP_HALF = (12.1, 11.05), (2.45, 3.3, 1.8)   # the cap: its middle (from the axis, height) and half sizes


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
        Stroke(Ball(lean(sx, 13.05, .25, 12.0), (1.05, 1.15, 1.0)), blend=.25),                      # its crest
        Stroke(Ball(lean(sx, 12.45, 1.5, 11.75), (.95, 1.05, .8)), blend=.1),
        Stroke(Ball(lean(sx, 12.45, -1.5, 11.75), (.95, 1.05, .8)), blend=.1),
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
        pts = [(sx * face_x(y, z, -.02, CAP_AT, CAP_HALF), y, z) for y, z in path]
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


# the beasts' landmarks on the build (x, |y|, z), placed from the photo sf48-154-10a.jpg and measured with bench.face
BEAST_MARKS = dict(muzzle=(13.45, 4.5, 12.95), back=(13.0, 6.7, 12.45), neck=(12.9, 6.8, 9.9), flank=(12.9, 8.0, 7.3))


def serpent(sx, sy):
    """A shoulder beast: a thick chased body coming up round the wing into a neck, and on it a modelled head with its
    brow, eye, long snout and open jaw, shut on the corner of the table."""
    body = [(12.0, 5.7, 11.6), (12.5, 6.45, 10.5), (12.75, 7.55, 8.9), (12.65, 7.95, 6.9), (12.35, 7.55, 5.2),
            (11.95, 6.3, 3.85), (11.5, 4.9, 3.0)]
    half = [1.05, .76, .92, 1.16, 1.16, .95, .65]
    pts = [(sx * (x - .35), sy * y, z) for x, y, z in body]

    def at(x, y, z):
        if sx > 0 > sy and z > 10.9:                   # the photo's left beast carries its head higher and farther out
            y, z = y + .4, z + .55
        return (sx * x, sy * y, z)

    out = [
        Stroke(rod(pts, half), blend=.12),
        Stroke(Ball(at(12.45, 5.8, 12.15), (1.55, 1.4, 1.32), power=2.4), blend=.15),                        # the skull
        Stroke(rod([at(11.9, 5.5, 11.9), at(10.6, 5.2, 11.95), at(9.8, 5.2, 11.85)], [1.0, .75, .55]), blend=.2),   # bite
        # a blunt muzzle up and towards the face, the lower jaw under it
        Stroke(rod([at(12.75, 5.55, 12.45), at(12.9, 5.0, 12.75), at(12.85, 4.7, 12.8)], [.92, .76, .66]), blend=.15),
        Stroke(rod([at(12.65, 5.6, 11.6), at(12.8, 5.0, 11.8), at(12.75, 4.65, 11.95)], [.62, .5, .38]), blend=.06),
        Stroke(rod([at(12.3, 6.35, 12.85), at(12.15, 6.85, 13.15)], [.45, .32]), blend=.12),                # the ear
        Stroke(rod([at(13.3, 6.55, 12.75), at(13.85, 5.85, 13.05), at(13.7, 5.15, 13.0)], [.22, .3, .22]), blend=.1),  # brow
        Stroke(Ball(at(13.68, 5.75, 12.55), (.4, .4, .34)), blend=.05),                                     # the eye
        Stroke(rod([at(13.95, 6.15, 12.5), at(14.08, 5.75, 12.88), at(14.0, 5.35, 12.55), at(14.08, 5.75, 12.22),
                    at(13.95, 6.15, 12.5)], .11), 'cut', .03),
        Stroke(Ball(at(14.1, 5.75, 12.55), (.16, .16, .16)), 'cut', .02),
        # the mouth, running back from the muzzle's end, the lip over it, a nostril
        Stroke(rod([at(13.3, 4.35, 12.4), at(13.7, 4.9, 12.2), at(13.85, 5.5, 11.85), at(13.6, 6.1, 11.6)],
                   [.2, .25, .24, .16]), 'cut', .04),
        Stroke(rod([at(13.45, 4.4, 12.75), at(13.85, 5.0, 12.6)], .11), 'cut', .03),
        Stroke(Ball(at(13.55, 4.55, 13.05), (.18, .18, .18)), 'cut', .02),
    ]
    for k in (0, 1):                                                                    # creases behind the jaw
        out.append(Stroke(rod([at(13.6, 6.45 + .42 * k, 12.55 - .35 * k), at(13.8, 6.5 + .42 * k, 11.8 - .4 * k),
                               at(13.35, 6.1 + .42 * k, 11.15 - .4 * k)], .11), 'cut', .03))
    line_ = rod(pts, half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
    for k, run in enumerate(np.arange(1.6, length[-1] - .7, 1.0)):           # chevrons, each two graver strokes meeting on the back
        i = min(int(np.searchsorted(length, run)), len(line_) - 4)
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = np.array([sx, 0.0, 0.0]) - d * d[0] * sx
        out_ /= np.linalg.norm(out_)
        across = np.cross(d, out_)
        r = radius[i] * .99
        arc = [p + r * (np.cos(a) * out_ + np.sin(a) * across) + d * (abs(a) * .75) for a in (-1.25, -.65, 0, .65, 1.25)]
        out.append(Stroke(rod([tuple(q) for q in arc], .15), 'cut', .03))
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


def main(photos: Path, out: Path) -> int:
    from bench import versions

    piece = build(photos / 'sf48-154-10b.jpg')
    out.mkdir(parents=True, exist_ok=True)
    pictures(piece, photos, out)
    rep = versions.two_versions(piece, out)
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
