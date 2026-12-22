"""met450957: a 12th-13th century gold ring, cast and chased (The Metropolitan Museum of Art, 48.154.10, object
450957, Open Access). Gift of Alastair Bradley Martin, 1948.

A hexagonal pierced table with engraved scroll fields and six corner knobs, carried over each shoulder by a
human-headed winged figure between two serpents, on a band with chased shoulder shields.

Sizes: the four museum views were solved together with bench.views from the clicks in CLICKS (catalogue box 28 x 28 x
23 mm as priors); the table's layout is traced on the top view flattened to the table (`bench.trace.unwrap`, 45 px/mm).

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

# the photo's camera (sf48-154-10b.jpg), from bench.views
CAMERA = dict(rot=[[0.99797, 0.0375, 0.05155], [-0.017, 0.93594, -0.35176], [-0.06143, 0.35016, 0.93467]],
              dist=112.54, focal=3222.12, cx=529.65, cy=359.16, width=1140, height=893)


def mirrored(points):
    return [(-x, y) for x, y in points]


def rod(points, half):
    """A round stroke in any direction: its `side`, which a round section does not use, is kept off its own run."""
    p = np.asarray(points, float)
    side = np.cross(np.gradient(p, axis=0), (.53, .31, .79))
    return Limb(points, half, [tuple(v) for v in side])


# ---------------------------------------------------------------- the table

# the lobed opening, right half clockwise from the top, traced on the flattened top view
_RIGHT = [(0, 8.5), (1.5, 8.0), (2.7, 7.1), (3.5, 5.8), (3.9, 4.4), (5.6, 3.7), (7.0, 2.7), (7.7, 1.2), (7.8, -0.4),
          (7.3, -2.0), (6.2, -3.1), (4.4, -3.9), (4.0, -5.2), (3.0, -6.7), (1.6, -7.6), (0, -8.0)]
OPENING = _RIGHT + mirrored(_RIGHT[-2:0:-1])


def oval(x, y, a, b, n=40, point=2.0):
    """A ring of points round (x, y), half sizes a (x) and b (y); point < 2 draws the ends out to tips."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    return [(x + a * np.sign(u) * abs(u) ** (2 / point), y + b * v) for u, v in zip(c, s)]


def lace_holes():
    """The dark places of the lace: inside the two pointed ovals and the two loops, and the drilled eyes between."""
    holes = [oval(0, 4.3, 1.55, 2.15, point=1.6), oval(0, -3.55, 1.4, 2.0, point=1.6),
             oval(3.75, -1.15, 1.95, 1.8), oval(-3.75, -1.15, 1.95, 1.8)]
    for sx in (1, -1):
        holes += [oval(sx * 3.0, 5.6, .65, .85), oval(sx * 5.6, 2.35, .7, .6), oval(sx * 6.75, -1.0, .5, 1.05),
                  oval(sx * 2.6, -6.0, .6, .6), oval(sx * 2.7, 2.35, .45, .55)]
    holes.append(oval(0, 7.55, .85, .38))
    return holes


def line(points, half, z, power=2.0, side=(0, 0, 1)):
    """A stroke's form through (x, y) points at height z (one, or one per point)."""
    z = np.broadcast_to(np.asarray(z, float), (len(points),))
    if isinstance(half, tuple):                   # one section (across `side`, along the other way) for the whole line
        half = np.tile(half, (len(points), 1))
    return Limb([(x, y, h) for (x, y), h in zip(points, z)], half, side, power)


def spiral(x, y, r, turns, start, hand=1, n=28):
    t = np.linspace(0, 1, n)
    a = start + hand * turns * 2 * np.pi * t
    rad = r * (1 - 0.72 * t)
    return [(x + u * np.cos(w), y + u * np.sin(w)) for u, w in zip(rad, a)]


def lace():
    """The interlace, in real layers: a sheet, two crossing ribbons on it (one over the other), the pointed ovals, the
    crosses inside them and the two loops."""
    z0, z1 = TABLE_Z
    grown = [(x * 1.04, y * 1.04) for x, y in OPENING]
    out = [Stroke(Prism(grown, z0 + .25, z1 - .55, holes=tuple(lace_holes()), round=.18), blend=.1)]
    for sx, lift in ((1, .12), (-1, -.08)):        # the ribbon from the upper right runs over the other
        arm = [(sx * 5.3, 3.6), (sx * 3.0, 2.3), (sx * 1.2, .5), (0, -1.0), (-sx * 1.6, -2.4), (-sx * 3.4, -3.6),
               (-sx * 4.7, -4.3)]
        out.append(Stroke(line(arm, (.45, .8), [12.0, 12.05, 12.1 + lift, 12.1 + 2 * lift, 12.1 + lift, 12.05, 12.0],
                               power=3.0, side=(0, 0, 1)), blend=.08))
        for off in (-.33, .33):                    # its two chased lines
            d = np.gradient(np.array(arm), axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
            out.append(Stroke(line([tuple(p) for p in np.array(arm) + off * n], .14,
                                   [12.45, 12.52, 12.58 + lift, 12.56 + 2 * lift, 12.58 + lift, 12.52, 12.45]), 'cut', .05))
        q = np.array(arm)                          # and its feathering: slanting cuts both ways off the middle
        at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        for u in np.arange(.9, at[-1] - .7, .72):
            c = np.array([np.interp(u, at, q[:, k]) for k in (0, 1)])
            d = np.array([np.interp(u + .1, at, q[:, k]) - np.interp(u - .1, at, q[:, k]) for k in (0, 1)])
            d /= np.linalg.norm(d)
            if np.hypot(c[0], c[1] + 1.0) > 1.1:   # not across the crossing
                for k in (1, -1):
                    tip = c + .78 * k * np.array([-d[1], d[0]]) + .45 * d
                    out.append(Stroke(line([tuple(c + .2 * d), tuple(tip)], .12, 12.5), 'cut', .03))
    for y, a, b in ((4.3, 1.9, 2.65), (-3.55, 1.75, 2.45)):       # the pointed ovals round the crosses
        ring = oval(0, y, a, b, n=36, point=1.6)
        ring = ring[9:] + ring[:10]
        out.append(Stroke(line(ring, (.42, .42), 12.08, power=2.6), blend=.08))
        out.append(Stroke(line(ring, .11, 12.55), 'cut', .04))
    for y in (4.3, -3.55):                                        # the crosses: one bar over the other
        for sx, z in ((1, 11.95), (-1, 11.75)):
            out.append(Stroke(line([(-sx * 1.45, y + 1.35), (0, y), (sx * 1.45, y - 1.35)], .42,
                                   [11.65, z, 11.65], power=2.8), blend=.06))
    for sx in (1, -1):                                            # the two loops
        loop = [(sx * 2.0, -.45), (sx * 3.7, -.3), (sx * 4.8, -.6), (sx * 5.0, -1.2), (sx * 4.5, -1.8),
                (sx * 2.0, -1.95)]
        out.append(Stroke(line(loop, .46, [11.95, 12.1, 12.2, 12.2, 12.1, 11.95], power=2.6), blend=.04))
        head = spiral(sx * 1.15, -.15, .95, 1.6, np.pi / 2 if sx > 0 else np.pi / 2, hand=sx)
        out.append(Stroke(Ball((sx * 1.15, -.15, 12.0), (1.1, 1.1, .5)), blend=.1))
        out.append(Stroke(line(head, .17, 12.5), 'cut', .05))
        for leaf, wide in (([(4.3, 3.1), (5.75, 2.0), (6.55, .2), (6.3, -1.7), (5.0, -2.95)], (.4, .5, .58, .5, .35)),
                           ([(.35, -7.35), (1.55, -6.45), (2.45, -5.1), (2.9, -3.5)], (.28, .45, .5, .32))):
            pts = [(sx * x, y) for x, y in leaf]
            half = np.array([(w, .55) for w in wide])
            out.append(Stroke(line(pts, half, 11.85, power=2.4), blend=.08))
            q = line(pts, half, 12.4).middle
            for i in range(30, len(q) - 30, 34):
                d = q[i + 3] - q[i - 3]
                d /= np.linalg.norm(d)
                across = np.array([-d[1], d[0], 0])
                for k in (1, -1):
                    tip = q[i] + .5 * k * across + .42 * d
                    out.append(Stroke(line([tuple(q[i][:2]), tuple(tip[:2])], .11, 12.4), 'cut', .03))
    return out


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


def flat_px(p):
    return ((p[0] - 575) / 45, (557 - p[1]) / 45)


def table():
    z0, z1 = TABLE_Z
    plate = [(x * .975, y * .975) for x, y in HEX]
    out = [Stroke(Prism(plate, z0, z1, holes=(OPENING,), round=.22))]
    out += lace()
    # the notched rim round the opening and along the outer edge
    for ring, r, lift, pitch in (([(x * 1.06, y * 1.055) for x, y in OPENING], .34, .0, .8),
                                 ([(x * .915, y * .915) for x, y in HEX], .28, -.04, .95)):
        closed = ring + ring[:1]
        smooth = [tuple(p) for a, b in zip(closed, closed[1:])
                  for p in np.linspace(a, b, max(int(np.hypot(b[0] - a[0], b[1] - a[1]) / .5), 1), endpoint=False)]
        smooth += smooth[:1]
        out.append(Stroke(line(smooth, r, z1 + lift), blend=.05))
        p = np.array(smooth)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        for at in np.arange(.3, s[-1], pitch):
            c = np.array([np.interp(at, s, p[:, k]) for k in (0, 1)])
            d = np.array([np.interp(at + .2, s, p[:, k]) - np.interp(at - .2, s, p[:, k]) for k in (0, 1)])
            d /= np.linalg.norm(d)
            n = np.array([-d[1], d[0]])
            out.append(Stroke(line([tuple(c - (r + .1) * n - .12 * d), tuple(c + (r + .1) * n + .12 * d)], .12,
                                   z1 + lift + r - .06), 'cut', .03))
    for sx in (1, -1):
        for scroll in SCROLLS_PX:
            pts = [(sx * flat_px(p)[0], flat_px(p)[1]) for p in scroll]
            out.append(Stroke(line(pts, .27, z1 + .0), 'cut', .06))
            d = np.gradient(np.array(pts), axis=0)
            n = np.c_[-d[:, 1], d[:, 0]] / np.linalg.norm(d, axis=1)[:, None]
            tendril = [tuple(p) for p in np.array(pts) + sx * .55 * n]
            out.append(Stroke(line(tendril, .3, z1 - .11), blend=.05))     # the raised leaf beside each cut
            if len(tendril) > 3:
                out.append(Stroke(line(tendril[1:-1], .1, z1 + .19), 'cut', .03))  # and its vein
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
    for sy in (1, -1):
        y = sy * 10.55
        out.append(Stroke(Limb([(0, y, z0 + .2), (0, y, z1 - .1)], [(1.25, .55), (.45, .5)], (1, 0, 0), 2.6), blend=.1))
        out.append(Stroke(Ball((0, y - sy * .1, z1), (.95, .75, .5)), blend=.1))
        for sx in (1, -1):
            out.append(Stroke(rod([(sx * .1, y + sy * .55, z0 + .5), (sx * .65, y + sy * .55, z0 + 1.3)], .12), 'cut', .03))
    for x, y in HEX:
        d = np.array([x, y]) / np.hypot(x, y)
        t = np.array([-d[1], d[0]])
        at = np.array([x, y]) - .1 * d
        axes = ((*d, 0), (*t, 0), (0, 0, 1))
        out.append(Stroke(Limb([(*at, z0 + .35), (*(at + .15 * d), 11.8), (*at, 12.4)], [(1.05, 1.05), (1.25, 1.1), (1.2, 1.1)],
                               (*d, 0), 3.0), blend=.12))
        out.append(Stroke(Ball((*at, 12.45), (1.45, 1.18, .95), axes, 2.7), blend=.12))
        for s in (1, -1):                         # the bud's two parting cuts on its outer face
            out.append(Stroke(rod([(*(at + 1.28 * d), 11.25), (*(at + 1.15 * d + .75 * s * t), 12.2)], .13), 'cut', .04))
    return out


# ---------------------------------------------------------------- the band

PHI = [0, 30, 55, 72, 80, 90, 100, 112, 130]           # degrees from the bottom of the ring
R_IN = [10.8, 10.9, 11.1, 11.2, 11.25, 11.3, 11.4, 11.5, 11.5]
R_OUT = [13.55, 13.55, 13.5, 13.4, 13.35, 13.35, 13.45, 13.5, 13.5]
HALF_WIDTH = [2.65, 2.8, 3.1, 3.35, 3.8, 5.3, 6.9, 7.9, 7.9]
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
LINER_R, LINER_T, LINER_W = BORE_MM / 2, 1.35, 3.8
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


def band():
    box = np.array([[-15.0, -8.4, -13.3], [15.0, 8.4, 6.2]])
    out = [Stroke(Shape(band_distance, box), blend=.15), liner(1), liner(-1)]
    for sx in (1, -1):
        # the shield: a looped boss in the middle, a spiral each side, the beaded upper edge
        ring = [(1.35 * np.cos(a), 1.35 + 1.35 * np.sin(a)) for a in np.linspace(-1.1, 2 * np.pi - 1.6, 30)]
        out.append(chased(sx, ring, .5, .12, 'add', .12))
        out.append(chased(sx, [(u, v) for u, v in spiral(0, 1.25, .7, 1.1, 2.4)], .24, .05, 'add', .08))
        for sy in (1, -1):
            out.append(chased(sx, spiral(sy * 4.15, 2.15, 1.35, 1.7, np.pi / 2, hand=sy), .2, .02))
            out.append(chased(sx, spiral(sy * 2.45, .1, .75, 1.4, -np.pi / 2, hand=-sy), .18, .02))
            edge = [(sy * y, np.interp(y, TOP_Y, TOP_Z) - .75) for y in (.4, 2.0, 3.3, 5.0, 6.6)]
            out.append(chased(sx, edge, .26, .02, 'add', .05))
            for y in np.arange(.8, 6.4, .7):
                z = np.interp(y, TOP_Y, TOP_Z) - .75
                out.append(chased(sx, [(sy * y, z - .35), (sy * (y + .1), z + .4)], .11, .24, 'cut', .03))
            out.append(chased(sx, [(sy * 6.6, 3.2), (sy * 4.6, .7), (sy * 3.0, -1.2), (sy * 2.7, -3.2)], .17, .0))
            out.append(chased(sx, [(sy * .4, -.5), (sy * 2.3, -.9), (sy * 2.4, -3.3), (sy * .6, -3.6), (sy * .5, -.8)],
                              .15, .0))
            out.append(chased(sx, spiral(sy * 1.45, -2.2, .7, 1.4, 0, hand=sy), .15, .0))
        out.append(chased(sx, [(0, -.1), (0, -1.6), (0, -3.6), (0, -4.6)], .42, .02, 'add', .1))       # the middle rib
        out.append(chased(sx, [(-.9, -4.2), (0, -3.9), (.9, -4.2)], .35, .05, 'add', .1))             # its knot
    # the lower hoop: two rims, a chased running line between, cross ties
    for sy in (1, -1):
        rim = []
        for deg in np.linspace(-58, 58, 30):
            a = np.radians(deg)
            r = np.interp(abs(deg), PHI, R_OUT) - .22
            rim.append((r * np.sin(a), sy * (np.interp(abs(deg), PHI, HALF_WIDTH) - .5), -r * np.cos(a)))
        out.append(Stroke(rod(rim, .3), blend=.1))
    wave = []
    for k, deg in enumerate(np.linspace(-55, 55, 41)):
        a = np.radians(deg)
        r = np.interp(abs(deg), PHI, R_OUT) - .02
        wave.append((r * np.sin(a), .8 * (-1) ** (k // 2) * (k % 2), -r * np.cos(a)))
    out.append(Stroke(rod(wave, .17), 'cut', .04))
    for deg in (-60, -20, 20, 60):
        a = np.radians(deg)
        r = np.interp(abs(deg), PHI, R_OUT) - .03
        hw = np.interp(abs(deg), PHI, HALF_WIDTH) - .7
        out.append(Stroke(rod([(r * np.sin(a), v, -r * np.cos(a)) for v in (-hw, 0, hw)], .2), 'cut', .05))
    return out


# ---------------------------------------------------------------- the figures on the shoulders

HEAD = np.array([12.15, 0.0, 8.1])
HEAD_HALF = np.array([1.8, 3.1, 3.6])
TILT = 0.24                           # the face looks a little upwards: the chin stands out, the brow draws back


def lean(sx, x, y, z):
    """A place of a head on side sx: x out from the finger's axis before the tilt."""
    return (sx * (x + TILT * (HEAD[2] - z)), y, z)


def face_x(y, z, lift=0.0):
    q = 1 - (y / HEAD_HALF[1]) ** 2 - ((z - HEAD[2]) / HEAD_HALF[2]) ** 2
    return HEAD[0] + HEAD_HALF[0] * np.sqrt(max(q, 0)) + lift


def on_face(sx, yz, lift=0.0):
    return [lean(sx, face_x(y, z, lift), y, z) for y, z in yz]


def figure(sx):
    """One shoulder: a capped head with its face, a wing each side and a serpent each side whose head bites the table."""
    tilted = ((1, 0, sx * TILT), (0, 1, 0), (-sx * TILT, 0, 1))
    front = HEAD[0] + HEAD_HALF[0]
    out = [
        Stroke(Ball(lean(sx, HEAD[0], 0, HEAD[2]), tuple(HEAD_HALF), tilted), blend=.12),
        Stroke(Ball(lean(sx, 12.35, 0, 6.95), (1.4, 1.7, 1.85), tilted), blend=.5),              # jaw and chin
        Stroke(rod([(sx * 12.6, 0, 6.3), (sx * 12.2, 0, 4.4)], [1.45, 1.3]), blend=.3),          # neck, into the band
        Stroke(Ball(lean(sx, 11.95, 0, 11.0), (1.95, 3.0, 1.6), tilted, 2.3), blend=.1),          # the cap
        Stroke(Ball(lean(sx, 12.45, 0, 12.25), (1.0, 1.0, .95)), blend=.2),                      # its crest
        Stroke(Ball(lean(sx, 12.45, 1.5, 11.75), (.95, 1.05, .8)), blend=.1),
        Stroke(Ball(lean(sx, 12.45, -1.5, 11.75), (.95, 1.05, .8)), blend=.1),
        Stroke(rod([lean(sx, x, y, 10.35) for x, y in ((11.6, -2.95), (13.2, -2.05), (front - .03, 0),
                                                      (13.2, 2.05), (11.6, 2.95))], .32), blend=.05),   # its brim
        Stroke(rod([lean(sx, front + .02, 0, 9.75), lean(sx, front + .14, 0, 8.6), lean(sx, front + .3, 0, 7.6)],
                   [(.2, .2), (.24, .24), (.46, .32)]), blend=.2),                                # the nose
        Stroke(rod(on_face(sx, [(-.85, 6.5), (0, 6.42), (.85, 6.5)]), .19), 'cut', .06),          # the mouth
        Stroke(rod(on_face(sx, [(-.55, 5.9), (0, 5.82), (.55, 5.9)]), .24), blend=.15),           # the lower lip
    ]
    for sy in (1, -1):
        upper = [(.35, 8.85), (.75, 9.18), (1.3, 9.24), (1.85, 9.08), (2.25, 8.8)]
        lower = [(.35, 8.85), (.9, 8.6), (1.45, 8.56), (2.25, 8.8)]
        out += [Stroke(rod(on_face(sx, [(sy * y, z) for y, z in upper]), .19), blend=.1),        # the heavy upper lid
                Stroke(rod(on_face(sx, [(sy * y, z) for y, z in lower]), .13), blend=.08),
                Stroke(Ball(on_face(sx, [(sy * 1.25, 8.86)])[0], (.2, .2, .17)), blend=.05),
                Stroke(rod(on_face(sx, [(sy * .3, 9.45), (sy * 1.3, 9.85), (sy * 2.35, 9.4)], .02), .2), blend=.12)]
        out += wing(sx, sy) + serpent(sx, sy)
    for u in (-1.2, .2, 1.4):                                                                     # the cap's chasing
        out.append(Stroke(rod([lean(sx, 13.75, u, 10.9), lean(sx, 13.55, u + .55, 11.5)], .14), 'cut', .04))
    return out


def wing(sx, sy):
    mid = [(12.7, 2.3, 8.55), (13.2, 3.9, 7.35), (13.15, 5.6, 6.05), (12.6, 7.3, 4.75)]
    pts = [(sx * (x - .35), sy * y, z) for x, y, z in mid]
    side = (0, sy * .61, .79)                                   # across the wing, in the face's plane
    out = [Stroke(Limb(pts, [(1.1, .7), (1.35, .75), (1.4, .75), (1.15, .7)], side, 3.6), blend=.1)]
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
    body = [(11.9, 5.45, 11.35), (12.55, 6.3, 10.3), (12.8, 7.55, 8.7), (12.65, 8.0, 6.8), (12.35, 7.55, 5.1),
            (11.95, 6.3, 3.85), (11.5, 4.9, 3.0)]
    half = [1.0, 1.0, 1.08, 1.18, 1.15, 1.0, .8]
    pts = [(sx * (x - .35), sy * y, z) for x, y, z in body]
    out = [
        Stroke(rod(pts, half), blend=.12),
        Stroke(Ball((sx * 12.0, sy * 5.1, 11.45), (1.45, 1.15, 1.15), power=2.3), blend=.1),        # the head
        Stroke(rod([(sx * 11.8, sy * 5.2, 11.6), (sx * 10.0, sy * 5.2, 11.7)], [.85, .7]), blend=.15),    # its bite
        Stroke(rod([(sx * 12.9, sy * 5.1, 11.9), (sx * 13.25, sy * 4.1, 11.35), (sx * 13.0, sy * 3.6, 10.5),
                    (sx * 12.45, sy * 4.0, 9.95), (sx * 12.3, sy * 4.6, 10.3)], [.72, .62, .5, .4, .34]), blend=.08),
        Stroke(Ball((sx * 13.45, sy * 5.25, 11.75), (.3, .3, .3)), blend=.03),                        # eye
        Stroke(rod([(sx * 13.45, sy * 5.8, 12.0), (sx * 13.6, sy * 5.3, 12.28), (sx * 13.5, sy * 4.75, 12.1)], .15),
               'cut', .03),
        Stroke(rod([(sx * 13.45, sy * 4.9, 11.15), (sx * 13.75, sy * 4.1, 10.75)], .13), 'cut', .03),    # the jaw line
    ]
    line_ = rod(pts, half).middle
    radius = np.interp(np.linspace(0, 1, len(line_)), np.linspace(0, 1, len(half)), half)
    for k, t in enumerate(np.linspace(.2, .86, 9)):                       # chased scales: slanting cuts across the back
        i = int(t * (len(line_) - 1))
        p, d = line_[i], line_[i + 3] - line_[i - 3]
        d /= np.linalg.norm(d)
        out_ = np.array([sx, 0.0, 0.0]) - d * d[0] * sx
        out_ /= np.linalg.norm(out_)
        across = np.cross(d, out_)
        r = radius[i]
        arc = [p + r * (np.cos(a) * out_ + np.sin(a) * across) + d * (abs(a) * .45) for a in (-1.0, -.5, 0, .5, 1.0)]
        out.append(Stroke(rod([tuple(q) for q in arc], .13), 'cut', .03))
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

# the other museum views' cameras (bench.views), for the sheet only
OTHER_CAMERAS = {
    'sf48-154-10a.jpg': dict(rot=[[-0.14395, 0.98934, -0.02194], [-0.39913, -0.03776, 0.91612], [0.90552, 0.14064, 0.40031]],
                             dist=301.84, focal=9765.17, cx=468.44, cy=621.62, width=960, height=1105),
    'sf48-154-10c.jpg': dict(rot=[[0.99649, 0.02116, 0.08094], [-0.08188, 0.44538, 0.89159], [-0.01718, -0.89509, 0.44555]],
                             dist=131.87, focal=3810.72, cx=516.44, cy=567.07, width=1050, height=977),
    '48.154.10.jpg': dict(rot=[[0.00586, 0.99934, 0.03582], [-0.84551, -0.01417, 0.53378], [0.53393, -0.03342, 0.84487]],
                          dist=282.98, focal=23890.22, cx=1158.58, cy=1783.27, width=2445, height=3172),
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
