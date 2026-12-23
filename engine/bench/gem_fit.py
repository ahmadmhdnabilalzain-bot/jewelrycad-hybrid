"""Each round gem against its own seat: a fit between two of our own parts, no photo.

    failing += [f'stones: {p}' for p in gem_fit.problems(metal, stones)]

A library seat is cut for one size of gem. At the girdle's middle a claw or bezel seat stands HEAD fit (0.03 mm) off
the gem; a pave seat bears on its cone, whose radius there says which gem it was cut for. A gem smaller than its seat
reads as a gap. Limits: round gems only, and only where a seat is seen (a wall round the girdle, or a pave cone): a
gem in open claws whose cup stays under the girdle is NOT checked, and `unchecked` counts those. A gem too BIG is
cad.quality's clash and sinking.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import export
import seats
from cad import quality
from cad.heads import HEAD_RULES

WALL_MM = HEAD_RULES['fit'] + .005       # most a seat wall may stand off the girdle: the library's cut and its facets
CONE_MM = .008                           # most a bearing cone may stand outside the one cut for this gem
BEARING = .9                             # of the gem's radius: a seat inside it is a cone under the girdle, else a wall
REACH = .3                               # mm past the girdle that metal is looked for
AZIMUTHS = 36
SAME_MM = .006                           # radii within this are one wall


def _gaps(metal: m3d.Manifold, stones) -> list[np.ndarray]:
    """Per stone, the radius of the nearest metal in each direction it has any, in the plane of the girdle's middle."""
    frames, outer, discs = [], [], []
    for s in stones:
        x, y, n = export._frame(s)
        frames.append(np.column_stack([x, y, n, s.position]))
        r = s.size_mm[0] / 2
        outer.append(r + REACH)
        disc = m3d.Manifold.cylinder(.002, r + REACH, r + REACH, 128) - m3d.Manifold.cylinder(1, .3 * r, .3 * r, 128, True)
        discs.append(disc.translate((0, 0, -.001)).transform(frames[-1]))
    groups: list[list[int]] = []                  # discs that do not meet are cut from the metal together
    for i, s in enumerate(stones):
        for group in groups:
            if all(np.linalg.norm(np.subtract(s.position, stones[j].position)) > outer[i] + outer[j] for j in group):
                group.append(i)
                break
        else:
            groups.append([i])
    out = [np.empty(0)] * len(stones)
    for group in groups:
        cut = m3d.Manifold.compose([discs[i] for i in group]) ^ metal
        v = np.asarray(cut.to_mesh().vert_properties).reshape(-1, max(3, cut.num_prop()))[:, :3]
        for i in group:
            local = (v - frames[i][:, 3]) @ frames[i][:, :3]
            rad = np.linalg.norm(local[:, :2], axis=1)
            mine = (rad < outer[i] - .002) & (rad > .3 * stones[i].size_mm[0] / 2 + .002) & (np.abs(local[:, 2]) < .01)
            k = ((np.arctan2(local[mine, 1], local[mine, 0]) / (2 * np.pi) % 1) * AZIMUTHS).astype(int) % AZIMUTHS
            near = np.full(AZIMUTHS, np.inf)
            np.minimum.at(near, k, rad[mine])
            out[i] = near[np.isfinite(near)]
    return out


def _read(metal, stones) -> list[tuple[int, object, float | None, float]]:
    """(index, stone, how far its seat stands off it in mm or None when no seat is seen, how far it may) per round gem.
    A seat is seen as a wall round the girdle: a third of the circle or more at one radius, at or past the gem's edge
    (claw tips bite inside it and say nothing of the size). A pave stone, sunk under its seat's mouth, is read on the
    bearing cone under it instead, which must go all the way round."""
    from .pave import SEAT_UNDER_MM  # pave signs off through this module

    if not isinstance(metal, m3d.Manifold):
        metal = seats.trimesh_to_manifold(metal)
    stones = [quality._export_stone(s) for s in stones]
    rounds = [(k, s) for k, s in enumerate(stones) if s.shape == 'round']
    drop = SEAT_UNDER_MM * math.tan(math.radians(seats.RULES['cone_half_angle_deg']))
    out = []
    for (k, s), rad in zip(rounds, _gaps(metal, [s for _, s in rounds])):
        d, gap, most = s.size_mm[0], None, WALL_MM
        wall = rad[rad >= BEARING * d / 2]
        if len(wall) and (np.abs(wall - np.median(wall)) < SAME_MM).sum() >= AZIMUTHS // 3:
            gap = float(np.median(wall)) - d / 2
        elif s.setting == 'pave' and len(rad) and (np.abs(rad - np.median(rad)) < SAME_MM).sum() >= .9 * AZIMUTHS:
            gap, most = float(np.median(rad)) - (seats.RULES['cone_rim_ratio'] * d / 2 - drop), CONE_MM
        out.append((k, s, gap, most))
    return out


def problems(metal, stones) -> list[str]:
    """One line for each round gem smaller than the seat cut for it. metal: a Manifold or a closed trimesh."""
    return [f'stone {k} (round {s.size_mm[0]:g} mm) is too small for its seat: the seat stands {gap:.3f} mm off it, '
            f'{most:.3f} is allowed' for k, s, gap, most in _read(metal, stones) if gap is not None and gap > most]


def unchecked(metal, stones) -> int:
    """How many gems no seat was seen round: not round, or nothing of the seat reaches the girdle."""
    return len(list(stones)) - sum(gap is not None for _, _, gap, _ in _read(metal, stones))
