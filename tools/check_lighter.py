"""Does an already signed lighter version show that metal is gone? bench.shown_loss on the two written STL files.

    uv run python tools/check_lighter.py agent/pieces/<id>/build.py standard.stl lightweight.stl --photo photo.png
    uv run python tools/check_lighter.py piece.pickle standard.stl lightweight.stl            # the kept Piece, no new build

The piece gives the camera, the kind, how the castings lie in the photo, and what hides metal (enamel, opaque stones, bought
parts); the metal is the files'. A pair signed as left and right is two runs. Prints JSON without any place on the model, fit
for a public sign_off.json. Exit 0: nothing shows; 1: it shows, sign a new one with bench.versions.
A pickle runs code when it is opened: only one that your own session wrote.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from dataclasses import replace
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
from bench import shown_loss  # noqa: E402
from bench.piece import Piece  # noqa: E402


def load_piece(source: Path, photo: Path | None) -> Piece:
    if source.name != 'build.py':
        piece = pickle.loads(source.read_bytes())
    elif photo is None:
        raise ValueError(f'{source} builds from the photo: give --photo')
    else:
        from bench_exam import load_build
        piece = load_build(source.resolve().parent)(photo)
    if not isinstance(piece, Piece):
        raise TypeError(f'{source} gave {type(piece).__name__}, not bench.piece.Piece')
    return piece


def check(piece: Piece, standard: Path, lighter: Path) -> dict:
    """What each view sees gone in the lighter file; `shows` empty: nothing."""
    was, now = (replace(piece, metal=trimesh.load(f)) for f in (standard, lighter))
    return {'design': piece.order.design, 'depth_mm': shown_loss.DEPTH_MM, 'area_mm2': shown_loss.AREA_MM2,
            'views': ['photo'] * (piece.camera is not None) + list(shown_loss.views(piece.order)),
            'shows': [loss.report() for loss in shown_loss.find(was, now)]}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('piece', type=Path, help='build.py, or a Piece pickled by your own session')
    p.add_argument('standard', type=Path)
    p.add_argument('lighter', type=Path)
    p.add_argument('--photo', type=Path)
    a = p.parse_args(argv)
    found = check(load_piece(a.piece, a.photo), a.standard, a.lighter)
    print(json.dumps(found, indent=1))
    return 1 if found['shows'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
