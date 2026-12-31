"""A run laid straight along X whose bodies hang on one another by bought pins, chain links or rings, pulled straight:
what a jeweller measures with the clasp shut, read off the solids themselves.

Every pair on the way from one end to the other is drawn apart along X until it touches. With end rings and a bought
clasp the length is the span of the bodies, plus every pair's play, plus the clasp. With a cast box clasp the two end
links are brought together until the clasp holds, the tongue is drawn out to its stop, and the play of every pair
between them is added. A pair that never touches (a pin or a chain link missing) has no length."""
from functools import lru_cache

import manifold3d as m3d
import numpy as np

from . import check, ends
from .model import BraceletError, Piece

BITE_MM3 = 1e-4      # more shared volume than this and two bodies overlap as built
TOUCH_MM3 = 1e-6     # two solids that share this much have touched
REACH_MM = 2.5       # no pair of a jewellery run draws apart further
STEP_MM = 0.02
SETTLED_MM = 0.05    # the ordered length is met this closely
NEAR_MM = 0.3        # and never further off than this


def ordered(build_at, target: float) -> Piece:
    """The bracelet that is `target` mm PULLED STRAIGHT with its clasp shut. build_at(closed) builds it `closed` mm long
    as it lies; pulling adds every pair's play, so it is built that much shorter. size_mm is the pulled length;
    piece.closed_mm (for the builder's own checks, not a field) the length it closes at."""
    more, best = 0.0, None
    for turn in range(5):
        piece = build_at(target - more)
        if (got := measure(piece)) is None:
            raise BraceletError(f"{piece.kind}: the run cannot be pulled straight: a pair does not hold, or the clasp does not")
        added = got[0] - piece.size_mm
        off = abs(added - more)
        if best is None or off < best[0]:
            best = (off, piece, more, got[1])
        if off <= SETTLED_MM:
            break
        more = added if turn < 2 else (more + added) / 2
    # a chain of whole links can flip by one between two builds and never settle: between the two, the nearest stands
    off, piece, more, play = best
    if off > NEAR_MM:
        raise BraceletError(f"{piece.kind}: the pulled length stays {off:.2f} mm off the {target:g} mm ordered")
    piece.closed_mm = piece.size_mm
    piece.size_mm, piece.target_mm = piece.size_mm + more, target
    piece.notes = [*piece.notes, f"{target:g} mm pulled straight with the clasp shut; built {piece.closed_mm:.1f} mm "
                                 f"long as it lies, {play:.1f} mm play"]
    return piece


def _pull(holder: m3d.Manifold, b: m3d.Manifold, way: float) -> float | None:
    """How far b can be drawn from holder along way * X before they touch, to 0.002 mm. None: they overlap as built,
    or never touch (nothing holds b)."""
    def shared(d: float) -> float:
        return (holder ^ b.translate([way * d, 0, 0])).volume()

    if shared(0.0) > BITE_MM3:
        return None
    hit = next((d for d in np.arange(STEP_MM, REACH_MM, STEP_MM) if shared(d) > BITE_MM3), None)
    if hit is None:
        return None
    low, high = max(hit - 2 * STEP_MM, 0.0), hit
    while high - low > 0.002:
        half = (low + high) / 2
        low, high = (low, half) if shared(half) > TOUCH_MM3 else (half, high)
    return float((low + high) / 2)


def _way(links: list, names: set, start: str, goal: str) -> list | None:
    """The declared pairs from start to goal through `names`, shortest first; each as declared (a holds b)."""
    came, frontier = {start: None}, [start]
    while frontier and goal not in came:
        n = frontier.pop(0)
        for a, b in links:
            other = b if a == n else a if b == n else None
            if other in names and other not in came:
                came[other] = (n, (a, b))
                frontier.append(other)
    if goal not in came:
        return None
    way, n = [], goal
    while came[n] is not None:
        n, pair = came[n]
        way.append(pair)
    return way[::-1]


def measure(piece: Piece) -> tuple[float, float] | None:
    """(length, play), mm, of a run held by pins, chain or rings. None: it cannot be read."""
    solids = dict((*piece.parts, *piece.hardware))
    if not piece.parts or any(a not in solids or b not in solids for a, b in piece.links):
        return None
    hardware = {n for n, _ in piece.hardware}
    box = {n: m.bounding_box() for n, m in solids.items()}
    at = {n: (b[0] + b[3]) / 2 for n, b in box.items()}
    lobster = any('clasp' in b['item'] for b in piece.bought)
    names = set(solids) if lobster else {n for n, _ in piece.parts}
    first, last = min(names, key=at.get), max(names, key=at.get)
    if (way := _way(piece.links, names, first, last)) is None:
        return None
    seen: dict = {}
    play = 0.0
    for a, b in way:
        holder = m3d.Manifold.compose([solids[n] for n in check._holder(piece, a, b, hardware)])
        sign = 1.0 if at[b] >= at[a] else -1.0
        key = (sign, *check.shape_key(holder, solids[b]))
        if key not in seen:
            seen[key] = _pull(holder, solids[b], sign)
        if seen[key] is None:
            return None
        play += seen[key]
    if lobster:
        span = max(b[3] for b in box.values()) - min(b[0] for b in box.values())
        return span + play + ends.LOBSTER_MM, play
    if (shut := _latched(piece, solids, box, first, last)) is None:
        return None
    return shut[0] + play, play + shut[1]


def _latched(piece: Piece, solids: dict, box: dict, first: str, last: str) -> tuple[float, float] | None:
    """(closed length, its slack) of a cast box clasp: the first link's tongue brought to the last link's box until it
    is held both ways, then drawn out to its stop. None: no place where it holds."""
    levers = [solids[b] for a, b in piece.links if a == last and b != first and b not in dict(piece.parts)]
    mouth = m3d.Manifold.compose([solids[last], *levers])
    apart = box[last][3] - box[first][0]                       # end to end, nothing engaged
    for gone in np.arange(0.0, apart - (box[last][0] - box[first][0]), 0.2):
        tongue = solids[first].translate([float(apart - gone), 0, 0])
        if (mouth ^ tongue).volume() > BITE_MM3:
            continue
        out, back = _pull(mouth, tongue, 1.0), _pull(mouth, tongue, -1.0)
        if out is not None and back is not None and out + back < 1.0:
            return float(apart - gone) + out, out
    return None
