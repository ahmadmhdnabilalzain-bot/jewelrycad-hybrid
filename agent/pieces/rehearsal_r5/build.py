"""rehearsal_r5: a hinged hollow bangle with four-strand chains and a box clasp, from one photo.

    PYTHONPATH=engine uv run python agent/pieces/rehearsal_r5/build.py <photo cut out, RGBA> <out> standard|light [pictures]

Modules: body.py (crown, arms, hinges; frame and section), chains.py (bought end bars and chains), clasp.py (cast clasp).
Frame: mm, X = (px - 1733) / 27.2, Y = (1190 - py) / 27.2 of the original photo (27.2 px/mm: 80 mm over all), Z to the
viewer. Delivered as photographed: clasp open, hinges closed.
"""
from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))

import body
import chains
import clasp
import final_check
import joints as J
import seats
from bench import camera, checklist, closures
from bench.piece import Piece
from cad.bracelets import model

PX_PER_MM, CENTRE_PX, LENS_MM = 27.2, (1733, 1190), 160.0
# Closed, the two arms swing in on their hinges and the chains close the loop: the inside the wrist gets (mm), decided
INNER_MM = 55.0


def castings(version: str) -> tuple[list, list, list, list]:
    """(cast parts, bought hardware, links, stones), each part named."""
    walls, line = body.WALLS[version], body.Line()
    arc, arc_stones = body.arc_casting(line, walls)
    right, right_stones = body.arm_casting(line, walls, 'right')
    left, left_stones = body.arm_casting(line, walls, 'left')
    lock = clasp.build_clasp()
    strands, strand_links = chains.build_chains()
    parts = [('arc', arc), ('arm_left', left), ('arm_right', right), *lock.parts]
    pins = [(f'{what}_{side}', m) for side in ('left', 'right') for what, m in zip(('pin', 'front', 'flower'), body.hinge_pin(line, side))]
    # a pin with its back flower screwed on holds the crown's two knuckles and the arm's one
    links = [(f'flower_{side}', part) for side in ('left', 'right') for part in (f'pin_{side}', 'arc', f'arm_{side}')]
    links += [(f'front_{side}', f'pin_{side}') for side in ('left', 'right')]
    hardware = [*pins, *strands, *lock.hardware]
    return parts, hardware, [*links, *strand_links, *lock.links], [*arc_stones, *left_stones, *right_stones, *lock.stones]


def hinges(parts: list, hardware: list) -> list:
    """Each arm swings out on its own pin, 15 degrees, with its chains and its half of the clasp."""
    x, y = body.hinge_at(body.Line())[:2]
    out = []
    for side, sign in (('right', 1), ('left', -1)):
        half = 'clasp_box' if side == 'left' else 'clasp_tongue'
        turns = (f'arm_{side}', half, f'endbar_{side}', f'barpin_{side}', *(f'chain_{side}_{i}' for i in range(1, 5)))
        out.append(model.Hinge(J.Motion('rotate', (0, 0, sign), 0.0, 15.0, (float(sign * x), float(y), 0.0)), turns))
    return out


def screws() -> tuple[list, list]:
    """(closures.Closure of each thread, closures.Pin of each pin: the way it comes out)."""
    x, y = body.hinge_at(body.Line())[:2]
    threads, pins = [], []
    for side, sign in (('left', -1), ('right', 1)):
        at = (sign * x, y, 0.)
        for pin, nut, at, way, pitch in ((f'pin_{side}', f'flower_{side}', at, -1., body.PITCH),
                                         (f'pin_{side}', f'front_{side}', at, 1., body.PITCH),
                                         (f'barpin_{side}', f'endbar_{side}', chains.ARM_END[side], 1., body.BAR_PITCH)):
            threads.append(closures.Closure(f'screw of {nut}', (nut,), holds='thread', thread=closures.Thread(
                pin, nut, pitch, tuple(float(v) for v in at), (0., 0., way))))
            if nut != f'front_{side}':
                pins.append(closures.Pin(pin, (0., 0., -way)))
    return threads, pins


def read_stones(stones: list) -> list:
    count = Counter((s.shape, max(s.dims)) for s in stones)
    return [final_check.ReadStones('accent', shape, n, size) for (shape, size), n in count.items()]


def build(photo: Path, light: bool = False) -> Piece:
    image = Image.open(photo)
    parts, hardware, links, stones = castings('light' if light else 'standard')
    lock = clasp.build_clasp()
    threads, pins = screws()
    assembly = model.Piece('bangle_hinged', parts, size_mm=INNER_MM, target_mm=INNER_MM, stones=stones,
                           hardware=hardware, links=links, hinges=hinges(parts, hardware), closures=threads, pins=pins)
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(m) for _, m in parts])
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(parts), bangle=True, design='rehearsal_r5',
                            stone='cz')
    return Piece(metal, stones, order,
                 camera.facing(image.size, 1 / PX_PER_MM, CENTRE_PX, dist=LENS_MM),
                 # three on the clasp; the others counted on the museum's other views, _1 (crown) and _4 to _6 (arms)
                 [final_check.ReadStones('centre', 'cabochon', len(lock.stones), max(lock.stones[0].dims)),
                  *read_stones(stones[:-len(lock.stones)])],
                 findings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in hardware),
                 assembly=assembly,
                 remarks=('Hinge pins: push each in from the front through the three knuckles, screw the back flower on, secure it with a drop of thread lock.',
                          'End bars: hold the stirrup over the end of the arm, push its pin in from behind and screw it into the coil.',
                          'Chains and end bars are bought; assemble after casting.',
                          'Cubic zirconia cabochons, bezel set after casting.'),
                 built=())


def main(photo: str, out: str, version: str, pictures: bool) -> None:
    start = time.time()
    if version not in body.WALLS:
        raise SystemExit(f'{version!r}: give one of {list(body.WALLS)}')
    piece = build(Path(photo), light=version == 'light')
    print(f'built in {time.time() - start:.0f} s, {len(piece.metal.faces)} faces')
    folder = Path(out) / version
    report = checklist.sign_off(piece.metal, piece.stones, piece.order, folder, piece.photo_stones,
                                findings=piece.findings, assembly=piece.assembly, remarks=piece.remarks)
    print(f'castable {report["castable"]}  {report["grams"]} g  size {report["size_mm"]}  {time.time() - start:.0f} s')
    for line in report['failing']:
        print('FAIL', line)
    for line in report['notes']:
        print('note', line)
    if pictures:
        from bench import judging
        print(judging.pack(Image.open(photo), piece, folder / 'judge'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3], 'pictures' in sys.argv[4:])
