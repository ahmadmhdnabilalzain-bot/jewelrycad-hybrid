"""Raised enamel leaves on a solid: one body, proud of the old skin, cells filled flush, spared places untouched."""
from __future__ import annotations

import numpy as np
import repair
import trimesh

import export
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
    assert abs(metal.bounds[1][2] - (1.5 + 0.18)) < 0.06                       # raised on the front
    assert len(fills) >= len(leaves)                                           # front and back cells
    solid = repair.to_manifold(metal)
    for _, mesh in fills:
        fill = repair.to_manifold(mesh)
        assert (fill ^ solid).volume() < 0.02 * fill.volume()


def test_spared_place_is_untouched():
    leaves = feathering.rows(REGION, size_px=(24, 36), pitch_px=(28, 40))
    front = repair.to_manifold(trimesh.creation.box((12, 12, 2)).apply_translation((0, 0, 1.5)))
    metal, _ = feathering.chase(block(), CAM, [('enamel_red', q) for q in leaves], spare=[front])
    assert abs(metal.bounds[1][2] - 1.5) < 0.01


def test_holes_and_bad_input_are_refused():
    assert not feathering.rows(REGION, (24, 36), (28, 40), holes=[REGION])
    try:
        feathering.chase(block(), CAM, [])
    except ValueError as e:
        assert 'no leaves' in str(e), e
    else:
        raise AssertionError('a skin without leaves was not refused')
    assert np.allclose(np.ptp(feathering.leaf((0, 0), (10, 20)), 0), (10, 20))


def test_overlapping_leaves_lie_in_layers_without_pinches():
    leaves = [('enamel_green', q) for q in feathering.rows(REGION, size_px=(24, 36), pitch_px=(22, 24))]
    covered, cells = feathering.layered(leaves, rim_px=3)
    assert covered.area() > 0.9 * 100 * 100                       # overlaps add up, they do not cancel out
    metal, fills = feathering.chase(block(), CAM, leaves, rim_mm=.15)
    assert not len(export.pinch_edges(metal))
    solids = [repair.to_manifold(f) for _, f in fills]
    assert all((a ^ b).volume() < 1e-3 for i, a in enumerate(solids) for b in solids[i + 1:])


def test_a_curved_skin_takes_the_rows_without_pinches():
    ball = trimesh.creation.icosphere(subdivisions=5, radius=4)
    leaves = [('enamel_green', q) for q in feathering.rows(REGION, size_px=(24, 36), pitch_px=(22, 24))]
    metal, _ = feathering.chase(ball, CAM, leaves, rim_mm=.12)
    assert not len(export.pinch_edges(metal))


def test_a_spared_face_just_under_the_skin_buries_no_cell():
    leaves = [('enamel_green', q) for q in feathering.rows(REGION, size_px=(24, 36), pitch_px=(28, 40))]
    under = repair.to_manifold(trimesh.creation.box((12, 12, 2)).apply_translation((0, 0, 1.45 - 1.0)))  # to z 1.45
    metal, fills = feathering.chase(block(), CAM, leaves, spare=[under])
    solid = repair.to_manifold(metal)
    assert all((repair.to_manifold(f) ^ solid).volume() < 0.02 * f.volume for _, f in fills)


def test_a_roofed_cell_takes_no_enamel():
    open_cell = trimesh.creation.box((1, 1, .3)).apply_translation((3, 0, 1.66))     # just proud of the block
    buried = trimesh.creation.box((1, 1, .3))                                        # inside it
    kept = feathering._laid_open([('a', open_cell), ('b', buried)], repair.to_manifold(block()))
    assert [n for n, _ in kept] == ['a']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
