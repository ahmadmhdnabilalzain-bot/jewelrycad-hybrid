"""A swivel ring (Order.swivel): what its two castings alone cannot show, measured with the bought pins in place.

    Order('ring', bodies=2, inner_diameter_mm=18.14, swivel=True)        # findings: the pivot pins

`final_check.check_swivel` measures band and bezel in the written STL: the size, the closure all round, thickness and
width. Here: the bezel is held at both ends, by a pin that sits in band and bezel or by the band's own end in the bezel,
and no pin stands into the finger opening. A pin may turn in a bush that is fixed in the bezel (Order.bushes): band, pin,
bush, bezel, one bush a side, each link measured as a pin's own seat is. Finger axis +Y, head +Z, so the pivot runs along X. Whether the bezel clears
the band all the way round its turn is not measured.
"""
from __future__ import annotations

from itertools import product

import final_check
import manifold3d as m3d
import numpy as np
import seats
import trimesh
import weight

from . import ring_opening
from .finish import LAID_IN

CONTACT_MM = 0.2          # a bought pin this close to a casting touches it
PUSH_MM = 0.6         # how far a part is pushed to see whether something stops it: over the largest gap that is contact
STOPPED_MM3 = 1e-3
FREE_WAYS = 2         # a part on a pin slides along the pin only; of the 13 ways tried at most two lie that close to one
WAYS = [np.array(w) / np.linalg.norm(w) for w in product((-1, 0, 1), repeat=3) if w > (0, 0, 0)]
STEP_IN_MM = 0.02      # slides_in
FIXED = ('lasered', 'soldered')      # how a bush is held in the bezel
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


def _in_its_seat(part: m3d.Manifold, holder: m3d.Manifold, name: str, seat: str) -> str | None:
    sunk = (part ^ holder).volume() / part.volume()
    if sunk > LAID_IN:
        return f'{100 * sunk:.0f} % of {name} lies in solid metal: bore its hole'
    return None if touch(part, holder) and captive(part, holder) else f'{name} does not sit in {seat}'


def _bushed(pin: tuple, band: m3d.Manifold, bezel: m3d.Manifold, parts, fixed: dict) -> str | None:
    """None when band, pin, bush and bezel hold one another; '' when the pin has no bush; else what is wrong."""
    name, body = pin
    bushes = [(n, b) for n, b in parts if n != name and touch(b, body) and touch(b, bezel)]
    if not bushes:
        return ''
    if len(bushes) > 1:
        return f'{name} runs in {len(bushes)} bushes ({", ".join(n for n, _ in bushes)}): one a side'
    bush, tube = bushes[0]
    why = (_in_its_seat(body, band, name, 'the band') or _in_its_seat(body, tube, name, f'its bush {bush}')
           or _in_its_seat(tube, bezel, bush, 'the bezel'))
    slack = tube.min_gap(bezel, 1.0) + body.min_gap(tube, 1.0)
    if why is None and slack >= CONTACT_MM:
        why = f'{bush} is loose in the bezel and on {name}, {slack:.2f} mm together: no more than one seat may be'
    if why is None and bush not in fixed:
        why = f'{bush} is not declared fixed to the bezel (Order.bushes): it slides out along the pin'
    return why


def bushes(order, findings) -> list[str]:
    """What is wrong with the declaration itself."""
    names = [name for name, _ in findings]
    return [f'swivel: Order.bushes names {name}, no bought part' for name, _ in order.bushes if name not in names] \
        + [f'swivel: {name}: fixed how? one of {FIXED}' for name, how in order.bushes if how not in FIXED]


def slides_in(pin: trimesh.Trimesh, others, far: float = 10.0) -> float:
    """mm the pin goes inward, toward the middle of the bezel, before something in `others` stops it, should its weld fail;
    `far` when nothing does."""
    body, rest = (seats.trimesh_to_manifold(m) for m in (pin, trimesh.util.concatenate(list(others))))
    way = -float(np.sign(pin.bounds[:, 0].mean()))
    at_rest = (body ^ rest).volume()                     # a pin may be modelled a hair into its seat (LAID_IN)
    for mm in np.arange(STEP_IN_MM, far, STEP_IN_MM):
        if (body.translate((way * mm, 0, 0)) ^ rest).volume() > at_rest + STOPPED_MM3:
            return float(mm - STEP_IN_MM)
    return far


def remarks(metal: trimesh.Trimesh, findings, order, far: float = 10.0) -> list[str]:
    """How far each pivot pin goes inward should its weld fail. Said, never refused: no table of stored pieces yet."""
    castings = final_check.swivel_castings(metal)
    if order.kind != 'ring' or len(castings) != 2:
        return []                                               # `problems` says it
    try:
        solids = {name: seats.trimesh_to_manifold(m) for name, m in findings}
    except ValueError:
        return []
    band, bezel = castings
    seats_in = [bezel, *(solids[name] for name, _ in order.bushes if name in solids)]
    said = []
    for name, pin in findings:
        own = solids[name]
        if not touch(own, band) or not any(touch(own, s) for s in seats_in):
            continue
        if any((own.hull() ^ m).volume() > STOPPED_MM3 for n, m in solids.items() if n != name):
            continue                                            # a washer or bush: a pin goes through it
        mm = slides_in(pin, [metal, *(m for n, m in findings if n != name)], far)
        said.append(f'swivel: should its weld fail, {name} goes {mm:.2f} mm inward and is stopped' if mm < far else
                    f'swivel: RISKY: should its weld fail, nothing stops {name} within {far:g} mm inward: it can free the bezel')
    return said


def bush_grams(order, findings) -> float:
    fixed = dict(order.bushes)
    return sum(abs(m.volume) for name, m in findings if name in fixed) * weight.density(order.karat, order.colour) / 1000


def sheet(order) -> list[str]:
    """The spec sheet's lines on the bushes: the seam, and when it is made."""
    return [f'bush: {name}: {how} to the bezel, seam all round its outer end; done and cleaned before the pin goes in, and before any '
            'stone is set that heat harms' for name, how in order.bushes]


def problems(metal: trimesh.Trimesh, findings, order) -> list[str]:
    if order.kind != 'ring':
        return [f'swivel: the order is a {order.kind}: only a ring has a finger opening']
    castings = final_check.swivel_castings(metal)
    if len(castings) != 2:
        return [f'swivel: {len(castings)} castings, not a band and a bezel: nothing to hold']
    pins, out = [], bushes(order, findings)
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
        why = _not_held(band, bezel, pins, dict(order.bushes))
        if why:
            out.append(f'swivel: nothing holds the bezel on its {side} side: {why}')
    return out


def _not_held(band: m3d.Manifold, bezel: m3d.Manifold, pins, fixed: dict) -> str | None:
    if band.is_empty() or bezel.is_empty():
        return 'band or bezel does not reach there'
    why = []
    for name, pin in pins:
        if name in fixed or not touch(pin, band):
            continue
        straight = touch(pin, bezel)            # the pin's own seat in the bezel, else its bush's
        if straight:
            sunk = max((pin ^ m).volume() / pin.volume() for m in (band, bezel))
            if sunk > LAID_IN:
                why.append(f'{100 * sunk:.0f} % of {name} lies in solid metal: bore its hole')
                continue
            if captive(pin, band) and captive(pin, bezel):
                return None
        said = _bushed((name, pin), band, bezel, pins, fixed)
        if said is None:
            return None
        if said or straight:
            why.append(said or f'{name} does not sit in both band and bezel')
    if why:
        return '; '.join(why)
    if touch(band, bezel) and overlap(band, bezel) <= LAID_IN and captive(bezel, band):
        return None
    return 'no bought pin reaches from the band into it, nor does the end of the band'
