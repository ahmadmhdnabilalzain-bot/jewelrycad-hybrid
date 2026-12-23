"""Stage 3: the masses of the ram's head, each a closed body placed by what the photos show (mm; x right, y up, z to the viewer of the front photo).

GUESSED, in no photo: back of the head and neck, throat and jaw underside, backs of the ears, inner back faces of the horns, ear root on the -x side.
"""
import json
from pathlib import Path

import numpy as np

import cams
import horns
from clay import Clay
from traces import full

HERE = Path(__file__).parent
CAM = cams.load()
# head axis: s along poll to nose, h up and forward from it (both in the y z plane)
O, S, H = np.array([5.1, .9]), np.array([-.86, .51]), np.array([.51, .86])


def sh(s, h):
    """y, z of a place on the head's own axes (h counted from the origin's own h = 0 line)."""
    b = O - H * (O @ H)
    return b + S * s + H * h


# s: top (h), bottom (h), then the half section from the top's middle down: (x, mm under the top)
SKULL = [
    (-3.6, -3.4, -6.5, [(1.0, 0), (1.6, -.3), (1.9, -.8), (2.0, -1.4), (1.8, -2.0), (1.4, -2.5), (.7, -2.9)]),
    (-2.4, -.6, -9.0, [(2.4, -.2), (3.9, -1.0), (4.7, -2.4), (4.8, -4.0), (4.3, -5.8), (3.1, -7.4), (1.6, -8.2)]),
    (0, 3.25, -9.8, [(3.0, -.1), (5.1, -.7), (5.9, -2.0), (5.8, -4.4), (5.2, -7.4), (3.8, -10.6), (1.9, -12.5)]),
    (2.2, 4.22, -10., [(3.2, -.1), (5.5, -.7), (6.6, -2.1), (6.2, -4.2), (5.4, -7.4), (3.9, -11.0), (2.0, -13.5)]),
    (4.4, 4.95, -9.7, [(3.4, -.1), (6.0, -.8), (7.15, -2.3), (6.1, -4.3), (5.7, -7.4), (4.6, -11.0), (2.3, -13.8)]),
    (6.1, 5.45, -8.3, [(3.0, -.2), (5.0, -1.1), (6.2, -2.8), (5.7, -4.9), (5.9, -7.9), (5.0, -11.0), (2.3, -13.0)]),
    (8.5, 5.92, -6.6, [(2.7, -.2), (4.2, -.9), (5.1, -2.7), (5.6, -5.0), (5.6, -7.6), (4.7, -10.1), (2.4, -11.9)]),
    (11.4, 5.93, -4.9, [(2.4, -.2), (3.6, -.8), (4.4, -2.5), (4.3, -4.5), (4.7, -6.6), (4.0, -8.8), (1.5, -10.3)]),
    (14.4, 5.59, -3.2, [(2.2, -.2), (3.1, -.7), (3.7, -2.1), (3.6, -3.9), (3.2, -5.7), (2.3, -7.4), (1.2, -8.4)]),
    (17.1, 5.12, -2.4, [(2.1, -.2), (2.9, -.6), (3.4, -1.9), (3.4, -3.5), (3.0, -5.1), (2.1, -6.5), (1.1, -7.2)]),
    (19.8, 4.71, -2.3, [(2.0, -.15), (3.0, -.5), (3.75, -1.7), (3.8, -3.4), (3.3, -5.0), (2.2, -6.2), (1.1, -6.8)]),
    (21.8, 4.12, -1.9, [(1.7, -.15), (2.7, -.5), (3.4, -1.5), (3.4, -3.0), (2.9, -4.4), (1.8, -5.4), (.9, -5.8)]),
    (23.1, 3.0, -.9, [(1.1, -.1), (1.8, -.4), (2.3, -1.1), (2.3, -2.0), (1.8, -2.9), (1.1, -3.5), (.5, -3.8)])]
MIDDLE = [(-5, .1), (0, .1), (4.4, .2), (12, .5), (17, .5), (24, .5)]      # the nose leans to +x


def skull(c):
    rings = []
    for s, top, low, half in SKULL:
        x0 = np.interp(s, *zip(*MIDDLE))
        right = [(0, 0)] + half + [(0, low - top)]
        loop = right + [(-x, d) for x, d in half[::-1]]
        rings.append([[x0 + x, *sh(s, top + d)] for x, d in loop])
    for i, (ds, h) in ((0, (-4.4, -5.0)), (-1, (23.9, 1.2))):
        p = np.array([np.interp(ds, *zip(*MIDDLE)), *sh(ds, h)])
        ring = [p + (np.array(q) - np.mean(rings[i], 0)) * .02 for q in rings[i]]
        rings = [ring] + rings if i == 0 else rings + [ring]
    c.add(c.loft(rings))


def at(c, view, px):
    """Places on the clay under pixels of a photo (crop pixels, as in traces.py), with the outward direction."""
    return c.hit(*CAM[view].ray(full(view, px)))


def groove(c, view, px, wide, deep, soft=.15):
    p, n = at(c, view, px)
    c.cut(c.strip(p, n, wide, deep), soft)


def face(c):
    # the pad between the nostrils; the ledge across the top of the forehead
    p, n = at(c, 'F', [(704, 1085), (705, 1130), (707, 1185), (708, 1235), (709, 1275)])
    c.add(c.strip(p - n * .25, n, [.3, 1.3, 1.9, 1.3, .4], [.03, .3, .58, .4, .1]), .9)
    groove(c, 'F', [(565, 555), (620, 551), (755, 551), (810, 555)], [.12, .3, .3, .12], [.03, .18, .18, .03])
    # eyes: a hollow under the brow, the almond in it, its front corner drawn out
    for v, k, middle, front, back in (('L', 1, (562, 814), (522, 832), (600, 795)), ('R', -1, (782, 801), (822, 815), (742, 789))):
        p, n = at(c, v, [front, middle, back])
        long, m = p[2] - p[0], n[1]
        up = np.cross(m, long)
        up *= np.sign(up[1]) / np.linalg.norm(up)
        c.cut(c.egg(p[1] + m * .2 - up * .15, (2.4, 1.3, 1.05), long, m), .5)
        c.add(c.egg(p[1] - m * .6, (1.4, .85, .7), long, m), .08)
    groove(c, 'L', [(528, 836), (490, 852), (462, 878), (436, 908)], [.3, .42, .4, .15], [.3, .4, .35, .1])
    groove(c, 'R', [(818, 818), (846, 832), (872, 856), (892, 880)], [.3, .42, .4, .15], [.3, .4, .35, .1])
    # nostrils: slits in a V from outside down to the lip, a deep place at the top; then the mouth
    groove(c, 'F', [(822, 1162), (812, 1200), (778, 1252), (738, 1298)], [.45, .5, .34, .12], [.75, .7, .42, .12])
    groove(c, 'F', [(592, 1178), (604, 1214), (638, 1258), (684, 1290)], [.45, .5, .34, .12], [.75, .7, .42, .12])
    groove(c, 'L', [(50, 1306), (80, 1291), (104, 1277), (128, 1262)], [.12, .3, .3, .15], [.1, .3, .3, .12])
    c.add(c.strip([(.8, -15.6, 8.8), (.75, -16.4, 7.2), (.75, -16.5, 5.2)], (0, 1, .1), [1.5, 1.45, 1.0], [.8, 1.0, .8]), .3)       # the stub under the chin


def faces_of_horns(c):
    """The edge that parts the ribbed outside from the plain inner face near the tips."""
    groove(c, 'Q', [(1100, 1550), (1055, 1610), (1012, 1682), (968, 1765), (937, 1862), (920, 1960)], [.15, .3, .35, .35, .3, .12], [.1, .28, .32, .32, .25, .1])
    groove(c, 'F', [(378, 1005), (392, 1070), (399, 1156), (392, 1230), (376, 1297)], [.15, .3, .35, .3, .12], [.1, .28, .32, .28, .1])


def ears(c):
    for k, root, tip in ((1, (5.2, -1.4, -4.4), (17.75, -2.0, -5.4)), (-1, (-5.2, -1.0, -3.0), (-17.65, -1.45, -1.0))):
        r, t = np.array(root), np.array(tip)
        spot = lambda e, dy=0, dz=0: r + (t - r) * e + [0, dy, dz]
        c.add(c.strip([spot(0, 0, -.2), spot(.22, -.2, -.3), spot(.4, -.85, -.45), spot(.57, -.8, -.45), spot(.75, -.6, -.3), spot(.9, -.25, -.1), spot(1)], (0, .25, 1), [1.5, 1.75, 2.4, 2.6, 2.3, 1.4, .35], [1.4, 1.6, 1.85, 1.8, 1.4, .85, .35]), .4)
        c.cut(c.strip([spot(.36, -.8, 1.4), spot(.55, -1.05, 1.35), spot(.75, -.8, 1.15), spot(.95, -.25, .8)], (0, .35, 1), [.3, 1.6, 1.45, .15], [.6, 1.55, 1.35, .4]), .15)


def horn(c, sign):
    x = np.array(json.loads((HERE / 'horns.json').read_text())[sign])
    p, d, n1, n2, a, b = horns.body(x)
    k = 30                                                  # the root goes on into the skull and is lost there
    w = np.linspace(1, 0, k, endpoint=False)[:, None]
    inside = p[0] * (1 - w) + np.array([.45 * p[0, 0], p[0, 1] - 3.2, p[0, 2] - 2.4]) * w
    p, n1, n2 = np.vstack([inside, p]), np.vstack([np.repeat(n1[:1], k, 0), n1]), np.vstack([np.repeat(n2[:1], k, 0), n2])
    a, b = np.r_[np.linspace(1.2, a[0], k), a], np.r_[np.linspace(1.2, b[0], k), b]
    e, f = np.linspace(0, 1, len(p)), np.linspace(0, 1, 800)
    close = np.sqrt(np.clip(1 - np.clip((f - .955) / .045, 0, 1) ** 2, .01, 1))         # the tip closes round
    fine = lambda q: np.stack([np.interp(f, e, q[:, k]) for k in range(3)], 1)
    c.add(c.tube(fine(p), fine(n1), fine(n2), np.minimum(np.interp(f, e, a), 3.4) * close, np.minimum(np.interp(f, e, b), 3.4) * close), .8)


HOLE = (5.65, -10.4), 1.85
RING = [(11.9, -9.6), (12.2, -12.6), (11.1, -14.7), (8.2, -16.7), (5.0, -17.0), (2.0, -15.6), (-.4, -12.6), (-1.0, -10.4), (.0, -7.0), (2.5, -3.0), (4.8, -.2), (5.9, -.1), (8.1, -3.1), (10.8, -7.2)]


def ring(c):
    def faces(y, z, inside):
        web = 1 / (1 + np.exp(-(z + 7.4) / .6))                          # thinner web under the cobra
        rim = np.clip(1 - inside / 3.2, 0, 1) ** 1.6 / (1 + np.exp((z + 9.5) / .8))       # the +x face falls away to the back edge
        return (-2.75 + 1.4 * web), (.85 - .2 * web - 1.5 * rim)
    c.add(c.plate(RING, faces, .5), .4)


def hole(c):
    a = np.array([[-6., *HOLE[0]], [4., *HOLE[0]]])
    c.cut(c.strip(a, (0, 1, 0), HOLE[1], HOLE[1]), .2)


def cobra(c):
    # front of the hood: read off both profiles (y, z) and the front photo (middle x, half width)
    at = np.array([(-.05, 5.45, .75), (-.4, 6.5, -.7), (-.55, 7.95, -2.4), (-.65, 9.4, -5.0), (-.72, 10.9, -7.5), (-.7, 12.0, -8.5), (-.65, 13.3, -8.3), (-.68, 15.7, -7.0)])
    up = np.array([(0, .7, .7), (0, .7, .7), (0, .78, .62), (0, .83, .56), (0, .8, .6), (0, .25, .97), (0, -.35, .93), (0, -.3, .95)])
    wide = np.array([1.75, 2.15, 2.6, 3.0, 3.05, 2.6, 2.2, 2.1])
    c.add(c.strip(at, up, wide, .5, 2.6), .12)
    n = up / np.linalg.norm(up, axis=1, keepdims=True)
    c.cut(c.strip((at + n * .75)[1:7], up[1:7], wide[1:7] * [.6, .8, .84, .84, .8, .6], [.27, .5, .55, .5, .4, .27]), .35)             # hollow between its raised edges
    c.add(c.strip((at + n * .1)[:6], up[:6], [1.0, 1.0, 1.05, 1.05, .95, .5], [.35, .45, .5, .5, .45, .3], 3.), .12)       # the middle strip that carries the ribs
    c.add(c.strip([(-.7, 11.3, -9.4), (-.68, 13.2, -9.6), (-.68, 15.4, -9.3)], (0, 0, 1), [1.5, 1.25, 1.6], [1.0, 1.0, 1.3]), .5)       # the neck behind the hood
    c.add(c.strip([(-.68, 15.7, -9.3), (-.68, 16.15, -7.8), (-.68, 16.1, -6.6)], (0, 1, .1), [1.7, 1.75, 1.5], [1.2, 1.3, 1.1], 2.4), .5)       # head
    c.add(c.egg((-.68, 16.3, -6.7), (1.45, 1.25, 1.05), (1, 0, 0), (0, 0, 1)), .4)                    # snout
    for x in (.95, -2.3):
        c.add(c.egg((x, 15.95, -7.85), (.85, .62, .68), (0, .2, 1), (1, 0, 0)), .05)
    c.add(c.egg((-.85, 17.65, -10.35), (2.15, 2.0, 2.15), (0, 1, 0), (0, 0, 1)), .25)                       # the disc


def build(step=.1):
    c = Clay((-19.2, -18.8, -18.4), (19.2, 21., 14.2), step)
    skull(c), face(c), ring(c), cobra(c)
    for sign in '+-':
        horn(c, sign)
    faces_of_horns(c), ears(c), hole(c)
    return c
