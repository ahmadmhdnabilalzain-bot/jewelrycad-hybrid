"""final_check measures a tilted gem in the 3DM where it is (rhino3dm's own tight box is too wide for it).
Run: python engine/test_gem_box.py"""
import export
import final_check
import numpy as np


def test_a_tilted_gem_has_the_box_of_its_surface():
    for direction in ((0, 0, 1), (-0.507, -0.362, 0.782), (1, 1, 0)):
        d = np.asarray(direction, float) / np.linalg.norm(direction)
        x = np.cross(d, (0.3, 1.0, 0.2))
        stone = export.Stone('round', (1.4,), (10.0, -20.0, 1.0), tuple(d), 'bezel', tuple(x / np.linalg.norm(x)))
        box = final_check._gem_box(export.gem_brep(stone))
        off = np.abs(box - export.gem_mesh(stone, 256).bounds).max()
        assert off < 0.01, (direction, off)


if __name__ == '__main__':
    test_a_tilted_gem_has_the_box_of_its_surface()
    print('ok')
