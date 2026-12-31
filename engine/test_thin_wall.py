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


def test_a_true_wall_is_found_under_every_seed():
    """A verdict must not hang on where the samples fell: one machine refused a plate of stone heads and another passed it."""
    def wedge(deg):
        tri = m3d.CrossSection([[(0, 0), (np.tan(np.radians(deg)), 1.0), (0, 1.0)]]).extrude(1.5)
        return tri + m3d.Manifold.cube((2, 1, 1.5)).translate((-.5, 1.0, 0))
    membrane = m3d.Manifold.cube((.055, .3, .3)) + m3d.Manifold.cube((1, 1, 1)).translate((-.45, .3, -.35))
    for name, solid in (('a 0.055 membrane', membrane), ('a 0.055 blade whose faces meet at 11.8 degrees', wedge(11.8))):
        mesh = solid.to_mesh64()
        tris = np.asarray(mesh.vert_properties)[:, :3][np.asarray(mesh.tri_verts)]
        _, bodies, _ = castability._read_solid(tris, 1.0, None, False, False)
        for seed in range(10):
            assert castability.thin_walls(bodies, castability.thickness_field(bodies, seed=seed)), (name, seed)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
