"""A leaf end that closes to a bare edge is told on the sign-off; a clean leaf is silent.  python -P test_razor_fins.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manifold3d as m3d
import numpy as np

import export
import seats
from bench import checklist, razor_fins
from cad.bracelets import model

HIGH = 0.4


def leaf(blunt, high=HIGH):
    """A leaf standing `high` mm on a plate, its two halves meeting in a blunt end `blunt` mm wide."""
    under = [(0.0, 0.0), (1.0, -0.3), (2.0, -blunt / 2)]
    outline = m3d.CrossSection([[*under, *[(x, -y) for x, y in under[:0:-1]]]])
    solid = m3d.Manifold.cube((5, 3, 1.0)).translate((-1.5, -1.5, -1.0)) + outline.extrude(high + .1).translate((0, 0, -.1))
    assert solid.volume() > 15 + .5 * high, solid.volume()          # the leaf is there
    return solid


def two_leaves(gap, high=HIGH):
    """Two blocks on a plate whose corners stand `gap` mm apart: at next to nothing the weld joins them in one edge."""
    block = m3d.Manifold.cube((1, 1, high + .1)).translate((0, 0, -.1))
    return (m3d.Manifold.cube((5, 5, 1.0), True).translate((0, 0, -.5)) + block.translate((gap / 2, gap / 2, 0))
            + block.translate((-1 - gap / 2, -1 - gap / 2, 0)))


def mesh(solid):
    return seats.manifold_to_trimesh(solid)


def test_a_planted_fin_is_found_with_its_height_and_place():
    found = razor_fins.fins(mesh(two_leaves(1e-5)))
    assert len(found) == 1 and abs(found[0]['mm'] - HIGH) < .01, found
    assert np.allclose(found[0]['at'], (0, 0, HIGH / 2), atol=.02), found


def test_a_clean_leaf_and_a_speck_are_silent():
    for name, solid in (('a leaf 0.15 wide at its end', leaf(.15)), ('two leaves apart', two_leaves(.3)),
                        ('an edge of 0.08', two_leaves(1e-5, high=.08))):
        assert razor_fins.fins(mesh(solid)) == [], name


def test_many_bare_edges_are_read_in_seconds():
    """A draft had thousands in two million faces, and a look through every face for each of them took ten minutes."""
    import time
    metal = mesh(two_leaves(1e-5).refine(90))
    assert len(metal.faces) > 300_000 and len(export.pinch_edges(metal)) >= 90, len(metal.faces)
    start = time.monotonic()
    found = razor_fins.fins(metal)
    assert len(found) == 1 and abs(found[0]['mm'] - HIGH) < .01, found
    assert time.monotonic() - start < 15, time.monotonic() - start


def test_the_line_names_the_longest_first_and_the_casting():
    low, tall = mesh(two_leaves(1e-5, .2)), mesh(two_leaves(1e-5, .6))
    line, = razor_fins.remarks([('band', low), ('flower', tall)])
    assert '2 bare edges' in line and line.index('0.60 mm') < line.index('0.20 mm') and 'of flower' in line, line
    assert razor_fins.remarks([('', mesh(leaf(.15)))]) == []


def test_the_sign_off_carries_the_remark():
    for solid, speaks in ((two_leaves(1e-5), True), (leaf(.15), False)):
        piece = model.Piece('cuff', [('cuff', solid)], 9.0, 9.0)
        order = checklist.Order('bracelet', bodies=1, bangle=True, length_mm=9.0)
        with tempfile.TemporaryDirectory() as tmp:
            rep = checklist.sign_off(mesh(solid), [], order, Path(tmp) / 'out', [], assembly=piece)
        assert any(line.startswith('razor fins: 1 ') for line in rep['remarks']) == speaks, rep['remarks']
        assert not any('razor fins' in line for line in rep.get('failing', ())), rep['failing']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
