"""The least room between two set stones. Stones that touch cannot be set, and a pair closer than any rule of ours
allows leaves no metal between the girdles and chips in the setting or the cooling.

    failing, notes = stone_gap.problems(stones)     # lines naming both stones by number, size, place and gap

Measured between the two stone solids (export.gem_mesh), so tilted stones and a crown over a neighbour count too.
Fails below the setter's gap, stone_policy.SEAT['setter_girdle_gap_mm'] = 0.05 (CONVENTIONS.md §3: pave pitch =
stone + 0.05; knowledge/expert/stone_types/README.md "Girdle gap", designer pave; settings_pave_channel.csv CH011,
Stuller channel). Girdles never touch: CIP-029, CD-069. Warns below SEAT['cip_girdle_gap_mm'] = 0.10 (CIP-030, low
confidence; rules_pave_bead.csv PV-014). The sources disagree above the floor (PV001 gives 0.15): no number higher than
the lowest one in use may fail a piece.
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

import seats
import stone_policy
from cad import quality

FLOOR_MM = stone_policy.SEAT['setter_girdle_gap_mm']
WARN_MM = stone_policy.SEAT['cip_girdle_gap_mm']
SLACK_MM = 0.002              # a pave laid at exactly the floor is on it, not under it
SHOWN = 10                    # pairs written out one by one; the rest are counted


@dataclass(frozen=True)
class Pair:
    i: int
    j: int
    gap: float                # mm; 0: the stones touch or overlap


def close_pairs(stones, under: float = WARN_MM) -> list[Pair]:
    """Every pair of stones nearer than `under`, the closest first."""
    stones = list(stones)
    if len(stones) < 2:
        return []
    bodies = [quality.stone_body(s) for s in stones]
    solids = [seats.trimesh_to_manifold(b) for b in bodies]
    for number, solid in enumerate(solids):
        if solid.status() != m3d.Error.NoError or solid.is_empty():
            raise ValueError(f'stone gap: stone {number} has no closed solid ({solid.status()})')
    centres = np.array([b.bounds.mean(0) for b in bodies])
    reach = np.array([np.linalg.norm(np.ptp(b.bounds, 0)) / 2 for b in bodies])
    found = []
    for i, j in cKDTree(centres).query_pairs(2 * float(reach.max()) + under):
        if np.linalg.norm(centres[i] - centres[j]) >= reach[i] + reach[j] + under:
            continue
        gap = float(solids[i].min_gap(solids[j], under))
        if gap < under - SLACK_MM:
            found.append(Pair(int(min(i, j)), int(max(i, j)), gap))
    return sorted(found, key=lambda p: (p.gap, p.i, p.j))


def _named(stones, number: int) -> str:
    s = stones[number]
    at = ', '.join(f'{v:.2f}' for v in s.position)
    return f'stone {number} ({s.shape} {min(s.dims):g} mm at [{at}])'


def _line(stones, pair: Pair) -> str:
    how = 'touch or overlap' if pair.gap <= SLACK_MM else f'are {pair.gap:.3f} mm apart'
    return f'stones: {_named(stones, pair.i)} and {_named(stones, pair.j)} {how}'


def problems(stones) -> tuple[list[str], list[str]]:
    """(failing, notes) in the sign-off's words."""
    stones = list(stones)
    pairs = close_pairs(stones)
    bad = [p for p in pairs if p.gap < FLOOR_MM - SLACK_MM]
    failing = [f'{_line(stones, p)}, {FLOOR_MM:g} mm needed' for p in bad[:SHOWN]]
    if len(bad) > SHOWN:
        failing.append(f'stones: {len(bad) - SHOWN} more pairs under {FLOOR_MM:g} mm')
    near = pairs[len(bad):]
    notes = [f'{_line(stones, near[0])}; {len(near)} pairs under {WARN_MM:g} mm'] if near else []
    return failing, notes
