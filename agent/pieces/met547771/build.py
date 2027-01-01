"""Gold amulet, a ram's head with a cobra on the brow and a loop behind it: Metropolitan Museum of Art 547771 (1989.281.98),
public domain.

    python agent/pieces/met547771/build.py front.jpg out/          # from the repository's root, engine environment

The photo is the museum's front view (2000 x 1852). The two profiles and the three-quarter view were read as well: their numbers
are in analysis/opus_sculptor_ram (`form.py` the forms, `detail.py` ribs, ladder and hair, `metal.py` walls, drains and sprues),
which this build runs from the start; the photos themselves are not needed. Two weights: solid, and hollow in the skull.

Frame: mm, as the amulet hangs from its own loop with its weight under it: +Y up, +Z away from the chest. The head then swings
49 degrees out of the museum's front view and lies with its jaw flat on the chest, so that the hollow one's drains and all
sprues are at the back. The camera is turned with it.
"""
import ctypes
import gc
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'analysis' / 'opus_sculptor_ram')]

from scipy.spatial.transform import Rotation  # noqa: E402

import detail  # noqa: E402
import form  # noqa: E402
import metal as rams  # noqa: E402
import weight  # noqa: E402
from bench import checklist, clay, locks, look, versions  # noqa: E402
from bench.camera import Camera  # noqa: E402
from bench.piece import Piece, own_photo  # noqa: E402

PITCH, ROLL = 49., -2.9  # degrees about X (solid 49.5, hollow 48.4) and Z (3.2, 2.9), measured from their centres of gravity
LOOP_X = -.95           # mm, the middle of the loop's thickness
CHAIN_MM = 2.0
THINNEST = rams.WALL - max(less for *_, less in rams.THINNER)     # mm, as drawn: at the roots of loop, horns and ears
MARK = ('2000x1852:0000000000800080004001500658061c071e0b4c0948025802c000c0008000800000010003000300030002a019a039e038e014b014a00ca00d'
        '20030003000300')
OVERLAP = .919           # bench.look.outline of the finished solid against the cut-out front photo, whose cut holds the museum's mount rod and wires too

TURN = Rotation.from_euler('xz', [PITCH, ROLL], degrees=True).as_matrix()
SEEN = form.CAM['F']
ORIGIN = np.array([-SEEN.t[0], -SEEN.t[1], 0])         # on the lens's axis, where bench.camera wants the piece's origin


def hung(points) -> np.ndarray:
    """The sculptor's frame (the museum's front view) to the frame as worn."""
    return (np.asarray(points, float) - ORIGIN) @ TURN.T


def camera() -> Camera:
    return Camera(TURN.T, float(-SEEN.t[2]), float(SEEN.f), *map(float, SEEN.c), 2000, 1852, overlap=OVERLAP)


def gold(light: bool) -> tuple[trimesh.Trimesh, list]:
    """The finished casting in the sculptor's frame, and the plugs that close a hollow one's drains, as fitted: [(name, mesh)]."""
    coarse = form.build(.1)
    fine = detail.lay(coarse)
    solid = clay.Clay(fine.f, fine.lo, fine.step)
    closed = [(name, sits) for name, _, sits in rams.plugs(solid)] if light else []
    if light:
        plain = clay.Clay(rams.gaussian_filter(coarse.f, rams.BLUR / coarse.step).astype(np.float32), coarse.lo, coarse.step)
        solid = rams.taken_out(solid, rams.hollowed(plain)[0], plain.step)
    done = locks.finish(solid)[0]
    del coarse, fine, solid
    give_back()
    return done, closed


def give_back() -> None:
    """Freed memory back to the machine: a build leaves 2.2 GB, and the second weight's sign-off then outgrows 15 GB."""
    gc.collect()
    if sys.platform == 'linux':
        ctypes.CDLL(None).malloc_trim(0)


def build(photo: Path, light: bool = False) -> Piece:
    """`photo` only names what the numbers were read from. `light`: the skull hollow, the same skin."""
    own_photo(photo, MARK)
    cast, closed = gold(light)
    sprues = rams.fed(cast, 'hollow' if light else 'solid')[1]
    remarks = ['sprues, all on the back: ' + '; '.join(
        f"{s['where']} {s['mm_across']} mm at {hung(s['at_mm']).round(1).tolist()}" for s in sprues)]
    remarks.append('feeding: each horn (up to 4.9 mm thick) and the cobra needs a feed of its own, as named' if light else
                   'feeding: the head is 12 mm thick at its core, so give it a thick feed at the underside, the side to the chest: the one under the jaw, 7 mm, is the least. The tip of the nose lies behind two deep nostrils '
                   'and up to 0.8 mm3 there may shrink even so: look at it after casting')
    remarks.append('the sun ball stands behind a neck under 2.4 mm, which freezes first: without the feed of its own named above it may shrink')
    if light:
        holes = [hung(np.add(a, 2. * np.array(d) / np.linalg.norm(d))).round(1).tolist() for a, d in rams.DRAINS]
        remarks.append(f'wall of the skull: {THINNEST:g} mm at the least, at the roots of loop, horns and ears, 1.9 mm elsewhere (measured)')
        remarks.append(f'two drains, at the nape and under the jaw, near {holes}: tapered, {rams.DRAIN} mm at the room and {rams.DRAIN + 4 * rams.WIDER:.1f} mm '
                       'at the skin. The head is one casting and nothing else is cast: the two plugs are turned from rod of the same gold and taper, so they wedge '
                       'and cannot fall in. Wash the investment out through both. '
                       'Solder the nape plug first, while the jaw hole is open; pickle, rinse and dry the room. Close the jaw plug last, by laser only: '
                       'from then on no torch, the air shut in would burst the wall or blow the seam. File flush, polish')
        remarks.append('core pin near the nose: optional. Our decision, no caster was asked: the core stands on two necks of investment 8 mm apart, and what lies free '
                       'beyond the jaw neck is a stub 6 mm long and 3 to 5 mm thick. Who wants one sets it from the underside and solders its hole before the plugs')
        remarks.append(f'tell the customer, in writing, with the piece: {TOLD}')
    remarks.append('no photo shows the back of the ears, the back ribs of the horns or the throat: these are our reading')
    cast = trimesh.Trimesh(hung(cast.vertices), cast.faces, process=False)
    middle = np.add(*form.HOLE[:2]) / 2
    order = checklist.Order('pendant', '18k', 'yellow', design='met547771', length_mm=round(float(np.ptp(cast.vertices[:, 1])), 1),
                            bail=checklist.Bail(tuple(hung([LOOP_X, *middle]).tolist()), 'X', CHAIN_MM))
    if light:
        order = replace(order, wall_mm=THINNEST, hollow='skull, two drains')
    closed = [(name, trimesh.Trimesh(hung(m.vertices), m.faces, process=False)) for name, m in closed]
    if closed:
        head, more = (sum(abs(m.volume) for m in some) * weight.density(order.karat, order.colour) / 1000 for some in ([cast], [m for _, m in closed]))
        remarks.append(f'weight: the casting {head:.2f} g, its two plugs fitted and filed {more:.2f} g, together {head + more:.2f} g. The plugs are drawn in the 3DM, layer Findings, as they sit, '
                       'seam full and filed. Each is turned from 3.2 mm rod: ' + '; '.join(turned_as(name, mesh) for name, mesh in closed) + '; 6 mm more behind it, 3 mm across, to hold it by, sawn off after the seam')
    return Piece(cast, [], order, camera(), [], findings=closed, remarks=tuple(remarks))


TOLD = ('the head is hollow and closed for good. The plug at the nape was soldered first, the one under the jaw last, by laser: no torch anywhere on the piece from then on, the air shut in '
        'would burst the wall. Repairs by laser only')       # on the sheet itself: tools/sign_record.py calls build() alone, and what main() writes beside the files is not there then


def length(name: str, sits) -> float:
    """mm from the drain's start to where the skin lies highest over it, along the drain. `sits`: the plug as fitted, as worn."""
    a, d = rams.DRAINS[rams.PLUGS.index(name)]
    return float(((sits.vertices - hung(a)) @ (TURN @ (np.array(d) / np.linalg.norm(d)))).max())


def turned_as(name: str, sits) -> str:
    """The taper of metal.rod in words, its half millimetre over the skin included."""
    across = lambda t: rams.DRAIN + 2 * (rams.WIDER * t - rams.PLAY)
    end = length(name, sits) + .5
    return f'{name} {end - .4:.1f} mm long, {across(.4):.2f} mm across at the end that goes in, {across(end):.2f} mm at the other'


def write_plugs(closed, out: Path) -> None:
    """Each plug as STL beside the castings, never among them: as it sits, and as it is turned."""
    out.mkdir(parents=True, exist_ok=True)
    for name, sits in closed:
        raw = rams.rod(name, length(name, sits))
        sits.export(out / f'{name.replace(" ", "_")}_fitted.stl')
        trimesh.Trimesh(hung(raw.vertices), raw.faces, process=False).export(out / f'{name.replace(" ", "_")}_as_turned.stl')


CARD = '''Ram's head amulet, 18k yellow gold, hollow.

Please keep this card with the piece and show it to any jeweller who works on it.

FOR THE JEWELLER
This head is hollow and closed for good: two gold plugs, one at the nape (soldered, first)
and one under the jaw (by laser, last).
No torch, anywhere on the piece: the air shut in would burst the wall or blow a seam.
Repair by laser only. The wall is {wall:g} mm at its thinnest: go easy when filing and polishing.
No steam or vacuum on an opened or cracked seam: water would stay inside.

FOR YOU
Wipe it with a soft dry cloth. Do not squeeze the head or let it drop: a hollow piece can dent.
'''


def main(photo: str, out: str) -> int:
    out = Path(out)
    piece = build(Path(photo))
    lighter = build(Path(photo), light=True)
    made = versions.two_versions(piece, out, lighter=lighter, photo=None)
    write_plugs(lighter.findings, out / 'lightweight' / 'plugs')         # in the light piece's own folder: whoever gets that folder gets them
    (out / 'lightweight' / 'customer_card.txt').write_text(CARD.format(wall=THINNEST))
    for name in ('standard', 'lightweight'):
        if rep := made[name]:
            print(name, '| castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'], '| faces', rep['faces'])
            print('failing', rep['failing'], '| notes', rep['notes'])
    if made['lightweight_reason']:
        print('no lightweight version:', made['lightweight_reason'])
    give_back()
    look.beside_photo(photo, piece, out / 'views', size=1500)[0].save(out / 'sheet.png')
    return 0 if made['standard']['castable'] and made['lightweight'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
