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
from detail_metrics import segments
from scipy.interpolate import PchipInterpolator, splev, splprep

M = m3d.Manifold
TURN = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0]], float)
ROUND = 128
SEED = 451068
WALL = dict(standard=size('wall'), light=size('thinnest wall'))         # the 21k floor for a wall is 0.62
BAR, BASE = 1.58, .63                              # a bar's width, and its solid gold under the wires
DISC, PROUD = .64, .3                              # a disc's thickness, and how much of it stands on the bar
WIRE = size('hook wire')                           # drawn


def add(parts) -> M:
    return M.batch_boolean(list(parts), m3d.OpType.Add)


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


def twist(u: np.ndarray, s: np.ndarray, r: float, pitch: float, hand) -> np.ndarray:
    """Height over its bed, at u across and s along, of a wire twisted from two strands; r is half the wire. hand 1: the
    strands rise to the right when the wire stands upright."""
    round_ = np.arcsin(np.clip(u / r, -1, 1))
    back = r * np.cos(np.pi / 2 * np.clip(u / r, -1, 1)) ** 1.3                     # between two wires a valley, no slit
    return back * (1 - CUT / r * _groove(2 * np.pi * s / pitch + hand * round_))    # it runs out towards the sides, without a flat floor


def ring(c, n, wide: float, r: float, pitch: float = .6, hand: int = 1) -> M:
    """A ring of twisted wire round `c`, square to n; `wide` is the ring's radius on the wire's middle."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    x = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    turns = max(3, round(2 * np.pi * wide / pitch))
    t = np.linspace(0, 2 * np.pi, turns * max(10, round(pitch / .022)), endpoint=False)
    b = np.linspace(0, 2 * np.pi, 32, endpoint=False)
    out = np.cos(t)[:, None] * x + np.sin(t)[:, None] * y
    # one wire with the groove of the twist, no two loose strands: it stays solid where it lies on the gold
    seen = np.clip((np.cos(b) + .75) / .6, 0, 1) if wide < 1 else 1                # a small ring is smooth towards its hole: there the twist would close up
    q = r * (1 - .45 * seen * _groove(turns * t[:, None] + hand * b[None]))
    mid = np.asarray(c, float) + wide * out
    p = mid[:, None] + q[..., None] * (np.cos(b)[None, :, None] * out[:, None] + np.sin(b)[None, :, None] * n)
    return _solid(p.reshape(-1, 3), _grid(np.concatenate([p, p[:1]]), len(t)))


def grains(c, n, wide: float, count: int, r: float, start: float = 0) -> M:
    n = np.asarray(n, float) / np.linalg.norm(n)
    x = np.cross(n, [0, 0, 1.] if abs(n[2]) < .9 else [1., 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    return add(ball(c + wide * (np.cos(a) * x + np.sin(a) * y), r) for a in start + np.arange(count) * 2 * np.pi / count)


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
TUBE_TOP, SEATED, FOOT_R = 55.65, 1.43, .345                      # the hook sits in the tube as deep as casting lets so narrow a hole be: twice its width
LINE = [(0, 53.4), (0, 54.3), (0, 55.16), (0, 55.8), (.2, 56.4), (.83, 56.93), (2.42, 57.43), (3.7, 57.99), (4.97, 59.1), (5.77, 60.76), (6.06, 63.09),
        (5.61, 65.42), (4.33, 67.65), (2.42, 69.31), (-.06, 70.23), (-2.68, 69.58), (-4.75, 67.91), (-6.02, 65.72), (-6.47, 63.54),
        (-6.34, 61.22), (-5.39, 59.37), (-3.31, 57.79)]
SCALE = size('length') / 70.85                     # the readings above and below were taken at 70.85 mm


def hook() -> M:
    t, _ = splprep(np.array(LINE).T, s=.03)
    p = np.array(splev(np.linspace(0, 1, 140), t)).T
    p = np.c_[p[:, 0], 0 * p[:, 0], p[:, 1]]
    out = add(M.hull(ball(a, WIRE / SCALE / 2) + ball(b, WIRE / SCALE / 2)) for a, b in zip(p[:-1], p[1:]))
    foot = M.cylinder(SEATED + .01, FOOT_R, FOOT_R, 64).translate([0, 0, TUBE_TOP - SEATED])           # filed thin: a wall of .5 stays round it
    return out.trim_by_plane((0, 0, 1), TUBE_TOP) + foot


# ---- top: tube, pierced ball, neck
BALL_Z, BALL_R = 46.6, 2.66


TURNS = .37                                        # the tube's winding, one turn every
THREES = [-57, -19, 23, 61, 101, 141.5, 182, 222, 262.5]                           # the windows by the band: four read, the rest even
EYES = [2, 42, 81, 121, 162, 202, 242, 283, 322]                                    # the round eyes between them

HIGH = 54, ((2.66, .34, 1),)                        # latitude and wire rings of the second row above, and of the one below
DEEP = -37, ((2.66, .4, 1),)


def _on_ball(lon: float, lat: float, r: float) -> np.ndarray:
    la, lo = np.radians(lat), np.radians(lon)
    return r * np.array([np.cos(la) * np.sin(lo), -np.cos(la) * np.cos(lo), np.sin(la)]) + [0, 0, BALL_Z]


def _window(lon: float, lat: float, size: float, up: int) -> M:
    """A three-cornered window through the ball's wall, its point towards the pole `up`."""
    tri = [(-size / 2, -up * size * .32), (size / 2, -up * size * .32), (0, up * size * .5)]
    return M.hull_points(np.array([_on_ball(lon + np.degrees(x / (BALL_R * np.cos(np.radians(lat)))), lat + np.degrees(y / BALL_R), r)
                                   for r in (1.2, 3.4) for x, y in tri]))


def tube() -> M:
    """The tube with its winding of twisted wire, as relief."""
    z, th = np.linspace(49.3, 55.35, 330), np.linspace(0, 2 * np.pi, 300, endpoint=False)
    half = TURNS / 2
    u = (z[:, None] - th[None] / (2 * np.pi) * TURNS + half) % TURNS - half
    near = np.clip((z[:, None] - 53.5) / .6, 0, 1)
    near = near * near * (3 - 2 * near)                                # round the hook's foot the valleys are fuller: its wall; the photo's outline is smooth too
    q = .74 + .145 * near + (1 - .55 * near) * twist(u, th[None] * .8, half, 2 * np.pi * .8 / 9, 1)
    body = _closed(np.stack([q * np.sin(th), -q * np.cos(th), np.broadcast_to(z[:, None], q.shape)], -1))
    return body + rev([(0, 55.3), (.89, 55.3), (.95, 55.38), (.95, 55.57), (.89, 55.65), (0, 55.65)])


def top() -> M:
    c, up = np.array([0, 0, BALL_Z]), np.array([0, 0, 1.])
    out = ball(c, BALL_R, ROUND) + rev([(2.3, BALL_Z - .4), (2.655, BALL_Z - .4), (2.655, BALL_Z + .4), (2.3, BALL_Z + .4)])
    out += ring(c + up * .35, up, 2.63, .15, .6) + ring(c - up * .35, up, 2.63, .15, .6, -1)
    out += add(ring(_on_ball(a, 33, q), _on_ball(a, 33, 1) - c, wide, .13, pitch, hand)
               for a in EYES for q, wide, pitch, hand in ((2.66, .4, .56, 1), (2.58, .62, .56, -1)))
    for lat, rows in HIGH, DEEP:                                       # a second row in each half, each opening in its ring of wire
        out += add(ring(_on_ball(a, lat, q), _on_ball(a, lat, 1) - c, wide, .115, .56, hand) for a in (THREES if lat > 0 else EYES) for q, wide, hand in rows)
    out -= ball(c, BALL_R - .65, 96)
    eyes = add(rod(_on_ball(a, 33, 2.5), _on_ball(a, 33, 1) - c, 3, .8, n=96) for a in EYES)                # a web of .5 stays between eye and window
    holes = [_window(a, 19.5, .9, 1) - eyes for a in THREES] + [_window(a, -19.5, .95, -1) for a in THREES]       # a window stops at the rope
    for angles, lat, wide in ((EYES, 33, .285), (THREES, HIGH[0], .24), (EYES, DEEP[0], .3)):      # out to the wire: a ledge beside it is a slit
        holes += [rod(_on_ball(a, lat, 2.3), _on_ball(a, lat, 1) - c, 2.0, wide, n=96) for a in angles]
    out -= add(holes)
    out += grains(c, up, 2.56, 20, .25)
    out += rev([(0, 48.7), (1.3, 48.7), (1.12, 49.0), (1.02, 49.3), (1.0, 49.9), (.7, 49.9), (.7, 50), (0, 50)]) + tube()
    out += rev([(.6, 43.1), (1.3, 43.1), (1.3, 44.6), (.6, 44.6)]) + key(42.3, 43.4, 1.3)
    out -= rod((0, 0, 43.5), up, 3.4, .78)                             # the ball's way out, through its wall and the neck
    return out - rod((0, 0, TUBE_TOP), up, 2 * SEATED, FOOT_R + .02)                       # room for the solder


def key(z0: float, z1: float, r: float) -> M:
    """The peg, out of sight inside the ring, that lets two castings meet in one turn only; its notch runs right through the ring."""
    return rod((0, -r / 2 - .35, (z0 + z1) / 2), (0, 0, 1), z1 - z0, 9, n=64) ^ M.cube((.9, r - .7, 9), True).translate([0, -r / 2 - .35, (z0 + z1) / 2])


# ---- cages
UP = dict(low=[0, 33, 72, 126, 180, -129, -78, -38], top=[1, 46, 88, 134, 180, -136, -90, -45], wide=[2.33, 2.0, 2.25, 2.2, 2.25, 2.3, 2.2, 2.25])
LOW = dict(top=[4, 43, 88, 133, 180, -137, -90, -42], low=[3, 46, 90, 135, 180, -135, -90, -44], wide=[2.25, 2.15, 2.3, 2.2, 2.3, 2.2, 2.25, 2.3])


def _bar(a0, r0, z0, a1, r1, z1, hands, pitch: float) -> tuple[M, np.ndarray, np.ndarray, np.ndarray]:
    """A bar from (angle, radius, height) to another on its outer face, four twisted wires side by side on a solid back:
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
    wire = np.minimum((u / (2 * r) + 2).astype(int), 3)
    high = twist((u - (wire - 1.5) * 2 * r)[None], s[:, None] + wire * .11, r, pitch, np.array(hands)[wire][None])
    high[(s < .2) | (s > long - .2)] = r                                          # plain ends, so that the seats have no teeth
    back = np.array([BAR / 2, BAR / 2 - .22, .22 - BAR / 2, -BAR / 2])                  # the strip reaches under the outer wires: over its edge they are knives
    rows = np.zeros((len(s), len(u) + 4, 3))
    rows[:, :, 0] = np.r_[u, back]
    rows[:, :-4, 1], rows[:, -4:, 1] = high - r, -r - np.array([.05, BASE, BASE, .05])
    rows[:, :, 2] = s[:, None]
    m = _closed(rows, np.array([[0, -r - BASE / 2, 0], [0, -r - BASE / 2, long]]))
    return m.transform(np.c_[np.cross(n, d), n, d, p]), p, d, n


def _disc(p, n, wide: float, lean) -> M:
    """A thin round disc flat on the bar's outer face at p, leaning as a hand lays it."""
    low = rod(p + n * (PROUD - .22 - .21), n + lean, .42, wide / 2 - .3, wide / 2)      # its back tapers: the rim looks thin
    return low + rod(p + n * (PROUD - .11), n + lean, .23, wide / 2)


ROPE_TOP = 34.78                                   # of the cup's upper rope


def _cage(foot, head, rows, near_foot, near_head, small, hands, pitch, rng) -> tuple[M, tuple[M, M]]:
    """(the bars with their discs, the gaps in the rope of the cup beside the large discs, and the small bead each rope end is melted to)"""
    bars, discs, places, knobs = [], [], [], []
    for a0, a1, wide, hand in zip(rows['low' if head[1] > foot[1] else 'top'], rows['top' if head[1] > foot[1] else 'low'], rows['wide'], hands):
        b, p, d, n = _bar(a0, *foot, a1, *head, hand, pitch)
        long = np.linalg.norm(at(a1) * head[0] + [0, 0, head[1]] - p)
        bars.append(b)
        for along, w in ((near_foot, wide), (long - near_head, small + rng.uniform(-.06, .06))):
            discs.append(_disc(p + d * along, n, w, rng.normal(0, .035, 3)))
            if along == near_foot:
                q = p + d * along
                half = np.sqrt(max((w / 2) ** 2 - ((q[2] - ROPE_TOP) / d[2]) ** 2, 0)) + .06
                side = at(np.degrees(np.arctan2(q[0], -q[1])))
                places.append(M.cube((2 * half, 2, 1), True).transform(np.c_[[-side[1], side[0], 0], side, [0, 0, 1], side * 5.8 + [0, 0, ROPE_TOP]]))
                turn = np.degrees(np.arctan2(half + .15, 5.62))
                where = np.degrees(np.arctan2(q[0], -q[1]))
                knobs += [ball(at(where + e * turn) * 5.62 + [0, 0, 34.53], .2, 48) for e in (-1, 1)]
    return add(bars + discs), (add(places), add(knobs))


A, B, C = (1, 1, 1, 1), (-1, 1, -1, 1), (1, -1, 1, -1)
TWISTS_UP = [A, B, A, C, A, B, A, A]               # front bar all one way, the one right of it mixed; the unseen ones as the seen
TWISTS_LOW = [C, C, B, C, B, C, B, B]              # herringbone


def upper_cage() -> tuple[M, tuple[M, M]]:
    out, places = _cage((5.335, 34.58), (2.2, 42.2), UP, .947, -.3, 1.68, TWISTS_UP, .64, np.random.default_rng(SEED))
    out += rev([(1.5, 41.4), (2.25, 41.4), (2.2, 42.3), (2.1, 43.3), (2.02, 43.75), (1.85, 44.0), (1.35, 44.0), (1.35, 43.1), (1.05, 43.1), (1.05, 42.4), (1.5, 42.4)])
    turn = 2 * np.pi / 15
    bead = lambda a: np.array([2.0 * np.sin(a), -2.0 * np.cos(a), 43.72])
    out += add(M.hull(ball(bead(k * turn), .2) + ball(bead((k + .64) * turn), .2)) for k in range(15))                 # long beads, as on the photo
    return out, places


def lower_cage() -> M:
    out, _ = _cage((4.85, 25.6), (2.4, 17.4), LOW, 1.3, .35, 2.25, TWISTS_LOW, .5, np.random.default_rng(SEED + 1))
    return out + rev([(1.0, 16.9), (2.25, 16.9), (2.4, 17.3), (2.5, 18.3), (1.75, 18.3), (1.7, 17.7), (1.0, 17.7)])


# ---- cup: uneven pinched folds, as cloth is gathered
WAIST = 30.35
PROFILE = [(34.2, 5.55), (33.5, 6.0), (32.5, 6.85), (31.6, 7.5), (30.8, 7.95), (30.25, 8.17), (29.3, 7.72), (28.6, 7.2), (27.6, 6.5), (26.7, 5.6), (25.9, 5.1)]
SEEN = [-77, -63, -52, -41, -31.8, -19.3, -7.5, 3.7, 14.9, 25.9, 34, 45.9, 55.5, 69.9]      # the folds at the waist, read on the photo

BEDS = (33.54, 5.82), (26.67, 5.48)                 # height and radius of the smooth wire under the upper rope and over the lower one
FURROW, SOFT, BACK, FOLD = (.62, .46), .05, .5, .14   # a pleat's depth at the belly and by the ropes, how round its edges are, mm, its flat back as part of its width, and how round the fold at the widest line


def folds() -> np.ndarray:
    """(angle, drift in degrees above and below) of each furrow, in order round the cup; behind, the same unevenness."""
    rng = np.random.default_rng(SEED)
    gap = np.diff(SEEN)
    unseen = rng.choice(gap, 19)
    unseen *= (360 - SEEN[-1] + SEEN[0]) / unseen.sum()
    a = np.r_[SEEN, SEEN[-1] + np.cumsum(unseen)[:-1]]
    return np.c_[a, rng.normal(0, .9, len(a)), rng.normal(0, .7, len(a))]


def cup(wall: float, rope_ends: tuple[M, M]) -> M:
    """Pleats of folded sheet from rope to rope: flat backs with crisp edges, a V between two, all broken in one fold at the widest line."""
    gaps, knobs = rope_ends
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
        deep = FURROW[1] + (FURROW[0] - FURROW[1]) * np.exp(-((z[k] - 29.9) / 1.3) ** 2)
        dent[k] = nd.gaussian_filter1d(deep * np.clip((x - BACK) / (1 - BACK), 0, 1), SOFT / (r[k] * 2 * np.pi / m), mode='wrap')
    outer = r[:, None] - dent
    inner = _inside(outer, z, 2 * np.pi / len(th), wall)
    def skin(q):
        return np.stack([q * np.sin(th), -q * np.cos(th), np.broadcast_to(z[:, None], q.shape)], -1)
    body = _closed(skin(outer)) - _closed(skin(inner))
    body -= rev([(0, 25), (4.3, 25), (4.3, 27), (0, 27)]) + rev([(0, 33), (4.95, 33), (4.95, 35), (0, 35)])
    up = (0, 0, 1)
    body += rev([(4.85, 33.5), (5.84, 33.5), (5.55, 34.66), (4.85, 34.66)]) + rev([(4.2, 25.5), (4.98, 25.5), (5.285, 25.63), (5.56, 26.7), (4.2, 26.7)])
    for (z0, r0), (z1, r1), count in (((33.73, 5.787), (34.53, 5.633), 45), ((25.69, 5.278), (26.49, 5.492), 42)):
        body += ring((0, 0, z0), up, r0, .18) + ring((0, 0, z1), up, r1, .18, hand=-1) - gaps
        body += grains(np.array([0, 0, (z0 + z1) / 2]), up, (r0 + r1) / 2 + .02, count, .27)             # the grains sink .05 into both ropes: less, and a slit stays
    for z0, r0 in BEDS:                                                          # a smooth wire fills the slit between rope and ribs
        body += M.revolve(m3d.CrossSection.circle(.17, 32).translate((r0, z0)), 256)
    return body + knobs + M.revolve(m3d.CrossSection.circle(.14, 32).translate((4.97, 33.5)), 256)           # out of sight, in the corner under the rim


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
ROW6 = dict(at=(-40, 21, 80, 141, 200, 260), R=2.65, z=14.2, r=1.95, ring=1.685, boss=1.25, down=24, cave=1.12, deep=.72, room=1.5, wide=2.9, grains=20, grain=.265)
THREE_BALLS = (-52, 68, 188)
ROW3 = dict(at=(-3, 102, -130), R=1.2, z=10.35, r=1.85, ring=1.625, boss=1.2, down=28, cave=1.04, deep=.6, room=1.25, wide=1.25, grains=18, grain=.275)


def first(a: float) -> float:
    """Where a ring of grains starts: another place on every bead."""
    return float(np.radians(a * 7.3 % 23))


def _bossed(row: dict, light: bool) -> tuple[M, M]:
    """The row's beads, each a drum with a boss in a raised ring, and the hollows that open into the stem's bore."""
    solid, hollow = [], []
    for a in row['at']:
        t = np.radians(row['down'])
        n = at(a) * np.cos(t) - [0, 0, np.sin(t)]
        c = at(a) * row['R'] + [0, 0, row['z']]
        face = c + n * row['r'] * .66
        solid += [M.hull(ball(c, row['r']) + rod(face, n, .1, row['ring'] - .12)), rod(face + n * .1, n, .4, row['ring'] - .18, row['ring'] - .13),
                  ball(face + n * .25, row['boss']), grains(face + n * .27, n, row['ring'] - .2, row['grains'], row['grain'], first(a)),
                  *(ring(c + n * k, n, (row['r'] ** 2 - k * k) ** .5, .17, hand=h) for k, h in ((.78, 1), (.36, -1)))]
        cave = row['r'] - .67 if light else row['cave']
        hollow += [ball(c, cave), ball(c + n * row['deep'], min(cave - .06, 1.1)), ball(face + n * .25, row['boss'] - .65), rod(c * [.5, .5, 1], [*c[:2], 0], row['R'], min(.5, row['cave']))]
    room = row['wide'] if light else row['room']                                 # wide: no thin web is left between two hollows
    return add(solid), add(hollow) + M.cylinder(1.4, room, room, 64, True).translate([0, 0, row['z']])


def drop(light: bool = False) -> M:
    (six, six_in), (three, three_in) = _bossed(ROW6, light), _bossed(ROW3, light)
    out = six + three + rev([(0, 5.3), (1.1, 5.3), (1.17, 6), (1.17, 9), (1.3, 10), (1.75, 12), (1.9, 16.9), (0, 16.9)])
    out += add(ball(at(a) * 1.4 + [.25, 0, 6.75], 1.24) for a in THREE_BALLS)
    out += rod(at(-10) * 3.72 + [0, 0, 16.1], at(-10) + [0, 0, .12], .5, 1.1) + rod(at(-10) * 2.8 + [0, 0, 16.0], at(-10), 1.8, .5)
    out += rod(at(4) * 2.45 + [0, 0, 7.75], at(4) + [0, 0, .1], .5, .74) + rod(at(4) * 1.7 + [0, 0, 7.6], at(4), 1.5, .4)
    out += ball(at(-10) * 2.0 + [0, 0, 12.1], .75)                     # the small grain under the two front beads
    lean = np.array([.42, 0, 0])
    z = np.linspace(2.95, 5.5, 40)
    out += rev([(0, 2.95), *np.c_[PchipInterpolator([2.95, 3.6, 4.25, 4.9, 5.5], [.92, 1.17, 1.23, 1.13, .8])(z), z], (0, 5.5)]).translate(lean)
    out += rev([(0, .5), (.45, .5), (.75, 2.0), (.95, 2.5), (1.0, 3.05), (0, 3.05)]).translate(lean) + ball(lean + [0, 0, .54], .54)
    out += add(ball(at(51.4 * k + 12) * .93 + lean + [0, 0, 2.05], .4) for k in range(7))
    out += add(ball(at(90 * k + 40) * .6 + lean + [0, 0, 1.35], .38) for k in range(4))
    out += M.cylinder(1.1, 1.5, 1.5, 96).translate([0, 0, 16.7]) + key(16.4, 17.8, 1.7)          # the lower cage slips over this collar
    out = add(p for p in out.decompose() if p.volume() > 0)                # pockets shut in between the beads are gold, not air
    out -= six_in + three_in + rod((0, 0, 13.5), (0, 0, 1), 9.8, .85) + M.cylinder(3, .5, .5, 48).translate([0, 0, 6.2])
    return out - add(ball(at(a) * 1.4 + [.25, 0, 6.75], .58) + rod(at(a) * .7 + [.12, 0, 6.75], at(a) + [.18, 0, 0], 1.4, .5) for a in THREE_BALLS)


FINEST = .13                                       # no slit narrower: twice the pixel of the 65 micron printers


def _closed_up(m: M) -> M:
    """The part with the chance slits between a grain, a wire and a wall filled. Before the seats are cut, so that no filling stands in one."""
    return crevices.close_solid(m, [], None, FINEST / SCALE + .01)[0]


def _drawn(light: bool) -> dict[str, M]:
    """Each part as it is drawn, in its place, from the top; they sink into each other where they are soldered."""
    high, gaps = upper_cage()
    parts = dict(hook=hook(), top=top(), upper_cage=high, cup=cup(WALL['light' if light else 'standard'] / SCALE, gaps),
                 lower_cage=lower_cage(), drop=drop(light))
    return {k: m if k == 'hook' else _closed_up(m.simplify(.0002 if k == 'cup' else .0006)) for k, m in parts.items()}                # coarser tears the cup's highlights and flattens the grains


def castings(light: bool = False) -> tuple[dict[str, M], M]:
    """(each part with the seats of its neighbours cut, the hook too, which is not cast; the soldered piece without the hook)."""
    parts = _drawn(light)
    joined = add(m for k, m in parts.items() if k != 'hook').decompose()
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
