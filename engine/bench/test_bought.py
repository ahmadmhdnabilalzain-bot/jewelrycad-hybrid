"""The sign-off checks every bought part against the metal by solids (finish.bought_problems).

    PYTHONPATH=engine .venv/bin/python -P engine/bench/test_bought.py

Planted faults from the parrot pendant: a mount that cut chips off its pearl passed the sign-off and got 3 of 3, and
a bought jump ring stood 0.52 mm3 inside the gold.
"""
import json
import sys
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats  # noqa: E402
from bench import checklist, finish, pearls  # noqa: E402


def mesh(solid) -> trimesh.Trimesh:
    return seats.manifold_to_trimesh(solid)


def plate(z_top: float = 0.0) -> m3d.Manifold:
    return m3d.Manifold.cube([16, 16, 2], True).translate([0, 0, z_top - 1])


def on_its_peg(gap=pearls.PLAY_MM):
    """(metal, pearl): a bought 8 mm pearl as it is meant to sit, in its cup on its peg."""
    p = pearls.drilled_pearl(8.0, at=(0, 0, 4.4), axis=(0, 0, 1))
    metal = plate() + pearls.cup(p) + seats.trimesh_to_manifold(p.peg)
    return metal, p


def said(metal, fills=(), findings=()) -> list[str]:
    return finish.bought_problems(mesh(metal), fills, findings)


def test_a_pearl_on_its_peg_in_its_cup_is_passed():
    metal, p = on_its_peg()
    assert said(metal, [('pearl', p.pearl)]) == []


def test_gold_that_cuts_into_a_pearl_is_refused_with_place_and_volume():
    metal, p = on_its_peg()
    prong = m3d.Manifold.cylinder(3.0, 0.4, 0.4, 48).translate([2.6, 0, -0.5])       # its top 1 mm in the pearl
    bite = (seats.trimesh_to_manifold(p.pearl) ^ prong).volume()
    assert 0 < bite / p.pearl.volume < finish.LAID_IN, 'the planted chip must be one that the fill check lets by'
    found = said(metal + prong, [('pearl', p.pearl)])
    assert len(found) == 1 and 'pearl' in found[0] and f'{bite:.3f} mm3' in found[0] and '[2.6,' in found[0], found


def test_a_pearl_trimmed_to_the_gold_is_refused_though_they_share_no_volume():
    """The old parrot: pearl = mesh - gold, largest piece kept. The bite is gone from the pearl, so nothing overlaps."""
    metal, p = on_its_peg()
    metal = metal + m3d.Manifold.cylinder(3.0, 0.8, 0.8, 48).translate([2.4, 0, -0.5])
    trimmed = max((seats.trimesh_to_manifold(p.pearl) - metal).decompose(), key=lambda m: m.volume())
    assert (trimmed ^ metal).volume() < 1e-6
    found = said(metal, [('pearl', mesh(trimmed))])
    assert len(found) == 1 and 'cut' in found[0] and 'mm2' in found[0] and 'at [' in found[0], found


def jump_ring(x: float = 0.0) -> m3d.Manifold:
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(0.3, 48).translate([1.2, 0]), 96)
    return ring.rotate([90, 0, 0]).translate([x, 0, 0])                              # the ring stands in the XZ plane


def lug(hole_r: float) -> m3d.Manifold:
    """A thin block with a hole through it for the ring's wire, which runs along X at x = 0, z = -1.2."""
    body = m3d.Manifold.cube([0.8, 1.6, 1.6], True).translate([0, 0, -1.2])
    hole = m3d.Manifold.cylinder(2.0, hole_r, hole_r, 48, True).rotate([0, 90, 0]).translate([0, 0, -1.2])
    return body - hole


def test_a_jump_ring_through_its_hole_is_passed_and_one_through_the_gold_is_refused():
    ring = [('jump ring', mesh(jump_ring()))]
    assert said(lug(0.45), findings=ring) == []
    found = said(m3d.Manifold.cube([0.8, 1.6, 1.6], True).translate([0, 0, -1.2]), findings=ring)
    assert len(found) == 1 and 'jump ring' in found[0] and 'mm3' in found[0] and '-1.' in found[0], found
    assert 'cut its recess/hole in the metal or move it' in found[0], found


def test_a_part_that_only_rests_on_the_gold_is_passed():
    pin = m3d.Manifold.cylinder(4.0, 0.5, 0.5, 48).translate([0, 0, 0])              # stands flat on the plate
    assert said(plate(), findings=[('post', mesh(pin))]) == []


def test_a_bought_part_that_is_no_solid_is_refused_by_name():
    open_ball = trimesh.creation.icosphere(2, 2.0)
    open_ball.update_faces(np.arange(len(open_ball.faces)) > 3)
    found = said(plate(), findings=[('clasp', open_ball)])
    assert len(found) == 1 and 'clasp' in found[0] and 'no closed solid' in found[0], found


def test_the_sign_off_refuses_a_bought_part_that_stands_in_the_gold():
    band = trimesh.creation.annulus(r_min=8.675, r_max=9.9, height=2.5, sections=192)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    stud = trimesh.creation.cylinder(radius=0.5, height=3.0, sections=48).apply_translation((0, 0, 9.9))
    with tempfile.TemporaryDirectory() as t:
        rep = checklist.sign_off(band, [], checklist.Order('ring', '18k', inner_diameter_mm=17.35, design='band'),
                                 Path(t) / 'out', photo_stones=[], findings=[('stud', stud)])
    assert not rep['castable'] and any(line.startswith('bought part stud:') for line in rep['failing']), rep['failing']
    json.dumps(rep['failing'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
