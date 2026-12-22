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
PIERCINGS = [((0, 7.62), 1.9, .62, 0),
             ((-3.0, 5.85), 1.55, 1.1, 55), ((3.0, 5.85), 1.55, 1.1, 125),
             ((-5.55, 2.65), 1.35, 1.05, 30), ((5.55, 2.65), 1.35, 1.05, 150),
             ((-7.05, -.15), 1.9, 1.0, 95), ((7.05, -.15), 1.9, 1.0, 85),
             ((-2.35, -6.2), 1.25, 1.2, 0), ((2.35, -6.2), 1.25, 1.2, 0)]
# the openings behind the pointed ovals and the U hooks
OVAL_OPENINGS = [[(0, 6.75), (1.0, 6.0), (1.45, 4.7), (1.0, 3.4), (0, 2.45), (-1.0, 3.4), (-1.45, 4.7), (-1.0, 6.0)],
                 [(0, -1.55), (1.0, -2.4), (1.45, -3.5), (1.0, -4.7), (0, -5.7), (-1.0, -4.7), (-1.45, -3.5), (-1.0, -2.4)]]
HOOK_OPENINGS = [(-3.75, -.8, 1.65, 1.6), (3.3, -.3, 1.6, 1.6)]        # centre and the two half widths
SINK = .4                                      # the lace lies this far below its first drawing, sunk inside the frame
FLOOR_Z = 11.35                       # the sheet under the dragons, 1.6 mm below the frame's top
FRAME_TOP = 13.0


def ribbon(px, half_w, z, half_h=.6, power=2.6):
    """A dragon's body or limb: (u, v) points, half width (mm, one or per point) and the height of its middle."""
    pts = mm(px)
    w = np.broadcast_to(np.asarray(half_w, float), (len(pts),))
    z = np.broadcast_to(np.asarray(z, float), (len(pts),)) - SINK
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
    z = z + .35 - deep - SINK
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
    # the two bodies: pointed ovals above and below, and the arms that cross between them
    top = [(775, 225), (665, 295), (625, 415), (665, 545), (775, 660)]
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
    # the two heads, engraved where the arms cross: a curled snout and an eye
    for x, hand in ((-1.3, 1), (1.3, -1)):
        out.append(Stroke(line(spiral(x, .75, .8, 1.5, np.pi / 2, hand=hand), .13, 12.95 - SINK), 'cut', .03))
        out.append(Stroke(Ball((x, .75, 12.95 - SINK), (.2, .2, .2)), 'cut', .02))
    # the openings behind the four devices, then the nine piercings, clean through
    rings = [smooth(ring, .15, closed=True) for ring in OVAL_OPENINGS]
    for x, y, a, b in HOOK_OPENINGS:
        t = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        rings.append(np.c_[x + a * np.cos(t), y + b * np.sin(t)])
    for (x, y), length, width, turn in PIERCINGS:
        t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        c, d = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        u, v = length / 2 * np.cos(t), width / 2 * np.sin(t)
        rings.append(np.c_[x + c * u - d * v, y + d * u + c * v])
    for ring in rings:
        out.append(Stroke(Prism([tuple(p) for p in ring], z0 - 1.0, 14.0, round=.1), 'cut', .08))
    # the U hooks and the saltires hang across their openings; the hooks' arms run into the straps
    left = [(-2.05, .55), (-3.45, .05), (-4.6, -.7), (-5.15, -1.55), (-4.75, -2.15), (-3.7, -2.1), (-2.1, -1.5)]
    right = [(1.75, 1.05), (3.05, .65), (4.05, -.05), (4.4, -.9), (3.95, -1.55), (2.95, -1.45), (1.4, -.7)]
    for path in (left, right):
        px = [(785 + 90 * x, 840 - 90 * y) for x, y in path]
        out.append(ribbon(px, .4, 12.2, .55, 2.3))
    for y_top, y_low in ((305, 525), (1045, 1220)):
        for u0, u1, lift in ((685, 865, .12), (865, 685, -.12)):
            out.append(ribbon([(u0, y_top), (775, (y_top + y_low) / 2), (u1, y_low)], .27,
                              [11.85, 12.05 + lift, 11.85], .42, 2.6))
    return out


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
LEAF_HALF = .44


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
    room = Polygon([(x * .855, y * .855) for x, y in HEX]).difference(frame_line)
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
                    out.append(Stroke(line(pts, (.45, .17), z1 + .1), 'cut', .02))
            for p, w in cores:
                pts = [tuple(at) for at in p[::3]]
                if len(pts) > 3:
                    out.append(Stroke(line(pts, (.32, .12), z1 + .08), 'cut', .02))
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
    for scale in (.868, .925):
        ring = [(x * scale, y * scale) for x, y in HEX]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            out.append(Stroke(line([a, b], (.35, .12), z1 + .1), 'cut', .02))
    ring = np.array([(x * .897, y * .897) for x, y in HEX] + [(HEX[0][0] * .897, HEX[0][1] * .897)])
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
    c = np.array([x, y, 0.0]) + (0.1 if y == 0 else -.1) * d

    def at(out_, side, z):
        return tuple(c + out_ * d + side * t + (0, 0, z))

    axes = (tuple(d), tuple(t), (0, 0, 1))
    out = [Stroke(Ball(at(.15, 0, z1 - .2), (1.7, 1.38, .92), axes, 2.4), blend=.1),
           Stroke(rod([at(.1, 0, z0 + .7), at(0, 0, z1 - .2)], [1.12, 1.3]), blend=.25)]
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
LINER_DEG = (47, 70)                  # from the top of the ring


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
HEAD_HALF = np.array([2.15, 3.55, 3.95])
FACE = (1.18, 1.1)                   # the features spread with the head: along the finger, up and down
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


def serpent(sx, sy):
    """A shoulder beast: one solid S-curved serpent chased with chevrons, its blunt curled head pressed up under the
    table's edge, its tail running down to a point on the band."""
    body = [(11.45, 5.65, 11.1), (12.25, 6.55, 10.2), (12.75, 7.55, 8.8), (12.7, 7.95, 6.9), (12.45, 7.55, 5.0),
            (13.05, 7.1, 3.0), (13.3, 6.1, 1.0), (13.3, 4.9, -.6)]
    half = [.95, .9, 1.02, 1.12, 1.05, .8, .5, .2]
    pts = [(sx * (x - .35), sy * y, z) for x, y, z in body]

    def at(x, y, z):
        return (sx * x, sy * y, z)

    out = [
        Stroke(rod(pts, half), blend=.15),
        Stroke(Ball(at(10.85, 5.75, 11.3), (1.5, 1.3, 1.25), power=2.4), blend=.25),                        # the head
        Stroke(rod([at(10.6, 5.6, 11.55), at(9.5, 5.1, 11.75)], [.95, .7]), blend=.2),                      # to the plate
        # the blunt muzzle, turned down on itself in a curl
        Stroke(rod([at(11.15, 5.5, 11.55), at(11.55, 4.7, 11.55), at(11.55, 4.3, 11.0), at(11.35, 4.55, 10.55)],
                   [1.0, .82, .66, .48]), blend=.2),
        Stroke(rod([at(12.25, 5.0, 11.75), at(12.45, 4.45, 11.35), at(12.3, 4.45, 10.9), at(12.15, 4.9, 10.85)], .13),
               'cut', .03),                                                                                 # its curl
        Stroke(Ball(at(12.3, 5.9, 11.75), (.34, .34, .3)), blend=.05),                                      # the eye
        Stroke(rod([at(12.4, 6.35, 11.75), at(12.62, 5.9, 12.15), at(12.55, 5.45, 11.8)], .11), 'cut', .03),
        Stroke(Ball(at(12.68, 5.9, 11.75), (.14, .14, .14)), 'cut', .02),
        Stroke(rod([at(12.0, 4.4, 10.85), at(12.45, 5.25, 10.85), at(12.3, 6.2, 10.7), at(11.9, 6.75, 10.9)],
                   [.14, .2, .2, .13]), 'cut', .04),                                                        # the mouth
    ]
    line_ = rod(pts, half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
    for run in np.arange(1.7, length[-1] - 1.4, .95):            # chevrons, each two graver strokes meeting on the back
        i = min(int(np.searchsorted(length, run)), len(line_) - 4)
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = np.array([sx, 0.0, 0.0]) - d * d[0] * sx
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
