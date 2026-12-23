"""The checks that refuse a piece read the file the caster gets, not the mesh it was written from.

    uv run python engine/bench/test_sign_off_reads_file.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3d

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist  # noqa: E402


def signed(written) -> list[str]:
    """Sign off a block with a stone let into its top and a fill on it; `written`: what the export leaves in the file."""
    block = seats.manifold_to_trimesh(m3d.Manifold.cube([8, 8, 2], True))
    seat = m3d.Manifold.cylinder(1.6, 0.98, 0.98, 64).translate([0, 0, -0.4])
    claws = [m3d.Manifold.cylinder(0.8, 0.25, 0.25, 32).translate([x, y, 0.8]) for x, y in ((1.15, 0), (-1.15, 0), (0, 1.15), (0, -1.15))]
    metal = seats.manifold_to_trimesh(m3d.Manifold.batch_boolean([seats.trimesh_to_manifold(block) - seat, *claws], m3d.OpType.Add))
    stone = export.Stone('round', (2.0,), (0.0, 0.0, 1.0), setting='pave')
    fill = seats.manifold_to_trimesh(m3d.Manifold.cube([1, 1, 0.5], True).translate([3, 3, 1.25]))
    real = export.clean_for_stl
    export.clean_for_stl = lambda mesh, **_: (written(metal), {'rounds': 1, 'flips': 0, 'rods': 0})
    try:
        with tempfile.TemporaryDirectory() as d:
            return checklist.sign_off(metal, [stone], checklist.Order('pendant', length_mm=8), d, photo_stones=[],
                                      fills=[('onyx', fill)])['failing']
    finally:
        export.clean_for_stl = real


def test_stone_and_fill_are_judged_on_the_written_file():
    kept = signed(lambda metal: metal)
    assert not [f for f in kept if 'touches no metal' in f or f.startswith('stones:')], kept
    lost = signed(lambda metal: metal.copy().apply_translation([0, 0, -3]))  # the file's metal is not where it was built
    assert [f for f in lost if 'touches no metal' in f], lost
    assert [f for f in lost if f.startswith('stones:')], lost


if __name__ == '__main__':
    test_stone_and_fill_are_judged_on_the_written_file()
    print('test_sign_off_reads_file: OK')
