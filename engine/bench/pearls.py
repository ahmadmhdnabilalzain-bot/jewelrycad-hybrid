"""A drilled pearl, round or baroque, on its cast peg: the pearl is bought and never cast, the peg is cast with the metal.

    p = drilled_pearl(8.0, at=(0, 0, 0), axis=(0, 1, 0))             # axis: out of the metal, into the pearl
    q = drilled_pearl((7, 6, 10), at, axis, baroque=.12, seed=3)     # sizes: across, across, along the drilling

    metal = seats.trimesh_to_manifold(body) - p.seat() + seats.trimesh_to_manifold(p.peg)    # then back to a mesh
    Piece(metal=..., fills=(('pearl', p.pearl),))                    # the pearl: 3DM and pictures only, never the STL

`bench.piece` needs no change for this: a pearl is a fill (`bench.finish`), which the sign-off accepts because it
touches its peg and shares no volume with the metal. It cannot express a bought pearl that touches only a bought part (a
drop on a bought pin): a fill must touch metal and a finding has no material.

The peg's floor is the ear post's, by karat (gold_production/engine_defaults.yaml). The wall of pearl round the hole,
the depth of the drilling, the play and the root are decisions of this file, not rules from a source.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
import yaml

import seats

DEFAULTS = Path(__file__).resolve().parents[2] / 'knowledge/expert/gold_production/engine_defaults.yaml'
DRILL = 0.65          # of the length: how deep a half-drilled pearl is bored
PEG_MM = 1.0
ROOT_MM = 1.2         # how far the peg runs back past the pearl's lowest point, into the metal
PLAY_MM = 0.03        # radial, between peg and hole: room for the adhesive
TIP_MM = 0.1          # between the peg's end and the bottom of the hole
WALL_MM = 0.8         # pearl left round the hole and beyond it
CUP_OF = 0.5          # the cup's diameter as a share of the pearl's (grade C, retail cups 3 to 8 mm: ask the caster)
CUP_WALL = 0.6
MAX_BAROQUE = 0.25


@cache
def peg_floor(karat: int) -> float:
    table = yaml.safe_load(DEFAULTS.read_text(encoding='utf-8'))['minimums_mm']['ear_post_diameter']['by_karat']
    if karat not in table:
        raise ValueError(f'no {karat}k peg floor; known karats: {sorted(table)}')
    return float(table[karat])


@dataclass(frozen=True, eq=False)
class Drilled:
    """peg: cast metal, to be added to the casting. pearl: the bought, drilled pearl in place. size: across, across,
    along (mm). entry: where the drilling's axis enters the pearl. drill: depth of the hole from there."""
    peg: trimesh.Trimesh
    pearl: trimesh.Trimesh
    whole: trimesh.Trimesh            # the pearl before drilling
    size: tuple
    centre: np.ndarray
    axis: np.ndarray
    entry: np.ndarray
    drill: float
    hole: float                       # diameter of the hole

    def seat(self, gap: float = PLAY_MM) -> m3d.Manifold:
        """The pearl grown by about `gap`: cut it from the mount so that the pearl sits in it, before the peg is added."""
        turn = _turn(self.axis)
        local = (self.whole.vertices - self.centre) @ turn
        grown = local * (1 + 2 * gap / np.asarray(self.size))
        return seats.trimesh_to_manifold(trimesh.Trimesh(grown @ turn.T + self.centre, self.whole.faces, process=False))


def _turn(axis: np.ndarray) -> np.ndarray:
    """The rotation that takes +Z onto the unit `axis` (columns: the pearl's own axes)."""
    x = np.cross((0, 1, 0) if abs(axis[1]) < 0.9 else (1, 0, 0), axis)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(axis, x), axis], 1)


def _body(size: np.ndarray, baroque: float, seed: int) -> trimesh.Trimesh:
    """A pearl about the origin whose box is exactly `size`."""
    m = trimesh.creation.icosphere(subdivisions=5)
    u = np.array(m.vertices)
    r = np.ones(len(u))
    if baroque:
        rng = np.random.default_rng(seed)
        way = rng.normal(size=(9, 3))
        way /= np.linalg.norm(way, axis=1, keepdims=True)
        bumps = (np.exp(-6 * (1 - u @ way.T)) * rng.uniform(-1, 1, 9)).sum(1)      # broad swellings and flats
        r += baroque * bumps / np.abs(bumps).max()
    v = u * r[:, None]
    v = (v - (v.max(0) + v.min(0)) / 2) / np.ptp(v, 0) * size
    return trimesh.Trimesh(v, m.faces, process=False)


def drilled_pearl(size, at, axis=(0, 1, 0), *, peg: float = PEG_MM, depth: float | None = None, baroque: float = 0.0,
                  seed: int = 0, root: float = ROOT_MM, karat: int = 18) -> Drilled:
    """size: a diameter, or (across, across, along the drilling) in mm, as measured on the photo. at: the pearl's middle.
    axis: from the metal into the pearl. peg: its diameter. depth: of the hole, DRILL of the length if not given.
    baroque: 0 is a smooth round or oval pearl, up to 0.25 swells and flattens it (seed picks which way)."""
    size = np.broadcast_to(np.asarray(size, float), 3).copy()
    at, axis = np.asarray(at, float), np.asarray(axis, float)
    if size.min() <= 0:
        raise ValueError(f'a pearl of size {size.tolist()} mm: every size must be above 0')
    if not np.linalg.norm(axis) > 1e-9:
        raise ValueError('the drilling axis has no direction')
    if not 0 <= baroque <= MAX_BAROQUE:
        raise ValueError(f'baroque is 0 to {MAX_BAROQUE}, got {baroque}')
    if peg < peg_floor(karat):
        raise ValueError(f'a peg of {peg:.2f} mm is under the {peg_floor(karat):.2f} mm post floor at {karat}k '
                         '(engine_defaults.yaml ear_post_diameter)')
    if root <= 0:
        raise ValueError(f'a root of {root} mm does not reach into the metal: it must be above 0')
    axis = axis / np.linalg.norm(axis)
    whole = _body(size, baroque, seed)
    v, radius = whole.vertices, peg / 2 + PLAY_MM
    under = v[(np.hypot(v[:, 0], v[:, 1]) <= radius + 0.15) & (v[:, 2] < 0)]        # the skin the drill goes through
    low, rim = under[:, 2].min(), under[:, 2].max()
    depth = DRILL * size[2] if depth is None else float(depth)
    end = low + depth
    if depth - (rim - low) < 1.0:
        raise ValueError(f'a hole {depth:.2f} mm deep holds the peg over less than 1 mm: drill deeper')
    if v[:, 2].max() - end < WALL_MM:
        raise ValueError(f'a hole {depth:.2f} mm deep leaves {v[:, 2].max() - end:.2f} mm of pearl beyond it, '
                         f'under {WALL_MM} mm')
    beside = v[(v[:, 2] > rim + WALL_MM) & (v[:, 2] < end)]
    wall = np.hypot(beside[:, 0], beside[:, 1]).min() - radius if len(beside) else np.inf
    if wall < WALL_MM:
        raise ValueError(f'a {peg:.2f} mm peg leaves {wall:.2f} mm of pearl round its hole, under {WALL_MM} mm: '
                         'use a larger pearl or a thinner peg')

    def rod(r: float, z0: float, z1: float) -> m3d.Manifold:
        return m3d.Manifold.cylinder(z1 - z0, r, r, 64).translate([0, 0, z0])

    drilled = seats.trimesh_to_manifold(whole) - rod(radius, low - 1.0, end)
    post = rod(peg / 2, low - root, end - TIP_MM)
    turn = _turn(axis)
    place = np.c_[turn, at].tolist()
    moved = whole.copy()
    moved.vertices = whole.vertices @ turn.T + at
    return Drilled(seats.manifold_to_trimesh(post.transform(place)), seats.manifold_to_trimesh(drilled.transform(place)),
                   moved, tuple(size), at, axis, at + low * axis, depth, 2 * radius)


def cup(pearl: Drilled, diameter: float | None = None, wall: float = CUP_WALL) -> m3d.Manifold:
    """The dished cup under a half-drilled pearl, its inside the pearl's own skin: add it to the casting with the peg.
    diameter: half the pearl's if not given."""
    across = min(pearl.size[0], pearl.size[1])
    least, most = pearl.hole + 2 * wall, 0.75 * across
    d = max(CUP_OF * across, least) if diameter is None else float(diameter)
    if not least <= d <= most:
        raise ValueError(f'a cup of diameter {d:.2f} mm under this pearl: from {least:.2f} (the hole and two walls) to '
                         f'{most:.2f} mm, change the diameter')
    turn = _turn(pearl.axis)
    low = float((pearl.entry - pearl.centre) @ pearl.axis)                  # the skin where the drill goes in
    rise = low + pearl.size[2] / 2 * (1 - np.sqrt(1 - (d / across) ** 2))   # the skin at the cup's rim
    slab = m3d.Manifold.cylinder(float(rise - low + wall), d / 2, d / 2, 128).translate([0, 0, low - wall])
    return slab.transform(np.c_[turn, pearl.centre].tolist()) - pearl.seat()
