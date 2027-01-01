"""Stage 4: the fine detail, one layer laid on a finished form. It reads the form's own skin, so it can be laid again when the form has moved.

    PYTHONPATH=. python detail.py FORM.npy OUT.npy [step]       FORM: a kept `form.build(.1).f`

All relief is a round cut or a round rib, a squared cosine across its line, sized by what gold casting keeps (knowledge pool): a cut at least .3 mm wide,
never deeper than half its width. Lines of the horn ribs: ribs.json, read from the four photos unrolled on the horn's skin. GUESSED: the horns' back faces.
"""
import json
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, label, map_coordinates, spline_filter
from scipy.spatial import cKDTree

import form
from marks import _AT

BLUR = .07                                                   # mm, the last smoothing of `Clay.mesh`, given to the form before the detail: the cuts keep their depth
STEP = .045                                                  # mm; locks.finish works a coarser grid finer by itself


def finer(c, step=STEP):
    """The same form on a finer grid, already smoothed as `mesh` does (mesh it with blur 0)."""
    n = form.block(step)

    def between(f, k):                                       # cubic between the grid's points, along one axis
        at = np.minimum(np.arange(n.shape[k]) * step / c.step, f.shape[k] - 1)
        i = at.astype(int)
        t = (at - i).astype(np.float32).reshape([-1 if j == k else 1 for j in range(3)])
        a, b, d, e = (np.take(f, np.clip(i + o, 0, f.shape[k] - 1), axis=k) for o in (-1, 0, 1, 2))
        return ((1 - t) ** 3 * a + (3 * t ** 3 - 6 * t ** 2 + 4) * b + (1 + 3 * t + 3 * t ** 2 - 3 * t ** 3) * d + t ** 3 * e) / 6
    f = between(spline_filter(gaussian_filter(c.f, BLUR / c.step), output=np.float32), 0)     # a spline: a cubic whose bend jumps at the grid's points shows them in the polish
    for j in range(0, len(f), 40):                           # in slabs: the whole grid once is 2 GB
        n.f[j:j + 40] = between(between(f[j:j + 40], 1), 2)
    return n


def feet(c, skin, p, room, reach=.6):
    """The grid's points near the places p, each dropped on the skin: (index in c.f, the foot, how much of a relief it takes 0..1, the skin's direction there)."""
    cut = c.region(p.min(0) - reach - room, p.max(0) + reach + room)[0]
    g = np.argwhere(np.abs(skin[cut]) < reach)
    start = np.array([k.start for k in cut])
    keep = np.isfinite(cKDTree(p).query((g + start) * c.step + c.lo, distance_upper_bound=float(np.hypot(room, reach) + .1), workers=-1)[0])
    g = g[keep] + start
    q = g * c.step + c.lo
    foot = q                       # every point is first dropped on the skin: only there is the way to the line even
    near = tuple(slice(max(k.start - 12, 0), k.stop + 12) for k in cut)
    even, start = skin[near], np.array([k.start for k in near])
    slope = [np.gradient(even, axis=k) for k in range(3)]
    clear = 1.
    for _ in range(3):
        at = ((foot - c.lo) / c.step - start).T
        n = np.stack([map_coordinates(s, at, order=1) for s in slope], 1)
        steep = np.linalg.norm(n, axis=1, keepdims=True)
        clear = np.minimum(clear, np.clip((steep[:, 0] / c.step - .5) / .3, 0, 1))     # in a tight corner no way down is the right one
        n /= np.maximum(steep, 1e-6)
        foot = foot - n * np.clip(map_coordinates(even, at, order=1), -reach, reach)[:, None]
    fade = np.clip((reach - np.linalg.norm(q - foot, axis=1)) / .3, 0, 1)            # inside and outside the skin it dies away
    return g, foot, fade * clear, n


def cut(t):
    return np.cos(t * np.pi / 2) ** 2


def cord(t):
    """The valley between two round cords: 1 in its round floor, rising steep and rolling over to 0 on the crest. The floor is as wide as the grid can hold: at .15 it came out as a row of beads."""
    floor = .32
    return .867 * (1 - np.sqrt(np.sin(t * np.pi / 2) ** 2 * (1 - floor ** 2) + floor ** 2)) / (1 - floor)


def relief(c, skin, p, high, wide, where=None, shape=cut):
    """Lines of places on the skin (a list), raised (+) or cut (-) by `high` mm at the middle, running out round over `wide` mm to each side: one value per place. `where(places on the skin)`: how much is laid there, 0..1."""
    g, foot, share, _ = feet(c, skin, np.vstack(p), max(w.max() for w in wide))
    most = np.zeros(len(g))
    for p, high, wide in zip(p, high, wide):                 # line by line, the strongest counts: the nearest one alone leaves a step where two lines run together
        k = np.flatnonzero(((foot > p.min(0) - wide.max()) & (foot < p.max(0) + wide.max())).all(1))
        far, i = cKDTree(p).query(foot[k], workers=-1)
        a = high[i] * shape(np.clip(far / wide[i], 0, 1))
        most[k] = np.where(np.abs(a) > np.abs(most[k]), a, most[k])
    if where is not None:
        most *= where(foot)
    lo = g.min(0)                                            # evened by a part of a cell, as in `painted`
    more = np.zeros(g.max(0) - lo + 1, np.float32)
    more[tuple((g - lo).T)] = share * most
    c.f[tuple(g.T)] -= gaussian_filter(more, .7)[tuple((g - lo).T)]


def painted(c, coarse, skin, box, height, apart=5, even=1.):
    """A height map (mm, + raised) given over the front photo's own pixels: `height(x, y)`. Laid on the places the photo sees inside `box`. For ribs side by side: they touch, and end where the map says."""
    x, y = np.meshgrid(np.arange(box[0], box[2] + 1, apart), np.arange(box[1], box[3] + 1, apart))
    p, n = coarse.hit(*form.CAM['F'].ray(form.full('F', np.stack([x.ravel(), y.ravel()], 1).astype(float))), some=True)
    g, foot, share, way = feet(c, skin, p, .3)
    far, i = cKDTree(p).query(foot, workers=-1)
    share = share * np.clip((.5 - far) / .15, 0, 1) * np.clip(((way * n[i]).sum(1) - .2) / .3, 0, 1)       # not on the back of a thin wall
    x, y = (form.CAM['F'].project(foot)[0] - np.array(_AT['F'][:2])).T
    lo = g.min(0)                                            # the sight lines jump by a part of a cell from place to place: evened by `even` cells, or the finishing beads the steep walls
    more = np.zeros(g.max(0) - lo + 1, np.float32)
    more[tuple((g - lo).T)] = share * height(x, y)
    c.f[tuple(g.T)] -= gaussian_filter(more, even)[tuple((g - lo).T)]


def hand(k, seed, more=1.):
    """A steady hand's unevenness: about 0, another value for every whole k, no kink between them, always the same."""
    v = spline_filter(np.random.default_rng(seed).uniform(-1, 1, 400), output=np.float32)
    k = np.asarray(k, float) + 100
    return more * map_coordinates(v, [k.ravel()], order=3, prefilter=False).reshape(k.shape)


def wave(k):
    """Ribs side by side, one to every whole number: 1 on the crest, 0 in the round valley."""
    return .5 + .5 * np.cos(2 * np.pi * k)


def dense(p, *more, step=.02):
    """A line through places filled up to one every `step` mm, with values along it."""
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    e = np.linspace(0, t[-1], max(int(t[-1] / step), 4))
    return [np.stack([np.interp(e, t, k) for k in p.T], 1), *(np.interp(e, t, np.broadcast_to(m, len(t))) for m in more), e]


UNDER = {'+': 876, '-': 870}     # front photo, row of the first cut under each ear
RIB = .19                       # mm deep where the pitch is .6 or more, never under three quarters of it; the original, worn, keeps .03 to .1 on its outline


def lines(c, sign):
    """The horn's grooves as places on the skin: [groove, angle, xyz], how much of a groove is there (0..1), mm to the next groove."""
    r = json.loads((form.HERE / 'ribs.json').read_text())[sign]
    line, n1, n2, d, f, reach, edge, there, _ = form.course(sign)
    u = np.arange(r['u'][0], r['u'][-1] + 1, 1.)
    s = np.array([np.interp(u, r['u'], k) for k in r['at']])
    s = gaussian_filter1d(s, 5, axis=1, mode='nearest')
    more = np.arange(s[-1].mean() + .6, f[-1] - .35, .6)[:, None]                      # on over the blunt end, as in the photo
    s = np.vstack([s, s[-1] + (more - s[-1].mean())])
    n = np.arange(len(s))[:, None]
    s = s + np.gradient(s, axis=0) * (hand(n, 21 + (sign == '-'), .08) + hand(n * 1. + u / 47, 23, .08))        # cut by hand: neither the way nor the depth quite even
    i = np.interp(s, f, np.arange(len(f)))
    k, w = np.minimum(i.astype(int), len(f) - 2), i - np.minimum(i.astype(int), len(f) - 2)
    read = lambda q: q[k] * (1 - w).reshape(w.shape + (1,) * (q.ndim - 1)) + q[k + 1] * w.reshape(w.shape + (1,) * (q.ndim - 1))     # between the course's places: whole ones make the cuts jump .02 mm, seen as beads
    line_, n1_, n2_ = map(read, (line, n1, n2))
    t = np.radians(r['ref'] + u)
    way = n1_ * np.cos(t)[None, :, None] + n2_ * np.sin(t)[None, :, None]
    at = lambda q: map_coordinates(c.f, ((q - c.lo) / c.step).reshape(-1, 3).T, order=1, mode='nearest').reshape(q.shape[:-1])
    out, done = np.zeros(s.shape), np.zeros(s.shape, bool)
    for q in np.arange(.2, 5.5, .05):                        # from the horn's middle outwards to its skin
        new = ~done & (at(line_ + way * q) > 0)
        out[new], done = q, done | new
    for _ in range(8):
        out -= np.clip(at(line_ + way * out[..., None]), -.05, .05) * .8
    p = line_ + way * out[..., None]
    lo, hi = (np.interp(s, *zip(*[(k[0], k[j]) for k in r['seen']])) for j in (1, 2))
    on = np.clip(np.minimum(u - lo, hi - u) / 28 + 1, 0, 1)  # past what a photo shows they run out
    bend = gaussian_filter1d(np.gradient(gaussian_filter1d(d, 30, axis=0), f, axis=0), 60, axis=0)
    outer = -(way * (bend / np.maximum(np.linalg.norm(bend, axis=1, keepdims=True), .05))[k]).sum(-1)
    under = np.clip(-way[..., 1] * 1.5 - .5, 0, 1) * np.clip((s - f[-1] + 20) / 4, 0, 1)
    on = on * (1 - .1 * np.maximum(np.clip(outer * 1.6 - .6, 0, 1), under)) * (1 + hand(n * 1.3 + u / 60, 25, .1))        # one height all round: the worn original is flatter on its outer curve, a new piece is not
    own = c.swept(line, n1, n2, reach)                       # the horn alone: where solder, ear or skull lie over it there is no groove
    own = map_coordinates(own[1], ((p - c.lo) / c.step - [k.start for k in own[0]]).reshape(-1, 3).T, order=1, mode='nearest').reshape(s.shape)
    ridge, inner = (np.stack([((e - line) * n).sum(1) for n in (n1, n2)], 1) for e in edge)        # the plain face: grooves end at its ridge, the edge stays whole
    over = inner - ridge
    over /= np.maximum(np.linalg.norm(over, axis=1, keepdims=True), 1e-6)
    beside = (np.stack([((p - line_) * n).sum(-1) for n in (n1_, n2_)], -1) - read(ridge))
    near = (beside * read(over)).sum(-1) + np.interp(read(there), [0, .3], [-4, 0])         # mm past the ridge
    up = np.stack([-over[:, 1], over[:, 0]], 1)
    up *= np.sign((up * (ridge + inner)).sum(1, keepdims=True))
    top = (beside * read(up)).sum(-1) > -1.6                    # on the ridge's side of the horn, not under it
    wide = np.linalg.norm(inner - ridge, axis=1)[k]
    face = np.clip((-near - .1) / .24, 0, 1)
    face = np.where(top & (near < wide + .6) | ~top, np.where(top, face, 1), np.clip((near - wide - .6) / .5, 0, 1))
    y = (form.CAM['F'].project(p.reshape(-1, 3))[0][:, 1] - _AT['F'][1]).reshape(s.shape)
    below = np.clip((y - UNDER[sign]) / 4, 0, 1)             # under the ears the cuts go on over the solder, up to close under the rim
    on = on * face * np.clip((.4 + 2.2 * below - own) / .4, 0, 1)
    fade = np.clip((y - UNDER[sign]) / 7, 0, 1)             # in front they grow out of the solder: thin and shallow first, no blunt heads
    on = on * (1 - np.clip(way[..., 2] * 4 + .5, 0, 1) * np.clip((s - f[-1] + 24) / 3, 0, 1) * (1 - fade * fade * (3 - 2 * fade)))
    for groove in on:                                        # no stubs: a piece under 35 degrees long is left out
        part, many = label(groove > .15)
        for k in range(1, many + 1):
            if (part == k).sum() < 35:
                groove[part == k] = 0
    on = gaussian_filter1d(on, 2, axis=1)
    n = len(s)
    on *= np.interp(np.arange(n), [0, 1, n - 3, n - 1], [.9, 1, 1, .7])[:, None]
    apart = np.full(s.shape, 9.)
    for j in range(n - 1):                                   # straight across from one groove to the next
        for a, b in ((j, j + 1), (j + 1, j)):
            apart[a] = np.minimum(apart[a], cKDTree(p[b]).query(p[a])[0])
    apart = gaussian_filter1d(apart, 8, axis=1, mode='nearest')
    on *= np.clip((apart - .24) / .12, 0, 1)                 # where they run together at the root they stop: no hair-thin lines
    k = (there > .35) & (f < f[-1] - 1.2)                    # the raised edge between the ribs and the plain face
    brim = [coarse_onto(c, e[k][::6]) for e in edge]
    return p, on, apart, brim, np.clip(np.minimum(np.interp(f[k][::6], [f[k][0], f[k][0] + 3], [0, 1]), (f[-1] - 1.2 - f[k][::6]) / 1.5), 0, 1)


def coarse_onto(c, p):
    """Places near the skin moved on to it."""
    slope = np.gradient(gaussian_filter(c.f, 1.5))
    at = lambda q, a: map_coordinates(a, ((q - c.lo) / c.step).T, order=1, mode='nearest')
    for _ in range(30):
        n = np.stack([at(p, g) for g in slope], 1)
        p = p - n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6) * np.clip(at(p, c.f), -.1, .1)[:, None]
    return gaussian_filter1d(p, 4, axis=0, mode='nearest')


def off_ears(p):
    """0 on the ears' fronts: the horns run so close behind that their grooves would come through the bowls as specks."""
    back = np.where(p[:, 0] < 0, 4.6, 6.2)
    return np.clip(-np.minimum(np.minimum(np.abs(p[:, 0]) - 8.5, np.minimum(.5 * p[:, 1] + 2.2, .6 - p[:, 1])), p[:, 2] + back) / .3, 0, 1)


# under each ear the horn's own grooves fan out steeply; the front photo has them nearly level, close under the solder. Groove: the place where it comes round on to the front
# (degrees on the horn, as in ribs.json), then its way across the front face, photo pixels
BENT = {'+': {34: (188, [(1186, 957), (1150, 938), (1118, 926), (1082, 917), (1058, 913)]), 35: (192, [(1176, 972), (1145, 954), (1110, 939), (1078, 929), (1054, 926)])},
        '-': {33: (126, [(206, 941), (216, 932)]), 34: (128, [(219, 951), (240, 934), (268, 920), (292, 914), (316, 913)])}}


def bent(coarse, sign, j, p, on, apart):
    """Groove j from its side on to the front face by the photo's line: one line, its depth and its room. It runs out at its end."""
    (at, px), k = BENT[sign][j], 1 if sign == '+' else -1
    side = slice(0, at) if k > 0 else slice(at, None)
    q, a, b = (np.asarray(e[side])[::k] for e in (p, on, apart))
    front = np.array(px, float)
    way = PchipInterpolator(front[:, 0] * -k, front[:, 1])
    e = np.linspace(front[0, 0] * -k, front[-1, 0] * -k, 60)
    f = form.at(coarse, 'F', np.stack([e * -k, way(e)], 1))[0]
    q, n = np.vstack([q, f]), len(q)
    q, b, far = dense(q, np.r_[b, np.full(len(f), .36)])
    a = np.interp(far, np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p[side][::k], f]), axis=0), axis=1))], np.r_[a, np.ones(len(f))])
    return coarse_onto(coarse, gaussian_filter1d(q, 9, axis=0, mode='nearest')), a * np.clip((far[-1] - far) / (.6 if len(px) > 2 else 2.2), 0, 1), b


def horn_ribs(c, coarse, skin):
    for sign in '+-':
        p, on, apart, brim, much = lines(coarse, sign)
        places, high, wide = [], [], []
        for j, (q, a, b) in enumerate(zip(p, on, apart)):
            q, a, b = bent(coarse, sign, j, q, a, b) if j in BENT[sign] else dense(q, a, b)[:3]
            places.append(q), high.append(-RIB * a * np.clip(b / .6, .8, 1)), wide.append(np.clip(.52 * b, .2, .42))          # each cut opens as far as the crest of the next rib: round cords, not flat bands
        relief(c, skin, places, high, wide, where=off_ears, shape=cord)
        for e, high in zip(brim, (.11, .08)):               # the plain face is a channel between two raised edges
            q, h, _ = dense(e, much)
            relief(c, skin, [q], [high * h], [np.full(len(q), .22)])


# the ribs in the bowl of each ear, front photo, from the lower rim up under the roll: guides, the count comes from MANY
EAR = {'-': [[(48, 816), (72, 810), (100, 800)], [(70, 837), (100, 827), (138, 795)], [(97, 849), (130, 833), (175, 797)], [(119, 862), (160, 844), (208, 800)], [(149, 868), (185, 848), (238, 805)],
             [(179, 879), (215, 858), (268, 812)], [(208, 890), (245, 867), (292, 826)], [(243, 893), (274, 872), (304, 842)]],
       '+': [[(1338, 832), (1310, 824), (1275, 808)], [(1314, 850), (1280, 838), (1245, 815)], [(1290, 868), (1258, 843), (1222, 806)], [(1264, 883), (1225, 846), (1190, 803)], [(1238, 890), (1198, 850), (1162, 803)], [(1212, 896), (1172, 858), (1138, 812)],
             [(1174, 888), (1148, 862), (1123, 832)]]}
MANY = {'-': 8, '+': 7}
RIM = {'-': [(30, 806), (60, 838), (100, 863), (150, 885), (200, 897), (250, 899), (300, 890)], '+': [(1100, 878), (1150, 893), (1190, 897), (1245, 887), (1295, 865), (1325, 847), (1358, 818)]}      # the bowl's lower rim: there the ribs end


def ear_ribs(c, coarse, skin):
    for sign, ribs in EAR.items():
        ribs = np.array(ribs, float)
        s = np.linspace(0, 1, 11)
        at = np.stack([(1 - s) * (1 - 2 * s) * ribs[:, None, 0, k] + 4 * s * (1 - s) * ribs[:, None, 1, k] + s * (2 * s - 1) * ribs[:, None, 2, k] for k in (0, 1)], -1).reshape(-1, 2)
        number = np.repeat(np.arange(len(ribs)), len(s)) * (MANY[sign] - 1) / (len(ribs) - 1)
        middle, size = at.mean(0), at.std(0)

        def terms(p):                                        # which rib, and how far along it: one smooth cubic of the photo's x and y, so it runs on past the guides
            x, y = ((p - middle) / size).T
            return np.stack([x ** a * y ** b for a in range(4) for b in range(4 - a)], 1)
        fit = np.linalg.lstsq(terms(at), np.stack([number, np.tile(s, len(ribs))], 1), rcond=None)[0]
        print('ear', sign, 'guides read back to', np.abs(terms(at) @ fit - np.stack([number, np.tile(s, len(ribs))], 1)).max(0).round(2))
        mouth, stalk = np.array(form.SHUT[sign][0], float), np.array(form.LIP[sign], float)
        mouth = mouth[np.argsort(mouth[:, 0])]

        def height(x, y):
            k, along = (terms(np.stack([x, y], 1)) @ fit).T
            k = k + hand(k, 3 if sign == '-' else 4, .1)
            down = np.clip((np.interp(x, *np.array(RIM[sign], float).T) - y - 7) / 18, 0, 1)       # they die out before the rim
            open_ = np.interp(x, *np.array(RIM[sign], float).T) - np.interp(x, *mouth.T)
            roll = np.clip((open_ - 40) / 18, 0, 1) * np.clip((y - np.interp(x, *mouth.T) - 5) / 8, 0, 1)
            end = np.clip((np.interp(y, *stalk.T[::-1]) - x) * (1 if sign == '-' else -1) / (20 if sign == '-' else 24) - .15, 0, 1)
            up = np.clip((1.06 - along) / .34, 0, 1)
            return (.32 if sign == '+' else .28) * (wave(k) - .55) * (1 + hand(k, 5, .15)) * down * roll * end * up ** 1.3
        lo, hi = ribs.reshape(-1, 2).min(0) - 25, ribs.reshape(-1, 2).max(0) + 25
        painted(c, coarse, skin, (*lo, *hi), height, even=2.)


# the ladder between the cobra's cords: fine rungs raised on the breast's own level; they grow out of both cords. The photo counts 17 over the same way
LADDER, RUNGS = (299, 512), 17


def ladder(c, coarse, skin):
    y = np.linspace(*LADDER, 200)
    side = [np.interp(y, *np.array(k, float).T[::-1]) for k in form.CORDS]
    p = form.at(coarse, 'F', np.stack([sum(side) / 2, y], 1))[0]
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(gaussian_filter1d(p, 4, axis=0, mode='nearest'), axis=0), axis=1))]
    print('ladder', round(t[-1], 2), 'mm,', RUNGS, 'rungs,', round(t[-1] / RUNGS, 2), 'mm from one to the next')

    def height(x, v):
        a, b = (np.interp(v, *np.array(k, float).T[::-1]) for k in form.CORDS)
        across = np.clip((x - a) / (b - a), 0, 1)
        k = np.interp(v + 2.2 * np.sin(np.pi * across), y, (.5 * t / t[-1] + .5 * (y - y[0]) / np.ptp(y)) * RUNGS)       # rungs sag a little, as in the photo
        k = np.clip(k + hand(k, 7, .09) + hand(k, 8, .05) * (across - .5) * 2, 0, RUNGS)
        inside = np.clip((np.minimum(x - a, b - x) - 5.5) / 6, 0, 1)
        inside = inside * inside * (3 - 2 * inside)
        off = np.clip(np.abs(k - np.round(k)) / .31, 0, 1)
        bar = (1 - off ** 2) ** 1.2                          # round bars on a flat ground
        raised = .17 * np.clip(.35 + (v - LADDER[0]) / 30, 0, 1) * np.clip((481 - v) / 4, 0, 1)                                       # the first ones faint: no closed frame at the top
        pad = np.sqrt(np.clip(1 - np.abs((v - 494) / 15) ** 2.6, 0, 1))                          # the lowest field is a full cushion, no box
        pad = gaussian_filter(pad, 1.2) * (1 - .35 * np.abs(2 * across - 1) ** 3)
        rail = np.cos(np.clip(np.minimum(np.abs(x - a), np.abs(x - b)) / 6.5, 0, 1) * np.pi / 2) ** 2 * np.clip((v - LADDER[0] - 5) / 16, 0, 1) * np.clip((512 - v) / 26, 0, 1)
        base = .11 * np.cos(np.clip(np.abs(v - 511 - 3 * np.sin(np.pi * across)) / 5, 0, 1) * np.pi / 2) ** 2 * np.clip((np.minimum(x - a, b - x) + 16) / 10, 0, 1)      # the foot's base bar
        return np.maximum(inside * np.maximum(raised * bar * (1 + hand(k, 9, .15)), .24 * pad), .15 * rail) - base      # between two round rails
    painted(c, coarse, skin, (612, LADDER[0] - 8, 756, LADDER[1] + 12), height)


# the band of hair under the cobra's foot, front photo: one row of fine low beads from horn to horn
BAND, STROKE = [(488, 552), (560, 554), (620, 555), (690, 555), (750, 555), (800, 554), (850, 552)], .34      # the step's foot in the front photo; the photo's own strokes stand .17 apart, which does not cast
HAIR, STEP_UP = 19, .15                                          # pixels the strokes rise in the front photo; mm the band stands over the forehead


def hair_band(c, coarse, skin):
    """Short upright strokes that stand on one thin rim; under the rim a straight step down to the forehead. Laid out in the front photo's own pixels."""
    px = dense(np.array(BAND, float), step=2)[0]
    p = form.at(coarse, 'F', px)[0]
    box, g = c.region(p.min(0) - 1.3, p.max(0) + 1.3)
    k = np.argwhere((np.abs(skin[box]) < .4))
    q = g[tuple(k.T)]
    k, q = (a[np.isfinite(cKDTree(p).query(q, distance_upper_bound=1.25, workers=-1)[0])] for a in (k, q))
    u, v = (form.CAM['F'].project(q)[0] - np.array(_AT['F'][:2])).T
    mm = -(q @ form.CAM['F'].R.T + form.CAM['F'].t)[:, 2] / form.CAM['F'].f
    up = np.interp(u, *px.T) - v                             # pixels above the rim's foot
    s = (u - px[0, 0]) * mm / STROKE
    n = int((px[-1, 0] - px[0, 0]) * mm.mean() / STROKE)
    soft = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    i = np.clip(np.floor(s), 0, n).astype(int)
    lean, tall = hand(np.arange(n + 1), 12, .05), hand(np.arange(n + 1), 13, .12)
    stroke = 1 - .85 * np.cos(np.pi * (s % 1 + lean[i] * np.sin(np.pi * (s % 1)))) ** 2
    top = soft((HAIR * (1 + tall[i]) - up) / 9)
    rim = soft((7.5 - up) / 3.5)
    ends = soft(np.minimum(u - px[0, 0], px[-1, 0] - u) / 34)
    high = STEP_UP * np.maximum(stroke * top, rim) * soft((up + 1.5) / 4) * ends          # the step turns over two cells of the grid: steeper, it came out as saw teeth
    c.f[box][tuple(k.T)] -= (high * np.clip((.4 - np.abs(skin[box][tuple(k.T)])) / .15, 0, 1)).astype(np.float32)
    print('hair band', n, 'strokes,', STROKE, 'mm from one to the next')


# where two parts of the piece meet, one thin line (front photo): under each ear on the horn
SEAMS = [[(178, 900), (215, 903), (251, 901), (285, 896), (306, 891)], [(1078, 889), (1118, 893), (1157, 898), (1190, 903), (1212, 908)]]


def seams(c, coarse, skin):
    for px, deep in zip(SEAMS, (.12, .12)):
        p, far = dense(form.run(*form.at(coarse, 'F', px), 60, 3)[0])
        ends = np.clip(np.minimum(far, far[-1] - far) / (.3 * far[-1]), 0, 1)
        box, g = c.region(p.min(0) - .3, p.max(0) + .3)
        d, i = cKDTree(p).query(g.reshape(-1, 3), distance_upper_bound=.16, workers=-1)
        ok = np.isfinite(d)
        cut = np.zeros(len(d), np.float32)
        cut[ok] = deep * (ends * ends * (3 - 2 * ends))[i[ok]] * np.cos(d[ok] / .16 * np.pi / 2) ** 2
        c.f[box] += cut.reshape(g.shape[:3])


def eyes(c, coarse, skin):
    """Both eyes cut once more on the fine grid, edges of .03 mm where the form's grid can only hold .1. Only the difference is laid on, and only where the face's own skin is still the outermost."""
    plain = form.block(coarse.step)
    form.skull(plain)
    bare = plain.f.copy()
    form.face(plain)
    side = form.turn(plain)
    plain.f, high, bare = form.turned(plain, plain.f, side), bare, form.turned(plain, bare, side)
    cut = form.block(coarse.step)
    cut.f = plain.f.copy()
    for v, (_, *deep) in form.EYE.items():
        form.eye(cut, bare, v, *deep, high=high)
    for v, (_, *deep) in form.EYE.items():
        now, plain.f = plain.f, bare
        at = form.at(plain, v, np.vstack([form.TRENCH[v], form.duct(v)]))[0]
        plain.f = now
        box = c.region(at.min(0) - 2., at.max(0) + 2.)[0]
        low = c.lo + np.array([b.start for b in box]) * c.step
        small = type(c)(low, low + c.step, c.step)
        small.shape = np.array([b.stop - b.start for b in box])
        places = np.stack(np.meshgrid(*[(small.lo[i] + np.arange(small.shape[i]) * c.step - coarse.lo[i]) / coarse.step for i in range(3)], indexing='ij'))
        less = tuple(slice(max(int(q.min()) - 8, 0), int(q.max()) + 10) for q in places)
        places -= np.array([b.start for b in less])[:, None, None, None]
        fine = lambda f: map_coordinates(gaussian_filter(f[less], BLUR / coarse.step), places, order=3).astype(np.float32)
        was = fine(cut.f)
        small.f = fine(plain.f)
        form.eye(small, fine(bare), v, *deep, .6, at, fine(high))
        even = gaussian_filter(small.f, .08 / c.step)          # the graver's own radius: slits at the foot of the trench fill, blades too thin to stand go; no other edge dulls
        small.f = np.clip(small.f, even - .03, even + .015)
        own = np.clip((.3 - np.abs(skin[box] - was)) / .15, 0, 1)
        side = np.min([np.minimum(i, n - 1 - i) for i, n in zip(np.indices(own.shape), own.shape)], axis=0) * c.step
        c.f[box] += (gaussian_filter(small.f, .03 / c.step) - was) * own * np.clip(side / .4, 0, 1)


CRUMBS = [(14.43, -4.28, -6.63)]             # a groove's crumb behind the right ear's stalk, past the groove's own end (found by bench.nicks)
LAYERS = [eyes, horn_ribs, ear_ribs, ladder, hair_band, seams]


def lay(coarse, step=STEP, layers=LAYERS):
    c = finer(coarse, step)
    skin = c.f.copy()
    for f in layers:
        f(c, coarse, skin)
    for at in CRUMBS:
        lo = np.round((np.array(at) - c.lo) / step).astype(int)
        box = tuple(slice(i - int(1 / step), i + int(1 / step) + 1) for i in lo)
        far = np.linalg.norm(c.lo + np.stack(np.mgrid[box], -1) * step - at, axis=-1)
        c.f[box] += (skin[box] - c.f[box]) * np.clip((.8 - far) / .35, 0, 1)
    return c


if __name__ == '__main__':
    coarse = form.block(.1)
    coarse.f = np.load(sys.argv[1])
    np.save(sys.argv[2], lay(coarse, float(sys.argv[3]) if len(sys.argv) > 3 else STEP).f)
