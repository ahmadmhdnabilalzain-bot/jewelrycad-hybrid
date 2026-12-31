"""What keeps a worn piece shut, and how it opens. The last mesh is measured, not the builder's word.

    model.Piece(.., closures=[model.Closure('clasp', ('tongue',), J.Motion('slide', (1, 0, 0), 0, 3.0),
                              catch=(low, high), give=(0, 0, 1), spring=(7.0, 0.4, 'hard'))])     # a snap
    model.Closure('clasp pin', ('long half',), J.Motion('rotate', ..), pin=('clasp pin', (0, 0, 1)))  # a pin drawn out

moving: the castings the wearer moves to open; motion: how (0 shut). A snap declares catch, a box (low, high) round the
springy bit of the moving metal; give, the way the spring lets it go; spring, (length, thickness mm, 'hard' | 'cast').
The bite is the least the catch must give to pass, step by step. A pin closure declares the bought pin and the way it is
drawn out; with it in, the piece must not open, without it, it must.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

from joints.catches import STRONGER, YIELD

TOUCH_MM3 = 1e-3        # overlap that is a rounding error
MIN_BITE = 0.1          # polishing takes about 0.1 mm (CD-050): less bite than that is gone
E_GOLD = 85000.0        # N/mm2, as joints/box_clasp.py has it
STEPS = 40
GIVE_STEP = 0.02
FAR_GIVE = 3.0          # how far the search goes past the spring, to say which of the two is wrong


def spring_gives(length: float, thick: float, temper: str, karat: int) -> float:
    """The most a flat spring cantilever lets its end move without taking a set, mm: 2 s L^2 / (3 E t)."""
    return 2 * YIELD[temper] * STRONGER[karat] * length ** 2 / (3 * E_GOLD * thick)


def _met(a, b) -> float:
    return (a ^ b).volume()


def _pin(closure, solids: dict, moving, fixed) -> tuple[list, list]:
    name, way = closure.pin
    if name not in solids:
        return [f"closure {closure.name}: there is no part '{name}'"], []
    pin, rest = solids[name], fixed + moving
    way = np.asarray(way, float) / np.linalg.norm(way)
    box = np.reshape(pin.bounding_box(), (2, 3))
    length = float(np.abs((box[1] - box[0]) @ np.abs(way)))
    for k in range(1, STEPS + 1):
        shift = way * (length + 0.5) * k / STEPS
        if _met(pin.translate(shift.tolist()), rest) > _met(pin, rest) + TOUCH_MM3:
            return [f'closure {closure.name}: {name} cannot be drawn out or put in: it runs into the metal '
                    f'{np.linalg.norm(shift):.1f} mm out'], []
    steps = [closure.motion.hi * k / STEPS for k in range(1, STEPS + 1)]
    turned = [moving.transform(closure.motion.matrix(s)) for s in steps]
    if not any(_met(t, pin) > TOUCH_MM3 for t in turned):
        return [f'closure {closure.name}: {name} holds nothing: the piece opens with it in'], []
    if any(_met(t, fixed) > TOUCH_MM3 for t in turned):
        return [f'closure {closure.name}: no way to open: with {name} out the halves still run into each other'], []
    return [], [f'closure {closure.name}: held by {name}, drawn out to open']


def _snap(closure, moving, fixed, karat: int) -> tuple[list, list]:
    if not (closure.catch and closure.give and closure.spring):
        return [f'closure {closure.name}: says neither what springs (catch, give, spring) nor which pin holds it'], []
    if karat >= 21:
        return [f'closure {closure.name}: no spring in {karat}k (knowledge/decisions/workshop.yaml#clasp_safety)'], []
    low, high = np.asarray(closure.catch, float)
    box = m3d.Manifold.cube((high - low).tolist()).translate(low.tolist())
    catch, rest = moving ^ box, moving - box
    if catch.volume() < TOUCH_MM3:
        return [f'closure {closure.name}: there is no metal where the catch is declared'], []
    length, thick, temper = closure.spring
    most = spring_gives(length, thick, temper, karat)
    give = np.asarray(closure.give, float) / np.linalg.norm(closure.give)
    bite = 0.0
    for k in range(1, STEPS + 1):
        m = closure.motion.matrix(closure.motion.hi * k / STEPS)
        if _met(rest.transform(m), fixed) > TOUCH_MM3:
            return [f'closure {closure.name}: no way to open: metal that does not spring runs into the rest'], []
        gone = catch.transform(m)
        need = next((s for s in np.arange(0.0, FAR_GIVE + GIVE_STEP, GIVE_STEP)
                     if _met(gone.translate((np.asarray(m)[:3, :3] @ give * s).tolist()), fixed) <= TOUCH_MM3), None)
        if need is None:
            return [f'closure {closure.name}: no way to open: the catch does not pass however far it gives'], []
        bite = max(bite, float(need))
    if bite == 0.0:
        return [f'closure {closure.name}: nothing it snaps behind: it opens without the spring giving'], []
    worn = bite - closure.filed
    if worn < MIN_BITE:
        return [f'closure {closure.name}: the catch bites {worn:.2f} mm, gone after polishing (under {MIN_BITE:g})'], []
    if worn > most:
        return [f'closure {closure.name}: the catch bites {worn:.2f} mm, the spring gives {most:.2f} before it takes a '
                f'set ({length:g} mm long, {thick:g} thick, {temper}, {karat}k)'], []
    return [], [f'closure {closure.name}: snaps behind {worn:.2f} mm of metal (the spring gives {most:.2f})'
                + (f'; file the catch by {closure.filed:g} mm' if closure.filed else '')]


def check(assembly, closure, karat: int) -> tuple[list[str], list[str]]:
    """(what refuses the piece, what the sheet says)."""
    solids = dict((*assembly.parts, *assembly.hardware))
    if missing := [n for n in closure.moving if n not in solids]:
        return [f"closure {closure.name}: there is no part '{missing[0]}' (parts: {list(solids)})"], []
    stands = [m for n, m in assembly.parts if n not in closure.moving]  # not the bought pins: a half turns on them
    if not (closure.moving and stands and closure.motion.hi > 0):
        return [f'closure {closure.name}: names nothing that opens against anything'], []
    moving = m3d.Manifold.compose([solids[n] for n in closure.moving])
    fixed = m3d.Manifold.compose(stands)
    if _met(moving, fixed) > TOUCH_MM3:
        return [f'closure {closure.name}: shut, the two sides are one solid ({_met(moving, fixed):.4f} mm3 shared)'], []
    return _pin(closure, solids, moving, fixed) if closure.pin else _snap(closure, moving, fixed, karat)
