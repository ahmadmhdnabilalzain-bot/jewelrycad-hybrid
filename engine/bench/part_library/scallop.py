"""A carved field round small stones, as a bench jeweller cuts it down after setting: a sunk floor, a soft raised rim round
every stone that joins the border as scallops, an arm of metal from every bead into the border, a border with a soft roll.

    field = scallop.carve(trace.Flat(...), stones, beads, border, karat=18, under=-1.0)
    metal = seats.apply_settings(metal - field.cut + field.add, [setting]) + field.bed     # seats and beads, then the bed

chart: the surface the stones' seats lie on, flat or curved (`trace.Flat`, `trace.Finger`, `chart.Face`); stones: rows of
(s, v, diameter) on it; beads: rows of (s, v, diameter), where they stand already; border: the closed line (s, v) of the
field's edge, the inner side of a lip (`edge='lip'`) or a ribbon's own outline (`edge='free'`, which gets a rounded rim).
All heights are mm over the chart. The stones' girdles lie `seats.girdle_height` over it, as `seats.seat_only` puts them.

Limits: an arm is at least as wide as the karat's smallest bead (`seats.bead_floor`), the metal under the sunk floor at
least `seats.RULES['pave_plate']`. Tested with stones of 0.9 to 1.6 mm, in 18k and 21k. Between two
stones less than WEB (0.13 mm) apart the metal ends (WEB - gap) / 2 under the lowest girdle of the field: 0.015 at a gap of 0.10,
0.04 at 0.05, at any stone size, because a thinner web would stand up as a blade that neither prints nor polishes. The stone
does not rest there: its seat's cone and the beads at both ends of the web hold it. For a web within 0.02 leave 0.09. Nothing here stands in a stone's way: the well over each girdle is cut free.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import seats
import shapely
from scipy import ndimage
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import Delaunay, cKDTree

STONE = (0.9, 2.0)      # mm, round: smaller has no room for a bead that casts
SUNK = 0.20             # the floor lies this far under the girdles
RIM = 0.02              # the rim's top over the girdle's upper edge: the stone sits in it, the bead still closes over
RIM_W = 0.05            # its flat beside the stone, before it rolls down to the floor
RIM_FALL = 0.36         # and the way it rolls down on: one broad soft slope
GROOVE = 0.16           # the cut on both sides of an arm, where the rim ends
ARM_FOOT = 0.10         # an arm runs out softly this far beside its width
FAN = 0.5               # an arm is wider by this share where it runs into the border
LIP = 0.12              # the border's top over the girdles, where the caller names no other
ROLL = 0.35             # the border's roll: a thinner one is polished away
WEB = 0.13              # metal between two stones: where their girdles leave less, it stops under them, where there is more
BED_FIT = 0.02          # the bed stands this far off the stones, on the diameter
WELL = 0.01             # air round a girdle, on the radius
BALL = 0.20             # where a stone stands this near the border there is no room for a cut between them that prints or polishes:
NEAR = (0.32, 0.46)     # its rim runs into the border as a scallop, filled as a ball of this radius would. mm from girdle to border:
                        # all filled, nothing filled
ARM_LOW = 0.08          # with a slope: an arm crosses the ditch this far under the collars, so that the ditch reads as one
COLLAR_FALL = 0.24      # the collar's way down to the floor,
SOFT = 0.10             # how softly collar, arms and slope run into each other,
NOTCH = 0.16            # and the radius that fills the notches between stones and beads
STEP = 0.02             # the net the face is drawn on


@dataclass
class Field:
    add: m3d.Manifold                       # metal, from `under` up to the carved face
    cut: m3d.Manifold                       # everything over that face, and the stones' wells
    cores: list = field(default_factory=list)       # `cores`: what is left of each bead once its seats are cut
    bed: m3d.Manifold = None                # the same metal close round every stone, to be added AFTER the seats are cut
    arms: list = field(default_factory=list)        # (bead, ('border' | bead number), length, width)
    floor: float = 0.0                      # the sunk floor over the chart
    plate: float = 0.0                      # metal under it


def _ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _larger(a, b, k: float = 0.05):
    """The larger of two heights, running into each other without a crease."""
    return np.maximum(a, b) + np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


def _off(p: np.ndarray, a, b) -> np.ndarray:
    """Distance of the points from the stretch a to b."""
    a, d = np.asarray(a, float), np.asarray(b, float) - np.asarray(a, float)
    t = np.clip((p - a) @ d / max(float(d @ d), 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * d, axis=1)


def _clear(a, b, stones: np.ndarray, spare: float = 0.0) -> bool:
    """The stretch a to b passes over no stone."""
    return all(_off(s[None, :2], a, b)[0] > s[2] / 2 - spare for s in stones)


def _arms(stones, beads, edge: shapely.Polygon, width: float | None, least: float) -> list:
    """Where each bead's arm runs, between the stones: the nearest place of the border, or another bead if that is nearer."""
    out, line = [], edge.exterior
    ways = np.array([line.interpolate(s).coords[0] for s in np.arange(0, line.length, 0.02)])
    for i, (s, v, d) in enumerate(beads):
        at = np.array([s, v])
        w = float(d) if width is None else float(width)
        if w < least - 1e-9:
            raise ValueError(f'an arm of {w:g} mm at bead {i}: at least {least:g}, the smallest bead of this karat')
        ends = [('border', p) for p in ways] + [(j, b[:2]) for j, b in enumerate(beads) if j != i]
        far = np.array([np.linalg.norm(p - at) for _, p in ends])
        free = next((k for k in np.argsort(far) if _clear(at, ends[k][1], stones)), None)
        if free is None:
            raise ValueError(f'bead {i} stands free: no way to the border or to another bead between the stones')
        out.append((i, ends[free][0], at, ends[free][1], w))
    return out


def _along(line, step: float) -> np.ndarray:
    return np.array([line.interpolate(k).coords[0] for k in np.linspace(0, line.length, max(int(line.length / step), 8) + 1)[:-1]])


def _net(area: shapely.Polygon, step: float, deep: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(points, triangles, its outer edges): a net that ends on the border itself, without slivers, and runs
    parallel to it over its roll, `deep` wide: triangles that lie across a steep roll show as a broken line."""
    rim = _along(area.exterior, step)
    shape, rows = shapely.Polygon(rim), []
    inner = shape
    for q in np.arange(1, int(deep / (0.6 * step)) + 1) * 0.6 * step:
        inner = area.buffer(-q, 32)
        for part in getattr(inner, 'geoms', [inner]):
            if not part.is_empty:
                rows.append(_along(part.exterior, step))
    (s0, v0), (s1, v1) = np.array(area.bounds).reshape(2, 2)
    s, v = np.meshgrid(np.arange(s0, s1, step), np.arange(v0, v1, step * np.sqrt(0.75)), indexing='ij')
    s = s + step / 2 * (np.arange(s.shape[1]) % 2)
    p = np.stack([s.ravel(), v.ravel()], 1)
    p = p[shapely.contains_xy(inner.buffer(-0.6 * step), p[:, 0], p[:, 1])]
    p = np.vstack([rim, *rows, p])
    keep = np.ones(len(p), bool)            # rows from both sides meet in the middle of a ribbon: the first come stays
    for a, b in sorted(cKDTree(p).query_pairs(0.45 * step)):
        if keep[a] and b >= len(rim):
            keep[b] = False
    p = p[keep]
    tri = Delaunay(p).simplices
    middle = p[tri].mean(1)
    tri = tri[shapely.contains_xy(shape, middle[:, 0], middle[:, 1])]
    a, b, c = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    turn = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    tri, turn = tri[np.abs(turn) > 1e-3 * step ** 2], turn[np.abs(turn) > 1e-3 * step ** 2]      # none along a straight border
    tri = np.where((turn < 0)[:, None], tri[:, ::-1], tri)
    edges = np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    known = {(int(a), int(b)) for a, b in edges}
    return p, tri, np.array([e for e in known if e[::-1] not in known])


def _body(net, top: np.ndarray, flat: float) -> m3d.Manifold:
    """The metal between the face over the net and a flat one at `flat`, whichever is the higher."""
    p, tri, edges = net
    n, (ring, after) = len(p), edges.T
    points = np.vstack([np.column_stack([p, top]), np.column_stack([p, np.full(n, flat)])])
    side = np.vstack([np.stack([ring, ring + n, after + n], 1), np.stack([ring, after + n, after], 1)])
    face = np.vstack([tri, tri[:, ::-1] + n, side])
    man = m3d.Manifold(m3d.Mesh64(points, (face if flat < top.min() else face[:, ::-1]).astype(np.uint64)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f'the carved face is not a solid ({man.status()})')
    return man


def _closed(face, area: shapely.Polygon, step: float):
    """How far the face must rise at each place so that a ball of radius BALL reaches the floor of every valley."""
    (s0, v0), (s1, v1) = np.array(area.bounds).reshape(2, 2)
    pad = BALL + 2 * step
    s, v = np.arange(s0 - pad, s1 + pad, step), np.arange(v0 - pad, v1 + pad, step)
    p = np.stack([k.ravel() for k in np.meshgrid(s, v, indexing='ij')], 1)
    outside = ~shapely.contains_xy(area, p[:, 0], p[:, 1])
    line = area.exterior                    # past the border the face goes on as high as it is there
    near = shapely.points(p[outside])
    p[outside] = shapely.get_coordinates(shapely.line_interpolate_point(line, shapely.line_locate_point(line, near)))
    h = face(p).reshape(len(s), len(v))
    n = int(np.ceil(BALL / step))
    k = np.arange(-n, n + 1) * step
    far = k[:, None] ** 2 + k[None] ** 2
    ball = np.where(far <= BALL ** 2, np.sqrt(np.maximum(BALL ** 2 - far, 0)) - BALL, 0)
    up = ndimage.grey_closing(h, footprint=far <= BALL ** 2, structure=ball) - h
    return RegularGridInterpolator((s, v), ndimage.gaussian_filter(np.maximum(up, 0), 1.0))


def _polished(face, area: shapely.Polygon, step: float, soft: float = 0.05):
    """The same face without a crease, as polishing leaves it; the border itself keeps its height."""
    (s0, v0), (s1, v1) = np.array(area.bounds).reshape(2, 2)
    pad = 5 * soft
    s, v = np.arange(s0 - pad, s1 + pad, step), np.arange(v0 - pad, v1 + pad, step)
    h = face(np.stack([k.ravel() for k in np.meshgrid(s, v, indexing='ij')], 1)).reshape(len(s), len(v))
    smooth = RegularGridInterpolator((s, v), ndimage.gaussian_filter(h, soft / step), method='cubic')

    def out(p):
        inside = _ease(shapely.distance(area.exterior, shapely.points(p)) / (3 * soft))
        return face(p) * (1 - inside) + smooth(p) * inside
    return out


def cores(stones, beads) -> list[tuple[float, float]]:
    """What the setter's bur, as wide as each stone, leaves of every bead: (share of its section, mm across the thickest
    place that is left). `stones`, `beads`: as for `carve`."""
    out = []
    for s, v, d in beads:
        whole = shapely.Point(s, v).buffer(d / 2, 64)
        left = whole.difference(shapely.union_all([shapely.Point(a, b).buffer(w / 2, 128) for a, b, w in stones]))
        wide = 0.0 if left.is_empty else 2 * shapely.maximum_inscribed_circle(left, 1e-3).length
        out.append((left.area / whole.area, wide))
    return out


def carve(chart, stones, beads, border, *, karat: int, under: float, edge: str = 'lip', lip: float | None = None,
          sunk: float = SUNK, rim: float = RIM, roll: float = ROLL, arm: float | None = None, clearance: float = 1.0,
          step: float = STEP, slope=None, arm_low: float = ARM_LOW) -> Field:
    """under: the underside of the metal, over the chart (a piece's own body below it is untouched); lip: the border's
    height; arm: every arm's width (the bead's own if not said); clearance: how far above the face the old metal goes.
    slope: the border's whole inner side as one function, heights over the chart at points (n, 2), for instance a profile
    turned round a disc. The field is then ONE surface: that slope, and a single collar round stones and beads together,
    joined softly; no cuts beside the arms, which run `arm_low` under the collar."""
    stones, beads = np.atleast_2d(np.asarray(stones, float)), np.atleast_2d(np.asarray(beads, float))
    if edge not in ('lip', 'free'):
        raise ValueError(f"edge {edge!r}: 'lip' or 'free'")
    if not (STONE[0] <= stones[:, 2].min() and stones[:, 2].max() <= STONE[1]):
        raise ValueError(f'stones of {stones[:, 2].min():g} to {stones[:, 2].max():g} mm: {STONE[0]:g} to {STONE[1]:g}')
    area = shapely.Polygon(np.asarray(border, float)).buffer(0)
    if area.geom_type != 'Polygon' or area.interiors:
        raise ValueError('the border: one closed line that does not cross itself')
    out = [i for i, (s, v, d) in enumerate(stones) if not area.contains(shapely.Point(s, v).buffer(d / 2))]
    if out:
        raise ValueError(f'stones {out} reach over the border')
    least = max(seats.bead_floor(float(d), karat) for d in stones[:, 2])
    arms = _arms(stones, beads, area, arm, least)
    girdle = np.array([seats.girdle_height(float(d)) for d in stones[:, 2]])
    upper = girdle + seats.GEM['girdle'] * stones[:, 2]
    floor = float(girdle.min()) - sunk
    if floor - under < seats.RULES['pave_plate'] - 1e-9:
        raise ValueError(f'{floor - under:.2f} mm of metal under the sunk floor: at least {seats.RULES["pave_plate"]:g}. '
                         'Cut less deep, or give the field more body')
    high = (float(upper.max()) + LIP) if lip is None else float(lip)

    to_border = [a for a in arms if a[1] == 'border']
    if slope is not None and edge != 'lip':
        raise ValueError("a slope belongs to edge='lip'")
    if slope is not None:
        group = shapely.union_all([shapely.Point(s, v).buffer(d / 2, 64) for s, v, d in np.vstack([stones, beads])])
        group = group.buffer(NOTCH, 64).buffer(-NOTCH, 64)
        wedges = []
        for _, to, a, b, w in arms:
            ahead = (b - a) / max(np.linalg.norm(b - a), 1e-9)
            side = np.array([-ahead[1], ahead[0]]) * w / 2
            wide = 1 + (FAN if to == 'border' else 0)
            if to == 'border':
                b, wide = b + 0.4 * ahead, wide + 0.4 * FAN / max(np.linalg.norm(b - a), 0.1)    # on past the border: no corner in the field
            wedges.append(shapely.Polygon([a + side, a - side, b - side * wide, b + side * wide]))
        wedges = shapely.union_all(wedges)
        shapely.prepare([group, wedges])

    def one_face(p):
        at = shapely.points(p)
        crest = float(upper.min()) + rim
        collar = floor + (crest - floor) * (1 - _ease((shapely.distance(group, at) - RIM_W) / COLLAR_FALL))
        ridge = floor + (crest - arm_low - floor) * (1 - _ease(shapely.distance(wedges, at) / COLLAR_FALL))
        top = _larger(_larger(collar, ridge, SOFT), np.asarray(slope(p), float), SOFT)
        if len(stones) > 1:
            near = np.sort([np.hypot(p[:, 0] - cs, p[:, 1] - cv) - d / 2 for cs, cv, d in stones], axis=0)[:2].sum(0)
            web = float(girdle.min()) - np.clip(WEB - near, 0, WEB) / 2
            top = np.where(near < 2 * WEB, np.minimum(top, web + (high + 1 - web) * _ease(near / WEB - 1)), top)
        return top

    def face(p):
        # the rims, cut away beside every arm that runs to the border
        open_ = np.ones(len(p))
        for _, _, a, b, w in to_border:
            ahead = (b - a) / max(np.linalg.norm(b - a), 1e-9)
            beside = _ease((_off(p, a, b + ahead) - 0.42 * w) / GROOVE)
            open_ = np.minimum(open_, np.maximum(beside, _ease(1 - (p - a) @ ahead / GROOVE)))      # not behind the bead
        top = np.full(len(p), floor)
        for (cs, cv, d), h in zip(stones, upper + rim):
            t = np.hypot(p[:, 0] - cs, p[:, 1] - cv) - d / 2
            top = np.maximum(top, floor + (h - floor) * (1 - _ease((t - RIM_W) / RIM_FALL)) * open_)
        # the arms: round over, as high as the rims, and fanning out into the border
        for i, to, a, b, w in arms:
            crest = float(upper.mean()) + rim
            t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            half = w / 2 * (1 + (FAN * _ease(t) if to == 'border' else 0)) + ARM_FOOT
            ridge = floor + (crest - floor) * (1 - _ease(_off(p, a, b) / half))
            top = _larger(top, ridge, 0.08)
        # thin webs between stones
        if len(stones) > 1:
            near = np.sort([np.hypot(p[:, 0] - cs, p[:, 1] - cv) - d / 2 for cs, cv, d in stones], axis=0)[:2].sum(0)
            web = float(girdle.min()) - np.clip(WEB - near, 0, WEB) / 2
            top = np.where(near < 2 * WEB, np.minimum(top, web + (high + 1 - web) * _ease(near / WEB - 1)), top)
        # the border's roll
        q = shapely.distance(area.exterior, shapely.points(p))
        if edge == 'lip':
            top = _larger(top, floor + (high - floor) * _ease(1 - q / roll))
        else:                                   # a rim of its own: a cushion, round over to both sides; no arm bulges over it
            half = roll / 2
            outer = floor + (high - floor) * np.sqrt(np.clip(1 - np.maximum((half - q) / half, 0) ** 2, 0.04, 1))
            top = np.minimum(_larger(top, floor + (high - floor) * (1 - _ease((q - half) / half))), outer + _ease((q - half) / half))
        return top

    net = _net(area, step, roll)
    room = (np.min([np.hypot(net[0][:, 0] - cs, net[0][:, 1] - cv) - d / 2 for cs, cv, d in stones], axis=0)
            + shapely.distance(area.exterior, shapely.points(net[0])))
    top = _polished(one_face, area, step / 2)(net[0]) if slope is not None else face(net[0]) + _closed(face, area, step)(net[0]) * (1 - _ease((room - NEAR[0]) / (NEAR[1] - NEAR[0])))
    add, cut = _body(net, top, under), _body(net, top, high + clearance)
    wells = m3d.Manifold.batch_boolean([m3d.Manifold.cylinder(high + clearance - g, d / 2 + WELL, circular_segments=128)
                                        .translate((cs, cv, g)) for (cs, cv, d), g in zip(stones, girdle)], m3d.OpType.Add)
    add, cut = add - wells, cut + (wells ^ cut.hull())

    def seat(man):
        return man.warp_batch(lambda pts: np.asarray(chart.place(pts[:, 0], pts[:, 1], pts[:, 2])))
    # the seat's bur leaves a square notch under the girdle, which no printer draws: the bed fills it up to the stone
    low = -0.05
    bed = seat(add.trim_by_plane((0, 0, 1), low))
    for s, v, d in stones:
        room = seats.cq_to_manifold(seats.stone_cutter(float(d), 0.3, seats.RULES['hole_ratio'], BED_FIT))
        bed -= seats.place(room, seats.frame_at(chart.place(s, v), chart.normal(s, v)))
    return Field(seat(add), seat(cut), cores(stones, beads), bed, [(i, to, float(np.linalg.norm(b - a)), w) for i, to, a, b, w in arms], floor,
                 floor - under)
