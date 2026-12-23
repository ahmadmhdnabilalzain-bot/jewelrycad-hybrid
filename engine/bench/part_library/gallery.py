"""A looped or arcaded gallery under a head: a foot rail, a top rail, and loops or arches of wire between them.

    metal = ring((9, 7), height=3, count=10, style='arches')       # z = 0 is the foot rail's middle, z = height the top's

The head's own prongs, seat and stone are not here: union this with them. Plain and windowed galleries are
`seats.open_gallery`; scrolls are not this part.
"""
from __future__ import annotations

import numpy as np
import trimesh

from .. import rods

STYLES = ('loops', 'arches')
TOP = (3.0, 25.0)         # mm across the top rail, middle to middle
OVAL = 1.8                # the longest the plan may be of its width
WIRE = (0.6, 1.4)         # mm
RAIL = (0.7, 2.0)         # mm
FOOT = 0.8                # the foot rail against the top one
OPENING = 0.4             # mm, the least air inside a loop or arch
COUNT_FROM = 5
ALONG = 40                # points along one loop or arch
SWELL = 1.35              # a loop's sides against its wire; it tapers back to the wire at the rails


def ring(top, height: float, count: int, *, style: str = 'loops', wire: float = 0.8, rail: float = 1.0) -> trimesh.Trimesh:
    """top: (along x, along y) mm of the top rail's middle line; height: between the rails' middles; count: loops or
    arches round it; wire, rail: diameters; loops swell to SWELL times the wire at their sides."""
    w, d = (float(v) for v in top)
    if style not in STYLES:
        raise ValueError(f'style {style!r}: one of {STYLES}')
    if not all(TOP[0] <= v <= TOP[1] for v in (w, d)):
        raise ValueError(f'a top of {w:g} x {d:g} mm: {TOP[0]:g} to {TOP[1]:g} mm are built')
    if max(w, d) > OVAL * min(w, d):
        raise ValueError(f'an oval of {w:g} x {d:g} mm: at most {OVAL} times as long as wide')
    for name, value, (low, high) in (('wire', wire, WIRE), ('rail', rail, RAIL)):
        if not low <= value <= high:
            raise ValueError(f'a {name} of {value:g} mm: {low:g} to {high:g} mm are built')
    least = (wire + rail) / 2 + OPENING + wire / 2
    if not least <= height <= min(w, d):
        raise ValueError(f'a height of {height:g} mm: {least:g} to {min(w, d):g} mm on this gallery')
    bay = np.pi * min(w, d) * FOOT / count          # about the narrowest bay, at the foot
    thick = wire * (SWELL if style == 'loops' else 1.0)
    if count < COUNT_FROM or bay < thick + OPENING:
        raise ValueError(f'{count} bays round it: at least {COUNT_FROM}, and each {thick + OPENING:g} mm wide; use fewer')

    def on_wall(angle: np.ndarray, z: np.ndarray) -> np.ndarray:
        s = FOOT + (1 - FOOT) * z / height
        return np.stack([w / 2 * s * np.cos(angle), d / 2 * s * np.sin(angle), z], -1)

    step = 2 * np.pi / count
    turn = np.linspace(0, 2 * np.pi, 8 * count, endpoint=False)
    bars = [rods.Rod(f'{name} rail', on_wall(turn, np.full(len(turn), z)), rail, True)
            for name, z in (('foot', 0.0), ('top', height))]
    for k in range(count):
        if style == 'loops':        # an ellipse that fills its bay and touches both rails and both neighbours
            t = np.linspace(0, 2 * np.pi, ALONG, endpoint=False)
            line = on_wall((k + .5) * step + step / 2 * np.sin(t), height / 2 * (1 - np.cos(t)))
        else:                       # a round arch from the foot rail to just under the top one, spandrels open
            t = np.linspace(0, np.pi, ALONG)
            line = on_wall((k + .5) * step - step / 2 * np.cos(t), (height - rail / 2 - wire / 4) * np.sin(t))
        across = wire * (1 + (SWELL - 1) * np.sin(t) ** 2) if style == 'loops' else wire
        bars.append(rods.Rod(f'{style[:-1]} {k + 1}', line, across, style == 'loops'))
    return rods.solid(bars, fillet=0.3 if style == 'loops' else 0.1, step=0.05)     # loops blend into the rails
