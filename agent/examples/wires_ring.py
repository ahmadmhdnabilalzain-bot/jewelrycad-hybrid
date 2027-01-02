"""Worked example for agent/skills/wires.md: a plain band with two scrolls, from numbers to signed-off castings in both
weights. No photo: every constant is a design decision. On a piece of your own the points come from `trace.to_chart` and
are checked with `look.wires_over`.

    python agent/examples/wires_ring.py out/          # from the repository's root, engine environment

engine/test_wires_example.py builds it and signs it, so what it shows is what passes today.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))

import seats                                                    # noqa: E402
from bench import camera, checklist, solids, trace, versions, wires   # noqa: E402
from bench.piece import Piece                                   # noqa: E402

BORE = 17.35                                    # US 7
WIDTH = 3.4                                     # wide enough for the light channel between two 1.0 mm rails
THICKNESS = 1.6                                 # the band's, mm, in both weights
HOLLOW = (0.5, 1.4)                             # light: a channel this deep and wide, cut from the finger's side only, so
                                                # the ring looks the same from outside (a thinner band does not)
SCROLLS = {  # middle lines on the chart: (s, v) mm, s along the band from the head, v across it
    'left': [(0.0, 0.0), (-2.0, 1.0), (-4.0, 1.5), (-5.5, 0.6), (-4.8, -0.5), (-3.6, -0.3)],
    'right': [(0.0, 0.0), (2.0, -1.0), (4.0, -1.5), (5.5, -0.6), (4.8, 0.5), (3.6, 0.3)]}


def build(photo=None, light: bool = False) -> Piece:
    thickness = THICKNESS
    chart = trace.Finger(BORE / 2 + thickness)                  # the wires ride on the band's outside
    base = wires.RingBand(BORE, width=WIDTH, thickness=thickness)
    curves = [wires.Wire(name, points, width=0.9, height=0.9) for name, points in SCROLLS.items()]
    metal = wires.solid(chart, curves, base, fillet=0.12, step=0.04)
    man = solids.only_body(seats.trimesh_to_manifold(metal).simplify(0.0004) - wires.finger_hole(BORE), 'wires_ring')
    if light:
        deep, wide = HOLLOW
        channel = trimesh.creation.annulus(BORE / 2 - 0.3, BORE / 2 + deep, wide, sections=360)
        channel.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))     # the finger lies on Y
        man = solids.only_body(man - seats.trimesh_to_manifold(channel), 'wires_ring')
    order = checklist.Order('ring', '18k', 'yellow', design='wires_ring', inner_diameter_mm=BORE)
    return Piece(seats.manifold_to_trimesh(man), [], order, camera.facing((800, 800), 0.04, (400, 400)), [])


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    rep = versions.two_versions(build(), argv[0], lighter=build(light=True))
    for name in ('standard', 'lightweight'):
        if rep[name]:
            print(name, 'castable', rep[name]['castable'], rep[name]['weight'], 'failing', rep[name]['failing'])
    print('lightweight:', rep['lightweight_reason'] or 'delivered')
    return 0 if rep['standard']['castable'] and rep['lightweight'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
