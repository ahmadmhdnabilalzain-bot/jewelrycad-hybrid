"""A rib planted on a stud of N6 is found over every seed, in the same words (`test_wall_seeds_n6.py`).

    uv run python test_wall_seeds_n6_rib.py
"""
import manifold3d as m3d

from test_wall_seeds import cube, lines, refused, rib
from test_wall_seeds_n6 import n6


def test_a_rib_planted_on_a_stud_of_n6_is_always_found():
    metal, stones = n6()
    # the rib stands on a block welded to the outermost metal, clear of every stone
    verts = metal.to_mesh().vert_properties[:, :3]
    tip = verts[verts[:, 0].argmax()]
    post = cube(1.0, 2, 1, (tip[0] + .2, tip[1], tip[2]))
    planted = metal + post + rib().translate((tip[0] + .2, tip[1], tip[2] + .5))
    got = lines(planted, stones, 'earring')
    assert refused(got), got
    print('N6 with the rib:', next(iter(got))[0][0], flush=True)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
