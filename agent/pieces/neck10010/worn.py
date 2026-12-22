"""How neck10010 hangs: the key on its jump ring and chain (bench.hanging).

    uv run python agent/pieces/neck10010/worn.py photo.png      # from the repository's root; about 15 s and 1.6 GB
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2] / 'engine'), str(HERE)]

from bench import hanging
from bench.piece import Piece

import build as key


def worn(piece: Piece, rings_between: int = 1) -> hanging.Report:
    """rings_between=1 as ordered (one jump ring); 0 is the chain threaded through the loop itself."""
    ring, chain = (mesh for _, mesh in piece.findings)
    pendant = hanging.from_bail('pendant', piece.metal, piece.order.bail, rings_between)
    return hanging.hang([pendant], fixed={'jump ring': ring, 'chain': chain})


if __name__ == '__main__':
    print(*worn(key.build(Path(sys.argv[1]))).lines(), sep='\n')
