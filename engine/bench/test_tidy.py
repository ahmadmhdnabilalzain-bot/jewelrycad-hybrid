"""Clay cleanup: fins, slits and freed lumps, on blocks whose size we know.

    uv run python engine/bench/test_tidy.py      # no Blender, no network; a few seconds
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clay as C
from bench import tidy as T

STEP = 0.08


def box(size, x) -> trimesh.Trimesh:
    m = trimesh.creation.box(size)
    m.apply_translation((x, 0, 0))
    return m


def at(clay: C.Clay, point) -> float:
    return float(clay.distance(np.atleast_2d(point))[0])


def test_fins_and_slots_go_and_the_rest_stays():
    blocks = [box((3, 4, 2), 0), box((3, 4, 2), 3.12)]                  # a 0.12 slot between two blocks
    fin = box((0.16, 4, 3.5), -1.0)                                     # and a fin standing on the first
    clay = C._from_mesh(trimesh.boolean.union([*blocks, fin]), STEP, None)
    assert at(clay, (-1.0, 0, 1.5)) < 0 and at(clay, (1.56, 0, 0)) > 0, 'the fin and the slot are there'
    out = T.no_slivers(clay, wall=0.3, slot=0.3)
    assert at(out, (-1.0, 0, 1.5)) > 0, 'a 0.16 fin is taken off'
    assert at(out, (1.56, 0, 0)) < 0, 'a 0.12 slot is filled'
    assert abs(at(out, (0.3, 0, 1.0))) < 0.03 and abs(at(out, (-1.5, 0, 0))) < 0.03, 'the block keeps its faces'
    xyz = clay.lo + np.stack(np.indices(clay.field.shape), -1) * STEP
    face = (np.abs(xyz[..., 0] + 1.5) < 0.2) & (np.abs(xyz[..., 1]) < 1.5) & (np.abs(xyz[..., 2]) < 0.6)
    assert np.array_equal(out.field[face], clay.field[face]), 'on a flat face with nothing to tidy, nothing moves'


def test_a_freed_lump_goes_and_is_told_and_a_big_part_stays():
    parts = [box((4, 4, 4), 0), box((1, 1, 1), 4), box((3, 3, 3), 8)]     # the body, a 1 mm3 crumb, a 27 mm3 part
    clay = C._from_mesh(trimesh.util.concatenate(parts), STEP, None)
    out, gone = T.clear_loose(clay, under_mm3=5.0)
    assert len(gone) == 1 and abs(gone[0][0] - 1.0) < 0.3 and np.allclose(gone[0][1], (4, 0, 0), atol=0.1)
    assert at(out, (4, 0, 0)) > 0 and at(out, (8, 0, 0)) < 0 and at(out, (0, 0, 0)) < 0


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
