"""Stage 3: the masses of the ram's head, each a closed body placed by what the photos show (mm; x right, y up, z to the viewer of the front photo).

GUESSED, in no photo: back of the head and neck, throat and jaw underside, backs of the ears, inner back faces of the horns, ear root on the -x side.
"""
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

import cams
import horns
import place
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
    (0, 3.25, -9.8, [(3.0, -0.31), (4.9, -0.97), (5.9, -2.0), (6.2, -4.2), (5.2, -7.4), (3.8, -10.6), (1.9, -12.5)]),
    (2.2, 4.22, -10., [(3.4, -0.36), (5.6, -1.17), (6.45, -2.1), (6.6, -4.0), (5.4, -7.4), (3.9, -11.0), (2.0, -13.5)]),
    (4.4, 4.95, -9.7, [(3.6, -0.39), (6.0, -1.3), (7.0, -2.3), (7.05, -3.6), (6.3, -4.9), (6.1, -7.4), (4.9, -11.0), (2.3, -13.8)]),
    (5.6, 5.30, -8.7, [(3.4, -0.35), (5.7, -1.17), (6.8, -2.1), (7.05, -3.1), (6.4, -4.2), (6.2, -7.2), (5.1, -11.0), (2.3, -13.2)]),
    (6.7, 5.58, -7.8, [(3.1, -0.34), (5.1, -1.06), (6.25, -2.2), (6.55, -3.0), (6.3, -4.2), (6.2, -7.0), (5.1, -10.8), (2.4, -12.8)]),
    (7.6, 5.76, -7.2, [(2.8, -0.37), (4.5, -1.12), (5.5, -2.1), (5.75, -3.0), (5.9, -4.3), (6.0, -6.8), (4.9, -10.5), (2.4, -12.4)]),
    (8.5, 5.92, -6.6, [(2.5, -0.42), (3.9, -1.19), (4.6, -2.1), (4.85, -2.9), (5.4, -4.6), (5.6, -7.0), (4.7, -10.0), (2.4, -11.9)]),
    (11.4, 5.93, -4.9, [(2.2, -0.44), (3.5, -1.3), (4.3, -2.5), (4.4, -4.5), (4.7, -6.6), (4.0, -8.8), (1.5, -10.3)]),
    (14.4, 5.59, -3.2, [(1.9, -0.42), (2.95, -1.17), (3.65, -2.1), (3.6, -3.9), (3.2, -5.7), (2.3, -7.4), (1.2, -8.4)]),
    (17.1, 5.12, -2.4, [(1.8, -0.41), (2.75, -1.11), (3.4, -1.9), (3.4, -3.5), (3.0, -5.1), (2.1, -6.5), (1.1, -7.2)]),
    (19.8, 4.71, -2.3, [(2.0, -.15), (2.9, -.7), (3.75, -1.9), (3.8, -3.4), (3.3, -5.0), (2.2, -6.2), (1.1, -6.8)]),
    (21.8, 4.12, -1.9, [(1.7, -.15), (2.7, -.5), (3.4, -1.5), (3.4, -3.0), (2.9, -4.4), (1.8, -5.4), (.9, -5.8)]),
    (23.1, 3.0, -.9, [(1.1, -.1), (1.8, -.4), (2.3, -1.1), (2.3, -2.0), (1.8, -2.9), (1.1, -3.5), (.5, -3.8)])]
MIDDLE = [(-5, .1), (0, .1), (4.4, .0), (7, 0), (10, .35), (12, .5), (17, .5), (24, .5)]      # the nose leans to +x

# the head's outline against the sky, read again from both profiles with the cameras of the shared marks: s, top, under the chin
EDGE = [(-3.6, -3.3, -6.5), (-2.4, -.3, -9.0), (0, 3.53, -9.8), (2.2, 4.5, -10), (4.4, 5.41, -9.7), (6.1, 5.95, -8.3), (8.5, 6.5, -6.8), (11.4, 6.7, -5.3), (14.4, 6.48, -3.5), (17.1, 6.02, -2.7), (19.8, 5.47, -2.3), (21.8, 4.85, -1.65), (23.1, 3.78, -.45)]


def skull(c):
    rings = []
    for s, old, was, half in SKULL:
        top, low = (np.interp(s, [e[0] for e in EDGE], [e[k] for e in EDGE]) for k in (1, 2))
        up, k = top - old, (top - low) / (old - was)        # the first two points ride on the top, the lowest two on the underside
        half = half[:2] + [(x, d - up) for x, d in half[2:-2]] + [(x, d * k) for x, d in half[-2:]]
        if len(half) == 7:                                  # as many points in each ring
            half = half[:3] + [tuple(np.mean(half[2:4], 0))] + half[3:]
        x0 = np.interp(s, *zip(*MIDDLE))
        right = [(0, 0)] + half + [(0, low - top)]
        loop = right + [(-x, d) for x, d in half[::-1]]
        rings.append([[x0 + x, *sh(s, top + d)] for x, d in loop])
    for i, (ds, h) in ((0, (-4.4, -5.0)), (-1, (24.0, 1.5))):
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
    c.add(c.strip(p - n * np.array([.7, .3, .25, .25, .3])[:, None], n, [.6, 1.3, 1.9, 1.3, .4], [.03, .3, .58, .4, .1]), .9)
    p, n = at(c, 'F', [(505, 562), (560, 557), (620, 553), (755, 552), (820, 556), (880, 562)])
    back = np.array([0, *S]) - n * (n[:, 1:] @ S)[:, None]
    c.cut(c.strip(p - back * .62, n, .6, .14, 10.), .03)                # the hair lies a fine step lower than the forehead
    # eyes: cut straight in under the edge of the brow and above the lower lid, with the trench down the cheek; the ball fills most of it
    for v, k, line, ball, r in (
            ('L', 1, [(650, 790), (636, 757), (614, 747), (588, 755), (558, 766), (527, 775), (504, 787), (488, 804), (478, 828), (468, 850), (446, 873), (424, 897), (426, 907), (448, 897), (474, 882), (499, 868), (516, 876), (546, 882), (575, 876), (606, 864), (638, 838)],
             [(512, 828), (572, 817), (636, 803)], (.9, .5)),
            ('R', -1, [(694, 780), (706, 752), (724, 750), (757, 762), (800, 770), (833, 777), (846, 797), (858, 810), (872, 828), (890, 850), (908, 870), (900, 880), (880, 875), (856, 863), (832, 850), (818, 845), (800, 850), (770, 852), (735, 840), (706, 818)],
             [(829, 806), (774, 806), (712, 798)], (.76, .5))):
        p, n = at(c, v, ball)                               # the skin as it is before the cut
        c.pocket(CAM[v], full(v, line), .85, ('x', k))
        long = p[0] - p[2]
        c.add(c.egg(p[1] - n[1] * (r[1] + .04), (np.linalg.norm(long) / 2, *r), long, n[1]), .05)
    c.pocket(CAM['R'], full('R', [(840, 792), (866, 803), (893, 804), (894, 830), (902, 862), (880, 850), (858, 826)]), .45, ('x', -1), .25, .8)   # its broad shallow end on this side
    # nostrils: a deep round hole, seen from the side, that runs out into a slit, seen from the front
    m = np.array([-1., 1, 1])                               # the three-quarter camera, and the same looked at from the other side
    other = cams.Camera(Rotation.from_matrix(CAM['Q'].R * m[:, None] * m).as_rotvec(), CAM['Q'].t * m, CAM['Q'].f, CAM['Q'].c * 2)
    rim = np.vstack([at(c, v, p)[0] for v, p in (
        ('R', [(1204, 1112), (1183, 1104), (1168, 1112), (1162, 1130), (1166, 1149), (1182, 1160)]),
        ('F', [(600, 1246), (624, 1271), (658, 1289), (704, 1303), (667, 1275), (642, 1257), (623, 1232)]),
        ('R', [(1209, 1138)]))])
    slit = [(545, 1972), (560, 1954), (585, 1942), (607, 1943), (625, 1962), (634, 1990), (627, 2012), (600, 2045), (560, 2085), (522, 2114), (494, 2129), (514, 2092), (552, 2050), (574, 2018), (580, 1992)]
    c.pocket(CAM['Q'], full('Q', slit), 1., ('z', 1), .05, .35)
    c.pocket(other, other.project(rim)[0], 1., ('z', 1), .05, .35)
    # the mouth: a short broad cut on each side, and the thin line of the lower lip
    c.pocket(CAM['L'], full('L', [(57, 1311), (56, 1302), (77, 1288), (95, 1267), (112, 1253), (132, 1251), (124, 1268), (102, 1285), (78, 1304)]), .35, ('x', 1), .1, .3)
    groove(c, 'R', [(1172, 1228), (1198, 1244), (1226, 1250)], [.1, .22, .1], [.1, .25, .1])
    groove(c, 'F', [(622, 1328), (645, 1338), (672, 1344)], [.08, .16, .08], [.08, .18, .06])
    groove(c, 'F', [(735, 1346), (775, 1334), (812, 1308)], [.08, .16, .08], [.06, .18, .08])
    # the tab under the chin: a flat plate, square at its edges, slanting down and back
    side = place.on('L', [(140, 1318), (160, 1350), (186, 1375), (208, 1387), (236, 1389), (262, 1376), (284, 1356), (302, 1332), (300, 1290), (220, 1275), (150, 1290)], 0, .7)[:, 1:]
    x = place.on('F', [(658, 1382), (759, 1382)], 2, side[3, 1])[:, 0]
    c.add(c.plate(side, lambda y, z, inside: (x[0], x[1]), .2), .12)


def faces_of_horns(c):
    """The plain inner face of each lower arm: a plane that meets the ribbed outside in a firm edge, read in one photo, down to the tip."""
    for v, edge in (('Q', [(1118, 1530), (1055, 1610), (1012, 1682), (968, 1765), (940, 1850), (926, 1925), (921, 1975)]),
                    ('F', [(372, 965), (386, 1035), (397, 1110), (398, 1180), (392, 1245), (384, 1305)])):
        p, n = at(c, v, edge)
        n = gaussian_filter1d(n, 1, axis=0, mode='nearest')
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        d = np.gradient(p, axis=0)
        inner = np.cross(d, n)
        inner /= np.linalg.norm(inner, axis=1, keepdims=True)
        inner *= -np.sign(inner[:, :1] * p[:, :1])                       # towards the face
        lean = np.radians([8, 22] + [33] * (len(p) - 3) + [28])[:, None]
        up, along = n * np.cos(lean) + inner * np.sin(lean), inner * np.cos(lean) - n * np.sin(lean)
        c.cut(c.strip(p + up * .5 + along * 1.35, up, 1.35, .5, 12.), .04)


# ears: across the front photo (px): top and bottom edge there, front and back edge in the profile
EARS = {'+': ('L', 945, [(890, 738, 842, 735, 890), (960, 728, 846, 735, 900), (1040, 723, 878, 748, 915), (1100, 723, 893, 750, 935), (1150, 733, 902, 765, 942), (1200, 741, 908, 785, 938), (1250, 753, 897, 800, 918), (1300, 761, 877, 806, 894), (1335, 770, 853, 810, 886), (1349, 778, 841, 813, 880), (1360, 799, 819, 838, 854)],
              [(1106, 803), (1122, 790), (1150, 783), (1200, 786), (1260, 798), (1305, 809), (1338, 818), (1310, 836), (1276, 860), (1250, 877), (1205, 887), (1150, 882), (1122, 868), (1108, 846), (1102, 820)]),
        '-': ('R', 890, [(500, 746, 835, 642, 510), (430, 742, 838, 642, 495), (395, 738, 840, 638, 485), (340, 729, 857, 632, 480), (300, 723, 885, 622, 468), (250, 720, 900, 612, 468), (200, 715, 898, 598, 474), (150, 720, 880, 588, 490), (100, 727, 866, 582, 502), (50, 743, 837, 578, 513), (31, 755, 814, 573, 519), (20, 774, 794, 556, 538)],
              [(54, 788), (86, 777), (140, 769), (200, 771), (260, 775), (300, 785), (325, 801), (318, 830), (300, 862), (268, 878), (215, 882), (165, 868), (116, 836), (90, 811)])}


def ears(c):
    """A round cone out of the side of the head, fused to the horn behind it, hollowed from the front: thick rolled rim above, thin edge below."""
    # behind the ears solder and gold close the gap to the horn; only next to the head it stays open
    c.add(c.egg((4.5, -1.2, -7.2), (2.1, 1.7, 2.2), (1, 0, 0), (0, 1, 0)), .6)          # GUESSED: the temple behind the wire, full enough to leave only a pinhole
    for web, fillet in (([(12.2, 1.2, -7.0), (12.5, -1, -7.0), (12.1, -3.4, -7.2)], [(8.45, .5, -5.3), (10, .6, -5.7), (11.9, .8, -6.4)]),
                        ([(-12.7, 1.2, -5.3), (-12.9, -1, -5.4), (-12.3, -3.3, -5.4)], [(-8.95, .6, -5.0), (-10.2, .6, -5.1), (-12.0, .7, -5.4)])):
        c.add(c.strip(web, (1, 0, 0), 1.3, 1.1), .6)
        c.add(c.strip(fillet, (0, 1, 0), [.5, .7, 1.0], [1.3, 1.3, 1.2], 2.6), .5)
    for v, row, rows, hollow in EARS.values():
        line, half, deep = [], [], []
        for x, top, low, front, back in rows:
            z = -4.
            for _ in range(3):
                a = place.on('F', [(x, top), (x, low)], 2, z)
                e = place.on(v, [(front, row), (back, row)], 0, a[0, 0])[:, 2]
                z = e.mean()
            line.append([a[0, 0], a[:, 1].mean(), z]), half.append(np.ptp(a[:, 1]) / 2), deep.append(np.ptp(e) / 2)
        line, half, deep = map(np.array, (line, half, deep))
        c.add(c.strip(line, (0, 1, 0), deep, half, 2.2), .35)
        o = np.argsort(line[:, 0])
        inner = c.strip(line, (0, 1, 0), np.maximum(deep - .5, .08), np.maximum(half - .1, .1), 2.2)
        c.cut(c.hollow(CAM['F'], full('F', hollow), inner, lambda x: np.interp(x, line[o, 0], line[o, 2])), .15)


def horn(c, sign):
    x = np.array(json.loads((HERE / 'horns.json').read_text())[sign])
    p, d, n1, n2, a, b = (q[4 if sign == '-' else 0:] for q in horns.body(x))      # this one was drawn 1 mm too far on to the brow
    # the root goes on straight into the skull, as full as it starts, and is lost there
    k = 14
    inside = p[0] + np.array([-.5 * np.sign(p[0, 0]), -.6, -.6]) * (np.arange(k, 0, -1)[:, None] * .2)
    p = np.vstack([inside, p])
    n1 = np.vstack([np.repeat(n1[:1], k, 0), n1])
    a, b = np.r_[np.linspace(a[0] * .75, a[0], k), a], np.r_[np.linspace(b[0] * .75, b[0], k), b]
    e = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    f = np.linspace(0, e[-1], 900)
    fine = lambda q: gaussian_filter1d(np.stack([np.interp(f, e, r) for r in q.T], 1), 18, axis=0, mode='nearest')
    line, n1 = fine(p), fine(n1)
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    n1 -= d * (n1 * d).sum(1, keepdims=True)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    a, b = np.hypot(a, .4), np.hypot(b, .4)                 # blunt, not a point
    tip = f[-1] - 5
    a, b = (np.where(e > tip, np.maximum.accumulate(w[::-1])[::-1], w) for w in (a, b))          # and never thicker again towards it
    left = np.clip((f - f[-1] + 1.7) / 1.7, 0, 1)            # the last 1.7 mm closes blunt
    close = np.maximum(1 - left ** 2.5, .01) ** (1 / 2.5)
    w1, w2 = (np.minimum(np.interp(f, e, w), 3.4) * close for w in (a, b))
    n2, thin = np.cross(d, n1), np.interp(np.arange(260), [130, 259], [1, .7])
    c.add(c.tube(line[:260], n1[:260], n2[:260], w1[:260] * thin, w2[:260] * thin), .6)          # the root melts into the skull
    c.add(c.tube(line, n1, n2, w1, w2), .08)


HOLE = (5.65, -10.4), 1.85
# cobra and ring are one body: its outline in the side view (y, z), read from both profiles
FRONT = [(4.0, 1.5), (5.5, .88), (6.25, .37), (7, -.09), (7.75, -.84), (8.5, -1.94), (9.25, -3.3), (10, -4.8), (10.75, -6.27), (11.5, -7.37), (12.25, -7.87), (13, -7.57), (13.75, -6.97), (14.5, -6.6), (15.4, -6.7)]
BACK = [(16.2, -7.6), (16.5, -9.2), (16.1, -11.2), (15.2, -11.4), (14.5, -10.85), (13, -10.7), (12.35, -10.75), (12.1, -11.8), (11.5, -13.7), (10.75, -15.1), (10, -15.8), (8.5, -16.6), (7, -17), (5.25, -17.15), (4, -16.9), (2.5, -16.2), (1, -15), (0, -13.8), (-1, -12.3), (-1, -9.5), (0, -6), (1.8, -2.5), (2.6, .5)]
# the hood from the front: y, middle, half width
HOOD = [(4, .1, 1.68), (5.3, .07, 1.68), (6.2, 0, 1.68), (7.7, -.24, 2.15), (8.8, -.46, 2.9), (9.6, -.62, 3.35), (10.5, -.76, 3.5), (11.2, -.74, 3.15), (11.9, -.76, 2.68), (13.1, -.66, 2.25), (14.2, -.7, 2.18), (15.8, -.7, 2.1), (16.6, -.75, 1.8)]


def ring(c):
    def faces(y, z, inside):
        neck = 1 / (1 + np.exp(-(y - 12.1) / .5))
        web = 1 / (1 + np.exp(-(z + 7.4) / .7))              # thinner under the cobra
        r = np.hypot(y - HOLE[0][0], z - HOLE[0][1])
        step = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
        dish = .38 * step(r, 2.2, 3.9) * step(inside, .3, 2.2) * (1 - web)      # hollow between the collar of the hole and the thick rim
        turn = .5 * np.clip(1 - inside / .7, 0, 1) ** 2 * (1 - web)             # the rim's edge is rounded over
        back = 1.3 * np.clip(1 - inside / 3.2, 0, 1) ** 1.5 / (1 + np.exp((z + 9.5) / .8))       # on +x the rim leans in towards the back edge
        lo, hi = -2.8 + .9 * web + dish + turn, .9 - .5 * web - dish * .8 - np.maximum(turn, back)
        middle, half = (np.interp(y, [h[0] for h in HOOD], [h[k] for h in HOOD]) for k in (1, 2))
        lo, hi = lo * (1 - neck) + (middle - 1.5) * neck, hi * (1 - neck) + (middle + 1.5) * neck
        behind = np.clip(np.interp(y, *zip(*FRONT)) - z, 0, None)
        t = np.clip(1 - np.maximum(behind - .25, 0) / 4.2, 0, 1) ** 1.8         # full width at the hood's edge, flowing back into the web
        throat = .55 * np.clip(1 - behind / 1.1, 0, 1) ** 2 * np.clip((y - 12.2) / .7, 0, 1)        # round at the front of the neck
        return lo + (middle - half - lo) * t + throat, hi + (middle + half - hi) * t - throat
    c.add(c.plate(FRONT + BACK, faces, .18), .3)


def hole(c):
    a = np.array([[-6., *HOLE[0]], [4., *HOLE[0]]])
    c.cut(c.strip(a, (0, 1, 0), HOLE[1], HOLE[1]), .12)


def cobra(c):
    # the hood is shallow between its edge and the middle strip that carries the ribs
    groove(c, 'F', [(608, 298), (606, 350), (620, 410), (637, 465)], [.3, .5, .4, .2], [.12, .24, .24, .12], .25)
    groove(c, 'F', [(736, 298), (742, 350), (738, 410), (735, 470)], [.25, .42, .3, .15], [.12, .24, .2, .1], .25)
    c.add(c.strip([(-.7, 14.9, -9.0), (-.7, 15.75, -8.0), (-.7, 15.9, -7.1)], (0, 1, .1), [1.7, 1.75, 1.5], [1.0, 1.1, 1.0], 2.), 1.)       # head
    c.add(c.egg((-.7, 15.85, -7.0), (1.75, 1.05, 1.1), (1, 0, 0), (0, 0, 1)), .4)                    # snout
    c.add(c.egg((-.7, 12.3, -8.15), (1.75, 1.1, .75), (1, 0, 0), (0, .5, 1)), 1.5)          # the throat: one hollow curve from hood to chin
    for x in (.95, -2.35):
        c.add(c.egg((x, 15.85, -8.05), (.95, .8, .8), (0, .2, 1), (1, 0, 0)), .05)
    # the disc: an egg, its thick end up and back, on a thick neck that grows out of the head
    c.add(c.egg((-.85, 17.6, -10.85), (1.95, 1.95, 1.85), (0, .7, -.7), (0, .7, .7)), .1)
    c.add(c.strip([(-.75, 15.6, -8.9), (-.8, 16.6, -9.7), (-.85, 17.5, -10.5)], (0, .7, .7), [1.7, 1.6, 1.45], [1.6, 1.45, 1.35]), .3)


def build(step=.1):
    c = Clay((-19.2, -18.8, -18.4), (19.2, 21., 14.2), step)
    skull(c), face(c), ring(c), cobra(c)
    for sign in '+-':
        horn(c, sign)
    faces_of_horns(c), ears(c), hole(c)
    return c
