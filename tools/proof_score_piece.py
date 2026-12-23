"""A built piece (bench.piece.Piece) as plain data, to hand it from the process that ran the agent's build.py to the one
that judges it (tools/proof_score.py): one JSON tree and arrays without pickle, so what is read back can run nothing.
Only the classes named here come back."""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'engine')]

import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

import export  # noqa: E402
import final_check  # noqa: E402
import seats  # noqa: E402
from bench.bail import Bail  # noqa: E402
from bench.camera import Camera  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad.bracelets import model  # noqa: E402

CLASSES = {c.__name__: c for c in (Order, Bail, Camera, export.Stone, final_check.ReadStones)}
CLASSES |= {'Piece': Piece, 'Assembly': model.Piece}


def _encode(value, arrays: list):
    def keep(array) -> int:
        arrays.append(np.asarray(array))
        return len(arrays) - 1
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return {'array': keep(value)}
    if isinstance(value, trimesh.Trimesh):
        colours = keep(value.visual.vertex_colors) if value.visual.kind == 'vertex' else None
        return {'mesh': [keep(value.vertices), keep(value.faces), colours]}
    if isinstance(value, m3d.Manifold):
        mesh = seats.manifold_to_trimesh(value)
        return {'solid': [keep(mesh.vertices), keep(mesh.faces)]}
    if isinstance(value, (list, tuple, set)):
        return {type(value).__name__: [_encode(v, arrays) for v in value]}
    if isinstance(value, dict):
        return {'dict': [[_encode(k, arrays), _encode(v, arrays)] for k, v in value.items()]}
    for name, cls in CLASSES.items():
        if type(value) is cls:
            fields = {f.name: _encode(getattr(value, f.name), arrays) for f in dataclasses.fields(value) if f.init}
            return {'object': [name, fields]}
    raise TypeError(f'the piece holds a {type(value).__name__}, which the scorer does not carry')


def _decode(node, arrays):
    if not isinstance(node, dict):
        return node
    (tag, body), = node.items()
    if tag == 'array':
        return arrays[str(body)]
    if tag == 'mesh':
        v, f, colours = body
        mesh = trimesh.Trimesh(arrays[str(v)], arrays[str(f)], process=False)
        if colours is not None:
            mesh.visual.vertex_colors = arrays[str(colours)]
        return mesh
    if tag == 'solid':
        v, f = body
        return seats.trimesh_to_manifold(trimesh.Trimesh(arrays[str(v)], arrays[str(f)], process=False))
    if tag in ('list', 'tuple', 'set'):
        return {'list': list, 'tuple': tuple, 'set': set}[tag](_decode(v, arrays) for v in body)
    if tag == 'dict':
        return {_decode(k, arrays): _decode(v, arrays) for k, v in body}
    name, fields = body
    return CLASSES[name](**{k: _decode(v, arrays) for k, v in fields.items()})


def save(piece: Piece, folder: Path) -> None:
    arrays: list = []
    tree = _encode(piece, arrays)
    np.savez(folder / 'piece.npz', **{str(i): a for i, a in enumerate(arrays)})
    (folder / 'piece.json').write_text(json.dumps(tree), encoding='utf-8')


def load(folder: Path) -> Piece:
    tree = json.loads((folder / 'piece.json').read_text(encoding='utf-8'))
    with np.load(folder / 'piece.npz', allow_pickle=False) as arrays:
        piece = _decode(tree, dict(arrays))
    if not isinstance(piece, Piece):
        raise TypeError('what build(photo) returned is not a bench.piece.Piece')
    return piece
