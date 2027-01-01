"""Flat blind wells, TOLD not refused. `final_check.check_blind_wells` reads round wells up to 3.2 mm; a pocket with a
rectangle or a crescent for a section passed unseen.

A flat well is looked for from a flat face open to the sky straight above it, and read on cross-sections up from it:
 * its walls are one closed line. What stands inside it is passed over: a gap between a stud and a wide cup is no well;
 * its width is the widest circle that goes in (a rectangle's narrow side), and it may be twice that deep
   (workshop.yaml printed_pattern_minimums; no pool row speaks of area over perimeter);
 * a way out through a side wall or the floor, VENT_MM or wider, holds the core at a second end.
Round and square holes the round check reaches are left to it. Not read: a well with a curved floor, the gap round
a central post, and a floor vent that does not run straight out.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh

import final_check as F

VENT_MM = 0.4               # casting_rules.csv hole.min_stuller: a narrower gap holds no core of its own
STEP_MM = 0.2
DEEPEST_MM, REACH_MM = 12.0, 6.0
FLOOR_MM2 = 0.6             # only from this size on (0.6 x 1 mm): smaller faces by the thousand took minutes
ROUND = 1.3                 # section area over its widest circle's: a circle 1.0, a square 1.27, 1 x 1.5 1.91
SQUARE_TO = m3d.JoinType.Round


def _area(q) -> float:
    return 0.5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))


def _inside(q, p) -> bool:
    a, b = q, np.roll(q, -1, 0)
    cross = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    x = a[cross, 0] + (p[1] - a[cross, 1]) / (b[cross, 1] - a[cross, 1]) * (b[cross, 0] - a[cross, 0])
    return int((p[0] < x).sum()) % 2 == 1


def _widest(cs) -> tuple[float, np.ndarray]:
    """(radius, centre) of the widest circle inside a cross-section."""
    low, high, left = 0.0, REACH_MM, cs
    for _ in range(11):
        mid = (low + high) / 2
        inner = cs.offset(-mid, SQUARE_TO)
        if inner.is_empty():
            high = mid
        else:
            low, left = mid, inner
    q = max((np.asarray(x) for x in left.to_polygons()), key=lambda x: abs(_area(x)))
    return low, q.mean(0)


def _hole(local, h: float, at):
    """The closed wall round `at` at height h, as a cross-section, or None where nothing closes round it."""
    cs = local.slice(h).offset(VENT_MM / 2, SQUARE_TO).offset(-VENT_MM / 2, SQUARE_TO)
    loops = [np.asarray(q) for q in cs.to_polygons()]
    walls = [q for q in loops if _area(q) < 0 and _inside(q, at)]     # clockwise: a wall of air, not a post in it
    if not walls:
        return None
    wall = min(walls, key=lambda q: abs(_area(q)))
    return m3d.CrossSection([wall[::-1]])


def _well(man, p, n):
    """The flat blind well whose floor holds p (normal n), as a dict, or None."""
    u, v = F._around(n)
    turn = np.stack([u, v, n])
    half = REACH_MM + 1.0
    crop = man ^ m3d.Manifold.cube((2 * half, 2 * half, 2 * (DEEPEST_MM + 1)), True).translate(
        tuple(float(x) for x in p))
    local = crop.transform(np.hstack([turn, (-turn @ p)[:, None]]))
    first = _hole(local, 0.1, (0.0, 0.0))
    if first is None:
        return None
    radius, at = _widest(first)
    if 2 * radius < VENT_MM:
        return None
    q = np.asarray(first.to_polygons()[0])                       # only the metal round these walls from here on
    low_xy, high_xy = q.min(0) - 1.0, q.max(0) + 1.0
    local = local ^ m3d.Manifold.cube((float(high_xy[0] - low_xy[0]), float(high_xy[1] - low_xy[1]),
                                       2 * DEEPEST_MM + 2), False).translate(
        (float(low_xy[0]), float(low_xy[1]), -DEEPEST_MM - 1))
    heights = np.arange(0.1, DEEPEST_MM, STEP_MM)

    def closed(h):
        hole = _hole(local, float(h), at)
        return hole is not None and hole.area() <= 2.5 * first.area()
    limit = 4 * radius                                           # twice the width: nothing shallower is ever told
    if limit >= DEEPEST_MM or not closed(0.1) or not (closed(limit) or closed(limit - STEP_MM)):
        return None
    shut = [True]
    top = None
    for h in heights[1:]:
        shut.append(closed(h))
        if top is None and not shut[-1] and not shut[-2]:       # one level open is a joint's seam, two a way out
            top = len(shut) - 3
        if top is not None and shut[-1]:
            return None                                          # walls close again above: it was a side vent
        if top is not None and len(shut) - top > 12:
            break
    if top is None:
        return None
    low, high = float(heights[top]), float(heights[top] + STEP_MM)
    for _ in range(4):
        mid = (low + high) / 2
        low, high = (mid, high) if closed(mid) else (low, mid)
    deep = low
    under = first - local.slice(-0.15)                           # the floor: air just below it, open on downwards?
    if not under.is_empty() and not under.offset(-VENT_MM / 2, SQUARE_TO).is_empty():
        _, c = _widest(under)
        if not F._hits(man, p + c[0] * u + c[1] * v - 0.2 * n, -n):
            return None
    return {'wide': 2 * radius, 'deep': deep, 'round': first.area() <= ROUND * np.pi * radius ** 2,
            'at': p + at[0] * u + at[1] * v + deep / 2 * n}


def wells(metal: trimesh.Trimesh, stones: list | None = None) -> list[dict]:
    """The flat blind wells deeper than their width allows: {wide, deep, times, at}, worst first."""
    surface = F._surface(metal)
    if surface is None:
        return []
    man = surface[0]
    found, seen = [], []
    for faces, n, area in zip(metal.facets, metal.facets_normal, metal.facets_area):
        if area < FLOOR_MM2:
            continue
        big = faces[np.argsort(-metal.area_faces[faces])]
        for tri in big[:3]:
            p = metal.triangles[tri].mean(0)
            if any(np.dot(n, m) > 0.99 and abs(np.dot(p - q, n)) < 0.3 and np.linalg.norm(p - q) < span
                   for q, m, span in seen):
                continue
            if F._hits(man, p + 0.05 * n, n):                    # no sky straight above: the cheap way out of the loop
                continue
            u, v = F._around(n)
            if not all(F._first(man, p + h * n, p + h * n + REACH_MM * d)        # walls, as high as the least depth told
                       for h in (0.15, F.HOLE_DEEP_MM - 0.05) for d in (u, -u, v, -v)):
                continue
            well = _well(man, p, n)
            seen.append((p, n, max(0.8, well['wide'] if well else 0.8)))
            if well is None or (well['round'] and well['wide'] <= 2 * F.WELL_REACH_MM):
                continue
            most = F.WELL_SEAT_X if stones and F._under_a_seat(p[None], stones) >= 1 else F.WELL_DEPTH_X
            if well['deep'] < F.HOLE_DEEP_MM or well['deep'] <= most * well['wide'] + F.WELL_READ_MM:
                continue
            if any(np.linalg.norm(well['at'] - w['at']) < max(w['wide'], 1.0) for w in found):
                continue
            found.append({**well, 'times': well['deep'] / well['wide'], 'most': most})
    return sorted(found, key=lambda w: -w['times'] / w['most'])


def notes(metal: trimesh.Trimesh, stones: list | None = None) -> list[str]:
    found = wells(metal, stones)
    if not found:
        return []
    w = found[0]
    return [f'flat blind well: {len(found)} place{"s" if len(found) > 1 else ""}, the worst {w["wide"]:.2f} mm wide and '
            f'{w["deep"]:.2f} mm deep ({w["times"]:.1f} times its width, {w["most"]:g} allowed) at '
            f'{np.round(w["at"], 2).tolist()}: its core is held at one end; vent it or make it shallower']
