"""A thin tapering edge is said on the sign-off with its place, and refused by nothing here.  python -P test_thin_taper.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d
import numpy as np

import castability
import seats
from bench import checklist
from cad.bracelets import model

SAID = 'thin taper: may not fill, or breaks off as the wax is handled; check this spot on the wax'


def blade(deg):
    """A block with an edge of `deg` degrees standing on it, 1.5 mm long."""
    high = 1.0
    edge = m3d.CrossSection([[(0, 0), (np.tan(np.radians(deg)) * high, high), (0, high)]]).extrude(1.5)
    return edge.rotate((90, 0, 0)).translate((0, 0.75, 0)).mirror((0, 0, 1)).translate((0, 0, high)) \
        + m3d.Manifold.cube((3, 3, 1.0)).translate((-1.0, -1.5, -1.0))


def test_a_thin_taper_speaks_and_a_sharp_bevel_over_25_degrees_is_silent():
    said = castability.thin_tapers(seats.manifold_to_trimesh(blade(18)).triangles)
    assert said and said[0]['mm'] < .12 and 16 < said[0]['deg'] < 20 and said[0]['long'] > 1, said
    assert castability.thin_tapers(seats.manifold_to_trimesh(blade(35)).triangles) == []


def test_the_sign_off_carries_the_remark():
    for deg, speaks in ((18, True), (35, False)):
        solid = blade(deg)
        piece = model.Piece('cuff', [('cuff', solid)], 9.0, 9.0)
        order = checklist.Order('bracelet', bodies=1, bangle=True, length_mm=9.0)
        with tempfile.TemporaryDirectory() as tmp:
            rep = checklist.sign_off(seats.manifold_to_trimesh(solid), [], order, Path(tmp) / 'out', [], assembly=piece)
        assert any(SAID in line for line in rep['remarks']) == speaks, (deg, rep['remarks'])


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
