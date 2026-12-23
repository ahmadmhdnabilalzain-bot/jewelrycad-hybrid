"""A filigree petal or plate: fine wire fill inside rails, traced on the photo, on a flat, cupped or curled face.

    px = [...]                                               # round the petal on the photo
    mm = trace.to_chart(cam, trace.Flat(z), px)              # the same in mm; base and tip the same way
    metal = petal(mm, base, tip, cup=1.2, curl=2.0, cell=2.0)

The fill is a pattern of `bench.patterns` (diamond, hex, grid, scales; flower_of_life from a cell of 3 mm). What would close in casting is
webbed over or refused there, and the finished metal is checked: every opening at least 0.4 mm.
"""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import LineString

from .. import patterns, wires
from .chart import Face

LENGTH = (4.0, 30.0)     # mm from base to tip
RAIL = (0.55, 1.4)       # mm, the outline wire and the ribs (CONVENTIONS §4 outline)
WIRE_FROM = 0.25         # mm, the fill (CONVENTIONS §4 infill), up to the rail
CUP_PER_HALF = 0.5       # the edges stand at most this x half the width above the middle (45 degrees there)
CURL_PER_LENGTH = 0.5    # and the tip at most this x the length above the base


def _axis(outline, base, tip) -> tuple[np.ndarray, np.ndarray, float, float]:
    """(base, unit way to the tip, length, half width) of the petal."""
    o, b, t = (np.asarray(q, float) for q in (outline, base, tip))
    length = float(np.linalg.norm(t - b))
    if not LENGTH[0] <= length <= LENGTH[1]:
        raise ValueError(f'a petal of {length:.1f} mm from base to tip: {LENGTH[0]:g} to {LENGTH[1]:g} mm are built')
    u = (t - b) / length
    half = float(np.abs((o - b) @ (-u[1], u[0])).max())
    return b, u, length, half


def surface(outline, base, tip, cup: float = 0.0, curl: float = 0.0) -> Face:
    """The petal's face: cup mm the edges stand above the middle line (under 0: a domed petal), curl mm the tip rises."""
    b, u, length, half = _axis(outline, base, tip)
    if abs(cup) > CUP_PER_HALF * half:
        raise ValueError(f'a cup of {cup:g} mm on a petal {2 * half:.1f} mm wide: at most {CUP_PER_HALF * half:.1f} mm either way')
    if abs(curl) > CURL_PER_LENGTH * length:
        raise ValueError(f'a curl of {curl:g} mm on a petal {length:.1f} mm long: at most {CURL_PER_LENGTH * length:.1f} mm either way')

    def height(x, y):
        along = (x - b[0]) * u[0] + (y - b[1]) * u[1]
        across = (y - b[1]) * u[0] - (x - b[0]) * u[1]
        return cup * (across / half) ** 2 + curl * (np.clip(along, 0, None) / length) ** 2

    return Face(height)


def _within(panel, i: int, rib) -> np.ndarray:
    """A rib ends on the frame's middle line, however far past the edge it was traced."""
    inside = LineString(rib).intersection(panel.field)
    if inside.geom_type != 'LineString' or inside.length < 1.0:
        raise ValueError(f'rib {i} has to run at least 1 mm inside the petal, in one piece')
    return np.array(inside.coords)


def petal(outline, base, tip, *, cup: float = 0.0, curl: float = 0.0, cell: float = 1.6,
          pattern: str = 'diamond', wire: float = 0.28, rail: float = 0.7, ribs=(), step: float = 0.05
          ) -> trimesh.Trimesh:
    """outline: (x, y) mm round the petal's outer edge, last point not repeated; base, tip: its two ends; cell: mm of
    the pattern; wire: the fill's gauge; rail: the frame's; ribs: polylines of (x, y) laid as inner rails."""
    if not RAIL[0] <= rail <= RAIL[1]:
        raise ValueError(f'a rail of {rail:g} mm: {RAIL[0]:g} to {RAIL[1]:g} mm are built')
    if not WIRE_FROM <= wire <= rail:
        raise ValueError(f'a fill wire of {wire:g} mm: from {WIRE_FROM:g} mm up to the rail ({rail:g} mm)')
    face = surface(outline, base, tip, cup, curl)
    panel = patterns.Panel('petal', face, outline, frame=rail)
    ribs = [_within(panel, i, q) for i, q in enumerate(ribs)]
    inner = [wires.Wire(f'rib {i}', q, rail, rail, smooth=None) for i, q in enumerate(ribs)]
    fill = patterns.lattice(panel, cell, pattern, wire, ribs=ribs)
    metal = wires.solid(face, [*panel.frame_wires(), *inner, *fill], step=step)
    patterns.check_openings(metal, face)
    return metal
