"""How the met446732 kada sits on a wrist: free to turn about the arm, where does it go (bench.hanging)?

    uv run python agent/pieces/met446732/worn.py      # from the repository's root; about 2 minutes and 4.5 GB
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import manifold3d as m3d

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

from bench import hanging
from bench.piece import Piece
from seats import trimesh_to_manifold

import build as kada

MIDDLE = (0.0, 0.0, 0.0)        # the middle of the opening: the frame's origin
ACROSS_MM = kada.INSIDE_MM / math.pi    # the opening across: the wrist holds the pivot this far off the metal at most


def worn(piece: Piece) -> hanging.Report:
    solids = [trimesh_to_manifold(mesh) for mesh in (piece.metal, *(pin for _, pin in piece.findings))]
    whole = m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)
    return hanging.hang([hanging.Free('kada', whole, MIDDLE, axes=('roll',), reach_mm=ACROSS_MM)])


if __name__ == '__main__':
    print(*worn(kada.build(None)).lines(), sep='\n')
