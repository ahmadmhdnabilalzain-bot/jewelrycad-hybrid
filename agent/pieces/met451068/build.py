"""Gold earring, The Metropolitan Museum of Art 52.4.3 (451068), Saudi Arabia or Oman, 19-20th century: a pierced ball, a cup
of gathered gold between two cages of twisted wire, a cluster of ringed beads. The right-hand one of the pair.

    python agent/pieces/met451068/build.py photo out/ [light]              # from the repository's root, engine environment

One earring, five castings soldered together, and a hook of drawn wire; the order is for two, the same file made twice.
shape.py holds the parts and how each was read. Frame, mm: +Y up the earring, +Z to the viewer, the lowest grain at Y 0.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3] / 'engine')]
import seats
import shape
from bench import look
from bench.camera import Camera
from bench.checklist import Order
from bench.piece import Piece, own_photo
from bench.sizes import size

PHOTO_MARK = '2744x2744:00000010002800280018001000100018001800180018001800180010000000000000002000500050006000200060006000600060006000600020002000000000'
LOOKS_DOWN = 17.5                        # degrees: the far rim of the cup's upper band is seen behind the bars
PX = 2744
HEAVY = 8.0                              # g an ear: from here on it is short wear only (knowledge/decisions/craft.yaml)
BUILT = (('finding.french_hook', 1), ('tube wound with twisted wire', 1), ('pierced ball', 1), ('cage of eight bars', 2), ('gathered cup', 1),
         ('granulation', 2), ('bead with a boss in a ring of grains', 9), ('plain bead', 3), ('barrel bead with a cluster of grains', 1))


def camera() -> Camera:
    c, s = np.cos(np.radians(LOOKS_DOWN)), np.sin(np.radians(LOOKS_DOWN))
    return Camera(np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 800.0, 24221.448, 1854.773, 2392.291, PX, PX)


def remarks(grams: float) -> tuple:
    return (
        f'MAKE TWO of this file, the same way round: both hooks open to the same side on the original. About {grams:.1f} g an ear with its hook',
        f'TELL THE CUSTOMER BEFORE PAYING: {HEAVY:g} g and over pulls on the ear. Short wear only, and only with a support chain over the ear or '
        'a hair hook, on its own ring soldered to the hook\'s foot (not on the photo, not in the file or the weight)',
        f'size: the museum gives none; {size("length"):g} mm from the top of the hook to the lowest grain is the order\'s',
        f'hook: drawn 21k wire, round, {size("hook wire"):g} mm, hard; bent to the picture, its end rounded and polished. Never cast',
        'five castings, soldered from below: drop, lower cage, cup, upper cage, then ball with tube; the hook last, its foot '
        f'filed to {2 * shape.FOOT_R * shape.SCALE:.1f} mm and {shape.SEATED * shape.SCALE:.1f} mm deep in the top of the tube. Each part has its seat cut in the next',
        'cast, not hand filigree: the twisted wires are relief on solid gold. Say so when it is sold',
        'no polishing wheel on the twisted wires and the grains: burnish and brush them, polish only the discs, the cup and the bosses',
        'the hook has no catch, as on the photo; its round foot turns in the hole: before soldering set the ring flat across the front '
        '(the side with the disc between two beads), its open end to the left',
        'clean the investment out of the nine ringed beads through the bore at the top of the drop before soldering; the ball empties '
        'through its neck (1.5 mm) and its windows: the caster confirms that it washes out',
        'the back was never seen: it repeats the rhythm of the front, hand-uneven as the front is')


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, PHOTO_MARK)
    solids, joined = shape.castings(light)
    hook = seats.manifold_to_trimesh(solids.pop('hook'))
    metal = seats.manifold_to_trimesh(joined)
    parts = tuple((name.replace('_', ' '), seats.manifold_to_trimesh(m)) for name, m in solids.items())
    order = Order('earrings', '21k', 'yellow', design='met451068', joint='soldered', piece_type='earring.drop',
                  length_mm=round(float(np.ptp(metal.bounds[:, 1])), 1))
    cam = camera()
    cam = replace(cam, overlap=look.outline(photo, cam, trimesh.util.concatenate([metal, hook]))['overlap'])      # the photo shows the hook too
    return Piece(metal, [], order, cam, [], findings=(('ear hook, drawn 21k wire', hook),), parts=parts,
                 remarks=remarks((metal.volume + hook.volume) * .01706), built=BUILT)


if __name__ == '__main__':
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    piece = build(sys.argv[1], light='light' in sys.argv[3:])
    print(piece.metal.is_watertight, piece.metal.body_count, piece.metal.extents.round(2), len(piece.metal.faces), piece.metal.volume * .01706,
          {n: round(m.volume * .01706, 2) for n, m in piece.parts}, piece.camera.overlap)
    piece.metal.export(out / 'm.stl')
