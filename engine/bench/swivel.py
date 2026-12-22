"""A swivel ring (Order.swivel): what its two castings alone cannot show, measured with the bought pins in place.

    Order('ring', bodies=2, inner_diameter_mm=18.14, swivel=True)        # findings: the pivot pins

`final_check.check_swivel` measures band and bezel in the written STL: the size, the closure all round, thickness and
width. Here: the bezel is held at both ends, by a pin that sits in band and bezel or by the band's own end in the bezel,
and no pin stands into the finger opening. Finger axis +Y, head +Z, so the pivot runs along X. Whether the bezel clears
the band all the way round its turn is not measured.
"""
from __future__ import annotations

from itertools import product

import final_check
import manifold3d as m3d
import numpy as np
import seats
import trimesh

from . import ring_opening
from .finish import LAID_IN

CONTACT_MM = 0.2          # a bought pin this close to a casting touches it
PUSH_MM = 0.6         # how far a part is pushed to see whether something stops it: over the largest gap that is contact
STOPPED_MM3 = 1e-3
FREE_WAYS = 2         # a part on a pin slides along the pin only; of the 13 ways tried at most two lie that close to one
WAYS = [np.array(w) / np.linalg.norm(w) for w in product((-1, 0, 1), repeat=3) if w > (0, 0, 0)]
MOVED_MM = 0.01           # the pins make the opening this much smaller: they are in it


def _box(m: m3d.Manifold) -> np.ndarray:
    return np.reshape(m.bounding_box(), (2, 3))


def overlap(a: m3d.Manifold, b: m3d.Manifold) -> float:
    """The shared volume, as a share of the smaller one."""
    return (a ^ b).volume() / max(min(a.volume(), b.volume()), 1e-9)


def touch(a: m3d.Manifold, b: m3d.Manifold) -> bool:
    (a0, a1), (b0, b1) = _box(a), _box(b)
    return bool((np.maximum(a0 - b1, b0 - a1) < CONTACT_MM).all()) and a.min_gap(b, CONTACT_MM) < CONTACT_MM


def captive(part: m3d.Manifold, holder: m3d.Manifold) -> bool:
    """True when `part` cannot move across `holder`, whichever way it is pushed: only along one line may it still slide."""
    lo, hi = _box(part)
    room = m3d.Manifold.cube((hi - lo + 4 * PUSH_MM).tolist()).translate((lo - 2 * PUSH_MM).tolist())
    near = holder ^ room
    if near.is_empty():
        return False
    before = (part ^ near).volume()

    def stopped(way) -> bool:
        return (part.translate((way * PUSH_MM).tolist()) ^ near).volume() - before > STOPPED_MM3
    return sum(not (stopped(w) and stopped(-w)) for w in WAYS) <= FREE_WAYS


def problems(metal: trimesh.Trimesh, findings, order) -> list[str]:
    if order.kind != 'ring':
        return [f'swivel: the order is a {order.kind}: only a ring has a finger opening']
    castings = final_check.swivel_castings(metal)
    if len(castings) != 2:
        return [f'swivel: {len(castings)} castings, not a band and a bezel: nothing to hold']
    pins, out = [], []
    for name, mesh in findings:
        try:
            pins.append((name, seats.trimesh_to_manifold(mesh)))
        except ValueError:
            out.append(f'swivel: the bought part {name} is no closed solid')
    try:
        bare = ring_opening.measure(castings)
        worn = ring_opening.measure([*castings, *(p for _, p in pins)])
    except ValueError as e:
        return [*out, f'swivel: not measured: {e}']
    if bare.diameter_mm - worn.diameter_mm > MOVED_MM:
        out.append(f'swivel: bought parts stand into the finger opening: {worn.diameter_mm:.2f} mm passes, '
                   f'{bare.diameter_mm:.2f} without them')
    for side, sign in (('-X', -1.0), ('+X', 1.0)):
        band, bezel = (m.trim_by_plane((sign, 0.0, 0.0), sign * bare.centre[0]) for m in castings)
        why = _not_held(band, bezel, pins)
        if why:
            out.append(f'swivel: nothing holds the bezel on its {side} side: {why}')
    return out


def _not_held(band: m3d.Manifold, bezel: m3d.Manifold, pins) -> str | None:
    if band.is_empty() or bezel.is_empty():
        return 'band or bezel does not reach there'
    why = []
    for name, pin in pins:
        if not (touch(pin, band) and touch(pin, bezel)):
            continue
        sunk = max((pin ^ m).volume() / pin.volume() for m in (band, bezel))
        if sunk > LAID_IN:
            why.append(f'{100 * sunk:.0f} % of {name} lies in solid metal: bore its hole')
        elif captive(pin, band) and captive(pin, bezel):
            return None
        else:
            why.append(f'{name} does not sit in both band and bezel')
    if why:
        return '; '.join(why)
    if touch(band, bezel) and overlap(band, bezel) <= LAID_IN and captive(bezel, band):
        return None
    return 'no bought pin reaches from the band into it, nor does the end of the band'
