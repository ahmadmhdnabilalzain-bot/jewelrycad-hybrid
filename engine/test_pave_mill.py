"""A pave field sunk under a face opens over each stone only, when asked.  python engine/test_pave_mill.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifold3d as m3d
import numpy as np

import seats as S

D = 1.0


def cut(**kw):
    """A block whose face stands 0.6 above the field's plate, cut with the field's cutters."""
    field = S.pave_field(S.SurfacePatch('plane', np.eye(4), 6.0, 1.2), D, layout='rail', plate=None, karat=18, **kw)
    block = m3d.Manifold.cube([10, 3, 2.6]).translate([-5, -1.5, -2.0])
    return block - m3d.Manifold.batch_boolean(field.cutters, m3d.OpType.Add), field


def metal_at(solid, p):
    return (solid ^ m3d.Manifold.sphere(.05, 24).translate(list(p))).volume() > 0


def test_the_field_still_mills_its_row_by_default():
    solid, field = cut()
    a, b = (np.array(f)[:3, 3] for f in field.meta['seat_frames'][:2])
    assert not metal_at(solid, (a + b) / 2 + [0, D / 2, .3])


def test_without_milling_the_face_stays_between_the_stones_and_opens_over_each():
    solid, field = cut(mill=False)
    frames = [np.array(f) for f in field.meta['seat_frames']]
    a, b = frames[0][:3, 3], frames[1][:3, 3]
    assert metal_at(solid, (a + b) / 2 + [0, D / 2, .3]), 'the row was milled'
    for f in frames:
        for up in (.1, .3, .55):
            assert not metal_at(solid, f[:3, 3] + up * f[:3, 2]), ('closed over a stone', up)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
