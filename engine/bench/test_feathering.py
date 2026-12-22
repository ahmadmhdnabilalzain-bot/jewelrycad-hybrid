"""Raised enamel leaves on a solid: one body, proud of the old skin, cells filled flush, spared places untouched."""
from __future__ import annotations

import numpy as np
import pytest
import repair
import trimesh

from bench import feathering
from bench.camera import facing

CAM = facing((400, 400), 0.05, (200, 200))                  # 20 px per mm, straight down Z
REGION = [(140, 140), (260, 140), (260, 260), (140, 260)]   # the middle 6 mm


def block() -> trimesh.Trimesh:
    return trimesh.creation.box((10, 10, 3))


def test_leaves_stand_proud_and_carry_flush_fills():
    leaves = feathering.rows(REGION, size_px=(24, 36), pitch_px=(28, 40))
    metal, fills = feathering.chase(block(), CAM, [('enamel_green', q) for q in leaves], rim_mm=.2)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    assert metal.bounds[1][2] == pytest.approx(1.5 + 0.18, abs=0.06)          # raised on the front
    assert len(fills) >= len(leaves)                                           # front and back cells
    solid = repair.to_manifold(metal)
    for _, mesh in fills:
        fill = repair.to_manifold(mesh)
        assert (fill ^ solid).volume() < 0.02 * fill.volume()


def test_spared_place_is_untouched():
    leaves = feathering.rows(REGION, size_px=(24, 36), pitch_px=(28, 40))
    front = repair.to_manifold(trimesh.creation.box((12, 12, 2)).apply_translation((0, 0, 1.5)))
    metal, _ = feathering.chase(block(), CAM, [('enamel_red', q) for q in leaves], spare=[front])
    assert metal.bounds[1][2] == pytest.approx(1.5, abs=0.01)


def test_holes_and_bad_input_are_refused():
    assert not feathering.rows(REGION, (24, 36), (28, 40), holes=[REGION])
    with pytest.raises(ValueError, match='no leaves'):
        feathering.chase(block(), CAM, [])
    assert np.ptp(feathering.leaf((0, 0), (10, 20)), 0) == pytest.approx((10, 20))
