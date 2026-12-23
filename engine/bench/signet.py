"""A signet ring: a round finger hole, a flat table (oval, round, cushion, hexagon, rectangle, octagon, shield, marquise) and shaped shoulders, one body.

    metal, table = signet.ring(18.1, (12.0, 10.0))                        # table: round the finger (X) x along it (Y)
    metal = words.lay(metal, words.Words('AZ', 'engraved', 5.0, table))   # initials
    metal = relief.laid(metal, table, relief.Motif((field, *reading.levels(-.35))))   # or a crest that bench.detail
                                                                          # read off the photo (skills/surface.md)

shoulder: 'soft' (rounded), 'flat' (square-edged) or 'ridge' (rising to a middle line), the band's face at the head;
shoulder_w: its width there (default, and the most: 1.2 mm past the table along the finger).
hollow=True opens the head from the finger side up to PLATE_MM under the table (the lighter version; needs height).
Proven for tables of TABLE mm a side on finger holes of BORE mm (US 5 to 13).

Finger axis Y, the table faces +Z. Read the table's size, outline and height off the photo; a
photo whose shoulders are another shape needs them built by hand (skills/shanks.md).
"""
from __future__ import annotations

import numpy as np
import trimesh

import manifold3d as m3d
import shapely

import seats

from .trace import Flat

SHAPES = ('oval', 'round', 'cushion', 'hexagon', 'rectangle', 'octagon', 'shield', 'marquise')
CORNERED = ('rectangle', 'octagon', 'shield')     # corners out at the table's ends: the shoulders hold their width there
DRAWN = ('rectangle', 'octagon', 'shield', 'marquise')    # their table is cut on the outline itself, corners `corner`
SHARP = 0.2             # mm, their default corner: crisp, and more than a polish takes (techniques.yaml polishing_loss)
SMALL = 4.0             # mm, the least side of a marquise (the others: TABLE)
SHOULDERS = {'soft': 4.0, 'flat': 16.0, 'ridge': 1.5}      # the exponent of the outer face's section at the head
TABLE = (8.0, 18.0)     # mm a side
BORE = (15.7, 22.2)     # mm, US 5 and US 13
WALL = 0.8              # mm of side wall left round a hollow (rg112, stark)
PLATE_MM = 1.6          # table over the finger hole: a 0.5 cut leaves over 0.9 (rg112, stark: 1.25-1.4)
ROUND = 4.0             # the exponent of the band's section: a soft rectangle
AROUND, ACROSS = 720, 192
FINE = (1080, 288)      # for a DRAWN table: its sharp corners stay sharp and the facets still pass the bar
SWELL = 2.0             # mm the shoulders swell over the band towards the head
UNDER = 0.4             # mm the shoulders stay under the table's plane
EDGE = 0.15             # mm broken off the table's edge (a polish takes 0.10-0.15)
CORNER = 1.0            # mm radius on the table's corners: tighter, the side's facets turn past the gate
BLEND = 1.5             # mm of height over which the head's side fillets into the shoulder
SLOPE = 1.5             # the head's side under the table's edge: over 40 degrees all round, a designed edge to the gate
LIP = 0.3               # mm the head's side is carried above the table before the table's plane trims it


def _outline(shape: str, wide: float, long: float) -> np.ndarray:
    a, b = wide / 2, long / 2
    if shape == 'hexagon':                 # two points round the finger, two flat sides across it
        return np.array([(1, 0), (.5, 1), (-.5, 1), (-1, 0), (-.5, -1), (.5, -1)]) * (a, b)
    if shape == 'rectangle':
        return np.array([(a, -b), (a, b), (-a, b), (-a, -b)])
    if shape == 'octagon':                 # each corner cut back by 0.3 of the short side
        c = 0.3 * min(wide, long)
        return np.array([(a, c - b), (a, b - c), (a - c, b), (c - a, b), (-a, b - c), (-a, c - b), (c - a, -b), (a - c, -b)])
    if shape in ('shield', 'marquise'):    # parabolas: a shield points down (-y), a marquise along its longer axis
        t = np.linspace(-1, 1, 97)
        if shape == 'shield':
            down = np.c_[-a * (1 - t[t <= 0] ** 2), b * t[t <= 0]]             # the left side, from (-a, 0) to the point
            left = down[::-1]
            return np.vstack([[(a, b), (-a, b)], left, (left * (-1, 1))[::-1][1:]])
        u, half = (a, b) if wide >= long else (b, a)
        side = np.c_[u * t, -half * (1 - t ** 2)]
        lens = np.vstack([side, -side[1:-1]])
        return lens if wide >= long else np.c_[-lens[:, 1], lens[:, 0]]
    return seats._signet_outline('oval' if shape == 'round' else shape, wide, long).to_polygons()[0]


def _most(a, b, soft: float):
    """The larger of two, with no crease where they cross; exact where they differ by `soft` or more, or soft is 0."""
    return np.maximum(a, b) + np.maximum(soft - np.abs(a - b), 0) ** 2 / (4 * np.maximum(soft, 1e-9))


def ring(inner_d: float, table: tuple[float, float], shape: str = 'oval', band: tuple[float, float] = (3.0, 1.6),
         height: float = PLATE_MM, shoulder: str = 'soft', shoulder_w: float | None = None,
         hollow: bool = False, corner: float = SHARP) -> tuple[trimesh.Trimesh, Flat]:
    """band: (width along the finger, thickness) at the palm. height: metal over the finger hole under the table.
    corner: the outline's corner radius, mm, as the photo shows it (rectangle, octagon, shield, marquise only).
    Returns the metal and the table's face as a chart for words, relief and detail."""
    if shape not in SHAPES or shoulder not in SHOULDERS:
        raise ValueError(f'signet: table {shape!r} is one of {SHAPES}, shoulder {shoulder!r} one of {tuple(SHOULDERS)}')
    (wide, long), (band_w, band_t), inner = table, band, inner_d / 2
    at_head = max(long + 1.2, band[0]) if shoulder_w is None else shoulder_w
    if height < PLATE_MM - 1e-9:
        raise ValueError(f'signet: {height} mm over the finger hole; an engraved table needs {PLATE_MM}')
    least = SMALL if shape == 'marquise' else TABLE[0]
    if not (least <= min(table) and max(table) <= TABLE[1] and BORE[0] <= inner_d <= BORE[1]):
        raise ValueError(f'signet: a table of {table} on a {inner_d} mm ring; proven for {TABLE} mm on {BORE} mm')
    if corner != SHARP and (shape not in DRAWN or not 0.15 <= corner <= min(table) / 4):
        raise ValueError(f'signet: corner {corner} mm on a {shape} table; 0.15 to a quarter of the short side, on {DRAWN}')
    if shape == 'round' and wide != long:
        raise ValueError(f'signet: a round table is as wide as long, not {table}')
    if wide >= 2 * (inner + height) or long < band_w or not band_w <= at_head <= long + 1.2:
        raise ValueError(f'signet: a table of {table} and shoulders {at_head} wide do not fit a {inner_d} mm ring '
                         f'with a {band_w} mm band')
    top = inner + height
    around, across = FINE if shape in DRAWN else (AROUND, ACROSS)
    theta = np.linspace(0, 2 * np.pi, around, endpoint=False)          # 0 at the table's middle
    near = (0.5 + 0.5 * np.cos(theta))[:, None]                        # 1 under the table, 0 at the palm
    flat = top / np.maximum(np.cos(theta), 0.5)[:, None]               # the radius at which the table's plane is met
    # the band and its shoulders, swelling towards the head and under the table's plane
    thick = np.minimum(band_t + SWELL * near ** 2, flat - UNDER / np.maximum(near, 0.5) - inner)
    half = (band_w + (at_head - band_w) * near ** 2) / 2
    # the head's surface is measured from the table's outline
    oval = _outline(shape, wide, long)
    if shape in DRAWN:          # the plane meets the side exactly `corner` outside the core: the drawn outline
        core, out = shapely.Polygon(oval).buffer(-corner, join_style='mitre', mitre_limit=20), corner
    else:
        inset = 2 * EDGE + LIP / SLOPE + 0.05                  # 0.05: the blend carries the edge outwards
        core, out = shapely.Polygon(oval).buffer(-inset - CORNER).buffer(CORNER), LIP / SLOPE   # turns on CORNER
    along = top * np.tan(np.clip(np.angle(np.exp(1j * theta)), -1.3, 1.3))[:, None]      # where the table's plane is met
    v = np.sin(np.linspace(-np.pi / 2, np.pi / 2, across))[None, :]    # across the finger, closer at the edges
    if shape in CORNERED:       # as wide as at the middle out to the table's ends, then in by 1 mm a mm
        x = top * np.tan(np.clip(np.angle(np.exp(1j * theta)), -1.3, 1.3))[:, None]
        half = _most(half, at_head / 2 - np.maximum(np.abs(x) - wide / 2, 0), 0.6)
    y = half * v
    power = ROUND + (SHOULDERS[shoulder] - ROUND) * near ** 2
    band = inner + thick * (1 + (1 - np.abs(v) ** power) ** (1 / power)) / 2
    # the head's surface: the table's own plane over the outline, rolling off with the distance from it
    over = along * np.ones_like(y)
    at = shapely.points(over, y)
    d = np.where(shapely.contains(core, at), 0.0, shapely.distance(at, core.exterior))
    fall = SLOPE * (d - out)        # from above the table: the table's plane cuts the side in one clean edge
    soft = BLEND * np.clip(d - out, 0, 1) if shape in DRAWN else BLEND      # no blend at a drawn edge: it stays put
    outer = _most(band, flat - fall, soft)
    # the finger hole: the bore at the middle, its edges rounded (comfort fit) at the palm and square under the head
    soft = ROUND + 12 * near
    under = inner + band_t * (1 - (1 - np.abs(v[:, 1:-1]) ** soft) ** (1 / soft)) / 2 * (1 - near)
    radius = np.concatenate([outer, under[:, ::-1]], 1)
    width = np.concatenate([y, y[:, -2:0:-1]], 1)
    V = np.stack([radius * np.sin(theta)[:, None], width, radius * np.cos(theta)[:, None]], -1)
    n = V.shape[1]
    i = np.arange(around)[:, None] * n + np.arange(n)[None, :]
    j = np.roll(i, -1, 0)
    k, m = np.roll(j, -1, 1), np.roll(i, -1, 1)
    F = np.concatenate([np.stack([i, j, k], -1).reshape(-1, 3), np.stack([i, k, m], -1).reshape(-1, 3)])
    loft = trimesh.Trimesh(V.reshape(-1, 3), F, process=False)
    if loft.volume < 0:
        loft.invert()
    above = trimesh.creation.box([4 * top, 4 * long, top])
    above.apply_translation([0.0, 0.0, 1.5 * top])
    solid = seats.trimesh_to_manifold(loft) - seats.trimesh_to_manifold(above)
    if hollow:          # as wide under the table as the head there, less the wall: rg112 and stark are opened so
        rooms = [m3d.CrossSection([oval * scale]).offset(-WALL, m3d.JoinType.Round, 2.0, 24) for scale in ((0.6, 0.7), (0.9, 0.9))]
        if height - PLATE_MM < 0.3 or min(r.area() for r in rooms) < 1.0:
            raise ValueError(f'signet: nothing to open under a {table} table {height} mm over the finger hole')
        foot, ceiling = (np.vstack(r.to_polygons()) for r in rooms)
        level = lambda xy, z: np.c_[xy, np.full(len(xy), z)]
        cavity = trimesh.convex.convex_hull(np.vstack([level(foot, inner * 0.5), level(ceiling, top - PLATE_MM)]))
        solid -= seats.trimesh_to_manifold(cavity)
    return seats.manifold_to_trimesh(solid), Flat(top)
