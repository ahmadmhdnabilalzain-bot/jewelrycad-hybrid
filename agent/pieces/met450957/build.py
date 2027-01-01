"""met450957: a 12th-13th century gold ring, cast and chased (The Metropolitan Museum of Art, 48.154.10, object
450957, Open Access). Gift of Alastair Bradley Martin, 1948.

A hexagonal table with scroll fields round a pierced quatrefoil of two interlaced dragons, a smooth dome on each
corner, carried over each shoulder by a human-headed winged figure between two beasts, on a band with chased shoulder
shields.

Sizes: the four museum views were solved together with bench.views, each camera then refitted on the build's outline
(bench.camera.refine, which also finds the lens distance); the table's layout is read on the top view flattened to the
table (`bench.trace.unwrap`, 45 px/mm), its artwork traced there line by line (plate_lines.json) and cut as one relief
(relief.py); the beasts' landmarks are measured with bench.face on sf48-154-10a.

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
from scipy.interpolate import PchipInterpolator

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
import relief  # noqa: E402
from cut_photo import cut  # noqa: E402

BORE_MM = 21.6                       # US 12 1/4: the largest round finger that passes, from the band's foot to the table's underside
TABLE_Z = (10.8, 12.65)              # under and top face of the table
STEP_MM = 0.045
ALONG_FINGER = .955                    # the whole ring drawn in along the finger to the catalogue's depth; the hole stays round
SIMPLIFY_MM = .0012                    # the facets may leave the field by this; the file stays under DELIVER_FACES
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

def line(points, half, z, power=2.0, side=(0, 0, 1)):
    """A stroke's form through (x, y) points at height z (one, or one per point)."""
    z = np.broadcast_to(np.asarray(z, float), (len(points),))
    if isinstance(half, tuple):                   # one section (up and down, across) for the whole line
        half = np.tile(half, (len(points), 1))
    return Limb([(x, y, h) for (x, y), h in zip(points, z)], half, side, power)


def table():
    """The plate, solid: relief.py cuts the whole drawing into it when it is a mesh, finer than this grid."""
    return [Stroke(Prism(relief.SLAB, *TABLE_Z, round=.22))]


def table_edges():
    """The six side faces: two chased lines with slanting leaf strokes between, a flat mount in the middle of the far
    and of the near side, and the six corner domes."""
    z0, z1 = TABLE_Z
    slab = np.array(relief.SLAB[::-1] if relief.SLAB[0][0] < 0 else relief.SLAB, float)
    out = []
    for a, b in zip(slab, np.roll(slab, -1, 0)):
        d = (b - a) / np.linalg.norm(b - a)
        length = np.linalg.norm(b - a)
        m0, m1 = (7.0 if abs(q[1]) < 1 else 1.7 for q in (a, b))              # smooth where head and hand grow out of it
        for z in (z0 + .4, z1 - .4):
            out.append(Stroke(line([tuple(a + d * (m0 - .6)), tuple(b - d * (m1 - .6))], .13, z), 'cut', .06))
        for at in np.arange(m0, length - m1 + .1, .85):
            lean = .45 if at < length / 2 else -.45
            out.append(Stroke(line([tuple(a + d * at), tuple(a + d * (at + lean))], .12, [z0 + .55, z1 - .55]), 'cut', .03))
    for sy in (1, -1):                        # a flat trapezoid, wider below, within the plate's thickness
        y = 10.99 if sy > 0 else -10.64
        out.append(Stroke(Limb([(0, y, z0 + .45), (0, y, z1 - .45)], [(2.15, .42), (1.4, .42)], (1, 0, 0), 5.0),
                          blend=.04))
        out.append(Stroke(Limb([(0, y + sy * .2, z1 - .5), (0, y + sy * .12, z1 - .02), (0, y - sy * .8, z1 + .02)],
                               [(.62, .34), (.56, .24), (.5, .12)], (1, 0, 0), 4.0), blend=.08))         # its claw, folded over the edge
        for sx in (1, -1):                                                                           # a cusp each side of it
            out.append(Stroke(rod([(sx * .98, y + sy * .5, z1 - .05), (sx * .98, y - sy * .1, z1 + .1)], .3), 'cut', .06))
        face = y + sy * .42
        for sx in (1, -1):
            curl = [(sx * .2, z0 + .5), (sx * .8, z0 + .65), (sx * 1.05, z0 + 1.15), (sx * .65, z0 + 1.3)]
            out.append(Stroke(rod([(u, face, z) for u, z in curl], .12), 'cut', .03))
            out.append(Stroke(rod([(sx * 1.75, face, z0 + .25), (sx * 1.15, face, z1 - .25)], .12), 'cut', .03))
    for x, y in HEX:
        out += dome(x, y)
    return out


def dome(x, y):
    """A corner's smooth knob: a round ball, a little pear-shaped, on its post.
    The two side-corner knobs are also the knobs of the capped heads below them."""
    z0, z1 = TABLE_Z
    if abs(y) < 1:                                                        # a plump knob standing on the cap, its foot in the plate
        s = np.sign(x)
        x = 12.0 if s > 0 else 11.65                                   # the plate's right half is the wider one
        return [Stroke(Ball((s * x, -.1, 12.95), (1.3, 1.3, 1.12)), blend=.08),
                Stroke(rod([(s * (x - .8), -.1, z1 - .7), (s * x, -.1, z1 - .1)], [.9, 1.1]), blend=.2)]
    d = np.array([x, y, 0.0]) / np.hypot(x, y)
    c = np.array([x, y, 0.0]) - .55 * d            # seated on the plate's corner

    def at(out_, z):
        return tuple(c + out_ * d + (0, 0, z))

    def post(p):                                                       # round, as high as the plate, over its whole corner
        q = p - c - .2 * d
        out_ = np.c_[np.hypot(q[:, 0], q[:, 1]) - 1.14, np.maximum(p[:, 2] - z1, z0 + .04 - p[:, 2])] + .3
        return np.hypot(*np.maximum(out_, 0).T) + np.minimum(out_.max(1), 0) - .3

    reach = np.array([1.7, 1.7])
    nick = lambda side, z: tuple(c + 1.34 * d + side * np.array([-d[1], d[0], 0]) + (0, 0, z))
    return [Stroke(Shape(post, np.array([[*(c[:2] - reach), z0], [*(c[:2] + reach), z1 + .1]])), blend=.06),
            Stroke(rod([at(-.5, z1 + .02), at(.02, z1 - .02), at(.28, z1 - .1)], [.84, 1.1, 1.22]), blend=.12),       # the ball, its heavy end outside
            Stroke(rod([nick(-.4, z0 + 1.0), nick(0, z0 + .66), nick(.4, z0 + .4)], [.07, .15, .07]), 'cut', .04)]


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
# a low D: the round finger of the size still touches its bottom and the plate, and the sides stand off it, as sf48-154-10c shows
R_IN = [10.8, 10.8, 10.95, 11.3, 11.55, 11.8, 11.9, 11.95, 12.4]       # the collar's tip draws back from the finger
R_OUT = [13.3, 13.25, 13.05, 13.1, 13.25, 13.5, 13.65, 13.7, 13.5]      # on its middle line
CROWN = .85                                           # the edges lie this much lower: sf48-154-10c shows them thin
HALF_WIDTH = [2.65, 2.8, 3.3, 3.8, 4.2, 5.0, 6.7, 7.9, 7.9]
TOP_Y = [0, 2.0, 3.3, 5.0, 7.6, 9.0]                  # the shield's upper edge: its height over |y|
TOP_Z = [6.7, 5.9, 4.7, 4.55, 5.15, 4.9]                # the outer corners rounded down: no point towards the finger


def along(table, phi):
    """A measure of the band at `phi` degrees from the bottom: a flowing curve through its table, no corner at any entry."""
    return PchipInterpolator(PHI, table)(np.clip(phi, PHI[0], PHI[-1]))


def band_distance(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.hypot(x, z)
    phi = np.degrees(np.arctan2(np.abs(x), -z))
    r_in, r_out, hw = (along(t, phi) for t in (R_IN, R_OUT, HALF_WIDTH))
    r_out = r_out - CROWN * np.minimum(np.abs(y) / hw, 1) ** 2
    top = z - PchipInterpolator(TOP_Y, TOP_Z)(np.minimum(np.abs(y), TOP_Y[-1]))        # one flowing edge, no corners
    near = np.maximum(np.clip(1 + top / 2.6, 0, 1), np.clip((np.abs(y) - hw + 1.6) / 1.6, 0, 1) * np.clip((phi - 78) / 14, 0, 1))
    r_in = np.minimum(r_in + .75 * near ** 2, np.maximum(r_out - .6, r_in))         # the edge rolls back from the finger, .6 of it left
    r_out = np.maximum(r_out, r_in + .25)
    half = (r_out - r_in) / 2
    u, w = np.abs(r - (r_out + r_in) / 2) / half, np.abs(y) / hw
    n = np.where(r < (r_out + r_in) / 2, 7.0, 3.2)                       # flat inside, as the photo's, with softened edges
    d = ((u ** n + w ** n) ** (1 / n) - 1) * np.minimum(half, hw)
    k = .7 + .5 * np.clip((np.abs(y) - 5) / 2.5, 0, 1)                        # the outer corners in a wider round; the elbows rest on them
    return np.maximum(d, top) + np.maximum(k - np.abs(d - top), 0) ** 2 / (4 * k)


def on_band(sx, y, z, lift=0.0):
    """The place on the outer face of the band's side `sx` at (y along the finger, z up), `lift` mm proud of it."""
    x = 13.0
    for _ in range(4):
        phi = np.degrees(np.arctan2(x, -z))
        r = along(R_OUT, phi)
        hw = along(HALF_WIDTH, phi)
        r = r - CROWN * min(abs(y) / hw, 1) ** 2
        half = (r - along(R_IN, phi)) / 2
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
            wide = within * along(HALF_WIDTH, np.degrees(np.arctan2(x, -z)))
            y = float(np.clip(y, -wide, wide))
            x += .6 * (abs(on_band(1, y, z)[0]) - x)
        out.append(on_band(sx, y, z, lift))
    return out


def chased(sx, pixels, half, lift=0.0, op='cut', blend=.07, within=1.0):
    return Stroke(rod(on_shield(sx, pixels, lift, .84 if op == 'add' else within), half), op, blend)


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
        out.append(chased(sx, ridge, [.14, .27, .3, .27, .2], .0, 'add', .1))
        out.append(chased(sx, line_, .13, .02))
        out.append(chased(sx, [(u, v + 14) for u, v in ridge], .2, .0))
    # the tongue between the panels, solid down to the band: its hollow side closed over a bubble
    out.append(chased(sx, [(424, 868), (428, 892), (432, 918), (434, 934)], .75, -.5, 'add', .05))
    line_ = [((424, 868), -.16), ((428, 892), -.08), ((432, 918), -.14), ((434, 934), -.26)]                     # no end of it stands out of the outline
    out.append(Stroke(rod([on_shield(sx, [q], h)[0] for q, h in line_], [.62, .58, .55, .55]), blend=.1))
    for u in (-7, 8):
        out.append(chased(sx, [(424 + u, 878), (428 + u, 897), (432 + u, 915)], .11, .45, 'cut', .03))
    for side in (((397, 874), (400, 897), (404, 916)), ((454, 868), (460, 893), (464, 916))):
        out.append(chased(sx, side, .18))
    # the panels: a scroll in each, feather lines round it
    out.append(chased(sx, turned(520, 885, 27, 5, 2.0, 3.4), .15))
    out.append(chased(sx, [(484, 862), (478, 885), (488, 908), (520, 915), (548, 905)], [.1, .16, .17, .16, .1]))
    out.append(chased(sx, [(500, 853), (530, 846), (556, 832)], .14))
    out.append(chased(sx, turned(360, 878, 20, 4, 1.8, .2), .14))
    out.append(chased(sx, [(312, 838), (338, 846), (372, 858), (388, 872)], [.1, .15, .16, .1]))
    out.append(chased(sx, [(336, 894), (360, 906), (390, 910)], [.1, .16, .1]))
    # the ledge under them, and under it one swollen, worn mask: the tongue runs out on it as its nose, two soft round eyes, a broad mouth
    out.append(chased(sx, [(352, 926), (400, 928), (450, 929), (505, 928), (562, 925)], .26, .0, 'cut', .2))
    mid = on_shield(sx, [(434, 926)])[0][1]                        # the tongue's foot: the mask hangs from it
    at = lambda deg, y, lift: hoop_point(sx * deg, y + mid * np.clip((deg - 40) / 24, 0, 1), lift)
    for deg, wide in ((59, 2.0), (53, 2.2), (47, 2.0)):
        out.append(Stroke(rod([at(deg, y * wide, -.78) for y in (-1, -.6, 0, .6, 1)], [.75, 1.0, 1.1, 1.0, .75]), blend=.5))
    out.append(Stroke(rod([at(64, 0, -.2), at(59, 0, .0), at(54, 0, .0), at(50, 0, -.15)], [.5, .42, .46, .5]), blend=.25))
    for side in (1, -1):
        out.append(Stroke(Ball(at(54.5, side * 1.4, .42), (.6, .78, .6)), 'cut', .3))
        out.append(Stroke(rod([at(60, side * .7, .02), at(60.5, side * 1.4, .0), at(58.5, side * 2.1, -.14)], [.24, .32, .24]), blend=.3))
    out.append(Stroke(rod([at(48.2, -1.3, .22), at(47, -.5, .32), at(47, .5, .32), at(48.2, 1.3, .22)], [.2, .25, .25, .2]), 'cut', .12))
    return out


def hoop_point(deg, y, lift=0.0):
    a = np.radians(deg)
    r = along(R_OUT, abs(deg)) + lift - CROWN * min(abs(y) / along(HALF_WIDTH, abs(deg)), 1) ** 2
    return (r * np.sin(a), y, -r * np.cos(a))


def hoop():
    """The lower hoop's chasing: a border line each edge and a running vine, a curl and two leaves to each turn."""
    out = []
    width = lambda deg: along(HALF_WIDTH, abs(deg))
    for sy in (1, -1):                                            # a notched border, no line along the edge
        for d in np.arange(-36, 37, 6.0):
            out.append(Stroke(rod([hoop_point(d - 1.2, sy * (width(d) - .95)), hoop_point(d + 1.2, sy * (width(d) - .3))],
                                  [.17, .24]), 'cut', .03))
    vine = np.linspace(-38, 38, 64)
    out.append(Stroke(rod([hoop_point(d, .75 * np.sin(np.radians(d) * np.pi / np.radians(16))) for d in vine], .23),
                      'cut', .04))
    for k, deg in enumerate(np.arange(-32, 33, 16)):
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
    return [Stroke(Shape(band_distance, box), blend=.15)] + shield(1) + shield(-1) + hoop()


# ---------------------------------------------------------------- the figures on the shoulders

HEAD = np.array([11.6, -.15, 9.75])
HEAD_HALF = np.array([2.1, 3.8, 4.8])
CROWN_HALF = 3.15                     # the egg's half height above its middle, all of it under the cap
TILT = 0.44                           # the face looks a little upwards: the chin stands out, the brow draws back
HEAD_BACK = 10.1                      # mm from the finger's axis: the head's flat back
HEM = 10.3                            # the cap's lower edge: a third of the head is cap, as on sf48-154-10a
CAP_TOP, CAP_TILT = 13.3, .12        # mm: it rises to the plate's face beside the knob; it stands steeper than the face
CAP_HALF = np.array([2.35, 3.95])     # its half depth and half width at the hem: a little more than the face's


def jaw(z):
    """The share of the egg's width left at height z over its middle: it draws in from the cheeks to a round chin."""
    return 1 - .27 * np.clip(-np.asarray(z, float) / HEAD_HALF[2], 0, 1) ** 2


def lean(sx, x, y, z):
    """A place of a head on side sx: x out from the finger's axis before the tilt."""
    return (sx * (x + TILT * (HEAD[2] - z)), y, z)


def face_x(y, z, lift=0.0):
    """The front of the long tilted egg that is head and cap at (y, z), from the finger's axis; past its edge, the edge's
    own depth."""
    a, b, c = HEAD_HALF
    c = CROWN_HALF if z > HEAD[2] else c
    b = b * jaw(z - HEAD[2])
    left = max(1 - abs((y - HEAD[1]) / b) ** 2.3 - abs((z - HEAD[2]) / c) ** 2.6, 0)
    return HEAD[0] + TILT * (HEAD[2] - z) + a * left ** (1 / 2.3) + lift


def spot(sx, across, z, lift=0.0):
    """A place on the front of head or cap: `across` mm beside its middle line, at height z, `lift` mm proud."""
    y = HEAD[1] + across
    return (sx * face_x(y, z, lift), y, z)


def drawn(sx, points, half, lift=0.0, op='cut', blend=.04):
    """A stroke along (across, z) places on the front of the head."""
    return Stroke(rod([spot(sx, *q, lift) for q in points], half), op, blend)


def hem(y):
    return HEM + .08 * y                                          # a little higher on the right


def cap_x(y, z, lift=0.0):
    """The front of the cap at (y, z)."""
    u = np.clip((z - HEM) / (CAP_TOP - HEM), 0, 1)
    k = (1 - u ** 1.9) ** (1 / 2.3)
    left = max(k ** 2.3 - abs((y - HEAD[1]) / (CAP_HALF[1] * (1 - .12 * u))) ** 2.3, 0) ** (1 / 2.3)
    return HEAD[0] + TILT * (HEAD[2] - HEM) + CAP_TILT * (HEM - z) + CAP_HALF[0] * left + lift


def head_distance(p):
    """The egg of the face, and over it the cap: one closed, rounded body down to its hem."""
    a, b, c = HEAD_HALF
    x, y, z = np.abs(p[:, 0]), p[:, 1] - HEAD[1], p[:, 2] - HEAD[2]
    out = x - HEAD[0] + TILT * z
    c = np.where(z > 0, CROWN_HALF, c)
    b = b * jaw(z)
    face_ = ((np.abs(out / a) ** 2.3 + np.abs(y / b) ** 2.3 + np.abs(z / c) ** 2.6) ** (1 / 2.3) - 1) * a

    up = np.maximum(p[:, 2] - HEM, 0) / (CAP_TOP - HEM)
    over = x - HEAD[0] - TILT * (HEAD[2] - HEM) - CAP_TILT * (HEM - p[:, 2])
    cap_ = ((np.abs(over / CAP_HALF[0]) ** 2.3 + np.abs(y / (CAP_HALF[1] * (1 - .12 * np.minimum(up, 1)))) ** 2.3 + up ** 1.9) ** (1 / 2.3) - 1) * CAP_HALF[0]
    under, soft = hem(p[:, 1]) - p[:, 2], .25                       # its lower edge is round
    cap_ = np.maximum(cap_, under) + np.maximum(soft - np.abs(cap_ - under), 0) ** 2 / (4 * soft)
    d = np.minimum(face_, cap_)
    inside = .9 * (12.45 - np.abs(p[:, 0]) - .49 * np.abs(p[:, 1] + .08))                            # the plate's own corner stays bare
    d = np.maximum(d, np.minimum(inside, p[:, 2] - TABLE_Z[1] + .12))
    k, back = .3, HEAD_BACK - np.abs(p[:, 0])                     # flat towards the finger
    return np.maximum(d, back) + np.maximum(k - np.abs(d - back), 0) ** 2 / (4 * k)


def low(z):
    """The face's marks, first drawn for a face up to 11 mm, brought under the hem."""
    return 5.0 + (z - 5.0) * .86


EYE_UP = .24


def face(sx):
    """A broad, calm face, as sf48-154-10a and 48.154.10 show it: round cheeks and chin, a low heavy brow right under the cap, full
    lids over the eyes, a drilled pupil, a short straight nose, the mouth one short cut. It runs round into the sides of the head, no rim."""
    out = []
    for side in (1, -1):                                                       # the eye lies a little back, the cheek swells under it
        out.append(Stroke(Ball(spot(sx, side * 1.3, EYE_UP + low(9.2), .2), (.34, .92, .55)), 'cut', .3))
        out.append(Stroke(Ball(spot(sx, side * 1.45, low(7.75), -.72), (.95, 1.1, .95)), blend=.5))
    out.append(Stroke(Ball(spot(sx, 0, low(6.25), -.6), (.8, 1.1, .75)), blend=.5))                              # the chin, round and broad
    out.append(drawn(sx, [(0, low(z)) for z in (9.9, 9.2, 8.6, 8.05)], [(.2, .3), (.24, .26), (.34, .32), (.46, .36)], -.14, 'add', .3))
    for side in (1, -1):
        def at(*q, k=side):
            return [(k * a * 1.02, EYE_UP + low(z)) for a, z in q]
        out.append(drawn(sx, at((.3, 9.95), (.95, 10.12), (1.7, 10.1), (2.4, 9.8)), [.2, .27, .27, .18], -.06, 'add', .2))        # the brow
        out.append(Stroke(Ball(spot(sx, side * 1.3, EYE_UP + low(9.12), -.34), (.42, .88, .46)), blend=.05))                # the eye
        out.append(drawn(sx, at((.56, 9.14), (.9, 9.42), (1.4, 9.5), (1.85, 9.38), (2.2, 9.1)), [.1, .15, .17, .15, .1], -.06, 'add', .06))     # its lid
        out.append(drawn(sx, at((.66, 8.72), (1.1, 8.55), (1.6, 8.55), (2.1, 8.74)), [.07, .12, .12, .07], -.08, blend=.06))
        out.append(Stroke(Ball(spot(sx, side * 1.3, EYE_UP + low(9.06), .08), (.2, .22, .17)), 'cut', .04))                # the pupil
    out.append(drawn(sx, [(-.62, low(7.08)), (0, low(7.08)), (.62, low(7.08))], [.11, .15, .11], .05, blend=.04))
    out += [drawn(sx, [(a, low(7.3)), (a, low(6.86))], .12, .06, blend=.04) for a in (-.72, .72)]                    # a nick at each end
    return out


def on_cap(sx, points, half, lift=0.0, op='cut', blend=.05):
    return Stroke(rod([(sx * cap_x(HEAD[1] + a, z, lift), HEAD[1] + a, z) for a, z in points], half), op, blend)


def cap(sx):
    """The cap's front: the knob runs down into it as a soft drop, on one side its end lies turned over with a curved line
    under it, on the other a leaf's mark; along the hem one line."""
    return [on_cap(sx, [(.05, 12.9), (0, 12.4), (-.1, 11.9), (-.2, 11.4), (-.25, 11.0)], [.75, .62, .48, .34, .2], -.18, 'add', .35),
            on_cap(sx, [(.6, 12.35), (1.2, 12.2), (1.9, 11.9), (2.5, 11.5)], [.3, .38, .36, .2], -.14, 'add', .3),
            on_cap(sx, [(.6, 12.0), (.85, 11.65), (1.4, 11.55), (2.0, 11.4), (2.6, 11.0)], [.1, .2, .21, .19, .1], .03),
            on_cap(sx, [(-2.2, 11.6), (-1.7, 11.85), (-1.2, 11.75)], [.1, .21, .1], .03),
            on_cap(sx, [(a, hem(a) + .42) for a in np.linspace(-3.1, 3.1, 11)], [.08, *[.13] * 9, .08], .05)]


JOINT_R, JOINT_HALF = 13.1, 1.6            # mm: its hollow face from the finger's axis; half its width along the finger


def joint(sx):
    """The rounded inner corner behind each head, from its back up into the plate's underside: what carries the plate."""
    def distance(p):
        x, y, z = np.abs(p[:, 0]), np.abs(p[:, 1] - HEAD[1]), p[:, 2]
        sides = np.stack([JOINT_R - np.hypot(x, z), x - 11.2, z - TABLE_Z[0] - .5, 7.0 - x, 8.0 - z], 1).max(1)
        k, w = 1.2, y - JOINT_HALF
        return np.maximum(sides, w) + np.maximum(k - np.abs(sides - w), 0) ** 2 / (4 * k)
    lo, hi = sorted((sx * 6.8, sx * 11.6))
    return Stroke(Shape(distance, np.array([[lo, -2.6, 7.8], [hi, 2.4, 11.7]])), blend=.7)


def figure(sx):
    """One shoulder: a capped head with its face, an arm each side of it in a grooved sleeve, bent up at the elbow, its hand
    closed under the plate's edge. Head and hands carry the plate."""
    egg = np.array([[-15.2, -4.2, 4.6], [15.2, 4.2, 14.7]])
    egg[1 if sx < 0 else 0, 0] = -9.2 if sx < 0 else 9.2
    out = [
        Stroke(Shape(head_distance, egg), blend=.2),
        Stroke(rod([(sx * 12.1, -.1, 7.2), (sx * 12.8, 0, 4.7)], [1.5, .85]), blend=.5),            # neck, into the band
        # the collar's point under the chin
        Stroke(Limb([(sx * 12.75, -.1, 5.9), (sx * 13.1, 0, 4.9), (sx * 13.45, 0, 3.7)], [(2.6, .9), (1.6, .75), (.3, .4)],
                    (0, 1, 0), 2.4), blend=.2)]
    out += [joint(sx)] + face(sx) + cap(sx)
    for sy in (1, -1):
        out += wing(sx, sy) + serpent(sx, sy)
    return out


# (pixel of sf48-154-10a, distance from the axis); sy 1 is the photo's right
WING = {1: [((500, 556), 12.0), ((540, 592), 12.75), ((585, 632), 13.1), ((628, 668), 13.15), ((662, 692), 12.85)],
        -1: [((290, 534), 12.0), ((250, 553), 12.55), ((212, 575), 12.9), ((178, 600), 12.85), ((158, 622), 12.6)]}
WING_HALF = {1: [1.2, 1.24, 1.2, 1.0, .5], -1: [1.42, 1.32, 1.22, 1.0, .5]}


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
    out = [Stroke(Limb([tuple(q) for q in p], [(h, .62) for h in half], [tuple(a) for a in across], 4.0), blend=.3),
           Stroke(Ball(tuple(p[-1] - normal[-1] * .12), (.86, .86, .86)), blend=.25)]                          # the elbow, round

    def at(t, w, lift):
        """t along the strap 0..1, w across it -1..1, on its outer face."""
        k = np.linspace(0, 1, len(p))
        f = [np.array([np.interp(t, k, m[:, j]) for j in range(3)]) for m in (p, across, normal)]
        return tuple(f[0] + f[1] * w * np.interp(t, k, half) + f[2] * (.62 * max(1 - abs(w) ** 4, 0) ** .25 + lift))

    skin = out[0].form
    for w, t0, t1 in ((-.6, .1, .82), (-.14, .08, .9), (.32, .06, .92)):                      # the sleeve's folds
        run_ = np.array([at(t, w * (1 - .2 * t), 0) for t in np.linspace(t0, t1, 14)])
        out.append(Stroke(rod([tuple(q) for q in to_skin(run_, skin, .03)], [.08, *[.15] * 12, .08]), 'cut', .08))
    for t in np.linspace(.12, .84, 9):                                                         # the hem's nicks
        nick = np.array([at(t + .05 * k, .6 + .16 * k, 0) for k in range(4)])
        out.append(Stroke(rod([tuple(q) for q in to_skin(nick, skin, .02)], .12), 'cut', .06))
    return out


# the serpent's middle line up from the wing's tip: (pixel, distance from the axis, half its width); its neck hooks over,
# outward, and closes on itself
SERPENT = {1: [((668, 676), 12.45, .75), ((668, 635), 12.5, 1.0), ((652, 585), 12.35, 1.24), ((636, 540), 12.0, 1.2),
               ((608, 498), 11.5, 1.15), ((574, 456), 10.95, 1.18), ((561, 426), 10.6, 1.04), ((569, 405), 10.55, .92),
               ((592, 399), 10.65, .88), ((613, 415), 10.85, .84), ((611, 439), 11.0, .7)],
           -1: [((160, 616), 12.35, .75), ((164, 595), 12.45, .95), ((170, 565), 12.35, 1.1), ((180, 530), 12.0, 1.14),
                ((190, 492), 11.3, 1.04), ((211, 452), 10.3, .92), ((226, 420), 9.5, .82), ((221, 395), 9.25, .78),
                ((198, 383), 9.3, .78), ((179, 397), 9.55, .76), ((180, 421), 9.8, .64)]}      # tucked under the edge: main view
SLOT_X = {1: 11.6, -1: 10.35}
SLOT = {1: [(581, 404), (583, 415), (585, 428), (588, 440)], -1: [(197, 385), (190, 396), (186, 408), (184, 422)]}


def serpent(sx, sy):
    """A forearm from the elbow up to the table's edge, its hand turned over under the edge, the thumb parted by one deep slit;
    the sleeve chased across with slanting cuts."""
    pts = np.array([place(*q, x) for q, x, _ in SERPENT[sy]]) * (sx, 1, 1)
    half = np.array([h for *_, h in SERPENT[sy]])
    out = [Stroke(rod([tuple(q) for q in pts], [(h, h * .92) for h in half]), blend=.25)]
    # the web under the table's edge: the curled head grows out of the table's side, no daylight between them
    y = pts[7][1]
    inner = (sx * (12.4 - .52 * abs(y) - .7), y, 11.45)
    out.append(Stroke(Limb([tuple(pts[7] - (0, 0, .35)), inner], [(.95, 1.0), (1.35, .72)], (0, 1, 0), 2.6), blend=.45))
    # gold fills the corner between hand, plate and cap, as sf48-154-10a shows it
    cheek = np.sign(y) * 2.3
    out.append(Stroke(Limb([tuple(pts[6] + (0, 0, .2)), (sx * (12.0 - .52 * abs(y + cheek) / 2), (y + cheek) / 2, 11.0), (sx * 11.3, cheek, 10.9)],
                           [(.75, .75), (.75, .55), (.9, .8)], (1, 0, 0), 2.4), blend=.6))
    if (sx, sy) == (-1, -1):                       # main view: on this side the beast's neck closes up to the head, a pinhole left
        out.append(Stroke(Limb([tuple(pts[6]), (-10.25, -5.3, 10.6), (-10.95, -4.3, 10.6)], [(.8, .8), (.75, .8), (.6, .7)],
                               (0, 0, 1), 2.4), blend=.3))
    face = np.array([.88 * sx, 0, .47])
    # the hand lies closed on the wrist, no slit a caster would fill, and one leaf-shaped cut parts its thumb
    out.append(Stroke(rod([tuple(pts[-1]), tuple((pts[-1] + pts[6]) / 2), tuple(pts[6])], [half[-1], .62, .62]), blend=.3))
    skin = out[0].form
    slot = np.array([place(u, v, SLOT_X[sy]) for u, v in SLOT[sy]]) * (sx, 1, 1)
    out.append(Stroke(rod([tuple(q) for q in to_skin(slot, skin, .0)], [.1, .24, .26, .1]), 'cut', .06))
    line_ = rod([tuple(q) for q in pts], half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line_, axis=0), axis=1))]
    end = length[np.linalg.norm(line_ - pts[6], axis=1).argmin()]
    before = None
    for run in np.arange(2.0, end - .7, .8):                      # the cuts, all but on the hand
        i = min(int(np.searchsorted(length, run)), len(line_) - 4)
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = face - d * (d @ face)
        out_ /= np.linalg.norm(out_)
        across = np.cross(d, out_)
        r = radius[i] * .97
        slope = .55                                                              # all one way
        arc = [p + r * (np.cos(a) * out_ + np.sin(a) * across) + d * a * slope for a in np.linspace(-1.25, 1.25, 9)]
        arc = to_skin(np.array(arc), out[0].form, .02)
        wide = beside(arc, np.array([.07, .15, .16, .16, .16, .16, .16, .15, .07]), before)
        before = arc, wide
        out.append(Stroke(rod([tuple(q) for q in arc], [*wide]), 'cut', .07))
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


def to_skin(q, body, lift=0.0):
    """The points brought on to the body's skin, or `lift` mm over it: a cut laid through them is equally deep all along."""
    step = 1e-3 * np.eye(3)
    for _ in range(6):
        d = body.distance(q)
        up = np.stack([body.distance(q + e) - body.distance(q - e) for e in step], 1)
        up /= np.maximum(np.linalg.norm(up, axis=1), 1e-9)[:, None]
        q = q + up * (lift - d)[:, None]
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


def polished(metal: trimesh.Trimesh, rounds: int = 12) -> trimesh.Trimesh:
    """The saw teeth that a grid leaves along a slanting groove, taken off: waves shorter than about three facets go, forms stay and
    do not shrink (Taubin's two steps, one in and one out)."""
    from scipy.sparse import coo_matrix, diags

    e = metal.edges_unique
    n = len(metal.vertices)
    near = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
    near = diags(1 / np.maximum(np.asarray(near.sum(1)).ravel(), 1)) @ near
    v = np.array(metal.vertices)
    for _ in range(rounds):
        for k in (.5, -.52):
            v += k * (near @ v - v)
    return trimesh.Trimesh(v, metal.faces, process=False)


@lru_cache(maxsize=2)
def cast_solid(step: float) -> trimesh.Trimesh:
    import manifold3d as m3

    strokes, man = work(), m3.Manifold()
    (x0, *lo), (x1, *hi) = forms.bounds(strokes)
    # the grid has a size limit: boxes side by side on one common grid, each cut back to its own part, so that no seam shows
    cuts = [x0 - .5, *(k * step for k in (round(x / step) for x in (-8, -3, 3, 8))), x1 + .5]
    for a, b in zip(cuts, cuts[1:]):
        box = [[round((a - .4) / step) * step, *lo], [b + .4, *hi]]
        part = repair.to_manifold(polished(forms.mesh(strokes, step, box)))
        man += part.trim_by_plane((1, 0, 0), a).trim_by_plane((-1, 0, 0), -b - .002)
    stands = man.slice(TABLE_Z[1] + .04).offset(.1, m3.JoinType.Round)                 # knobs and caps on the plate: left whole
    spared = np.zeros(relief.X.shape, bool)
    for ring in stands.to_polygons():
        spared ^= relief.mask(ring)
    man = (man - relief.above(TABLE_Z[1], TABLE_Z[0], spared)).scale((1, ALONG_FINGER, 1)) - finger_hole(BORE_MM)
    casting = solids.only_body(man, 'met450957')
    return one_body(repair.from_manifold(casting.simplify(SIMPLIFY_MM)))


# the light version: gold taken out where only the finger is, a shallow bed inside each side of the hoop and four
# pockets under the plate; the heads stay solid, they carry it. The very bottom of the hoop stays whole: the main view sees it
# through the lace. decided
BED_DEG = 24, 79                       # from the bottom of the ring: it ends under the shoulder's sunk loop
BED_LEFT = 1.15                        # mm of the hoop that stay over it, before the chasing on the outside
BED_DEEP = .95                         # mm, at most
BED_RIM = 1.15                         # mm of whole edge beside it


def bed_distance(sx):
    def distance(p):
        r = np.hypot(p[:, 0], p[:, 2])
        phi = np.degrees(np.arctan2(sx * p[:, 0], -p[:, 2]))
        inner, outer, wide = (along(t, phi) for t in (R_IN, R_OUT, HALF_WIDTH))
        far = np.minimum(phi - BED_DEG[0], BED_DEG[1] - phi) * np.radians(12)
        room = np.minimum(np.minimum(wide, 6.2) - BED_RIM - np.abs(p[:, 1]), 9)
        hide = np.clip(np.minimum(phi - 44, 90 - phi) / 9, 0, 1)                    # the main view sees the far half here
        room = np.minimum(room, (1 - hide * hide * (3 - 2 * hide)) * 7 - .6 - p[:, 1])
        k = 1.6                                                                      # round corners
        edge = np.minimum(far, room) - np.maximum(k - np.abs(far - room), 0) ** 2 / (4 * k)
        t = np.clip(edge / 1.1 + .1, 0, 1)
        deep = np.minimum(outer - inner - BED_LEFT, BED_DEEP)
        return np.maximum((r - (inner - .2 + (deep + .2) * t * t * (3 - 2 * t))) * .85, -edge - .3)
    return distance


POCKET_TOP = 11.55                     # mm: .7 stays between the pockets under the plate and the sunk ground over them


def pockets():
    """Under the scroll fields, clear of the heads, the hands, the knobs, the quatrefoil and the plate's edge."""
    from shapely.geometry import Polygon, box

    room = Polygon(relief.SLAB).buffer(-1.5) - Polygon(relief.curve(relief.LINES['quatrefoil'], True)).buffer(relief.BORDER + .35)
    room = room.intersection(box(-8.0, -20, 8.0, 20)).buffer(-.6).buffer(.6)
    return [[tuple(q) for q in g.exterior.simplify(.02).coords[:-1]] for g in getattr(room, 'geoms', [room]) if g.area > 2]


def hollows():
    out = [Stroke(Prism(q, TABLE_Z[0] - .8, POCKET_TOP, round=.3), blend=.02) for q in pockets()]
    for sx in (1, -1):
        box = np.array([[3.5, -7.5, -11.8], [13.2, 7.5, 4.5]])
        box = box if sx > 0 else np.array([[-13.2, -7.5, -11.8], [-3.5, 7.5, 4.5]])

        def bed(p, f=bed_distance(sx)):
            return np.maximum(f(p), 9.6 - np.hypot(p[:, 0], p[:, 2]))             # closed towards the finger
        out.append(Stroke(Shape(bed, box), blend=.02))
    return out


def lightened(metal: trimesh.Trimesh) -> trimesh.Trimesh:
    """The light version. Every outer face, its chasing and every edge stay as they are."""
    away = repair.to_manifold(forms.mesh(hollows(), .08)).scale((1, ALONG_FINGER, 1))
    return one_body(repair.from_manifold(solids.only_body(repair.to_manifold(metal) - away, 'met450957 light')))


PATINA_UNDER = 0.05     # mm under the metal it is cut into: from here down the sunk ground keeps its old gold


@lru_cache(maxsize=1)
def patina() -> trimesh.Trimesh:
    """The deeper gold that stays in the table's sunk ground when its scrolls are rubbed bright: a closed mesh round it."""
    import manifold3d as m3

    man = m3.Manifold()
    for section, top in relief.dark(PATINA_UNDER):
        man += m3.CrossSection(section, m3.FillRule.EvenOdd).extrude(.62).translate((0, 0, TABLE_Z[1] + top - .62))
    return repair.from_manifold(man.scale((1, ALONG_FINGER, 1)).simplify(.0012))


SIZE_LINES = ("size: a round ring mandrel reads 21.6 mm, US 12.3; the band is a D, as the museum's: 77.0 mm round on the inside, 23.6 mm "
              'wide, so it has room at the sides and can turn on a round finger. Order by the mandrel',
              'width: the 30.1 mm across the two heads is read off the photographs, not given by the museum')


def order(light: bool = False) -> Order:
    return Order('ring', karat='18k', colour='yellow', inner_diameter_mm=BORE_MM, design='met450957', opened_back=light)


def build(photo: Path, light: bool = False) -> Piece:
    own_photo(photo, '1140x893:000000005b24da04dcc4d240f0b0e4b'
                   '0e250ea54e270fd5138c29d0c1b4800000000000024da249a233b0dbe054f1b4f14af15ab0c8e028c451c227124b20000')
    camera = Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])})
    metal = cast_solid(STEP_MM)
    return Piece(lightened(metal) if light else metal, [], order(light), camera, [], plated=(('old_gold', patina()),), remarks=SIZE_LINES)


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
