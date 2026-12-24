"""The wedge cut: a cushion narrowed to one end, for stones that ring a centre stone (rehearsal_r7)."""
import numpy as np

import export
import seats
from cad import quality


def test_outline_is_narrower_at_its_inner_end():
    p = seats.stone_outline('wedge', 4.0, 4.0, 400)
    near = lambda x: np.abs(p[np.abs(p[:, 0] - x) < 0.1, 1]).max()
    assert near(-1.5) < 0.85 * near(1.5)
    assert np.allclose(np.ptp(p, axis=0), 4.0, atol=0.01)      # as long and as wide as ordered


def test_girdle_rho_agrees_with_the_outline():
    p = seats.stone_outline('wedge', 4.2, 3.6, 200)
    rho = quality.girdle_rho('wedge', p[:, 0] / 2.1, p[:, 1] / 1.8)
    assert np.all(np.abs(rho - 1) < 0.03)


def test_stone_is_a_closed_body_with_a_weight():
    stone = export.Stone('wedge', (4.0, 3.8), (0, 0, 0), material='chrysoberyl_cz')
    mesh = export.gem_mesh(stone)
    assert mesh.is_watertight and mesh.volume > 0 and export.carat(stone) > 0


def test_seat_takes_the_stone():
    frame = seats.frame_at((0, 0, -seats.girdle_level('wedge', 3.8)), (0, 0, 1), (1, 0, 0))
    setting = seats.fancy_seat('wedge', 4.0, 3.8, frame, 3.0, hole_ratio=0.6)
    # the delivered gem, its girdle where the seat carries it, is clear of the metal and fills the seat's width
    gem = seats.trimesh_to_manifold(export.gem_mesh(export.Stone('wedge', (4.0, 3.8), (0, 0, 0))))
    cutter = setting.cutters[0]
    assert (gem - cutter).volume() < 0.005 * gem.volume(), (gem - cutter).volume()
    x0, y0, x1, y1 = cutter.slice(0.0).bounds()
    assert abs((x1 - x0) - 4.0) < 0.02 and abs((y1 - y0) - 3.8) < 0.02, (x1 - x0, y1 - y0)


if __name__ == '__main__':
    test_outline_is_narrower_at_its_inner_end()
    test_girdle_rho_agrees_with_the_outline()
    test_stone_is_a_closed_body_with_a_weight()
    test_seat_takes_the_stone()
    print('wedge cut tests passed')
