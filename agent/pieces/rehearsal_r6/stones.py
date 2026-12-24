"""Stones of rehearsal_r6: calibrated sizes that never touch, a seat under each and beads over its girdle.

A stone sits with its girdle at the field's surface; the seat is cut through to the back (set after casting).
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
from shapely.geometry import Point, Polygon

import export
import seats

import solids

GAP_MM = 0.12                   # girdle to girdle (bench.stone_gap asks 0.05)
UNDER_MM = 0.02                 # the girdle's middle under the field
BEAD_OVER_MM = 0.3              # a bead's top over the girdle's middle
BEADS = 3
BED_MM = 0.4                    # metal round a stone, also where its plate's outline runs through it
BEAD_ROOT_MM = 1.4              # a bead reaches down into the metal even where its plate ends under it


@dataclass(frozen=True)
class Spot:
    x: float
    y: float
    seen: float                 # diameter read on the photo, mm
    top: float                  # height of the field it sits in, mm


def calibrated(spots: list[Spot], keep_out: Polygon | None = None) -> list[tuple[Spot, float]]:
    """Each spot with a trade size: as read, less where a neighbour (or `keep_out`) leaves less room. The largest
    first, so the small ones give way. Raises when a spot has no room for the smallest stone."""
    chosen: list[tuple[Spot, float]] = []
    crowded = []
    for spot in sorted(spots, key=lambda s: -s.seen):
        room = spot.seen
        for other, d in chosen:
            room = min(room, 2 * (np.hypot(spot.x - other.x, spot.y - other.y) - d / 2 - GAP_MM))
        if keep_out is not None:
            room = min(room, 2 * (keep_out.exterior.distance(Point(spot.x, spot.y)) - GAP_MM))
        fits = [d for d in seats.MELEE_MM if d <= room + 0.04]
        if not fits:
            crowded.append(f'({spot.x:.2f}, {spot.y:.2f}) room {room:.2f}')
            continue
        d = fits[-1]
        chosen.append((spot, min(d, room) if d > room else d))
    if crowded:
        raise ValueError(f'no room for {len(crowded)} stones (mm): {crowded}')
    return chosen


def grown(chosen: list[tuple[Spot, float]], grow: float) -> list[tuple[Spot, float]]:
    """Each stone, largest first, up to `grow` x what was read, as far as its neighbours leave room: a paved leaf
    is stone to stone, and a seen diameter is read inside the girdle."""
    out = list(chosen)
    for i in sorted(range(len(out)), key=lambda i: -out[i][1]):
        spot, d = out[i]
        room = min((2 * (np.hypot(spot.x - o.x, spot.y - o.y) - od / 2 - GAP_MM) for k, (o, od) in enumerate(out) if k != i),
                   default=np.inf)
        fits = [s for s in seats.MELEE_MM if d < s <= min(room, grow * spot.seen)]
        if fits:
            out[i] = (spot, fits[-1])
    return out


@dataclass(frozen=True)
class Seat:
    """One stone, what is cut for it and the bead heads that stand over it. Kept together, so that all three can be
    moved as one when the face is domed."""
    stone: export.Stone
    cuts: list
    heads: list


def _head(x: float, y: float, top: float, d: float) -> m3d.Manifold:
    """A bead's ball alone: added again after the seat is cut, so that metal stands over the girdle."""
    r = seats.bead_diameter(d) / 2
    return solids.ball((x, y, top - UNDER_MM + BEAD_OVER_MM - r), r)


def _bead(x: float, y: float, top: float, d: float) -> m3d.Manifold:
    r = seats.bead_diameter(d) / 2
    head = top - UNDER_MM + BEAD_OVER_MM - r
    stem = m3d.Manifold.cylinder(head - top + BEAD_ROOT_MM, r, r, solids.segments(r)).translate([x, y, top - BEAD_ROOT_MM])
    return stem + solids.ball((x, y, head), r)


def _bead_places(at: tuple[Spot, float], others: list[tuple[Spot, float]]) -> list[tuple[float, float]]:
    """Up to BEADS places round one stone, the freest first, a quarter turn or so apart."""
    spot, d = at
    r = seats.bead_diameter(d) / 2
    reach = d / 2 + 0.45 * r
    ranked = []
    for deg in range(45, 405, 15):
        x = spot.x + reach * np.cos(np.radians(deg))
        y = spot.y + reach * np.sin(np.radians(deg))
        free = min((np.hypot(x - o.x, y - o.y) - od / 2 - r for o, od in others if o != spot), default=9.0)
        ranked.append((min(free, 0.05), -abs((deg - 45) % 90), deg, x, y))
    taken: list = []
    for free, _, deg, x, y in sorted(ranked, reverse=True):
        if len(taken) < BEADS and free > -r and all(min((deg - a) % 360, (a - deg) % 360) >= 75 for a, _, _ in taken):
            taken.append((deg, x, y))
    return [(x, y) for _, x, y in taken]


def rounds(chosen: list[tuple[Spot, float]], back: float):
    """(bead stems and beds, seats) of the round stones."""
    beads, fitted = [], []
    for spot, d in chosen:
        girdle = spot.top - UNDER_MM
        seat = girdle - seats.girdle_level('round', d)
        frame = seats.frame_at((spot.x, spot.y, seat), (0, 0, 1))
        places = _bead_places((spot, d), chosen)
        beads += [_bead(x, y, spot.top, d) for x, y in places]
        bed = m3d.Manifold.cylinder(BEAD_ROOT_MM, d / 2 + BED_MM, d / 2 + BED_MM, solids.segments(d / 2 + BED_MM))
        beads.append(bed.translate([spot.x, spot.y, spot.top - BEAD_ROOT_MM]))
        stone = export.Stone('round', (float(d),), (spot.x, spot.y, girdle), (0, 0, 1), 'pave')
        fitted.append(Seat(stone, seats.seat_only(d, frame, depth=seat - back + 1.0).cutters,
                           [_head(x, y, spot.top, d) for x, y in places]))
    return beads, fitted


def pear(x: float, y: float, length: float, width: float, top: float, back: float, beads: int = 6):
    """(bead stems, seat) of a pear with its point up."""
    girdle = top - UNDER_MM
    seat = girdle - seats.girdle_level('pear', width)
    frame = np.eye(4)
    frame[:3, :3] = np.column_stack([(0, 1, 0), (-1, 0, 0), (0, 0, 1)])
    frame[:3, 3] = (x, y, seat)
    cut = seats.fancy_seat('pear', length, width, frame, depth=seat - back + 1.0).cutters
    outline = seats.stone_outline('pear', length, width)
    round_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(outline, axis=0, append=outline[:1]), axis=1))]
    grips, heads = [], []
    for at in (np.arange(beads) + 0.5) * round_[-1] / beads:
        u, v = outline[np.searchsorted(round_[:-1], at, side='right') - 1]
        out = np.array([u, v]) / np.hypot(u, v) * 0.1
        at_x, at_y = x - (v + out[1]), y + u + out[0]
        grips.append(_bead(at_x, at_y, top, 1.5))
        heads.append(_head(at_x, at_y, top, 1.5))
    stone = export.Stone('pear', (float(length), float(width)), (x, y, girdle), (0, 0, 1), 'prong', (0, 1, 0))
    return grips, Seat(stone, cut, heads)
