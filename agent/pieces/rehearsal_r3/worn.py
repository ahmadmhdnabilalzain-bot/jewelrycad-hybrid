"""How each earring of rehearsal_r3 hangs: on its post alone (bench.hanging), and in a lobe with a back on it (bench.lobe).

    uv run python agent/pieces/rehearsal_r3/worn.py      # from the repository's root; about 30 s and 2 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

from bench import hanging, lobe
from bench.piece import Piece
from seats import trimesh_to_manifold

import build as hoops

WEAR = hanging.Wear(up=(0, 1, 0), front=(0, 0, 1))     # the frame of build.py


NUT = lobe.Back('friction nut', 5.0, 3.0, 0.15)         # the usual one; thickness and grams of both are estimates
DISC = lobe.Back('support back', 10.0, 3.0, 0.5)        # the widest found on offer: a plain 10 mm friction back, 14k (ottofrei.com)


def post_root(post: trimesh.Trimesh, casting: trimesh.Trimesh) -> tuple:
    """The end of the post that is soldered to the casting: the earring turns about it in the ear."""
    points = post.vertices
    along = points @ np.linalg.svd(points - points.mean(0))[2][0]
    ends = [points[np.abs(along - end) < 1e-3].mean(0) for end in (along.min(), along.max())]
    return tuple(min(ends, key=lambda end: np.linalg.norm(end - casting.centroid)))


def pair(piece: Piece) -> list:
    castings = sorted(piece.metal.split(only_watertight=False), key=lambda m: m.centroid[0])
    return [(side, casting, post, np.array(post_root(post, casting)))
            for side, casting, (_, post) in zip(('left', 'right'), castings, piece.findings)]


def in_the_ear(piece: Piece, back: lobe.Back) -> list[lobe.Rest]:
    """Each earring at its worse turning point in a real lobe."""
    return [lobe.worst(casting, root, 2 * (post.centroid - root), back, WEAR) for _, casting, post, root in pair(piece)]


def worn(piece: Piece) -> hanging.Report:
    castings = sorted(piece.metal.split(only_watertight=False), key=lambda m: m.centroid[0])
    if len(castings) != 2:
        raise hanging.HangError(f'hanging.earrings: {len(castings)} castings, a pair has 2')
    parts = []
    for side, casting, (_, post) in zip(('left', 'right'), castings, piece.findings):
        solid = trimesh_to_manifold(casting) + trimesh_to_manifold(post)
        parts.append(hanging.Free(f'{side} earring', solid, post_root(post, casting)))
    return hanging.hang(parts, wear=WEAR)


if __name__ == '__main__':
    for light in (False, True):
        made = hoops.build(None, light=light)
        print('light' if light else 'standard', *worn(made).lines(), sep='\n')
        for back in (NUT, DISC):
            for rest in in_the_ear(made, back):
                print(f'{back.name}: {rest.line()}; lobe {rest.seat_mm:.1f} mm from the root, {rest.spare_mm:.1f} mm of post over')
