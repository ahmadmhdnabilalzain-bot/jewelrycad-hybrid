"""Run: PYTHONPATH=engine python -P engine/test_mouth.py: a scoop's mouth is as wide as the scoop. The side-wall floor was
held in the air just outside the concealed face too, where there is no metal to keep: where a side face passed near (the
hinged bangle's bore) the pocket came out 2.8 mm at the mouth and 4.4 mm inside, its lips a 0.12 mm V cut and a nick."""
import types

import numpy as np

import lighten as L

P = 0.1


def field(near_side: bool) -> L.Field:
    """A slab 4 x 4 x 2 mm of metal under z = 0, the concealed side above it. `near_side`: a side face passes by the
    mouth, so the air just outside is within the rail floor of it except over the middle."""
    n = (44, 44, 34)
    origin = np.array([-2.2, -2.2, -2.4])
    x, y, z = np.meshgrid(*(origin[i] + P * np.arange(n[i]) for i in range(3)), indexing='ij')
    inside = (np.abs(x) < 2) & (np.abs(y) < 2) & (z > -2) & (z < 0)
    d_top = z + 2.0                                                    # the visible face is the slab's underside
    d_side = np.minimum(2 - np.abs(x), 2 - np.abs(y)) + 0.5
    if near_side:
        d_side = np.where((z >= 0) & (np.abs(y) > 0.4), 0.3, d_side)
    frame = L.Frame('flat', np.zeros(3), np.array([0.0, 0.0, 1.0]))
    return L.Field(None, None, frame, P, origin, inside, d_top, d_side, np.maximum(-z, 0), np.ones(n, bool))


def test_the_mouth_of_a_scoop_is_as_wide_as_the_scoop():
    for near_side in (False, True):
        f = field(near_side)
        cav = L.open_back_mask(f, wall=0.6, rail=1.0, min_depth=0.5)
        top = np.flatnonzero(f.inside.any((0, 1))).max()            # the last layer of metal, and the air above it
        under, above = cav[:, :, top] & f.inside[:, :, top], cav[:, :, top + 1]
        assert under.sum() > 100, 'no scoop to speak of'
        assert not (under & ~above).any(), (near_side, int((under & ~above).sum()), int(under.sum()))


def test_the_cavity_still_keeps_every_floor_in_the_metal():
    f = field(True)
    cav = L.open_back_mask(f, wall=0.6, rail=1.0, min_depth=0.5) & f.inside
    assert (f.d_side[cav] > 1.0 + P).all() and (f.d_top[cav] > 0.6 + P).all()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
