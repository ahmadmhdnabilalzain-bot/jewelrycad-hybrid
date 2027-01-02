"""Run: PYTHONPATH=engine python -P engine/test_pave_backs.py: the open backs under pavé leave no web thinner than the
casting floor between two pockets. Under the melted sphere cap they stood 0.04 to 0.14 mm thick, the new wall rule saw
them and the guard closed the backs: skin 1.69 mm where 0.55 to 0.95 is wanted."""
import manifold3d as m3d
import numpy as np

import surface_pave as sp


def frame(x, z=0.0):
    f = np.eye(4)
    f[:3, 3] = (x, 0.0, z)
    return f


def left_between(pockets, joins):
    """Volume of metal left on the line between two pockets' axes, halfway down."""
    cut = m3d.Manifold.batch_boolean([sp._prism(r, -bot, -top, f) for f, r, top, bot in pockets] + joins, m3d.OpType.Add)
    (a, b), z = (p[0][:3, 3] for p in pockets), -(pockets[0][2] + pockets[0][3]) / 2
    bar = m3d.Manifold.cube((b[0] - a[0], 0.05, 0.05), True).translate(((a[0] + b[0]) / 2, 0.0, z))
    return (bar - cut).volume()


def test_two_pockets_a_web_apart_are_joined_below_their_tops():
    pockets = [(frame(0.0), 0.7, 1.0, 3.0), (frame(1.5), 0.7, 1.0, 3.0)]          # 0.1 mm of metal between them
    assert left_between(pockets, []) > 1e-4, 'the web was not planted'
    joins = sp._joined_pockets(pockets)
    assert len(joins) == 1 and left_between(pockets, joins) < 1e-9, 'the web is still there'
    assert joins[0].bounding_box()[5] <= -1.0 + 1e-6, ('the join reached into the skin', joins[0].bounding_box())


def test_a_full_rib_is_left_standing():
    assert not sp._joined_pockets([(frame(0.0), 0.7, 1.0, 3.0), (frame(1.9), 0.7, 1.0, 3.0)])      # 0.5 mm rib


def test_a_pocket_is_not_joined_up_into_its_neighbours_skin():
    assert not sp._joined_pockets([(frame(0.0), 0.7, 1.0, 3.0), (frame(1.5, 0.6), 0.7, 1.0, 3.0)])  # a step of 0.6


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
