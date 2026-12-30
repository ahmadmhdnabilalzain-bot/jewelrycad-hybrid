"""The lower arm of each horn, fitted again on top of horns.py: a section of four half widths, and on it the two lines that bound the plain top face,
the ridge where the ribs end and the inner edge, each read in two or three photos. Writes arms.json.

    ../../.venv/bin/python arms.py
"""
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares

import cams
import horns
import traces

HERE = Path(__file__).parent
FROM, M = {'+': 79, '-': 101}, 9                                              # first station of horns.json that may move; knots from there to the tip
SIDE = {'+': 'L', '-': 'R'}
RIDGE = {'+': {'F': [(1019.5, 1012), (1023, 1031), (1020.5, 1062), (1019, 1082), (1023, 1103), (1029, 1127), (1032, 1151), (1037, 1175), (1048.6, 1199), (1067, 1216)],
               'L': [(545, 1067), (495, 1080), (455, 1097), (410, 1117), (370, 1145), (335, 1157), (290, 1185), (240, 1207), (190, 1226), (160, 1235)],
               'Q': [(1096, 1525), (1070, 1611), (1049, 1679), (1020, 1720), (989, 1778), (958, 1869), (932, 1913), (927, 1960), (929, 1996)]},
         '-': {'F': [(366.5, 988), (378, 1016), (381.6, 1049), (383, 1091), (383, 1132.6), (383, 1179), (380.5, 1225.6), (378, 1263), (373.5, 1293)],
               'R': [(792, 1065), (846, 1092), (896, 1117), (928, 1133), (960, 1154), (997, 1176), (1024, 1197), (1054, 1224), (1076, 1247), (1097, 1274)]}}
INNER = {'+': {'F': [(970, 1031), (963, 1082), (964, 1127), (982, 1151), (999, 1175), (1016, 1202), (1037, 1219)],
               'L': [(577, 1044), (508, 1058), (426, 1083), (335, 1117), (235, 1158), (171, 1190), (148, 1210)],
               'Q': [(1030, 1600), (970, 1700), (900, 1800), (872, 1845), (873, 1897), (872, 1970)]},
         '-': {'F': [(424.7, 1044), (441, 1091), (446.7, 1132.6), (445.6, 1167), (439.8, 1200), (427, 1230), (408.4, 1263), (387.4, 1293)],
               'R': [(755, 1040), (842, 1060), (910, 1090), (978, 1128), (1047, 1170), (1092, 1201), (1133, 1238)]}}


def line(v, q):
    return horns.dense(traces.full(v, q), 14 * (1.107 if v == 'Q' else 1))


def near(q, e):
    """How far (px) each place q of a photo is from the line e."""
    a, b = e[:-1], np.diff(e, axis=0)
    t = np.clip(((q[:, None] - a) * b).sum(-1) / np.maximum((b * b).sum(-1), 1e-9), 0, 1)
    return np.linalg.norm(q[:, None] - a - t[..., None] * b, axis=-1).min(1)


def body(base, x, FROM):
    """Centre line, axes, the four half widths (+n1, -n1, +n2, -n2) and the two lines on the skin."""
    c, d, n1, n2, a, b = base
    x = x.reshape(M, 10)
    e = np.linspace(0, 1, len(c) - FROM)
    s = CubicSpline(np.linspace(0, 1, M), np.vstack([np.zeros((1, 8)), x[1:, :8]]), bc_type=((1, np.zeros(8)), (2, np.zeros(8))))(e)
    s = np.vstack([np.zeros((FROM, 8)), s])
    mark = CubicSpline(np.linspace(0, 1, M), x[:, 8:])(e)
    c = c + s[:, :3]
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    t = s[:, 3:4]
    n1 = np.cos(t) * n1 + np.sin(t) * n2
    n1 = n1 - d * (n1 * d).sum(1, keepdims=True)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    n2 = np.cross(d, n1)
    w = np.stack([a, a, b, b], 1) * np.exp(s[:, 4:8])
    skin = []
    for k in (0, 1):
        o1, o2 = np.cos(mark[:, k]), np.sin(mark[:, k])
        r1, r2 = np.where(o1 > 0, w[FROM:, 0], w[FROM:, 1]), np.where(o2 > 0, w[FROM:, 2], w[FROM:, 3])
        skin.append(c[FROM:] + n1[FROM:] * (o1 * r1)[:, None] + n2[FROM:] * (o2 * r2)[:, None])
    return c, d, n1, n2, w, skin


T = np.linspace(0, 2 * np.pi, 49)


def edges(b, cam):
    """The two lines where sight just touches the arm. Read off the swept skin itself: the arm points at the front camera, there a section's own width will not do."""
    c, d, n1, n2, w, _ = b
    C, S = np.cos(T), np.sin(T)
    skin = c[:, None] + n1[:, None] * (np.where(C > 0, w[:, :1], w[:, 1:2]) * C)[..., None] + n2[:, None] * (np.where(S > 0, w[:, 2:3], w[:, 3:4]) * S)[..., None]
    n = np.cross(np.gradient(skin, axis=0), np.gradient(skin, axis=1))
    n[:, [0, -1]] = np.cross(np.gradient(skin, axis=0)[:, 0], skin[:, 1] - skin[:, -2])[:, None]
    g = (n * (skin - cam.eye)).sum(-1)
    u = np.cross(d, c - cam.eye)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    a, b = g[:, :-1], g[:, 1:]
    q = []
    for up in (True, False):
        turn = (a < 0) & (b >= 0) if up else (a >= 0) & (b < 0)
        ok, k = turn.any(1), turn.argmax(1)
        r = np.arange(len(c))
        t = (a[r, k] / np.where(ok, a[r, k] - b[r, k], 1))[:, None]
        q.append(cam.project(skin[r, k] * (1 - t) + skin[r, k + 1] * t)[0][ok])
    side = [((skin[:, :-1] - c[:, None]) * u[:, None]).sum(-1)[(a < 0) & (b >= 0)].mean() > 0]
    return q if side[0] else q[::-1]


def pare(b, cam, trace, v, FROM):
    """How much the oval still stands outside a photo's edge, place by place, and the direction (angle in the section) it is to be pared from.
    The gold is squarer than an oval where two photos ask for more than a third allows."""
    c, d, n1, n2, w, _ = b
    q = line(v, trace)
    mid = cam[v].project(c)[0]
    e = min(edges(b, cam[v]), key=lambda e: near(q, e).mean())
    along = np.gradient(q, axis=0)
    out = np.stack([along[:, 1], -along[:, 0]], 1) / np.linalg.norm(along, axis=1, keepdims=True)
    out *= np.sign((out * (q - mid[np.linalg.norm(q[:, None] - mid, axis=-1).argmin(1)])).sum(1).mean())       # away from the arm
    k = np.linalg.norm(mid[:, None] - q, axis=-1).argmin(1)                    # the place on the edge beside each station
    at = np.linalg.norm(q[k][:, None] - e, axis=-1).argmin(1)
    gap = np.clip(((e[at] - q[k]) * out[k]).sum(1) / (57. if v == 'Q' else 39.) - (.12 if v == 'Q' else 0), 0, .45)
    gap[:FROM + 3] = 0
    gap = np.convolve(np.pad(gap, 9, mode='edge'), np.hanning(21)[1:-1] / 10, 'valid')
    world = out[k] * [1, -1] @ cam[v].R[:2] if cam[v].R[1, 1] > 0 else out[k] @ cam[v].R[:2]
    return gap, np.arctan2((world * n2).sum(1), (world * n1).sum(1))


def fit(sign, cam, FROM):
    base = horns.body(np.array(json.loads((HERE / 'horns.json').read_text())[sign]))
    c, d, n1, n2, a, b = base
    px = lambda v: 57. if v == 'Q' else 39.
    rims = [(v, s, line(v, traces.HORN[sign][v][s][-1])) for v in traces.HORN[sign] for s in (0, 1) if v == 'F' or s == 0]      # from the side and in three quarters the upper outline is the face's own edge, a corner
    # where along the arm a trace lies: nothing above the first station that moves is asked
    keep = []
    for v, s, q in rims:
        e = edges((c, d, n1, n2, np.stack([a, a, b, b], 1), None), cam[v])
        side = int(near(q, e[1]).mean() < near(q, e[0]).mean())
        i = np.linalg.norm(q[:, None] - cam[v].project(c)[0], axis=-1).argmin(1)
        keep.append((v, s, side, q[i > FROM + 4]))
    marks = [(v, k, line(v, q)) for k, m in enumerate((RIDGE, INNER)) for v, q in m[sign].items()]
    x0 = np.zeros((M, 10))
    grid = np.linspace(-np.pi, np.pi, 73)[:-1]                # start of the two lines: the angles that miss least
    for k in (0, 1):
        best = []
        for g in grid:
            x0[:, 8 + k] = g
            s = body(base, x0, FROM)[5][k]
            best.append(sum(np.minimum(near(q, cam[v].project(s)[0]) / px(v), 3).mean() for v, j, q in marks if j == k))
        x0[:, 8 + k] = grid[int(np.argmin(best))]

    at = np.linspace(FROM, len(c) - 1, M).astype(int)

    def miss(x, whole=False):
        s = body(base, x, FROM)
        r = [near(q, edges(s, cam[v])[side]) / px(v) for v, _, side, q in keep] + [near(q, cam[v].project(s[5][k])[0]) / px(v) for v, k, q in marks]
        if whole:
            return [(v, 'inner' if o else 'outer', g) for (v, o, *_), g in zip(keep, r)] + [(v, ('ridge', 'top edge')[k], g) for (v, k, _), g in zip(marks, r[len(keep):])]
        y = x.reshape(M, 10)
        return np.r_[np.concatenate(r), (np.diff(y, 2, axis=0) * ([.12] * 3 + [.5] + [.4] * 4 + [.3] * 2)).ravel(), (y[:, :8] * ([.03] * 3 + [.15] + [.12] * 4)).ravel(), (y[:, 4] - y[:, 5]) * .3, (y[:, 6] - y[:, 7]) * .3, (np.log(a[at] / b[at]) + y[:, 4:6].mean(1) - y[:, 6:8].mean(1)) * .25]     # as full as the photos allow; the line stays near the middle of the section
    o = least_squares(miss, x0.ravel(), loss='soft_l1', f_scale=.12, max_nfev=35, x_scale='jac')
    return body(base, o.x, FROM), miss(o.x, True)


if __name__ == '__main__':
    cam, out = cams.load(), {}
    with Pool(2) as pool:
        done = dict(zip('+-', pool.starmap(fit, [(k, cam, FROM[k]) for k in '+-'])))
    for sign in '+-':
        b, r = done[sign]
        for v, s, g in r:
            print(sign, v, s, f'median {np.median(g):.2f}  worst {g.max():.2f} mm')
        c, d, n1, n2, w, skin = b
        out[sign] = {k: np.round(q, 4).tolist() for k, q in (('line', c), ('n1', n1), ('w', w), ('ridge', skin[0]), ('inner', skin[1]), *zip(('pare', 'way'), map(np.array, zip(*(pare(b, cam, traces.HORN[sign][v][s][-1], v, FROM[sign]) for v, s in (('F', 0), ('Q', 1)))))))}
        print('pared', np.round(np.array(out[sign]['pare'])[:, FROM[sign]::8], 2).tolist())
        print(np.round(np.c_[c, w][FROM[sign]::12], 2))
    (HERE / 'arms.json').write_text(json.dumps(out))
