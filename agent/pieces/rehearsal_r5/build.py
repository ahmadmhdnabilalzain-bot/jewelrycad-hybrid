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


# castability, the worst count on each casting over every grid pose; no more than 16 are allowed. Arms of the standard weight: under 8
FEEDERS = {name: f'Feeders, at most, for each casting: crown {crown}, left arm {left}, right arm {right}, clasp box 12 (the limit is 16; '
                 f'our advice, not measured: feed the box at its floor), clasp tongue 4, each flower 1, each end bar 4, one of them at the thick ball behind, where the rope meets the cross rail.'
           for name, crown, left, right in (('standard', 11, 7, 7), ('light', 12, 14, 15))}


# the bench's order of work, for this piece
WORK = (
    'Work 1, clean: cut the feeders off, clean every casting, lay all parts together dry. Tap M1.2 x 0.25 in the plain 0.95 mm hole of each end bar: the thread is not cast.',
    'Work 2, hinge pins: 2.0 mm hard 18k wire; solder a cast front flower on one end of each.',
    'Work 3, chains: hang the end rings of the four left strands on the left end bar and the clasp box, of the four right ones on the right end bar and the clasp tongue; solder every ring shut. This is the last soldering on the clasp.',
    'Work 4, harden the clasp box, with its chains on: NOT optional. Its spring is the front strip of its floor; as cast it stays bent at the first opening. Order an 18k yellow alloy that can be age hardened; heat and time from the alloy maker\'s sheet. No soldering and no heat on the box afterwards, repairs included.',
    'Work 5, polish. The box is cored from the wrist side through three openings, outer walls 1.0 mm; their edge at the skin is broken 0.2 mm: keep it smooth, no sharp edge on the wrist.',
    'Work 6, two platings by hand, with a brush or pen, after the polish. Black, as the old bangle\'s recesses: black rhodium on the floors round the stones of the front and the arms and in the hollows of the heads, not on the clasp; rub the raised bars, rims and ridges bright again. White: rhodium on the flat beds under the white stones, in place of the silver foil under old ones. Mask the ruby beds: they stay gold. Liver of sulphur hardly takes on 18k gold.',
    'Work 7, hinges: push each pin in from the front through the six knuckles, lay the cast back flower over its end and peen the end over it, cold; the arm must still fall by its own weight.',
    'Work 8, set the stones, after hardening and riveting: 29 lab-grown ruby cabochons, flat back, high dome, outline between cushion and oval as in the 3DM: cut to order; 26 white stones of cubic zirconia, flat cut with a large table. Wipe every bed dry and clean first: the beds are closed, nothing gets out behind. Rubies: rub the gold of the cell\'s floor over the edge all round. White stones: the same in the lozenges, the bezel\'s lip on the heads.',
    'Work 9, end bars: hold each over the end of its arm, push its screw in from behind and turn it into the coil.',
    'To open: press the tab beside the box towards the wrist and draw the bar out. The spring wears with use: look at it at every service.')


def castings(version: str) -> tuple[list, list, list, list]:
    """(cast parts, bought hardware, links, stones), each part named."""
    walls, line = body.WALLS[version], body.Line()
    arc, arc_stones = body.arc_casting(line, walls)
    right, right_stones = body.arm_casting(line, walls, 'right')
    left, left_stones = body.arm_casting(line, walls, 'left')
    lock = clasp.build_clasp()
    bars, strands, strand_links = chains.build_chains()
    parts = [('arc', arc), ('arm_left', left), ('arm_right', right), *lock.parts, *bars]
    pins = []
    for side in ('left', 'right'):
        pin, front, back = body.hinge_pin(line, side)
        pins.append((f'pin_{side}', pin))
        parts += [(f'flower_front_{side}', front), (f'flower_back_{side}', back)]
    # the riveted pin and the arm's knuckles between the crown's keep all of a hinge together
    links = [link for side in ('left', 'right') for link in (('arc', f'arm_{side}'), ('arc', f'pin_{side}'),
             (f'pin_{side}', f'flower_front_{side}'), (f'pin_{side}', f'flower_back_{side}'))]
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
    """(closures.Closure of the clasp and of each thread, closures.Pin of each pin: the way it comes out)."""
    threads, pins = [clasp.declared()], []
    for side in ('left', 'right'):
        pin, nut = f'barpin_{side}', f'endbar_{side}'
        threads.append(closures.Closure(f'screw of {nut}', (nut,), holds='thread', thread=closures.Thread(
            pin, nut, body.BAR_PITCH, tuple(float(v) for v in chains.ARM_END[side]), (0., 0., 1.))))
        pins += [closures.Pin(pin, (0., 0., -1.)), closures.Pin(f'pin_{side}', (0., 0., 1.), formed='in', ends=(f'flower_front_{side}', f'flower_back_{side}'))]
    return threads, pins


def bought() -> list[dict]:
    """What is not cast, so that it can be ordered: wire, screws and chain."""
    gold = {'karat': 18}
    sizes = [(side, i + 1, *chains.strand_size(side, i)) for side in ('left', 'right') for i in range(4)]
    wire = body.PIN_TOP + body.FLOWER_Z + .1
    screw = chains.BOSS_Z[1] - .45 - chains.PIN_BACK
    return [{'item': 'hinge pin wire', 'spec': f'18k yellow, hard, {body.PIN_D:.1f} mm round, {wire + 1.5:.1f} mm long', 'qty': 2, **gold,
             'note': f'{wire:.1f} mm stay, 1.5 mm are for the rivet head'},
            {'item': 'end bar screw', 'spec': f'18k yellow, M{body.BAR_PIN_D} x {body.BAR_PITCH}, {screw:.1f} mm long, round head 1.9 mm', 'qty': 2, **gold,
             'note': 'turned to measure'},
            *({'item': 'rolo chain', 'spec': f'18k yellow, {chains.WIRE:.1f} mm wire, links {chains.LINK_OD:.1f} mm outside, {n} links, {long:.1f} mm from rail to rail',
               'qty': 1, **gold, 'note': f'{side} strand {i}; an end ring {chains.END_OD:.1f} mm outside at each end, same wire'} for side, i, n, long in sizes)]


def as_cast(parts: list) -> tuple:
    """Every part as it is poured: where it lies; the end bars' screw holes plain, for the bench to tap."""
    out = []
    for name, m in parts:
        if name.startswith('endbar_'):
            side = name.removeprefix('endbar_')
            thread = (f'thread M{body.BAR_PIN_D} x {body.BAR_PITCH}, tapped at the bench', seats.manifold_to_trimesh(chains.tapped(side)))
            out.append((name, seats.manifold_to_trimesh(chains.end_bar(side)[2]), 1, (thread,)))
        else:
            out.append((name, seats.manifold_to_trimesh(m)))
    return tuple(out)


def read_stones(stones: list) -> list:
    count = Counter((s.shape, max(s.dims)) for s in stones)
    return [final_check.ReadStones('accent', shape, n, size) for (shape, size), n in count.items()]


def build(photo: Path, light: bool = False) -> Piece:
    image = Image.open(photo)
    parts, hardware, links, stones = castings('light' if light else 'standard')
    lock = clasp.build_clasp()
    threads, pins = screws()
    white = {'arc': [], 'arm_left': [], 'arm_right': []}
    for s in stones:
        if s.material == 'cz':
            white['arc' if s.position[1] > body.hinge_at(body.Line())[1] else 'arm_left' if s.position[0] < 0 else 'arm_right'].append(s)
    assembly = model.Piece('bangle_hinged', parts, size_mm=INNER_MM, target_mm=INNER_MM, stones=stones,
                           hardware=hardware, links=links, hinges=hinges(parts, hardware), closures=threads, pins=pins, bought=bought(),
                           castings=tuple((name,) for name, _ in parts))
    metal = seats.join([(seats.manifold_to_trimesh(m), (0., 0., 0.)) for _, m in parts])
    order = checklist.Order('bracelet', '18k', 'yellow', bodies=len(parts), bangle=True, design='rehearsal_r5',
                            stone='cz')
    return Piece(metal, stones, order,
                 camera.facing(image.size, 1 / PX_PER_MM, CENTRE_PX, dist=LENS_MM),
                 # three on the clasp; the others counted on the museum's other views, _1 (crown) and _4 to _6 (arms)
                 [final_check.ReadStones('centre', 'cabochon', len(lock.stones), max(lock.stones[0].dims)),
                  *read_stones(stones[:-len(lock.stones)])],
                 findings=tuple((name, seats.manifold_to_trimesh(m)) for name, m in hardware),
                 assembly=assembly, castings=as_cast(parts),
                 plated=tuple(('oxidised', seats.manifold_to_trimesh(m)) for m in map(body.blackened, white))
                 + tuple(('rhodium', seats.manifold_to_trimesh(body.bright(some))) for some in white.values()),
                 remarks=(*WORK, FEEDERS['light' if light else 'standard']),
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
