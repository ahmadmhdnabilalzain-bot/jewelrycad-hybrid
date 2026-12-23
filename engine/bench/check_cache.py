"""Finished sign-off checks, kept beside the output so that a sign-off that was stopped, or run again on the same piece,
does not pay for them twice (PC-11: 8 to 9 minutes for a large piece).

    kept = Kept(out_dir.with_name(out_dir.name + '.checks'))
    cast, field = kept('analysis', (mesh, kind, karat), lambda: castability.analyse(...))

An answer is found again only under the hash of everything it was made from: the solid and the order to the last bit
(`key`), and the code and data of the checks as they were when this process started (`CODE`). A thing that cannot be told
apart raises; files a step wrote must still be as it left them, or the step runs again. Delete the folder to start afresh.
"""
from __future__ import annotations

import dataclasses
import hashlib
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
CHECKED_BY = ('engine', 'knowledge', 'tools')       # every file of these but tests, plus the pinned libraries


def code_digest() -> str:
    h = hashlib.sha256(sys.version.encode())
    files = [ROOT / 'uv.lock']
    for top in CHECKED_BY:
        files += [p for p in sorted((ROOT / top).rglob('*'))
                  if p.is_file() and not p.name.startswith('test_') and p.suffix != '.pyc'
                  and not {'__pycache__', 'testdata'} & set(p.parts)]
    for p in files:
        data = p.read_bytes()
        h.update(f'{p.relative_to(ROOT)}\0{len(data)}\0'.encode())
        h.update(data)
    return h.hexdigest()


CODE = code_digest()        # at import, with the modules: an edit during the run belongs to the next one


def _feed(h, value) -> None:
    """Type and content, unambiguously: every part states its kind and length."""
    def say(kind: str, data: bytes = b'') -> None:
        h.update(f'{kind}:{len(data)}:'.encode())
        h.update(data)
    if value is None or isinstance(value, (bool, int, float, str, np.generic)):
        say(type(value).__name__, repr(value).encode())
    elif isinstance(value, bytes):
        say('bytes', value)
    elif isinstance(value, Path):
        say('path', str(value).encode())
    elif isinstance(value, np.ndarray) and value.dtype != object:
        say(f'array {value.dtype.str} {value.shape}', np.ascontiguousarray(value).tobytes())
    elif isinstance(value, trimesh.Trimesh):
        say('mesh')
        _feed(h, np.asarray(value.vertices))
        _feed(h, np.asarray(value.faces))
    elif hasattr(value, 'to_mesh') and hasattr(value, 'num_tri'):          # a manifold3d solid
        mesh = value.to_mesh()
        say('solid')
        _feed(h, np.asarray(mesh.vert_properties))
        _feed(h, np.asarray(mesh.tri_verts))
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        say(f'{type(value).__name__} {len(dataclasses.fields(value))}')
        for f in dataclasses.fields(value):
            _feed(h, f.name)
            _feed(h, getattr(value, f.name))
    elif isinstance(value, (tuple, list)):
        say(f'{type(value).__name__} {len(value)}')
        for v in value:
            _feed(h, v)
    elif isinstance(value, dict):
        say(f'dict {len(value)}')
        for k in sorted(value, key=repr):
            _feed(h, k)
            _feed(h, value[k])
    elif isinstance(value, (set, frozenset)):
        say(f'set {len(value)}')
        for d in sorted(key(v) for v in value):
            say('item', d.encode())
    else:
        raise TypeError(f'check_cache: a {type(value).__name__} cannot be told from another one; teach _feed about it')


def key(*values) -> str:
    h = hashlib.sha256()
    _feed(h, values)
    return h.hexdigest()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Kept:
    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def __call__(self, step: str, inputs: tuple, compute, wrote=lambda result: ()):
        """compute(), or the answer it gave before for these inputs. wrote(result): the files the step left behind."""
        entry = self.folder / f'{step}-{key(CODE, step, inputs)}.pkl'
        if entry.exists():
            result, files = pickle.loads(entry.read_bytes())       # written below, by us
            if all(p.is_file() and _sha(p) == sha for p, sha in files.items()):
                print(f'sign-off: {step} kept from an earlier run of this very piece and code')
                return result
        began = time.monotonic()
        result = compute()
        print(f'sign-off: {step} took {time.monotonic() - began:.1f} s')
        self.folder.mkdir(parents=True, exist_ok=True)
        part = entry.with_suffix(f'.{os.getpid()}.part')
        part.write_bytes(pickle.dumps((result, {Path(p): _sha(Path(p)) for p in wrote(result)})))
        part.replace(entry)                                        # whole or not at all, also when killed here
        return result
