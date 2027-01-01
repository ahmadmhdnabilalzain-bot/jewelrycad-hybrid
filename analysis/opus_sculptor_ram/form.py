"""Stage 3: the masses of the ram's head, each a closed body placed by what the photos show (mm; x right, y up, z to the viewer of the front photo).

GUESSED, in no photo: back of the head and neck, throat and jaw underside, backs of the ears, inner back faces of the horns, ear root on the -x side.
"""
import json
from functools import partial
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from matplotlib.path import Path as Shape
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import cams
import horns
import place
from clay import BAND, Clay
from marks import _AT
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
    (0, 3.25, -9.8, [(3.4, -.33), (5.1, -1.1), (5.9, -2.3), (6.2, -4.2), (5.2, -7.4), (3.8, -10.6), (1.9, -12.5)]),
    (2.2, 4.22, -10., [(3.9, -.4), (5.7, -1.2), (6.5, -2.4), (6.8, -4.0), (5.4, -7.4), (3.9, -11.0), (2.0, -13.5)]),
    (4.4, 4.95, -9.7, [(3.7, -.48), (6.0, -1.5), (6.85, -2.5), (7.0, -3.7), (6.25, -4.9), (5.9, -7.4), (4.75, -11), (2.3, -13.8)]),
    (5.6, 5.30, -8.7, [(3.4, -.33), (5.9, -1.1), (6.75, -2.3), (7.12, -3.7), (6.35, -4.2), (5.9, -7.2), (4.8, -11), (2.3, -13.2)]),
    (6.7, 5.58, -7.8, [(3.2, -.36), (5.6, -1.05), (6.55, -2.2), (7.1, -3.5), (6.25, -4.2), (5.85, -7), (4.75, -10.8), (2.4, -12.8)]),
    (7.6, 5.76, -7.2, [(2.9, -.37), (4.9, -1.1), (6.3, -2.1), (6.7, -3.0), (5.975, -4.3), (5.65, -6.8), (4.55, -10.5), (2.4, -12.4)]),
    (8.5, 5.92, -6.6, [(2.6, -0.42), (4.2, -1.19), (5.8, -2.1), (6.2, -3.1), (5.5, -4.6), (5.3, -7), (4.35, -10), (2.4, -11.9)]),
    (11.4, 5.93, -4.9, [(2.2, -0.44), (3.5, -1.3), (4.5, -2.5), (4.7, -4.5), (4.55, -6.6), (3.8, -8.8), (1.5, -10.3)]),
    (14.4, 5.59, -3.2, [(1.9, -0.42), (2.95, -1.17), (3.65, -2.1), (3.6, -3.9), (3.2, -5.7), (2.3, -7.4), (1.2, -8.4)]),
    (17.1, 5.12, -2.4, [(1.8, -0.41), (2.75, -1.11), (3.4, -1.9), (3.4, -3.5), (3.0, -5.1), (2.1, -6.5), (1.1, -7.2)]),
    (19.8, 4.71, -2.3, [(2.0, -.15), (2.9, -.7), (3.75, -1.9), (3.8, -3.4), (3.3, -5.0), (2.2, -6.2), (1.1, -6.8)]),
    (21.8, 4.12, -1.9, [(1.7, -.15), (2.7, -.5), (3.4, -1.5), (3.4, -3.0), (2.9, -4.4), (1.8, -5.4), (.9, -5.8)]),
    (23.1, 3.0, -.9, [(1.1, -.1), (1.8, -.4), (2.3, -1.1), (2.3, -2.0), (1.8, -2.9), (1.1, -3.5), (.5, -3.8)])]
MIDDLE = [(-5, .1), (0, .1), (4.4, .0), (7, 0), (10, .35), (12, .5), (17, .5), (24, .5)]      # the nose leans to +x

# the head's outline against the sky, read again from both profiles with the cameras of the shared marks: s, top, under the chin
EDGE = [(-3.6, -3.3, -6.5), (-2.4, -.3, -9.0), (0, 3.15, -9.8), (2.2, 4.32, -10), (4.4, 5.33, -9.7), (6.1, 5.95, -8.3), (8.5, 6.5, -7.0), (11.4, 6.7, -5.4), (14.4, 6.48, -3.95), (17.1, 6.02, -2.9), (19.8, 5.32, -2.3), (21.8, 4.75, -1.65), (23.1, 3.78, -.45)]


def even(loop, soft, many=48):
    """A section as `many` places evenly round it; `soft` (0..1) of the way to its own first four waves, stretched back to its height and width: no corner, so no ridge along the nose."""
    q = np.array(loop + loop[:1], float)
    q = CubicSpline(np.arange(len(q)), q, bc_type='periodic')(np.linspace(0, len(loop), 2000, endpoint=False))
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1))]
    q = np.stack([np.interp(np.linspace(0, t[-1], 960, endpoint=False), t, np.r_[k, k[:1]]) for k in q.T], 1)
    f = np.fft.rfft(q, axis=0)
    f[5:] = 0
    p = np.fft.irfft(f, len(q), axis=0)
    p = (p - p.min(0)) / np.ptp(p, axis=0) * np.ptp(q, axis=0) + q.min(0)
    return (q * (1 - soft) + p * soft)[::len(q) // many]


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
        x, d = even(loop, np.interp(s, [6.8, 10.5], [0, 1])).T
        rings.append(np.c_[x0 + x, sh(s, top + d[:, None])])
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


# the fold under the brow, one valley: over the eye between brow and lid (profile), then down and in as the gutter beside the bridge (its line drawn in a
# profile and in the front photo: the sight lines meet within .02 mm, .65 to .9 mm under a smooth cheek), last a turn between nose and cheek (front photo)
VALLEY = {1: ('L', [(640, 752), (602, 758), (562, 771), (526, 785)], [(498, 800), (484, 830), (480, 858), (452, 888), (426, 912)], [(928, 782), (904, 815), (888, 842), (876, 868)], [(878, 900), (869, 942), (857, 990)]),
          -1: ('R', [(700, 748), (740, 757), (782, 763), (814, 772)], [(836, 790), (850, 815), (868, 838), (885, 855), (906, 872)], [(470, 785), (490, 815), (512, 842), (532, 880)], [(530, 910), (540, 947), (554, 990)])}
FOLD = [(0, .1, .5, 1.4), (.12, .3, .6, 1.6), (.25, .4, 1., .7), (.36, .45, 1.9, .42), (.6, .4, 1.9, .42), (.75, .3, 1.8, .42), (.88, .14, 1.7, .6), (.96, .02, 1.7, 1.6), (1, 0, 1.7, 2.4)]      # share along it, mm deep where no second photo says, mm of skin that turns down into it, mm it takes to come up on the cheek
# the eye, four lines read on each profile photo at six times its size: the cut round the ball (its upper edge is the brow's), the almond ball in it,
# the one tear duct out of its front corner (upper edge down, lower edge back)
TRENCH = {'L': [(611, 752), (590, 757), (570, 762), (550, 767), (530, 775), (512, 784), (498, 793), (490, 802), (484, 815), (484, 830), (492, 846), (503, 857), (513, 866), (525, 871), (545, 872), (570, 868), (592, 860), (611, 847), (626, 830), (633, 812), (635, 793), (633, 775), (625, 761)],
          'R': [(716, 771), (732, 771), (760, 772), (780, 773), (800, 774), (825, 776), (838, 781), (847, 790), (849, 804), (840, 825), (828, 838), (817, 840), (800, 841), (780, 840), (760, 837), (743, 831), (729, 820), (719, 808), (715, 797), (713, 784)]}
BALL = {'L': [(511, 822), (514, 812), (523, 805), (543, 795), (563, 784), (587, 775), (607, 772), (621, 777), (628, 790), (631, 808), (626, 825), (612, 843), (594, 856), (572, 864), (547, 868), (525, 866), (514, 855), (511, 838)],
        'R': [(723, 786), (747, 784), (767, 783), (797, 783), (820, 787), (827, 796), (826, 808), (818, 820), (803, 830), (780, 834), (760, 832), (742, 825), (728, 813), (721, 799)]}
# the duct's middle line from the eye down and forward, and its width in the photo's pixels: a narrow line by hand, not two parallel edges
DUCT = {'L': ([(510, 815), (497, 838), (482, 860), (460, 879), (438, 896), (418, 915)], [24, 21, 15, 12, 9, 3]),
        'R': ([(820, 796), (837, 812), (858, 830), (876, 848), (893, 864), (907, 880)], [32, 36, 36, 28, 16, 3])}
EYE = {'L': (1, .6, .45, .5), 'R': (-1, .2, .35, .5)}                    # side, mm the cut goes under the bare cheek, mm the ball's crown stands over it, mm the duct goes into the skin
SEAT = {'L': 0., 'R': .15}                                              # mm the whole eye is set back into the head at its top, nothing at its lower edge: in this photo it lies on the skull's own ledge, and a ball measured from there stood .3 mm outside the brow
FLAT = .5                                                                # the dome's power: .62 was an egg, the almond in both profiles is flatter on top
DENT, DENT_SIZE = {'L': (565, 804), 'R': (785, 799)}, (24, 13, .14)       # a soft dent in the ball's upper middle, same place and size in both profiles (px: middle; half length, half height); mm deep: our reading, no photo says
BED, MOAT = .24, .24                                                      # mm the cheek's side of the cut lies under the cheek, and its width beside the ball: it must cast and outlive the polish
HOLLOW, LID = .3, .12                                                     # mm: how deep the brow's fold lies at most; how high the lid stands on the ball
# the brow's edge, crisp: over the eye from the profile, from the corner inward to the bridge from the front photo. From it one plane, a little hollow, falls to the valley
BROW = {1: ([(640, 745), (600, 750), (566, 755), (536, 763)], [(951, 744), (930, 755), (910, 766), (893, 777), (882, 793), (876, 816), (872, 850), (867, 890), (861, 935), (855, 980)]),
        -1: ([(706, 737), (740, 750), (770, 755), (795, 759)], [(435, 747), (456, 753), (476, 760), (500, 768), (520, 780), (529, 800), (534, 838), (540, 885), (547, 935), (555, 980)])}
BOSS = {'L': (548, 742), 'R': (792, 743)}                                 # the brow's corner stands out over the eye


CALM = {'L': ([(452, 690), (448, 720), (440, 750), (425, 790), (408, 832)], [(500, 738), (525, 732), (550, 728), (575, 722), (600, 716), (620, 712)]),         # where stripes of light broke: the brow's front corner, its ridge over the eye
        'R': ([(862, 700), (870, 725), (880, 755), (888, 790)], [(700, 722), (720, 726), (745, 732), (770, 738), (795, 742), (820, 746)])}


def across(c, v, a, w, b, many=24):
    """Places where a line drawn in view v and the same line drawn in view w meet: their real depth, whatever the clay does there."""
    def dense(q):
        q = np.array(q, float)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        return np.stack([np.interp(np.linspace(0, t[-1], many), t, q[:, k]) for k in (0, 1)], 1)
    (e, r), (o, s) = (CAM[x].ray(full(x, dense(q))) for x, q in ((v, a), (w, b)))
    out = []
    for i, d in enumerate(r):
        n = np.cross(d, s)
        gap = np.abs(n @ (o - e)) / np.linalg.norm(n, axis=1) + np.where(np.abs(np.arange(many) - i) > .4 * many, 9, 0)
        j = np.argmin(gap)
        if gap[j] < .1:
            t = np.linalg.lstsq(np.stack([d, -s[j]], 1), o - e, rcond=None)[0]
            out.append((e + d * t[0] + o + s[j] * t[1]) / 2)
    return np.array(out)


def bare_cheek(c):
    """The head's field before anything folds, on the grid of `c`."""
    b = block(c.step)
    skull(b)
    return b.f


def duct(v):
    """The duct as an outline: round its middle line, its two edges a little uneven."""
    p, wide = (np.array(q, float) for q in DUCT[v])
    e = np.linspace(0, 1, 60)
    k = np.linspace(0, 1, len(p))
    p, wide = PchipInterpolator(k, p)(e), PchipInterpolator(k, wide)(e) / 2
    way = np.gradient(p, axis=0)
    out = np.stack([-way[:, 1], way[:, 0]], 1) / np.linalg.norm(way, axis=1, keepdims=True)
    hand = lambda a, b: (1 + .04 * np.sin(a * e + b) + .03 * np.sin(2.3 * a * e + 2 * b))[:, None] * wide[:, None] * out
    return np.vstack([p + hand(13, .4), (p - hand(17, 1.9))[::-1]])


def eye(c, bare, v, deep, proud, deeper, soft=1., near=None, high=None):
    """One eye as heights over the `bare` cheek (the field before anything folds): a ball that stands out of it, the cut only over it, under the brow,
    and in front of it, from there the duct. Behind and below the ball meets the cheek softly."""
    trench, ball = (full(v, q[v]) for q in (TRENCH, BALL))
    tear = full(v, duct(v))
    ball = gaussian_filter1d(PchipInterpolator(np.arange(len(ball) + 1), np.vstack([ball, ball[:1]]))(np.linspace(0, len(ball), 120, endpoint=False)), 8, axis=0, mode='wrap')     # an almond, not the corner
    if near is None:
        now, c.f = c.f, bare
        near = c.hit(*CAM[v].ray(np.vstack([trench, ball])))[0]
        c.f = now
    box, g = c.region(near.min(0) - 1.6, near.max(0) + 1.6)
    px, z = CAM[v].project(g.reshape(-1, 3))
    mm = -np.asarray(z).ravel() / CAM[v].f

    def inside(q):                                           # mm inside an outline, across the sight line
        n = len(q)
        o = PchipInterpolator(np.arange(n + 1), np.vstack([q, q[:1]]))(np.linspace(0, n, 800, endpoint=False))
        return (cKDTree(o).query(px, workers=-1)[0] * mm * np.where(Shape(o).contains_points(px), 1, -1)).reshape(g.shape[:3])

    one, b = mm.reshape(g.shape[:3]), bare[box]
    top = b if high is None else high[box]                   # the ball stands where the head was before its side turned: there the front photo shows its tip
    t, e, d = inside(trench), inside(ball), inside(tear)
    c0 = ball.mean(0)
    ahead = np.sign(tear[30, 0] - c0[0])
    long, up = np.ptp(ball, axis=0) / 2
    far = ((px - c0) / (long, up)).reshape(*one.shape, 2)
    back = np.clip((1.1 - far[..., 1]) / 2., 0, 1)
    top = gaussian_filter(top, .9 / c.step)                  # an even bed under the ball: the skull's ledge drew a facet on it
    b, top = (q + SEAT[v] * back * back * (3 - 2 * back) for q in (b, top))
    open_ = np.clip(.42 - far[..., 1] + .8 * ahead * far[..., 0], 0, 1)                                 # 1 over the ball and before it, 0 behind and below
    open_ = open_ * open_ * (3 - 2 * open_)
    round_ = lambda s, r: np.sqrt(1 - (1 - np.clip(s / r, 0, 1)) ** 2)
    now = gaussian_filter(c.f[box], .12 / c.step)
    bed = BED / deep * round_(np.maximum(t, e + MOAT), .16)    # on the cheek's side a narrow cut with a crisp rim, corner to corner: the almond lies free all round
    a, n = np.maximum(round_(t, .4) * open_, bed), deeper * round_(d, .3)
    a, n = (np.minimum(s, q - .02) for q, s in ((np.maximum(t, e + MOAT), b + deep * a), (d, now + n)))                       # the duct goes into the skin as it now is; both are one cut, its floors run into each other
    c.cut((box, np.clip(-np.maximum(a, n) - np.maximum(.5 - np.abs(a - n), 0) ** 2 / 2, -BAND, BAND)), .1 * soft)
    q = np.vstack([ball, ball[:1]]) - c0
    way = np.arctan2(q[:-1, 1], q[:-1, 0])
    off = px - c0
    u = np.hypot(*off.T) / np.interp(np.arctan2(off[:, 1], off[:, 0]), np.sort(way), np.hypot(*q[:-1].T)[np.argsort(way)], period=2 * np.pi)
    along = (ball[np.hypot(*(ball - c0).T).argmax()] - c0) / np.hypot(*(ball - c0).T).max()                          # the almond's own length
    at_ = off - (np.array(full(v, [DENT[v]]))[0] - c0)
    r2 = ((at_ @ along) / DENT_SIZE[0]) ** 2 + ((at_ @ (-along[1], along[0])) / DENT_SIZE[1]) ** 2
    dent = DENT_SIZE[2] * np.clip(1 - r2, 0, 1).reshape(one.shape) ** 1.5
    sunk = BED + max(deep - BED, 0) * open_                                                                        # the ball: one dome, from the cut's floor or from just under the cheek
    dome = (sunk + proud) * (1 - np.clip(u, 0, 1).reshape(one.shape) ** 2) ** FLAT - sunk - dent
    lid = LID * np.cos(np.clip((e - .17) / .17, -1, 1) * np.pi / 2) ** 2 * np.clip(-far[..., 1] * 1.6 - .1, 0, 1)    # its upper lid: a soft fold along the top
    c.add((box, np.clip(np.maximum(-e, top - gaussian_filter(dome + lid, .05 / c.step)), -BAND, BAND)), .26 * soft)


def face(c):
    for v, px in BOSS.items():
        (p,), (n,) = at(c, v, [px])
        q = at(c, v, [BALL[v][0], BALL[v][len(BALL[v]) // 2]])[0]
        c.swell(p, (1.9, 1.), q[0] - q[1], n, .38)
    for k, (v, back, side, front, tail) in VALLEY.items():
        real = across(c, v, side, 'F', front)
        deep = -map_coordinates(c.f, ((real - c.lo) / c.step).T, order=1)
        a, b = at(c, v, back)[0], at(c, 'F', tail)[0]
        p = np.vstack([a, c.onto(real)[0], b])
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        e = np.linspace(0, t[-1], 70)
        said = np.interp(t / t[-1], [q[0] for q in FOLD], [q[1] for q in FOLD])
        said[len(a) + 3:-len(b)] = np.maximum(deep, .3)[3:]
        said = HOLLOW * np.tanh(said / HOLLOW)               # a gentle hollow: the dark in the photo is the duct's, not the fold's
        p = gaussian_filter1d(np.stack([np.interp(e, t, q) for q in p.T], 1), 2, axis=0, mode='nearest')
        p, n = c.onto(p)
        n = gaussian_filter1d(n, 4, axis=0, mode='nearest')
        out = np.cross(np.gradient(p, axis=0), n)
        out *= np.sign((out @ [k, -1, 0]).sum()) / np.linalg.norm(out, axis=1, keepdims=True)
        deep = gaussian_filter1d(np.interp(e, t, said), 3, mode='nearest')
        roll, wide = (np.interp(e / e[-1], [q[0] for q in FOLD], [q[i] for q in FOLD]) for i in (2, 3))
        rim = run(np.vstack([at(c, v, BROW[k][0])[0], at(c, 'F', BROW[k][1])[0]]), np.ones((len(BROW[k][0]) + len(BROW[k][1]), 3)), 80, 2)[0]
        floor = c.onto(p)[0] - n * deep[:, None]
        stop = np.searchsorted(e, t[-len(b) - 1])
        c.crease(p, out, deep, np.interp(np.arange(len(e)), [0, stop, len(e)], [.3, .3, .8]), wide, 1.)
        rim = np.vstack([rim, floor[-1]])                    # it dies out where the two lines meet, on the way to the muzzle
        far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rim, axis=0), axis=1))]
        rim = np.stack([np.interp(np.linspace(0, far[-1], 90), far, q) for q in rim.T], 1)
        c.cut(c.plane(rim, floor, (k, -.8, .6), .1), .1)
        c.iron(rim[40::3], 1.3, .28)                         # crisp over the eye only: from the brow's corner down the nose the edge rounds off
        c.iron(rim[56::3], 1.5, .3)
        c.iron(floor[-1], 1.5, .4)
        c.iron((floor[stop] + 2 * floor[-1]) / 3, 1.1, .25)
        before = np.searchsorted(e, t[len(a)])               # in front of the eye there is one soft step: fold, rim and the flat between them melt into the cheek
        corner, end = CALM[v]
        c.iron(np.vstack([floor[before:], rim[44:], at(c, v, corner)[0]]), 3., .75)
        c.iron(at(c, v, end)[0], 1.9, .45)                   # and the brow over the eye out to its far end: the cut below it is the line there


# the side of the face before and under each eye, three lines drawn in the profile and in the front photo: the brow's outline down to the lid's corner (R only: a mount hides
# the other; the photo runs 432, 429, 426, 424, 423 px: drawn past it, because neighbours pull each other back) with the lid's lower edge, the duct's far edge, its lower
# rim. Where the two sight lines meet is the real depth; our skin stood .4 to .8 mm outside it, so the face turned sideways where it should look forward
SIDE = {'R': [([(768, 727), (755, 738), (783, 750), (740, 757), (770, 765), (800, 770), (820, 772), (838, 779), (846, 792), (849, 803)], [(436, 690), (434, 706), (430, 718), (422, 730), (418, 737), (420, 744), (437, 757), (460, 772), (480, 788), (497, 801), (501, 806)]),
              ([(893, 802), (890, 825), (888, 842), (896, 860), (906, 876)], [(522, 806), (525, 825), (528, 842), (531, 862), (533, 885)]),
              ([(822, 848), (840, 857), (860, 867), (885, 882)], [(480, 824), (492, 838), (505, 850), (517, 862), (522, 872), (528, 890)])],
        'L': [([(520, 781), (500, 792), (490, 803), (484, 818), (482, 835)], [(950, 750), (940, 768), (932, 784), (924, 797), (915, 808), (906, 818)]),
              ([(480, 850), (465, 860), (450, 872), (435, 890)], [(903, 822), (899, 832), (890, 842), (883, 858), (877, 872), (873, 888)]),
              ([(499, 868), (480, 884), (460, 897)], [(912, 836), (902, 848), (893, 860), (885, 872), (880, 882)])]}
NEAR = 1.5                                                               # mm: how far round these lines the skin goes with them


def turn(c):
    """How far the skin moves across the head to lie on SIDE: mm along x for every (y, z) of the grid, one sheet per side. Nothing moves in the profiles."""
    sheets = {}
    y, z = (c.lo[i] + c.step * np.arange(c.f.shape[i]) for i in (1, 2))
    for v, lines in SIDE.items():
        where, move = [], []
        for a, b in lines:
            b = np.array(b, float)
            skin = at(c, v, a)[0]
            e, r = CAM[v].ray(full(v, np.array(a, float)))
            for p, d in zip(skin, r):
                w = p + d * np.linspace(-2, 2, 801)[:, None]
                u = CAM['F'].project(w)[0]
                line = full('F', b)
                k = np.argmin(np.abs(u[:, 0] - np.interp(u[:, 1], line[:, 1], line[:, 0])))
                where.append(p[1:]), move.append(w[k, 0] - p[0])
        where, move = np.array(where), np.array(move)
        print('side', v, 'moves mm', np.round(move, 2).tolist())
        Y, Z = np.meshgrid(y, z, indexing='ij')
        d = np.linalg.norm(np.stack([Y, Z], -1)[:, :, None] - where, axis=-1)
        near = 1 / (d * d + .2) ** 2                                      # a long tail: with a short one the sheet broke off 2 mm away, a step across the cheek
        m = (near * move).sum(-1) / near.sum(-1)
        fade = np.clip(1 - (d.min(-1) - .2) / (2 * NEAR), 0, 1)
        sheets[v] = gaussian_filter(m * fade * fade * (3 - 2 * fade), .25 / c.step).astype(np.float32)
    return sheets


def turned(c, f, sheets):
    """The field `f` with each side's skin moved across by its sheet; the middle of the head stays."""
    out = f.copy()
    for v, m in sheets.items():
        k = EYE[v][0]
        rows = np.flatnonzero(np.abs(m).max(1) > 1e-3)
        cols = np.flatnonzero(np.abs(m).max(0) > 1e-3)
        r, s = slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)
        x = c.lo[0] + c.step * np.arange(f.shape[0])
        part = np.flatnonzero(k * x > 1.)
        w = np.clip((k * x[part] - 2.) / 2., 0, 1)
        w = (w * w * (3 - 2 * w))[:, None, None]
        i, j, l = np.meshgrid(part.astype(np.float32), np.arange(r.start, r.stop), np.arange(s.start, s.stop), indexing='ij')
        steep = np.hypot(1, np.hypot(*np.gradient(m[r, s], c.step)))      # leaning skin: the field counts mm square to it
        out[part[0]:part[-1] + 1, r, s] = map_coordinates(f, (i - w * m[r, s] / c.step, j, l), order=3, mode='nearest') / steep ** w
    return np.clip(out, -BAND, BAND).astype(np.float32)


def eyes(c):
    """Both eyes, last in the face; `detail.py` cuts them once more on its own fine grid."""
    bare = bare_cheek(c)
    side = turn(c)
    c.f = turned(c, c.f, side)
    for v, (_, *deep) in EYE.items():
        eye(c, turned(c, bare, side), v, *deep, high=bare)


# from each nostril a channel runs down and in to a V: the pad between them stands proud, its flanks fall into the channels. Front photo, outer top to
# inner end; the open pits at their tops from the two profiles; the one mouth line from corner to corner.
CHANNEL = {1: [(828, 1168), (818, 1198), (802, 1230), (781, 1258), (758, 1280), (738, 1296), (727, 1304)], -1: [(590, 1182), (593, 1207), (606, 1236), (630, 1264), (660, 1282), (686, 1295), (703, 1304)]}
PIT = {1: ('L', (88, 1152)), -1: ('R', (1189, 1130))}                       # the round head of the comma
MOUTH = [('L', [(130, 1254), (106, 1271)]), ('F', [(780, 1337), (742, 1345), (705, 1348), (668, 1343), (642, 1333)]), ('R', [(1202, 1246), (1186, 1239), (1170, 1231)])]


def run(p, n, many=60, even=3):
    """A line through places on the skin, evenly laid out, with its outward directions."""
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    e = np.linspace(0, t[-1], many)
    p, n = (gaussian_filter1d(np.stack([np.interp(e, t, q[:, j]) for j in range(3)], 1), even, axis=0, mode='nearest') for q in (p, n))
    return p, n / np.linalg.norm(n, axis=1, keepdims=True), e / e[-1]


def muzzle(c):
    p = np.array([(-2.8, -13.6, 11.4), (-2.42, -14.3, 11.7), (-1.9, -14.89, 11.91), (-1.11, -15.42, 12.18)])        # the lip below the left nostril stands fuller: three-quarter outline
    c.add(c.strip(p + (.28, .12, -.12), (0, .5, 1), [.3, .55, .62, .62], [.3, .55, .62, .62]), .5)
    c.iron((.4, -15.2, 11.2), 4.4, .5)                       # the bare end of the skull closes in folds of its own: even it before any form is laid
    p, n = at(c, 'F', [(704, 1080), (705, 1122), (707, 1175), (708, 1225), (709, 1270)])
    before = c.f.copy()
    c.add(c.strip(p - n * np.array([1.5, 1.3, 1.03, .66, .2])[:, None], n, [.6, 1.4, 2.1, 1.5, .4], [.03, .2, .46, .36, .1]), 1.)     # the pad: lit on top, then a firm turn to its front
    y = c.lo[1] + c.step * np.arange(c.f.shape[1])
    w = np.clip((y + 12.4) / 2.6, 0, 1)[None, :, None]        # it rises out of the bridge without a line: its rise is evened, not the skin; the turn at its front stays firm
    w = w * w * (3 - 2 * w)
    rise = c.f - before
    c.f = (c.f + w * (gaussian_filter(rise, .8 / c.step) - rise)).astype(np.float32)
    lip = run(*at(c, 'F', [(778, 1344), (745, 1353), (705, 1356), (668, 1353), (640, 1344)]))
    c.add(c.strip((lip[0] - lip[1] * .5)[::6], lip[1][::6], [.3, .5, .65, .7, .7, .7, .7, .65, .5, .3], [.3, .5, .6, .62, .62, .62, .62, .6, .5, .3]), .5)     # a full lower lip
    c.iron(at(c, 'R', [(1190, 1160), (1200, 1174), (1210, 1188), (1216, 1202)])[0], 1.5, .45)          # between left nostril and mouth the lip's end leaves small facets
    for k, px in CHANNEL.items():
        p, n, t = run(*at(c, 'F', px))
        out = np.cross(np.gradient(p, axis=0), n)
        out *= np.sign((out @ [k, 0, -.3]).sum()) / np.linalg.norm(out, axis=1, keepdims=True)
        deep = np.interp(t, [0, .3, .6, .8, .94, 1], [.24, .36, .28, .08, 0, 0]) * (1 if k > 0 else .6)      # the three-quarter outline holds the -x wing fuller
        c.crease(p, out, deep, np.interp(t, [0, 1], [1., .8]), np.interp(t, [0, 1], [2.6, 1.6]) * (1 if k > 0 else .7))
        a, b = at(c, 'F', px[1:]), at(c, PIT[k][0], [PIT[k][1]])          # one comma: a round head, a narrow tail with round walls
        p, n, t = run(np.vstack([b[0], a[0]]), np.vstack([b[1], a[1]]), 60, 3)
        c.cut(c.strip(p[::4], n[::4], np.interp(t[::4], [0, .1, .32, .7, 1], [.44, .54, .25, .15, .07]), np.interp(t[::4], [0, .1, .32, .7, 1], [.8, 1.08, .52, .3, .1])), .14)
    for k, px in ((1, (833, 1232)), (-1, (588, 1238))):      # the wings outside the nostrils stand full
        (p,), (n,) = at(c, 'F', [px])
        c.swell(p, (1.4, .95), (-.4 * k, -1, 0), n, .2)
    for v, px in (('L', (124, 1146)), ('R', (1157, 1126))):  # and the edge round the comma's head, behind and above it
        (p,), (n,) = at(c, v, [px])
        c.swell(p, (1.2, .6), (0, 1, .25), n, .24)
    c.iron(at(c, 'F', [(706, 1303), (715, 1303), (724, 1303)])[0], .7, .16)             # the two slots all but meet in a V; the short line under it is cut on the fine grid
    for v, px in (('L', (106, 1100)), ('R', (1186, 1088))):  # a small swelling over each nostril: the bridge steps into the pad there
        (p,), (n,) = at(c, v, [px])
        c.swell(p, (1.5, 1.), (0, -.5, .86), n, .17)
    for k, px in ((-1, (636, 1186)), (1, (786, 1190))):      # and the pad's own shoulders beside them
        (p,), (n,) = at(c, 'F', [px])
        c.swell(p, (1., .5), (-.35 * k, -1, 0), n, .09)
    p, n, t = run(*map(np.vstack, zip(*(at(c, v, px) for v, px in MOUTH))), 90, 5)
    share = [0, .08, .2, .8, .92, 1]                         # the lip line: one cut from corner to corner, deepest at the corners
    c.cut(c.strip(p[::4], n[::4], np.interp(t[::4], share, [.07, .15, .13, .13, .15, .07]), np.interp(t[::4], share, [.08, .2, .13, .13, .2, .08])), .1)
    # the tab under the chin: a flat plate slanting down and back, wider where it grows out of the chin
    side = place.on('L', [(140, 1318), (160, 1350), (186, 1375), (208, 1387), (236, 1389), (262, 1376), (284, 1356), (302, 1332), (300, 1290), (220, 1275), (150, 1290)], 0, .7)[:, 1:]
    x = place.on('F', [(662, 1386), (756, 1386)], 2, side[3, 1])[:, 0]
    wider = lambda y: .45 * np.clip((y - side[3, 0]) / 1.4, 0, 1.3) ** 1.5
    c.add(c.plate(side, lambda y, z, inside: (x[0] + .12 - wider(y) - .05 * np.sin(5 * y), x[1] - .1 + wider(y) + .05 * np.sin(4 * y + z)), .5), .6)
    for q in at(c, 'L', [(236, 1331), (262, 1334)])[0]:
        c.iron(q, 1.3, .4)


# ears: across the front photo (px): top and bottom edge there, front and back edge in the profile; then the mouth of the bowl in the front photo, its upper edge
# under the roll from the head outwards, and its other side: the end wall at the head and the lower rim out to the tip
EARS = {'+': ('L', 945, [(890, 745, 838, 765, 875), (960, 733, 844, 758, 890), (1040, 723, 878, 750, 912), (1100, 723, 893, 750, 935), (1150, 733, 902, 765, 942), (1200, 736, 908, 785, 938), (1250, 748, 897, 800, 918), (1300, 756, 877, 806, 894), (1335, 765, 853, 810, 886), (1382, 783, 830, 820, 874)],
              [(1096, 792), (1120, 781), (1165, 775), (1220, 781), (1270, 794), (1315, 811), (1350, 826)],
              [(1096, 792), (1104, 815), (1117, 843), (1128, 868), (1150, 889), (1200, 897), (1250, 886), (1300, 863), (1330, 843), (1350, 826)]),
        '-': ('R', 890, [(500, 752, 832, 625, 525), (430, 746, 836, 628, 508), (395, 740, 840, 632, 492), (340, 726, 857, 632, 480), (300, 719, 885, 622, 468), (250, 714, 900, 612, 468), (200, 710, 898, 598, 474), (150, 715, 886, 588, 490), (100, 722, 869, 582, 502), (50, 740, 834, 578, 513), (-4, 768, 802, 570, 526)],
              [(327, 797), (292, 779), (240, 769), (180, 765), (130, 769), (85, 778), (38, 792)],
              [(327, 797), (318, 822), (307, 848), (293, 872), (262, 889), (215, 893), (158, 886), (107, 865), (66, 836), (38, 792)])}


SHUT = {'+': ([(1150, 773), (1195, 774), (1240, 782), (1290, 799), (1330, 814), (1352, 822)], [(1190, 893), (1245, 883), (1295, 861), (1325, 843), (1343, 829)]),
        '-': ([(245, 766), (205, 763), (155, 763), (105, 771), (65, 782), (38, 789)], [(215, 889), (160, 882), (110, 861), (72, 834), (47, 802)])}          # the outer part of the mouth: along the roll, along the lower lip
LIP = {'+': [(1084, 782), (1096, 812), (1109, 843), (1120, 870)], '-': [(340, 789), (328, 822), (316, 850), (302, 876)]}
FACETS = {'+': [((1365, 804), 0, (1, .02, 0)), ((1358, 833), 0, (.88, -.48, 0))],
          '-': [((23, 762), 0, (-.75, .65, 0)), ((15.5, 786), 0, (-1, 0, 0)), ((22, 804), 0, (-.88, -.48, 0))]}          # the tips are small blunt nubs, filed off softly: a pixel of the front photo, mm before the ear's middle, which way the face looks


def openings(c):
    """The two small openings beside the head have no corner tighter than half a millimetre."""
    for px, z, half, ball, fade in (((975, 708), -6., 1.9, .55, .5), ((385, 700), -5., 2.2, .85, .9)):
        c.weld(place.on('F', [px], 2, z)[0], (half, 1.7, 2.4), ball, fade)


def solder(c):
    """Where the goldsmith's solder shows full: between hood and left horn."""
    c.add(c.strip([(-2.0, 5.5, -2.0), (-3.4, 5.5, -2.9), (-4.9, 4.9, -3.9)], (0, 1, 0), .8, .8), .5)
    c.weld(at(c, 'F', [(608, 518)])[0][0] + (0, 0, .3), (1.4, 1.5, 1.5), .9, .6)          # and no pocket between it and the foot


def calm(c):
    """The thread the left horn's solder leaves on the forehead, evened away along its whole length."""
    for q in at(c, 'F', [(444, 623), (450, 611), (460, 599), (471, 588), (484, 579), (498, 571), (511, 563), (523, 553), (533, 545)])[0]:
        c.iron(q, 1.1, .28)
    c.iron(at(c, 'F', [(545, 517), (563, 514), (581, 510), (597, 504)])[0], 1.1, .4)         # and no web between the cobra's foot and that horn
    c.iron((4.85, -3.4, -5.6), 1.2, .4)                      # a nick behind the right temple, where the ear's neck meets the head
    c.iron(at(c, 'Q', [(1172, 1112)])[0][0], .9, .35)        # a nib at the pinhole over the right ear
    c.weld((-11.3, -.1, -4.6), (1.5, .8, 1.), .8, .5)        # a slit of .3 mm between left ear and solder: no casting keeps it open
    c.iron((-9.8, .55, -4.5), 1.6, .4)                       # where solder and ear meet in the left gap
    c.iron(at(c, 'L', [(592, 612), (594, 630), (597, 648), (600, 664)])[0], 2., .5)         # the right brow runs on into the horn: a kink there broke the light in two
    for px, r, blur in (((716, 745), 1.7, .14), ((707, 741), 1.3, .22), ((698, 738), 1., .35)):       # the left brow's crease thins out behind the eye, no hook
        c.iron(at(c, 'R', [px])[0][0], r, blur)
    c.iron(at(c, 'F', [(1117, 878)])[0][0], .9, .3)          # the end of the right bowl's inner edge
    c.weld(at(c, 'F', [(1105, 697)])[0][0], (3., 1.1, 1.6), 1.3, .7)           # the lumps in the gap over the right ear: filled between, not worn down, the web is thin



def ears(c):
    """A solid round cone out of the side of the head, cut off blunt; its front is one bowl, deepest right under the roll, steep at the head, running out to a lower rim."""
    c.add(c.egg((4.35, -1.2, -6.5), (2.0, 1.65, 1.6), (1, 0, 0), (0, 1, 0)), 1.)          # GUESSED: the temple behind the wire, full enough to leave only a pinhole
    # behind and under the ears solder and gold close the gap to the horn, one full block; only next to the head it stays open
    c.iron((5., -1.8, -6.), 2.3, .5)
    for web, fillet in (([(12.2, 1.2, -7.0), (12.5, -1, -7.0), (12.1, -3.7, -7.0)], [(8.6, .5, -5.3), (10, .6, -5.7), (11.9, .8, -6.4)]),
                      ([(-12.7, 1.2, -5.3), (-12.6, -1, -5.4), (-11.4, -3.9, -5.0)], [(-9.35, .95, -5.0), (-10.4, 1.05, -5.1), (-12.0, 1.1, -5.4)])):
        c.add(c.strip(web, (1, 0, 0), [.5, 1.3, 1.0], [.4, 1.1, .9]), .6)
        c.add(c.strip(fillet, (0, 1, 0), [.5, .7, 1.0], [1.3, 1.3, 1.2], 2.6), .5)
    for px in ((1040, 703), (1162, 712)):                    # the fillet's ends make no lumps in the gap over the ear
        c.iron(at(c, 'F', [px])[0][0], 1.6, .45)
    c.add(c.strip([(10.05, -3.2, -4.7), (10.0, -4.45, -4.35), (10.0, -5.6, -4.0)], (0, 0, 1), .65, .65), .6)     # the right neck's inner edge: one place in front photo and three-quarter
    for px, z in (([(1036, 925), (1020, 941), (1004, 955), (988, 972)], -5.0), ([(1233, 922), (1226, 942), (1217, 968), (1207, 1000)], -7.0)):     # both edges of the right horn under the ear, as the front photo has them
        p = place.on('F', px, 2, z)
        d = np.gradient(p, axis=0)
        side = np.stack([-d[:, 1], d[:, 0], d[:, 2] * 0], 1) / np.linalg.norm(d, axis=1, keepdims=True)
        side *= np.sign((side @ [1 if z > -6 else -1, 0, 0]).sum())
        c.add(c.strip(p + side * np.array([.85, .85, .9, 1.35])[:, None], (0, 0, 1), [.5, .8, .75, .5], [.5, .8, .75, .5]), .8)
    for k, (v, row, rows, upper, lower) in EARS.items():
        line, half, deep = [], [], []
        for x, top, low, front, back in rows:
            z = -4.
            for _ in range(3):
                a = place.on('F', [(x, top), (x, low)], 2, z)
                e = place.on(v, [(front, row), (back, row)], 0, a[0, 0])[:, 2]
                z = e.mean()
            line.append([a[0, 0], a[:, 1].mean(), z]), half.append(np.ptp(a[:, 1]) / 2), deep.append(np.ptp(e) / 2)
        line, half, deep = map(np.array, (line, half, deep))
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        f = np.linspace(0, t[-1], 400)
        line, half, deep = (gaussian_filter1d(PchipInterpolator(t, q)(f), 14, axis=0, mode='nearest') for q in (line, half, deep))
        d = np.gradient(line, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        lean = np.array([0, 1., -.17 if k == '-' else 0])             # the left ear's lower edge stands forward: right profile and three-quarter
        x = np.clip((np.abs(line[:, 0]) - 6.5) / 5, 0, 1)
        line[:, 2] += (.12 if k == '-' else 0) * x * x * (3 - 2 * x)          # a soft ramp: a sharp one drew two rings round the stalk
        up = lean - d * (d @ lean)[:, None]
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        w = np.linspace(0, 2 * np.pi, 96, endpoint=False)
        reach = np.hypot(half[:, None] * np.cos(w), deep[:, None] * np.sin(w))
        ear = c.swept(line, up, np.cross(d, up), reach, end=.45)
        x = np.abs(c.lo[0] + c.step * np.arange(c.f.shape[0])[ear[0][0]])
        x = np.clip((x - 5.5) / 3.6, 0, 1)
        c.add(ear, (1.2 - .85 * x * x * (3 - 2 * x))[:, None, None])        # the root flares out of the head, without a kink: that drew a ring round the stalk
        c.weld((11.7, -4.9, -5.2) if k == '+' else (-11.6, -4.9, -4.4), (3.1, 2.4, 2.8), 1.4)
        c.weld((12.9, -1.8, -7.4) if k == '+' else (-12.9, -1.8, -7.0), (2.2, 3.4, 1.6), 1.3, 1.3)          # and on up behind the ear, so that it ends nowhere on the bare horn
        c.iron((13., -2.4, -7.4) if k == '+' else (-13.2, -2.4, -5.8), 2.8, .4)
        c.iron((11.3, -5.7, -4.3) if k == '+' else (-11.4, -5.8, -4.3), 3., .45)
        if k == '+':
            for px, z in (((1003, 968), -5.), ((1216, 975), -7.)):       # no step where the neck's edges run out on the horn
                c.iron(place.on('F', [px], 2, z)[0], 2.4, .6)
            c.iron((13.2, -4.23, -7.26), 2.6, .5)
        p, n, t = run(*at(c, 'F', LIP[k]), 40, 2)
        ends = p
        c.add(c.strip((p - n * .02)[::3], n[::3], np.interp(t[::3], [0, .3, .8, 1], [.3, .36, .3, .15]), np.interp(t[::3], [0, .3, .7, 1], [.05, .1, .04, .01])), .3)      # the bowl's inner end: a plain edge, no fin, and the bowl is cut right along it
        roll, lip = (run(*at(c, 'F', q), 40, 2) for q in SHUT[k])
        p, n, t = lip
        away = np.interp(t, [0, .35, .75, 1], [.02, .36, .5, .15] if k == '+' else [.02, .32, .38, .15])          # the outer third closes: the lower wall leans back ...
        c.cut(c.strip((p + [0, .1, 0] + np.array([0, 0, 1]) * (.8 - away)[:, None])[::3], (0, 0, 1), np.interp(t[::3], [0, .6, 1], [.7, .6, .3]), .8), .15)
        c.bowl(CAM['F'], full('F', upper), full('F', lower), .62, .06, .2)
        p, n, t = roll
        c.add(c.strip((p + np.stack([t * 0, np.interp(t, [0, .5, 1], [.15, .32, .25]), np.interp(t, [0, .25, .5, 1], [-1.2, -.35, -.08, -.14] if k == '+' else [-1.4, -.75, -.3, -.14])], 1))[::3], (0, 0, 1), np.interp(t[::3], [0, .5, 1], [.15 if k == '+' else .4, .6, .45]), np.interp(t[::3], [0, .3, .5, .85, 1], [.08 if k == '+' else .3, .45, .58, .5 if k == '+' else .55, .3 if k == '+' else .4])), .8 if k == '+' else .35)          # ... and the roll comes forward over the mouth
        if k == '+':                                        # the roll is the ear's own edge, no cord laid on it: the groove behind it is evened out
            c.iron(run(*at(c, 'Q', [(1270, 1180), (1340, 1174), (1405, 1172), (1475, 1184), (1555, 1218), (1600, 1244)]), 60, 3)[0], 1.5, .5)
        c.iron(ends[3:], .75, .17)                           # the bowl's inner corner is a rounded edge, no blade
        if k == '+':
            c.iron(ends[6:], 1.3, .3)                        # and here it runs out into the stem
        for px, z, n in FACETS[k]:
            c.facet(place.on('F', [px], 2, line[-1][2] + z)[0], n, -.02, soft=.25)


# where each horn starts: its border on the skull, read in the front photo and in its profile (they agree within .24 mm)
START = {'+': [(3.8, 5.5, -.2), (4.5, 4.9, -.1), (5.2, 4.1, .5), (6.0, 3.05, .78), (6.6, 2.1, .4), (6.83, 1.3, -.7)],
         '-': [(-3.9, 5.9, .4), (-4.35, 4.96, .56), (-5.24, 4.33, 1.04), (-6.35, 3.6, 1.16), (-6.88, 2.8, .9), (-6.97, 2.1, .2)]}


TIP = {'+': 0, '-': 0}                                                  # mm the fitted line runs past the end
ROOTS_JOIN = {'+': 76, '-': 100}                                            # station of horns.json where roots.json hands over


def course(sign):
    """One horn's own frame at 1800 places from the skull to the tip: line, its two directions across and the one along, mm from the start, the section by
    its tangents, the plain face's two edges (ridge, inner), how much of the face is there (0..1), the place it begins."""
    arm = {k: np.array(q) for k, q in json.loads((HERE / 'arms.json').read_text())[sign].items()}      # the whole horn, its lower arm fitted again (arms.py)
    p, n1, w, less = arm['line'], arm['n1'], arm['w'], np.concatenate([arm['pare'], np.cos(arm['way']), np.sin(arm['way'])]).T
    root = [np.array(k) for k in json.loads((HERE / 'roots.json').read_text())[sign]]        # the first part again, one even curve out of the skull (roots.py)
    m = len(root[0]) - len(p) + ROOTS_JOIN[sign] + 1              # as many places up to the join
    k = ROOTS_JOIN[sign] + 1
    ease = lambda q, end: np.vstack([q[:k], q[k:k + 14] + (end - q[k]) * np.linspace(1, 0, 14)[:, None] ** 2, q[k + 14:]])       # no step where the two meet
    p, n1, w = ease(p, root[0][m - 1]), ease(n1, root[2][m - 1]), ease(w, np.array([root[4], root[4], root[5], root[5]])[:, m - 1])
    p, n1, w, less = (np.concatenate([r[:m], q[ROOTS_JOIN[sign] + 1:]]) for r, q in ((root[0], p), (root[2], n1), (np.stack([root[4], root[4], root[5], root[5]], 1), w), (np.tile(less[ROOTS_JOIN[sign]], (m, 1)), less)))
    e = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    f = np.linspace(0, e[-1], 1800)
    long = f
    fine = lambda q: gaussian_filter1d(np.stack([np.interp(long, e, r) for r in q.T], 1), 24, axis=0, mode='nearest')[:len(f)]
    line, n1 = fine(p), fine(n1)
    f_end = f[-1] - TIP[sign]                                # cut square there
    k = f <= f_end
    line, n1, f = line[k], n1[k], f[k]
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    n1 -= d * (n1 * d).sum(1, keepdims=True)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    n2 = np.cross(d, n1)
    w = np.stack([np.interp(f, e, np.minimum(np.hypot(q, .3), 3.8)) for q in w.T], 1)
    calm = np.clip((f - f[-1] + 27) / 5, 0, 1)[:, None]         # the free arm is one fair tube, narrower to its end
    w = w * (1 - calm) + gaussian_filter1d(w, 75, axis=0, mode='nearest') * calm
    w *= np.interp(f[-1] - f, [0, 1.2, 3.5], [.82, .94, 1])[:, None]
    if sign == '-':                                          # the left tip ends blunt: lower and less far forward than the fitted line
        line = line + np.clip((f - f[-1] + 4) / 4, 0, 1)[:, None] ** 2 * np.array([-.12, -.12, -.15])
    # the section by its tangents: an oval of four half widths ...
    t = np.linspace(0, 2 * np.pi, 144, endpoint=False)
    C, S = np.cos(t), np.sin(t)
    oval = lambda C, S: np.hypot(np.where(C > 0, w[:, :1], w[:, 1:2]) * C, np.where(S > 0, w[:, 2:3], w[:, 3:4]) * S)
    reach = oval(C, S)
    less = gaussian_filter1d(fine(less), 60, axis=0, mode='nearest')                                       # squarer on the outside than an oval, as much as the photos ask
    less[:, 0] += np.interp(f[-1] - f, [0, 1.5, 3.5, 6, 9], [.85, .72, .42, .15, 0]) * (sign == '+')
    for k in (0, 1):
        reach = reach - less[:, k:k + 1] * np.exp(-(np.arccos(np.clip(less[:, k + 2:k + 3] * C + less[:, k + 4:k + 5] * S, -1, 1)) / .5) ** 2)
    # and full near its end: the left one on its upper edge (right profile), the right one on its outer underside, where a shallow hollow lay
    out, full_ = ((0, 1., 0), ([0, 1.5, 3, 5.5], [.5, .55, .4, 0])) if sign == '-' else ((.8, -.6, 0), ([0, 1.2, 3, 5.5], [.12, .26, .16, 0]))
    out = np.array(out) - d * (d @ np.array(out))[:, None]
    out = np.stack([(out * n1).sum(1), (out * n2).sum(1)], 1)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    way = out[:, :1] * C + out[:, 1:] * S
    reach = reach + gaussian_filter1d(np.interp(f[-1] - f, *full_), 30, mode='nearest')[:, None] * np.exp(-(np.arccos(np.clip(way, -1, 1)) / .7) ** 2)
    # ... and along the lower arm a full round corner below on the inside, where only the front photo sees it, at the tip: out to the edges the photos show
    flat = lambda v: np.stack([(v * n1).sum(1), (v * n2).sum(1)], 1)
    ways = [flat(np.array(v, float)) for v in ((-1 if sign == '+' else 1, 0, 0), (0, -1, 0))]
    ways = [q / np.linalg.norm(q, axis=1, keepdims=True) for q in ways]
    far = np.stack([oval(q[:, :1], q[:, 1:])[:, 0] for q in ways], 1)
    round_ = np.interp(f, [f[-1] - 6, f[-1]], [1.1, .95])
    middle = np.linalg.solve(np.stack(ways, 1), (far - round_[:, None] - np.stack([np.interp(f[-1] - f, [0, 3, 7], [.55, .3, .05] if sign == '+' else [.3, .1, .05]), np.interp(f[-1] - f, [0, 4], [.1, .05])], 1))[..., None])[..., 0]
    ahead = np.where(f > f[-1] - 27, line[:, 2], -9)          # the root lies as far forward as the arm
    here = np.interp(ahead, [-4, 0, 3], [0, .6, 1])[:, None]
    reach = reach + here * np.maximum(middle[:, :1] * C + middle[:, 1:] * S + round_[:, None] - reach, 0)
    # the plain top face between the ridge, where the ribs end, and the inner edge: a smooth band beside the ridge, then a shallow hollow
    edge = [fine(np.vstack([np.repeat(q[:1], len(p) - len(q), 0), q])) for q in (arm['ridge'], arm['inner'])]
    apart = np.linalg.norm(edge[0] - edge[1], axis=1)
    j = np.flatnonzero((apart < .7) & (f < f[-1] - 5))[-1] + 1          # above this place the two lines run together and give no direction: the plane keeps the one it has here
    for q in edge:
        o = q[j] - line[j]
        q[:j] = line[:j] + n1[:j] * (o @ n1[j]) + n2[:j] * (o @ n2[j])
    start = f[j] - 8.
    there = np.interp(f, [start, start + 8.5], [0, 1])
    return line, n1, n2, d, f, reach, edge, there, j


def horn(c, sign):
    line, n1, n2, d, f, reach, edge, there, j = course(sign)
    step = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    deep = lambda s, mm: .22 + .16 * step(mm / 1.2) * np.clip(1 - s, 0, 1) ** .8
    form = c.swept(line, n1, n2, reach, (*edge, there, deep), end=.8, run_out=4.5)
    form = c.soften(form, line[-1] - d[-1] * .8, 4.2 if sign == '+' else 3.2, .6 if sign == '+' else .4)            # the tip is one round end: no edge of the section runs over it
    form = c.soften(form, (edge[0][j] + edge[1][j]) / 2, 4., .35)       # and the plain face begins without a shoulder
    k = np.flatnonzero(f > f[-1] - 15)[::60]
    form = c.soften(form, line[k] - np.array([0, .3, 1]) * 1.5, 1.9, .5)            # its back, which no photo shows, is one plain round
    border = np.array(START[sign], float)
    border = CubicSpline(np.arange(6), border)(np.linspace(0, 5, 60))
    c.add(c.behind(form, border, d[np.linalg.norm(line - border.mean(0), axis=1).argmin()], 2.), .35)
    border = border[::10]
    for q in c.onto(border)[0]:
        c.iron(q, 1.5, .4)                           # no wall where the horn begins
    for q in c.onto(border[[0, 0, -1, -1]])[0]:
        c.iron(q, 2., .5)                            # and no spur at its two corners
    if sign == '+':
        for q in at(c, 'Q', [(918, 856), (930, 846), (945, 842)])[0]:
            c.iron(q, 1.7, .25)                      # its upper outline rises from the solder without a nick
    end = line[-1] + d[-1] * np.arange(-2, 2.5, .02)[:, None]                         # the tip is filed blunt: a small flat with a soft rim
    end = end[np.searchsorted(map_coordinates(c.f, ((end - c.lo) / c.step).T, order=1), 0)]
    c.facet(end, d[-1], .2, soft=.1)
    c.score(c.onto(border)[0], .12, .13)                 # skull and horn part at a fine line


# the hole: its axis (y, z) at x -2.7 and at x .8 and its radius, fitted to the see-through opening in both profiles (miss .03 median, .18 worst)
HOLE = (5.404, -10.089), (5.571, -10.244), 1.882
# cobra and ring are one body: its outline in the side view (y, z), read from both profiles
FRONT = [(3.8, .95), (4.4, .95), (4.8, .93), (5.1, .86), (5.35, .77), (5.62, .62), (5.88, .47), (6.19, .28), (6.62, .05), (7.18, -.45), (7.75, -1.14), (8.5, -2.2), (9.25, -3.52), (10, -5.0), (10.75, -6.42), (11.5, -7.42), (12.25, -7.85), (13.05, -7.47), (13.95, -6.85), (14.9, -6.4), (15.6, -6.6)]
BACK = [(16.0, -7.6), (15.7, -9.2), (15.0, -10.55), (13.95, -10.55), (13.2, -10.45), (12.65, -10.4), (12.15, -10.38), (11.85, -10.75), (11.84, -11.6),
        # the rim: both profiles' edge, their mean, one fair curve
        (11.76, -12.62), (11.35, -13.88), (10.65, -15.03), (9.62, -15.91), (8.42, -16.53), (7.13, -16.92), (5.79, -17.07), (4.44, -16.93), (3.16, -16.48), (2.0, -15.78), (.98, -14.88), (.08, -13.82), (-.68, -12.64),
        (-1.24, -11.35), (-1.55, -9.9), (-1.2, -8.2), (0, -6), (1.8, -2.5), (2.6, .5)]
# the hood from the front: y, middle, half width
HOOD = [(4, 0, 1.6), (5.4, -.03, 1.62), (6.06, -.05, 1.74), (6.6, -.1, 1.8), (7.7, -.24, 2.08), (8.8, -.5, 2.98), (9.6, -.65, 3.55), (10.5, -.76, 3.64), (11.2, -.77, 3.2), (11.9, -.76, 2.76), (13.1, -.64, 2.84), (14.2, -.68, 2.92), (15.4, -.7, 2.78), (15.8, -.7, 2.45), (16.6, -.75, 1.8)]


def ring(c):
    def faces(y, z, inside):
        neck = 1 / (1 + np.exp(-(y - 12.1) / .5))
        web = 1 / (1 + np.exp(-(z + 7.4) / .7))              # thinner under the cobra
        turn = (.45 * np.clip(1 - inside / 1.2, 0, 1) ** 2 + .6 * np.clip(1 - inside / 3.4, 0, 1) ** 2) * (1 - web)             # a cushion, no plate: fullest round the hole, rolling over to the rim
        back = 1.75 * np.clip(1 - inside / 4.2, 0, 1) ** 2 / (1 + np.exp((z + 9.5) / .8))       # on +x the rim leans in towards the back edge
        lo, hi = -2.8 + .9 * web + turn, .9 - .5 * web - np.maximum(turn, back)
        middle, half = (np.interp(y, [h[0] for h in HOOD], [h[k] for h in HOOD]) for k in (1, 2))
        lo, hi = lo * (1 - neck) + (middle - 1.0) * neck, hi * (1 - neck) + (middle + .9) * neck
        behind = np.clip(np.interp(y, *zip(*FRONT)) - z, 0, None)
        sag = np.interp(y, [5.8, 7, 9, 11, 12.5, 14], [.12, .3, .55, .55, .35, .3])      # the hood is a shallow arc: its middle stands before its edges
        dip = .25 * neck * np.exp(-((behind - 1.9) / .8) ** 2) * np.clip((15.2 - y) / .8, 0, 1)      # the stem under the disc is hollowed at both sides
        lo, hi = lo + dip, hi - dip
        t = np.clip(1 - np.maximum(behind - sag - .32, 0) / (4.2 - 2. * neck), 0, 1) ** 1.8         # full width at the hood's edge, flowing back into the web
        throat = .45 * np.clip(1 - behind / 1.3, 0, 1) ** 2 * np.clip((y - 12.2) / .7, 0, 1)        # round at the front of the neck
        throat = np.maximum(throat, half * (1 - np.sqrt(np.clip((behind + .02) / sag, 0, 1))))
        return lo + (middle - half - lo) * t + throat, hi + (middle + half - hi) * t - throat
    body = c.plate(FRONT + BACK, faces, .12)
    body = body[0], gaussian_filter(body[1], .19 / c.step)            # the thin edge of the hood runs clean over the grid
    y = c.lo[1] + c.step * np.arange(c.f.shape[1])[body[0][1]]
    c.add(body, np.interp(y, [6, 8], [.1, .3])[None, :, None])
    c.iron((-.7, 12.1, -7.7), 2., .35)                       # the throat turns into the hood in one roll
    c.weld((-.95, -1.4, -10.2), (2.6, 1.6, 2.4), 1.2)         # the loop runs into the nape in a fillet


def hole(c):
    a, b = np.array([-2.7, *HOLE[0]]), np.array([.8, *HOLE[1]])
    c.cut(c.strip([a - (b - a), b + (b - a)], (0, 1, 0), HOLE[2], HOLE[2]), .6)


# the disc: an egg whose outline touches the sight lines of all four photos (checks/kit/egg_fit.py: miss .04 to .07 mm)
DISC = (-.79, 17.11, -10.42), (1.86, 1.98, 2.54), (0, -.52, .85)
# two raised cords down the hood, the ladder of rungs between them comes with the detail
CORDS = [[(630, 296), (637, 340), (646, 390), (655, 440), (659, 468), (661, 486), (663, 503), (665, 517)], [(712, 296), (717, 340), (723, 390), (728, 440), (730, 466), (731, 484), (732, 502), (733, 517)]]




def cobra(c):
    for px in CORDS:
        p, n, _ = run(*at(c, 'F', px), 40, 2)
        k = np.r_[0:37:4, 39]
        c.add(c.strip((p + n * .02)[k], n[k], .2, [.02, .08, .14] + [.17] * 6 + [.13, .03]), .12)
    # head: a blunt block over the throat, its flat underside running down into the hood
    c.add(c.strip([(-.74, 16.02, -6.6), (-.74, 16.05, -7.8), (-.76, 15.75, -9.0), (-.78, 15.5, -9.8)], (0, 1, .1), [1.22, 1.6, 1.72, 1.5], [.72, .9, 1.1, 1.15], 2.6), .3)
    c.add(c.egg((-.7, 16.18, -6.68), (1.5, .84, .9), (1, 0, 0), (0, 1, 0)), .95)                    # snout: a cap as broad as the neck
    top = place.on('L', [(1052, 82), (1070, 86), (1091, 88), (1112, 84)], 0, -.75)              # snout and disc are joined by a smooth saddle
    c.add(c.strip(top - (0, .55, 0), (0, 1, .1), [1., 1.25, 1.35, 1.4], .55), .35)
    # disc: seated on a short collar, a tight crease all round
    m, half, up = DISC
    c.add(c.strip([(-.76, 16.0, -8.9), (-.78, 16.45, -9.7)], (0, .85, .52), [1.5, 1.56], [1.15, 1.5], 2.), .9)
    c.add(c.egg((-.79, 17.13, -10.12), (1.8, 1.98, 1.98), (1, 0, 0), up), .03)       # both profiles hold it fuller towards the head than one egg is
    c.add(c.egg(m, half, (1, 0, 0), up), .4)
    c.weld((-.76, 14.7, -9.4), (2.2, 1.1, 1.5), .9)
    for v, px, x in (('L', (1140, 212), .9), ('R', (247, 250), -2.4)):       # no box under the disc: the head's corners run into the stem
        c.iron(place.on(v, [px], 0, x)[0], 1.9, .5)
    # eyes: a flat almond set into the side of the head, a ring cut in it, a bead in the ring
    for k, eye in ((1, (.88, 15.93, -8.36)), (-1, (-2.36, 15.89, -8.12))):
        eye, side = np.array(eye), np.array([k, 0, 0.])
        c.add(c.egg(eye, (1.05, .88, .46), (0, .3, 1), side), .4)
        c.cut(c.egg(eye + side * .5 + (0, -.1, .16), (.8, .66, .36), (0, .5, 1), side), .1)      # the socket: deep below and in front, gone at the back
        c.add(c.egg(eye + side * .2 + (0, .03, -.05), (.6, .5, .4), (0, .42, 1), side), .1)
        c.add(c.egg(eye + side * .42 + (0, .1, .16), (.3, .24, .24), (0, 1, .4), side), .14)          # a chaser's bead is no ball
        c.add(c.strip([eye + (k * .38, a, b) for a, b in ((.1, -1.05), (.42, -.6), (.58, 0.), (.5, .5), (.24, .95))], side, [.12, .2, .26, .2, .1], [.01, .08, .14, .1, .01]), .22)        # the lid lies soft over the socket's top
        a = np.linspace(0, 2 * np.pi, 15)[:, None]
        c.add(c.strip(eye + side * .34 + np.cos(a) * np.array([0, .3, 1]) * .93 + np.sin(a) * np.array([0, 1, -.3]) * .74, side, .13, .06), .16)      # and a rim runs right round it


# the cobra's face, cut last with the edge of a tool. View, line, half its width along it, how deep: the crack between snout and eye, the end of the slot under
# the eye behind the hood's cord; and the mouth, right round under the snout
CUTS = [('L', [(1034, 118), (1038, 130), (1042, 144), (1046, 160), (1051, 180)], [.03, .13, .19, .16, .03], [.02, .3, .48, .4, .04]),
        ('L', [(1097, 199), (1104, 216), (1112, 234), (1126, 247)], [.05, .17, .2, .06], [.05, .4, .42, .05]),
        ('R', [(334, 156), (330, 172), (325, 192), (316, 224)], [.03, .15, .17, .03], [.02, .36, .42, .05]),
        ('R', [(302, 208), (288, 219), (272, 228), (262, 236)], [.1, .22, .26, .12], [.2, .65, .75, .25])]
MOUTH_LINE = [(596, 174), (612, 164), (632, 158), (662, 162), (692, 158), (714, 166), (733, 178)]


def cobra_face(c):
    p, n, t = run(*at(c, 'F', MOUTH_LINE), 60, 2)
    c.cut(c.strip(p[::4], n[::4], np.interp(t[::4], [0, .12, .88, 1], [.05, .14, .14, .05]), np.interp(t[::4], [0, .12, .5, .88, 1], [.03, .15, .03, .15, .03])), .14)
    for v, px, wide, deep in CUTS:
        p, n = at(c, v, px)
        c.cut(c.strip(p, n, wide, deep), .06)


FOOT = [(629, 498), (629, 514), (632, 525), (642, 528), (668, 530), (700, 531), (730, 529), (746, 526), (753, 519), (754, 498)]


def foot(c):
    """The cobra's lower end is cut off thick and lies over the brow: a clear end face, a dark line under it."""
    c.iron(run(*at(c, 'F', [(520, 556), (610, 554), (685, 555), (760, 554), (830, 555)]), 40, 1)[0], 1.5, .45)         # the forehead rolls over softly to the band behind it: no edge from horn to horn
    o = full('F', FOOT)
    p = c.hit(*CAM['F'].ray(o), some=True)[0]
    box, g = c.region(p.min(0) - 1.2, p.max(0) + 1.2)
    px, z = CAM['F'].project(g.reshape(-1, 3))
    mm = -np.asarray(z).ravel() / CAM['F'].f
    inside = (cKDTree(np.array(run(np.c_[o, o[:, 0] * 0], np.ones((len(o), 3)), 400, .1)[0])[:, :2]).query(px)[0] * mm * np.where(Shape(o).contains_points(px), 1, -1)).reshape(g.shape[:3])
    row = (px[:, 1] - _AT['F'][1]).reshape(g.shape[:3])
    a = c.f[box]
    o = np.argsort(p[:, 1])
    near = np.interp(g[..., 1], p[o, 1], p[o, 2]) - .3 - g[..., 2]         # only the front skin
    c.add((box, np.clip(np.maximum.reduce([-inside, a - .4 * np.clip((row - 484) / 24, 0, 1) + .02, near]), -BAND, BAND)), .1)
    q, n = at(c, 'F', [(x, y + 5) for x, y in FOOT[2:7]])
    c.cut(c.strip(q, n, .16, .16), .1)


def edges(c):
    """The hood's edge climbs as a cord to the eye; its foot is a thick round lip on the forehead."""
    for v, px in (('L', [(1058, 280), (1050, 250), (1040, 215), (1030, 182), (1030, 150)]), ('R', [(312, 320), (322, 285), (333, 245), (334, 215), (328, 190)])):
        for q in run(*at(c, v, px), 14, 1)[0]:
            c.iron(q, 1.1, .2)                      # the cord is the one edge there
    for v, px in (('L', [(1086, 318), (1092, 288), (1089, 250), (1072, 214), (1054, 188), (1040, 160), (1030, 128)]), ('R', [(301, 330), (293, 300), (292, 272), (298, 242), (311, 210), (325, 178), (332, 152)])):
        p, n, t = run(*at(c, v, px), 40, 3)
        c.add(c.strip((p + n * .02)[::3], n[::3], np.interp(t[::3], [0, .3, 1], [.08, .19, .1]), np.interp(t[::3], [0, .3, 1], [.02, .19, .04])), .2)
    p, n, t = run(*at(c, 'F', [(609, 526), (645, 530), (685, 531), (722, 529), (749, 524)]), 40, 3)
    c.add(c.strip((p - n * .22)[::3], n[::3], .4, np.interp(t[::3], [0, .15, .85, 1], [.26, .42, .42, .26])), .3)
    y = np.arange(5.4, 12, .25)
    middle, half = (np.interp(y, [h[0] for h in HOOD], [h[k] for h in HOOD]) for k in (1, 2))
    z = np.interp(y, *zip(*FRONT)) - np.interp(y, [5.8, 7, 9, 11, 12.5, 14], [.12, .3, .55, .55, .35, .3]) - .15
    for k in (1, -1):
        for q in np.stack([middle + k * half, y, z], 1):
            c.iron(q, .8, .1)                        # the hood's thin edge without the grid's teeth
    cobra_face(c)


def block(step=.1):
    return Clay((-19.2, -18.8, -18.4), (19.2, 21., 14.2), step)


STAGES = [('skull', skull), ('face', face), ('eyes', eyes), ('muzzle', muzzle), ('ring', ring), ('cobra', cobra), ('foot', foot), ('edges', edges), ('horn+', partial(horn, sign='+')), ('horn-', partial(horn, sign='-')),
          ('ears', ears), ('solder', solder), ('openings', openings), ('calm', calm), ('hole', hole)]


def build(step=.1):
    c = block(step)
    for _, f in STAGES:
        f(c)
    return c
