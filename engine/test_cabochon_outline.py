"""A round cabochon's girdle is a circle. Run: uv run --no-sync python engine/test_cabochon_outline.py"""
import manifold3d as m3d
import numpy as np

import export
from bench import stone_plan


def test_a_cabochon_outline_is_an_ellipse():
    o = export._outline('cabochon', 2.2, 1.6, 64)
    np.testing.assert_allclose((o[:, 0] / 1.1) ** 2 + (o[:, 1] / 0.8) ** 2, 1.0, atol=1e-9)


def test_an_open_bezel_round_a_cabochon_is_not_read_as_closed_over():
    stone = export.Stone('cabochon', (2.2,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'bezel', None, 'emerald_cz', {})
    cyl = lambda r, z0, z1: m3d.Manifold.cylinder(z1 - z0, r, r, 96).translate([0, 0, z0])
    bezel = cyl(1.42, -1.2, 0.35) - cyl(1.12, 0.0, 1.5)     # open above the girdle: a setter can drop the stone in
    assert not stone_plan._closed_over(bezel, stone)
    assert stone_plan._closed_over(bezel + cyl(1.42, 0.35, 0.8) - cyl(0.8, 0.0, 1.5), stone)   # a lip turned over


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
