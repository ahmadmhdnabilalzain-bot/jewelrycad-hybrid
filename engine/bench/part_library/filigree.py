"""A filigree petal or plate: fine wire fill inside rails, traced on the photo, on a flat, cupped or curled face.

    px = [...]                                               # round the petal on the photo
    mm = trace.to_chart(cam, trace.Flat(z), px)              # the same in mm; base and tip the same way
    metal = petal(mm, base, tip, cup=1.2, curl=2.0, cell=2.0)

The fill is a pattern of `bench.patterns` (diamond, hex, grid, scales; flower_of_life from a cell of 3 mm). What would close in casting is
webbed over or refused there, and the finished metal is checked: every opening at least 0.4 mm.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import numpy as np
import trimesh
from shapely.geometry import LineString, Point, Polygon

from .. import patterns, strands, wires
from .chart import Face

LENGTH = (4.0, 30.0)     # mm from base to tip
RAIL = (patterns.FRAME_MIN, 1.4)  # mm, the outline wire and the ribs (CONVENTIONS §4 outline)
WIRE_FROM = 0.25         # mm, the fill (CONVENTIONS §4 infill), up to the rail
OVER = 0.2               # x the wire: how far the wires of one direction lie over those of the next
GRID_TAKES = 0.01        # mm the grid takes off a thin wire (0.25 came out 0.243 to 0.248): the fill is drawn over by it
CROSSING = 4             # wire ends that meet where a grain goes (where two wires cross, or a star's middle)
CORD_CORE = 0.35         # x the cord: the plain wire under the twisted second rail, or it leaves slivers in casting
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


def _woven(wire_list, wire: float) -> list:
    """Straight wires of different directions at slightly different heights: one lies over, one under."""
    out = []
    for w in wire_list:
        if isinstance(w, wires.Wire):
            p = np.asarray(w.points)
            d, q = p[-1] - p[0], p - p[0]
            if np.linalg.norm(d) > 0 and np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]).max() < 1e-3 * np.linalg.norm(d):
                way = int(np.round(np.arctan2(d[1], d[0]) / (np.pi / 6))) % 6
                w = replace(w, lift=OVER * wire * ((way + way // 3) % 3 - 1))
        out.append(w)
    return out


def _end_balls(outline, base, tip, rail: float) -> list:
    """A small ball where the frame closes at the base and the tip: a traced end is rarely sharp, and a cut-off frame
    reads as unfinished. An end that is a straight edge wider than three rails was meant, and gets none."""
    b, u, length, _ = _axis(outline, base, tip)
    o = np.asarray(outline, float) - b
    along = o @ u
    shape = Polygon(outline)
    out = []
    for name, end, inward in (('foot', along.min(), 1), ('point', along.max(), -1)):
        flat = (o @ (-u[1], u[0]))[np.abs(along - end) < 0.05]
        at = b + ((0 if inward > 0 else length) + inward * rail / 2) * u
        if np.ptp(flat) <= 3 * rail and shape.contains(Point(at)):
            out.append(strands.granules(name, [tuple(at)], rail, 1.5 * rail))
    return out


def petal(outline, base, tip, *, cup: float = 0.0, curl: float = 0.0, cell: float = 1.0,
          pattern: str = 'diamond', wire: float = 0.28, rail: float = 0.7, ribs=(), cord: float | None = None,
          grain: float | None = None, step: float = 0.05) -> trimesh.Trimesh:
    """outline: (x, y) mm round the petal's outer edge, last point not repeated; base, tip: its two ends; cell: mm of
    the pattern; wire: the fill's gauge; rail: the frame's; ribs: polylines of (x, y) laid as inner rails; cord: mm of
    a twisted second rail inside the first; grain: mm of a granule on each crossing."""
    if not RAIL[0] <= rail <= RAIL[1]:
        raise ValueError(f'a rail of {rail:g} mm: {RAIL[0]:g} to {RAIL[1]:g} mm are built')
    if not WIRE_FROM <= wire <= rail:
        raise ValueError(f'a fill wire of {wire:g} mm: from {WIRE_FROM:g} mm up to the rail ({rail:g} mm)')
    if cord and cord < patterns.FRAME_MIN:
        raise ValueError(f'a twisted cord of {cord:g} mm is too thin, at least {patterns.FRAME_MIN:g} mm')
    face = surface(outline, base, tip, cup, curl)
    panel = patterns.Panel('petal', face, outline, frame=rail)
    ribs = [_within(panel, i, q) for i, q in enumerate(ribs)]
    metal_wires = [*panel.frame_wires()]
    metal_wires += [wires.Wire(f'rib {i}', q, rail, rail, smooth=None) for i, q in enumerate(ribs)]
    if cord:            # the fill ends on the cord's middle line, just inside the rail
        inner = Polygon(outline).buffer(-(rail - strands.SINK), join_style='mitre')
        if inner.geom_type != 'Polygon' or inner.is_empty:
            raise ValueError(f'no room for a cord of {cord:g} mm inside the rail of this petal')
        panel = patterns.Panel('petal', face, np.array(inner.exterior.coords)[:-1], frame=cord)
        for i, ring in enumerate(panel.rings):
            metal_wires += [strands.Twisted(f'cord {i}', ring, cord, smooth=None),
                            wires.Wire(f'cord core {i}', ring, cord, max(CORD_CORE * cord, WIRE_FROM + GRID_TAKES), smooth=None)]
    fill = _woven(patterns.lattice(panel, cell, pattern, wire + GRID_TAKES, ribs=ribs, merge=True), wire)
    metal_wires += fill
    metal_wires += _end_balls(outline, base, tip, rail)
    if grain:
        ends = [tuple(np.round(w.points[k], 3)) for w in fill if isinstance(w, wires.Wire) for k in (0, -1)]
        met = Counter(ends)
        room = panel.field.buffer(-grain)
        places = [e for e, n in met.items() if n >= CROSSING and room.contains(Point(e))]
        if not places:
            raise ValueError(f'no crossing has room for a grain of {grain:g} mm')
        metal_wires.append(strands.granules('grain', places, wire, grain))
    metal = wires.solid(face, metal_wires, step=step)
    patterns.check_openings(metal, face)
    return metal
