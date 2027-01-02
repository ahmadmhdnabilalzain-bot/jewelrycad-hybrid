"""Met 451068: the earring's parts, each as it is cast. mm.

The axis is Z while building, the lowest grain at 0; `TURN` stands it up (+Y up the earring, +Z to the viewer). Angles go round
from the viewer, + to the right. Heights were read on the photo through the fitted camera; what the photo hides repeats the
rhythm of what it shows, with the same unevenness (SEED), and NOTES.md says which."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy import ndimage as nd
from bench import crevices
from bench.sizes import size
from bench.solids import joined as add
from detail_metrics import segments
from scipy.interpolate import PchipInterpolator, splev, splprep

M = m3d.Manifold
TURN = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0]], float)
ROUND = 128
SEED = 451068
WALL = dict(standard=size('wall'), light=size('thinnest wall'))         # the 21k floor for a wall is 0.62
BAR, BASE = 1.58, .62                              # a bar's width, and how thick it is in the middle, wires and all
DISC, PROUD = .64, .3                              # a disc's thickness, and how much of it stands on the bar
WIRE = size('hook wire')                           # drawn


def rev(rows) -> M:
    return M.revolve(m3d.CrossSection([np.asarray(rows, float)]), ROUND)


def at(deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([np.sin(a), -np.cos(a), 0.])


def ball(c, r: float, n: int | None = None) -> M:
    return M.sphere(r, n or segments(r, multiple=4)).translate([float(v) for v in c])


def rod(c, d, h: float, r: float, r1: float | None = None, n: int | None = None) -> M:
    """A cylinder of height h round `c`, its axis along `d`."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    u = np.cross(d, [0, 0, 1.] if abs(d[2]) < .9 else [1., 0, 0])
    u /= np.linalg.norm(u)
    return M.cylinder(h, r, r if r1 is None else r1, n or segments(max(r, r1 or 0), multiple=4), True).transform(
        np.c_[u, np.cross(d, u), d, np.asarray(c, float)])


# ---- twisted wire, as relief on solid gold or laid as a ring
CUT = .16                                          # how deep the groove between the two strands runs


def _groove(turn: np.ndarray) -> np.ndarray:
    """0 on a strand's back, 1 in the groove between two: its floor is round and half the spacing wide, so that a print holds it."""
    return 1 - np.abs(np.cos(turn)) ** 2.4


def twist(u: np.ndarray, s: np.ndarray, r: float, pitch: float, hand, deep=1) -> np.ndarray:
    """Height over its bed, at u across and s along, of a wire twisted from two strands; r is half the wire. hand 1: the
    strands rise to the right when the wire stands upright. deep: how much of the groove is there, 0 to 1."""
    round_ = np.arcsin(np.clip(u / r, -1, 1))
    back = r * np.cos(np.pi / 2 * np.clip(u / r, -1, 1)) ** 1.3                     # between two wires a valley, no slit
    return back * (1 - CUT / r * deep * _groove(2 * np.pi * s / pitch + hand * round_))    # it runs out towards the sides, without a flat floor


def ring(c, n, wide: float, r: float, pitch: float = .6, hand: int = 1, steep: int = 1, turns: float = 0) -> M:
    """A ring of twisted wire round `c`, square to n; `wide` is the ring's radius on the wire's middle; steep 2: the strands lie
    twice as slanted, so that few of them still read as a twist.
    turns: as many instead of the pitch, and a strand's back, no groove, towards +-n at the start: every grain of a border meets the same rope."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    x = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    shift = np.pi / 2 if turns else 0
    turns = turns or max(3, round(2 * np.pi * wide / pitch))
    t = np.linspace(0, 2 * np.pi, round(turns * max(10, round(pitch / (.022 if steep == 1 else .011)))), endpoint=False)
    b = np.linspace(0, 2 * np.pi, 32 if steep == 1 else 80, endpoint=False)
    out = np.cos(t)[:, None] * x + np.sin(t)[:, None] * y
    # one wire with the groove of the twist, no two loose strands: it stays solid where it lies on the gold
    seen = np.clip((np.cos(b) + .75) / .6, 0, 1) if wide < 1 else 1                # a small ring is smooth towards its hole: there the twist would close up
    q = r * (1 - (.36 if steep > 1 else .45) * seen * _groove(turns * t[:, None] + hand * steep * b[None] - shift))
    mid = np.asarray(c, float) + wide * out
    p = mid[:, None] + q[..., None] * (np.cos(b)[None, :, None] * out[:, None] + np.sin(b)[None, :, None] * n)
    return _solid(p.reshape(-1, 3), _grid(np.concatenate([p, p[:1]]), len(t)))


def grains(c, n, wide: float, count: int, r: float, start: float = 0) -> M:
    n = np.asarray(n, float) / np.linalg.norm(n)
    x = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    return add(ball(c + wide * (np.cos(a) * x + np.sin(a) * y), r) for a in start + np.arange(count) * 2 * np.pi / count)


def necks(beads) -> M:
    """The solder between beads that touch or nearly do, [(middle, radius)]: a small ball in each corner, so wide that what stays open
    opens by more than 60 degrees. Narrower is a slit: it fuses in the cast, or is filled with crumbs."""
    out = []
    for i, (c, r) in enumerate(beads):
        for d, q in beads[:i]:
            way = np.subtract(d, c)
            far = float(np.linalg.norm(way))
            small = min(r, q)
            if abs(r - q) < far < r + q + .3 * small and r * r + q * q - far * far < r * q:                # cos 60: they cut each other flatter than this
                at_ = (far * far + r * r - q * q) / (2 * far)
                out.append(ball(np.asarray(c, float) + way / far * at_, min(NECK * small, (.15 * small) ** .5 + .03)))
            elif abs(r - q) < far < r + q:                                 # deep in each other: solder along their seam, where the wires round them meet too
                at_ = (far * far + r * r - q * q) / (2 * far)
                n, seam = way / far, M.revolve(m3d.CrossSection.circle(SEAM, 32).translate(((r * r - at_ * at_) ** .5, 0)), 192)
                x = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0])
                x /= np.linalg.norm(x)
                out.append(seam.transform(np.c_[x, np.cross(n, x), n, np.asarray(c, float) + n * at_]))
    return add(out) if out else M()


NECK, SEAM = .56, .21


def _grid(p: np.ndarray, rows: int) -> np.ndarray:
    """The triangles between the rows of points p, each row closed, the row after `rows` the first again. A square is split along its
    shorter diagonal: that one follows the groove of a twist, the other saws across it."""
    n, m, _ = p.shape
    k, i = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    j, k1 = (i + 1) % m, (k + 1) % rows
    a, b, c, d = k * m + i, k * m + j, k1 * m + j, k1 * m + i
    short = (np.linalg.norm(p[k, i] - p[k + 1, j], axis=2) <= np.linalg.norm(p[k, j] - p[k + 1, i], axis=2))[..., None]
    one = np.where(short, np.stack([a, b, c], -1), np.stack([a, b, d], -1))
    two = np.where(short, np.stack([a, c, d], -1), np.stack([b, c, d], -1))
    return np.concatenate([one.reshape(-1, 3), two.reshape(-1, 3)])


def _solid(points, faces) -> M:
    """A closed mesh, turned right side out."""
    out = M(m3d.Mesh(np.asarray(points, 'f4'), np.asarray(faces, 'u4')))
    if out.volume() < 0:
        out = M(m3d.Mesh(np.asarray(points, 'f4'), np.asarray(faces, 'u4')[:, ::-1]))
    assert out.status() == m3d.Error.NoError, out.status()
    return out


# ---- hook: drawn wire
NECK_TOP, SLEEVE_TOP, FOOT = 49.62, 55.65, 47.75          # the wire stands 1.9 deep in the ball's neck, through the sleeve wound round it
LINE = [(0, 47.9), (0, 50.0), (0, 52.5), (0, 54.6), (0.0, 55.5), (0.05, 56.1), (0.45, 56.66), (0.99, 57.0), (1.64, 57.2),
        (2.32, 57.42), (2.96, 57.71), (3.54, 58.04), (4.06, 58.43), (4.56, 58.86), (5.01, 59.34), (5.41, 59.89), (5.98, 61.12), (6.24, 62.48),
        (6.24, 63.18), (6.2, 63.89), (6.02, 64.57), (4.86, 67.09), (4.47, 67.65), (3.56, 68.68), (3.02, 69.12), (2.44, 69.52), (1.81, 69.87),
        (1.14, 70.13), (0.45, 70.31), (-0.25, 70.35), (-0.93, 70.29), (-1.59, 70.13), (-2.22, 69.88), (-2.83, 69.58), (-3.43, 69.24), (-3.97, 68.81),
        (-4.52, 68.36), (-5.01, 67.85), (-5.47, 67.3), (-5.85, 66.69), (-6.17, 66.05), (-6.44, 65.38), (-6.62, 64.68), (-6.69, 63.98), (-6.69, 63.27),
        (-6.62, 62.58), (-6.52, 61.91), (-6.33, 61.27), (-6.09, 60.65), (-5.39, 59.56), (-4.44, 58.65), (-3.89, 58.25), (-3.31, 57.79)]
SCALE = size('length') / 70.85                     # the readings above and below were taken at 70.85 mm


def _wire() -> np.ndarray:
    """The middle of the hook's wire, its foot dead straight."""
    knots = np.array(LINE)
    t, _ = splprep(knots.T, s=.03, w=np.where(knots[:, 1] < 55.6, 30, 1))
    p = np.array(splev(np.linspace(0, 1, 260), t)).T
    p[p[:, 1] < 55.4, 0] = 0
    return np.c_[p[:, 0], 0 * p[:, 0], p[:, 1]]


def hook() -> M:
    p = _wire()
    p = np.r_[[[0, 0, FOOT + .15]], p[p[:, 2] > FOOT + .6]]
    out = add(M.hull(ball(a, WIRE / SCALE / 2) + ball(b, WIRE / SCALE / 2)) for a, b in zip(p[:-1], p[1:]))
    return out.trim_by_plane((0, 0, 1), FOOT)


def rope(path: np.ndarray, out: np.ndarray, r: float, pitch: float, hand: int = 1, sides: int = 48, cut: float = .45) -> M:
    """A twisted wire along `path` (closed when its ends meet), `out` the way off the metal at each point."""
    shut = np.linalg.norm(path[0] - path[-1]) < 1e-6
    along = np.gradient(path, axis=0)
    if shut:
        along[[0, -1]] = along[0] + along[-1]
    along /= np.linalg.norm(along, axis=1)[:, None]
    x = out - along * (out * along).sum(1)[:, None]
    x /= np.linalg.norm(x, axis=1)[:, None]
    y = np.cross(along, x)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    if shut:
        pitch = s[-1] / max(2, round(2 * s[-1] / pitch)) * 2
    b = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    q = r * (1 - cut * _groove(2 * np.pi * s[:, None] / pitch + hand * b[None]))
    p = path[:, None] + q[..., None] * (np.cos(b)[None, :, None] * x[:, None] + np.sin(b)[None, :, None] * y[:, None])
    return _solid(p[:-1].reshape(-1, 3), _grid(p, len(p) - 1)) if shut else _closed(p, [path[0], path[-1]])


def sleeve() -> M:
    """The twisted wire wound round the hook's foot, from the ball's neck up: not cast."""
    turns = round((SLEEVE_TOP - NECK_TOP) / WOUND) - 1
    a = np.linspace(0, 2 * np.pi * turns, turns * 90)
    mid, z = WIRE / SCALE / 2 + WOUND / 2, NECK_TOP + WOUND / 2 + a / (2 * np.pi) * (SLEEVE_TOP - NECK_TOP - WOUND) / turns
    way = np.c_[np.sin(a), -np.cos(a), 0 * a]
    return rope(np.c_[way[:, :2] * mid, z], way, WOUND / 2, .6, cut=.38)


WOUND = .37


# ---- top: tube, pierced ball, neck
BALL_Z, BALL_R = 46.6, 2.66


THREES = [-57, -19, 23, 61, 101, 141.5, 182, 222, 262.5]                           # the windows by the band: four read, the rest even
EYES = [2, 42, 81, 121, 162, 202, 242, 283, 322]                                    # the round eyes between them

HIGH = 54, ((2.66, .36, 1),)                        # latitude and wire rings of the second row above, and of the one below
DEEP = -38, ((2.66, .36, 1),)


def _on_ball(lon: float, lat: float, r: float) -> np.ndarray:
    la, lo = np.radians(lat), np.radians(lon)
    return r * np.array([np.cos(la) * np.sin(lo), -np.cos(la) * np.cos(lo), np.sin(la)]) + [0, 0, BALL_Z]


def _window(lon: float, lat: float, size: float, up: int) -> M:
    """A three-cornered window through the ball's wall, its point towards the pole `up`."""
    tri = [(-size / 2, -up * size * .32), (size / 2, -up * size * .32), (0, up * size * .5)]
    turn = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    tri = [(x * .68 + .1 * np.cos(t), y * .76 + .1 * np.sin(t)) for x, y in tri for t in turn]                # its corners are round: sharp, a print closes them
    return M.hull_points(np.array([_on_ball(lon + np.degrees(x / (BALL_R * np.cos(np.radians(lat)))), lat + np.degrees(y / BALL_R), r)
                                   for r in (1.2, 3.4) for x, y in tri]))


def _garland(angles, low: float, high: float, r: float, hand: int) -> M:
    """A twisted wire that waves round the ball: down to latitude `low` at each of `angles`, up to `high` between them."""
    lon = np.linspace(0, 360, 1801)
    a = np.sort(np.array(angles) % 360)
    k = np.interp(lon, np.r_[a[-1] - 360, a, a[0] + 360], np.arange(-1, len(a) + 1))
    lat = (low + high) / 2 - (high - low) / 2 * np.cos(2 * np.pi * k)
    p = np.array([_on_ball(x, y, BALL_R + .02) for x, y in zip(lon, lat)])
    return rope(p, p - [0, 0, BALL_Z], r, .5, hand, 40)


def top(light: bool = False) -> M:
    c, up = np.array([0, 0, BALL_Z]), np.array([0, 0, 1.])
    out = ball(c, BALL_R, ROUND) + rev([(2.3, BALL_Z - .4), (2.655, BALL_Z - .4), (2.655, BALL_Z + .4), (2.3, BALL_Z + .4)])
    out += ring(c + up * .35, up, 2.63, .15, .6) + ring(c - up * .35, up, 2.63, .15, .6, -1)
    out += add(ring(_on_ball(a, 33, q), _on_ball(a, 33, 1) - c, wide, .13, pitch, hand, 2 if wide < .5 else 1)
               for a in EYES for q, wide, pitch, hand in ((2.66, .4, .56, 1), (2.58, .62, .56, -1)))
    for lat, rows in HIGH, DEEP:                                       # a second row in each half, each opening in its ring of wire
        out += add(ring(_on_ball(a, lat, q), _on_ball(a, lat, 1) - c, wide, .115, .46, hand, 2) for a in (THREES if lat > 0 else EYES) for q, wide, hand in rows)
    out += _garland(THREES, -32, -25.5, .11, 1) + _garland(EYES, -50, -45, .11, -1)                 # twisted wire over the lower half too: under the windows, round the small holes
    out -= ball(c, BALL_R - (.57 if light else .63), 96)
    holes = [_window(a, 18.8, .8, 1) for a in THREES] + [_window(a, -19, .7, -1) for a in THREES]
    for angles, lat, wide in ((EYES, 33, .27), (THREES, HIGH[0], .22), (EYES, DEEP[0], .22)):
        holes += [rod(_on_ball(a, lat, 2.3), _on_ball(a, lat, 1) - c, 2.0, wide, n=96) for a in angles]
    out -= add(holes)
    out += grains(c, up, 2.56, 20, .25)
    out += rev([(0, 47.35), (.95, 47.35), (1.15, 47.8), (1.15, 48.8), (1.5, 48.75), (1.2, 49.05), (1.06, 49.3), (1.06, 49.52), (.98, 49.6), (0, 49.62)])       # the plain neck that takes the wire
    out += rev([(.7, 43.1), (1.47, 43.1), (1.47, 44.7), (.7, 44.7)]) + key(42.3, 43.4, 1.47)
    out -= rod((0, 0, 43.5), up, 3.4, .95, n=96)                             # the ball's way out, through its wall and the neck
    return out - rod((0, 0, NECK_TOP), up, 2 * (NECK_TOP - FOOT), WIRE / SCALE / 2 + .02, n=96)                       # room for the solder


def key(z0: float, z1: float, r: float) -> M:
    """The peg, out of sight inside the ring, that lets two castings meet in one turn only; its notch runs right through the ring."""
    return rod((0, -r / 2 - .35, (z0 + z1) / 2), (0, 0, 1), z1 - z0, 9, n=64) ^ M.cube((.9, r - .7, 9), True).translate([0, -r / 2 - .35, (z0 + z1) / 2])


# ---- cages
UP = dict(low=[0, 33, 72, 126, 180, -129, -78, -38], top=[1, 46, 88, 134, 180, -136, -90, -45], wide=[2.33, 2.0, 2.25, 2.2, 2.25, 2.3, 2.2, 2.25])
LOW = dict(top=[4, 43, 88, 133, 180, -137, -90, -42], low=[3, 46, 90, 135, 180, -135, -90, -44], wide=[2.25, 2.15, 2.3, 2.2, 2.3, 2.2, 2.25, 2.3])


def _bar(a0, r0, z0, a1, r1, z1, hands, pitch: float, discs) -> tuple[M, np.ndarray, np.ndarray, np.ndarray]:
    """A bar from (angle, radius, height) to another on its outer face, four twisted wires side by side on a solid back,
    smooth where the edge of a disc (along, width) lies on them: a groove that ends under a rim is a slit:
    (metal, start, way along, way out)."""
    p, q = at(a0) * r0 + [0, 0, z0], at(a1) * r1 + [0, 0, z1]
    long = float(np.linalg.norm(q - p))
    d = (q - p) / long
    n = at(a0) + at(a1)
    n -= d * (n @ d)
    n /= np.linalg.norm(n)
    r = BAR / 8
    s = np.linspace(0, long, int(long / .018))
    u = np.unique(np.round([(k - 1.5) * 2 * r + r * np.sin(np.linspace(-np.pi / 2, np.pi / 2, 21)) for k in range(4)], 6))
    u = u[np.abs(u) <= 3 * r + 1e-6]
    wire = np.minimum((u / (2 * r) + 2).astype(int), 3)
    side = np.linspace(0, np.radians(140), 22)[1:]                               # the outer wires are round all the way to the back: no slab shows in the gaps

    def deep(across):
        out = np.ones((len(s), len(across)))
        for along, w in discs:
            out *= np.clip((np.hypot(across[None], s[:, None] - along) - w / 2 - .06) / .2, 0, 1)
        out *= np.clip((s - .3) / .15, 0, 1)[:, None] * np.clip((long - .2 - s) / .15, 0, 1)[:, None]                       # plain ends, so that the seats have no teeth
        return out * out * (3 - 2 * out)

    def outer(k, way):
        turn = way * side
        fade = np.interp(np.degrees(side), [0, 40, 90, 140], [1, .9, .4, 0])                # soft at the sides, as on the photo: no saw in the outline
        q = r * (1 - CUT / r * deep((k - 1.5) * 2 * r + r * np.sin(turn)) * fade * _groove(2 * np.pi * (s[:, None] + k * .11) / pitch + hands[k] * turn[None]))
        return np.stack([(k - 1.5) * 2 * r + q * np.sin(turn), q * np.cos(turn) - r], -1)

    high = twist((u - (wire - 1.5) * 2 * r)[None], s[:, None] + wire * .11, r, pitch, np.array(hands)[wire][None], deep(u)) - r
    high[(s < .3) | (s > long - .2)] = 0                                          # flat ends, without valleys
    back = np.array([(.62, -.44), (.44, -.54), (.2, -BASE), (-.2, -BASE), (-.44, -.54), (-.62, -.44)])
    rows = np.zeros((len(s), len(u) + 2 * len(side) + len(back), 3))
    rows[:, :, :2] = np.concatenate([outer(0, -1)[:, ::-1], np.stack(np.broadcast_arrays(u[None], high), -1), outer(3, 1), np.broadcast_to(back, (len(s), *back.shape))], 1)
    rows[:, :, 2] = s[:, None]
    m = _closed(rows, np.array([[0, -.36, 0], [0, -.36, long]]))
    return m.transform(np.c_[np.cross(n, d), n, d, p]), p, d, n


def _disc(p, n, wide: float, lean, proud: float = .3, deep: float = .5) -> M:
    """A thin round disc on the bar's outer face at p, leaning as a hand lays it. Its back tapers: the rim looks thin."""
    a = np.asarray(n, float) + lean
    a /= np.linalg.norm(a)
    return rod(p + a * (proud - .03), a, .06, wide / 2, wide / 2 - .03) + rod(p + a * (proud - .14), a, .17, wide / 2) + rod(p + a * (proud - .2 - (deep - .2) / 2), a, deep - .2, wide / 2 - .1, wide / 2)


ROPE_TOP = 34.78                                   # of the cup's upper rope
TILT = np.tan(np.radians(10))                      # the upper cage's large discs stand out over the rope, which runs on behind them
INWARD = np.tan(np.radians(17))                    # the small discs at the foot lean in under the cage
SHINGLE = np.tan(np.radians(9))                    # the small ones of the lower cage lie over each other like scales


def _cage(foot, head, rows, near_foot, near_head, small, hands, pitch, rng, over_rope: bool) -> M:
    bars, discs, small_ones = [], [], []
    for a0, a1, wide, hand, less in zip(rows['low' if head[1] > foot[1] else 'top'], rows['top' if head[1] > foot[1] else 'low'], rows['wide'], hands, small):
        long = np.linalg.norm(at(a1) * head[0] + [0, 0, head[1]] - at(a0) * foot[0] - [0, 0, foot[1]])
        pair = (near_foot, wide), (long - near_head, less + rng.uniform(-.06, .06))
        b, p, d, n = _bar(a0, *foot, a1, *head, hand, pitch, pair)
        bars.append(b if over_rope else b.trim_by_plane(-d, -(d @ (p + d * (long - near_head - .35)))))                 # under the scales the bar stops: gold behind them carries on
        for along, w in pair:
            lean, q = rng.normal(0, .035, 3), p + d * along
            if along == near_foot and over_rope:
                lean = lean + d * TILT
                discs.append(_disc(q, n, w, lean, .42, .62))
                a = (n + lean) / np.linalg.norm(n + lean)
                up = d - a * (d @ a)
                up /= np.linalg.norm(up)
                behind = M.cube((3, 3, 3), True).transform(np.c_[np.cross(up, a), up, a, q - up * (.45 + 1.5)])
                discs.append(rod(q - a * .2, a, 1.1, w / 2 - .1, w / 2 - .02, n=128) ^ behind)       # solder between disc and rope: no sliver is left between them
            elif along == near_foot:
                discs.append(_disc(q, n, w, lean))
            elif over_rope:
                discs.append(_disc(q, n, w, lean))
                small_ones.append((q - n * .07, w, d, n))
            else:
                side = np.cross(n, d)
                discs.append(M.hull(_disc(q - n * .3, n, w, lean * .4 + side * SHINGLE + d * INWARD, .2, .3) + rod(q - n * .9, n, .1, w / 2 - .5)))                      # solid down to the collar: no free edge
    for (c, w, d, n), (c1, w1, d1, n1) in zip(small_ones, small_ones[1:] + small_ones[:1]):                # two rims that touch: solder in the corner above and below
        if np.linalg.norm(c1 - c) < (w + w1) / 2 + .2:
            mid, way = (c + c1) / 2, (d + d1) / np.linalg.norm(d + d1) * .3 * w
            deep = (n + n1) / np.linalg.norm(n + n1) * .5
            discs.append(M.hull(add(ball(q - e, .17) for q in (mid - way * .75, mid + way) for e in (0 * deep, deep))))
    return add(bars + discs)


A, B, C = (1, 1, 1, 1), (-1, 1, -1, 1), (1, -1, 1, -1)
TWISTS_UP = [A, B, A, C, A, B, A, A]               # front bar all one way, the one right of it mixed; the unseen ones as the seen
TWISTS_LOW = [C, C, B, C, B, C, B, B]              # herringbone


def upper_cage() -> M:
    out = _cage((5.335, 34.58), (2.2, 42.2), UP, .947, -.3, (1.68,) * 8, TWISTS_UP, .64, np.random.default_rng(SEED), True)
    out += rev([(1.5, 41.4), (2.25, 41.4), (2.2, 42.3), (2.1, 43.3), (2.02, 43.75), (1.85, 44.0), (1.52, 44.0), (1.52, 43.1), (1.22, 43.1), (1.22, 42.4), (1.5, 42.4)])
    turn = 2 * np.pi / 15
    bead = lambda a: np.array([2.0 * np.sin(a), -2.0 * np.cos(a), 43.72])
    out += add(M.hull(ball(bead(k * turn), .2) + ball(bead((k + .64) * turn), .2)) for k in range(15))                 # long beads, as on the photo
    return out


def lower_cage() -> M:
    out = _cage((4.85, 25.6), (2.4, 17.4), LOW, 1.3, -.1, (2.3,) * 8, TWISTS_LOW, .5, np.random.default_rng(SEED + 1), False)
    return out + rev([(1.0, 16.9), (2.0, 16.9), (2.05, 17.3), (2.4, 18.3), (1.75, 18.3), (1.7, 17.7), (1.0, 17.7)])


# ---- cup: uneven pinched folds, as cloth is gathered
WAIST = 30.35
PROFILE = [(34.2, 5.55), (33.5, 6.0), (32.5, 6.85), (31.6, 7.5), (30.8, 7.95), (30.25, 8.17), (29.3, 7.72), (28.6, 7.2), (27.6, 6.5), (26.7, 5.6), (25.9, 5.1)]
SEEN = [-77, -63, -52, -41, -31.8, -19.3, -7.5, 3.7, 14.9, 25.9, 34, 45.9, 55.5, 69.9]      # the folds at the waist, read on the photo

BEDS = (26.67, 5.48),                 # height and radius of the smooth wire over the lower rope
ROUND_TO, OPENS, PINCH = np.radians(62), .42, .88     # how steep a flute's round back gets at the groove, how much of its width the groove opens to by the lower band, and how full it is pinched at the widest line
SOFT, FOLD = .035, .14                               # how round the groove's floor is, mm, and the fold at the widest line


def folds() -> np.ndarray:
    """(angle, drift in degrees above and below) of each furrow, in order round the cup; behind, the same unevenness."""
    rng = np.random.default_rng(SEED)
    gap = np.diff(SEEN)
    unseen = rng.choice(gap, 19)
    unseen *= (360 - SEEN[-1] + SEEN[0]) / unseen.sum()
    a = np.r_[SEEN, SEEN[-1] + np.cumsum(unseen)[:-1]]
    return np.c_[a, rng.normal(0, .9, len(a)), rng.normal(0, .7, len(a))]


def cup(wall: float, light: bool = False) -> M:
    """Pleats of folded sheet from rope to rope: round backs, a thin groove between two that opens towards the lower band, pinched to one bright point at the widest line."""
    z = np.linspace(25.9, 34.2, 260)
    far = np.arange(25.9 - 2, 34.2 + 2, .01)                                     # its bend runs on evenly: a mirror shows every jump in it
    read_ = PchipInterpolator(*np.array(PROFILE[::-1]).T)
    ends = np.where(far < 25.9, read_(25.9) + (far - 25.9) * read_(25.9, 1), np.where(far > 34.2, read_(34.2) + (far - 34.2) * read_(34.2, 1), read_(np.clip(far, 25.9, 34.2))))
    r = np.interp(z, far, nd.gaussian_filter1d(ends, FOLD / .01))
    dive = np.clip((z - 33.2) / .6, 0, 1)
    r -= .2 * dive * dive * (3 - 2 * dive)                                       # the ribs end under the rope, not through the band
    m = 2160
    th = np.linspace(0, 2 * np.pi, m, endpoint=False)
    over, under = np.clip((z - WAIST) / (34.2 - WAIST), 0, 1), np.clip((WAIST - z) / (WAIST - 25.9), 0, 1)
    swing = lambda x: x * x * (3 - 2 * x)                                        # no corner where a furrow passes the belly
    a, up_, down = folds().T
    dent = np.zeros((len(z), m))
    for k in range(len(z)):
        mid = np.radians(a + up_ * swing(over[k]) + down * swing(under[k]))
        mid = np.r_[mid, mid[0] + 2 * np.pi]
        at_ = (th - mid[0]) % (2 * np.pi) + mid[0]
        n = np.clip(np.searchsorted(mid, at_, side='right') - 1, 0, len(a) - 1)
        x = np.abs(2 * (at_ - mid[n]) / (mid[n + 1] - mid[n]) - 1)               # 0 on a rib's back, 1 in the furrow
        half = (mid[n + 1] - mid[n]) * r[k] / 2
        x1 = np.clip(x / (1 - OPENS * swing(np.clip(under[k] * 1.25, 0, 1))), 0, 1) * half
        bend = half / np.sin(ROUND_TO)                                             # a round back: part of a circle, as steep at the groove as casting lets it be
        dent[k] = nd.gaussian_filter1d(bend - np.sqrt(bend ** 2 - x1 ** 2), SOFT / (r[k] * 2 * np.pi / m), mode='wrap')
        dent[k] *= 1 - PINCH * np.exp(-((z[k] - WAIST + .22) / .36) ** 2 - ((1 - x) / .42) ** 2)           # the fold is pinched there: one bright point in each, and the groove starts again below it
    outer = r[:, None] - dent
    inner = _inside(outer, z, 2 * np.pi / len(th), wall)
    def skin(q):
        return np.stack([q * np.sin(th), -q * np.cos(th), np.broadcast_to(z[:, None], q.shape)], -1)
    body = _closed(skin(outer)) - _closed(skin(inner))
    body -= rev([(0, 25), (4.3, 25), (4.3, 27), (0, 27)]) + rev([(0, 33), (4.95, 33), (4.95, 35), (0, 35)])
    up, bare = (0, 0, 1), 4.72 if light else 4.55
    body += rev([(4.85, 33.5), (5.35, 33.24), (5.83, 33.56), (5.55, 34.66), (4.85, 34.66)]) + rev([(4.2, 25.5), (4.98, 25.5), (5.285, 25.63), (5.56, 26.7), (bare, 26.7), (bare, 26.25), (4.2, 25.9)])        # its back is let in above the seats of the bars
    for (z0, r0), (z1, r1), count, sink in (((33.73, 5.787), (34.53, 5.633), 45, -.03), ((25.69, 5.278), (26.49, 5.492), 42, .02)):
        body += ring((0, 0, z0), up, r0, .18, turns=1.5 * count) + ring((0, 0, z1), up, r1, .18, hand=-1, turns=1.5 * count)
        body += grains(np.array([0, 0, (z0 + z1) / 2]), up, (r0 + r1) / 2 + sink, count, .27)             # the grains sink .05 into both ropes: less, and a slit stays
        for z2, r2, z3, r3 in (z0, r0, .17, -.02), (z1, r1, -.17, -.02):                     # a drop of solder where a grain meets the rope
            wide = r2 + (r1 - r0) / (z1 - z0) * z3 + r3
            spot = lambda a: ball([-wide * np.sin(a), wide * np.cos(a), z2 + z3], .125, 48)
            body += add(M.hull(spot(a - .019) + spot(a + .019)) for a in np.arange(count) * 2 * np.pi / count)
    body += rev([(4.9, 26.5), (5.48, 26.6), (5.42, 26.83), (4.9, 27.1)])                 # the furrows run out on it: under the bed wire they end in slits
    for z0, r0 in BEDS:                                                          # a smooth wire fills the slit between rope and ribs
        body += M.revolve(m3d.CrossSection.circle(.17, 32).translate((r0, z0)), 256)
    return body + M.revolve(m3d.CrossSection.circle(.14, 32).translate((4.97, 33.5)), 256)           # out of sight, in the corner under the rim


def _inside(q: np.ndarray, z: np.ndarray, step: float, wall: float) -> np.ndarray:
    """The radii of the skin that lies a whole `wall` under q everywhere, square to it, in the folds and on the slopes too."""
    out = np.full_like(q, np.inf)
    for i in range(len(z)):
        for j in np.flatnonzero(np.abs(z - z[i]) < wall):
            left = wall ** 2 - (z[j] - z[i]) ** 2
            for k in range(-(reach := int(left ** .5 / ((q[i].min() - wall) * step))), reach + 1):
                out[i] = np.minimum(out[i], np.roll(q[j], k) - np.sqrt(np.maximum(left - (k * step * (q[i] - wall)) ** 2, 0)))
    return out


def _closed(p: np.ndarray, ends=None) -> M:
    n, m, _ = p.shape
    v = np.r_[p.reshape(-1, 3), [[0, 0, p[0, 0, 2]], [0, 0, p[-1, 0, 2]]] if ends is None else ends]
    i = np.arange(m)
    j = (i + 1) % m
    f = [_grid(p, n), np.c_[j, i, 0 * i + n * m], np.c_[(n - 1) * m + i, (n - 1) * m + j, 0 * i + n * m + 1]]
    return _solid(v, np.concatenate(f))


# ---- drop: 6, 3 and 3 beads pressed together round a bored stem, a barrel bead, grains
ROW6 = dict(at=(-40, 21, 80, 141, 200, 260), R=2.65, z=14.2, r=1.95, ring=1.685, boss=1.25, down=24, deep=.72, wide=2.9, grains=20, grain=.265)
THREE_BALLS = (-52, 68, 188)
ROW3 = dict(at=(-3, 102, -130), R=1.2, z=10.35, r=1.85, ring=1.625, boss=1.2, down=28, deep=.6, wide=1.25, grains=18, grain=.275)


def first(a: float) -> float:
    """Where a ring of grains starts: another place on every bead."""
    return float(np.radians(a * 7.3 % 23))


def _beads() -> list:
    return [(at(a) * w['R'] + [0, 0, w['z']], w['r']) for w in (ROW6, ROW3) for a in w['at']]


def _bossed(row: dict, light: bool) -> tuple[M, M]:
    """The row's beads, each a drum with a boss in a raised ring, and the hollows that open into the stem's bore."""
    solid, hollow = [], []
    sunk = np.sqrt(row['boss'] ** 2 + row['grain'] ** 2 + row['boss'] * row['grain']) - .012       # the corner between boss and grain opens by 60 degrees
    for a in row['at']:
        t = np.radians(row['down'])
        n = at(a) * np.cos(t) - [0, 0, np.sin(t)]
        c = at(a) * row['R'] + [0, 0, row['z']]
        face = c + n * row['r'] * .66
        solid += [M.hull(ball(c, row['r']) + rod(face, n, .1, row['ring'] - .12)), rod(face + n * .1, n, .4, row['ring'] - .18, row['ring'] - .13),
                  ball(face + n * .25, row['boss']), grains(face + n * .27, n, sunk, row['grains'], row['grain'], first(a)),
                  add(ring(c + n * k, n, (row['r'] ** 2 - k * k) ** .5, .17, hand=h) for k, h in ((.78, 1), (.36, -1)))
                  - add(ball(d, r + .17) for d, r in _beads() if np.linalg.norm(d - c) > .1)]                 # its wires end at the seam: two that cross leave slits
        cave = row['r'] - (.64 if light else .72)
        hollow += [ball(c, cave), ball(c + n * row['deep'], min(cave - .06, 1.1)), ball(face + n * .25, row['boss'] - .65), rod(c * [.5, .5, 1], [*c[:2], 0], row['R'], min(.5, cave))]
    room = row['wide']                                                           # no thin web is left between two hollows
    return add(solid), add(hollow) + M.cylinder(1.4, room, room, 64, True).translate([0, 0, row['z']])


DISC6, DISC3 = (-10, 3.2, 16.1, 1.1, .3), (4, 2.2, 7.75, .74, .2)           # the two single discs: angle, how far out, height, radius, how far they look up


def _laid(disc, thick: float) -> M:
    """A thin disc laid against the beads behind it, its edge broken; gold between its back and the beads, out of sight."""
    a, far, z, r, up = disc
    c, n = at(a) * far + [0, 0, z], at(a) + [0, 0, up]
    n /= np.linalg.norm(n)
    return (rod(c - n * (.03), n, .06, r, r - .05) + rod(c - n * (.06 + (thick - .06) / 2), n, thick - .06, r - .03, r)
            + M.hull(rod(c - n * (thick - .02), n, .04, r - .12) + rod(c - n * 1.5, n, .1, r - .3)))


SOLDER = (-19, 3.86, 15.25), (-23, 3.93, 15.33), (0, 3.86, 15.28), (1, 2.28, 8.36), (-5, 1.86, 7.37), (67, 1.24, 5.42), (-9, 2.5, 12.68)             # drops of solder where a disc touches a ringed bead


def drop(light: bool = False) -> M:
    (six, six_in), (three, three_in) = _bossed(ROW6, light), _bossed(ROW3, light)
    lean = np.array([.42, 0, 0])
    out = six + three + rev([(0, 6.3), (1.17, 6.3), (1.17, 9), (1.3, 10), (1.75, 12), (1.9, 16.9), (0, 16.9)])
    out += add(ball(at(a) * 1.4 + [.25, 0, 6.75], 1.24) for a in THREE_BALLS)
    out += _laid(DISC6, .28)
    out += _laid(DISC3, .28)
    out += necks(_beads() + [(at(a) * 1.4 + [.25, 0, 6.75], 1.24) for a in THREE_BALLS])
    out += M.hull(rod(lean + [0, 0, 5.4], (0, 0, 1), .1, .82) + rod((0, 0, 6.5), (0, 0, 1), .4, 1.17))                 # the barrel runs up between the three balls without an edge
    out += ball(at(-10) * 2.0 + [0, 0, 12.1], .75)                     # the small grain under the two front beads
    out += add(ball(at(a) * r + [0, 0, z], .15) for a, r, z in SOLDER)
    z = np.linspace(2.95, 5.5, 40)
    out += rev([(0, 2.95), *np.c_[PchipInterpolator([2.95, 3.6, 4.25, 4.9, 5.5], [.92, 1.17, 1.23, 1.13, .8])(z), z], (0, 5.5)]).translate(lean)
    out += rev([(0, .5), (.4, .5), (.62, 1.5), (.75, 2.1), (.97, 2.6), (1.02, 3.05), (0, 3.05)]).translate(lean) + ball(lean + [0, 0, .54], .54)
    tip = [(at(51.4 * k + 12) * .93 + lean + [0, 0, 2.07], .42) for k in range(7)] + [(at(90 * k + 40) * .6 + lean + [0, 0, 1.32], .44) for k in range(4)]
    tip.append((lean + [0, 0, .54], .54))
    out += add(ball(c, r) for c, r in tip) + necks(tip)
    out += M.cylinder(1.1, 1.5, 1.5, 96).translate([0, 0, 16.7]) + key(16.4, 17.8, 1.7)          # the lower cage slips over this collar
    out = add(p for p in out.decompose() if p.volume() > 0)                # pockets shut in between the beads are gold, not air
    out -= six_in + three_in + rod((0, 0, 13.5), (0, 0, 1), 9.8, .85) + M.cylinder(3, .5, .5, 48).translate([0, 0, 6.2])
    return out - add(ball(at(a) * 1.4 + [.25, 0, 6.75], .58) + rod(at(a) * .7 + [.12, 0, 6.75], at(a) + [.18, 0, 0], 1.4, .5) for a in THREE_BALLS)


FINEST = .13                                       # no slit narrower: twice the pixel of the 65 micron printers


def _closed_up(m: M) -> M:
    """The part with the chance slits between a grain, a wire and a wall filled. Before the seats are cut, so that no filling stands in one."""
    return crevices.close_solid(m, [], None, FINEST / SCALE + .01)[0]


LOOSE = 'hook', 'sleeve'                              # drawn wire, not cast


def _drawn(light: bool) -> dict[str, M]:
    """Each part as it is drawn, in its place, from the top; they sink into each other where they are soldered."""
    parts = dict(hook=hook(), sleeve=sleeve(), top=top(light), upper_cage=upper_cage(), cup=cup(WALL['light' if light else 'standard'] / SCALE, light),
                 lower_cage=lower_cage(), drop=drop(light))
    return {k: m if k in LOOSE else _closed_up(m.simplify(.0002 if k == 'cup' else .0006)) for k, m in parts.items()}                # coarser tears the cup's highlights and flattens the grains


def castings(light: bool = False) -> tuple[dict[str, M], M]:
    """(each part with the seats of its neighbours cut, the hook too, which is not cast; the soldered piece without the hook)."""
    parts = _drawn(light)
    joined = add(m for k, m in parts.items() if k not in LOOSE).decompose()
    if sum(-q.volume() for q in joined if q.volume() < 0) > .05:
        raise ValueError('a hollow is shut between two castings')
    parts['lower_cage'] -= parts['drop']
    parts['cup'] -= parts['lower_cage'] + parts['upper_cage']
    parts['upper_cage'] -= parts['top']
    place = lambda m: m.scale([SCALE] * 3).transform(TURN)
    return {k: place(_whole(k, m)) for k, m in parts.items()}, place(_whole('earring', add(q for q in joined if q.volume() > 0)))


def _whole(name: str, m: M) -> M:
    """The one body of a part; what a seat's cut left loose beside it may only be crumbs."""
    main, *loose = sorted(m.decompose(), key=lambda q: -abs(q.volume()))
    if sum(abs(q.volume()) for q in loose) > .05:
        raise ValueError(f'{name}: {len(loose)} loose bodies of {[round(q.volume(), 3) for q in loose]} mm3')
    return main
