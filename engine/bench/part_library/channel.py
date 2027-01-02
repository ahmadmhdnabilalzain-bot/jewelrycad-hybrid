"""Channel walls along a curved line, for a row of round stones: two walls, the groove for the girdles, a floor with a
hole under every stone.

    metal, stones = channel.along(line, 2.0)          # line: (x, y) mm down the middle of the row; walls stand on z = 0

Union the metal with the piece (the walls reach `EMBED` below z = 0 for that) and pass `stones` to the sign-off. Culets
stay above z = 0, so none is buried; over solid metal the holes are blind until they are cut on through it. A
straight row or one round a band is `seats.channel_head`; this one is for any line on a flat face.

Numbers: knowledge/expert/bench_setting: opening 0.93 x stone (BZ-025), stones 0.15 apart (BZ-037), table flush with
the walls (BZ-038), wall 0.55 up to 1.5 mm stones (designer Five-Stone) and 0.8 from 2.5 (BZ-029, BZ-036).
"""
from __future__ import annotations

import export
import manifold3d as m3d
import numpy as np
import seats
import trimesh
from shapely.geometry import LineString

from .. import wires

STONE = (1.2, 3.5)        # mm, round
GAP = seats.ROW['channel_gap']
OPENING = seats.ROW['channel_open_ratio']
WALL_MAX = 1.2            # mm
BEND = 3.0                # x stone: the smallest radius the line may turn on, or the stones crowd inside the bend
EMBED = seats.ROW['rail_embed']
SEAT = 0.3                # mm: the lowest the seat plane stands above z = 0 ...
CLEAR = 0.05              # mm ... raised until every culet is this far above the face the channel stands on
APART = 0.4               # mm of air at least between two stretches of wall


def table_above_girdle_middle(d: float) -> float:
    return seats.GEM['girdle'] * d / 2 + seats.crown_height(d)


def _smallest_radius(line: LineString, d: float) -> float:
    """The tightest turn of the line, mm: the circle through three points half a stone apart."""
    p = np.array([line.interpolate(s).coords[0] for s in np.arange(0, line.length, d / 8)])
    a, b, c = p[:-8], p[4:-4], p[8:]
    sides = np.linalg.norm(b - a, axis=1) * np.linalg.norm(c - b, axis=1) * np.linalg.norm(c - a, axis=1)
    area = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    bent = area > 1e-9
    return float((sides[bent] / (4 * area[bent])).min()) if bent.any() else np.inf


def _runs_into_itself(line: LineString, width: float) -> bool:
    """Two stretches of the line, far apart along it, so near that their walls meet."""
    at = np.arange(0, line.length, 0.25)
    p = np.array([line.interpolate(s).coords[0] for s in at])
    near = np.linalg.norm(p[:, None] - p[None], axis=2) < width + APART
    return bool((near & (np.abs(at[:, None] - at[None]) > 2 * (width + APART))).any())


def _places(line: LineString, d: float) -> list[float]:
    """Arc lengths of the stones: each d + GAP in a straight line from the last, the row centred on the line."""
    step, at = d + GAP, [d / 2]
    while True:
        s, here = at[-1] + step, np.array(line.interpolate(at[-1]).coords[0])
        while s <= line.length and np.linalg.norm(np.array(line.interpolate(s).coords[0]) - here) < step:
            s += .005
        if s > line.length - d / 2:
            return list(np.array(at) + (line.length - d / 2 - at[-1]) / 2)
        at.append(s)


def _band(line: LineString, half: float, low: float, high: float) -> m3d.Manifold:
    """The strip `half` either side of the line, with square ends, from `low` to `high`."""
    shape = line.buffer(half, cap_style='flat')
    rings = [np.asarray(r.coords)[:-1] for r in (shape.exterior, *shape.interiors)]
    return m3d.CrossSection(rings, m3d.FillRule.EvenOdd).extrude(high - low).translate((0, 0, low))


def _longer(points: np.ndarray, by: float) -> LineString:
    """The line run on straight by `by` mm at both ends: where the channel's end walls stand."""
    first, last = points[0] - points[1], points[-1] - points[-2]
    return LineString([points[0] + by * first / np.linalg.norm(first), *points,
                       points[-1] + by * last / np.linalg.norm(last)])


def along(line, stone: float, *, wall: float | None = None) -> tuple[trimesh.Trimesh, list]:
    """line: (n, 2) down the middle of the row, mm; wall: each wall's thickness (0.55 to 0.8 by stone size if not said).
    Returns the metal and its stones (export.Stone, girdle centre)."""
    d = float(stone)
    if not STONE[0] <= d <= STONE[1]:
        raise ValueError(f'a stone of {d:g} mm: {STONE[0]:g} to {STONE[1]:g} mm are set in this channel')
    wall = seats._rail_width(d, wall) if wall is None else float(wall)
    if not seats.ROW['rail_min'] <= wall <= WALL_MAX:
        raise ValueError(f'a wall of {wall:g} mm: {seats.ROW["rail_min"]:g} to {WALL_MAX:g} mm')
    points = np.asarray(line, float)
    path = LineString(points)
    if path.length < 2 * d + GAP:
        raise ValueError(f'a line of {path.length:.1f} mm is shorter than two stones')
    half = OPENING * d / 2
    if path.is_closed or not path.is_simple or _runs_into_itself(path, 2 * (half + wall)):
        raise ValueError('the line comes back to itself: two stretches of wall would run into each other')
    if (radius := _smallest_radius(path, d)) < BEND * d - .05:
        raise ValueError(f'the line bends on a radius of {radius:.1f} mm: {BEND * d:.1f} mm or more for {d:g} mm stones')
    culet = d / 2 * np.tan(np.radians(seats.GEM['pavilion_deg'])) - seats.girdle_height(d)      # under the seat plane
    seat = max(SEAT, float(culet) + CLEAR)
    table = seat + seats.girdle_top(d) + seats.crown_height(d)
    metal = _band(_longer(points, wall), half + wall, -EMBED, table)
    # the slot is cut down to the seat plane: higher, it left between neighbouring seats a web as thin as the gap
    # (0.16 mm) up to the girdle's top. The stones bear on the ledges along the walls, their girdles run in them
    metal -= _band(path, half, seat, table + 1)
    cutter = seats._cached('seat_cutter', d, seat + EMBED + 1.0, seats.RULES['hole_ratio'],      # for setting after
                           table - seat + 1.0, 90.0 - seats.GEM['pavilion_deg'], tess=seats.MELEE_TESS)   # casting
    cutters, stones = [], []
    for s in _places(path, d):
        p = np.array(path.interpolate(s).coords[0])
        x = np.array(path.interpolate(s + .05).coords[0]) - np.array(path.interpolate(s - .05).coords[0])
        x /= np.linalg.norm(x)
        cutters.append(cutter.transform(np.array([[x[0], -x[1], 0, p[0]], [x[1], x[0], 0, p[1]], [0, 0, 1, seat]])))
        stones.append(export.Stone('round', (d,), (float(p[0]), float(p[1]),
                                                   float(table - table_above_girdle_middle(d))), setting='channel'))
    metal -= m3d.Manifold.batch_boolean(cutters, m3d.OpType.Add)
    return wires.one_body(seats.manifold_to_trimesh(metal)), stones
