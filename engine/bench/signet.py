"""A signet ring: a round finger hole, a flat table (oval, round, cushion, hexagon) and shaped shoulders, one body.

    metal, table = signet.ring(18.1, (12.0, 10.0))                        # table: round the finger (X) x along it (Y)
    metal = words.lay(metal, words.Words('AZ', 'engraved', 5.0, table))   # initials
    metal = relief.laid(metal, table, relief.Motif((field, *reading.levels(-.35))))   # or a crest that bench.detail
                                                                          # read off the photo (skills/surface.md)

shoulder: 'soft' (rounded), 'flat' (square-edged) or 'ridge' (rising to a middle line), the band's face at the head;
shoulder_w: its width there (default 0.85 of the table along the finger; up to all of it, as rg112 and stark).
hollow=True opens the head from the finger side up to PLATE_MM under the table (the lighter version; needs height).
Proven for tables of TABLE mm a side on finger holes of BORE mm (US 5 to 13).

Finger axis Y, the table faces +Z. Read the table's size, outline and height off the photo; a
photo whose shoulders are another shape needs them built by hand (skills/shanks.md).
"""
from __future__ import annotations

import numpy as np
import trimesh

import seats

import manifold3d as m3d

from .trace import Flat

SHAPES = ('oval', 'round', 'cushion', 'hexagon')
SHOULDERS = {'soft': 4.0, 'flat': 16.0, 'ridge': 1.5}      # the exponent of the outer face's section at the head
TABLE = (8.0, 18.0)     # mm a side
BORE = (15.7, 22.2)     # mm, US 5 and US 13
WALL = 0.8              # mm of side wall left round a hollow (rg112, stark)
PLATE_MM = 1.6          # table over the finger hole: a 0.5 cut leaves over 0.9 (rg112, stark: 1.25-1.4)
ROUND = 4.0             # the exponent of the band's section: a soft rectangle
AROUND, ACROSS = 720, 192
SWELL = 2.0             # mm the shoulders swell over the band towards the head
UNDER = 0.4             # mm the shoulders stay under the table's plane
RIM = 0.8               # mm the head's side drops straight from the table
EDGE = 0.15             # mm broken off the table's edge (a polish takes 0.10-0.15)
SHOULDER_AT = np.radians(45)   # how far down each shoulder the head's skin reaches


def _outline(shape: str, wide: float, long: float) -> np.ndarray:
    if shape == 'hexagon':                 # two points round the finger, two flat sides across it
        return np.array([(1, 0), (.5, 1), (-.5, 1), (-1, 0), (-.5, -1), (.5, -1)]) * (wide / 2, long / 2)
    return seats._signet_outline('oval' if shape == 'round' else shape, wide, long).to_polygons()[0]


def ring(inner_d: float, table: tuple[float, float], shape: str = 'oval', band: tuple[float, float] = (3.0, 1.6),
         height: float = PLATE_MM, shoulder: str = 'soft', shoulder_w: float | None = None,
         hollow: bool = False) -> tuple[trimesh.Trimesh, Flat]:
    """band: (width along the finger, thickness) at the palm. height: metal over the finger hole under the table.
    Returns the metal and the table's face as a chart for words, relief and detail."""
    if shape not in SHAPES or shoulder not in SHOULDERS:
        raise ValueError(f'signet: table {shape!r} is one of {SHAPES}, shoulder {shoulder!r} one of {tuple(SHOULDERS)}')
    (wide, long), (band_w, band_t), inner = table, band, inner_d / 2
    at_head = max(0.85 * long, band[0]) if shoulder_w is None else shoulder_w
    if height < PLATE_MM - 1e-9:
        raise ValueError(f'signet: {height} mm over the finger hole; an engraved table needs {PLATE_MM}')
    if not (TABLE[0] <= min(table) and max(table) <= TABLE[1] and BORE[0] <= inner_d <= BORE[1]):
        raise ValueError(f'signet: a table of {table} on a {inner_d} mm ring; proven for {TABLE} mm on {BORE} mm')
    if shape == 'round' and wide != long:
        raise ValueError(f'signet: a round table is as wide as long, not {table}')
    if wide >= 2 * (inner + height) or long < band_w or not band_w <= at_head <= long:
        raise ValueError(f'signet: a table of {table} and shoulders {at_head} wide do not fit a {inner_d} mm ring '
                         f'with a {band_w} mm band')
    top = inner + height
    theta = np.linspace(0, 2 * np.pi, AROUND, endpoint=False)          # 0 at the table's middle
    near = 0.5 + 0.5 * np.cos(theta)                                   # 1 under the table, 0 at the palm
    # the shoulders: thick and wide towards the head, and under the table's plane so that the table's rim stays its own
    thick = np.minimum(band_t + SWELL * near ** 2, (top - UNDER) / np.maximum(np.cos(theta), 0.5) - inner)
    half = (band_w + (at_head - band_w) * near ** 2) / 2
    u = np.linspace(0, 2 * np.pi, ACROSS, endpoint=False)
    cu, su = np.cos(u)[None, :], np.sin(u)[None, :]
    # the outer face takes the shoulder's shape; the inner edge squares up under the head, so its side meets no ledge
    power = np.where(su > 0, ROUND + (SHOULDERS[shoulder] - ROUND) * near[:, None] ** 2, ROUND + 12 * near[:, None])
    across = np.sign(cu) * np.abs(cu) ** (2 / power)                   # -1..1 along the finger
    out = np.sign(su) * np.abs(su) ** (2 / power)                      # -1..1 through the metal
    r = inner + thick[:, None] * (1 + out) / 2
    V = np.stack([r * np.sin(theta)[:, None], half[:, None] * across, r * np.cos(theta)[:, None]], -1)
    i = np.arange(AROUND)[:, None] * ACROSS + np.arange(ACROSS)[None, :]
    j = np.roll(i, -1, 0)
    k, m = np.roll(j, -1, 1), np.roll(i, -1, 1)
    F = np.concatenate([np.stack([i, j, k], -1).reshape(-1, 3), np.stack([i, k, m], -1).reshape(-1, 3)])
    loft = trimesh.Trimesh(V.reshape(-1, 3), F, process=False)
    if loft.volume < 0:
        loft.invert()
    # the head: the table's outline, drawn in towards the finger
    oval = _outline(shape, wide, long)
    level = lambda xy, z: np.c_[xy, np.full(len(xy), z)]
    # one skin: the head's hull takes in the shoulders' outer face, so they run up into the rim without a step
    meet = V[np.abs(np.angle(np.exp(1j * theta))) < SHOULDER_AT][:, np.sin(u) >= 0.7].reshape(-1, 3)
    rim = np.maximum(np.abs(oval) - EDGE, 0) * np.sign(oval)          # the table's edge is broken, not sharp
    head = trimesh.convex.convex_hull(np.vstack([level(rim, top), level(oval, top - EDGE), level(oval, top - RIM),
                                                 level(oval * (0.6, 0.7), inner * 0.7), meet]))
    hole = trimesh.creation.cylinder(inner, 4 * long, sections=360)
    hole.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    solid = seats.trimesh_to_manifold(loft) + seats.trimesh_to_manifold(head) - seats.trimesh_to_manifold(hole)
    if hollow:          # as wide under the table as the head there, less the wall: rg112 and stark are opened so
        rooms = [m3d.CrossSection([oval * scale]).offset(-WALL, m3d.JoinType.Round, 2.0, 24) for scale in ((0.6, 0.7), (0.9, 0.9))]
        if height - PLATE_MM < 0.3 or min(r.area() for r in rooms) < 1.0:
            raise ValueError(f'signet: nothing to open under a {table} table {height} mm over the finger hole')
        foot, under = (np.vstack(r.to_polygons()) for r in rooms)
        cavity = trimesh.convex.convex_hull(np.vstack([level(foot, inner * 0.5), level(under, top - PLATE_MM)]))
        solid -= seats.trimesh_to_manifold(cavity)
    return seats.manifold_to_trimesh(solid), Flat(top)
