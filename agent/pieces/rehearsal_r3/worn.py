"""How each earring of rehearsal_r3 hangs on its post (bench.hanging). Friction back and lobe are not modelled.

    uv run python agent/pieces/rehearsal_r3/worn.py      # from the repository's root; about 30 s and 2 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

from bench import hanging
from bench.piece import Piece
from seats import trimesh_to_manifold

import build as hoops

WEAR = hanging.Wear(up=(0, 0, 1), front=(0, -1, 0))     # the frame of build.py


def post_root(post: trimesh.Trimesh, casting: trimesh.Trimesh) -> tuple:
    """The end of the post that is soldered to the casting: the earring turns about it in the ear."""
    points = post.vertices
    along = points @ np.linalg.svd(points - points.mean(0))[2][0]
    ends = [points[np.abs(along - end) < 1e-3].mean(0) for end in (along.min(), along.max())]
    return tuple(min(ends, key=lambda end: np.linalg.norm(end - casting.centroid)))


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
    print(*worn(hoops.build(None)).lines(), sep='\n')
