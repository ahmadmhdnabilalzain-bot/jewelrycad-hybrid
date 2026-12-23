"""rehearsal_r4: a hinged bangle with two beast heads biting a chased ball, 18k yellow, 80 x 78 x 22 mm.

build(photo) is the standard weight; build(photo, light=True) the lightweight one (thinner skin). Modules: layout (sizes),
relief (profiles), body (hollow ring), heads, ball, closure (hinge and pin clasp).
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import final_check                          # noqa: E402
import seats                                # noqa: E402
from bench import checklist                 # noqa: E402
from bench.camera import Camera             # noqa: E402
from bench.piece import Piece               # noqa: E402
from cad.bracelets import model             # noqa: E402

import ball                                 # noqa: E402
import body                                 # noqa: E402
import closure                              # noqa: E402
import heads                                # noqa: E402
import layout as L                          # noqa: E402

CRUMB_MM3 = 3.0             # loose specks a boolean may leave; more is a fault of the design
BALL_GAP = .4               # round the ball, where the right head's beak and eye dome meet it
EMPTY_COLLETS = {+1: (0,), -1: ()}          # the photo's upper right collet has lost its stone

CAMERA = dict(rot=[[0.992555, -0.121366, 0.01024], [0.024404, 0.280539, 0.959532], [-0.119327, -0.952139, 0.281413]],
              dist=494.492318, focal=11621.759206, cx=1191.381977, cy=737.890365, width=2358, height=1572)


def _whole(solid: m3d.Manifold, name: str) -> m3d.Manifold:
    parts = sorted(solid.decompose(), key=lambda m: -m.volume())
    loose = sum(abs(p.volume()) for p in parts[1:])
    if not parts or loose > CRUMB_MM3:
        raise ValueError(f'{name}: {len(parts)} bodies, {loose:.2f} mm3 loose (limit {CRUMB_MM3})')
    return parts[0]


def _reaching() -> m3d.Manifold:
    """The right head's beak and eye dome, which overhang the ball: kept clear of the ball and of the clasp."""
    clasp = closure.stacks()[1]
    clear = ball.ball(grow=BALL_GAP, widen_mm=BALL_GAP) + clasp.clear['half_head'] + clasp.bore
    return heads.eye_dome() + heads.beak_of(+1) - clear


def _halves(wall: float) -> tuple[closure.Closure, list, list]:
    skin, voids = body.ring(wall)
    solid = m3d.Manifold.batch_boolean([skin, ball.ball(), heads.on_ring(-1), heads.beak_of(-1)], m3d.OpType.Add)
    right = heads.collets(+1, EMPTY_COLLETS[+1])
    left = heads.collets(-1, EMPTY_COLLETS[-1])
    curls = m3d.Manifold.batch_boolean(heads.curls(), m3d.OpType.Add)
    solid = solid + curls + left.bases + right.bases - voids - ball.hollow() - left.cutters - right.cutters
    shut = closure.split(solid)
    halves = dict(shut.halves)
    halves['half_head'] = halves['half_head'] + _reaching()
    parts = [(name, _whole(solid, name)) for name, solid in halves.items()]
    return shut, parts, left.stones + right.stones


def build(photo: Path, light: bool = False) -> Piece:
    shut, parts, stones = _halves(L.WALL['light' if light else 'standard'])
    broken = closure.failures(replace(shut, halves=parts))
    if broken:
        raise ValueError(f'closure: {broken}')
    linked = model.Piece('bangle_hinged', parts, 0.0, 0.0, stones=stones, hardware=list(shut.pins),
                         links=list(shut.links), bought=list(shut.bought))
    metal = seats.manifold_to_trimesh(linked.metal())
    inside = final_check.inside_perimeter(metal)
    linked.size_mm = linked.target_mm = inside / np.pi
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(parts), design='rehearsal_r4', bangle=True,
                            length_mm=round(inside, 1), stone='cz')
    seen = [final_check.ReadStones('centre', 'cabochon', 1, 3.0), final_check.ReadStones('accent', 'cabochon', 2, 3.0)]
    pins = tuple((name, seats.manifold_to_trimesh(pin)) for name, pin in shut.pins)
    return Piece(metal, stones, order, Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])}), seen, findings=pins,
                 assembly=linked, remarks=(*shut.notes, 'the upper right collet stays empty, as on the photo'))
