"""Relief with real depth: letters as strokes with a section, and nested levels (rim, trench, medallion), on any chart.

    motif = Motif(levels=[Level('field', outer, 0), Level('trench', ring, -.6, edge=.2), Level('medallion', disc, 0, edge=.1)],
                  strokes=[Stroke('down', [(-1, 1), (-1, -1)], width=.5, height=.45, section='chisel'),
                           Stroke('bar', [(-2, 0), (0, .2), (2, 0)], width=[.35, .6, .35], height=.45, over=('down',))])
    plaque(Flat(), motif)                       # the relief alone, one closed body: look at it large before it goes on a ring
    metal = laid(metal, Flat(9.8), motif)       # set into the piece's metal; cut the finger hole after this
    print(report(depths('ring.stl', Flat(9.8), motif)))     # asked and measured, level by level, on the written file
    print('\\n'.join(floors(motif)))             # what may not cast, for NOTES
    plated = (('oxidised', recess(Flat(9.8), motif, 'trench')),)                    # soft black in the trench only

Lines and outlines are (s, v) mm on the chart (`trace.to_chart` reads them off the photo), heights are mm above the chart.
`plaque`, `laid` and `dished` refuse before they build, with one ValueError that lists every fault they can see by then.
Walls lean by `WALL_LEAN`, so nothing is undercut. Edges are true radii: the solid is a distance field meshed by
cad/relief.py, not a blurred height map, so a ridge stays a ridge.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import shapely
import trimesh
from shapely.geometry import LineString, Polygon

import seats
from cad import relief as chart_space

from .clay import LEFT_MM, MAX_ASPECT
from .trace import Finger, Flat
from .wires import Wire, one_body

SECTIONS = ('chisel', 'round', 'flat')
ENDS = ('square', 'round')
SKIN, MISSING_MM3 = 0.05, 0.02     # a check this far inside the metal, and the grid error it may find missing
WALL_LEAN = math.tan(math.radians(6))    # mm a wall leans outwards per mm down: the pattern leaves the mould, no undercut
STEP = 0.025                 # grid step, mm: a 0.3 mm stroke is 12 steps wide
FOOT = 0.03                  # mm, fillet where a wall meets its ground: a crease that investment keeps, still crisp
OVER_STEP = 0.15             # mm that an upper stroke stands over the one it crosses: more than polishing takes (CD-050)
RAMP = 0.25                  # mm in which the upper stroke climbs, before the lower one's edge
RIDGE = 0.03                 # mm, radius of a chisel's ridge and of its ends: sharper than polishing leaves it, and the
#                              grid draws it straight where a true knife edge comes out as a saw
SINK = 0.3                   # mm that strokes without a level reach into the metal under them
OVERLAP = 0.02               # mm that the relief and the metal share, so that no two faces coincide
CLEAR = 3.0                  # mm over the highest relief that `laid` clears of old metal
CHORD = 0.3                  # mm between the points of a clearing tool on a curved chart: 1 um off at a finger's radius
FLUSH = 0.05                 # mm that a flush field may lie off the metal's face before it shows as a step
KEEP = 0.7                   # share of a recess's wall that is blackened; the edge above it is rubbed bright

STROKE_MIN = 0.3             # mm, CD-040 / CD-042
RAISED_MAX = 0.6             # mm, CD-041
SUNK_MAX = 0.5               # mm, CD-040
GAP_MIN = 0.3                # mm between two strokes, CD-040
SHOWS_MIN = 0.2              # mm: polishing takes about 0.1 (CD-050), so less than this reads as flat
TOLERANCE = 0.03             # mm between asked and measured that `report` lets pass


# ---------------------------------------------------------------- what is asked for

@dataclass(frozen=True)
class Level:
    """A face at one height. outline: the UPPER edge of its wall, as the photo shows it from above: a trench's mouth, a
    medallion's top. Later levels lie on or in the earlier ones. edge: radius of that upper edge; foot: fillet below.
    The first level is the field: at height 0 it lies flush in the metal and its outline is only where the relief ends."""
    name: str
    outline: object
    height: float
    edge: float = 0.08
    foot: float = FOOT


@dataclass(frozen=True)
class Stroke:
    """points: the middle line (first = last: closed). width: between the stroke's upper edges, one number or one per
    point (thick and thin). height: of its highest line over its ground, one number or one per point; negative: a groove
    that deep. section: 'chisel' (V), 'round', 'flat' (edge: radius of its two edges). crown: how much of the height is
    the shaped top, on straight walls below it; None = all of it for chisel and round, none for flat.
    over: names of earlier strokes that this one climbs over, `step` mm above their top. on: the level it stands on;
    None = the last one that holds all of it. smooth: as wires.Wire, None = straight from point to point. A sharp
    corner is two strokes, one long one rounds it outside."""
    name: str
    points: object
    width: object
    height: object
    section: str = 'chisel'
    crown: float | None = None
    over: tuple = ()
    step: float = OVER_STEP
    ends: str = 'square'
    edge: float = 0.04
    smooth: float | None = 0.004
    on: str | None = None


@dataclass(frozen=True)
class Motif:
    levels: tuple = ()
    strokes: tuple = ()


def _refuse(faults: list[str]) -> None:
    """One ValueError for all of them; a lone fault keeps its own message as the whole text."""
    if faults:
        raise ValueError(faults[0] if len(faults) == 1 else '\n- '.join([f'{len(faults)} refusals:', *faults]))


# ---------------------------------------------------------------- strokes on the ground

@dataclass(frozen=True)
class _Line:
    """A stroke worked out, one value per sample of its middle line."""
    stroke: Stroke
    at: np.ndarray           # (n, 2)
    half: np.ndarray         # half width at the upper edges
    rise: np.ndarray         # height over the ground, > 0 for a groove too, without the climb over other strokes
    climb: np.ndarray
    crown: np.ndarray
    ground: float
    on: str | None           # the level that is its ground

    @property
    def groove(self) -> bool:
        return bool(np.max(self.stroke.height) < 0)

    @property
    def closed(self) -> bool:
        return bool(np.allclose(self.at[0], self.at[-1], atol=1e-6))

    @property
    def top(self) -> np.ndarray:
        """Height over the chart of the ridge, or of the groove's bottom."""
        return self.ground + (-1 if self.groove else 1) * (self.rise + self.climb)

    @property
    def reach(self) -> float:
        """No metal of the stroke is further from its middle line."""
        return float((self.half + (self.rise + self.climb) * WALL_LEAN).max()) + self.stroke.edge

    @property
    def footprint(self) -> Polygon:
        return LineString(self.at).buffer(self.reach + FOOT)


def _count_faults(stroke: Stroke) -> list[str]:
    n = len(np.asarray(stroke.points, float))
    return [f'stroke {stroke.name}: {np.size(getattr(stroke, what))} values of {what} for {n} points'
            for what in ('width', 'height') if np.size(getattr(stroke, what)) not in (1, n)]


def _curve(stroke: Stroke) -> np.ndarray:
    """Rows of s, v, width, height. A closed line runs on past its seam and is cut there, so the seam has no corner."""
    _refuse(_count_faults(stroke))
    p = np.asarray(stroke.points, float)
    values = [np.broadcast_to(np.asarray(q, float), len(p)) for q in (stroke.width, stroke.height)]
    closed = len(p) > 4 and np.allclose(p[0], p[-1]) and stroke.smooth is not None
    if closed:
        wrap = np.r_[len(p) - 4:len(p) - 1, np.arange(len(p)), 1:4]
        p, values = p[wrap], [q[wrap] for q in values]
    c = Wire(stroke.name, p, values[0], values[1], smooth=stroke.smooth).curve()[:, :4] * [1, 1, 2, 2]
    if closed:
        far, half = np.linalg.norm(c[:, :2] - p[3], axis=1), len(c) // 2
        c = c[far[:half].argmin():half + far[half:].argmin() + 1]
        c[-1] = c[0]
    return c


def _shape_faults(stroke: Stroke) -> list[str]:
    height, width = np.asarray(stroke.height, float), np.asarray(stroke.width, float)
    out = []
    if stroke.section not in SECTIONS or stroke.ends not in ENDS:
        out.append(f'stroke {stroke.name}: section {stroke.section!r} of {SECTIONS}, ends {stroke.ends!r} of {ENDS}')
    one_way = height.min() > 0 or height.max() < 0
    if width.min() <= 0 or not one_way:
        out.append(f'stroke {stroke.name}: widths over 0, and heights all raised (> 0) or all sunk (< 0)')
    if one_way and stroke.crown is not None and not 0 <= stroke.crown <= np.abs(height).min():
        out.append(f'stroke {stroke.name}: a crown of {stroke.crown} mm is part of the height {stroke.height}')
    if stroke.over and height.max() < 0:
        out.append(f'stroke {stroke.name}: a groove climbs over nothing')
    return out


def _ground(stroke: Stroke, middle: LineString, levels, sound, leaves: bool) -> Level | None:
    """The level that the stroke stands on; None: the chart itself. sound: the levels whose outlines hold; leaves: the
    stroke is already refused for running out of the field, so the field's edge is not named again."""
    if stroke.on is not None:
        if sum(lv.name == stroke.on for lv in levels) > 1:         # the shared name is refused by itself
            return None
        return _named(levels, stroke.on)
    holding = [lv for lv in sound if Polygon(lv.outline).covers(middle)]
    crossed = [lv.name for lv in sound
               if not (leaves and lv is levels[0]) and Polygon(lv.outline).exterior.intersects(middle)]
    if crossed:
        raise ValueError(f'stroke {stroke.name} crosses the edge of {crossed}: say which level it stands on with `on`')
    if sound and sound[0] is levels[0] and not holding and not leaves:
        raise ValueError(f'stroke {stroke.name} lies outside the field {levels[0].name}')
    return holding[-1] if holding else None


def _named(things, name: str):
    found = [t for t in things if t.name == name]
    if len(found) != 1:
        raise ValueError(f'{len(found)} things named {name!r}; known: {[t.name for t in things]}')
    return found[0]


def lines(motif: Motif) -> list[_Line]:
    """Every stroke worked out, in order, with its climb over the ones it crosses."""
    worked, faults = _work(motif)
    _refuse(faults)
    return worked


def _work(motif: Motif, contained: bool = False) -> tuple[list[_Line], list[str]]:
    """The strokes that can be worked out, and every fault of the strokes. contained: they must stay in the field."""
    names = [t.name for t in (*motif.levels, *motif.strokes)]
    shared = sorted(n for n in set(names) if names.count(n) > 1)
    faults = [f'two levels or strokes share a name: {shared}'] if shared else []
    sound = [lv for lv in motif.levels if _outline(lv)[0] is not None]
    drawn: dict[str, _Line] = {}
    out: list[_Line] = []
    for n, stroke in enumerate(motif.strokes):
        line, found = _draw(stroke, motif.levels, sound, contained)
        faults += found + _climb_faults(stroke, line, motif.strokes[:n], drawn)
        if line:
            drawn[stroke.name] = line
            out.append(line)
    return out, faults


def _draw(stroke: Stroke, levels, sound, contained: bool) -> tuple[_Line | None, list[str]]:
    """One stroke on its ground, without its climb (None: it has no usable shape), and its faults."""
    counts = _count_faults(stroke)
    faults = counts + _shape_faults(stroke)
    try:                                                    # the middle line holds whatever the widths and heights are
        c = _curve(replace(stroke, width=1.0, height=1.0) if counts else stroke)
    except ValueError as e:
        return None, faults + [str(e) if stroke.name in str(e) else f'stroke {stroke.name}: {e}']
    middle, level = LineString(c[:, :2]), None
    field = sound[0] if sound and sound[0] is levels[0] else None
    area = Polygon(field.outline) if contained and field else None
    leaves = bool(area) and not area.covers(middle) and (stroke.on is not None or area.intersects(middle))
    try:
        level = _ground(stroke, middle, levels, sound, leaves)
    except ValueError as e:
        faults.append(str(e))
    if leaves:
        faults.append(f'stroke {stroke.name} runs out of the field {field.name}')
    if counts or np.min(stroke.width) <= 0 or stroke.ends not in ENDS:
        return None, faults
    rise = np.abs(c[:, 3])
    part = stroke.crown if stroke.crown is not None else (0.0 if stroke.section == 'flat' else np.inf)
    return _Line(stroke, c[:, :2], c[:, 2] / 2, rise, np.zeros(len(c)), np.minimum(rise, part),
                 level.height if level else 0.0, level.name if level else None), faults


def _climb_faults(stroke: Stroke, line: _Line | None, earlier, drawn: dict) -> list[str]:
    """Lifts `line` over the strokes it names, and says which of those it cannot climb."""
    if np.max(stroke.height) < 0:                           # a groove: refused by its own shape
        return []
    faults = []
    for name in stroke.over:
        if sum(q.name == name for q in earlier) > 1:        # the shared name is refused by itself
            continue
        try:
            below = _named(earlier, name)
            if np.max(below.height) < 0:
                raise ValueError(f'stroke {stroke.name}: {name} is a groove, there is nothing to climb')
            if line and name in drawn:
                line.climb[:] = np.maximum(line.climb, _climb(line, drawn[name]))
        except ValueError as e:
            faults.append(str(e))
    return faults


def _climb(upper: _Line, lower: _Line) -> np.ndarray:
    """mm that the upper stroke is lifted along its line, so that it stands `step` over the lower one where they cross."""
    side = _across(upper.at) * upper.half[:, None]
    gap, top = np.full(len(upper.at), np.inf), np.zeros(len(upper.at))
    for k in (-1, -.5, 0, .5, 1):                          # over the whole width: an oblique crossing begins at one edge
        i, d, _ = _nearest(lower, upper.at + k * side)
        off = d - _at(lower.half, i)
        gap, top = np.minimum(gap, off), np.where(off < gap, _at(lower.top, i), top)
    if gap.min() > 0:
        raise ValueError(f'stroke {upper.stroke.name} does not cross {lower.stroke.name}: {gap.min():.2f} mm between them')
    lift = np.maximum(top + upper.stroke.step - upper.ground - upper.rise, 0)
    t = np.clip(1 - gap / RAMP, 0, 1)
    return lift * t * t * (3 - 2 * t)


def _across(at: np.ndarray) -> np.ndarray:
    t = np.gradient(at, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    return np.stack([-t[:, 1], t[:, 0]], 1)


def _nearest(line: _Line, p: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For places (n, 2): where along the line they lie (in samples, with its fraction: a climb by whole samples shows as
    teeth), the distance across the line, and mm past its end (< 0 beside it)."""
    from scipy.spatial import cKDTree
    c = line.at
    _, i = cKDTree(c).query(p)
    best, over, along = np.full(len(p), np.inf), np.full(len(p), -np.inf), i.astype(float)
    for a, b in ((np.maximum(i - 1, 0), i), (i, np.minimum(i + 1, len(c) - 1))):      # the two pieces that meet there
        way = c[b] - c[a]
        size = np.linalg.norm(way, axis=1)
        t = np.clip(((p - c[a]) * way).sum(1) / np.maximum(size, 1e-12) ** 2, 0, 1)
        d = np.linalg.norm(p - c[a] - t[:, None] * way, axis=1)
        nearer = (size > 0) & (d < best)
        best, along = np.where(nearer, d, best), np.where(nearer, a + t, along)
    if not line.closed:
        for end, before in ((0, 1), (-1, -2)):
            way = (c[end] - c[before]) / np.linalg.norm(c[end] - c[before])
            past = (p - c[end]) @ way
            here = np.linalg.norm(p - c[end], axis=1) < np.linalg.norm(p - c[-1 - end], axis=1)
            beyond = here & (past > 0) & (i == (0 if end == 0 else len(c) - 1))
            over = np.where(here, past, over)
            if line.stroke.ends == 'square':
                best = np.where(beyond, np.abs((p - c[end]) @ np.array([-way[1], way[0]])), best)
    return along, best, over


def _at(values: np.ndarray, along: np.ndarray) -> np.ndarray:
    return np.interp(along, np.arange(len(values)), values)


# ---------------------------------------------------------------- distances in the chart

def _both(a, b, r):
    """What lies in a and in b, the edge between them rounded to radius r."""
    if r <= 0:
        return np.maximum(a, b)
    return np.minimum(np.maximum(a, b), -r) + np.hypot(np.maximum(a + r, 0), np.maximum(b + r, 0))


def _either(a, b, r):
    """a and b together, the inner corner between them filled to radius r."""
    return -_both(-a, -b, r)


def _wall(d, down):
    """A leaning wall: d from its upper edge, `down` mm below that edge."""
    return (d - down * WALL_LEAN) / math.sqrt(1 + WALL_LEAN ** 2)


def _signed(outline, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """mm to the outline, negative inside."""
    poly = Polygon(outline)
    shapely.prepare(poly)
    d = shapely.distance(shapely.points(s.ravel(), v.ravel()), poly.exterior).reshape(s.shape)
    return np.where(shapely.contains_xy(poly, s, v), -d, d)


def _section(line: _Line, i, d, u):
    """Distance to the stroke's section: d across, u upwards from its ground (into the metal for a groove)."""
    shape, half, crown = line.stroke.section, _at(line.half, i), np.maximum(_at(line.crown, i), 1e-6)
    straight = _at(line.rise + line.climb - line.crown, i)                         # height of the wall below the top
    if line.groove:
        half = half - straight * WALL_LEAN                                         # the width asked for is the mouth's
    wall = _wall(d - half, np.maximum(straight - u, 0))
    if shape == 'chisel':
        slope = crown / (np.hypot(half, RIDGE) - RIDGE)                            # the ridge keeps its height, the foot
        top = (u - straight - crown + slope * (np.hypot(d, RIDGE) - RIDGE)) / np.hypot(1, slope)      # its width
        return _both(wall, top, 0 if line.groove else RIDGE)
    if shape == 'round':
        x, y = d / half, np.maximum(u - straight, 0) / crown
        g, slope = np.hypot(x, y), np.hypot(x / half, y / crown)
        return np.maximum(wall, np.where(u > straight, (g - 1) * g / np.maximum(slope, 1e-9), wall))
    x = np.minimum(d / half, 1)
    top = (u - straight - crown * (1 - x * x)) / np.hypot(1, 2 * crown * x / half)
    return _both(wall, top, min(line.stroke.edge, .9 * float(half.min())))


class _Window:
    """One stroke on the part of the grid that it reaches."""

    def __init__(self, line: _Line, s: np.ndarray, v: np.ndarray):
        self.line, pad = line, line.reach + 0.3
        lo, hi = line.at.min(0) - pad, line.at.max(0) + pad
        self.s0, s1 = np.searchsorted(s, [lo[0], hi[0]])
        v0, v1 = np.searchsorted(v, [lo[1], hi[1]])
        self.v = slice(v0, v1)
        p = np.stack(np.meshgrid(s[self.s0:s1], v[self.v], indexing='ij'), -1)
        self.i, self.d, self.over = (q.reshape(p.shape[:2]) for q in _nearest(line, p.reshape(-1, 2)))

    def distance(self, w: np.ndarray, rows: slice) -> tuple[slice, np.ndarray] | None:
        """(which of the strip's rows, their distance to the stroke)."""
        a, b = max(rows.start, self.s0), min(rows.stop, self.s0 + len(self.i))
        if a >= b:
            return None
        own, line = slice(a - self.s0, b - self.s0), self.line
        i, d = self.i[own][..., None], self.d[own][..., None]
        u = (w - line.ground) * (-1 if line.groove else 1)
        out = _section(line, i, d, u)
        if line.stroke.ends == 'square' and not line.closed:
            straight = _at(line.rise + line.climb - (0 if line.stroke.section == 'flat' else line.crown), i)
            down = (straight - u) if not line.groove else -u
            out = _both(out, _wall(self.over[own][..., None], down), line.stroke.edge if line.stroke.section == 'flat' else RIDGE)
        return slice(a - rows.start, b - rows.start), out


def _outline(level: Level) -> tuple[Polygon | None, str | None]:
    """The level's outline as an area, or why it is none."""
    try:
        poly = Polygon(level.outline)
    except ValueError as e:
        return None, f'level {level.name}: {e}'
    if not poly.is_valid or poly.is_empty:
        return None, f'level {level.name}: its outline crosses itself'
    return poly, None


def _placement(levels, polys, k: int) -> tuple[Level | None, list[str]]:
    """The level that the k-th lies on or in, and what is wrong with where it lies. polys: None for an unusable outline."""
    own = polys[k]
    holding = [j for j in range(k) if polys[j] is not None and polys[j].buffer(1e-6).covers(own)]
    faults = []
    if k and not holding and polys[0] is not None:
        faults.append(f'level {levels[k].name} does not lie inside {levels[0].name}')
    faults += [f'levels {levels[j].name} and {levels[k].name} overlap: one must lie inside the other'
               for j in range(1, k)
               if j not in holding and polys[j] is not None and polys[j].intersection(own).area > 1e-6]
    return (levels[holding[-1]] if holding else None), faults


def _holder(levels, k: int) -> Level | None:
    """The level that the k-th lies on or in."""
    if k == 0:
        return None
    under, faults = _placement(levels, [Polygon(lv.outline) for lv in levels[:k + 1]], k)
    _refuse(faults)
    return under


def _level_faults(levels) -> list[str]:
    outlines = [_outline(lv) for lv in levels]
    polys = [poly for poly, _ in outlines]
    faults = []
    for k, lv in enumerate(levels):
        if outlines[k][1]:
            faults.append(outlines[k][1])
        if k == 0 and lv.height < 0:
            faults.append(f'the first level {lv.name} is the field, at 0 or higher: sink a second level into it')
        if polys[k] is None:
            continue
        under, misplaced = _placement(levels, polys, k)
        faults += misplaced or _wall_faults(levels, polys, k, under)
    return faults


def _wall_faults(levels, polys, k: int, under: Level | None) -> list[str]:
    """The wall of a well placed level. Nothing where an earlier fault leaves the wall unknown."""
    lv, field = levels[k], levels[0]
    if k == 0 and lv.height < 0:
        return []
    if k and (under is None or (under is field and field.height < 0) or _may_stand_on_unusable(levels, polys, k, under)):
        return []
    wall = abs(lv.height - (under.height if under else 0))
    if under and wall == 0:
        return [f'level {lv.name} is as high as {under.name}: nothing would show']
    if wall and lv.edge + lv.foot > wall:
        return [(f'level {lv.name}: edge {lv.edge} and foot {lv.foot} mm need a wall of {lv.edge + lv.foot:.2f} mm, '
                 f'it has {wall:.2f}')]
    return []


def _may_stand_on_unusable(levels, polys, k: int, under: Level) -> bool:
    """Whether a level with an unusable outline, later than `under`, may be what the k-th really stands on."""
    own = np.asarray(levels[k].outline, float)
    for j in range(levels.index(under) + 1, k):
        if polys[j] is None:
            other = np.asarray(levels[j].outline, float)
            if (other.min(0) <= own.min(0)).all() and (other.max(0) >= own.max(0)).all():
                return True
    return False


def _levels_field(motif: Motif, d: list, w, rows: slice):
    levels, first = motif.levels, motif.levels[0]
    face = w - first.height
    if first.height:
        out = _both(face, _wall(d[0][rows][..., None], -face), first.edge)
    else:
        out = np.broadcast_to(face, (*d[0][rows].shape, w.shape[-1]))      # cut to its outline afterwards, exactly
    for k in range(1, len(levels)):
        lv, ground = levels[k], _holder(levels, k).height
        far = d[k][rows][..., None]
        if lv.height > ground:
            plate = _both(w - lv.height, _wall(far, lv.height - w), lv.edge)
            out = _either(out, plate, lv.foot)
        else:
            pocket = _both(lv.height - w, _wall(far, w - ground), lv.foot)
            out = _both(out, -pocket, lv.edge)
    return out


# ---------------------------------------------------------------- solids

class _Placed:
    """A bench chart as cad/relief.py asks for one."""

    def __init__(self, chart):
        self.chart = chart

    def xyz(self, s, v, w):
        return self.chart.place(s, v, w)


def _deepest(motif: Motif, worked: list[_Line]) -> float:
    return min([0.0, *(lv.height for lv in motif.levels), *(float(q.top.min()) for q in worked)])


def _highest(motif: Motif, worked: list[_Line]) -> float:
    return max([0.0, *(lv.height for lv in motif.levels), *(float(q.top.max()) for q in worked)])


def _length_faults(chart, box) -> list[str]:
    s0, _, s1, _ = box
    if isinstance(chart, Finger) and s1 - s0 > math.pi * chart.r:
        return [f'the relief is {s1 - s0:.1f} mm long: at most half the way round the finger']
    return []


def _field_box(field: Level, area: Polygon, below: float, step: float):
    lean = (field.height + below) * WALL_LEAN if field.height else 0.0
    return area.buffer(lean + step).bounds


def _bare_box(worked: list[_Line]):
    return shapely.union_all([q.footprint for q in worked]).buffer(SINK * WALL_LEAN + .1).bounds


def _solid(chart, field, box, w0: float, w1: float, step: float) -> m3d.Manifold:
    s0, v0, s1, v1 = box
    return chart_space.chart_solid(_Placed(chart), field, [s0, v0, w0], [s1, v1, w1], step)


def _grid(box, step: float):
    s, v, _ = chart_space.grid([*box[:2], 0], [*box[2:], 1], step)
    return s, v


def _union(windows, out, w, sl, sunk: bool):
    """The strokes of one kind put on (or cut into) the strip `out`."""
    for win in windows:
        if win.line.groove != sunk or (part := win.distance(w, sl)) is None:
            continue
        rows, d = part
        here = out[rows, win.v]
        out[rows, win.v] = _both(here, -d, 0) if sunk else _either(here, d, FOOT)
    return out


def _block(chart, motif: Motif, worked: list[_Line], below: float, step: float) -> m3d.Manifold:
    """Levels and strokes as one body from `below` mm under the chart up to the relief."""
    outline = Polygon(motif.levels[0].outline)
    box = _field_box(motif.levels[0], outline, below, step)
    s, v = _grid(box, step)
    ss, vv = np.meshgrid(s, v, indexing='ij')
    d = [_signed(lv.outline, ss, vv) for lv in motif.levels]
    windows = [_Window(q, s, v) for q in worked]

    def field(_s, _v, w, sl):
        out = np.array(np.broadcast_to(_levels_field(motif, d, w, sl), (*d[0][sl].shape, w.shape[-1])))
        for sunk in (False, True):
            _union(windows, out, w, sl, sunk)
        return np.maximum(out, -below - w)
    high = _highest(motif, worked)
    solid = _solid(chart, field, box, -below, high, step)
    return solid if motif.levels[0].height else solid ^ _prism(chart, outline, -below - 1, high + 1)


def _bare_strokes(chart, worked: list[_Line], sunk: bool, step: float) -> m3d.Manifold | None:
    """Strokes with no level round them: bodies that reach into the metal, or for grooves the tool that cuts them."""
    worked = [q for q in worked if q.groove == sunk]
    if not worked:
        return None
    box = _bare_box(worked)
    s, v = _grid(box, step)
    windows = [_Window(q, s, v) for q in worked]
    low, high = (min(q.top.min() for q in worked), SINK) if sunk else (-SINK, max(q.top.max() for q in worked))

    def field(_s, _v, w, sl):
        out = np.full((sl.stop - sl.start, len(v), w.shape[-1]), 9.0)[:len(s[sl])]
        for win in windows:
            if (part := win.distance(w, sl)) is not None:
                rows, d = part
                out[rows, win.v] = _either(out[rows, win.v], d, 0 if sunk else FOOT)
        return np.maximum(out, (w - high) if sunk else (low - w))
    return _solid(chart, field, box, float(low), float(high), step)


def _prism(chart, area, w0: float, w1: float) -> m3d.Manifold:
    """What stands over an area of the chart between two heights."""
    rings = [np.asarray(r.coords)[:-1] for p in shapely.get_parts(area) for r in (p.exterior, *p.interiors)]
    flat = m3d.CrossSection([r.tolist() for r in rings], m3d.FillRule.EvenOdd).extrude(w1 - w0)
    if not isinstance(chart, Flat):
        flat = flat.refine_to_length(CHORD)
    return flat.warp_batch(lambda q: chart.place(q[:, 0], q[:, 1], q[:, 2] + w0))


def _checked(chart, motif: Motif, below: float | None, step: float,
             metal: trimesh.Trimesh | None = None) -> tuple[list[_Line], float | None]:
    """Everything that can be refused before a solid is built, all at once: the worked strokes and how deep to reach.
    metal: the piece that the relief is laid into; None: the relief stands alone."""
    faults, told = _level_faults(motif.levels), below is not None
    if metal is None and not motif.levels:
        faults.append('strokes alone hold nothing together: give the motif a first level at height 0 to stand on')
    worked, stroke_faults = _work(motif, contained=True)
    faults += stroke_faults
    if motif.levels:
        field, area = motif.levels[0], _outline(motif.levels[0])[0]
        unsure = stroke_faults or any(_outline(lv)[1] for lv in motif.levels)     # then only the levels' own depths count
        deep = -_deepest(motif, [] if unsure else worked)
        if below is None:
            below = deep + LEFT_MM
        elif field.height >= 0 and below < deep + SHOWS_MIN:
            faults.append(f'the relief goes {deep:.2f} mm deep: `below` {below} mm leaves no floor under it')
        if area is not None:
            long = _length_faults(chart, _field_box(field, area, below, step))
            faults += long
            if metal is not None and not field.height and not long:
                faults += _flush_faults(metal, chart, area)
            if metal is not None and not told and not faults:
                faults += _back_faults(metal, chart, area, below)
    else:
        for group in ([q for q in worked if q.groove], [q for q in worked if not q.groove]):
            faults += _length_faults(chart, _bare_box(group)) if group else []
    _refuse(faults)
    return worked, below


def plaque(chart, motif: Motif, below: float | None = None, step: float = STEP) -> trimesh.Trimesh:
    """The relief alone as one closed body, `below` mm thick under the chart (None: LEFT_MM under the deepest place)."""
    worked, below = _checked(chart, motif, below, step)
    _say_floors(motif)
    return one_body(seats.manifold_to_trimesh(_block(chart, motif, worked, below, step)))


def laid(metal: trimesh.Trimesh, chart, motif: Motif, below: float | None = None, step: float = STEP) -> trimesh.Trimesh:
    """The piece's metal with the relief in it: old metal in the field is cleared and the relief set in its place. below:
    how deep the relief reaches under the chart (None: 0.6 mm of metal stays under the deepest place, so it may show in a
    finger hole or a hollow back: cut those after this). Without levels the strokes stand on the metal or cut into it."""
    solid = seats.trimesh_to_manifold(metal)
    before = len(solid.decompose())
    worked, below = _checked(chart, motif, below, step, metal)
    _say_floors(motif)
    if motif.levels:
        block = _block(chart, motif, worked, below, step)
        area = Polygon(motif.levels[0].outline)
        solid = solid - _prism(chart, area.buffer(-OVERLAP), OVERLAP - below, _highest(motif, worked) + CLEAR) + block
    else:
        for sunk in (True, False):
            tool = _bare_strokes(chart, worked, sunk, step)
            solid = solid if tool is None else solid - tool if sunk else solid + tool
    after = len(solid.decompose())
    if after != before:
        raise ValueError(f'{after} bodies where there were {before}: the relief stands clear of the metal, or cuts it apart; '
                         'check the chart\'s height')
    return seats.manifold_to_trimesh(solid)


def _flush_faults(metal: trimesh.Trimesh, chart, area: Polygon) -> list[str]:
    edge = area.buffer(.1).exterior
    p = np.array([edge.interpolate(t, True).coords[0] for t in np.linspace(0, 1, 60, endpoint=False)])
    h = skin_height(metal, chart, p)
    off = np.abs(h[np.isfinite(h)])
    if len(off) and np.median(off) > FLUSH:
        return [(f'the metal round the field lies {np.median(off):.2f} mm off the chart: give the chart the height of '
                 'the metal\'s face, or raise the field')]
    return []


def _back_faults(metal: trimesh.Trimesh, chart, area: Polygon, below: float) -> list[str]:
    """The relief's block reaches `below` under the chart: metal thinner than that would get a patch on its back."""
    reach = _prism(chart, area.buffer(-OVERLAP), SKIN - below, -SKIN)
    missing = (reach - seats.trimesh_to_manifold(metal)).volume()
    if missing <= MISSING_MM3:
        return []
    return [f'the metal under the field is thinner than the {below:.2f} mm the relief takes ({missing:.2f} mm3 would '
            'stand out of the back): thicken the metal, cut less deep, or give `below` yourself']


def recess(chart, motif: Motif, level: str, share: float = KEEP) -> trimesh.Trimesh:
    """A closed mesh round the skin of a sunk level, for Piece.plated=(('oxidised', recess(...)),): its floor and the lower
    `share` of the walls round it and in it. What stands in it keeps a bright top, as after rubbing back."""
    if not 0 < share < 1:
        raise ValueError(f'share {share}: between 0 and 1')
    k = [lv.name for lv in motif.levels].index(_named(motif.levels, level).name)
    own, worked = motif.levels[k], lines(motif)
    area = Polygon(own.outline)
    inner = [lv for i, lv in enumerate(motif.levels) if i > k and _holder(motif.levels, i) is own and lv.height > own.height]
    standing = [q for q in worked if not q.groove and q.on == own.name and area.covers(LineString(q.at))]
    around = _holder(motif.levels, k)
    walls = [lv.height - own.height for lv in inner] + [float(q.rise.min()) for q in standing]
    walls += [around.height - own.height] if around and around.height > own.height else []
    if not walls:
        raise ValueError(f'level {level} is no recess: nothing stands round it or in it')
    area = area.difference(shapely.union_all([Polygon(lv.outline).buffer(-OVERLAP) for lv in inner]))
    deep = min([own.height, *(float(q.top.min()) for q in worked if q.groove and q.on == own.name)])
    return seats.manifold_to_trimesh(_prism(chart, area, deep - .1, own.height + share * min(walls)))


# ---------------------------------------------------------------- dished hollows

DISH_SINK = 0.25             # of the depth: how far the ellipsoid's middle stands over the face, so its mouth is crisp


@dataclass(frozen=True)
class Dish:
    """A round or oval hollow that is deepest in the middle (a sun disc, a cabochon's bed, a dimple). A sunk Level has a
    flat floor, and with a wide round edge it reads as a ring. centre, half (width, height): (s, v) mm; deep: mm."""
    name: str
    centre: tuple
    half: tuple
    deep: float


def dished(metal: trimesh.Trimesh, chart, dishes) -> trimesh.Trimesh:
    """`metal` with every Dish cut into the chart's face, after `laid` and before the finger hole."""
    solid = seats.trimesh_to_manifold(metal)
    before = len(solid.decompose())
    keep = math.sqrt(1 - (DISH_SINK / (1 + DISH_SINK)) ** 2)        # the section at the face is this much of the middle's
    dishes = list(dishes)
    _refuse([f'dish {d.name}: half {d.half}, deep {d.deep} mm: sizes are positive and a hollow is no deeper than it is '
             'wide (CD-039)' for d in dishes if not (min(d.half) > 0 and 0 < d.deep <= 2 * min(d.half))])
    for d in dishes:
        ball = trimesh.creation.icosphere(subdivisions=5)
        s, v, h = (ball.vertices * (d.half[0] / keep, d.half[1] / keep, (1 + DISH_SINK) * d.deep)).T
        placed = chart.place(s + d.centre[0], v + d.centre[1], h + DISH_SINK * d.deep)
        tool = trimesh.Trimesh(placed, ball.faces, process=False)
        if tool.volume < 0:                                       # a chart that mirrors
            tool.invert()
        solid = solid - seats.trimesh_to_manifold(tool)
    after = len(solid.decompose())
    if after != before:
        raise ValueError(f'{after} bodies where there were {before}: a dish cuts the metal apart')
    return seats.manifold_to_trimesh(solid)


# ---------------------------------------------------------------- the depth check

@dataclass(frozen=True)
class Row:
    name: str
    what: str                    # 'height' over the chart, 'wall' to the level round it, 'rise', 'width', 'step over ..'
    asked: float
    measured: float | None       # None: no free place to measure it

    @property
    def off(self) -> float:
        return math.inf if self.measured is None else abs(self.measured - self.asked)


def skin_height(mesh: trimesh.Trimesh, chart, places) -> np.ndarray:
    """Height over the chart of the metal's upper skin at (s, v) places; NaN where there is none."""
    p = np.asarray(places, float).reshape(-1, 2)
    tri = chart.read(np.asarray(mesh.vertices))[np.asarray(mesh.faces)]
    lo, hi = tri[..., :2].min(1), tri[..., :2].max(1)
    use = ((lo <= p.max(0)) & (hi >= p.min(0))).all(1)
    if isinstance(chart, Finger):
        use &= hi[:, 0] - lo[:, 0] < math.pi * chart.r            # a facet over the chart's own seam
    tri, lo, hi = tri[use], lo[use], hi[use]
    if not len(tri):
        return np.full(len(p), np.nan)
    at, f = shapely.STRtree(shapely.box(*lo.T, *hi.T)).query(shapely.points(p), predicate='intersects')
    a, e1, e2 = tri[f, 0], tri[f, 1] - tri[f, 0], tri[f, 2] - tri[f, 0]
    q = p[at] - a[:, :2]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    det = np.where(np.abs(det) > 1e-14, det, np.nan)               # a facet that stands upright has no height of its own
    with np.errstate(invalid='ignore'):
        x = (q[:, 0] * e2[:, 1] - q[:, 1] * e2[:, 0]) / det
        y = (e1[:, 0] * q[:, 1] - e1[:, 1] * q[:, 0]) / det
        ok = (x >= -1e-6) & (y >= -1e-6) & (x + y <= 1 + 1e-6)
        h = a[:, 2] + x * e1[:, 2] + y * e2[:, 2]
    out = np.full(len(p), -np.inf)
    np.maximum.at(out, at[ok], h[ok])
    return np.where(np.isfinite(out), out, np.nan)


def _middle(values) -> float | None:
    values = np.asarray(values, float)
    values = values[np.isfinite(values)]
    return float(np.median(values)) if len(values) else None


def _free_places(area, margin: float) -> np.ndarray:
    """Places of an area at least `margin` from its edge, or its innermost ones where it is narrower."""
    if area.is_empty:
        return np.empty((0, 2))
    s0, v0, s1, v1 = area.bounds
    pitch = max(math.sqrt(area.envelope.area) / 150, .01)
    p = np.stack(np.meshgrid(np.arange(s0, s1, pitch), np.arange(v0, v1, pitch)), -1).reshape(-1, 2)
    p = p[shapely.contains_xy(area, p)]
    if not len(p):
        return p
    d = shapely.distance(shapely.points(p), area.boundary)
    p = p[d >= min(margin, .9 * d.max())]
    return p[::len(p) // 3000 + 1]


def _level_rows(mesh, chart, motif: Motif, worked) -> list[Row]:
    rows, measured = [], {}
    prints = [q.footprint for q in worked]
    for k, lv in enumerate(motif.levels):
        later = [Polygon(q.outline).buffer(max(q.height - lv.height, 0) * WALL_LEAN) for q in motif.levels[k + 1:]
                 if Polygon(lv.outline).covers(Polygon(q.outline))]
        area = Polygon(lv.outline).difference(shapely.union_all([*later, *prints]))
        around = _holder(motif.levels, k)
        lean = abs(lv.height - around.height) * WALL_LEAN if around else 0.0
        edges = [q.edge for q in motif.levels[k + 1:]] + [lv.edge, lv.foot]
        places = _free_places(area, max(edges) + lean + .05)
        measured[lv.name] = _middle(skin_height(mesh, chart, places)) if len(places) else None
        rows.append(Row(lv.name, 'height', lv.height, measured[lv.name]))
        if around:
            ends = measured[lv.name], measured[around.name]
            rows.append(Row(lv.name, f'wall to {around.name}', lv.height - around.height,
                            None if None in ends else ends[0] - ends[1]))
    return rows


def _half_height_width(line: _Line, i: int) -> float:
    """Width asked for at half the stroke's height: the only width that every section shows on its flank."""
    rise, half, crown = float(line.rise[i]), float(line.half[i]), float(line.crown[i])
    straight, up = rise - crown, rise / 2
    if line.groove:
        half -= straight * WALL_LEAN
    if up <= straight:
        return 2 * (half + (straight - up) * WALL_LEAN)
    t = (up - straight) / crown
    if line.stroke.section == 'chisel':
        return 2 * math.sqrt(((1 - t) * (math.hypot(half, RIDGE) - RIDGE) + RIDGE) ** 2 - RIDGE ** 2)
    return 2 * half * {'round': math.sqrt(1 - t * t), 'flat': math.sqrt(1 - t)}[line.stroke.section]


def _stations(line: _Line, others, walls, reach: float) -> np.ndarray:
    """Samples of the middle line with nothing else within `reach`: no other stroke, no wall of a level, no end."""
    p = shapely.points(line.at)
    free = line.climb < 1e-6
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line.at, axis=0), axis=1))]
    if not line.closed:
        free &= np.minimum(along, along[-1] - along) > min(float(line.half.max()) + .1, .3 * along[-1])
    for q in others:
        free &= shapely.distance(p, q.footprint) > reach
    for outline, lean in walls:
        free &= shapely.distance(p, outline) > reach + lean
    at = np.flatnonzero(free)
    return at[np.linspace(0, len(at) - 1, min(len(at), 25)).astype(int)] if len(at) else at


def _stroke_rows(mesh, chart, line: _Line, others, walls, ground: float | None) -> list[Row]:
    """ground: the measured height of the level it stands on; None: read beside the stroke."""
    way, side, reach = -1 if line.groove else 1, _across(line.at), line.reach + FOOT + .1
    free, x = _stations(line, others, walls, reach + .05), np.arange(-reach, reach, .005)
    rise, width = [], []
    for i in free:
        h = way * skin_height(mesh, chart, line.at[i] + x[:, None] * side[i])
        beside = np.nanmedian(np.r_[h[:15], h[-15:]])
        rise.append(np.nanmax(h) - beside - line.rise[i])
        width.append((h > beside + line.rise[i] / 2).sum() * .005 - _half_height_width(line, i))
    ridge = free
    if not len(free) and ground is not None:                       # crowded: its ridge still shows
        ridge = _stations(line, others, walls, .05)
        rise = way * (skin_height(mesh, chart, line.at[ridge]) - ground) - line.rise[ridge] if len(ridge) else []

    def row(what: str, asked, off) -> Row:
        asked = float(np.median(asked))
        return Row(line.stroke.name, what, asked, None if _middle(off) is None else asked + _middle(off))
    wide = [_half_height_width(line, i) for i in (free if len(free) else [len(line.at) // 2])]
    return [row('rise' if way > 0 else 'depth', line.rise[ridge] if len(ridge) else line.rise, rise),
            row('width at half height', wide, width)]


def _step_rows(mesh, chart, upper: _Line, worked) -> list[Row]:
    rows = []
    for name in upper.stroke.over:
        lower = next(q for q in worked if q.stroke.name == name)
        cross = shapely.get_parts(LineString(upper.at).intersection(LineString(lower.at)))
        for x in cross[shapely.get_type_id(cross) == 0]:
            on_top = np.linalg.norm(upper.at - np.array(x.coords[0]), axis=1).argmin()
            far = shapely.distance(shapely.points(lower.at), LineString(upper.at)) - upper.reach
            near = np.linalg.norm(lower.at - np.array(x.coords[0]), axis=1) < 4 * upper.reach + .5
            beside = np.flatnonzero((far > FOOT + .05) & (far < .4) & near & (lower.climb < 1e-6))
            under = lower.top[beside].mean() if len(beside) else lower.top.max()
            asked = max(upper.stroke.step, float(upper.ground + upper.rise[on_top] - under))      # a tall one needs no climb
            high = _middle(skin_height(mesh, chart, upper.at[[on_top]]))
            low = _middle(skin_height(mesh, chart, lower.at[beside])) if len(beside) else None
            rows.append(Row(upper.stroke.name, f'step over {name}', asked, None if None in (high, low) else high - low))
    return rows


def depths(stl, chart, motif: Motif) -> list[Row]:
    """What was asked and what the written STL (a path, or a mesh) holds: every level, stroke and crossing."""
    mesh = stl if isinstance(stl, trimesh.Trimesh) else trimesh.load(Path(stl), force='mesh')
    worked = lines(motif)
    rows = _level_rows(mesh, chart, motif, worked)
    grounds = {r.name: r.measured for r in rows if r.what == 'height'}
    for q in worked:
        others = [o for o in worked if o is not q]
        walls = [(Polygon(lv.outline).exterior, abs(lv.height - (_holder(motif.levels, k) or lv).height) * WALL_LEAN + lv.edge)
                 for k, lv in enumerate(motif.levels)]
        rows += _stroke_rows(mesh, chart, q, others, walls, grounds.get(q.on)) + _step_rows(mesh, chart, q, worked)
    return rows


def report(rows: list[Row]) -> str:
    """The table for NOTES. A line that is off by more than TOLERANCE says so."""
    out = [f'{"part":<16}{"what":<26}{"asked":>7}{"measured":>10}']
    for r in rows:
        got = '-' if r.measured is None else f'{r.measured:.2f}'
        word = '  no free place to measure' if r.measured is None else '  OFF' if r.off > TOLERANCE else ''
        out.append(f'{r.name:<16}{r.what:<26}{r.asked:>7.2f}{got:>10}{word}')
    return '\n'.join(out)


def depth_from_shadow(shadow_mm: float, light_deg: float) -> float:
    """Depth of a wall whose shadow is `shadow_mm` wide on the ground, under a light `light_deg` above that ground."""
    if not 0 < light_deg < 90:
        raise ValueError(f'light {light_deg} degrees: between 0 and 90 above the ground')
    return shadow_mm * math.tan(math.radians(light_deg))


# ---------------------------------------------------------------- what casts

def _say_floors(motif: Motif) -> None:
    """Said with every build: the photo decides what stays, but no line that may not cast goes by unread."""
    for line in floors(motif):
        print(f'relief, may not cast: {line}')


def floors(motif: Motif) -> list[str]:
    """What may not cast or not survive polishing, one line each, for NOTES: the photo decides, the caster is told."""
    worked, out = lines(motif), []
    for q in worked:
        out += _stroke_floors(q)
    for i, a in enumerate(worked):
        for b in worked[i + 1:]:
            out += _pair_floors(a, b)
    for k, lv in enumerate(motif.levels):
        around = _holder(motif.levels, k)
        if around and lv.height < around.height:
            out += _recess_floors(motif, lv, around.height - lv.height)
        elif around and lv.height - around.height < SHOWS_MIN:
            out.append(f'{lv.name}: stands only {lv.height - around.height:.2f} mm proud, polishing takes 0.1 (CD-050)')
    return out


def _stroke_floors(q: _Line) -> list[str]:
    name, wide, high, out = q.stroke.name, 2 * q.half, q.rise, []
    along = np.r_[0, np.linalg.norm(np.diff(q.at, axis=0), axis=1)]
    thin = float(along[wide < STROKE_MIN - 1e-6].sum())
    if thin > STROKE_MIN:
        out.append(f'{name}: {wide.min():.2f} mm wide, under {STROKE_MIN} mm for {thin:.1f} mm of its length (CD-042)')
    most, rule = (SUNK_MAX, 'CD-040') if q.groove else (RAISED_MAX, 'CD-041')
    if high.max() > most + 1e-6:
        out.append(f'{name}: {high.max():.2f} mm {"deep" if q.groove else "high"}, at most {most} mm ({rule})')
    if high.min() < SHOWS_MIN - 1e-6:
        out.append(f'{name}: only {high.min():.2f} mm {"deep" if q.groove else "high"}, polishing takes 0.1 (CD-050)')
    if (high / wide)[wide >= STROKE_MIN - 1e-6].max(initial=0) > MAX_ASPECT + 1e-6:
        out.append(f'{name}: {"deeper" if q.groove else "higher"} than it is wide (CD-039, CD-043)')
    return out


def _pair_floors(a: _Line, b: _Line) -> list[str]:
    if a.ground != b.ground:
        return []
    la, lb, names = LineString(a.at), LineString(b.at), f'{a.stroke.name} and {b.stroke.name}'
    if la.crosses(lb):
        ends = [shapely.Point(q.at[i]) for q in (a, b) if not q.closed for i in (0, -1)]
        x = la.intersection(lb)
        joint = any(p.distance(x) <= max(a.reach, b.reach) + .1 for p in ends)
        if joint or a.stroke.name in b.stroke.over or a.groove or b.groove:
            return []
        return [f'{names} cross in one plane and melt together: name the upper one\'s `over`']
    i, d, _ = _nearest(a, b.at)
    gap = float((d - _at(a.half, i) - b.half).min())
    if 1e-3 < gap < GAP_MIN - 1e-6:
        return [f'{names}: {gap:.2f} mm between them, under {GAP_MIN} mm investment breaks or it fills (CD-040)']
    return []


def _recess_floors(motif: Motif, lv: Level, deep: float) -> list[str]:
    """A trench narrower than it is deep breaks its core of investment."""
    inner = [Polygon(q.outline).buffer((q.height - lv.height) * WALL_LEAN) for q in motif.levels
             if q is not lv and q.height > lv.height and Polygon(lv.outline).covers(Polygon(q.outline))]
    outer = Polygon(lv.outline).buffer(-deep * WALL_LEAN)
    if outer.is_empty or len(shapely.get_parts(outer)) > 1:        # the walls meet: nowhere left of its floor, or a pinch
        gaps = [0.0]
    elif inner:
        gaps = [q.distance(outer.boundary) for q in inner]
    else:
        gaps = [2 * shapely.length(shapely.maximum_inscribed_circle(outer, .02))]
    out = []
    if min(gaps) < max(deep * MAX_ASPECT, GAP_MIN) - 1e-6:
        out.append(f'{lv.name}: {min(gaps):.2f} mm wide on its floor and {deep:.2f} mm deep: wider than deep, and '
                   f'{GAP_MIN} mm or more (CD-039, CD-040)')
    if deep < SHOWS_MIN - 1e-6:
        out.append(f'{lv.name}: only {deep:.2f} mm deep, polishing takes 0.1 (CD-050)')
    return out
