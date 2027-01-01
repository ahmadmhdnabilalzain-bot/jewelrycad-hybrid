"""Granulation: a thin carrier covered with packed grain. A granulated dome, or a field of grain in a rail round a shape
traced on the photo, flat or on the cupped face of `filigree.surface`.

    metal, centres = dome(across=12, rise=5)                        # granules of 0.6 mm on a dome 12 mm across
    metal, centres = field(mm, face=filigree.surface(mm, base, tip, cup=1.0), granule=0.5)

The part packs the grain itself (granules centre to centre 1.05 x their size), so only the size and the outline are read
off the photo. Where granules stand at places of their own (a row, a flower of seven), give them to `packed`: neighbours
that touch or nearly touch are fused by a soft neck. Without it they leave pits and gaps of 0.03 to 0.1 mm that fill in the
wax, and half the printers refuse the piece; overlapping them alone makes it worse (test_granules.py).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
import trimesh
from scipy.spatial import cKDTree
from shapely.geometry import Point, Polygon

from .. import patterns, strands, wires
from .chart import Face

PITCH = 1.05             # x granule, centre to centre (knowledge/expert granulation), between the granules' own middles
SUNK = 0.4               # x granule, how deep it sits: 60 % of the ball shows. Shallower, its underside hides a pit
NECK, NECK_FROM = 0.2, 0.14   # x granule, and mm at least: the soft neck between neighbours. The smallest that all printers of
                         # machines.pattern_machines take, tried from 0.4 to 1.0 mm grain at 0.9 to 1.05 pitch
ACROSS = (4.0, 30.0)     # mm, a dome
RISE_FROM = 0.5          # mm, up to a hemisphere; flatter than this is a `field`
PLATE_FROM = 0.5         # mm, the carrier under the grain
CORNER = 0.1             # mm, the carrier's rounded edge
FLAT = Face(lambda x, y: np.zeros_like(x, dtype=float))


@dataclass(frozen=True)
class _Plate:
    """The carrier as a base of `wires.solid`: `thickness` centred on the chart, inside `area` of (s, v)."""
    chart: object
    area: Polygon
    thickness: float

    @property
    def bounds(self) -> np.ndarray:
        s0, v0, s1, v1 = self.area.bounds
        s, v = np.meshgrid(np.linspace(s0, s1, 40), np.linspace(v0, v1, 40))
        xyz = np.concatenate([self.chart.place(s, v, h).reshape(-1, 3) for h in (-self.thickness / 2, self.thickness / 2)])
        return np.array([xyz.min(0) - 0.2, xyz.max(0) + 0.2])

    def distance(self, p: np.ndarray) -> np.ndarray:
        q = self.chart.read(p)
        points = shapely.points(q[..., 0], q[..., 1])
        edge = shapely.distance(self.area.exterior, points)
        across = np.where(shapely.contains(self.area, points), -edge, edge) + CORNER
        through = np.abs(q[..., 2]) - self.thickness / 2 + CORNER
        return (np.hypot(np.maximum(across, 0), np.maximum(through, 0)) + np.minimum(np.maximum(across, through), 0)
                - CORNER)


def _check(granule: float, plate: float, word: str) -> None:
    if granule < strands.GRANULE_MIN:
        raise ValueError(f'granules of {granule:g} mm do not cast, at least {strands.GRANULE_MIN:g} mm')
    if plate < PLATE_FROM:
        raise ValueError(f'a {word} of {plate:g} mm under the grain: at least {PLATE_FROM:g} mm')


def _bordered(area: Polygon, pitch: float) -> np.ndarray:
    """(n, 2) places inside `area`: a row along its edge, the next granule down as soon as it has room, and a hexagonal
    packing within."""
    edge = area.exterior
    row = (edge.interpolate(a).coords[0] for a in np.arange(0, edge.length, pitch / 40))
    kept: list = []
    for q in [*row, *_hexagonal(area, pitch)]:
        # a hair under the pitch, so that places meant to be exactly a pitch apart are not lost to rounding
        if not kept or np.linalg.norm(np.array(kept) - q, axis=1).min() > 0.97 * pitch:
            kept.append(q)
    return np.array(kept)


def _hexagonal(area: Polygon, pitch: float) -> np.ndarray:
    """(n, 2) places of a hexagonal packing inside `area`, one on its middle."""
    s0, v0, s1, v1 = area.bounds
    ms, mv, row = (s0 + s1) / 2, (v0 + v1) / 2, pitch * np.sqrt(3) / 2
    n, m = int((s1 - s0) / pitch) + 2, int((v1 - v0) / row) + 2
    places = np.array([(ms + (i + j % 2 / 2) * pitch, mv + j * row) for j in range(-m, m + 1) for i in range(-n, n + 1)])
    return places[shapely.contains_xy(area, places[:, 0], places[:, 1])]


def _sets(middles: np.ndarray, reach: float) -> np.ndarray:
    """A number for each granule, no two within `reach` alike: `wires.solid` fuses one set to the next, never within a set."""
    near, out = cKDTree(middles), np.full(len(middles), -1)
    for i, beside in enumerate(near.query_ball_point(middles, reach)):
        taken = set(out[beside])
        out[i] = next(k for k in range(len(middles)) if k not in taken)
    return out


def packed(name: str, chart, places, on: float, granule: float) -> list[strands.Dots]:
    """Granules at places (s, v) on metal of height `on` centred on the chart, for `wires.solid(.., fillet=neck(granule))`:
    SUNK into it, and fused where they stand close."""
    places = np.asarray(places, float).reshape(-1, 2)
    lift = strands.granules(name, places, on, granule, SUNK * granule).lift
    sets = _sets(chart.place(places[:, 0], places[:, 1], lift), granule + neck(granule))
    return [strands.Dots(name, places[sets == k], granule, lift, neck(granule)) for k in range(sets.max() + 1)]


def neck(granule: float) -> float:
    return max(NECK * granule, NECK_FROM)


def _build(chart, places, granule, plate, area, rails, step):
    grain = packed('grain', chart, places, plate, granule)
    metal = wires.solid(chart, [*rails, *grain], base=_Plate(chart, area, plate), fillet=neck(granule), step=step)
    return metal, chart.place(places[:, 0], places[:, 1], grain[0].lift)


def dome(across: float, rise: float, *, granule: float = 0.6, wall: float = 0.6, step: float = 0.05
         ) -> tuple[trimesh.Trimesh, np.ndarray]:
    """(metal, centres of the granules): `across` and `rise` mm over the grain, as the photo shows the dome; its rim is at
    z = 0 and it is open below."""
    _check(granule, wall, 'wall')
    if not ACROSS[0] <= across <= ACROSS[1]:
        raise ValueError(f'a dome {across:g} mm across: {ACROSS[0]:g} to {ACROSS[1]:g} mm are built')
    if not RISE_FROM <= rise <= across / 2:
        raise ValueError(f'a rise of {rise:g} mm: from {RISE_FROM:g} mm up to a hemisphere ({across / 2:g} mm)')
    if granule > across / 6:
        raise ValueError(f'granules of {granule:g} mm are too large for a dome {across:g} mm across, at most {across / 6:.1f} mm')
    outer = ((across / 2) ** 2 + rise ** 2) / (2 * rise)            # radius over the grain
    proud = wall / 2 + (1 - SUNK) * granule                          # and how far that is off the shell's middle
    r = outer - proud
    chart = patterns.Dome(r, rise - proud)
    arc = r * float(np.arccos(1 - rise / outer))          # from the top to the rim, along the shell's middle
    pitch, places = PITCH * granule * r / (outer - granule / 2), [(0.0, 0.0)]      # the middles stand further out than the chart
    # rings round the top: the arc-length chart crowds towards the rim, so a flat packing would run granules together
    for a in np.arange(pitch, arc - granule / 4, pitch):
        n = int(2 * np.pi * r * np.sin(a / r) / pitch)
        turn = np.arange(n) * 2 * np.pi / n
        places += list(zip(a * np.cos(turn), a * np.sin(turn)))
    disc = Point(0, 0).buffer(arc, 64)
    return _build(chart, np.array(places), granule, wall, disc, [], step)


def field(outline, *, face: Face | None = None, granule: float = 0.6, plate: float = 0.6, rail: float = 0.7,
          step: float = 0.05) -> tuple[trimesh.Trimesh, np.ndarray]:
    """(metal, centres of the granules): outline: (x, y) mm round the outer edge, last point not repeated; face: the
    surface it lies on (flat without); plate: the sheet under the grain; rail: the round border."""
    _check(granule, plate, 'plate')
    if rail < plate:
        raise ValueError(f'a rail of {rail:g} mm on a plate of {plate:g} mm: the rail is at least as thick as the plate')
    chart = face or FLAT
    room = Polygon(outline).buffer(-(rail + granule / 2 - strands.SINK))
    if room.is_empty:
        raise ValueError(f'no granule fits inside a rail of {rail:g} mm in this outline')
    panel = patterns.Panel('grain', chart, outline, frame=rail)
    if room.geom_type != 'Polygon':
        raise ValueError(f'the outline is too narrow somewhere for grain inside a rail of {rail:g} mm')
    places = _bordered(room, PITCH * granule)
    return _build(chart, places, granule, plate, panel.field, panel.frame_wires(), step)
