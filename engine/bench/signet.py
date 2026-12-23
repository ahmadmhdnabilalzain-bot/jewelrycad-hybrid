"""A signet ring: a round finger hole, a flat oval or cushion table and shoulders drawn out of a plain band, one skin.

    metal, table = signet.ring(18.1, (12.0, 10.0))                        # table: round the finger (X) x along it (Y)
    metal = words.lay(metal, words.Words('AZ', 'engraved', 5.0, table))   # initials
    metal = relief.laid(metal, table, relief.Motif((field, *reading.levels(-.35))))   # or a crest that bench.detail
                                                                          # read off the photo (skills/surface.md)

Finger axis Y, the table faces +Z. The head is solid. Read the table's size, outline and height off the photo; a
photo whose shoulders are another shape needs them built by hand (skills/shanks.md).
"""
from __future__ import annotations

import numpy as np
import trimesh

import seats

from .trace import Flat

SHAPES = {'oval': 2.0, 'cushion': 4.0}      # the exponent of the table's outline, a superellipse
PLATE_MM = 1.6          # table over the finger hole: a 0.5 cut leaves over 0.9 (rg112, stark: 1.25-1.4)
ROUND = 4.0             # the exponent of the band's section: a soft rectangle
AROUND, ACROSS = 720, 192
SWELL = 2.0             # mm the shoulders swell over the band towards the head
UNDER = 0.4             # mm the shoulders stay under the table's plane
RIM = 0.8               # mm the head's side drops straight from the table


def ring(inner_d: float, table: tuple[float, float], shape: str = 'oval', band: tuple[float, float] = (3.0, 1.6),
         height: float = PLATE_MM) -> tuple[trimesh.Trimesh, Flat]:
    """band: (width along the finger, thickness) at the palm. height: metal over the finger hole under the table.
    Returns the metal and the table's face as a chart for words, relief and detail."""
    if shape not in SHAPES:
        raise ValueError(f'signet table {shape!r}: {" or ".join(SHAPES)}')
    (wide, long), (band_w, band_t), inner = table, band, inner_d / 2
    if height < PLATE_MM - 1e-9:
        raise ValueError(f'signet: {height} mm over the finger hole; an engraved table needs {PLATE_MM}')
    if wide >= 2 * (inner + height) or long < band_w:
        raise ValueError(f'signet: a table of {table} does not fit a {inner_d} mm ring with a {band_w} mm band')
    top, n = inner + height, SHAPES[shape]
    theta = np.linspace(0, 2 * np.pi, AROUND, endpoint=False)          # 0 at the table's middle
    near = 0.5 + 0.5 * np.cos(theta)                                   # 1 under the table, 0 at the palm
    # the shoulders: thick and wide towards the head, and under the table's plane so that the table's rim stays its own
    thick = np.minimum(band_t + SWELL * near ** 2, (top - UNDER) / np.maximum(np.cos(theta), 0.5) - inner)
    half = (band_w + (long * 0.6 - band_w) * near ** 3) / 2
    u = np.linspace(0, 2 * np.pi, ACROSS, endpoint=False)
    across = np.sign(np.cos(u)) * np.abs(np.cos(u)) ** (2 / ROUND)     # -1..1 along the finger
    out = np.sign(np.sin(u)) * np.abs(np.sin(u)) ** (2 / ROUND)        # -1..1 through the metal
    r = inner + thick[:, None] * (1 + out[None, :]) / 2
    V = np.stack([r * np.sin(theta)[:, None], half[:, None] * across[None, :], r * np.cos(theta)[:, None]], -1)
    i = np.arange(AROUND)[:, None] * ACROSS + np.arange(ACROSS)[None, :]
    j = np.roll(i, -1, 0)
    k, m = np.roll(j, -1, 1), np.roll(i, -1, 1)
    F = np.concatenate([np.stack([i, j, k], -1).reshape(-1, 3), np.stack([i, k, m], -1).reshape(-1, 3)])
    loft = trimesh.Trimesh(V.reshape(-1, 3), F, process=False)
    if loft.volume < 0:
        loft.invert()
    # the head: the table's outline, drawn in towards the finger
    t = np.linspace(0, 2 * np.pi, AROUND, endpoint=False)
    oval = np.c_[wide / 2 * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / n),
                 long / 2 * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / n)]
    head = trimesh.convex.convex_hull(np.vstack([np.c_[oval, np.full(AROUND, top)], np.c_[oval, np.full(AROUND, top - RIM)],
                                                 np.c_[oval * (0.6, 0.7), np.full(AROUND, inner * 0.7)]]))
    hole = trimesh.creation.cylinder(inner, 4 * long, sections=360)
    hole.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    solid = seats.trimesh_to_manifold(loft) + seats.trimesh_to_manifold(head) - seats.trimesh_to_manifold(hole)
    return seats.manifold_to_trimesh(solid), Flat(top)
