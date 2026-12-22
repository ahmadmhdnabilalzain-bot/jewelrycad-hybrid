"""Enamel cells from a photo's mask and rows of beads, on a ball whose size we know.

    uv run python engine/bench/test_photo_cells.py      # no Blender, no network; a few seconds
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export
import final_check
from bench import clay as C
from bench import photo_cells as P
from bench.camera import facing

STEP, R = 0.08, 4.0
CAM = facing((200, 200), 0.05, (100, 100))       # 20 px per mm, looking along -Z


def ball() -> C.Clay:
    return C._from_mesh(trimesh.creation.icosphere(5, R), STEP, None)


def at(clay: C.Clay, point) -> float:
    return float(clay.distance(np.atleast_2d(point))[0])


def mask(*boxes) -> np.ndarray:
    m = np.zeros((200, 200), bool)
    for x0, x1 in boxes:
        m[40:160, x0:x1] = True
    return m


def test_colour_masks_part_enamel_from_gold():
    rgb = np.full((60, 200, 3), (212, 170, 80), np.uint8)                       # gold
    patches = {'enamel_green': (10, (30, 140, 60)), 'enamel_red': (60, (170, 25, 35)),
               'enamel_blue': (110, (40, 80, 170))}
    for x, colour in patches.values():
        rgb[20:40, x:x + 20] = colour
    rgb[20:40, 160:180] = (170, 30, 25)                                         # a red on the far side of hue 0
    rgb[5, 190] = (170, 25, 35)                                                 # one stray pixel
    masks = P.colour_masks(rgb, P.ENAMEL_HUES)
    assert set(masks) == set(patches)
    for name, (x, _) in patches.items():
        assert masks[name][23:37, x + 3:x + 17].all(), name
        assert not masks[name][:, :x - 3].any(), f'{name}: gold or another colour taken'
    assert masks['enamel_red'][30, 170], 'the hue range wraps round 0'
    assert not masks['enamel_red'][:15].any(), 'a single pixel is no cell'
    within = np.zeros((60, 200), bool)
    within[:, :80] = True
    held = P.colour_masks(rgb, P.ENAMEL_HUES, within=within)
    assert held['enamel_red'][30, 70] and not held['enamel_red'][30, 170] and not held['enamel_blue'].any()


def test_walls_and_slivers():
    mm = P.signed_mm(mask((60, 80), (84, 104), (150, 153)), CAM, wall=0.45, least=0.35)
    row = mm[100] > 0
    assert not row[150:153].any(), 'a 0.15 mm sliver is dropped'
    left, right = np.flatnonzero(row[:82]).max(), 82 + np.flatnonzero(row[82:]).min()
    assert (right - left - 1) / CAM.px_per_mm >= 0.40, f'two cells 0.2 mm apart are eaten back to a wall: {(right - left) / 20} mm'
    assert row[65] and row[99]


def test_cells_are_flat_floored_and_filled():
    clay = ball()
    mm = P.signed_mm(mask((85, 115)), CAM)
    cut, fill = P.cut_cells(clay, CAM, mm, depth=0.5)
    top, back = np.array([0, 0, R - 0.25]), np.array([0, 0, -R + 0.25])
    for p in (top, back):                      # the stripe runs through: the far side gets it too
        assert at(clay, p) < 0 < at(cut, p), p
    assert at(cut, [0, 0, R - 0.7]) < 0, 'the floor is 0.5 deep'
    assert abs(at(cut, [2.0, 0, np.sqrt(R * R - 4)])) < 0.02, 'the skin beside the cell stays'
    assert fill.is_watertight
    removed = clay.mesh().volume - cut.mesh().volume
    assert abs(fill.volume / removed - 1) < 0.15, (fill.volume, removed)
    man = cut.mesh()
    assert man.is_watertight and man.body_count == 1
    kept, _ = P.cut_cells(clay, CAM, mm, depth=0.5, keep=lambda q: q[:, 2] > 0)
    assert at(kept, back) < 0, 'nothing is cut where keep says no'


def test_exact_cells_have_true_creases():
    clay = ball()
    mm = P.signed_mm(mask((85, 115)), CAM)
    body = clay.mesh()
    metal, fill = P.exact_cells(body, clay, CAM, mm, depth=0.5)
    assert metal.is_watertight and metal.body_count == 1 and fill.is_watertight
    for z in (R - 0.25, -R + 0.25):                              # the stripe runs through, 0.5 deep
        assert not metal.contains([[0, 0, z]])[0]
        assert metal.contains([[0, 0, z - np.sign(z) * 0.5]])[0]
    assert abs(fill.volume / (body.volume - metal.volume) - 1) < 0.01
    turn = np.degrees(metal.face_adjacency_angles)
    assert (turn > 60).sum() > 100, 'the border of a cell is a crease'
    between = (turn > 12) & (turn < 40)                          # what a rounded, grid-cut edge is made of
    assert between.mean() < 0.002, between.mean()
    spare = m3d.Manifold.cube((20, 20, 10), True).translate((0, 0, -5))
    kept, _ = P.exact_cells(body, clay, CAM, mm, depth=0.5, spare=(spare,))
    assert kept.contains([[0, 0, -R + 0.25]])[0] and not kept.contains([[0, 0, R - 0.25]])[0]


def test_a_web_left_by_a_cut_is_found():
    block = trimesh.creation.box((6, 6, 4))
    slot = trimesh.creation.box((1.0, 7, 1.0))
    slot.apply_translation((2.3, 0, 2.0))                        # leaves a 0.2 mm lip along the block's side
    lipped = trimesh.boolean.difference([block, slot])
    found, around = P.webs(block, lipped)
    assert found and all(c[0] > 2.6 and c[2] > 0.8 for c in found), found
    assert around.bounds[0][0] > 2.0 and around.bounds[0][2] > 0.5, 'only the metal round the lip is named'

    slot.apply_translation((-1.0, 0, 0))                         # the same slot well inside: nothing thin
    assert not P.webs(block, trimesh.boolean.difference([block, slot]))[0]


def test_thin_metal_is_not_cut():
    sheet = trimesh.creation.box((8, 8, 0.8))
    sheet.apply_translation((0, 0, 0.0))
    thick = trimesh.creation.box((2, 8, 3))
    thick.apply_translation((3, 0, 0))
    clay = C._from_mesh(trimesh.boolean.union([sheet, thick]), STEP, None)
    cut, _ = P.cut_cells(clay, CAM, P.signed_mm(mask((40, 170)), CAM), depth=0.5)
    assert at(cut, [-1.5, 0, 0.3]) < 0, 'a 0.8 mm sheet would be left 0.3 thick'
    assert at(cut, [3, 0, 1.3]) > 0, 'the 3 mm block beside it is cut'
    exact, _ = P.exact_cells(clay.mesh(), clay, CAM, P.signed_mm(mask((40, 170)), CAM), depth=0.5)
    assert exact.contains([[-1.5, 0, 0.3]])[0] and not exact.contains([[3, 0, 1.3]])[0], 'the same when cut exactly'


def test_beads_stand_on_the_skin():
    clay = ball()
    line = C.trace_line(clay, CAM, [(70, 100), (100, 100), (130, 100)])
    out = P.beads(clay, line, diameter=0.5, pitch=0.7)
    skin = R + 0.5 * 0.5 * (1 - 2 * P.BEAD_SINK)
    assert out.mesh().volume > clay.mesh().volume
    mid = line.points[np.searchsorted(line.at_mm, 0.25)]
    assert at(out, mid * (R + 0.2) / np.linalg.norm(mid)) < 0, skin
    gap = line.points[np.searchsorted(line.at_mm, 0.25 + 0.35)]
    assert at(out, gap * (R + 0.2) / np.linalg.norm(gap)) > 0, 'a row of beads, not a ridge'


def test_a_dome_read_off_the_photo():
    s = export.Stone('cabochon', (7.0,), (0, 0, 0), extra={'dome_mm': 4.4})
    assert abs(export.cabochon_mesh(s).bounds[1][2] - 4.4) < 1e-6
    plain = export.Stone('cabochon', (7.0,), (0, 0, 0))
    assert abs(export.cabochon_mesh(plain).bounds[1][2] - export.CABOCHON_DOME * 7.0) < 1e-6


def test_the_dome_comes_back_from_the_manifest():
    row = {'shape': 'cabochon', 'size_mm': [7.0], 'position': [0, 0, 0], 'direction': [0, 0, 1], 'setting': 'prong',
           'x_axis': None, 'material': None, 'dome_mm': 4.4}
    read = final_check.placements({'stone_placements': [row, {k: v for k, v in row.items() if k != 'dome_mm'}]})
    assert read[0].extra == {'dome_mm': 4.4} and read[1].extra == {}


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
