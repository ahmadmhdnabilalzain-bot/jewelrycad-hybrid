"""A gallery of wire under a head: a foot rail, a top rail, and loops, arches, a trellis or scrolls between them.

    metal = ring((9, 7), height=3, count=10, style='arches')       # z = 0 is the foot rail's middle, z = height the top's

The head's own prongs, seat and stone are not here: union this with them. Plain and windowed galleries are
`seats.open_gallery`.
"""
from __future__ import annotations

import numpy as np
import trimesh

from .. import rods

STYLES = ('loops', 'arches', 'trellis', 'scroll', 's_scroll')
TOP = (3.0, 25.0)         # mm across the top rail, middle to middle
OVAL = 1.8                # the longest the plan may be of its width
WIRE = (0.6, 1.4)         # mm
RAIL = (0.7, 2.0)         # mm
FOOT = 0.8                # the foot rail against the top one
OPENING = 0.4             # mm, the least air inside a loop or arch
COUNT_FROM = 5
SCROLL_BAY = 6           # wires across a bay, at least, for a pair of curls to stay curls
# one curl of a pair: (across the half bay, 0 at its middle; up the wall, 0 to 1); the other is its mirror image
CURL = ((.15, 0), (.6, .12), (.8, .5), (.7, .8), (.48, .95), (.34, .82), (.36, .66), (.5, .6))
CURL_OUT = .4            # bays from a bay's middle to the curl's outer side
ALONG = 40                # points along one loop, arch or S curl
SWELL = 1.35              # a loop's sides against its wire; it tapers back to the wire at the rails
CURL_END = 0.6            # an s_scroll's radius at its end, of the radius it starts with


def ring(top, height: float, count: int, *, style: str = 'loops', wire: float = 0.8, rail: float = 1.0) -> trimesh.Trimesh:
    """top: (along x, along y) mm of the top rail's middle line; height: between the rails' middles;  count: bays round it.
    wire, rail: diameters; loops swell to SWELL times the wire at their sides."""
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
    widest = {'trellis': wire * np.hypot(1, 1) + OPENING, 'scroll': SCROLL_BAY * wire}.get(style, thick + OPENING)
    if count < COUNT_FROM or bay < widest:
        raise ValueError(f'{count} bays round it: at least {COUNT_FROM}, and each {widest:g} mm wide; use fewer')
    if style == 'trellis' and bay * height / np.hypot(bay, height) < wire + OPENING:
        raise ValueError(f'the trellis diamonds close at a height of {height:g} mm and {count} bays: use fewer')
    if style == 'scroll' and height < rail + 3 * wire:
        raise ValueError(f'a height of {height:g} mm: scrolls of this wire need {rail + 3 * wire:g} mm')
    if style == 's_scroll' and height < rail + 2 * wire + OPENING - 1e-9:     # lower, the two curls fill the wall
        raise ValueError(f'a height of {height:g} mm: scrolls of this wire need {rail + 2 * wire + OPENING:g} mm')

    def on_wall(angle: np.ndarray, z: np.ndarray) -> np.ndarray:
        s = FOOT + (1 - FOOT) * z / height
        return np.stack([w / 2 * s * np.cos(angle), d / 2 * s * np.sin(angle), z], -1)

    step = 2 * np.pi / count
    turn = np.linspace(0, 2 * np.pi, 8 * count, endpoint=False)
    bars = [rods.Rod(f'{name} rail', on_wall(turn, np.full(len(turn), z)), rail, True)
            for name, z in (('foot', 0.0), ('top', height))]
    if style == 'scroll':
        from scipy.interpolate import splev, splprep
        curl = splev(np.linspace(0, 1, ALONG), splprep(np.asarray(CURL, float).T, s=0)[0])
    for k in range(count):
        if style == 'loops':        # an ellipse that fills its bay and touches both rails and both neighbours
            t = np.linspace(0, 2 * np.pi, ALONG, endpoint=False)
            lines = [on_wall((k + .5) * step + step / 2 * np.sin(t), height / 2 * (1 - np.cos(t)))]
            across = wire * (1 + (SWELL - 1) * np.sin(t) ** 2)
        elif style == 'arches':     # a round arch from the foot rail to just under the top one, spandrels open
            t = np.linspace(0, np.pi, ALONG)
            lines = [on_wall((k + .5) * step - step / 2 * np.cos(t), (height - rail / 2 - wire / 4) * np.sin(t))]
            across = wire
        elif style == 'trellis':    # one bar leaning each way from every bay line: they cross at the middle of the bay
            t = np.linspace(0, 1, ALONG)
            lines = [on_wall((k + t) * step, height * t), on_wall((k + 1 - t) * step, height * t)]
            across = wire
        elif style == 's_scroll':   # an S: a curl on the foot rail, its mirror under the top one, neighbours touching
            t = np.linspace(0.5 * np.pi, 2 * np.pi, ALONG)
            r = 1 - (1 - CURL_END) * np.clip(t - 1.5 * np.pi, 0, None) / (0.5 * np.pi)
            u, z = step / 2 * r * np.cos(t), height / 4 * (1 + r * np.sin(t))
            lines = [on_wall((k + .5) * step + np.r_[u[::-1], -u[1:]], np.r_[z[::-1], height - z[1:]])]
            across = wire
        else:                       # two curls back to back, rooted in the foot rail and touching the top one
            lines = [on_wall((k + .5 + side * curl[0] / 2) * step, height * curl[1]) for side in (-1, 1)]
            across = wire
        bars += [rods.Rod(f'{style} {k + 1}.{i + 1}', line, across, style == 'loops') for i, line in enumerate(lines)]
    return rods.solid(bars, fillet=0.3 if style == 'loops' else 0.1, step=0.05)     # loops blend into the rails
