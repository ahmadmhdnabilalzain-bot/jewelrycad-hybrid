"""The kada of agent/pieces/met446732 with one change: the form under the chasing is the fitted cage of head.py, not the
hand-written rough head. Folds, hollowing, hoop, hinge and clasp are the old build's, so what differs is the base form.

    cd engine && python -m bench.quick_check ../analysis/cage_proof/bangle/build.py <any photo>
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'engine')]
import head
from bench import cage

# the old piece's script is a build.py too: loaded by path under its own name
_spec = importlib.util.spec_from_file_location('met446732_build', ROOT / 'agent/pieces/met446732/build.py')
old = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = old
_spec.loader.exec_module(old)


def cage_head() -> trimesh.Trimesh:
    fitted, report = cage.fit(head.start(), head.views(), within=head.WITHIN)
    print(report)
    m = fitted.solid(step=.2).to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)


old.rough_head = cage_head


def build(photo: Path, light: bool = False):
    return old.build(photo, old.LIGHT if light else old.STANDARD)
