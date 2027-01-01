"""Metal thinner than a seam is paper: thin_walls reads it as two surfaces meeting, the feather check only along 1 mm.

    PYTHONPATH=. uv run --no-sync python bench/test_paper_skin.py        # from engine/, no pytest
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh

import castability


def _mesh(man) -> trimesh.Trimesh:
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)


def _ring(outer, inner, z, high):
    return (m3d.Manifold.cylinder(high, outer, outer, 128) - m3d.Manifold.cylinder(high, inner, inner, 128)).translate((0, 0, z))


def _claw():
    """A pin with a dome, standing on a plate."""
    return m3d.Manifold.cube((3, 3, 0.8), True).translate((0, 0, -0.4)) + m3d.Manifold.cylinder(1.0, 0.25, 0.25, 128) \
        + m3d.Manifold.sphere(0.25, 128).translate((0, 0, 1.0))


def _said(man) -> list[str]:
    report, _ = castability.analyse(_mesh(man).triangles, kind='pendant', karat=18, scale=1.0)
    return [line for line in report['risky'] if f'{castability.SEAM_MM} mm' in line]


def test_a_skin_round_the_foot_of_a_dome_is_told():
    said = _said(_claw() - _ring(0.245, 0.15, 0.93, 0.5))           # a groove leaves 0.005 of metal round the foot
    assert len(said) == 1 and said[0].startswith('RISKY: film or flap') and '1 place' in said[0], said
    assert '0.005 mm' in said[0] and ' at [' in said[0], said


def _wedge(deg):
    """A block with a fin 2 mm long whose two faces meet at `deg`."""
    high = 2.0 * np.tan(np.radians(deg))
    fin = m3d.CrossSection([[(0.0, 0.0), (2.05, 0.0), (2.05, high)]]).extrude(2.0)
    return fin + m3d.Manifold.cube((1.5, 1.5, 2.0)).translate((2.0, -0.5, 0.0))


def test_faces_near_parallel_are_a_film_and_steeper_ones_a_drawn_edge():
    said = _said(_wedge(6))
    assert len(said) == 1 and said[0].startswith('RISKY: film or flap'), said
    said = _said(_wedge(20))
    assert len(said) == 1 and said[0].startswith('drawn edge') and 'RISKY' not in said[0], said


def test_a_sound_claw_and_a_slit_of_air_as_narrow_say_nothing():
    assert _said(_claw()) == []
    assert _said(_claw() - _ring(0.2, 0.195, 0.6, 0.4)) == []          # 0.005 of AIR: no metal that thin


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
