"""Clay moved and flattened until its landmarks lie where the customer's photo shows them.

    at = pick(clay, cam, clay_px)                                  # an eye corner, a nose tip, on the clay as it is now ...
    clay, report = move(clay, cam, {'nose': (at[0], photo_px[0]), 'eye': (at[1], photo_px[1])}, reach=3, hold=still)
    clay, report = flatten(clay, cam, outline_px, soft=.3)         # a melted plate, a cut plane

Both work after `clay.model`. Give all marks in one `move`: each one reads the field between grid points, which wears crisp
edges a little.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.spatial.distance import cdist

from . import clay as C
from .camera import Camera
from .flat_plate import FLOOR_MM

MAX_SLOPE = 0.6              # mm of movement gained per mm: 1 folds the clay, and past this it is stretched over 2.5 times,
                             # too much for the rays of `pick` to stop at its skin
OFF_SKIN_MM = 0.1            # a mark further off the skin than this was not picked on this clay
SETTLED = 1e-3               # grid steps: the way back to where a place came from is known this well
ROUNDS = 40                  # each brings it nearer by MAX_SLOPE or better
CHUNK = 100_000              # places worked on at once


# ---------------------------------------------------------------- moving

@dataclass(frozen=True)
class _Pull:
    """How far each place of the clay moves: smooth, exact at the marks, 0 at the held places and past `reach` of every
    mark."""
    marks: np.ndarray
    held: np.ndarray         # only those within reach of a mark: the others stay anyway
    reach: float
    weights: np.ndarray      # one row per mark, then per held place

    @classmethod
    def through(cls, marks: np.ndarray, moves: np.ndarray, held: np.ndarray, reach: float) -> _Pull:
        held = held[(cdist(held, marks) < reach).any(1)]
        centres = np.vstack([marks, held])
        want = np.vstack([moves, np.zeros_like(held)])
        return cls(marks, held, reach, np.linalg.solve(_bump(cdist(centres, centres) / reach), want))

    def __call__(self, points: np.ndarray) -> np.ndarray:
        parts = np.array_split(points, len(points) // CHUNK + 1)
        return np.concatenate([self._at(p) for p in parts])

    def _at(self, p: np.ndarray) -> np.ndarray:
        near = _bump(cdist(p, self.marks) / self.reach)
        if not len(self.held):
            return near @ self.weights
        both = np.hstack([near, _bump(cdist(p, self.held) / self.reach)]) @ self.weights
        return both * (1 - np.prod(1 - near, axis=1))[:, None]       # a held place's own bump ends where the marks' do

    def slope(self, points: np.ndarray) -> np.ndarray:
        """The most that the movement changes per mm at each place, over all directions."""
        e = 1e-3 * self.reach
        turn = np.stack([self(points + d) - self(points - d) for d in e * np.eye(3)], -1) / (2 * e)
        return np.linalg.norm(turn, ord=2, axis=(1, 2))

    def came_from(self, points: np.ndarray, within: float) -> np.ndarray:
        """Where the clay that lies at these places after the move lay before it."""
        p, busy = points.copy(), np.arange(len(points))
        for _ in range(ROUNDS):
            new = points[busy] - self(p[busy])
            off = np.abs(new - p[busy]).max(1)
            p[busy] = new
            busy = busy[off > within]
            if not len(busy):
                break
        return p


def _bump(r: np.ndarray) -> np.ndarray:
    """1 at 0, 0 from 1 on, smooth (Wendland's C2 function: bumps round any set of places can be solved for)."""
    r = np.minimum(r, 1)
    return (1 - r) ** 4 * (4 * r + 1)


def move(clay: C.Clay, cam: Camera, marks: dict[str, tuple[object, object]], reach: float,
         hold=()) -> tuple[C.Clay, dict]:
    """Landmarks pulled under the photo's pixels that show them, the clay round them with them.

    marks: name -> (place on the clay's skin in mm, from `pick`; photo pixel). Each moves across the line of sight, its
    depth stays. reach: mm round each mark over which the movement runs out to nothing; one mark alone can move 0.28 of it.
    hold: places (mm) that must not move, a few on each part to be kept.

    The report gives, per mark, `moved_mm`, `miss_mm` (from its pixel, now) and `off_skin_mm` (the new skin from it)."""
    names, p, px, held = _read(clay, marks, reach, hold)
    pull = _Pull.through(p, _to_pixels(cam, p, px), held, reach)
    _refuse_fold(pull, names)
    new = _carry(clay, pull, p, reach)
    return new, _landed(new, cam, names, p, p + pull(p), px)


def deepen(clay: C.Clay, cam: Camera, marks: dict[str, tuple[object, float]], reach: float,
           hold=()) -> tuple[C.Clay, dict]:
    """Places pushed or pulled along the line of sight: depth and thickness, which one photo cannot show (read them off
    a second view, a stated size or the piece's kind). `move` is for across the picture.

    marks: name -> (place on the clay's skin in mm, from `pick`; mm, + towards the lens, - away). reach, hold: as in
    `move`; one mark alone can move 0.28 of `reach`. Hold places on the far face to thicken or thin a part instead of
    carrying both faces along.

    The report gives, per mark, `moved_mm` and `thick_mm`: the metal behind the moved skin, along the line of sight. A
    push that thins a mark below FLOOR_MM is refused. Only the marks are measured: run the casting check on the piece."""
    if not all(len(m) == 2 and np.ndim(m[1]) == 0 and np.isfinite(m[1]) for m in marks.values()):
        raise ValueError(f'marks are name -> (place in mm, mm towards the lens), got {marks}')
    flat = {n: (place, cam.project(np.asarray(place, float))[0]) for n, (place, _) in marks.items()}
    names, p, px, held = _read(clay, flat, reach, hold)
    lens, _ = cam.rays(px)
    away = (p - lens) / np.linalg.norm(p - lens, axis=1)[:, None]           # from the lens into the piece
    mm = np.array([marks[n][1] for n in names], float)
    pull = _Pull.through(p, -away * mm[:, None], held, reach)
    _refuse_fold(pull, names)
    new = _carry(clay, pull, p, reach)
    now = p + pull(p)
    report = {}
    for name, was, place, way, by in zip(names, p, now, away, mm):
        before, after = _behind(clay, was, way), _behind(new, place, way)
        if after < min(before - clay.step, FLOOR_MM):
            raise ValueError(f'mark {name!r}: the wall would be {after:.2f} mm thick (it is {before:.2f}), under '
                             f'{FLOOR_MM} mm: move it less, or leave the far face free so that it comes along')
        report[name] = {'moved_mm': round(float(by), 3), 'thick_mm': round(after, 3)}
    return new, report


def _behind(clay: C.Clay, place: np.ndarray, way: np.ndarray) -> float:
    """mm of metal from the skin at `place` on along `way`."""
    t = np.arange(clay.step / 2, float(np.linalg.norm(np.ptp(clay.bounds, axis=0))), clay.step / 2)
    out = np.nonzero(clay.distance(place + t[:, None] * way) > 0)[0]
    out = out[t[out] > clay.step]                                           # the skin itself reads about 0
    return float(t[out[0]]) if len(out) else float(t[-1])


def _carry(clay: C.Clay, pull: _Pull, p: np.ndarray, reach: float) -> C.Clay:
    """The clay after the movement."""
    new = _roomy(clay, pull)
    field = new.field.copy()
    x, y, z = C._window(new, np.stack([p.min(0) - reach, p.max(0) + reach]))
    for i in range(x.start, x.stop, 40):                                   # slabs: the places alone are 6 x the field
        win = (slice(i, min(i + 40, x.stop)), y, z)
        q = C._places(new, win).reshape(-1, 3)
        near = (cdist(q, p) < reach).any(1)
        part = field[win].reshape(-1)
        part[near] = clay.distance(pull.came_from(q[near], SETTLED * clay.step))
        field[win] = part.reshape(field[win].shape)
    return replace(new, field=field)


def _read(clay: C.Clay, marks: dict, reach: float, hold) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    if not marks:
        raise ValueError('no marks: give {name: (place on the clay in mm, photo pixel)}')
    if not reach >= 4 * clay.step:
        raise ValueError(f'reach {reach} mm is under 4 grid steps of {clay.step} mm: give the size of the part that moves')
    for name, mark in marks.items():
        if len(mark) != 2 or np.shape(mark[0]) != (3,) or np.shape(mark[1]) != (2,) or not np.isfinite(np.r_[mark[0], mark[1]]).all():
            raise ValueError(f'mark {name!r} is {mark}: give ((x, y, z) in mm, (x, y) in photo pixels)')
    names = list(marks)
    p, px = (np.array([marks[n][k] for n in names], float) for k in (0, 1))
    off = np.abs(clay.distance(p))
    if off.max() > OFF_SKIN_MM:
        i = int(off.argmax())
        raise ValueError(f'mark {names[i]!r} lies {off[i]:.2f} mm off the clay\'s skin: take its place with `pick` on this clay')
    held = np.unique(np.asarray(hold, float).reshape(-1, 3), axis=0)
    for q, what in ((p, 'mark'), (held, 'held place')):
        gap = cdist(p, q)
        if q is p:
            np.fill_diagonal(gap, np.inf)
        if gap.size and gap.min() < clay.step:
            i, j = np.unravel_index(gap.argmin(), gap.shape)
            other = repr(names[j]) if q is p else q[j].round(2).tolist()
            raise ValueError(f'mark {names[i]!r} lies on {what} {other}: leave one of them out')
    return names, p, px, held


def _to_pixels(cam: Camera, p: np.ndarray, px: np.ndarray) -> np.ndarray:
    """The way of each place across the line of sight to where its pixel shows it."""
    now, depth = cam.project(p)
    across = (px - now) * ((cam.dist - depth) / cam.focal)[:, None]
    return across * [1, -1] @ cam.rot[:2]


def _refuse_fold(pull: _Pull, names: list[str]) -> None:
    centres = np.vstack([pull.marks, pull.held])
    every = pull.reach / 10                              # the movement is smooth over a quarter of the reach
    ball = np.stack(np.meshgrid(*[np.arange(-10, 11) * every] * 3), -1).reshape(-1, 3)
    ball = ball[np.linalg.norm(ball, axis=1) < pull.reach]
    between = (pull.marks[:, None] + centres).reshape(-1, 3) / 2           # two close marks tear most between them
    places = np.vstack([(pull.marks[:, None] + ball).reshape(-1, 3), between])
    slope = pull.slope(places)
    if slope.max() <= MAX_SLOPE:
        return
    at = places[slope.argmax()]
    far = np.linalg.norm(centres - at, axis=1)
    near = [i for i in np.argsort(far) if far[i] < pull.reach][:2]
    who = ' and '.join(repr(names[i]) if i < len(names) else f'the held place {centres[i].round(2).tolist()}' for i in near)
    if not any(i < len(names) for i in near):
        who += f', by mark {names[int(np.argmin(far[:len(names)]))]!r}'
    raise ValueError(f'the clay would fold or tear at {at.round(1).tolist()}, near {who}: the movement changes by {slope.max():.2f} mm per '
                     f'mm there, {MAX_SLOPE} is the most. Check these clicks; if they are right, give a larger `reach` than '
                     f'{pull.reach} mm, or leave out one of two that lie close together and go different ways')


def _roomy(clay: C.Clay, pull: _Pull) -> C.Clay:
    """The same clay, on a larger grid if metal moves out of this one."""
    box = np.stack([pull.marks.min(0) - pull.reach, pull.marks.max(0) + pull.reach])
    _, skin = C._near_surface(clay, box, clay.step)
    skin = skin + pull(skin)
    lo, hi = clay.bounds
    room = 2 * clay.step
    if (skin.min(0) > lo + room).all() and (skin.max(0) < hi - room).all():
        return clay
    big = C._grown(clay, np.stack([skin.min(0), skin.max(0)]))
    new = np.ones(big.field.shape, bool)                 # `_grown` fills these with one large number: a cliff in the field
    new[tuple(slice(a, a + n) for a, n in zip(np.rint((lo - big.lo) / clay.step).astype(int), clay.field.shape))] = False
    at = np.nonzero(new)
    return C._moved(big, at, clay.distance(big.lo + np.stack(at, -1) * big.step).astype(np.float32))


def _landed(new: C.Clay, cam: Camera, names: list[str], was: np.ndarray, now: np.ndarray, px: np.ndarray) -> dict:
    seen, depth = cam.project(now)
    miss = np.linalg.norm(seen - px, axis=1) * (cam.dist - depth) / cam.focal
    moved, off = np.linalg.norm(now - was, axis=1), np.abs(new.distance(now))
    return {n: {'moved_mm': round(float(a), 3), 'miss_mm': round(float(b), 3), 'off_skin_mm': round(float(c), 3)}
            for n, a, b, c in zip(names, moved, miss, off)}


# ---------------------------------------------------------------- flattening

def flatten(clay: C.Clay, cam: Camera, outline_px, strength: float = 1.0, soft: float = 0.3) -> tuple[C.Clay, dict]:
    """The skin inside an outline traced on the photo pulled onto the plane that fits it best. strength: 1 = quite flat,
    0.5 = bumps half as high. soft: mm inside the outline over which it begins; nothing outside the outline moves.

    The report gives the skin's rms distance from the plane before and after, read inside the soft border, and how much
    metal came off or was laid on at most (mm). The wall behind is not checked."""
    if not 0 < strength <= 1 or not soft > 0:
        raise ValueError(f'strength {strength} is over 0 and at most 1, soft {soft} mm is over 0')
    part = C.patch(clay, cam, outline_px, soft)
    part = replace(part, inside=part.inside - soft / 2)                    # a patch's border lies half outside its outline
    skin = part.skin.points[part.weight(part.skin.points) > .999]
    if len(skin) < 10:
        raise ValueError(f'nothing is left of this outline inside its soft border of {soft} mm: trace a larger one or give a smaller `soft`')
    middle, n = _plane(skin, cam)
    off = (skin - middle) @ n
    lean = n @ cam.towards_viewer
    if np.abs(off).max() > lean * C.PATCH_DEEP / 2:
        raise ValueError(f'the skin in this outline lies up to {np.abs(off).max():.2f} mm off one plane that leans {np.degrees(np.arccos(lean)):.0f} '
                         f'degrees from the line of sight; {lean * C.PATCH_DEEP / 2:.2f} mm is the most there. Trace one face only, inside its edges')
    at, p = C._near_surface(clay, part.bounds, np.inf)
    w = part.weight(p)
    use = w > 0
    at, p, w = tuple(k[use] for k in at), p[use], w[use]
    front = clay.normal(p) @ n > -.5                                       # not the far side of a thin wall
    at, p, w = tuple(k[front] for k in at), p[front], w[front]
    old = clay.field[at]
    new = C._moved(clay, at, (old + strength * w * ((p - middle) @ n - old)).astype(np.float32))
    after = C._hits(new, cam, cam.project(skin)[0])
    after = (after[np.isfinite(after).all(1)] - middle) @ n
    return new, {'rms_before_mm': round(_rms(off), 4), 'rms_after_mm': round(_rms(after), 4),
                 'cut_mm': round(strength * max(float(off.max()), 0), 3), 'raised_mm': round(strength * max(float(-off.min()), 0), 3)}


def _plane(points: np.ndarray, cam: Camera) -> tuple[np.ndarray, np.ndarray]:
    """The plane nearest to these places: (a place on it, its normal on the viewer's side)."""
    middle = points.mean(0)
    n = np.linalg.svd(points - middle, full_matrices=False)[2][2]
    return middle, n if n @ cam.towards_viewer > 0 else -n


def _rms(off: np.ndarray) -> float:
    return float(np.sqrt(np.mean(off ** 2)))
