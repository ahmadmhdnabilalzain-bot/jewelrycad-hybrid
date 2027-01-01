"""rehearsal_r2: a hanging parrot pendant on baroque pearls, 73 mm over all, 18k yellow, from one photo.

    python agent/pieces/rehearsal_r2/build.py photo.jpg out/      # from the repository's root, engine environment

out/ gets standard/ and lightweight/ (STL, 3DM, spec sheet, sign_off.json), versions.json and the pictures.
Castings: the bird with its perch, the top cartouche, two eye cups. Pearls and enamel go in after casting.
Modules: frame (frame and camera), body, feathers, hanging, perch. Each part module hands back frame.Parts.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'engine')]
import seats
from bench import checklist, judging, look, solids, versions
from bench.piece import Piece, own_photo

import body
import collar
import feathers
import frame
import hanging
import holding
import perch

# 73 mm are ordered over all; the gate measures the castings alone, and they end above the lower pearl (test_bought_parts
# measures the 73 mm over every part)
GOLD_MM = round(frame.HEIGHT_MM * (frame.GOLD_LOW_V - frame.TOP_V) / (frame.BOTTOM_V - frame.TOP_V), 1)
FEATHERS_OFF = 0.3              # mm the feathers stop before the chains' room: a cell beside it left films of 0.02 mm
ORDER_OF_WORK = (
    '1. Choose the four pearls FIRST. Cut both big seats, the collar\'s edge and the pegs to the pearls in hand: two baroque pearls are never alike.',
    '2. Cast, clean and polish. Cut a groove 0.1 deep in each drilling to face the one in its peg: the cement locks in both.',
    'The neck is hollow and opens into the big pearl\'s bed: wash the investment out of it there, then the polish and the enameller\'s '
    'acid, rinse and dry it warm, all BEFORE the pearl is set. The pearl then covers the mouth; the hollow behind it stays empty and '
    'is not filled with cement, which goes on the peg and in its groove only.',
    '3. Hang the metal parts: open the end links of both chains and the jump rings sideways, hook them in, close them, solder. '
    'The two folded middle links go in the same way. Every soldering is done before any enamel or pearl is near.',
    '4. Fire the enamel: bird, top mount and both eye cups. The cells are about 0.3 deep; the enameller says yes to them before casting.',
    '5. LAST, cold: the eyes into the head pearl, the head pearl and the big pearl on their pegs, each hanging pearl on its pin, all with '
    'two part cement. No heat and no ultrasonic bath after that. The big pearl stands 0.03 from the upright wall of its bed: when the cement is hard, lay '
    'the gold edge against it with a smooth burnisher, by hand, never with a hammer.',
    'No cut stone shows in the photo: none is set.')
LIGHT_WORK = ('Light version: the perch is a tube with two slots in its back, where the gold is plain. They let the investment out. The one '
              'behind the tail may be closed with a plate of the same gold before the enamel; the other stays open to drain.',)
CHAIN_MM = 1.0                  # the neck chain the top loop must take (not part of the order; trade's thin chain)


def _solid(meshes: list) -> m3d.Manifold:
    return m3d.Manifold.batch_boolean([seats.trimesh_to_manifold(m) for m in meshes], m3d.OpType.Add)


def _cast(metal: list, cuts: list, name: str) -> trimesh.Trimesh:
    """One casting: its parts fused, its cells taken out. Raises when it falls apart."""
    solid = _solid(metal) - (_solid(cuts) if cuts else m3d.Manifold())
    return seats.manifold_to_trimesh(solids.only_body(solid, name))


def build(photo: Path, light: bool = False) -> Piece:
    own_photo(photo, '2686x4000:0000008000c000c00120012001a0006001300120004000e000f00000008000000000010001000300024002c002400380'
                     '04c002c002000f000700000002000000')
    mount, _ = body.mount()
    low, top, eyes = perch.build(), hanging.build(), body.eye_parts()
    bird = _cast([mount, *low.metal], [], 'bird')
    cam, room = frame.camera(), body.chain_room(hanging.link_rooms())
    beside = body.chain_room(hanging.link_rooms(hanging.LINK_ROOM + FEATHERS_OFF))
    bird, enamel = feathers.cut(bird, cam, feathers.leaves(photo), spare=[*body.cell_spares(), beside])
    bird, enamel = feathers.left_gold(bird, enamel)
    bird, enamel = body.floored(bird, enamel, collar.above())
    bird = body.seat_pearls(_cast([bird], [seats.manifold_to_trimesh(collar.above()), *low.cuts, seats.manifold_to_trimesh(room)], 'bird with perch cells'))
    bird = body.hollow(bird, body.LIGHT_SHELL if light else body.CORE_SHELL)
    if light:
        bird = seats.manifold_to_trimesh(solids.only_body(seats.trimesh_to_manifold(bird) - perch.light_bore(), 'light bird'))
    cartouche = _cast(top.metal, top.cuts, 'cartouche')

    # the parts by name, each peg and drilling with its cement groove
    drop, bought = hanging.small_pearl(), dict(top.findings)
    named = {'bird': bird, 'cartouche': cartouche, 'eye_left': eyes.metal[0], 'eye_right': eyes.metal[1],
             'eight_1': bought['figure_eight_1'], 'eight_2': bought['figure_eight_2'],
             'pin_top': bought['pearl_pin'], 'pin_perch': dict(low.findings)['pearl_pin'],
             **{f'pearl_{n}': m for n, (_, m) in zip(body.WAYS, body.pearls(bird, eyes.cuts))},
             'pearl_top': drop.pearl, 'pearl_perch': dict(low.fills)['pearl']}
    keyed = holding.keys(body.eye_places(), drop)
    parts = holding.grooved({n: seats.trimesh_to_manifold(m) for n, m in named.items()}, keyed)
    cast = ['bird', 'cartouche', 'eye_left', 'eye_right']
    castings = [seats.manifold_to_trimesh(parts[n]) for n in cast]
    fills = [f for f in (*enamel, *low.fills, *top.fills, *eyes.fills) if f[0] != 'pearl']
    fills += [('pearl', seats.manifold_to_trimesh(s)) for n, s in parts.items() if n.startswith('pearl_')]
    findings = [(n, m) for n, m in top.findings if n.startswith(('jump_ring', 'chain'))]
    findings += [(n, seats.manifold_to_trimesh(parts[n])) for n in ('eight_1', 'eight_2', 'pin_top', 'pin_perch')]
    held = holding.assembly(parts, cast, hanging.chains(), keyed, frame.HEIGHT_MM)
    order = checklist.Order('pendant', '18k', 'yellow', bodies=len(castings), design='rehearsal_r2',
                            length_mm=GOLD_MM,
                            wall_mm=body.LIGHT_WALL,
                            hollow='neck and thighs behind the big pearl' + (', and the perch a tube' if light else ''),
                            bail=checklist.Bail(tuple(float(q) for q in frame.mm(*hanging.LOOP_C)), 'Z', CHAIN_MM))
    return Piece(metal=trimesh.util.concatenate(castings), stones=[], order=order, camera=cam, photo_stones=[],
                 findings=tuple(findings), fills=tuple(fills), assembly=held, castings=tuple(zip(cast, castings)),
                 remarks=(*ORDER_OF_WORK, *(LIGHT_WORK if light else ())))


def main(photo: str, out: str) -> None:
    out_dir, started = Path(out), time.time()
    piece = build(Path(photo))
    print(f'built in {time.time() - started:.0f} s', flush=True)
    rep = versions.two_versions(piece, out_dir)
    std = rep['standard']
    print(json.dumps({'castable': std['castable'], 'failing': std['failing'], 'weight': std['weight'],
                      'lightweight': rep['lightweight'] and rep['lightweight']['weight'],
                      'why_not': rep['lightweight_reason']}, indent=1), flush=True)
    print(f'signed off at {time.time() - started:.0f} s', flush=True)
    look.beside_photo(photo, piece, out_dir / 'pictures')[0].save(out_dir / 'beside.jpg')
    (out_dir / 'card.txt').write_text(judging.pack(photo, piece, out_dir / 'judge'), encoding='utf-8')
    print(f'pictures at {time.time() - started:.0f} s')


if __name__ == '__main__':
    main(*sys.argv[1:3])
