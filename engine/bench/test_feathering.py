"""Raised enamel leaves on a solid: one body, proud of the old skin, cells filled flush, spared places untouched."""
from __future__ import annotations

import detail_metrics
import manifold3d as m3d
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


def test_a_flank_takes_its_own_leaves_and_a_fair_skin_does_not_wave():
    """The parrot's neck: its sides stood bare, then carried ladders 0.03 mm deep that only a mirror finish showed."""
    wall = m3d.Manifold.cylinder(8, 3.0, 2.6, 180, True).rotate([90, 0, 0])
    wall = repair.from_manifold(wall)
    front = [(None, q) for q in feathering.rows(REGION, size_px=(24, 36), pitch_px=(22, 24))]
    middle = CAM.project(np.zeros((1, 3)))[0][0]
    side = np.array([[-200, middle[1] - 200], [200, middle[1] - 200], [200, middle[1] + 200], [-200, middle[1] + 200]])
    one = [side]                                                     # one broad leaf over the whole flank: all that is left to see is the wave
    waves = {}
    for fair in (1.0, 2.0):
        metal, _ = feathering.chase(wall, CAM, front, flank=one, fair=fair, grid=.06)
        bare, _ = feathering.chase(wall, CAM, front, grid=.06)
        cut = metal.section((0, 0, 1), (0, 0, 0))
        p = cut.vertices[(cut.vertices[:, 0] > 2) & (np.abs(cut.vertices[:, 1]) < 2)]
        p = p[np.argsort(p[:, 1])]
        y = np.arange(-1.9, 1.9, 0.01)
        x = np.interp(y, p[:, 1], p[:, 0])
        waves[fair] = np.ptp((x - np.convolve(x, np.ones(51) / 51, 'same'))[60:-60])         # what comes and goes within half a mm
        assert metal.volume > bare.volume + 1, 'the flank got no leaf'
    print('  wave on the flank', waves)
    assert waves[2.0] < 0.008 < waves[1.0] and waves[2.0] < waves[1.0] / 1.5, waves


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


def _way(outline: np.ndarray) -> np.ndarray:
    axis = outline[np.linalg.norm(outline - outline[0], axis=1).argmax()] - outline[0]
    return axis / np.linalg.norm(axis)


def test_leaves_turn_with_the_strokes_and_the_rows_spread_without_gaps():
    flow = feathering.flow_along([[(140, 140), (90, 260)], [(200, 140), (200, 260)], [(260, 140), (310, 260)]])
    fan = [(140, 140), (260, 140), (310, 260), (90, 260)]
    leaves = feathering.rows(fan, size_px=(13, 34), pitch_px=(12, 15), flow=flow)
    left, right = min(leaves, key=lambda q: q[:, 0].mean()), max(leaves, key=lambda q: q[:, 0].mean())
    assert _way(left)[0] < -0.25 and _way(right)[0] > 0.25
    covered, _ = feathering.layered([('enamel_green', q) for q in leaves], rim_px=3)
    ground = feathering._shape([(150, 160), (250, 160), (285, 245), (115, 245)])
    assert (covered ^ ground).area() > 0.95 * ground.area()


def test_walls_between_lapping_cells_keep_the_rim():
    rim, leaves = 3.6, feathering.rows(REGION, size_px=(19, 46), pitch_px=(18, 22))
    _, cells = feathering.layered([(f'cell {k}', q) for k, q in enumerate(leaves)], rim)
    shapes = [c for c in cells.values() if not c.is_empty()]
    assert len(shapes) > 0.7 * len(leaves)
    round_ = feathering.m3d.JoinType.Round
    assert all((a.offset(0.97 * rim, round_) ^ b).area() < 1e-6 for i, a in enumerate(shapes) for b in shapes[i + 1:])


def test_each_leaf_steps_down_onto_the_next_and_its_rim_stands_proud():
    lift = 0.4
    leaves = [('enamel_green', feathering.leaf((200, v), (30, 80))) for v in (170, 210)]
    metal, _ = feathering.chase(block(), CAM, leaves, lift=lift)

    def top(u: float, v: float) -> float:
        lens, way = CAM.rays(np.array([[u, v]]))
        return metal.ray.intersects_location(np.array([lens]), way)[0][:, 2].max()

    assert top(200, 206) - top(200, 214) > 0.3 * lift            # the upper tip over the lower leaf
    height = feathering._Relief(leaves[:1], lift, 3.6, CAM.px_per_mm)
    across = height.at(np.array([[u, 174.0] for u in (187.5, 193.0)]), np.ones(2))
    assert across[0] > across[1]                                 # rim over enamel


def test_a_leaf_without_material_is_chased_gold_and_the_back_takes_its_own_leaves():
    front = [(None, q) for q in feathering.rows(REGION, size_px=(24, 50), pitch_px=(22, 24))]
    back = [('enamel_blue', feathering.leaf((200, 200), (30, 50)))]
    metal, fills = feathering.chase(block(), CAM, front, back=back)
    assert [name for name, _ in fills] == ['enamel_blue'] and fills[0][1].bounds[1][2] < 0
    assert metal.bounds[1][2] > 1.6 and metal.bounds[0][2] < -1.6


def test_skin_seen_edge_on_takes_no_cell_and_walls_stand_square_on_a_flank():
    ball = trimesh.creation.icosphere(subdivisions=6, radius=4)
    wide = [(110, 110), (290, 110), (290, 290), (110, 290)]
    leaves = [('enamel_green', q) for q in feathering.rows(wide, size_px=(19, 46), pitch_px=(18, 22))]
    metal, fills = feathering.chase(ball, CAM, leaves)
    away = np.vstack([f.vertices for _, f in fills])
    facing_lens = np.abs(away[:, 2]) / np.linalg.norm(away, axis=1)
    assert fills and facing_lens.min() > feathering.LEAST_FACING - 0.08
    assert len(repair.to_manifold(metal).decompose()) == 1 and not len(export.pinch_edges(metal))
    assert detail_metrics.measure(metal)['turn_surface_deg'] <= detail_metrics.PRINTER['turn_deg']


def test_a_bare_tip_stays_gold_and_the_cell_stays_pointed():
    one = [('enamel_green', feathering.leaf((200, 200), (40, 100)))]              # its tip lies at v 250, z 1.5 in front
    low = lambda **kw: max(200 - 20 * f.bounds[0][1] for _, f in feathering.chase(block(), CAM, one, rim_mm=.2, **kw)[1])
    whole, short = low(), low(tip_share=0.3)
    assert 12 < whole - short < 36, (whole, short)                                # 30 px of 100, less what the points lose
    _, cells = feathering.layered(one, 4, tip_share=0.3)
    u0, v0, u1, v1 = cells['enamel_green'].bounds()
    middle, tip = (cells['enamel_green'] ^ feathering._shape(np.array([(0, v), (400, v), (400, v + 4), (0, v + 4)]))
                   for v in ((v0 + v1) / 2, v1 - 4))
    assert tip.area() < 0.7 * middle.area(), (tip.area(), middle.area())
    assert feathering.layered(one, 4)[1]['enamel_green'].area() > cells['enamel_green'].area()


def test_engraved_floors_carry_fine_lines_and_nothing_else_changes():
    """The barbs go down from the floor: the rims, the cells' outlines and the top of the enamel stay as they are."""
    leaves = [('enamel_green', feathering.leaf((200, 200), (60, 100)))]
    plain, [(_, a)] = feathering.chase(block(), CAM, leaves, depth=.4, back=[])
    cut, [(_, b)] = feathering.chase(block(), CAM, leaves, depth=.4, back=[], engraved=.08)
    assert cut.is_watertight and not len(export.pinch_edges(cut))
    assert abs(a.bounds[1] - b.bounds[1]).max() < .02 and abs(a.bounds[0][:2] - b.bounds[0][:2]).max() < .02
    assert .04 < a.bounds[0][2] - b.bounds[0][2] < .10                          # as deep as asked, a little rounded by the grid
    across = np.array([[x, 0, 5.0] for x in np.arange(-1.0, 1.0, .02)])      # the barbs run down the leaf, slightly outwards
    lines = []
    for metal in (plain, cut):
        hit, ray, _ = metal.ray.intersects_location(across, np.tile([0, 0, -1.0], (len(across), 1)), multiple_hits=False)
        z = hit[np.argsort(ray), 2]
        off = z - np.polyval(np.polyfit(np.abs(across[:, 0]), z, 2), np.abs(across[:, 0]))
        deep = np.sign(off[np.abs(off) > .01])                                 # 0.02 mm from crest to groove, or it is no line
        lines.append(int((np.diff(deep) > 0).sum()))
    assert lines[0] == 0 and lines[1] >= 5, lines

if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
