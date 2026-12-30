"""Locks, folds and lobes that grow out of a form, as swept sections in a distance field.

    field = lay(base, seen, field, [Lock(line_px, back, lead, high, ...), ...], cam)      # from the lowest to the highest

    out = clay_of_the_form; locked = on(out, lay(base, seen, out.field, locks, cam))

The one tool for hair, mane, feathers, leaf-like folds and scrolled lobes (`clay.masses` is for broad forms: cheek, brow,
body). Its line is the CREST, traced on the photo from root to tip (it may curl), and the section either side of it
differs: one side lies under its neighbour, the other over, so neighbours share rounded valleys.

One example, two locks of a mane, the second over the first:

    form = clay.model(clay.load('head.stl'), clay.Pose(1.0, np.eye(3), np.zeros(3), np.zeros(0)), step=.07)
    under = Lock([(752, 880), (840, 745), (1020, 600), (1130, 420)], back=[1.6, 1.4, .5], lead=[.9, .8, .35],
                 high=[.6, 1.2, .6], tip=2)
    over = Lock([(642, 905), (700, 735), (850, 612), (948, 495)], back=[1.5, 1.6, .3], lead=[.95, .85, .25],
                high=[.65, 1.4, .5], side='right', tip=1.5)
    base = ground(form)
    field = lay(base, form, base.field, [under, over], cam)                # lowest first; cam reads the pixels
    metal, report = finish(on(base, field, even=1.0))                       # mended; refused if teeth are left

Measured limits: at a .07 mm step, on `ground`, a crest ripples under 0.005 mm (0.04 on the grid's own distances); unevened, two locks keep 13 edges over 60 degrees at CRISP
and 137 at .07, with even=.7 0 and 2; a whole head of 23
locks keeps 202 to 297 at even=.7, 67 to 138 at 1.0 and 46 to 56 at 1.4 (mesh steps .1 and .06); 8 locks on a 25 mm head take about 70 s; a lock
narrower than 3 steps is not drawn. An eye is `eye`; a mane or a cut leaf is curved parallel locks, a leaf two or three short ones whose
roots lie inside a big one, lower than it, tips past its end. Punched matting: `clay.punch`.

      crest (0, high)
        .--.                back: a long hollow flank that dives under the neighbour that lies over it
     .-'    `.              lead: a short full flank that rolls over the neighbour under it and turns back below
  _-'        )  lead        root: the blend with the metal round it is wide at the root and crisp (`crisp` mm) further on
 back       /
Heights are read from `base`, the plain form, along its own skin, so that a lock follows the form however it curves.
"""
from __future__ import annotations

import pickle
from dataclasses import dataclass, replace

import numba as nb
import numpy as np
from PIL import ImageDraw
from scipy.interpolate import PchipInterpolator, splev, splprep
from scipy.ndimage import binary_erosion, gaussian_filter, gaussian_filter1d, zoom
from scipy.spatial import cKDTree

from bench import clay, facets

SAMPLES = 500
DEEP = 1.2                    # mm the body of a lock runs on under the base's skin
NEAR = .6                    # mm under the base's skin where the field is still worked out
CRISP = .18                   # mm of blend where two locks meet: at .07 the valley is saw teeth on a .06 grid, at .25 the folds go dull
SMOOTH_N = 1.2                # mm over which the skin's direction is evened out along a line


@dataclass(frozen=True)
class Lock:
    line: object              # px of its crest (or mm, three numbers a point), from root to tip
    back: object              # mm from the crest to the edge that lies under, one number or one per line point
    lead: object              # mm from the crest to the edge that lies over
    high: object              # mm of the crest over the base's skin
    side: str = 'right'       # the lead lies to the 'right' or 'left' of the line, seen from outside, going to the tip
    root: float = .5          # mm of blend at the root
    grow: float = .3          # share of the length over which the root's blend runs out into the crisp one
    hollow: float = .5        # 0: the back flank is full; 1: a deep hollow
    ridge: float = 0          # 0: a round crest; 1: both flanks run straight up to a narrow one
    under: float = .22        # share of `lead` that the edge turns back under itself
    strands: tuple = ()       # (place on the back flank 0..1, depth as a share of high)
    crisp: float = CRISP
    tip: float = 1.2          # mm over which the tip narrows and sinks to a point
    heel: float = .8          # the same at the root, 0 where it runs on
    run_on: bool = False      # the root runs on over the skin, out of the photo's sight, until the plane z = 0


def _template(k: Lock) -> tuple[np.ndarray, np.ndarray]:
    """The section's outline: across (-1 back edge, +1 lead edge) and up (1 = crest; below 0 it runs on under the skin)."""
    x = np.linspace(-1, 0, 34)
    full = np.sqrt(np.clip(1 - x ** 2, 0, 1))
    s = 1 + x
    hollow = s * s * (3 - 2 * s) ** 1.0
    hollow = (1 - k.ridge) * hollow + k.ridge * s ** 1.6
    up = (1 - k.hollow) * full + k.hollow * hollow
    for at, deep in k.strands:
        up = up - deep * np.exp(-((x + at) / .075) ** 2) * np.minimum(1, 4 * s)
    a = np.linspace(0, np.pi / 2, 16)[1:]
    knee = .38                                                                  # the widest place of the lead, share of the height
    lx = np.sin(a)
    ly = knee + (1 - knee) * ((1 - k.ridge) * np.cos(a) + k.ridge * (1 - lx))
    b = np.linspace(0, 1, 7)[1:]
    tx, ty = 1 - k.under * b ** 1.5, knee * (1 - b)
    return np.r_[x, lx, tx], np.r_[up, ly, ty]


@nb.njit(parallel=True, cache=True)
def _section(u, v, i, back, lead, high, tx, ty, deep):
    """Signed distance in the section's plane to the outline scaled at each point's own place along the line."""
    out = np.empty(len(u))
    n = len(tx) + 2
    for q in nb.prange(len(u)):
        w0, w1, h = back[q], lead[q], high[q]
        best, inside = 1e9, False
        px, py = tx[0] * w0, -deep
        ax, ay = px, py
        for j in range(1, n + 1):
            if j <= len(tx):
                x = tx[j - 1]
                bx, by = x * (w0 if x < 0 else w1), ty[j - 1] * h
            elif j == len(tx) + 1:
                bx, by = tx[-1] * w1, -deep
            else:
                bx, by = px, py
            ex, ey = bx - ax, by - ay
            fx, fy = u[q] - ax, v[q] - ay
            l = ex * ex + ey * ey
            t = 0. if l < 1e-14 else min(1., max(0., (fx * ex + fy * ey) / l))
            d = (fx - t * ex) ** 2 + (fy - t * ey) ** 2
            best = min(best, d)
            if (ay > v[q]) != (by > v[q]) and u[q] < ex * (v[q] - ay) / (by - ay) + ax:
                inside = not inside
            ax, ay = bx, by
        out[q] = -np.sqrt(best) if inside else np.sqrt(best)
    return out


def _curve(points: np.ndarray, n: int = SAMPLES) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(points, float)
    tck, u = splprep(p.T, s=0, k=min(3, len(p) - 1))
    return np.stack(splev(np.linspace(0, 1, n), tck), 1), u


def _onto(base: clay.Clay, p: np.ndarray) -> np.ndarray:
    for _ in range(4):
        p = p - base.distance(p)[:, None] * base.normal(p)
    return p


def place(base: clay.Clay, seen: clay.Clay, cam, k: Lock) -> tuple[np.ndarray, np.ndarray]:
    """(the crest line's feet on the base, the share of the line at which each given point lies)."""
    line, u = _curve(k.line)
    if line.shape[1] == 2:                                                      # px; a line given as (x, y, z) is in mm
        line = clay._hits(seen, cam, line)
    miss = np.isnan(line[:, 0])
    if miss.any():
        raise ValueError(f'{int(miss.sum())} of {len(line)} places of the lock from {k.line[0]} miss the form, first '
                         f'at share {miss.argmax() / len(line):.2f}')
    line = gaussian_filter1d(_onto(base, line), 3, axis=0, mode='nearest')
    if k.run_on:
        more = _run_on(base, line)
        a, b = (np.linalg.norm(np.diff(q, axis=0), axis=1).sum() for q in (more, line))
        line, u = np.vstack([more[:-1], line]), np.r_[0, (a + u[1:] * b) / (a + b)]
        line = gaussian_filter1d(line, 6, axis=0, mode='nearest')
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        line = np.stack([np.interp(np.linspace(0, s[-1], SAMPLES), s, line[:, j]) for j in range(3)], 1)
    return _onto(base, line), u


def _run_on(base: clay.Clay, line: np.ndarray, step: float = .08) -> np.ndarray:
    """From z = 0 along the skin to the line's first place, in the line's own direction there."""
    p, way = line[0], clay._unit(line[0] - line[25])
    out = [p]
    while p[2] > 0:
        n = base.normal(p[None])[0]
        down = -clay._unit(np.eye(3)[2] - n[2] * n) if abs(n[2]) < .999 else way
        way = clay._unit((way - (way @ n) * n) * .93 + .07 * down)                 # it turns square to the middle plane
        p = _onto(base, (p + step * way)[None])[0]
        out.append(p)
        if len(out) > 300:
            raise ValueError(f'the root from {line[0].round(1).tolist()} does not reach the middle plane')
    out[-1] = out[-1] * [1, 1, 0]
    return np.array(out[::-1])


def ground(form: clay.Clay, within: float = 2.5) -> clay.Clay:
    """The form to lay locks on: its distances measured from its skin again, `within` mm out. A clay built from a mesh
    knows them well only next to the skin; further out they are off by some 0.03 mm and ripple, and a lock, which stands
    on them, would carry that on its crest."""
    bounds = np.stack([form.lo, form.lo + (np.array(form.field.shape) - 1) * form.step])
    at, p = clay._near_surface(form, bounds, within)
    field = form.field.copy()
    field[at] = clay._distances(form, at, p, within)
    return replace(form, field=field)


def lay(base: clay.Clay, seen: clay.Clay, field: np.ndarray, locks, cam, mirrored: bool = False,
        keep: dict | None = None) -> np.ndarray:
    """The field with the locks joined to it one after another. seen: the form at the height of the crests, on which the
    photo's pixels are read (the base is sunk under it). mirrored: each also on the other side of the plane z = 0.
    keep: a dict of yours, kept between calls on the same base, seen and cam: only a lock that changed is worked out again."""
    facets._owed.add('locks')
    field = field.copy()
    for k in locks:
        key = pickle.dumps((k, mirrored))
        done = None if keep is None else keep.get(key)
        if done is None:
            c, u = place(base, seen, cam, k)
            done = [_one(base, k, c * [1, 1, z], u, k.side if z > 0 else {'right': 'left', 'left': 'right'}[k.side])
                    for z in ((1, -1) if mirrored else (1,))]
            if keep is not None:
                keep[key] = done
        for win, at, dist, blend in done:
            part = field[win]
            old = part[at]
            mix = np.maximum(blend - np.abs(old - dist), 0)
            part[at] = np.minimum(old, dist) - mix ** 2 / (4 * blend)
    return field


def which(base: clay.Clay, seen: clay.Clay, locks, cam, places, mirrored: bool = False, keep: dict | None = None) -> list:
    """For each place in mm (a thin wall's, a tooth's): the index of the lock that makes the skin there, the one whose own
    surface runs nearest to it or deepest round it; None where no lock reaches. keep: as for `lay`."""
    keep, owed = {} if keep is None else keep, set(facets._owed)
    lay(base, seen, base.field, locks, cam, mirrored, keep)
    facets._owed.intersection_update(owed)                                    # only asked, nothing sculpted
    cells = np.clip(np.rint((np.asarray(places, float) - base.lo) / base.step).astype(int), 0,
                    np.array(base.field.shape) - 1)
    best, found = np.full(len(cells), np.inf), [None] * len(cells)
    for i, k in enumerate(locks):
        for win, at, dist, blend in keep[pickle.dumps((k, mirrored))]:
            own = np.full(base.field[win].shape, np.inf, np.float32)
            own[at] = dist
            for n, cell in enumerate(cells - [w.start for w in win]):
                if (cell >= 0).all() and (cell < own.shape).all() and own[tuple(cell)] < min(best[n], np.max(blend)):
                    best[n], found[n] = own[tuple(cell)], i
    return found


def compare(photo, cam, traced: dict, base: clay.Clay, seen: clay.Clay, locks, read_on, form: clay.Clay | None = None,
            mirrored: bool = False) -> tuple:
    """The lines traced on a photo against the build's own, from that photo's camera, in mm. traced: {name: [pixels]};
    a name beginning 'outline' is held against the edge of `form` as the camera sees it, every other against the crests
    of `locks` (drawn on the photo of `read_on`). With no locks (a build that has none: [], base and seen None) the
    crests are read off `form` itself: across each traced line the nearest place, within 1.5 mm, where the skin bends
    hardest, outwards for a crest, inwards for a name beginning 'valley'; none there counts as 1.5. Returns (report, picture): the report has for each traced line its
    median_mm and p95_mm and the nearest lock, and `untraced_locks`, those no traced line runs along (strands the photo
    does not have); the picture is the photo with the traced lines red and the build's cyan, each lock numbered."""
    def dense(line):
        line = np.asarray(line, float)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        return np.stack([np.interp(np.arange(0, s[-1], 2.0), s, line[:, k]) for k in range(2)], 1)

    crests = []
    for k in locks:
        feet, _ = place(base, seen, read_on, k)
        high = np.atleast_1d(np.asarray(k.high, float))
        high = np.interp(np.linspace(0, 1, len(feet)), np.linspace(0, 1, len(high)), high)
        top = feet + seen.normal(feet) * high[:, None]
        for z in ((1, -1) if mirrored else (1,)):
            crests.append(dense(cam.project(top * [1, 1, z])[0]))
    of = np.repeat(np.arange(len(locks)), 2 if mirrored else 1)
    out = photo.convert('RGB').copy()
    draw = ImageDraw.Draw(out)
    for n, line in zip(of, crests):
        draw.line([tuple(q) for q in line], fill=(0, 255, 255), width=3)
        draw.text(tuple(line[0]), str(n), fill=(255, 255, 0))
    trees, rim = [cKDTree(c) for c in crests], None
    report, along = {}, set()
    for name, line in traced.items():
        pts = dense(line)
        draw.line([tuple(q) for q in pts], fill=(255, 0, 0), width=2)
        if form is None and (name.startswith('outline') or not len(locks)):
            raise ValueError(f'{name!r}: an outline, or a compare without locks, needs `form`')
        if name.startswith('outline'):
            if rim is None:
                rim = cKDTree(_rim(form, cam))
            d, lock = rim.query(pts)[0], None
        elif not len(locks):
            d, found = _bends(form, cam, pts, name.startswith('valley'))
            lock = None
            for q in found:
                draw.ellipse([*(q - 2), *(q + 2)], fill=(0, 255, 255))
        else:
            each = np.array([tree.query(pts)[0] for tree in trees])
            best = int(np.median(each, axis=1).argmin())
            d, lock = each[best], int(of[best])
            own = cKDTree(pts)
            along |= {int(n) for n, c in zip(of, crests) if np.median(own.query(c)[0]) < 1.0 * cam.px_per_mm}
            along.add(lock) if np.median(d) < 1.5 * cam.px_per_mm else None
        d = d / cam.px_per_mm
        report[name] = {'median_mm': round(float(np.median(d)), 2), 'p95_mm': round(float(np.percentile(d, 95)), 2), 'lock': lock}
    return {'traced': report, 'untraced_locks': sorted(set(range(len(locks))) - along)}, out


BEND = 1.0                              # per mm: a skin turning on more than a 1 mm radius is no traced crest or valley


def _bends(form: clay.Clay, cam, pts: np.ndarray, valley: bool, far: float = 1.5) -> np.ndarray:
    """For each pixel of a traced line, the pixels to the nearest crest (or valley) of the form across it; and where the
    ones found lie."""
    along = np.gradient(pts, axis=0)
    across = np.stack([-along[:, 1], along[:, 0]], 1) / np.linalg.norm(along, axis=1, keepdims=True)
    r = np.arange(-far, far + 1e-9, .05)                                                                        # mm
    p = clay._hits(form, cam, (pts[:, None] + across[:, None] * r[None, :, None] * cam.px_per_mm).reshape(-1, 2))
    seen = np.isfinite(p).all(1)
    n = np.zeros_like(p)
    n[seen] = form.normal(p[seen])
    p, n = p.reshape(len(pts), len(r), 3), n.reshape(len(pts), len(r), 3)
    step = p[:, 2:] - p[:, :-2]
    bend = ((n[:, 2:] - n[:, :-2]) * step).sum(-1) / np.maximum((step ** 2).sum(-1), 1e-12)                  # 1 / mm
    bend = gaussian_filter1d(np.nan_to_num(bend), 2, axis=1) * (-1 if valley else 1)
    peak = (bend[:, 1:-1] > BEND) & (bend[:, 1:-1] >= bend[:, :-2]) & (bend[:, 1:-1] >= bend[:, 2:])
    away = np.where(peak, np.abs(r[2:-2]), far)                                  # none: as far as was looked
    best = away.argmin(1)
    at = pts + across * (r[2:-2][best] * cam.px_per_mm)[:, None]
    return away.min(1) * cam.px_per_mm, at[peak.any(1)]


def _rim(form: clay.Clay, cam, px: float = 4.0) -> np.ndarray:
    """The pixels on the edge of the form as the camera sees it."""
    ends = cam.project(np.stack(np.meshgrid(*form.bounds.T), -1).reshape(-1, 3))[0]
    lo, hi = np.floor(ends.min(0)) - px, np.ceil(ends.max(0)) + px
    xy = np.stack(np.meshgrid(np.arange(lo[0], hi[0], px), np.arange(lo[1], hi[1], px)), -1)
    inside = np.isfinite(clay._hits(form, cam, xy.reshape(-1, 2))[:, 0]).reshape(xy.shape[:2])
    return xy[inside & ~binary_erosion(inside)]


def _one(base, k: Lock, c, u, side: str) -> tuple:
    """One lock's own distances: (the window of cells, the cells, their distance, their blend)."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    even = np.linspace(0, s[-1], SAMPLES)
    share = np.interp(even, s, np.linspace(0, 1, SAMPLES))
    c = np.stack([np.interp(even, s, c[:, j]) for j in range(3)], 1)
    gap = even[1]
    d = clay._unit(gaussian_filter1d(np.gradient(c, axis=0), 2, axis=0, mode='nearest'))
    n = clay._unit(gaussian_filter1d(base.normal(c), SMOOTH_N / gap / 2, axis=0, mode='nearest'))
    across = clay._unit(np.cross(d, n)) * (1 if side == 'right' else -1)

    def along(v):
        v = np.broadcast_to(np.asarray(v, float), (len(u),)) if np.ndim(v) == 0 else np.asarray(v, float)
        return PchipInterpolator(np.linspace(0, 1, len(v)) if len(v) != len(u) else u, v)(share)
    ends = np.ones(SAMPLES)
    for far, mm in ((even[-1] - even, k.tip), (even, 0 if k.run_on else k.heel)):
        if mm:
            ends *= np.sqrt(np.clip(1 - np.clip(1 - far / mm, 0, 1) ** 2, 0, 1))
    back, lead, high = (along(q) * ends for q in (k.back, k.lead, k.high))
    room = max(back.max(), lead.max()) + .4
    lo = np.maximum(((c.min(0) - room - high.max() - base.lo) / base.step).astype(int), 0)
    hi = np.minimum(((c.max(0) + room + high.max() - base.lo) / base.step).astype(int) + 1, base.field.shape)
    win = tuple(slice(a, b) for a, b in zip(lo, hi))
    v = base.field[win]
    at = np.nonzero((v > -NEAR) & (v < high.max() + .5))
    p = base.lo + (np.stack(at, -1) + lo) * base.step
    v = v[at].astype(float)
    # nearest place of the line across the skin: the height over the skin must not pull it
    foot = p - v[:, None] * base.normal(p)
    far, i = cKDTree(c).query(foot, distance_upper_bound=room + .3, workers=-1)
    ok = np.isfinite(far)
    at, v, foot, i = tuple(a[ok] for a in at), v[ok], foot[ok], i[ok]
    off = foot - c[i]
    on = (off * d[i]).sum(1)
    x = (off * across[i]).sum(1)
    x = np.sign(x) * np.sqrt(np.maximum((off ** 2).sum(1) - on ** 2, 0))
    t = np.clip(even[i] + on, 0, even[-1])
    past = np.maximum(np.maximum(even[i] + on - even[-1], -(even[i] + on)), 0) * ((i == 0) | (i == SAMPLES - 1))
    take = lambda q: np.maximum(np.interp(t, even, q), .02)
    tx, ty = _template(k)
    dist = _section(x, v, i, take(back), take(lead), take(high), tx, ty, DEEP)
    dist = np.where(past > 0, np.hypot(np.maximum(dist, 0), past), dist)
    q = np.clip(t / even[-1] / max(k.grow, 1e-6), 0, 1)
    blend = k.crisp + (k.root - k.crisp) * (1 - q * q * (3 - 2 * q))
    return win, at, dist, blend


def ball(base: clay.Clay, seen: clay.Clay, field: np.ndarray, cam, px, half: float, high: float, crisp: float = CRISP,
         mirrored: bool = False) -> np.ndarray:
    """An eyeball or a bead: a dome of `half` mm across its middle that stands `high` mm over the base's skin."""
    at = np.array([px], float)
    c = _onto(base, at if at.shape[1] == 3 else clay._hits(seen, cam, at))[0]
    out = field.copy()
    for z in (1, -1) if mirrored else (1,):
        at, p = clay._near_surface(base, np.stack([c * [1, 1, z] - 2 * half - high, c * [1, 1, z] + 2 * half + high]), high + .5)
        v = base.field[at]
        side = np.linalg.norm(p - v[:, None] * base.normal(p) - c * [1, 1, z], axis=1)
        r = max(half, high)                                       # of a sphere sunk until it stands `high` over the skin
        d = np.hypot(side * r / half, v - (high - r)) - r
        old = out[at]
        out[at] = np.minimum(old, d) - np.maximum(crisp - np.abs(old - d), 0) ** 2 / (4 * crisp)
    return out


# The sculptor's eye on the kada head, for a ball of 1.5 mm half width: (back, lead, high) along each lid
LOWER_LID = ([.4, .8, 1.0, 1.0, .8, .4], [.12, .3, .4, .4, .3, .12], [.5, .85, 1.0, 1.0, .85, .5])
UPPER_LID = ([.35, .7, 1.05, 1.15, 1.0, .7, .3], [.15, .4, .6, .65, .5, .3, .12], [.55, .95, 1.3, 1.42, 1.3, .95, .5])


def _towards(line, place) -> str:
    """The side of a line drawn on the photo on which a place lies, seen going to the line's end."""
    p = np.asarray(line, float)
    way = p[len(p) // 2 + 1] - p[len(p) // 2 - 1]
    return 'right' if np.dot([-way[1], way[0]], np.asarray(place, float) - p[len(p) // 2]) > 0 else 'left'   # y runs down


def eye(base: clay.Clay, seen: clay.Clay, field: np.ndarray, cam, ball_px, lower_px, upper_px, half: float = 1.5,
        mirrored: bool = False) -> np.ndarray:
    """An eye: a ball `half` mm across its middle sunk into the base, the lower lid, then the upper lid, higher, over the
    ball and past both corners. Draw each lid's crest from corner to corner; its lead turns to the ball by itself. The
    lids' sizes are the sculptor's, in step with the ball. Draw the upper lid's ends beyond the lower's."""
    times = half / 1.5
    field = ball(base, seen, field, cam, ball_px, half, times, mirrored=mirrored)
    lids = []
    for line, (back, lead, high), rest in ((lower_px, LOWER_LID, dict(hollow=.45, under=.3, root=.15, heel=1.5, tip=1.8)),
                                           (upper_px, UPPER_LID, dict(hollow=.35, under=.35, root=.2, heel=2.0, tip=2.0))):
        rest['heel'], rest['tip'] = rest['heel'] * times, rest['tip'] * times
        lids.append(Lock(line, *(list(np.multiply(q, times)) for q in (back, lead, high)), side=_towards(line, ball_px), **rest))
    return lay(base, seen, field, lids, cam, mirrored=mirrored)


# On the sculptor's head built at .08 mm, the folds' edges stray from their own smooth line by 12.8 um (median), 48 um
# (95 %); resampled here, 6.1 and 38, for 140 s; built at .04, 5.7 and 33, for 350 s.
HAND_OVER_STEP = .045


def finish(form: clay.Clay, wanted=()) -> tuple:
    """The hand-over of a sculpted skin, before any CAD cut (bore, seats, prongs come after): `clay.finish`, its valleys
    mended, refused if saw teeth are left. wanted: [(place, radius mm)] round creases that are meant (a rosette's cuts).
    A grid coarser than HAND_OVER_STEP is first worked twice as fine between its points (cubic): the edges of the folds
    wobble with the grid's step, not with the triangles. Returns (metal, report)."""
    if form.step > HAND_OVER_STEP:
        n = np.array(form.field.shape)
        form = replace(form, field=zoom(form.field, (2 * n - 1) / n, order=3).astype(np.float32), step=form.step / 2)
    metal, report = clay.finish(form, rounds=0)                 # evened once, below, after the mend
    rough = metal.vertices.view(np.ndarray).copy()
    metal = facets.mend(metal, 1.5 * form.step, wanted)         # one step leaves a whole head's last teeth
    metal = facets.even(metal, form, hold=np.any(metal.vertices != rough, axis=1))
    facets.refuse_teeth(metal, wanted)
    facets._owed.clear()
    return metal, report | {'teeth': facets.teeth(metal, wanted=wanted)['count'], 'volume_mm3': round(float(metal.volume), 2)}


def on(form: clay.Clay, field: np.ndarray, even: float = 0.0) -> clay.Clay:
    """The form with this field. even: cells over which the field is evened, the last step of a head of locks: 1.0 as
    the sculptor uses it takes most saw teeth out of the valleys (`facets.teeth` counts them) and rounds every edge as much."""
    if even:
        evened = gaussian_filter(field.astype(np.float32), even)
        if form.edges:
            evened += clay._held(form, even * form.step, form.edges) * (field - evened)
        field = evened
    return replace(form, field=field.astype(np.float32))
