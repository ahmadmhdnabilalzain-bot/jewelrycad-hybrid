"""Stage 4: the fine detail, one layer laid on a finished form. It reads the form's own skin, so it can be laid again when the form has moved.

    PYTHONPATH=. python detail.py FORM.npy OUT.npy [step]       FORM: a kept `form.build(.1).f`

All relief is a round cut or a round rib, a squared cosine across its line, sized by what gold casting keeps (knowledge pool): a cut at least .3 mm wide,
never deeper than half its width. Lines of the horn ribs: ribs.json, read from the four photos unrolled on the horn's skin. GUESSED: the horns' back faces.
"""
import json
import sys

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, spline_filter
from scipy.spatial import cKDTree

import form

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


def relief(c, skin, p, high, wide, reach=.6, where=None):
    """Lines of places on the skin (a list), raised (+) or cut (-) by `high` mm at the middle, running out round over `wide` mm to each side: one value per place. `where(places on the skin)`: how much is laid there, 0..1."""
    each = p, high, wide
    p, wide = np.vstack(p), np.concatenate(wide)
    cut = c.region(p.min(0) - reach - wide.max(), p.max(0) + reach + wide.max())[0]
    f = c.f[cut]
    g = np.argwhere(np.abs(f) < reach)
    start, tree = [k.start for k in cut], cKDTree(p)
    keep = np.isfinite(tree.query((g + start) * c.step + c.lo, distance_upper_bound=float(np.hypot(wide.max(), reach) + .1), workers=-1)[0])
    g = g[keep]
    q = (g + start) * c.step + c.lo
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
    most = np.zeros(len(g))
    for p, high, wide in zip(*each):                         # line by line, the strongest counts: the nearest one alone leaves a step where two lines run together
        k = np.flatnonzero(((foot > p.min(0) - wide.max()) & (foot < p.max(0) + wide.max())).all(1))
        far, i = cKDTree(p).query(foot[k], workers=-1)
        a = high[i] * np.cos(np.clip(far / wide[i], 0, 1) * np.pi / 2) ** 2
        most[k] = np.where(np.abs(a) > np.abs(most[k]), a, most[k])
    if where is not None:
        most *= where(foot)
    f[tuple(g.T)] -= (fade * clear * most).astype(np.float32)


def dense(p, *more, step=.02):
    """A line through places filled up to one every `step` mm, with values along it."""
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    e = np.linspace(0, t[-1], max(int(t[-1] / step), 4))
    return [np.stack([np.interp(e, t, k) for k in p.T], 1), *(np.interp(e, t, np.broadcast_to(m, len(t))) for m in more), e]


RIB = .18                       # mm deep where the pitch is .6 or more; the worn original keeps .03 to .1 on its outline, the pool asks .15 of an engraved cut


def lines(c, sign):
    """The horn's grooves as places on the skin: [groove, angle, xyz], how much of a groove is there (0..1), mm to the next groove."""
    r = json.loads((form.HERE / 'ribs.json').read_text())[sign]
    line, n1, n2, d, f, reach, edge, there, _ = form.course(sign)
    u = np.arange(r['u'][0], r['u'][-1] + 1, 1.)
    s = np.array([np.interp(u, r['u'], k) for k in r['at']])
    s = gaussian_filter1d(s, 5, axis=1, mode='nearest')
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
    on = on * (.8 + .2 * np.clip(outer, -1, 1))              # deepest on the outer curve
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
    face = np.clip((-near - .02) / .3, 0, 1)
    face = np.where(top & (near < wide + .6) | ~top, np.where(top, face, 1), np.clip((near - wide - .6) / .5, 0, 1))
    on = on * face * np.clip((.2 - own) / .15, 0, 1)
    on = gaussian_filter1d(on, 5, axis=1)
    n = len(s)
    on *= np.interp(np.arange(n), [0, 1, n - 4, n - 1], [.8, 1, 1, .4])[:, None]
    apart = np.full(s.shape, 9.)
    for j in range(n - 1):                                   # straight across from one groove to the next
        for a, b in ((j, j + 1), (j + 1, j)):
            apart[a] = np.minimum(apart[a], cKDTree(p[b]).query(p[a])[0])
    return p, on, gaussian_filter1d(apart, 8, axis=1, mode='nearest')


def off_ears(p):
    """0 on the ears' fronts: the horns run so close behind that their grooves would come through the bowls as specks."""
    back = np.where(p[:, 0] < 0, 4.6, 7.)
    return np.clip(-np.minimum(np.minimum(np.abs(p[:, 0]) - 8.5, 2.95 - np.abs(p[:, 1] + 2.35)), p[:, 2] + back) / .3, 0, 1)


def horn_ribs(c, coarse, skin):
    for sign in '+-':
        p, on, apart = lines(coarse, sign)
        places, high, wide = [], [], []
        for q, a, b in zip(p, on, apart):
            q, a, b, _ = dense(q, a, b)
            places.append(q), high.append(-RIB * a * np.clip(b / .6, .5, 1)), wide.append(np.clip(.47 * b, .2, .4))
        relief(c, skin, places, high, wide, where=off_ears)


# the ribs in the bowl of each ear, front photo, from the lower rim up under the roll
EAR = {'-': [[(48, 816), (72, 810), (100, 800)], [(70, 837), (100, 827), (138, 795)], [(97, 849), (130, 833), (175, 797)], [(119, 862), (160, 844), (208, 800)], [(149, 868), (185, 848), (238, 805)],
             [(179, 879), (215, 858), (268, 812)], [(208, 890), (245, 867), (292, 826)], [(258, 880), (279, 864), (297, 846)]],
       '+': [[(1314, 850), (1280, 838), (1245, 815)], [(1290, 868), (1258, 843), (1222, 806)], [(1264, 883), (1225, 846), (1190, 803)], [(1238, 890), (1198, 850), (1162, 803)], [(1212, 896), (1172, 858), (1138, 812)],
             [(1174, 888), (1148, 862), (1123, 832)]]}

UNDER = .93


def ear_ribs(c, coarse, skin):
    for ribs in EAR.values():
        places, high = [], []
        for px in ribs:
            way = np.linspace(.12, (len(px) - 1) * UNDER, 12)  # the photo loses them in the shadow under the roll: there they run out
            p, _, t = form.run(*form.at(coarse, 'F', np.stack([np.interp(way, np.arange(len(px)), k) for k in np.array(px, float).T], 1)), 60, 3)
            q, h, _ = dense(p, np.interp(t, [0, .15, .55, .95], [.2, 1, .9, 0]))
            places.append(q), high.append(.17 * h)
        relief(c, skin, places, high, [np.full(len(q), .3) for q in places])


# the ladder between the cobra's cords: cuts from cord to cord. The photo counts 17, .42 mm from one to the next along the slanting hood; gold keeps .3 of cut and .3 of rung.
LADDER, RUNG = (300, 492), .6


def ladder(c, coarse, skin):
    y = np.linspace(*LADDER, 200)
    side = [np.interp(y, *np.array(k, float).T[::-1]) for k in form.CORDS]
    p = form.at(coarse, 'F', np.stack([sum(side) / 2, y], 1))[0]
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(gaussian_filter1d(p, 4, axis=0, mode='nearest'), axis=0), axis=1))]
    many = int(t[-1] / RUNG)
    print('ladder', round(t[-1], 2), 'mm,', many, 'cuts')
    places, high = [], []
    for y in np.interp((np.arange(many) + .5) / many * t[-1], t, y):
        a, b = (np.interp(y, *np.array(k, float).T[::-1]) for k in form.CORDS)
        x = np.linspace(a + 9, b - 9, 14)
        q, k = form.at(coarse, 'F', np.stack([x, y - 2 * np.sin(np.linspace(0, np.pi, 14))], 1))
        q = gaussian_filter1d(q, 1, axis=0, mode='nearest')
        q, h, e = dense(q, 1.)
        places.append(q), high.append(np.clip(np.minimum(e, e[-1] - e) / .3 + .15, 0, 1) * -.17)
    relief(c, skin, places, high, [np.full(len(q), RUNG * .47) for q in places])


# the band of hair at the cobra's foot, front photo: short upright strokes, side by side. Our foot ends .4 mm lower than the photo's: the band lies as much lower, under it
BAND, STROKE = [(574, 552), (600, 556), (680, 560), (750, 560), (790, 556)], [12, 12, 12, 12, 12]


def hair_band(c, coarse, skin):
    x, y = np.array(BAND, float).T
    e = np.linspace(x[0], x[-1], 200)
    p = gaussian_filter1d(form.at(coarse, 'F', np.stack([e, np.interp(e, x, y)], 1))[0], 3, axis=0, mode='nearest')
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    many = int(t[-1] / .6)
    places, high = [], []
    for k in np.interp((np.arange(many) + .5) / many * t[-1], t, e):
        q = form.at(coarse, 'F', np.stack([np.full(9, k), np.interp(k, x, y) + np.interp(k, x, STROKE) * np.linspace(1, -1, 9)], 1))[0]
        q, h, far = dense(q, np.array([0, .35, .75, 1, 1, .9, .7, .4, 0]))
        places.append(q), high.append(-.12 * h)
    print('hair band', round(t[-1], 2), 'mm,', many, 'strokes, the last', round(far[-1], 2), 'mm long')
    relief(c, skin, places, high, [np.full(len(q), .27) for q in places])


LAYERS = [horn_ribs, ear_ribs, ladder, hair_band]


def lay(coarse, step=STEP, layers=LAYERS):
    c = finer(coarse, step)
    skin = c.f.copy()
    for f in layers:
        f(c, coarse, skin)
    return c


if __name__ == '__main__':
    coarse = form.block(.1)
    coarse.f = np.load(sys.argv[1])
    np.save(sys.argv[2], lay(coarse, float(sys.argv[3]) if len(sys.argv) > 3 else STEP).f)
