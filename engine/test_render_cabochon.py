"""A cabochon is drawn as it is built. Run: uv run --no-sync python engine/test_render_cabochon.py"""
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
    said = {'dome_mm': 0.7, 'outline': 'pear', 'table': 0.7}
    row = {'shape': 'cabochon', 'size_mm': [4.6, 2.8], 'position': [0, 0, 0], 'direction': [0, 0, 1], 'setting': 'bezel',
           'x_axis': None, 'material': 'diamond', **{k: said[k] for k in export.FLAT_BACK}}
    assert final_check.placements({'stone_placements': [row]})[0].extra == said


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
