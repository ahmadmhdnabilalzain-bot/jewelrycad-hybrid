"""Met 451068: the earring's parts, each as it is cast. mm.

The axis is Z while building, the lowest grain at 0; `TURN` stands it up (+Y up the earring, +Z to the viewer). Angles go round
from the viewer, + to the right. Heights were read on the photo through the fitted camera; what the photo hides repeats the
rhythm of what it shows, with the same unevenness (SEED), and NOTES.md says which."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.interpolate import PchipInterpolator, splev, splprep

M = m3d.Manifold
TURN = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0]], float)
ROUND = 128
SEED = 451068
WALL = dict(standard=.68, light=.62)               # the 21k floor for a wall is 0.62
BAR, DEEP = 1.58, .7                              # a bar's width and depth
DISC, PROUD = .64, .3                              # a disc's thickness, and how much of it stands on the bar
WIRE = 1.0                                         # the hook, drawn


def add(parts) -> M:
    return M.batch_boolean(list(parts), m3d.OpType.Add)


def rev(rows) -> M:
    return M.revolve(m3d.CrossSection([np.asarray(rows, float)]), ROUND)


def at(deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([np.sin(a), -np.cos(a), 0.])


def ball(c, r: float, n: int = 64) -> M:
    return M.sphere(r, n).translate([float(v) for v in c])


def rod(c, d, h: float, r: float, r1: float | None = None, n: int = 64) -> M:
    """A cylinder of height h round `c`, its axis along `d`."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    u = np.cross(d, [0, 0, 1.] if abs(d[2]) < .9 else [1., 0, 0])
    u /= np.linalg.norm(u)
    return M.cylinder(h, r, r if r1 is None else r1, n, True).transform(np.c_[u, np.cross(d, u), d, np.asarray(c, float)])


# ---- hook: drawn wire
LINE = [(-.19, 54.9), (-.19, 55.75), (.1, 56.4), (.83, 56.93), (2.42, 57.43), (3.7, 57.99), (4.97, 59.1), (5.77, 60.76), (6.06, 63.09),
        (5.61, 65.42), (4.33, 67.65), (2.42, 69.31), (-.06, 70.23), (-2.68, 69.58), (-4.75, 67.91), (-6.02, 65.72), (-6.47, 63.54),
        (-6.34, 61.22), (-5.39, 59.37), (-3.31, 57.79)]
SCALE = .988                                       # the readings above and below were taken at 70.85 mm; the order is 70


def hook() -> M:
    t, _ = splprep(np.array(LINE).T, s=.03)
    p = np.array(splev(np.linspace(0, 1, 140), t)).T
    p = np.c_[p[:, 0], 0 * p[:, 0], p[:, 1]]
    return add(M.hull(ball(a, WIRE / SCALE / 2, 32) + ball(b, WIRE / SCALE / 2, 32)) for a, b in zip(p[:-1], p[1:]))


# ---- top: tube, pierced ball, neck
BALL_Z, BALL_R = 46.6, 2.66


def _window(lon: float, lat: float, size: float, up: int) -> M:
    """A three-cornered window through the ball's wall, its point towards the pole `up`."""
    def far(dx, dy, r):
        la, lo = np.radians(lat) + dy / BALL_R, np.radians(lon) + dx / (BALL_R * np.cos(np.radians(lat)))
        return r * np.array([np.cos(la) * np.sin(lo), -np.cos(la) * np.cos(lo), np.sin(la)]) + [0, 0, BALL_Z]
    tri = [(-size / 2, -up * size * .32), (size / 2, -up * size * .32), (0, up * size * .5)]
    return M.hull_points(np.array([far(x, y, r) for r in (1.2, 3.4) for x, y in tri]))


def top() -> M:
    out = ball((0, 0, BALL_Z), BALL_R, ROUND) + rev([(2.3, BALL_Z - .44), (2.72, BALL_Z - .44), (2.72, BALL_Z + .44), (2.3, BALL_Z + .44)])
    out -= ball((0, 0, BALL_Z), BALL_R - .65, 96)
    holes = []
    for i in range(10):
        a = -18 + 36 * i                                                  # the row the photo shows at -52, -18, 20 and 55 degrees
        for up in (1, -1):
            holes += [_window(a, up * 24, .85, up), _window(a + 18, up * 46, .42, up)]    # 0.49 of gold or more between them inside
    out -= add(holes)
    out += add(ball(at(i * 360 / 22) * 2.68 + [0, 0, BALL_Z], .25, 24) for i in range(22))
    out += rev([(0, 48.9), (1.0, 48.9), (1.0, 49.9), (.88, 49.9), (.88, 55.6), (0, 55.6)])
    return out + rev([(.75, 42.6), (1.3, 42.6), (1.3, 44.6), (.75, 44.6)]) - rod((0, 0, 43.5), (0, 0, 1), 3.4, .75)


# ---- cages
UP = dict(low=[0, 33, 72, 126, 180, -129, -78, -38], top=[1, 46, 88, 134, 180, -136, -90, -45], wide=[2.33, 2.0, 2.25, 2.2, 2.25, 2.3, 2.2, 2.25])
LOW = dict(top=[4, 43, 88, 133, 180, -137, -90, -42], low=[3, 46, 90, 135, 180, -135, -90, -44], wide=[2.25, 2.15, 2.3, 2.2, 2.3, 2.2, 2.25, 2.3])


def _bar(a0, r0, z0, a1, r1, z1) -> tuple[M, np.ndarray, np.ndarray, np.ndarray]:
    """A bar from (angle, radius, height) to another on its outer face: (metal, start, way along, way out)."""
    p, q = at(a0) * r0 + [0, 0, z0], at(a1) * r1 + [0, 0, z1]
    d = (q - p) / np.linalg.norm(q - p)
    n = at(a0) + at(a1)
    n -= d * (n @ d)
    n /= np.linalg.norm(n)
    block = M.cube([BAR, DEEP, float(np.linalg.norm(q - p))], True)
    return block.transform(np.c_[np.cross(n, d), n, d, (p + q) / 2 - n * DEEP / 2]), p, d, n


def _disc(p, n, wide: float, lean) -> M:
    """A thin round disc flat on the bar's outer face at p, leaning as a hand lays it."""
    return rod(p + n * (PROUD - DISC / 2), n + lean, DISC, wide / 2, n=72)


def _cage(foot, head, rows, near_foot, near_head, small, rng) -> M:
    bars, discs = [], []
    for a0, a1, wide in zip(rows['low' if head[1] > foot[1] else 'top'], rows['top' if head[1] > foot[1] else 'low'], rows['wide']):
        b, p, d, n = _bar(a0, *foot, a1, *head)
        long = np.linalg.norm(at(a1) * head[0] + [0, 0, head[1]] - p)
        bars.append(b)
        for along, w in ((near_foot, wide), (long - near_head, small + rng.uniform(-.06, .06))):
            discs.append(_disc(p + d * along, n, w, rng.normal(0, .035, 3)))
    return add(bars + discs)


def upper_cage() -> M:
    out = _cage((5.45, 34.3), (2.5, 42.2), UP, 1.1, -.1, 1.6, np.random.default_rng(SEED))
    return out + rev([(1.75, 41.4), (2.5, 41.4), (2.45, 42.3), (2.2, 43.3), (2.0, 44.0), (1.35, 44.0), (1.35, 43.1), (1.05, 43.1), (1.05, 42.4), (1.75, 42.4)])


def lower_cage() -> M:
    out = _cage((4.85, 25.6), (2.4, 17.4), LOW, 1.05, .35, 1.6, np.random.default_rng(SEED + 1))
    return out + rev([(1.0, 16.9), (2.25, 16.9), (2.4, 17.3), (2.5, 18.3), (1.75, 18.3), (1.7, 17.7), (1.0, 17.7)])


# ---- cup: uneven pinched folds, as cloth is gathered
WAIST = 30.35
PROFILE = [(34.2, 5.55), (33.5, 6.0), (32.5, 6.85), (31.6, 7.6), (30.8, 7.98), (30.0, 8.05), (29.3, 7.85), (28.6, 7.3), (27.6, 6.55), (26.5, 5.65), (25.9, 5.2)]
SEEN = [-77, -63, -52, -41, -31.8, -19.3, -7.5, 3.7, 14.9, 25.9, 34, 45.9, 55.5, 69.9]      # the folds at the waist, read on the photo


def folds() -> np.ndarray:
    """(angle, half width mm at the waist, depth mm, drift in degrees above and below) of each fold; behind, the same unevenness."""
    rng = np.random.default_rng(SEED)
    gap = np.diff(SEEN)
    unseen = rng.choice(gap, 19)
    unseen *= (360 - SEEN[-1] + SEEN[0]) / unseen.sum()
    a = np.r_[SEEN, SEEN[-1] + np.cumsum(unseen)[:-1]]
    return np.c_[a, rng.uniform(.3, .42, len(a)), rng.uniform(.38, .5, len(a)), rng.normal(0, 1.3, len(a)), rng.normal(0, 1.0, len(a))]


def cup(wall: float) -> M:
    z = np.linspace(25.9, 34.2, 110)
    r = PchipInterpolator(*np.array(PROFILE[::-1]).T)(z)
    th = np.linspace(0, 2 * np.pi, 1440, endpoint=False)
    over, under = np.clip((z - WAIST) / (34.2 - WAIST), 0, 1), np.clip((WAIST - z) / (WAIST - 25.9), 0, 1)
    dent = np.zeros((len(z), len(th)))
    for a, half, deep, drift_up, drift_down in folds():
        mid = np.radians(a + drift_up * over + drift_down * under)[:, None]
        off = ((th[None] - mid + np.pi) % (2 * np.pi) - np.pi) * r[:, None]
        w = half * np.where(z > WAIST, 1 + .25 * over, 1 - .55 * under)[:, None]
        d = deep * np.where(z > WAIST, 1 - .5 * over, 1 - .1 * under)[:, None]
        s = np.abs(off) / w
        dent = np.maximum(dent, np.where(s < 1, d * (1 - s ** 1.7), 0))
        dent = np.maximum(dent, .07 * np.exp(-np.maximum(np.abs(off) - w, 0) / .25))        # the panels round off towards a fold
    outer = r[:, None] - dent
    inner = _inside(outer, z, 2 * np.pi / len(th), wall)
    def skin(q):
        return np.stack([q * np.sin(th), -q * np.cos(th), np.broadcast_to(z[:, None], q.shape)], -1)
    body = _closed(skin(outer)) - _closed(skin(inner))
    body -= rev([(0, 25), (4.3, 25), (4.3, 27), (0, 27)]) + rev([(0, 33), (4.95, 33), (4.95, 35), (0, 35)])
    return body + rev([(4.85, 33.6), (5.9, 33.6), (5.7, 34.75), (4.85, 34.75)]) + rev([(4.2, 25.4), (4.9, 25.4), (5.35, 26.6), (4.2, 26.6)])


def _inside(q: np.ndarray, z: np.ndarray, step: float, wall: float) -> np.ndarray:
    """The radii of the skin that lies a whole `wall` under q everywhere, square to it, in the folds and on the slopes too."""
    out = np.full_like(q, np.inf)
    for i in range(len(z)):
        for j in np.flatnonzero(np.abs(z - z[i]) < wall):
            left = wall ** 2 - (z[j] - z[i]) ** 2
            for k in range(-(reach := int(left ** .5 / ((q[i].min() - wall) * step))), reach + 1):
                out[i] = np.minimum(out[i], np.roll(q[j], k) - np.sqrt(np.maximum(left - (k * step * (q[i] - wall)) ** 2, 0)))
    return out


def _closed(p: np.ndarray) -> M:
    n, m, _ = p.shape
    v = np.r_[p.reshape(-1, 3), [[0, 0, p[0, 0, 2]], [0, 0, p[-1, 0, 2]]]]
    i = np.arange(m)
    j, f = (i + 1) % m, []
    for k in range(n - 1):
        f += [np.c_[k * m + i, k * m + j, (k + 1) * m + j], np.c_[k * m + i, (k + 1) * m + j, (k + 1) * m + i]]
    f += [np.c_[j, i, 0 * i + n * m], np.c_[(n - 1) * m + i, (n - 1) * m + j, 0 * i + n * m + 1]]
    return M(m3d.Mesh(v.astype('f4'), np.concatenate(f).astype('u4')))


# ---- drop: 6, 3 and 3 beads pressed together round a bored stem, a barrel bead, grains
ROW6 = dict(at=(-40, 21, 80, 141, 200, 260), R=2.5, z=14.2, r=1.9, ring=1.62, boss=1.05, down=24, cave=.94, room=1.5)
ROW3 = dict(at=(-3, 102, -130), R=1.2, z=10.35, r=1.8, ring=1.5, boss=.95, down=28, cave=1.0, room=1.25)


def _bossed(row: dict) -> tuple[M, M]:
    """The row's beads, each a drum with a boss in a raised ring, and the hollows that open into the stem's bore."""
    solid, hollow = [], []
    for a in row['at']:
        t = np.radians(row['down'])
        n = at(a) * np.cos(t) - [0, 0, np.sin(t)]
        c = at(a) * row['R'] + [0, 0, row['z']]
        face = c + n * row['r'] * .66
        solid += [M.hull(ball(c, row['r']) + rod(face, n, .1, row['ring'] - .12)), rod(face + n * .1, n, .4, row['ring'], row['ring'] - .12),
                  ball(face + n * .25, row['boss'])]
        hollow += [ball(c, row['cave'], 40), rod(c * [.5, .5, 1], [*c[:2], 0], row['R'], min(.5, row['cave']), n=32)]
    return add(solid), add(hollow) + M.cylinder(1.4, row['room'], row['room'], 64, True).translate([0, 0, row['z']])


def drop() -> M:
    (six, six_in), (three, three_in) = _bossed(ROW6), _bossed(ROW3)
    out = six + three + rev([(0, 5.3), (.9, 5.3), (1.0, 9), (1.3, 10), (1.75, 12), (1.9, 17.4), (0, 17.4)])
    out += add(ball(at(a) * 1.4 + [.25, 0, 6.75], 1.24) for a in (-52, 68, 188))
    out += rod(at(-10) * 3.5 + [0, 0, 16.1], at(-10) + [0, 0, .12], .5, 1.1) + rod(at(-10) * 2.6 + [0, 0, 16.0], at(-10), 1.8, .5)
    out += rod(at(4) * 2.45 + [0, 0, 7.75], at(4) + [0, 0, .1], .5, .74) + rod(at(4) * 1.7 + [0, 0, 7.6], at(4), 1.5, .4)
    out += ball(at(-10) * 2.0 + [0, 0, 12.1], .75, 48)                     # the small grain under the two front beads
    lean = np.array([.42, 0, 0])
    out += rev([(0, 3.0), (.95, 3.0), (1.18, 3.6), (1.22, 4.2), (1.15, 4.8), (.85, 5.5), (0, 5.5)]).translate(lean)
    out += rev([(0, 1.9), (.8, 1.9), (1.0, 2.5), (1.0, 3.1), (0, 3.1)]).translate(lean)
    out += rev([(0, .5), (.45, .5), (.8, 2.1), (0, 2.1)]).translate(lean) + ball(lean + [0, 0, .5], .5, 40)
    out += add(ball(at(60 * k + 30) * 1.0 + lean + [0, 0, 1.95], .33, 32) for k in range(6))
    out += add(ball(at(120 * k - 60) * .55 + lean + [0, 0, 1.25], .33, 32) for k in range(3))
    out = add(p for p in out.decompose() if p.volume() > 0)                # pockets shut in between the beads are gold, not air
    return out - six_in - three_in - rod((0, 0, 13.2), (0, 0, 1), 9.2, .85)


def castings(light: bool = False) -> dict[str, M]:
    """Each part in its place, from the top; only the hook is not cast."""
    wall = WALL['light' if light else 'standard'] / SCALE
    parts = dict(hook=hook(), top=top(), upper_cage=upper_cage(), cup=cup(wall), lower_cage=lower_cage(), drop=drop())
    return {k: m.scale([SCALE] * 3).transform(TURN) for k, m in parts.items()}
