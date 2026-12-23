"""A flat field of rimmed cells for enamel or inlay, the cells traced on the photo.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_cells.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench import finish
from bench.part_library import cells


def round_(radius: float, x: float = 0.0, y: float = 0.0) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    return np.stack([x + radius * np.cos(a), y + radius * np.sin(a)], 1)


def petal(at: float, out: float, long: float, wide: float) -> np.ndarray:
    a = np.radians(at)
    p = round_(1.0) * (long / 2, wide / 2) + (out, 0)
    return p @ [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]


CASES = [(round_(3.0), [round_(2.3)], 0.3),
         (round_(8.0), [petal(k * 60, 4.6, 4.6, 2.8) for k in range(6)] + [round_(1.6)], 0.5),
         (round_(14.0), [round_(2.5, 6 * x, 6 * y) for x in (-1, 0, 1) for y in (-1, 0, 1)], 0.8)]


def test_each_cell_is_cut_and_its_fill_lies_in_it():
    for outline, cut, depth in CASES:
        metal, fills = cells.field(outline, cut, depth=depth, fill='enamel_blue')
        assert metal.is_watertight and len(metal.split()) == 1 and len(fills) == len(cut)
        assert not finish.fill_problems(metal, fills), finish.fill_problems(metal, fills)
        assert abs(np.ptp(metal.vertices[:, 2]) - depth - cells.FLOOR) < 1e-6 and metal.vertices[:, 2].max() < 1e-6 + depth + cells.FLOOR
        solid = repair.to_manifold(metal)
        flat = float(abs(solid.volume()))
        for (_, mesh), hole in zip(fills, cut):
            top = mesh.vertices[:, 2].max()
            assert abs(top - depth - cells.FLOOR) < 1e-6, top                    # level with the rim, to be polished
            assert (repair.to_manifold(mesh) ^ solid).volume() < 1e-3 * mesh.volume
        x, y = outline.max(0) - outline.min(0)
        assert flat < np.pi * x * y / 4 * (depth + cells.FLOOR)
        rep, _ = castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], rep['checks']


def test_outside_the_range_it_says_why():
    outline, two = round_(8.0), [round_(2.0, -2.5), round_(2.0, 2.5)]
    for words, call in (('depth', lambda: cells.field(outline, two, depth=1.2)),
                        ('rim', lambda: cells.field(outline, [round_(7.8)])),
                        ('wall', lambda: cells.field(outline, [round_(2.0, -2.1), round_(2.0, 2.1)])),
                        ('too narrow', lambda: cells.field(outline, [round_(.25)])),
                        ('crosses itself', lambda: cells.field(outline, [np.array([(0, 0), (2, 2), (2, 0), (0, 2.0)])])),
                        ('no cell', lambda: cells.field(outline, []))):
        try:
            call()
        except ValueError as e:
            assert words in str(e), str(e)
        else:
            raise AssertionError(f'accepted: {words}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
