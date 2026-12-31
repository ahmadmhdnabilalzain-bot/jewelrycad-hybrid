"""Does a hinged piece open, and stay whole? The halves are turned about their pin as far as the piece says it opens,
degree by degree at first, and must not meet.

    model.Piece(.., hinges=[hinge.Hinge(J.Motion('rotate', axis, 0.0, degrees, origin), ('the half that turns',),
                                        removed=('clasp pin',), mouth_at=(x, y, z), mouth_mm=..)])
    failing, notes = hinge.check(assembly, assembly.hinges[0])      # checklist.sign_off calls it on a hinged bangle

motion: 0 is shut, hi the opening the piece names, the axis pointing so that positive opens. moves: the parts and
hardware that turn; pressed: (name, solid) as it is while a button is held in; removed: what is taken out to open (a clasp's pin); the rest stands still. That the pin and the
halves hold each other is the assembly's links (bracelets.check.link_failures). mouth_mm: the way in the wearer needs,
measured from point to point between the two sides' metal that lay within MOUTH_REACH of mouth_at when shut; not given, the
opening is not judged for the wrist.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

from cad.bracelets.model import Hinge

TOUCH_MM3 = 1e-3            # overlap that is a rounding error
FINE_TO, COARSE_DEG = 10, 5.0       # every degree up to here, then every so many: a jam usually starts early
MOUTH_REACH = 8.0


def _angles(hi: float) -> list[float]:
    fine = [float(a) for a in range(1, FINE_TO) if a < hi]
    coarse = list(np.arange(FINE_TO, hi, COARSE_DEG))
    return [*fine, *(float(a) for a in coarse), float(hi)]


def check(assembly, hinge: Hinge) -> tuple[list[str], list[str]]:
    """(what refuses the piece, what the sheet says)."""
    solids = dict((*assembly.parts, *assembly.hardware))
    if missing := [n for n in (*hinge.moves, *hinge.removed) if n not in solids]:
        return [f"hinge: there is no part '{missing[0]}' (parts: {list(solids)})"], []
    stands = [n for n, _ in assembly.parts if n not in (*hinge.moves, *hinge.removed)]
    if not (hinge.motion.kind == 'rotate' and 0 < hinge.motion.hi <= 360 and hinge.moves and stands):
        return [f'hinge: the declaration turns nothing against anything (opening {hinge.motion.hi:g} degrees, moves '
                f'{list(hinge.moves)}, removed {list(hinge.removed)}): name what turns, how far, and leave a casting standing'], []
    shut = m3d.Manifold.compose([solids[n] for n in hinge.moves])
    moving = m3d.Manifold.compose([dict(hinge.pressed).get(n, solids[n]) for n in hinge.moves])
    fixed = m3d.Manifold.compose([m for n, m in solids.items() if n not in (*hinge.moves, *hinge.removed)])
    names = ' and '.join(hinge.moves)
    if (met := (shut ^ fixed).volume()) > TOUCH_MM3:
        return [f'hinge: shut, {names} and the rest run into each other ({met:.4f} mm3)'], []
    free, failing, notes = 0.0, [], []
    for angle in _angles(hinge.motion.hi):
        crossed = moving.transform(hinge.motion.matrix(angle)) ^ fixed
        if (met := crossed.volume()) > TOUCH_MM3:
            at = np.round(np.mean(np.reshape(crossed.bounding_box(), (2, 3)), axis=0), 1).tolist()
            failing.append(f'hinge: {names} jams between {free:g} and {angle:g} degrees of the {hinge.motion.hi:g} the '
                           f'piece names: {met:.3f} mm3 meets at {at}')
            break
        free = angle
    said = f'hinge: {names} turns free to {free:g} degrees'
    if hinge.mouth_at is not None and not failing:
        at = np.asarray(hinge.mouth_at, float)
        here = m3d.Manifold.sphere(MOUTH_REACH, 48).translate(at.tolist())
        sides = []
        for solid, turn in ((fixed, None), (moving, hinge.motion.matrix(free))):
            near = solid ^ here                                     # cut first: a whole casting refined runs out of memory
            points = np.asarray(near.refine_to_length(0.5).to_mesh().vert_properties)[:, :3]
            sides.append(points if turn is None else points @ np.asarray(turn)[:, :3].T + np.asarray(turn)[:, 3])
        if not all(len(p) for p in sides):
            return [f'hinge: no metal of both sides within {MOUTH_REACH:g} mm of the mouth named at {at.tolist()}'], []
        mouth = float(cKDTree(sides[0]).query(sides[1])[0].min())
        said += f', the mouth is then {mouth:.1f} mm'
        if hinge.mouth_mm is not None and mouth < hinge.mouth_mm:
            failing.append(f'hinge: the mouth opens to {mouth:.1f} mm, the piece needs {hinge.mouth_mm:g} mm to go on')
    notes.append(said)
    return failing, notes
