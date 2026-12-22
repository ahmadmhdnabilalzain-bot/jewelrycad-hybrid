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
from bench import checklist, judging, look, versions
from bench.piece import Piece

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
    parts = sorted(solid.decompose(), key=lambda m: -m.volume())
    loose = [round(p.volume(), 3) for p in parts[1:]]
    if sum(loose) > 0.05:
        raise ValueError(f'{name}: falls into {len(parts)} bodies, loose volumes {loose} mm3')
    return seats.manifold_to_trimesh(parts[0])


def build(photo: Path) -> Piece:
    mount, _ = body.mount()
    low, top, eyes = perch.build(), hanging.build(), body.eye_parts()
    bird = _cast([mount, *low.metal], [], 'bird')
    cam = frame.camera()
    regions = [(body.NECK_OUTLINE, ()), (body.GOLD_OUTLINE, (body.PEARL_RIM, body.NECK_OUTLINE)),
               (perch.TAIL_OUTLINE_PX, (body.GOLD_OUTLINE,))]
    spare = [*body.cell_spares(), feathers.below(1655, -0.6)]
    bird, enamel = feathers.cut(bird, cam, feathers.leaves(photo, regions), spare=spare)
    bird = _cast([bird], low.cuts, 'bird with perch cells')
    cartouche = _cast(top.metal, top.cuts, 'cartouche')

    fills = [*enamel, *low.fills, *top.fills, *eyes.fills, *body.pearls(bird, eyes.metal)]
    castings = [bird, cartouche, *eyes.metal]
    order = checklist.Order('pendant', '18k', 'yellow', bodies=len(castings), design='rehearsal_r2',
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
