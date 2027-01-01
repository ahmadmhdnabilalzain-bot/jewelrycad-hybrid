"""What holds the pendant's parts together: chains and rings by going through each other, pearls and eyes by cement that
fills a groove in the peg and one in the drilling, as the bench cuts them. Smooth, a peg is held by the glue's grip alone."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import body
import hanging
import perch
import seats
from bench import closures
from cad.bracelets import model
from frame import mm

# both hanging pearls are drilled from above: their pins come out upwards, and only cement holds them
PINS = [closures.Pin('pin_top', (0, 1, 0), cement='pearl_top'), closures.Pin('pin_perch', (0, 1, 0), cement='pearl_perch')]
SLIP = 0.005            # mm between the drawn cement and its groove, so that the bodies stay apart


@dataclass(frozen=True)
class Keyed:
    """One peg in one drilling, grooved at `at`, `deep` mm into each, over `2 half` mm of its length."""
    peg: str
    pearl: str
    at: tuple
    axis: tuple
    r_peg: float
    r_hole: float
    deep: float = 0.10
    half: float = 0.20

    def _ring(self, r0: float, r1: float, half: float) -> m3d.Manifold:
        z = np.array(self.axis, float) / np.linalg.norm(self.axis)
        x = np.cross(z, np.eye(3)[int(np.argmin(np.abs(z)))])
        x /= np.linalg.norm(x)
        ring = m3d.Manifold.cylinder(2 * half, r1, r1, 64, True) - m3d.Manifold.cylinder(3 * half, r0, r0, 64, True)
        return ring.transform(np.column_stack([x, np.cross(z, x), z, self.at]))

    def in_peg(self) -> m3d.Manifold:
        return self._ring(self.r_peg - self.deep, self.r_peg + 0.015, self.half)

    def in_pearl(self) -> m3d.Manifold:
        return self._ring(self.r_hole - 0.02, self.r_hole + self.deep, self.half)

    def cement(self) -> m3d.Manifold:
        return self._ring(self.r_peg - self.deep + SLIP, self.r_hole + self.deep - SLIP, self.half - SLIP)


def keys(eye_places: list, drop) -> list:
    out = []
    for name in body.WAYS:
        tip, _ = body.PEGS[name]
        d = body.WAYS[name][0]
        out.append(Keyed('bird', f'pearl_{name}', tuple(tip - 1.2 * d), tuple(d), body.PEG / 2, body.PEG / 2 + body.DRILL_GAP))
    for side, place in zip(('left', 'right'), eye_places):
        place, (root, end, r) = np.array(place), body.EYE_PIN
        out.append(Keyed(f'eye_{side}', 'pearl_head', tuple(place @ (0, 0, (root + end) / 2, 1)), tuple(place[:, 2]), r, r + 0.03,
                         half=0.12))             # 0.2 of the pin stays whole on both sides of its groove
    out.append(Keyed('pin_top', 'pearl_top', tuple(drop.entry + drop.axis * drop.drill / 2), tuple(drop.axis),
                     hanging.PIN_STEM / 2, drop.hole / 2, 0.08))
    out.append(Keyed('pin_perch', 'pearl_perch', (mm(perch.EYE_AT[0], 0)[0], mm(0, 1965)[1], perch.EYE_Z), (0, 1, 0),
                     perch.PIN_WIRE, perch.PIN_WIRE + 0.03, 0.06, 0.15))
    return out


def grooved(solids: dict, keyed: list) -> dict:
    """The same bodies with the cement grooves cut."""
    out = dict(solids)
    for k in keyed:
        out[k.peg] = out[k.peg] - k.in_peg()
        out[k.pearl] = out[k.pearl] - k.in_pearl()
    return {n: seats.trimesh_to_manifold(seats.manifold_to_trimesh(s)) for n, s in out.items()}


def assembly(solids: dict, cast: list, chains: dict, keyed: list, size: float) -> model.Piece:
    """chains: side -> its links from the top ring to the bird's cast ring. The bird is held by both; each pearl holds what
    is cemented into it."""
    hardware, links = [], []
    for side, chain in chains.items():
        names = [f'ring_{side}', *[f'chain_{side}_{i:02d}' for i in range(1, len(chain))]]
        hardware += zip(names, chain)
        links += [('cartouche', names[0]), *zip(names, names[1:]), ('bird', names[-1])]
    hardware += [(n, s) for n, s in solids.items() if n not in cast]
    links += [('cartouche', 'eight_1'), ('eight_1', 'eight_2'), ('eight_2', 'pin_top'), ('bird', 'pin_perch')]
    for i, k in enumerate(keyed, 1):
        hardware.append((f'cement_{i}', k.cement()))
        links += [(k.pearl, f'cement_{i}'), (f'cement_{i}', k.peg)]
    return model.Piece('pendant', [(n, solids[n]) for n in cast], size, size, hardware=hardware, links=links, pins=PINS,
                       bought=[{'item': 'two part cement', 'spec': 'in the grooves of pegs and drillings', 'karat': 0, 'qty': len(keyed)}])
