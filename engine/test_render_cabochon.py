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


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
