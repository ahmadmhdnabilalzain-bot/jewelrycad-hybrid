"""The sheet's wall figure comes from the largest ball that covers a point, which reaches a narrow place from beside it:
r1's light signet said 0.86 where 0.63 mm of metal stood straight across (a wire's valley beside a drain's way). The sheet
now says the straight-across figure too. Planted: a plate 1 mm thick with one round dimple leaving 0.6."""
import manifold3d as m3d
import numpy as np
import trimesh

import castability as CA
from bench import checklist, machines


def _plate(dimple: float) -> trimesh.Trimesh:
    plate = m3d.Manifold.cube((8.0, 8.0, 1.0), False)
    if dimple:
        plate -= m3d.Manifold.sphere(dimple, 128).translate((4.0, 4.0, 1.0))
    out = plate.to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts))


def _read(metal):
    _, field = CA.analyse(metal.triangles, kind='pendant', karat=18, scale=1.0)
    return machines.measure(field)['wall']


def test_a_narrow_place_the_ball_reads_thick_is_said():
    metal = _plate(0.4)                          # 0.6 mm under the dimple's floor
    wall = _read(metal)
    assert wall['mm'] > 0.68, wall               # the planted fault: the figure alone is too kind
    said = checklist.across_lines(metal, wall, ())
    assert len(said) == 1 and 'straight across' in said[0], said
    mm = float(said[0].split(' mm')[0].split()[-1])
    assert 0.6 <= mm <= 0.65, said
    assert '4.0, 4.0' in said[0], said


def test_an_even_plate_says_nothing_more():
    metal = _plate(0)
    assert checklist.across_lines(metal, _read(metal), ()) == []


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
