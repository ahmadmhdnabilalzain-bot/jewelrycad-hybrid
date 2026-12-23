"""Standing metal thinner than the printer's feature fails however small it is; an edge of thick metal is no standing
metal. Run: uv run python test_hair_wire.py (from engine/, offline)."""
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


def test_a_standing_wire_under_the_printer_feature_fails_however_short():
    for d in (.08, .12):
        for length in (.5, 1.0, 3.0):
            got = thickness(post(d, length))
            assert got['verdict'] == 'fail', (d, length, got['verdict'], got['reasons'])
            assert any('standing metal' in r for r in got['reasons']), (d, length, got['reasons'])


def test_a_low_thin_fin_fails_too():
    got = thickness(m3d.Manifold.cube([.08, 3, .3], True).translate((0, 0, .85)))
    assert got['verdict'] == 'fail', got['reasons']


def test_claw_tips_milgrain_and_rope_are_no_standing_hair():
    claw = post(.5, 1.0) + m3d.Manifold.sphere(.25, 48).translate((0, 0, 1.75))
    beads = m3d.Manifold.compose([m3d.Manifold.sphere(.3, 32).translate((x, 0, .9))
                                  for x in np.arange(-3, 3, .55)])
    line = np.c_[np.linspace(-3, 3, 60), np.zeros(60), np.full(60, 1.05)]
    rope = lattice.rope(line, np.tile((0.0, 0, 1), (60, 1)), .8)
    for name, part in (('claw', claw), ('milgrain', beads), ('rope', rope)):
        got = thickness(part)
        assert not any('standing metal' in r for r in got['reasons']), (name, got['reasons'])
        assert got['verdict'] != 'fail', (name, got['reasons'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
