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
import feathers
import frame
import hanging
import perch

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
    bird, enamel = feathers.cut(bird, cam, feathers.leaves(photo), spare=[*body.cell_spares(), room])
    bird = body.seat_pearls(_cast([bird], [*low.cuts, seats.manifold_to_trimesh(room)], 'bird with perch cells'))
    if light:
        bird = seats.manifold_to_trimesh(solids.only_body(seats.trimesh_to_manifold(body.hollow(bird)) - perch.light_bore(), 'light bird'))
    cartouche = _cast(top.metal, top.cuts, 'cartouche')

    fills = [*enamel, *low.fills, *top.fills, *eyes.fills, *body.pearls(bird, eyes.cuts)]
    castings = [bird, cartouche, *eyes.metal]
    order = checklist.Order('pendant', '18k', 'yellow', bodies=len(castings), design='rehearsal_r2',
                            wall_mm=body.LIGHT_WALL if light else None,
                            hollow='neck and thighs behind the big pearl, and the perch a tube' if light else None,
                            bail=checklist.Bail(tuple(float(q) for q in frame.mm(*hanging.LOOP_C)), 'Z', CHAIN_MM))
    return Piece(metal=trimesh.util.concatenate(castings), stones=[], order=order, camera=cam, photo_stones=[],
                 findings=(*top.findings, *low.findings), fills=tuple(fills),
                 remarks=('Pearls (4) and enamel go in after casting: pearls are glued on their pegs, eyes glued into '
                          'the head pearl.', 'No cut stone shows in the photo: none is set.'))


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
