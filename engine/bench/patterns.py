"""Filigree: a frame wire filled with a repeated pattern on any chart, and the check of its openings.

    plate = Panel('plate', Flat(), outline, holes=[drain(0, 0)])              # outline: (s, v) mm, the metal's edge
    dome = Panel('dome', Dome(9), outline)
    wall = round_wall('wall', Finger(31), -6, 6)                              # a whole turn: it closes without a seam
    metal = wires.solid(plate.chart, [*plate.frame_wires(), *lattice(plate, 2.4)])
    check_openings(metal, plate.chart)

The pattern is laid out in the chart's mm; the wires keep their gauge in true mm on every chart. An opening that would
be too small to cast is closed on purpose with a web. Gauges: CONVENTIONS §4 through engine/lattice.py.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

import lattice as engine_lattice
import numpy as np
import shapely
import trimesh
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from stone_policy import SEAT

from .strands import WIRE_MIN, Dots
from .trace import Finger
from .wires import Wire

INFILL, FRAME = engine_lattice.GAUGES['infill'], engine_lattice.GAUGES['outline']     # 0.28 and 0.62 mm
FRAME_MIN = engine_lattice.GAUGES['outline_range'][0]
HOLE_MIN = SEAT['cip_hole_min_mm']        # 0.4 mm: a smaller opening may fill in casting (CHECKLIST, CIP-034)
NECK = 0.1                                # mm, half the width of a neck between wires that a fillet fills
HOLE_SPARE = 0.05                         # mm more in the layout, for the fillets in the opening's corners
DRAIN = 0.8                               # mm, vents of a hollow (CONVENTIONS §4 hollow links)
LINE_STEP = 0.05                          # mm between the points of a curved pattern line
CURVED = ('flower_of_life', 'scales')     # the other patterns are straight from corner to corner
VOTES = 8                                 # surface points that say whether a place is in metal: at the sharp corner
#                                           of an opening a single one can be wrong
WEB_STEP = 0.05                           # mm between the places of a web: flat within 4 um
CROSS = math.radians(60)                  # lattice.diamond's angle between its two families
# mm along s after which each pattern of engine/lattice.py repeats, for a cell of 1 mm
REPEAT = {'flower_of_life': 1.0, 'hex': 1.0, 'scales': 1.0, 'grid': 1.0,
          'diamond': 1 / (math.sin(CROSS) * math.sin(CROSS / 2))}
FRAMED = ('star',)      # not round a whole turn: its sharp corners leave pinholes on a coarse grid


@dataclass(frozen=True)
class Dome:
    """A sphere of radius r whose top is at height z over X, Y: s, v: mm of arc from the top towards +X and +Y; h: mm
    outwards (an earring dome). Towards the rim the chart's mm across the slope come out shorter on the metal."""
    r: float
    z: float = 0.0

    def place(self, s, v, h=0.0) -> np.ndarray:
        s, v, h = np.broadcast_arrays(*(np.asarray(q, float) for q in (s, v, h)))
        return self.normal(s, v) * (self.r + h)[..., None] + [0, 0, self.z - self.r]

    def read(self, points) -> np.ndarray:
        p = np.asarray(points, float) - [0, 0, self.z - self.r]
        across, size = np.hypot(p[..., 0], p[..., 1]), np.linalg.norm(p, axis=-1)
        arc = self.r * np.arctan2(across, p[..., 2]) / np.maximum(across, 1e-12)
        return np.stack([p[..., 0] * arc, p[..., 1] * arc, size - self.r], -1)

    def hit(self, origin, dirs) -> np.ndarray:
        """Where rays first meet the surface; NaN where they pass it."""
        o = np.asarray(origin, float) - [0, 0, self.z - self.r]
        a, b = (dirs ** 2).sum(-1), (dirs * o).sum(-1)
        with np.errstate(invalid='ignore'):
            return origin + dirs * ((-b - np.sqrt(b * b - a * (o @ o - self.r ** 2))) / a)[..., None]

    def normal(self, s, v) -> np.ndarray:
        s, v = np.broadcast_arrays(np.asarray(s, float), np.asarray(v, float))
        a = np.hypot(s, v) / self.r
        k = np.sinc(a / np.pi) / self.r
        return np.stack([s * k, v * k, np.cos(a)], -1)


def _turn(chart) -> float | None:
    """mm of s after which the chart comes back to the same place."""
    return 2 * math.pi * chart.r if isinstance(chart, Finger) else None


@dataclass(frozen=True)
class Panel:
    """A framed field on a chart. outline and holes are the metal's edges, (s, v) mm; frame: width of the frame wire."""
    name: str
    chart: object
    outline: object
    holes: tuple = ()
    frame: float = FRAME
    whole_turn: bool = False       # made by round_wall: only the outline's two rims are framed

    def __post_init__(self):
        if self.frame < FRAME_MIN:
            raise ValueError(f'{self.name}: a frame of {self.frame} mm, at least {FRAME_MIN} mm')
        edge = Polygon(self.outline)
        if not edge.is_valid:
            raise ValueError(f'{self.name}: the outline crosses itself')
        for i, hole in enumerate(self.holes):
            if not edge.contains(Polygon(hole).buffer(self.frame)):
                raise ValueError(f'{self.name}: no room for a {self.frame} mm frame between hole {i} and the edge')
        if self.field.is_empty or self.field.geom_type != 'Polygon' or len(self.field.interiors) != len(self.holes):
            raise ValueError(f'{self.name}: too narrow somewhere for a frame of {self.frame} mm, or two holes too close')

    @property
    def field(self) -> Polygon:
        """What the middle lines of the frame wires enclose."""
        edge, half = Polygon(self.outline), self.frame / 2
        if self.whole_turn:
            s0, v0, s1, v1 = edge.bounds
            inside = box(s0, v0 + half, s1, v1 - half)
        else:
            inside = edge.buffer(-half)
        return inside.difference(shapely.union_all([Polygon(h).buffer(half, 32) for h in self.holes]))

    @property
    def rings(self) -> list[np.ndarray]:
        """The frame's closed middle lines: for a frame of plain, twisted or beaded wire."""
        if self.whole_turn:
            s0, v0, s1, v1 = self.field.bounds
            edge = [np.array([(s0, v), (s1, v)]) for v in (v0, v1)]
        else:
            edge = [np.array(self.field.exterior.coords)]
        return edge + [np.array(r.coords) for r in self.field.interiors]

    def frame_wires(self, height: float | None = None) -> list[Wire]:
        return [Wire(f'{self.name} frame {i}', ring, self.frame, height or self.frame, smooth=None)
                for i, ring in enumerate(self.rings)]


def round_wall(name: str, chart: Finger, v0: float, v1: float, holes=(), frame: float = FRAME) -> Panel:
    """The panel from v0 to v1 that goes once round the chart: a bangle's or a band's wall."""
    half = _turn(chart) / 2
    return Panel(name, chart, [(-half, v0), (half, v0), (half, v1), (-half, v1)], tuple(holes), frame, whole_turn=True)


def drain(s: float, v: float, diameter: float = DRAIN) -> np.ndarray:
    """A round hole for Panel(holes=...), wide enough for investment and resin to leave."""
    if diameter < HOLE_MIN:
        raise ValueError(f'drain at {(s, v)}: {diameter} mm closes in casting, at least {HOLE_MIN} mm')
    return np.array(Point(s, v).buffer(diameter / 2, 32).exterior.coords)


def _curves(pattern: str, cell: float, area) -> np.ndarray:
    """The lines of a pattern of engine/lattice.py over the bounds of `area`, a cell or a crossing on their middle."""
    s0, v0, s1, v1 = area.bounds
    middle, reach = np.array([s0 + s1, v0 + v1]) / 2, max(s1 - s0, v1 - v0) / 2
    apart = cell / math.sin(CROSS) if pattern == 'diamond' else cell
    span = 2 * apart * math.ceil((math.sqrt(2) * reach + cell) / apart)     # an even number, so that a line goes through
    half = (span - 2 * cell) / math.sqrt(8)
    lines, cells = engine_lattice.PATTERNS[pattern](middle - half, middle + half, cell,
                                                    step=LINE_STEP if pattern in CURVED else cell)
    shift = middle - cells[np.linalg.norm(cells - middle, axis=1).argmin()] if len(cells) else np.zeros(2)
    out = np.array([LineString(q + shift) for q in lines])
    out = out[shapely.intersects(out, box(*area.bounds))]
    if pattern == 'hex':        # neighbouring cells share their edges: each edge once
        out = shapely.get_parts(shapely.line_merge(shapely.union_all(shapely.set_precision(out, 1e-6))))
    return out


def _one_turn(shapes: np.ndarray, turn: float, seam: float) -> np.ndarray:
    """Of shapes that repeat every `turn` mm of s, each once and whole. A line longer than a turn is cut to one turn."""
    s0, _, s1, _ = shapely.bounds(shapes).T
    long = s1 - s0 > turn
    own = ~long & ((s0 + s1) / 2 >= seam) & ((s0 + s1) / 2 < seam + turn)
    return np.concatenate([shapes[own], shapely.intersection(shapes[long], box(seam, -1e3, seam + turn, 1e3))])


def _inside(lines: np.ndarray, field) -> np.ndarray:
    """The parts of the lines in the field, a closed line that lies in it whole."""
    parts = shapely.get_parts(shapely.line_merge(shapely.intersection(lines, field)))
    return parts[(shapely.get_type_id(parts) == 1) & (shapely.length(parts) > 1e-6)]


def _narrowest(chart, s: float, v: float, e: float = 1e-3) -> float:
    """mm on the metal for one chart mm at (s, v), in the direction where it is least."""
    along = [(chart.place(s + a, v + b) - chart.place(s - a, v - b)) / (2 * e) for a, b in ((e, 0), (0, e))]
    return float(np.linalg.svd(np.array(along), compute_uv=False).min())


def _slivers(field, lines: np.ndarray, panel: Panel, wire: float) -> list[Polygon]:
    """The openings of the layout that would close in casting. Only those that the frame cuts off may be closed on
    purpose; when the pattern's own openings are too small the cell is wrong, and that is refused."""
    metal = shapely.union_all(shapely.buffer(lines, wire / 2))
    inside = field.buffer(-panel.frame / 2)
    air = shapely.get_parts(inside.difference(metal))
    size = 2 * shapely.length(shapely.maximum_inscribed_circle(air, 0.01))
    middle = shapely.get_coordinates(shapely.centroid(air))
    size *= [_narrowest(panel.chart, *m) for m in middle]
    small = size < HOLE_MIN + HOLE_SPARE
    whole = small & (shapely.distance(air, inside.boundary) > 1e-6)
    if whole.any():
        d, (s, v) = size[whole].min(), middle[whole][size[whole].argmin()]
        raise ValueError(f'{panel.name}: the pattern leaves openings of {d:.2f} mm (s {s:.1f}, v {v:.1f}), at least '
                         f'{HOLE_MIN + HOLE_SPARE:.2f} mm in the layout: use a larger cell')
    return list(air[small])


def _merged(field, lines: np.ndarray, panel: Panel, wire: float) -> np.ndarray:
    """The pieces of the lines between their crossings, less the shortest one beside each opening too small to cast, and
    less what that leaves ending in the air."""
    pieces = list(shapely.get_parts(shapely.union_all(shapely.set_precision(lines, 1e-6))))
    edge = field.boundary
    while True:
        small = _slivers(field, np.array(pieces, dtype=object), panel, wire)
        # a pocket behind a neck that the fillet closes is an opening of its own on the metal
        air = field.buffer(-panel.frame / 2).difference(shapely.union_all(shapely.buffer(pieces, wire / 2)))
        cores = shapely.get_parts(air.buffer(-NECK))
        room = 2 * (shapely.length(shapely.maximum_inscribed_circle(cores, 0.01)) + NECK)
        small += list(shapely.buffer(cores[room < HOLE_MIN + HOLE_SPARE], NECK))
        drop = set()
        for opening in small:
            beside = [i for i, q in enumerate(pieces) if q.distance(opening) < wire / 2 + 0.02]
            if beside and not drop.intersection(beside):
                drop.add(min(beside, key=lambda i: pieces[i].length))
        if not drop:
            break                       # the frame itself closes it: a web
        pieces = [q for i, q in enumerate(pieces) if i not in drop]
        while True:
            ends = [[tuple(np.round(q.coords[k], 4)) for k in (0, -1)] for q in pieces]
            met = Counter(e for pair in ends for e in pair)
            loose = {i for i, pair in enumerate(ends)
                     if any(met[e] == 1 and edge.distance(Point(e)) > 1e-3 for e in pair)}
            if not loose:
                break
            pieces = [q for i, q in enumerate(pieces) if i not in loose]
    return np.array(pieces, dtype=object)


def _web(name: str, openings, wire: float) -> Dots:
    """A plate as thick as the wire over the openings, up to the middles of the wires round them."""
    places = []
    for a in openings:
        s0, v0, s1, v1 = a.bounds
        s, v = np.meshgrid(np.arange(s0, s1, WEB_STEP), np.arange(v0, v1, WEB_STEP))
        inner = shapely.contains_xy(a, s, v)
        places += [np.stack([s[inner], v[inner]], 1), shapely.get_coordinates(a.exterior.segmentize(WEB_STEP))]
    return Dots(name, np.concatenate(places), wire)


def lattice(panel: Panel, cell: float, pattern: str = 'flower_of_life', wire: float = INFILL,
            height: float | None = None, ribs=(), merge: bool = False) -> list:
    """The wires that fill the panel, and the web over the openings too small to cast. On a whole turn the cell is
    changed a little so that the pattern comes round even. ribs: (s, v) polylines of inner rails of the frame's width
    (their wires are the caller's); what they cut off too small is webbed as at the frame. merge (a framed panel, not a
    whole turn): the wires come as their pieces between crossings, and instead of a web the shortest wire beside a
    too small opening is left out."""
    if pattern not in (*REPEAT, *FRAMED):
        raise ValueError(f'{panel.name}: no pattern {pattern!r}; known: {sorted((*REPEAT, *FRAMED))}')
    height = wire if height is None else height
    if min(wire, height) < WIRE_MIN or wire > panel.frame:
        raise ValueError(f'{panel.name}: infill of {wire} x {height} mm, from {WIRE_MIN} mm up to the frame {panel.frame} mm')
    field, turn = panel.field, _turn(panel.chart) if panel.whole_turn else None
    s0, v0, s1, v1 = field.bounds
    if turn:
        if pattern in FRAMED:
            raise ValueError(f'{panel.name}: {pattern} is for a framed panel, not round a whole turn')
        n = round(turn / (cell * REPEAT[pattern]))
        if n < 3:
            raise ValueError(f'{panel.name}: a cell of {cell} mm goes only {n} times round {turn:.1f} mm')
        cell = turn / (n * REPEAT[pattern])
        beside = [shapely.affinity.translate(field, k * turn) for k in (-1, 0, 1)]
        field = shapely.union_all([*beside, *(box(e - 1e-6, v0, e + 1e-6, v1) for e in (s0, s1))])
    if ribs:
        field = field.difference(shapely.union_all([LineString(q).buffer(1e-3) for q in ribs]))
    lines = _inside(_curves(pattern, cell, field), field)
    if merge:
        if turn:
            raise ValueError(f'{panel.name}: merge is for a framed panel, not a whole turn')
        lines = _merged(field, lines, panel, wire)
    small = np.array(_slivers(field, lines, panel, wire), dtype=object)
    if turn:
        seam = -turn / 2 + 0.13 * cell      # off the pattern's own lines
        lines, small = _one_turn(lines, turn, seam), _one_turn(small, turn, seam) if len(small) else small
    out = [Wire(f'{panel.name} {pattern} {i}', shapely.get_coordinates(q), wire, height, smooth=None)
           for i, q in enumerate(lines)]
    return out + ([_web(f'{panel.name} web', small, wire)] if len(small) else [])


@dataclass(frozen=True)
class Opening:
    d_mm: float          # the largest ball in it, its middle on the chart
    s: float
    v: float


def _surface(metal: trimesh.Trimesh, apart: float) -> tuple[np.ndarray, np.ndarray]:
    """Points no further than `apart` from each other all over the metal, and the unit way out of it at each."""
    xyz, faces = np.asarray(metal.vertices), np.asarray(metal.faces)
    if max(np.linalg.norm(xyz[faces[:, k]] - xyz[faces[:, k - 1]], axis=1).max() for k in range(3)) > apart:
        xyz, faces = trimesh.remesh.subdivide_to_size(xyz, faces, apart)
    a, b, c = (xyz[faces[:, k]] for k in range(3))
    out = np.cross(b - a, c - a)
    normal = np.stack([sum(np.bincount(f, q, len(xyz)) for f in faces.T) for q in out.T], 1)
    return xyz, normal / np.linalg.norm(normal, axis=1, keepdims=True)


def _regions(air: np.ndarray, closed: bool) -> tuple[np.ndarray, int]:
    """The separate patches of air numbered from 1; closed: the first row lies next to the last one."""
    label, n = ndimage.label(air, np.ones((3, 3)))
    if closed:
        both = air[0] & air[-1]
        links = coo_matrix((np.ones(both.sum()), (label[0][both], label[-1][both])), shape=(n + 1, n + 1))
        n, group = connected_components(links, directed=False)
        label, n = group[label], n - 1       # group 0 is the metal: label 0 comes first and has no link
    return label, n


def _widest_places(d: np.ndarray, closed: bool, step: float) -> np.ndarray:
    """(n, 2) grid index of the widest place of each patch of air that does not reach the grid's border. The grid cuts
    the sharp tip of an opening into crumbs: a crumb next to something wider belongs to it."""
    label, n = _regions(d > 0, closed)
    border = [label[:, 0], label[:, -1]] + ([] if closed else [label[0], label[-1]])
    inner = np.setdiff1d(np.arange(1, n + 1), np.concatenate(border))
    if not len(inner):
        return np.empty((0, 2), int)
    at = np.array(ndimage.maximum_position(d, label, inner))
    near, _ = _regions(ndimage.binary_dilation(d > 0, np.ones((3, 3))), closed)
    widest_near = ndimage.maximum(d, near, near[tuple(at.T)])
    return at[d[tuple(at.T)] >= np.minimum(widest_near, 1.5 * step)]


def openings(metal: trimesh.Trimesh, chart, step: float = 0.05) -> list[Opening]:
    """Every opening of the finished metal at the chart's surface, the smallest first, measured in true mm. What is
    open to the panel's outside is not an opening. A plate behind an opening is not seen here; a hollow that it seals
    is refused by wires.solid."""
    points, normals = _surface(metal, 2 * step)
    q = chart.read(points)
    (s0, v0), (s1, v1) = q[:, :2].min(0) - 3 * step, q[:, :2].max(0) + 3 * step
    turn = _turn(chart)
    closed = turn is not None and s1 - s0 >= turn
    s = np.linspace(-turn / 2, turn / 2, math.ceil(turn / step), endpoint=False) if closed else np.arange(s0, s1, step)
    v = np.arange(v0, v1, step)
    p = chart.place(*np.meshgrid(s, v, indexing='ij'))
    tree = cKDTree(points)

    def room(q: np.ndarray) -> np.ndarray:
        """Radius of the largest ball round each place, 0 in metal."""
        d, i = tree.query(q, k=VOTES, workers=-1)
        outside = sum(((q - points[i[..., k]]) * normals[i[..., k]]).sum(-1) for k in range(VOTES)) > 0
        return np.where(outside, d[..., 0], 0)
    d = room(p)
    at = _widest_places(d, closed, step)
    if not len(at):
        return []
    beside = np.stack(np.meshgrid(*[np.linspace(-step, step, 21)] * 2), -1).reshape(-1, 2)
    fine = np.stack([s[at[:, 0]], v[at[:, 1]]], 1)[:, None] + beside       # the widest place lies between grid points
    d = room(chart.place(fine[..., 0], fine[..., 1]))
    best = np.arange(len(at)), d.argmax(1)
    rows = np.column_stack([2 * d[best], fine[best]]).round(3).tolist()
    return [Opening(*row) for row in sorted(rows)]


def check_openings(metal: trimesh.Trimesh, chart, smallest: float = HOLE_MIN) -> list[Opening]:
    """The openings, all at least `smallest` mm. Raises with the place of each one that would close in casting."""
    found = openings(metal, chart)
    if not found:
        raise ValueError('the metal has no opening at the chart: nothing drains through it')
    if bad := [o for o in found if o.d_mm < smallest]:
        where = '; '.join(f'{o.d_mm} mm at s {o.s}, v {o.v}' for o in bad[:5])
        raise ValueError(f'{len(bad)} of {len(found)} openings are under {smallest} mm: {where}')
    return found
