"""The edge of a traced cut as a graver leaves it: long clean curves between sharp corners, without the photo's grain.

    clean, moved = graver.fair(loop, keep_mm=0.04)         # a closed edge in mm; how far each point went, mm
    graver.ripple(clean)                                   # peak to trough of the waves left along it, mm
"""
from __future__ import annotations

import itertools

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

STEP_MM = 0.02           # between two points of an edge
KEEP_MM = 0.04           # an edge stays this near to where the photo has it
NOISE_MM = 0.18          # and this near where the photo's edge is noise
WAVE_MM = (0.2, 0.45)    # the waves an eye reads as a trembling line
ROUNDS = 60
STIFF = 100.0             # how much an even curve is worth against the photo's grain
CORNER_DEG = 45
SPAN_MM = 0.16           # a corner is all turned within this
SHARE = 0.6              # ... and holds this much of the turn within three times that
STEP_LONG_MM = 0.60       # a crumb or a spur on an edge is no longer than this
STEP_HIGH_MM = 0.14       # ... and no higher
BLUNT_MM = 0.12          # so far beside a corner the photo's edge is rounded and is not followed
TIGHT = 400.0            # a bowl that is named follows the photo this much more firmly than a long edge does
LONGER = 12              # points a curve runs on past its corner, to meet the next
HOLLOW = 0.15            # a dot's side is hollow or full by no more than this part of its length
REACH_MM = 0.16          # ... and no further than this from the photo's own corner
DOT_OFF_MM = 0.06        # nine tenths of a dot's edge lie this near to its four sides


def even(loop, step: float = STEP_MM) -> np.ndarray:
    """A closed loop with its points evenly apart."""
    p = np.asarray(loop, float)
    p = np.vstack([p, p[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = max(int(round(s[-1] / step)), 12)
    at = np.arange(n) * s[-1] / n
    return np.c_[np.interp(at, s, p[:, 0]), np.interp(at, s, p[:, 1])]


def _third(n: int, closed: bool) -> sparse.csc_matrix:
    """The change of bend from point to point: nought on every even curve, not at a corner."""
    if closed:
        i = np.arange(n)
        return sum(sparse.csc_matrix((np.full(n, c), (i, (i + k) % n)), (n, n)) for k, c in zip((-1, 0, 1, 2), (-1.0, 3.0, -3.0, 1.0)))
    return sparse.diags((-1.0, 3.0, -3.0, 1.0), (0, 1, 2, 3), shape=(n - 3, n)).tocsc()


def _even_curve(p0: np.ndarray, loose: np.ndarray, closed: bool, keep_mm: float, stiff: float, tight=None) -> np.ndarray:
    d = _third(len(p0), closed)
    tight = np.zeros(len(p0), bool) if tight is None else tight
    least = np.where(loose, 1e-7, np.where(tight, TIGHT, 1.0))
    hold, p, bend = least, p0, np.ones(d.shape[0])
    for _ in range(ROUNDS):
        a = sparse.diags(hold) + stiff * d.T @ sparse.diags(bend) @ d
        p = splu(a.tocsc()).solve(hold[:, None] * p0)
        bend = 1 / (np.linalg.norm(d @ p, axis=1) + 1e-5)      # few places carry all the change of bend
        off = np.linalg.norm(p - p0, axis=1)
        far = np.where(loose, NOISE_MM, .8 * keep_mm)
        hold = np.clip(hold * np.clip(off / far, .8, 2.5), least, 1e7)
    if not np.linalg.norm(p - p0, axis=1).max() < 5 * NOISE_MM:
        raise ValueError('the edge left its loop: the curve could not be solved')
    return p


def corners(p: np.ndarray) -> np.ndarray:
    """Where a faired closed edge (points STEP_MM apart) turns by CORNER_DEG or more within SPAN_MM, the sides beside it
    running straight on: a bend turns as fast beside its middle, and is none."""
    n = len(p)
    way = np.roll(p, -1, 0) - p
    ang = np.arctan2(way[:, 1], way[:, 0])
    turn = np.angle(np.exp(1j * (ang - np.roll(ang, 1))))
    near, wide = (min(int(round(w / 2 / STEP_MM)), n // 8) for w in (SPAN_MM, 3 * SPAN_MM))
    over = lambda k: np.abs(sum(np.roll(turn, i) for i in range(-k, k + 1)))
    here, all_ = over(near), over(wide)
    ok = (here >= np.radians(CORNER_DEG)) & (here >= SHARE * all_)
    found = []
    for i in np.argsort(-here):
        if ok[i] and all(min(abs(i - j), n - abs(i - j)) * STEP_MM > SPAN_MM for j in found):
            found.append(int(i))
    return np.sort(found).astype(int)


def steps(p: np.ndarray, at: np.ndarray) -> list[tuple[int, int]]:
    """(first, last) index of each run of corners that goes out and comes back: a crumb of wax or a spur on an edge that
    runs on the same way behind it. A stroke's end turns one way and is none; a tooth of a letter is higher."""
    n, k, r = len(p), len(at), int(round(.12 / STEP_MM))
    if k < 2:
        return []
    way = lambda i, j: np.arctan2(*(p[j % n] - p[i % n])[::-1])
    wrap = lambda a: np.angle(np.exp(1j * a))
    found, used = [], set()
    for size in (4, 3, 2):
        for j in range(k if k > size else (1 if k == size else 0)):
            run = [int(at[(j + m) % k]) + n * ((j + m) // k) for m in range(size)]
            if used & {i % n for i in run} or (run[-1] - run[0]) * STEP_MM > STEP_LONG_MM or run[-1] - run[0] > n / 3:
                continue
            a, b = run[0] - 1, run[-1] + 1
            turn = [wrap(way(i, i + r // 2) - way(i - r // 2, i)) for i in run]
            u = p[b % n] - p[a % n]
            if min(turn) * max(turn) >= 0 or abs(wrap(way(b, b + 2 * r) - way(a - 2 * r, a))) > np.radians(35):
                continue
            w = p[np.arange(a, b + 1) % n] - p[a % n]
            line = p[a % n] - p[(a - 2 * r) % n]
            line = line / np.linalg.norm(line)
            if np.abs(w[:, 0] * line[1] - w[:, 1] * line[0]).max() < STEP_HIGH_MM and u @ line > 0:
                found.append((run[0], run[-1]))
                used |= {i % n for i in run}
    return found


def fair(loop, keep_mm: float = KEEP_MM, free=(), sharp=(), stiff: float = STIFF, at=None, bowls=()) -> tuple[np.ndarray, np.ndarray]:
    """(edge, moved): the loop as few even curves that run on until they meet in sharp corners. Off the corners it stays
    within keep_mm of the loop. moved: mm each point of the result is from the loop. free: (x, y, radius) places that are
    the photo's noise (a spur, a crumb of wax), where the edge need not follow it and has no corner.
    sharp: (x, y) places on the edge where the photo has a corner that was not found. at: the corners' indices on even(loop)
    when they are known. bowls: (x, y, radius) places the photo shows round: a small letter's eye or bowl turns as fast as a
    corner and would be cut square; `pockets` names them."""
    p0 = even(loop)
    n = len(p0)
    loose = np.zeros(n, bool)
    for x, y, r in free:
        loose |= np.hypot(*(p0 - (x, y)).T) < r
    tight = np.zeros(n, bool)
    for x, y, r in bowls:
        tight |= np.hypot(*(p0 - (x, y)).T) < r
    round_ = _even_curve(p0, loose, True, .6 * keep_mm, stiff, tight)   # the rest of keep_mm is the sides' between corners
    turns = corners(_even_curve(p0, loose, True, keep_mm / 2, 1.0)) if at is None else np.asarray(at, int)
    if at is None:
        turns = turns[~loose[turns]]
        turns = turns[~tight[turns]]
        for x, y in sharp:
            i = int(np.argmin(np.hypot(*(p0 - (x, y)).T)))
            turns = np.sort(np.r_[turns[np.minimum(abs(turns - i), n - abs(turns - i)) * STEP_MM > SPAN_MM / 2], i])
        out = steps(p0, turns)
        if out:
            for a, b in out:
                loose[np.arange(a - 3, b + 4) % n] = True
                turns = turns[~np.isin(turns, np.arange(a, b + 1) % n)]
            round_ = _even_curve(p0, loose, True, .6 * keep_mm, stiff, tight)   # the rest of keep_mm is the sides' between corners
    if not len(turns):
        round_ = _even_curve(p0, loose, True, keep_mm, stiff, tight)
        return round_, cKDTree(p0).query(round_)[0]
    parts, blunt = [], int(round(BLUNT_MM / STEP_MM))
    for a, b in zip(turns, np.r_[turns[1:], turns[0] + n]):
        i = np.arange(a, b + 1)
        q, off = round_[i % n], np.zeros(len(i), bool)
        m = min(blunt, (len(i) - 5) // 2)
        if m > 0:                                         # the photo rounds a corner: what is beside it tells where it was
            off[:m] = off[-m:] = True
        if len(i) < 8:
            parts.append(np.linspace(q[0], q[-1], max(len(i), 2)))
            continue
        ends = np.vstack([np.repeat(q[:1], LONGER, 0), q, np.repeat(q[-1:], LONGER, 0)])
        parts.append(_even_curve(ends, np.r_[np.ones(LONGER, bool), off, np.ones(LONGER, bool)], False, keep_mm / 2, stiff,
                                 np.r_[np.zeros(LONGER, bool), tight[i % n] & ~off, np.zeros(LONGER, bool)]))
    k = len(parts)
    start, stop, points = [0] * k, [len(q) for q in parts], [None] * k
    for j in range(k):
        a, b, c = parts[j - 1], parts[j], p0[turns[j]]
        met = _cross(a[len(a) // 2:], b[:(len(b) + 1) // 2], c)
        if met:
            met = met[0] + len(a) // 2, met[1], met[2]
        if met and np.linalg.norm(met[2] - c) < REACH_MM:
            stop[j - 1], start[j], points[j] = met[0] + 1, met[1] + 1, met[2]
        else:
            stop[j - 1] = min(stop[j - 1], int(np.argmin(np.linalg.norm(a - c, axis=1))))
            start[j], points[j] = int(np.argmin(np.linalg.norm(b - c, axis=1))) + 1, c
    p = np.vstack([np.vstack([points[j][None], parts[j][start[j]:stop[j]]]) for j in range(k)])
    return p, cKDTree(p0).query(p)[0]


POCKET_MM = (0.2, 0.6)   # from corner to corner round a small piece of ground
POCKET_DEG = 105


def pockets(edge) -> list[tuple[np.ndarray, float]]:
    """[(middle, width mm)]: where two corners next to each other turn round one small piece of ground. A square end of ground
    does so and so does a letter's round bowl that was cut square: a check by area passes both, so look at each on the photo.
    The cut lies inside a loop that runs against the clock, as `outlines` and m3d.CrossSection have it."""
    q = np.asarray(edge, float)
    way = np.diff(np.vstack([q[-1:], q, q[:1]]), axis=0)
    long = np.linalg.norm(way, axis=1)
    turn = np.angle(np.exp(1j * np.diff(np.arctan2(way[:, 1], way[:, 0]))))
    i, s = np.flatnonzero(np.abs(turn) > np.radians(28)), np.cumsum(long[:-1])
    found = []
    for a, b in zip(i, np.roll(i, -1)):
        far = (s[b] - s[a]) % long[:-1].sum() if a != b else 0
        if max(turn[a], turn[b]) < 0 and POCKET_MM[0] <= far < POCKET_MM[1] and -np.degrees(turn[a] + turn[b]) >= POCKET_DEG:
            found.append(((q[a] + q[b]) / 2, float(np.linalg.norm(q[a] - q[b]))))
    return found


def dot(loop, at=None, sides=(4,), hollow=HOLLOW) -> tuple[np.ndarray, float] | None:
    """(edge, off): a dot as the graver sets it, four (or three) corners with a slight hollow or swell between them, and
    how near nine tenths of the loop lie to it, mm; None when no such figure is within
    DOT_OFF_MM. at: its corners read on the photo by eye, where wax or a shadow spoilt the loop; then it is always given.
    hollow: how far a side between corners read by eye may bend, as a part of its length; a star struck deep bends more."""
    p0 = even(loop, .01)
    n, best = len(p0), None
    tree = cKDTree(p0)
    for k in sides if at is None else (len(at),):
        spots = [] if at is not None else np.arange(0, n, max(n // 36, 1))
        for pick in itertools.combinations(spots, k):
            pick = np.array(pick)
            if np.diff(np.r_[pick, pick[0] + n]).min() < n * .12:
                continue
            q = p0[pick]
            big = abs(area(q))
            if best is None or big > best[0]:
                best = (big, pick)
        if at is not None:
            return _drawn(p0, np.asarray(at, float), hollow)
        curves = []
        for a, b in zip(best[1], np.r_[best[1][1:], best[1][0] + n]):
            i = np.arange(a, b + 1)
            cut = max(int(.22 * len(i)), 2)
            q = p0[i[cut:-cut] % n]
            o, u = q.mean(0), p0[b % n] - p0[a % n]
            u = u / np.linalg.norm(u)
            v = np.array([-u[1], u[0]])
            x, y, w = (q - o) @ u, (q - o) @ v, np.ones(len(q))
            for _ in range(12):                           # the side most of the points lie on: a crumb of wax pulls nothing
                c = np.polyfit(x, y, 2 if len(q) > 8 else 1, w=w)
                w = 1 / np.sqrt(np.abs(y - np.polyval(c, x)) + .003)
            half = .75 * np.linalg.norm(p0[b % n] - p0[a % n])
            s = np.linspace(-half, half, 61)
            curves.append(o + s[:, None] * u + np.polyval(c, s)[:, None] * v)
        met = [_cross(curves[j - 1], curves[j], p0[best[1][j]]) for j in range(k)]
        if all(m is not None for m in met):
            p = np.vstack([np.vstack([met[j][2][None], curves[j][met[j][1] + 1:met[(j + 1) % k][0] + 1]]) for j in range(k)])
            near = cKDTree(even(p, .01)).query(p0)[0]
            off = float(np.percentile(near, 90))
            if off < DOT_OFF_MM and near.max() < 3 * DOT_OFF_MM and tree.query(p)[0].max() < 2 * DOT_OFF_MM:
                return p, float(off)
        best = None
    return None


def _drawn(p0: np.ndarray, at: np.ndarray, hollow: float) -> tuple[np.ndarray, float]:
    """A dot between corners read by eye: each side bends as the middle of the loop's own side does, by hollow at most."""
    o, sides = at.mean(0), []
    for a, b in zip(at, np.roll(at, -1, 0)):
        u = (b - a) / np.linalg.norm(b - a)
        v = np.array([-u[1], u[0]])
        x, y = (p0 - a) @ u / np.linalg.norm(b - a), (p0 - a) @ v
        mid = (abs(x - .5) < .22) & (y * np.sign((o - a) @ v) < .5 * abs((o - a) @ v))
        most = hollow * np.linalg.norm(b - a)
        bend = float(np.clip(np.median(y[mid]), -most, most)) if mid.sum() > 3 else 0.0
        t = np.linspace(0, 1, 25)[:-1]
        sides.append(a + t[:, None] * (b - a) + (4 * t * (1 - t) * bend)[:, None] * v)
    p = np.vstack(sides)
    return p, float(np.percentile(cKDTree(even(p, .01)).query(p0)[0], 90))


def _cross(a, b, near):
    d1, d2 = np.diff(a, axis=0)[:, None], np.diff(b, axis=0)[None]
    r = b[None, :-1] - a[:-1, None]
    cross = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
    den = cross(d1, d2)
    with np.errstate(divide='ignore', invalid='ignore'):
        t, u = cross(r, d2) / den, cross(r, d1) / den
    i, j = np.nonzero((t >= 0) & (t < 1) & (u >= 0) & (u < 1))
    if not len(i):
        return None
    at = a[i] + t[i, j][:, None] * (a[i + 1] - a[i])
    k = np.argmin(np.linalg.norm(at - near, axis=1))
    return int(i[k]), int(j[k]), at[k]


def area(q) -> float:
    """Of a closed loop; a hole's is under 0."""
    return .5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - q[:, 1] * np.roll(q[:, 0], -1)))


def ripple(loop) -> np.ndarray:
    """Along an edge, mm: peak to trough of what waves at WAVE_MM. Corners are left out: a corner is no wave."""
    p = even(loop)
    n = len(p)
    if n < 4 * WAVE_MM[1] / STEP_MM:
        return np.zeros(0)
    half = int(WAVE_MM[1] / STEP_MM)
    t = np.arange(-half, half + 1)
    basis = np.linalg.qr(np.vander(t / half, 4))[0]
    win = p[(np.arange(n)[:, None] + t) % n]
    left = win - np.einsum('ij,kj,nkd->nid', basis, basis, win)
    u = win[:, -1] - win[:, 0]
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    side = left[..., 0] * -u[:, None, 1] + left[..., 1] * u[:, None, 0]
    step = np.diff(win, axis=1)
    turn = np.abs(np.angle(np.exp(1j * np.diff(np.unwrap(np.arctan2(step[..., 1], step[..., 0]), axis=1)[:, ::5], axis=1)))).max(1)
    straight = np.linalg.norm(win[:, -1] - win[:, 0], axis=1) > .9 * 2 * half * STEP_MM
    return np.ptp(side, axis=1)[straight & (turn < np.radians(40))]
