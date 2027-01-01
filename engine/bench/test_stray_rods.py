"""Stray rods (bench.stray_rods): what the export's cleaning lays where two surfaces only just touch.

    cd engine/bench && ../../.venv/bin/python -P test_stray_rods.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import manifold3d as m3
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
from bench import stray_rods  # noqa: E402


def mesh(man) -> trimesh.Trimesh:
    out = man.to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


def box(size, at=(0.0, 0.0, 0.0)):
    return m3.Manifold.cube(size, True).translate(at)


def plate():
    return box((4.0, 3.0, 1.0), (0, -1.5, -0.5))                  # its face is z = 0, one edge along x at y = 0


def diamond(sunk=0.0):
    """A square wire along x that only just touches the plate, edge on edge (sunk 0), or is in it."""
    return box((4.0, 0.4, 0.4), (0, 0.2 - sunk, 0.2 - sunk))


def backed(man, z=-1.0):
    """The same on a wider sheet behind, so that what stands out at the ends is still inside the front outline."""
    return man + box((6.0, 5.0, 0.4), (0, 0, z))


def cylinders(sunk=0.0):
    """Two wires side by side along x, touching in a line."""
    one = m3.Manifold.cylinder(4.0, 0.5, 0.5, 32).rotate((0, 90, 0)).translate((-2.0, 0, 0))
    return one.translate((0, -0.5 + sunk / 2, 0)) + one.translate((0, 0.5 - sunk / 2, 0))


def cleaned(man):
    before = mesh(man)
    after, rep = export.clean_for_stl(before)
    return before, after, rep


class Stone:                                                        # as much of export.Stone as the seat test reads
    def __init__(self, at, size=2.0):
        self.name, self.shape, self.material, self.setting = 'centre', 'cabochon', 'onyx', 'bezel'
        self.position, self.direction, self.x_axis = at, (0.0, 0.0, 1.0), None
        self.size_mm, self.dims, self.extra = (size, size), (size, size), {}


# ---------------------------------------------------------------- the cleaning says what it added

def test_the_cleaning_reports_every_rod_and_ball_by_place_and_size():
    _, _, rep = cleaned(backed(plate() + diamond()))
    assert rep['rods'] >= 1 and len(rep['placed']) == rep['rods'], rep
    for p in rep['placed']:
        assert p['r'] >= export.PINCH_ROD_R and len(p['a']) == 3 and len(p['b']) == 3 and p['cut'] is False, p


def test_a_healthy_twin_sunk_into_the_other_needs_no_rod_and_says_nothing():
    for man in (plate() + diamond(sunk=0.05), cylinders(sunk=0.05)):
        before, after, rep = cleaned(man)
        assert rep['placed'] == [], rep
        assert stray_rods.judge(before, after, rep['placed']) == ([], [], [])


# ---------------------------------------------------------------- planted faults

def test_a_wire_resting_on_its_edge_grows_pegs_that_are_told_with_their_place():
    before, after, rep = cleaned(backed(plate() + diamond()))
    found = stray_rods.measure(before, after, rep['placed'])
    assert found and max(f['proud'] for f in found) > 0.05, found
    failing, remarks, _ = stray_rods.judge(before, after, rep['placed'])
    assert failing == [] and len(remarks) == 1, (failing, remarks)
    assert 'sink into each other by 0.05 mm' in remarks[0] and 'mm proud at [' in remarks[0], remarks


def test_the_same_pegs_past_the_end_of_the_piece_break_its_outline():
    before, after, rep = cleaned(plate() + diamond())
    failing, _, _ = stray_rods.judge(before, after, rep['placed'])
    assert len(failing) == 1 and 'outline' in failing[0], failing


def test_two_cylinders_touching_in_a_line_are_told():
    before, after, rep = cleaned(backed(cylinders(), -0.6))
    assert rep['placed'], 'the planted fault made no rod'
    failing, remarks, _ = stray_rods.judge(before, after, rep['placed'])
    assert failing or remarks, stray_rods.measure(before, after, rep['placed'])


def test_the_worst_place_is_told_first():
    found = [{'at': [0, 0, 0], 'proud': 0.05, 'size': 0.12, 'cut': False, 'points': np.zeros((1, 3))},
             {'at': [1, 0, 0], 'proud': 0.11, 'size': 0.12, 'cut': False, 'points': np.zeros((1, 3))}]
    line = stray_rods.remark(found)
    assert line.index('0.11') < line.index('0.05'), line


def test_a_rod_inside_the_metal_is_only_counted():
    before = mesh(plate())
    placed = [{'a': [-1.0, 0, -0.5], 'b': [1.0, 0, -0.5], 'r': 0.12, 'cut': False}]
    failing, remarks, notes = stray_rods.judge(before, before, placed)
    assert (failing, remarks) == ([], []) and len(notes) == 1 and '1 ' in notes[0], notes


def test_a_rod_across_a_stones_seat_is_refused():
    before, after, rep = cleaned(backed(plate() + diamond()))
    failing, _, _ = stray_rods.judge(before, after, rep['placed'], stones=[Stone((0.0, 0.0, 0.0))])
    assert len(failing) == 1 and 'seat' in failing[0], failing
    failing, _, _ = stray_rods.judge(before, after, rep['placed'], stones=[Stone((0.0, 2.5, 0.0), 1.0)])
    assert failing == [], failing                                   # the same pegs, clear of the stone


def test_a_peg_on_a_bought_pin_or_wire_is_refused():
    before, after, rep = cleaned(backed(plate() + diamond()))
    pin = mesh(m3.Manifold.cylinder(4.0, 0.4, 0.4, 24).rotate((0, 90, 0)).translate((-2.0, 0, 0.3)))
    failing, _, _ = stray_rods.judge(before, after, rep['placed'], fitted=[pin])
    assert len(failing) == 1 and 'fitted part' in failing[0], failing


def test_a_peg_by_a_hinge_or_a_pins_catch_is_refused():
    before, after, rep = cleaned(backed(plate() + diamond()))
    near = [('on a hinge', (-30.0, 0.0, 0.8), (30.0, 0.0, 0.8), 1.5)]
    failing, remarks, _ = stray_rods.judge(before, after, rep['placed'], near=near)
    assert len(failing) == 1 and 'on a hinge' in failing[0] and remarks == [], (failing, remarks)
    far = [('on a hinge', (-30.0, 0.0, 9.0), (30.0, 0.0, 9.0), 1.5)]
    assert stray_rods.judge(before, after, rep['placed'], near=far)[0] == []


def test_a_peg_that_breaks_the_outline_or_stands_in_an_opening_is_refused():
    frame = box((8.0, 6.0, 1.0), (0, 0, -0.5)) - box((4.0, 3.0, 3.0))
    before = mesh(frame)
    # a rod along the opening's edge stands into the opening; one along the outer edge breaks the outline
    for a, b in (([-1.0, 1.5, -0.5], [1.0, 1.5, -0.5]), ([-1.0, 3.0, -0.5], [1.0, 3.0, -0.5])):
        rod = m3.Manifold.cylinder(2.0, 0.12, 0.12, 12).rotate((0, 90, 0)).translate((a[0], a[1], a[2]))
        after = mesh(frame + rod)
        failing, _, _ = stray_rods.judge(before, after, [{'a': a, 'b': b, 'r': 0.12, 'cut': False}])
        assert len(failing) == 1 and 'outline' in failing[0], (a, failing)


# ---------------------------------------------------------------- the sign-off

def signed(man, stones=()):
    from bench import checklist
    with tempfile.TemporaryDirectory() as tmp:
        rep = checklist.sign_off(mesh(man), list(stones), checklist.Order('pendant'), Path(tmp) / 'out', photo_stones=[])
        sheet = checklist._sheet_text(rep['files']['pdf'])
    return rep, ' '.join(sheet.split())


def pegs(lines):
    return [x for x in lines if x.startswith('stray pegs')]


def test_the_sign_off_tells_stray_pegs_in_its_remarks_and_on_the_sheet():
    rep, sheet = signed(backed(plate() + diamond()))
    assert len(pegs(rep['remarks'])) == 1 and not pegs(rep['failing']), (rep['remarks'], rep['failing'])
    assert 'stray pegs' in sheet, sheet[-600:]


def test_the_sign_off_refuses_pegs_that_break_the_outline():
    rep, _ = signed(plate() + diamond())
    assert len(pegs(rep['failing'])) == 1 and rep['castable'] is False, rep['failing']


def test_the_sign_off_of_the_sunk_twin_says_nothing_of_pegs():
    rep, sheet = signed(backed(plate() + diamond(sunk=0.05)))
    assert not pegs(rep['failing'] + rep['remarks'] + rep['notes']) and 'stray pegs' not in sheet, rep


def test_the_places_that_work_are_the_hinges_and_the_pins_joint_and_catch():
    from types import SimpleNamespace as NS

    from bench import checklist
    hinge = NS(motion=NS(origin=(1.0, 2.0, 3.0), axis=(0.0, 0.0, 2.0)))
    near = checklist.working_places(NS(pin=None), NS(hinges=[hinge]))
    assert [n for n, *_ in near] == ['on a hinge'] and np.allclose(near[0][2], (1, 2, 33)), near
    pin = NS(at=(0.0, -5.0, -1.0), length=10.0, up=(0.0, 1.0, 0.0))
    near = checklist.working_places(NS(pin=pin), None)
    assert [n for n, *_ in near] == ['at the pin\'s joint', 'at the pin\'s catch'], near
    assert np.allclose(near[1][1], (0, 5, -1)), near


def test_the_distance_to_the_surface_is_the_one_of_a_search_over_every_triangle():
    """The light hinged bangle: 130,000 points against 8,000 triangles each took the sign-off 13 minutes."""
    ball = trimesh.creation.icosphere(subdivisions=3, radius=2.0)
    rod = trimesh.creation.cylinder(0.01, 6.0, sections=5)                     # long slivers
    tris = np.vstack([ball.triangles, rod.triangles, [[[1, 1, 1], [1, 1, 1], [2, 2, 2]]]])
    points = np.random.default_rng(0).uniform(-3, 3, (400, 3))
    every = [np.linalg.norm(trimesh.triangles.closest_point(tris[:-1], np.repeat([p], len(tris) - 1, 0)) - p, axis=1).min()
             for p in points]
    assert np.allclose(stray_rods._off_surface(points, tris), every, atol=1e-6)
    assert np.isinf(stray_rods._off_surface(points[:2], tris[:0])).all()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
