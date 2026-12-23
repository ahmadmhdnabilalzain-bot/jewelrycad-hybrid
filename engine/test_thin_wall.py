"""A thin wall reads its own thickness however large the triangles that carry it. Run: uv run python test_thin_wall.py
(from engine/, offline)."""
from __future__ import annotations

import manifold3d as m3d
import numpy as np

import castability


def bored_block(wall: float):
    """A blind bore 4 mm into a block, leaving `wall` under the top face; flat faces stay as large as CAD writes them."""
    bore = m3d.Manifold.cylinder(6, 1.5, 1.5, 96).rotate((0, 90, 0)).translate((0, 0, 3 - wall - 1.5))
    return m3d.Manifold.cube([8, 8, 6], True) - bore


def test_a_thin_wall_over_a_bore_reads_its_own_thickness():
    for wall in (.38, .2, .15):
        F = castability.thickness_field([bored_block(wall)])
        over = (np.abs(F['P'][:, 2] - 3) < 1e-3) & (np.abs(F['P'][:, 0] - 2) < 1.5) & (np.abs(F['P'][:, 1]) < .15)
        got = float(np.median(F['T'][over]))
        assert abs(got - wall) < .035, (wall, got)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
