"""rehearsal_r6: a plume pendant with six pear drops, 64 mm, 18k white gold, cubic zirconia, from one photo.

    cd engine && python ../agent/pieces/rehearsal_r6/build.py photo.jpg out/ [quick]

out/ gets standard/ and lightweight/ (STL, 3DM, spec sheet, sign_off.json) and the pictures.
Castings: the plume with its bail, and six drops hung on jump rings after casting.
Modules: trace (what was read on the photo), solids (plates, beads, rings), stones (sizes, seats, beads).
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'engine')]
import seats
from bench import camera, checklist, judging, look, versions
from bench.bail import Bail
from bench.piece import Piece

import dome
import drops
import plume
import stones as setting
import trace as read

PHOTO_PX = (3116, 4000)
CHAIN_MM = 1.0
MERGE_MM = 0.003                            # faces that differ less than this are one
DUST_MM3 = 0.05                             # a boolean's zero-volume chips, all together
BACK_MM = {False: 0.0, True: 0.55}          # where the back of the plates lies: standard, lightweight


def _frame(stone) -> np.ndarray:
    z = np.array(stone.direction, float) / np.linalg.norm(stone.direction)
    x = np.array(stone.x_axis or (1.0, 0.0, 0.0), float)
    x -= z * float(x @ z)
    x /= np.linalg.norm(x)
    frame = np.eye(4)
    frame[:3, :3], frame[:3, 3] = np.column_stack([x, np.cross(z, x), z]), stone.position
    return frame


def casting(name: str, parts: list, cuts: list, fitted: list, after: list | tuple = (),
            shape=lambda body: body, place=lambda stone: stone) -> tuple[trimesh.Trimesh, list]:
    """One casting and its stones. parts and cuts are fused flat and then shaped; each seat is cut and its bead
    heads are added afterwards, moved rigidly to where its stone lies. Raises when it falls apart."""
    body = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    if cuts:
        body -= m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
    stones, seat_cuts, heads = [], [], list(after)
    for seat in fitted:
        stone = place(seat.stone)
        move = (_frame(stone) @ np.linalg.inv(_frame(seat.stone)))[:3]
        stones.append(stone)
        seat_cuts += [cut.transform(move) for cut in seat.cuts]
        heads += [head.transform(move) for head in seat.heads]
    solid = shape(body) - m3d.Manifold.batch_boolean(seat_cuts, m3d.OpType.Add)
    solid = m3d.Manifold.batch_boolean([solid, *heads], m3d.OpType.Add)
    bodies = sorted(solid.decompose(), key=lambda m: -m.volume())
    loose = [(round(b.volume(), 3), [round(float(v), 1) for v in b.bounding_box()[:3]]) for b in bodies[1:]]
    if sum(v for v, _ in loose) > DUST_MM3:
        raise ValueError(f'{name}: falls into {len(bodies)} bodies, loose (mm3, corner): {loose[:8]}')
    return seats.manifold_to_trimesh(bodies[0].simplify(MERGE_MM)), stones


def lens() -> camera.Camera:
    k = 1.0 / (3 * read.SCALE)
    return camera.facing(PHOTO_PX, k, (3 * read.MIDDLE[0], 3 * read.MIDDLE[1]))


def build(photo: Path, light: bool = False) -> Piece:
    back = BACK_MM[light]
    main = plume.plume(back)
    metal, stones = casting('plume', main.parts, main.cuts, main.seats, main.after, dome.solid, dome.stone)
    castings, findings = [metal], []
    for drop in drops.drops(back):
        lift = float(dome.height(*drop.eye))                # a drop hangs where its leaf tip is
        metal, hung = casting(drop.name, drop.parts, drop.cuts, drop.seats)
        castings.append(metal.apply_translation((0, 0, lift)))
        findings.append((f'jump ring {drop.name}', drop.ring.apply_translation((0, 0, lift))))
        stones += [replace(s, position=(*s.position[:2], s.position[2] + lift)) for s in hung]
    order = checklist.Order('pendant', '18k', 'white', bodies=len(castings),
                            design='rehearsal_r6_light' if light else 'rehearsal_r6',
                            bail=Bail(plume.loop_centre(), 'X', CHAIN_MM))
    remarks = ('Six drops hang on jump rings (18k white, wire 0.6 mm), closed and soldered after casting.',
               'All stones are cubic zirconia, set after casting: the beads are cast open and pushed over.')
    return Piece(metal=trimesh.util.concatenate(castings), stones=stones, order=order, camera=lens(),
                 photo_stones=checklist.read_stones(stones), findings=tuple(findings), remarks=remarks)


def main(photo: str, out: str, mode: str = 'full') -> None:
    out_dir, started = Path(out), time.time()
    piece = build(Path(photo))
    print(f'built in {time.time() - started:.0f} s, {len(piece.stones)} stones', flush=True)
    if mode == 'quick':
        return
    light = build(Path(photo), light=True)
    rep = versions.two_versions(piece, out_dir, lighter=replace(light, order=piece.order))
    std = rep['standard']
    print(json.dumps({'castable': std['castable'], 'failing': std['failing'], 'weight': std['weight'],
                      'lightweight': rep['lightweight'] and rep['lightweight']['weight'],
                      'why_not': rep['lightweight_reason']}, indent=1, default=str), flush=True)
    print(f'signed off at {time.time() - started:.0f} s', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:4])
