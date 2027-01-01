"""A cabochon is drawn as it is built. Run: uv run --no-sync python engine/test_render_cabochon.py"""
from dataclasses import replace

import numpy as np

import export
import render


def test_a_dome_read_off_a_photo_is_drawn_at_its_height():
    for extra, top in (({'dome_mm': 4.7}, 4.7), ({}, export.CABOCHON_DOME * 7.6)):
        stone = export.Stone('cabochon', (7.6,), (1.0, 2.0, 3.0), (0.0, 0.0, 1.0), 'prong', None, 'emerald_cz', extra)
        drawn = render.stone_render_mesh(stone)
        np.testing.assert_allclose(drawn.bounds[:, 2], [3.0, 3.0 + top], atol=1e-6)
        np.testing.assert_allclose(drawn.bounds, export.gem_mesh(stone).bounds, atol=0.02)


def test_a_flat_backed_stone_keeps_its_own_outline_and_flat_top():
    said = {'dome_mm': 0.7, 'outline': 'pear', 'table': 0.7}
    stone = export.Stone('cabochon', (4.6, 2.8), (0, 0, 0), extra=said)
    plain = export.gem_mesh(export.Stone('cabochon', (4.6, 2.8), (0, 0, 0), extra={'dome_mm': 0.7}))
    body = export.gem_mesh(stone)
    assert body.is_watertight and body.volume > 0
    np.testing.assert_allclose(body.extents, [4.6, 2.8, 0.7], atol=0.02)
    foot = body.vertices[body.vertices[:, 2] < 1e-6]
    np.testing.assert_allclose(np.ptp(foot[foot[:, 0] > 1.6][:, 1]), np.ptp(
        [y for x, y in export._outline('pear', 4.6, 2.8) if x > 1.6]), atol=0.05)     # it narrows like a pear, no oval does
    flat = body.area_faces[(body.face_normals[:, 2] > 0.999)].sum()
    assert flat > 0.4 * np.ptp(export._outline('pear', 4.6, 2.8), axis=0).prod() * 0.7 and not (
        plain.area_faces[plain.face_normals[:, 2] > 0.9999].sum() > 0.5)
    np.testing.assert_allclose(render.stone_render_mesh(stone).bounds, body.bounds, atol=0.02)
    row = export.stone_table([stone])[0]
    assert row['shape'] == 'cabochon' and row['cut'] == 'flat pear'         # the rules' word, and the dealer's


def test_what_a_flat_stone_says_of_its_form_comes_back_from_the_manifest():
    import final_check
    said = {'dome_mm': 0.7, 'outline': 'pear', 'table': 0.7, 'facets': [[90, 20, 0.8]]}
    row = {'shape': 'cabochon', 'size_mm': [4.6, 2.8], 'position': [0, 0, 0], 'direction': [0, 0, 1], 'setting': 'bezel',
           'x_axis': None, 'material': 'diamond', **{k: said[k] for k in export.FLAT_BACK}}
    assert final_check.placements({'stone_placements': [row]})[0].extra == said


def test_an_old_stone_keeps_its_own_outline_and_slanting_facets():
    """A hand-cut stone is no named cut: an uneven outline and a facet towards one side only."""
    points = ((-2.0, -.6), (-1.2, -1.1), (.9, -1.0), (1.8, -.5), (2.1, .3), (1.2, 1.1), (-.7, 1.2), (-1.8, .5))
    said = {'dome_mm': .7, 'outline': points, 'facets': ((0, 20, .9),)}
    stone = export.Stone('cabochon', (4.1, 2.3), (1, 2, 3), (0, 0, 1), 'bezel', (0, 1, 0), 'diamond', said)
    body = export.gem_mesh(stone)
    assert body.is_watertight and body.volume > 0
    np.testing.assert_allclose(body.extents, [2.3, 4.1, .7], atol=1e-3)                    # its length lies along y
    lean = np.degrees(np.arccos(body.face_normals[:, 2].clip(-1, 1)))
    slant = (lean > 19) & (lean < 21)
    assert slant.any() and (body.face_normals[slant][:, 1] > .3).all(), 'the facet looks to the stone\'s own +x'
    assert export.stone_table([stone])[0]['cut'] == 'flat own outline'
    as_read = replace(stone, extra=said | {'outline': [list(p) for p in points], 'facets': [[0, 20, .9]]})
    np.testing.assert_allclose(export.gem_mesh(as_read).bounds, body.bounds)
    try:
        export.gem_mesh(replace(stone, extra=said | {'facets': ((0, 30, .7),)}))
    except ValueError as e:
        assert 'edge' in str(e)
    else:
        raise AssertionError('a facet that leaves no edge for the gold was taken')


def test_a_table_as_wide_as_the_stone_is_refused():
    try:
        export.gem_mesh(export.Stone('cabochon', (3, 2), (0, 0, 0), extra={'table': 1.0}))
    except ValueError as e:
        assert 'table' in str(e)
    else:
        raise AssertionError('a stone without slanting sides was taken')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
