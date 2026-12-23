"""Each round gem against its own seat: a fit between two of our own parts, no photo.

    failing += [f'stones: {p}' for p in gem_fit.problems(metal, stones)]

A library seat is cut for one size of gem. At the girdle's middle a claw or bezel seat stands HEAD fit (0.03 mm) off
the gem; a pave seat bears on its cone, whose radius there says which gem it was cut for. A gem smaller than its seat
reads as a gap. Limits: round gems only, and only where a seat is seen (a wall round the girdle, a pave cone, or the
cone of a claw stone's cup as the library places it): others are NOT checked, and `unchecked` counts those. A gem too BIG is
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
CUP_MM = .012                            # most a claw stone's cup may be cut larger than the gem, across
CUP_DEPTHS = tuple(np.arange(.118, .2, .006))   # x size under the girdle's middle, where the cup's cone is read
REACH = .3                               # mm past the girdle that metal is looked for
AZIMUTHS = 36
SAME_MM = .006                           # radii within this are one wall
PUSH = .03                               # x size a gem may be drawn off the middle of its notches
SURROUND = math.radians(150)             # widest opening between claws that still hold a stone in


def _gaps(metal: m3d.Manifold, stones, below: float = 0.0) -> list[np.ndarray]:
    """Per stone, the radius of the nearest metal in each of AZIMUTHS directions (inf where none), `below` x its size
    under the girdle's middle."""
    frames, outer, discs = [], [], []
    for s in stones:
        x, y, n = export._frame(s)
        frames.append(np.column_stack([x, y, n, s.position]))
        r = s.size_mm[0] / 2
        outer.append(r + REACH)
        disc = m3d.Manifold.cylinder(.002, r + REACH, r + REACH, 128) - m3d.Manifold.cylinder(1, .3 * r, .3 * r, 128, True)
        discs.append(disc.translate((0, 0, -.001 - below * s.size_mm[0])).transform(frames[-1]))
    groups: list[list[int]] = []                  # discs that do not meet are cut from the metal together
    for i, s in enumerate(stones):
        for group in groups:
            if all(np.linalg.norm(np.subtract(s.position, stones[j].position)) > outer[i] + outer[j] for j in group):
                group.append(i)
                break
        else:
            groups.append([i])
    out = [np.full(AZIMUTHS, np.inf)] * len(stones)
    for group in groups:
        cut = m3d.Manifold.compose([discs[i] for i in group]) ^ metal
        v = np.asarray(cut.to_mesh().vert_properties).reshape(-1, max(3, cut.num_prop()))[:, :3]
        for i in group:
            local = (v - frames[i][:, 3]) @ frames[i][:, :3]
            rad = np.linalg.norm(local[:, :2], axis=1)
            mine = (rad < outer[i] - .002) & (rad > .3 * stones[i].size_mm[0] / 2 + .002) & (np.abs(local[:, 2] + below * stones[i].size_mm[0]) < .0015)
            k = ((np.arctan2(local[mine, 1], local[mine, 0]) / (2 * np.pi) % 1) * AZIMUTHS).astype(int) % AZIMUTHS
            near = np.full(AZIMUTHS, np.inf)
            np.minimum.at(near, k, rad[mine])
            out[i] = near
    return out


def _cups(metal, stones) -> list[float | None]:
    """The size of gem each claw stone's cup was cut for, off the library's seat cone under it: the girdle's middle
    stands RISE x size over the seat plane, the cone leaves that plane at cone_rim_ratio x size. None: no whole cone."""
    found: list[float | None] = [None] * len(stones)
    claws = [i for i, s in enumerate(stones) if s.setting in ('prong', 'seat')]
    if not claws:
        return found
    rise = seats.girdle_height(1.0, 'seat') + seats.GEM['girdle'] / 2
    rim = seats.RULES['cone_rim_ratio'] / 2
    above, was = None, 0.0
    for depth in CUP_DEPTHS:
        here = [r[np.isfinite(r)] for r in _gaps(metal, [stones[i] for i in claws], below=depth)]
        whole = [float(np.median(r)) if len(r) and (np.abs(r - np.median(r)) < SAME_MM).sum() >= .9 * AZIMUTHS else None
                 for r in here]
        for i, a, b in zip(claws, above or whole, whole):
            d = stones[i].size_mm[0]
            if found[i] is None and above and a is not None and b is not None:
                slope = (a - b) / ((depth - was) * d)
                if math.tan(math.radians(44)) < slope < math.tan(math.radians(52)):
                    found[i] = (b + depth * d * slope) / (rim + rise * slope)
        above, was = whole, depth
    return found


def _notch(near: np.ndarray, d: float) -> float:
    """Radius of the widest circle the claws leave free at the girdle, its centre within PUSH x d of the stone's: what
    the notches were cut for, wherever in them the gem is drawn."""
    seen = np.isfinite(near)
    turn = (np.flatnonzero(seen) + .5) * 2 * np.pi / AZIMUTHS
    if len(turn) < 3 or np.diff(turn, append=turn[0] + 2 * np.pi).max() > SURROUND:   # nothing on one side: no circle
        return 0.0
    points = near[seen, None] * np.column_stack([np.cos(turn), np.sin(turn)])
    shift = np.linspace(-PUSH * d, PUSH * d, 41)
    centres = np.array([(x, y) for x in shift for y in shift if math.hypot(x, y) <= PUSH * d + 1e-9])
    return float(np.linalg.norm(points[None] - centres[:, None], axis=2).min(1).max())


def _read(metal, stones) -> list[tuple[int, object, float | None, float]]:
    """(index, stone, how far its seat stands off it in mm or None when no seat is seen, how far it may) per round gem.
    A seat is seen as a wall round the girdle: a third of the circle or more at one radius, at or past the gem's edge
    (claw tips bite inside it and say nothing). Claws over a cup are read on the cup's cone instead. A pave stone, sunk under its seat's mouth, is read on the
    bearing cone under it instead, which must go all the way round."""
    from .pave import SEAT_UNDER_MM  # pave signs off through this module

    if not isinstance(metal, m3d.Manifold):
        metal = seats.trimesh_to_manifold(metal)
    stones = [quality._export_stone(s) for s in stones]
    rounds = [(k, s) for k, s in enumerate(stones) if s.shape == 'round']
    drop = SEAT_UNDER_MM * math.tan(math.radians(seats.RULES['cone_half_angle_deg']))
    cones = _cups(metal, [s for _, s in rounds])
    out = []
    for (k, s), near, cup in zip(rounds, _gaps(metal, [s for _, s in rounds]), cones):
        d, gap, most, rad = s.size_mm[0], None, WALL_MM, near[np.isfinite(near)]
        notch = _notch(near, d) - d / 2 if s.setting in ('prong', 'seat') else 0.0
        wall = rad[rad >= d / 2 - SAME_MM]              # a seat wall cannot stand inside the gem it was cut for
        if len(wall) and (np.abs(wall - np.median(wall)) < SAME_MM).sum() >= AZIMUTHS // 3:
            gap = float(np.median(wall)) - d / 2
        elif notch > WALL_MM:                            # claws too thin to make a wall, or a gem pushed into one
            gap = notch
        elif cup is not None:                            # no wall: claws over a cup, read on its cone
            gap, most = (cup - d) / 2, CUP_MM / 2
        elif s.setting == 'pave' and len(rad) and (np.abs(rad - np.median(rad)) < SAME_MM).sum() >= .9 * AZIMUTHS:
            gap, most = float(np.median(rad)) - (seats.RULES['cone_rim_ratio'] * d / 2 - drop), CONE_MM
        if notch > WALL_MM and notch > (gap or 0):
            gap, most = notch, WALL_MM
        out.append((k, s, gap, most))
    return out


def problems(metal, stones) -> list[str]:
    """One line for each round gem smaller than the seat cut for it. metal: a Manifold or a closed trimesh."""
    return [f'stone {k} (round {s.size_mm[0]:g} mm) is too small for its seat: the seat stands {gap:.3f} mm off it, '
            f'{most:.3f} is allowed' for k, s, gap, most in _read(metal, stones) if gap is not None and gap > most]


def unchecked(metal, stones) -> int:
    """How many gems no seat was seen round: not round, or nothing of the seat reaches the girdle."""
    return len(list(stones)) - sum(gap is not None for _, _, gap, _ in _read(metal, stones))
