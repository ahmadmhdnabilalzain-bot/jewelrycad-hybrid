"""rehearsal_r4: a hinged bangle of twelve chased beast heads, two of them biting at a ball, 18k yellow, 80 x 78 x 22 mm.

build(photo) is the standard weight; build(photo, light=True) the lightweight one (thinner skin). Modules: tube (oval and heads'
places), chase (the heads' carving), beak, rubies, ball, shells (hollow castings), hinge (back), clasp (the pin through the ball).
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

import export                               # noqa: E402
import final_check                          # noqa: E402
import joints as J                          # noqa: E402
import seats                                # noqa: E402
from bench import checklist, closures, solids  # noqa: E402
from bench.camera import Camera             # noqa: E402
from bench.piece import Piece               # noqa: E402
from cad.bracelets import model             # noqa: E402

import clasp                                # noqa: E402
import hinge                                # noqa: E402
import rubies                               # noqa: E402
import shells                               # noqa: E402

WALL = {'standard': .9, 'light': .65}
FLAT = .002                                 # mm: points closer than this to their neighbours' plane are left out

CAMERA = dict(rot=[[0.992555, -0.121366, 0.01024], [0.024404, 0.280539, 0.959532], [-0.119327, -0.952139, 0.281413]],
              dist=494.492318, focal=11621.759206, cx=1191.381977, cy=737.890365, width=2358, height=1572)


def _stones(cups: list) -> list:
    out = []
    for side, cup in cups:
        at = cup.frame
        turn = np.array([side, 1, 1])
        out.append(export.Stone('cabochon', rubies.STONE, tuple(at[:3, 3] * turn), tuple(at[:3, 2] * turn), 'bezel',
                                tuple(at[:3, 0] * turn), 'ruby'))
    return out


def declared() -> tuple[list, list, model.Hinge]:
    """(closures, pins, how it opens)."""
    swing = J.Motion('rotate', (0, 0, 1), 0., hinge.OPEN_DEG, (0., float(hinge.OUT), 0.))
    thread = closures.Thread('clasp_pin', 'clasp_cap', clasp.PITCH, (0., -clasp.CAP_IN, 0.), (0., 1., 0.))
    shut = [closures.Closure('clasp', ('half_head',), path=(swing,), holds='pin', pin=('clasp_pin', (0., -1., 0.))),
            closures.Closure('screw of the clasp pin', ('clasp_cap',), holds='thread', thread=thread)]
    pins = [closures.Pin('hinge_pin', (0., 0., 1.), formed='in'), closures.Pin('clasp_pin', (0., -1., 0.))]
    return shut, pins, model.Hinge(swing, ('half_head',), removed=('clasp_pin', 'clasp_cap'))


def assembled(wall: float) -> model.Piece:
    halves, loose, cups = shells.castings(wall)
    parts = [(name, solids.only_body(seats.as_one(m).simplify(FLAT), name)) for name, m in halves.items()]
    parts.append(('clasp_pin', loose['clasp_pin']))
    shut, pins, opens = declared()
    return model.Piece(
        'bangle_hinged', parts, 0., 0., stones=_stones(cups),
        hardware=[('hinge_pin', loose['hinge_pin']), ('clasp_cap', loose['clasp_cap'])],
        links=[('half_ball', 'hinge_pin'), ('half_ball', 'half_head'), ('half_ball', 'clasp_pin'), ('clasp_pin', 'clasp_cap')],
        bought=[{'item': 'hinge pin', 'spec': f'wire {hinge.PIN:.1f} mm, hard 18k, {hinge.LONG + 2:.1f} mm long', 'karat': 18, 'qty': 1,
                 'note': 'riveted at the bench: peen both ends'},
                {'item': 'clasp cap', 'spec': f'turned, 18k yellow, {2 * clasp.CAP_R - .24:.2f} mm across, thread M{clasp.POST} x {clasp.PITCH}',
                 'karat': 18, 'qty': 1, 'note': 'two 0.7 mm holes for a pin spanner'}],
        hinges=[opens], closures=shut, pins=pins)


def build(photo: Path, light: bool = False) -> Piece:
    linked = assembled(WALL['light' if light else 'standard'])
    metal = seats.manifold_to_trimesh(linked.metal())
    inside = final_check.inside_perimeter(metal)
    linked.size_mm = linked.target_mm = inside / np.pi
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(linked.parts), design='rehearsal_r4', bangle=True,
                            length_mm=round(inside, 1), stone='ruby')
    seen = [final_check.ReadStones('accent', 'cabochon', 4, max(rubies.STONE))]
    return Piece(metal, linked.stones, order, Camera(**{**CAMERA, 'rot': np.array(CAMERA['rot'])}), seen,
                 findings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in linked.hardware), assembly=linked,
                 castings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in linked.parts),      # cast apart, each in its own file
                 remarks=('To open: turn the cap on the wrist side off with a pin spanner, draw the pin out by the parasol\'s button, swing the right half outwards.',
                          'Clasp pin: button and post are one casting. Cut its thread with a die after casting; the cap is turned and tapped.',
                          'Eyes of the heads: brush or hand polish only, no wheel.',
                          'Fourth ruby: its setting is empty on the old bangle; here it is filled like its three sisters.',
                          'The sixteen small rings round the parasol are empty, as on the old bangle; six of them are seen, the others are our guess.'))
