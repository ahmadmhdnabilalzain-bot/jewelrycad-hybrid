"""Metal that stands free and is under the printer's feature both ways across fails, however small; an edge, a strand
touching its neighbour and a hair lying on a surface do not. Run: uv run python test_hair_wire.py (from engine/)."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import castability
import lattice
import seats

PLATE = m3d.Manifold.cube([8, 8, 1.5], True)                    # its top face at z = 0.75


def thickness(part: m3d.Manifold) -> dict:
    metal = seats.manifold_to_trimesh(PLATE + part)
    return castability.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)[0]['checks']['thickness']


def post(d: float, length: float) -> m3d.Manifold:
    return m3d.Manifold.cylinder(length + .1, d / 2, d / 2, 48).translate((0, 0, .65))


def free(got: dict) -> bool:
    return any('standing free' in r for r in got['reasons'])


def test_a_free_wire_fails_however_short():
    for d in (.08, .12):
        for length in (.5, 1.0, 3.0):
            got = thickness(post(d, length))
            assert got['verdict'] == 'fail' and free(got), (d, length, got['verdict'], got['reasons'])


def test_a_wire_held_at_both_ends_fails():
    posts = m3d.Manifold.cube([1, 1, 2], True).translate((-2, 0, 1.6)) + m3d.Manifold.cube([1, 1, 2], True).translate((2, 0, 1.6))
    wire = m3d.Manifold.cylinder(3.2, .06, .06, 48, True).rotate((0, 90, 0)).translate((0, 0, 2.0))
    got = thickness(posts + wire)
    assert got['verdict'] == 'fail' and free(got), got['reasons']


def test_a_free_claw_tip_fails():
    tip = post(.1, .6) + m3d.Manifold.sphere(.05, 48).translate((0, 0, 1.35))
    got = thickness(tip)
    assert got['verdict'] == 'fail' and free(got), got['reasons']


def test_short_wires_the_rule_was_not_tuned_on():
    import trimesh
    loop = seats.trimesh_to_manifold(trimesh.creation.torus(1.0, .06, major_sections=160, minor_sections=48))
    side = m3d.Manifold.cylinder(.7, .06, .06, 48).rotate((0, 90, 0)).translate((3.8, 0, 0))     # out of the edge
    for name, part in (('0.10x0.4', post(.1, .4)), ('0.14x0.6', post(.14, .6)),
                       ('loop of 0.12', loop.rotate((90, 0, 0)).translate((0, 0, 1.7))), ('side 0.12x0.5', side)):
        got = thickness(part)
        assert got['verdict'] == 'fail' and free(got), (name, got['reasons'])


def test_a_hair_along_a_surface_a_blade_edge_and_rope_do_not_stand_free():
    lying = m3d.Manifold.cylinder(4, .05, .05, 48, True).rotate((0, 90, 0)).translate((0, 0, .77))
    blade = m3d.Manifold.extrude(m3d.CrossSection([[(0, 0), (1.2, 0), (0, .5)]]), 4).rotate((90, 0, 0)).translate((-.6, 2, .7))
    line = np.c_[np.linspace(-3, 3, 60), np.zeros(60), np.full(60, 1.0)]
    rope = lattice.rope(line, np.tile((0.0, 0, 1), (60, 1)), .55)
    strands = sum((m3d.Manifold.cylinder(4, .06, .06, 48, True).rotate((0, 90, 0)).translate((0, y, 1.2))
                   for y in (0, .11)), m3d.Manifold.cube([1, 1, .6], True).translate((-2.2, 0, 1)))
    for name, part in (('lying', lying), ('blade', blade), ('rope', rope), ('touching strands', strands)):
        got = thickness(part)
        assert not free(got), (name, got['reasons'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
