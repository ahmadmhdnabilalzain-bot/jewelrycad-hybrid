"""Petals and leaves of rope wire, and a ring of them round a flower's middle, on a flat, cupped or curled face.

    metal = petal(mm, base, tip, rope=.9, cup=1.0, ribs=[[base, tip]])     # mm: round the petal on the photo
    metal = ring(mm, base, tip, 5, centre=middle, rope=.8)                 # one petal traced, five built

The rope is `bench.strands.Twisted`; a fill inside it is a pattern of `bench.patterns`, as in `filigree`.
"""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import Polygon

from .. import patterns, wires
from .. import strands as cords
from . import filigree
from .chart import Face, rounded

ROPE = (0.6, 1.6)        # mm over all
COUNT = (3, 12)          # petals in a ring
HUB_FROM = 1.0           # mm from the flower's middle to a petal's base
CORE_HIGH = 0.35         # x the rope: the plain wire under a filled petal's rope, low so that the twist shows
ROUND = 1.5              # x the rope: its tightest bend


def _petal_wires(name, face, outline, base, tip, rope, strand_count, fill, cell, wire, ribs) -> list:
    panel = patterns.Panel(name, face, outline, frame=rope)
    ribs = [filigree._within(panel, i, q) for i, q in enumerate(ribs)]
    paths = [*panel.rings, *ribs]
    lines = [cords.Twisted(f'{name} rope {i}', q, rope, smooth=None, strands=strand_count) for i, q in enumerate(paths)]
    if fill:
        # the fill ends on a plain wire under the rope: against the bare strands it leaves slivers that close in casting
        lines += [wires.Wire(f'{name} core {i}', q, rope, CORE_HIGH * rope, smooth=None) for i, q in enumerate(paths)]
        lines += patterns.lattice(panel, cell, fill, wire, ribs=ribs)
    return lines


def _easy(outline, rope: float, base, tip, keep=()) -> np.ndarray:
    """The outline with the rope's middle line, rope / 2 inside it, bent nowhere tighter than ROUND ropes."""
    middle = Polygon(outline).buffer(-rope / 2, join_style='mitre')
    if middle.geom_type != 'Polygon' or middle.is_empty:
        raise ValueError(f'no room for a rope of {rope:g} mm inside this petal')
    line = np.array(middle.exterior.coords)
    far = line[np.argmax(line @ np.subtract(tip, base))]           # the loop's end stays where it was traced
    line = rounded(line, ROUND * rope, closed=True, keep=keep, reach=[far])
    return np.array(Polygon(line).buffer(rope / 2, join_style='mitre').exterior.coords)[:-1]


def _check(rope: float) -> None:
    if not ROPE[0] <= rope <= ROPE[1]:
        raise ValueError(f'a rope of {rope:g} mm: {ROPE[0]:g} to {ROPE[1]:g} mm are built')


def petal(outline, base, tip, *, rope: float = 0.8, strands: int = 2, cup: float = 0.0, curl: float = 0.0,
          fill: str | None = None, cell: float = 1.6, wire: float = 0.28, ribs=(), step: float = 0.04
          ) -> trimesh.Trimesh:
    """outline: (x, y) mm round the petal's outer edge, last point not repeated; base, tip: its two ends; rope: over
    all; fill: a pattern inside, or none; ribs: polylines of (x, y) laid as rope too; cup, curl: as `filigree.petal`."""
    _check(rope)
    face = filigree.surface(outline, base, tip, cup, curl)
    outline = _easy(outline, rope, base, tip)
    metal = wires.solid(face, _petal_wires('petal', face, outline, base, tip, rope, strands, fill, cell, wire, ribs),
                        step=step)
    patterns.check_openings(metal, face)
    return metal


def ring(outline, base, tip, count: int, *, centre, rope: float = 0.8, strands: int = 2, cup: float = 0.0,
         curl: float = 0.0, fill: str | None = None, cell: float = 1.6, wire: float = 0.28, ribs=(),
         step: float = 0.04) -> trimesh.Trimesh:
    """`count` of the traced petal turned round `centre`, joined by a rope ring through their bases."""
    _check(rope)
    if not COUNT[0] <= count <= COUNT[1]:
        raise ValueError(f'a ring of {count} petals: {COUNT[0]} to {COUNT[1]} are built')
    c, base, tip = (np.asarray(q, float) for q in (centre, base, tip))
    out = float(np.linalg.norm(base - c))
    if out < HUB_FROM:
        raise ValueError(f'the petal starts {out:.1f} mm from the middle: at least {HUB_FROM:g} mm from the middle')
    one = filigree.surface(outline, base, tip, cup, curl)
    step_turn = 2 * np.pi / count
    first = np.arctan2(*(base - c)[::-1])

    def turned(points, angle):
        p = np.asarray(points, float) - c
        cos, sin = np.cos(angle), np.sin(angle)     # one angle, or one per point
        return c + np.stack([cos * p[..., 0] - sin * p[..., 1], sin * p[..., 0] + cos * p[..., 1]], -1)

    def height(x, y):      # each place takes the height of the one petal's frame it turns into
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        k = np.round((np.arctan2(y - c[1], x - c[0]) - first) / step_turn)
        q = turned(np.stack([x, y], -1), -k * step_turn)
        return one.height(q[..., 0], q[..., 1])

    face = Face(height)
    round_ = np.linspace(0, 2 * np.pi, max(int(2 * np.pi * out / 0.3), 24))
    hub = c + (out + rope / 2) * np.stack([np.cos(round_), np.sin(round_)], 1)
    hub[-1] = hub[0]
    lines = [cords.Twisted('hub', hub, rope, smooth=None, strands=strands)]
    outline = _easy(outline, rope, base, tip, keep=[base])                  # the base stays on the hub
    for i in range(count):
        a = i * step_turn
        lines += _petal_wires(f'petal {i}', face, turned(outline, a), turned(base, a), turned(tip, a), rope, strands,
                              fill, cell, wire, [turned(q, a) for q in ribs])
    metal = wires.solid(face, lines, step=step)
    patterns.check_openings(metal, face)
    return metal
