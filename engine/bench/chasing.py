"""Chased and engraved ornament on a finished solid: cuts that are deep at the stem and fade at the tip, on a raised body.

    skin = bench.skin.tube(bore_r=30.0, section_r=4.0)
    vine = Stroke(skin.line([(-8, -1), (-3, 1.2), (4, .8), (8, -1)]), width=.7, depth=.45, rise=.4, rise_width=1.8)
    vein = Stroke(skin.line([(-3, 1.2), (-1, 2.4), (1, 2.6)]), width=.45, depth=.3, section='round')
    metal = chase(skin.section(-12, 12), [vine, vein])          # one closed body, of the type that was given
    seen(metal, vine)                                           # [.35, .2, .0]: depth measured at stem, middle and tip

A stroke's line is a `clay.Line`: from `skin.line`, `skin.traced`, `clay.trace_line` or `chase.on_clay`. It starts at the
stem. A width, depth or rise that is one number is the stroke's largest and is shaped by a profile (`along`); a list is mm
as they are, spread evenly along the line. All swellings are raised first and then all cuts are made, each as deep as asked
under the metal it then finds, so a vein drawn over a raised leaf is cut into the leaf.

Which tool: lines of one depth, finer than 0.2 mm (lashes, hatching): `clay.engrave`. Letters, trenches and strokes on a
flat face or a finger: `bench.relief`. Reading the photo's own grooves: `bench.chase`. Still on the clay: `clay.carve`.
"""
from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d

import repair

from .clay import LEFT_MM, MAX_ASPECT, Line, _unit
from .relief import RAISED_MAX, SHOWS_MIN, STROKE_MIN, SUNK_MAX

Values = float | Sequence[float] | np.ndarray
Solid = m3d.Manifold | trimesh.Trimesh

SECTIONS = ('v', 'round')    # a graver's cut; the mark of a round-nosed chasing punch
SIDES = ('under', 'left', 'right')
RIB_MM = 0.06                # between two sections of a cutter: well under the printer's 0.1 mm detail edge, smooth when polished
STEM_HOLDS = 0.1             # share of a 'stem' stroke that keeps its full depth before it fades
WIDTH_FADES = 0.6            # width = depth profile ** this: a graver that lifts out narrows later than it shallows
GONE_MM = 0.012              # a cut or swelling lower than this is left out: it would only make sliver facets
SINK_MM = 0.15               # how far a swelling reaches into the metal under it
FOOT_MM = 0.02               # its foot ends this far under the skin, so that no two faces coincide
OVER_MM = 0.3                # how far a cutter stands out over the highest metal
LEAN = 0.1                   # its walls open outwards by this over the skin: no undercut in a neighbour's swelling
LIE_MM = 0.2                 # a line further off the metal than this was drawn for another body
DOWN, ASIDE = (0,), (-50, 50)     # degrees from straight down: where metal must be left under and beside a cut
HAND_MM = 0.12               # how far a hand smooths the way of its tool over uneven metal
CRUMB_MM3 = 1e-3
SPECK_MM3 = 1e-9
ARC = np.linspace(0, np.pi, 11)
DOME = np.linspace(-1, 1, 17)


def _stem(t: np.ndarray) -> np.ndarray:
    return np.cos(np.pi / 2 * np.clip((t - STEM_HOLDS) / (1 - STEM_HOLDS), 0, 1)) ** 2


PROFILES: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    'stem': _stem,                                # full at the start, half at the middle, nothing at the tip
    'swell': lambda t: np.sin(np.pi * t),         # from nothing to full and back: a fur line, the belly of a leaf
    'even': np.ones_like,                         # full all along, both ends round
}


@dataclass(frozen=True, eq=False)
class Stroke:
    """width, depth: mm of the cut at the skin and under it; depth 0 leaves a swelling without a cut. rise: how high the
    raised body stands, `rise_width` wide (None: three times the cut). rise_side: the body lies 'under' the cut, or with
    its edge on the cut to the 'left' or 'right' of the way the line runs, seen from outside: one side of an outline.
    along: the profile of depth and rise, a name of PROFILES or shares 0..1; width_along, rise_along: their own, if any."""
    line: Line
    width: Values
    depth: Values
    rise: Values = 0.0
    section: str = 'v'
    along: str | Sequence[float] = 'stem'
    width_along: str | Sequence[float] | None = None
    rise_along: str | Sequence[float] | None = None
    rise_width: Values | None = None
    rise_side: str = 'under'
    name: str = ''


@dataclass(frozen=True, eq=False)
class _Ribs:
    """A stroke at the places where its sections stand."""
    name: str
    section: str
    p: np.ndarray            # on the line
    n: np.ndarray            # outward
    side: np.ndarray         # to the left of the way the line runs, seen from outside
    at: np.ndarray           # mm along
    closed: bool
    width: np.ndarray
    depth: np.ndarray
    rise: np.ndarray
    rise_width: np.ndarray
    shift: np.ndarray        # mm to the left from the cut to the middle of its swelling

    @property
    def place(self) -> Callable[[int], str]:
        return lambda i: f'{self.at[i]:.1f} mm along, at {self.p[i].round(1).tolist()}'


def _shares(profile, t: np.ndarray, closed: bool) -> np.ndarray:
    if isinstance(profile, str):
        if profile not in PROFILES:
            raise ValueError(f'profile {profile!r}: one of {tuple(PROFILES)}, or a list of shares from 0 to 1')
        if closed and profile != 'even':
            raise ValueError(f'a closed line has no tip for {profile!r} to fade at: along=\'even\', or a list')
        return PROFILES[profile](t)
    shares = _spread(profile, t, closed)
    if shares.min() < 0 or shares.max() > 1:
        raise ValueError('a profile given as a list holds shares from 0 to 1')
    return shares


def _spread(values, t: np.ndarray, closed: bool) -> np.ndarray:
    v = np.asarray(values, float)
    if v.ndim != 1 or len(v) < 2 or not np.isfinite(v).all():
        raise ValueError('a list along the line is two or more plain numbers')
    if closed and v[0] != v[-1]:
        raise ValueError('a list along a closed line ends with the value it starts with')
    return np.interp(t, np.linspace(0, 1, len(v)), v)


def _mm(value: Values, shares: np.ndarray | None, t: np.ndarray, closed: bool, what: str) -> np.ndarray:
    v = float(value) * shares if np.ndim(value) == 0 else _spread(value, t, closed)
    if not np.isfinite(v).all() or v.min() < 0:
        raise ValueError(f'{what} is 0 mm or more, everywhere')
    return v


def _ribs(stroke: Stroke, name: str) -> _Ribs:
    line = stroke.line
    if stroke.section not in SECTIONS or stroke.rise_side not in SIDES:
        raise ValueError(f'section {stroke.section!r} is one of {SECTIONS}, rise_side {stroke.rise_side!r} one of {SIDES}')
    p, n = np.asarray(line.points, float), np.asarray(line.normals, float)
    if p.shape != n.shape or p.ndim != 2 or p.shape[1] != 3 or len(p) < 4 or not np.isfinite([p, n]).all():
        raise ValueError('the line needs four or more points, each with its outward normal')
    walked = line.at_mm
    if (np.diff(walked) <= 0).any():
        raise ValueError('two points of the line coincide')
    if walked[-1] < STROKE_MIN:
        raise ValueError(f'the line is {walked[-1]:.2f} mm long: a dot, not a stroke')
    at = np.linspace(0, walked[-1], max(int(np.ceil(walked[-1] / RIB_MM)) + 1, 6))
    n = _unit(CubicSpline(walked, n)(at))
    p = CubicSpline(walked, p)(at)                                          # chords would make a tight curl a polygon
    t = at / at[-1]
    closed = line.closed
    depth = _mm(stroke.depth, _shares(stroke.along, t, closed) if np.ndim(stroke.depth) == 0 else None, t, closed, 'depth')
    # width and rise follow the depth, also one given as a list, unless they have a profile of their own
    fades = depth / depth.max() if np.ndim(stroke.depth) and depth.max() > 0 else _shares(stroke.along, t, closed)
    wide = fades ** WIDTH_FADES if stroke.width_along is None else _shares(stroke.width_along, t, closed)
    lifts = fades if stroke.rise_along is None else _shares(stroke.rise_along, t, closed)
    width = _mm(stroke.width, wide, t, closed, 'width')
    rise = _mm(stroke.rise, lifts, t, closed, 'rise')
    broad = _mm(3 * width if stroke.rise_width is None else stroke.rise_width, lifts ** WIDTH_FADES, t, closed, 'rise_width')
    if not closed:                                                          # a tool leaves a round end, never a square one
        cut_end, body_end = _round_ends(at, width), _round_ends(at, broad)
        width, depth, rise, broad = width * cut_end, depth * cut_end, rise * body_end, broad * body_end
    forward = _unit(np.gradient(p, at, axis=0))
    if closed:
        forward[0] = forward[-1] = _unit(p[1] - p[-2])
    side = _unit(np.cross(n, forward))
    shift = {'under': 0.0, 'left': .5, 'right': -.5}[stroke.rise_side] * broad
    return _Ribs(name, stroke.section, p, n, side, at, closed, width, depth, rise, broad, shift)


def _round_ends(at: np.ndarray, width: np.ndarray) -> np.ndarray:
    out = np.ones_like(at)
    for from_end, r in ((at, width[0] / 2), (at[-1] - at, width[-1] / 2)):
        r = min(r, at[-1] / 2)
        if r > 0:
            out *= np.sqrt(1 - np.clip(1 - from_end / r, 0, 1) ** 2)
    return out


# ---------------------------------------------------------------- what is refused before anything is built

def _size_faults(q: _Ribs) -> list[str]:
    out = []
    if q.depth.max() > 0:
        i = int(q.depth.argmax())
        if q.width.max() < STROKE_MIN:
            out.append(f'the cut is {q.width.max():.2f} mm at its widest: a cast line needs {STROKE_MIN} (CD-040)')
        if q.depth.max() < SHOWS_MIN:
            out.append(f'the cut is {q.depth.max():.2f} mm at its deepest: polishing takes about 0.1 (CD-050), so under {SHOWS_MIN} '
                       'it reads as flat')
        if q.depth.max() > SUNK_MAX + 1e-9:
            out.append(f'the cut is {q.depth[i]:.2f} mm deep: a cast recess goes to {SUNK_MAX} at most (CD-040). For more relief '
                       'give the stroke a `rise`')
        over = q.depth - MAX_ASPECT * q.width
        if over.max() > 1e-6:
            i = int(over.argmax())
            out.append(f'the cut is {q.depth[i]:.2f} mm deep and {q.width[i]:.2f} wide {q.place(i)}: deeper than wide does not '
                       'cast (CD-039)')
        out += _fold_faults(q)
    elif q.rise.max() == 0:
        out.append('neither a depth nor a rise: the stroke does nothing')
    if q.rise.max() > 0:
        if q.rise.max() > RAISED_MAX + 1e-9:
            out.append(f'the swelling is {q.rise.max():.2f} mm high: {RAISED_MAX} at most (CD-041); build higher forms as solids')
        if q.rise.max() < SHOWS_MIN:
            out.append(f'the swelling is {q.rise.max():.2f} mm high: under {SHOWS_MIN} it reads as flat (CD-050)')
        if q.rise_width.max() < STROKE_MIN or (q.rise > q.rise_width + 1e-6).any():
            out.append(f'the swelling is {q.rise_width.max():.2f} mm wide: at least {STROKE_MIN} (CD-042) and nowhere higher than wide')
    return out


def _fold_faults(q: _Ribs) -> list[str]:
    """A cut that turns tighter than its own half width smears its inner edge away; one that runs into itself leaves no
    wall between its two passes."""
    cut = q.depth > GONE_MM
    ahead = np.diff(q.p, axis=0)
    step = np.linalg.norm(ahead, axis=1)
    way = ahead / step[:, None]
    turn = np.abs((np.diff(way, axis=0) * q.side[1:-1]).sum(1))              # in the skin only: it bends round the bangle too
    radius = np.full(len(q.at), np.inf)
    radius[1:-1] = (step[1:] + step[:-1]) / 2 / np.maximum(turn, 1e-9)
    short = np.where(cut, radius - q.width / 2, np.inf)
    if short.min() < 0:
        i = int(short.argmin())
        return [(f'the line turns on a radius of {radius[i]:.2f} mm {q.place(i)}: tighter than half of the {q.width[i]:.2f} mm cut, '
                'which folds over itself. Open the curl or make the cut narrower there')]
    apart = np.abs(q.at[:, None] - q.at)
    if q.closed:
        apart = np.minimum(apart, q.at[-1] - apart)
    both = (q.width[:, None] + q.width) / 2
    near = np.linalg.norm(q.p[:, None] - q.p, axis=2) < both
    bad = near & (apart > 2 * both) & cut & cut[:, None]
    if bad.any():
        i, j = np.argwhere(bad)[0]
        return [(f'the cut runs into itself, {q.at[i]:.1f} and {q.at[j]:.1f} mm along, at {q.p[i].round(1).tolist()}: open the curl, '
                'or draw it as two strokes')]
    return []


# ---------------------------------------------------------------- where the metal is

def _first(solid: m3d.Manifold, origins: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """mm from each origin to the first skin on the way to its end; NaN where there is none."""
    reach = np.linalg.norm(ends - origins, axis=-1)
    out = np.full(len(origins), np.nan)
    for i, (a, b) in enumerate(zip(origins, ends)):
        if hits := solid.ray_cast(tuple(a), tuple(b)):
            out[i] = hits[0].distance * reach[i]
    return out


def _height(solid: m3d.Manifold, q: _Ribs, aside: np.ndarray | float, above: float, below: float) -> np.ndarray:
    """Height of the skin over the line's own place, `aside` mm to its left."""
    base = q.p + np.broadcast_to(aside, len(q.p))[:, None] * q.side
    return above - _first(solid, base + above * q.n, base - below * q.n)


def _lie_faults(solid: m3d.Manifold, q: _Ribs) -> list[str]:
    off = np.abs(_height(solid, q, 0.0, 2 * LIE_MM, 2 * LIE_MM))
    off = np.where(np.isfinite(off), off, np.inf)
    if off.max() <= LIE_MM:
        return []
    i = int(off.argmax())
    how = f'{off[i]:.2f} mm off' if np.isfinite(off[i]) else f'over {2 * LIE_MM} mm off'
    return [f'the line lies {how} the metal {q.place(i)}: draw it on this body\'s own skin, inside its edges']


def _wall_faults(solid: m3d.Manifold, q: _Ribs, floor: np.ndarray, leave: float, fan) -> list[str]:
    """floor: height of the bottom of the cut. Metal is looked for from there, at the angles of `fan`."""
    cut = q.depth > GONE_MM
    least = (np.inf, 0)
    for a in np.radians(fan):
        way = -np.cos(a) * q.n + np.sin(a) * q.side
        start = q.p + floor[:, None] * q.n + 1e-3 * way
        for i in np.flatnonzero(cut):
            hits = solid.ray_cast(tuple(start[i]), tuple(start[i] + leave * way[i]))
            if hits and np.dot(hits[0].normal, way[i]) > 0:                 # the way out; the way in = another cut's air
                least = min(least, (hits[0].distance * leave, int(i)))
    if least[0] > leave:
        return []
    wall, i = least
    return [(f'{wall:.2f} mm of metal is left under or beside the {q.depth[i]:.2f} mm cut {q.place(i)}: {leave} must stay. Cut '
            'shallower, thicken the wall there, or raise the metal with `rise`')]


# ---------------------------------------------------------------- the solids

def _swept(q: _Ribs, ribs: np.ndarray, use: np.ndarray) -> list[m3d.Manifold]:
    """ribs: (place, corner, 3), the corners of each section in order round it. One skin over a run of sections in `use`; where
    a curl is tighter than the section is wide that skin would fold, so there hulls between neighbours fill the eye of the curl."""
    out = []
    ends = np.flatnonzero(np.diff(np.r_[False, use, False]))
    for a, b in ends.reshape(-1, 2):
        a, b = max(a - 1, 0), min(b + 1, len(use))       # one section more at each end: it runs out into the skin, where a
        run = ribs[a:b]                                  # flat end would share its plane with the end of the swelling
        if len(run) < 2:
            continue
        ahead = (np.diff(run, axis=0) * (q.p[a + 1:b] - q.p[a:b - 1])[:, None]).sum(-1)
        whole = q.closed and len(run) == len(ribs)
        solid = _skinned(run[:-1] if whole else run, whole) if ahead.min() > 0 else None
        if solid is not None and solid.status() == m3d.Error.NoError and solid.volume() > 0:
            out.append(solid)
        else:
            out += [m3d.Manifold.hull_points(np.vstack(pair)) for pair in itertools.pairwise(run)]
    return out


def _skinned(run: np.ndarray, ring: bool) -> m3d.Manifold:
    n, m = run.shape[:2]
    i, k = (g.ravel() for g in np.meshgrid(np.arange(n if ring else n - 1), np.arange(m), indexing='ij'))
    j, l = (i + 1) % n, (k + 1) % m
    a, b, c, d = i * m + k, i * m + l, j * m + l, j * m + k
    faces = [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    if not ring:
        fan = np.stack([np.zeros(m - 2, int), np.arange(1, m - 1), np.arange(2, m)], 1)
        faces += [fan[:, ::-1], fan + (n - 1) * m]
    return m3d.Manifold(m3d.Mesh(run.reshape(-1, 3).astype(np.float32), np.vstack(faces).astype(np.uint32)))


def _joined(solids: list[m3d.Manifold]) -> m3d.Manifold:
    """Their union without the specks of no volume that touching hulls leave: a ray would take them for skin."""
    parts = m3d.Manifold.batch_boolean(solids, m3d.OpType.Add).decompose()
    return m3d.Manifold.compose([m for m in parts if abs(m.volume()) > SPECK_MM3])


def _swelling(body: m3d.Manifold, q: _Ribs) -> tuple[list[m3d.Manifold], list[str]]:
    """A low dome that follows the skin across its whole width: laid on a flat section it would hang over a round tube."""
    use = q.rise > GONE_MM
    drop = float(q.rise_width.max())
    tops, feet = [], []
    for u in DOME:
        aside = q.shift + u * q.rise_width / 2
        skin = _height(body, q, aside, 2 * LIE_MM, drop)
        near = use | np.r_[use[1:], False] | np.r_[False, use[:-1]]
        if np.isnan(skin[near]).any():
            i = int(np.flatnonzero(near & np.isnan(skin))[0])
            return [], [(f'the {q.rise_width[i]:.2f} mm wide swelling hangs over the edge of the metal {q.place(i)}: narrower, or '
                        'further in')]
        skin = _by_hand(np.where(near, skin, skin[near].mean()), q)           # the body's own facets would show as ribs
        base = q.p + aside[:, None] * q.side
        crest = np.where(use, q.rise * (1 - u * u) - FOOT_MM * u * u, -FOOT_MM)
        tops.append(base + (skin + crest)[:, None] * q.n)
        if abs(u) == 1:
            feet.append(base + (skin - SINK_MM)[:, None] * q.n)
    return _swept(q, np.stack([*feet, *tops[::-1]], 1), use), []


def _cutter(q: _Ribs, seat: np.ndarray, over: float) -> list[m3d.Manifold]:
    """seat: height of the metal that the cut is made in; over: how far the cutter stands out of it."""
    if q.section == 'v':
        x = np.linspace(-1, 1, 9)                    # one long facet up a winding wall would twist, and show as rungs
        y = np.abs(x) - 1
    else:
        x, y = -np.cos(ARC), -np.sin(ARC)
    use = q.depth > GONE_MM
    half, floor = np.maximum(q.width / 2, FOOT_MM / 2), np.where(use, 0, FOOT_MM)     # the last section lies over the skin
    across = np.stack([*(k * half for k in x), *(k * (half + LEAN * over) for k in (1, -1))], 1)
    up = np.stack([*(seat + floor + k * q.depth for k in y), seat + over, seat + over], 1)
    return _swept(q, q.p[:, None] + across[..., None] * q.side[:, None] + up[..., None] * q.n[:, None], use)


def _by_hand(height: np.ndarray, q: _Ribs) -> np.ndarray:
    return gaussian_filter1d(height, HAND_MM / q.at[1], mode='wrap' if q.closed else 'nearest')


def _refuse(faults: list[str]) -> None:
    if faults:
        raise ValueError('chase:\n' + '\n'.join(faults))


def chase(body: Solid, strokes: Sequence[Stroke], leave: float = LEFT_MM) -> Solid:
    """The body with every swelling raised and every cut made: one closed body, of the type that was given. leave: mm of metal
    that must stay under and beside each cut. Raises ValueError with every fault it can see at once."""
    solid = body if isinstance(body, m3d.Manifold) else repair.to_manifold(body)
    if solid.status() != m3d.Error.NoError or solid.is_empty():
        raise ValueError('chase: the body is not a closed solid; repair it first')
    if (bodies := len(solid.decompose())) != 1:
        raise ValueError(f'chase: the body is {bodies} separate bodies: join them, or chase each by itself')
    if not strokes:
        raise ValueError('chase: no strokes')
    if not leave > 0:
        raise ValueError(f'chase: leave {leave} mm: over 0')
    ribs, faults = [], []

    def note(name: str, found: list[str]) -> None:
        faults.extend(f'{name}: {f}' for f in found)
    for k, stroke in enumerate(strokes, 1):
        name = f'stroke {k}' + (f' ({stroke.name})' if stroke.name else '')
        try:
            ribs.append(_ribs(stroke, name))
        except ValueError as e:
            note(name, [str(e)])
    for q in ribs:
        note(q.name, _size_faults(q) + _lie_faults(solid, q))
    _refuse(faults)

    raised, highest = [], max(float(q.rise.max()) for q in ribs)
    for q in ribs:
        if q.rise.max() > 0:
            parts, found = _swelling(solid, q)
            raised += parts
            note(q.name, found)
    _refuse(faults)
    lifted = _joined([solid, *raised]) if raised else solid

    cutters, floors = [], []
    for q in ribs:
        if not q.depth.max() > 0:
            continue
        seat = _height(lifted, q, 0.0, highest + LIE_MM + OVER_MM, 2 * LIE_MM)
        seat = _by_hand(seat, q)       # over the edge of a neighbour's swelling a hand rides up and down, it does not step
        floor = seat - q.depth
        # beside a cut the body itself counts: the valley between two swellings is relief, not a thin wall
        in_body = np.minimum(floor, _height(solid, q, 0.0, 2 * LIE_MM, 2 * LIE_MM) - 1e-3)
        note(q.name, _wall_faults(lifted, q, floor, leave, DOWN) or _wall_faults(solid, q, in_body, leave, ASIDE))
        floors.append((q, floor))
        cutters += _cutter(q, seat, highest + OVER_MM)
    _refuse(faults)
    done = lifted - _joined(cutters) if cutters else lifted
    for q, floor in floors:                                                 # again: another cut may come from the far side
        note(q.name, _wall_faults(done, q, floor, leave, DOWN))
    _refuse(faults)

    parts = sorted(done.decompose(), key=lambda m: -m.volume())
    if done.status() != m3d.Error.NoError or not parts or sum(m.volume() for m in parts[1:]) > CRUMB_MM3:
        raise ValueError(f'chase: the cuts part the metal into {len(parts)} bodies: take out strokes, or cut shallower')
    return parts[0] if isinstance(body, m3d.Manifold) else repair.from_manifold(parts[0])


def seen(metal: Solid, stroke: Stroke, at: Sequence[float] = (.1, .5, .95)) -> list[float]:
    """mm from the shoulders of a cut down to its bottom, measured on the metal at these shares of the line: what a low light
    shows. On a swelling the shoulders are a little lower than the crest, so it is that much less than the depth asked for."""
    solid = metal if isinstance(metal, m3d.Manifold) else repair.to_manifold(metal)
    q = _ribs(stroke, 'stroke')
    above, below = RAISED_MAX + LIE_MM + OVER_MM, SUNK_MAX + 2 * LIE_MM
    beside = q.width / 2 + .03
    bottom, left, right = (_height(solid, q, a, above, below) for a in (0.0, beside, -beside))
    return [round(float(np.interp(k * q.at[-1], q.at, (left + right) / 2 - bottom)), 3) for k in at]
