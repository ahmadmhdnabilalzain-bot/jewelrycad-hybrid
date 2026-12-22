"""A figure-eight link, and a tapered round wire through points in space, each one closed solid.

    link, eyes = figure_eight(length=6, width=2.4, wire=.7, turn=90)    # along Y, waist at `at`; eyes: the two centres
    stem = tapered_wire([(0, 0, 0), (2, 1, 1), (5, 1, 0)], (1.2, .6))   # diameter: one, (start, end) or one per point

Both are `bench.rods` bars with the casting floor checked first. A wire that flows into other metal is `forms.Limb`
(carved work) or a `rods.Rod` in one `rods.solid` call with the rest; a run of links is `cad.chains`. A figure-eight is
cast only with `wire` at the link floor or over; a bought one (finer wire: pass `floor`) goes into `Piece.findings`.

The grid fills the wire's whole box: a wire that crosses 20 mm in all three directions takes a minute and 1.6 GB, a
longer one is refused. Pass a larger `step=`, or build it in runs.
"""
from __future__ import annotations

import numpy as np
import trimesh

from findings import RULES

from . import rods

WIRE_FLOOR_MM = 0.5                                       # CHECKLIST Metal: scrollwork
LINK_FLOOR_MM = RULES['jump_ring_wire_range'][0]          # a link carries load: as cad.chains.MIN_CAST_WIRE
MIN_FLOOR_MM = 0.25                                       # CHECKLIST Metal: filigree
EYE_MM = 0.4                                              # CHECKLIST Metal: openings


def _floor(floor: float) -> None:
    if floor < MIN_FLOOR_MM:
        raise ValueError(f'floor {floor} mm is under the filigree floor {MIN_FLOOR_MM} mm')


def tapered_wire(points, diameter, *, floor: float = WIRE_FLOOR_MM, closed: bool = False,
                 step: float | None = None) -> trimesh.Trimesh:
    """A round wire on a smooth curve through `points` (x, y, z), ends round. diameter: one number, (start, end) for an
    even taper over its length, or one per point. closed: a loop back to the first point."""
    _floor(floor)
    p = np.asarray(points, float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2:
        raise ValueError(f'a wire needs at least two (x, y, z) points, got shape {p.shape}')
    gaps = np.linalg.norm(np.diff(p, axis=0), axis=1)
    if gaps.min() < 1e-6:
        raise ValueError(f'points {int(gaps.argmin())} and {int(gaps.argmin()) + 1} of the wire are the same place')
    d = np.asarray(diameter, float)
    if d.ndim and len(d) == 2 and len(p) != 2:
        d = np.interp(np.r_[0, np.cumsum(gaps)], [0, gaps.sum()], d)
    if d.ndim and len(d) != len(p):
        raise ValueError(f'{len(d)} diameters for {len(p)} points: give one, two (start, end) or one per point')
    if d.min() < floor:
        at = f' at point {int(d.argmin())}' if d.ndim else ''
        raise ValueError(f'wire {d.min():.2f} mm{at} is under the {floor:.2f} mm floor')
    step = step or min(0.05, float(d.min()) / 12)
    return rods.solid([rods.Rod('wire', p, d, closed)], step=step)


def figure_eight(length: float, width, wire: float, *, turn: float = 0.0, upper: float = 0.5, at=(0, 0, 0),
                 floor: float = LINK_FLOOR_MM, step: float | None = None) -> tuple[trimesh.Trimesh, np.ndarray]:
    """(mesh, [upper eye centre, lower eye centre]). Two drop-shaped loops, pointed at the waist, along Y. length: over
    all, outside. width: outside, one or (upper, lower). upper: the upper loop's share of the length. turn: degrees the
    upper loop is turned about Y (0: both face +Z; 90: it is seen edge-on, so a chain of them lies flat)."""
    _floor(floor)
    if wire < floor:
        raise ValueError(f'link wire {wire:.2f} mm is under the {floor:.2f} mm floor')
    if not 0 < upper < 1:
        raise ValueError(f'upper is the upper loop\'s share of the length, between 0 and 1, got {upper}')
    at = np.asarray(at, float)
    loops, eyes = [], []
    widths = np.broadcast_to(np.asarray(width, float), 2)
    for name, w, long, way, angle in (('upper', widths[0], length * upper, 1, np.radians(turn)),
                                      ('lower', widths[1], length * (1 - upper), -1, 0.0)):
        r = (w - wire) / 2                              # middle of the wire round the loop's end
        centre = long - wire / 2 - r                    # from the waist
        if 2 * r - wire < EYE_MM:
            raise ValueError(f'the {name} eye is {2 * r - wire:.2f} mm across, under {EYE_MM} mm: widen the loop')
        if centre <= 1.05 * r:
            raise ValueError(f'the {name} loop is {long:.2f} mm long and {w:.2f} wide: it has no waist; make it longer')
        half = np.pi - np.arccos(r / centre)            # the arc ends where the straight flanks leave it
        a = np.linspace(-half, half, 48)
        arc = np.c_[r * np.sin(a), centre + r * np.cos(a)]
        flank = np.linspace(0, 1, 16)[:-1, None]
        flat = np.vstack([flank * arc[0], arc, flank[::-1] * arc[-1]])
        x, y = flat[:, 0], way * flat[:, 1]
        loops.append(rods.Rod(name, at + np.c_[x * np.cos(angle), y, -x * np.sin(angle)], wire))
        eyes.append(at + (0, way * centre, 0))
    return rods.solid(loops, step=step or min(0.04, wire / 14)), np.array(eyes)
