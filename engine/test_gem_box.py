"""final_check measures a tilted gem in the 3DM where it is (rhino3dm's own tight box is too wide for it)."""
import export
import final_check
import numpy as np
import pytest


@pytest.mark.parametrize('direction', [(0, 0, 1), (-0.507, -0.362, 0.782), (1, 1, 0)])
def test_a_tilted_gem_has_the_box_of_its_surface(direction):
    d = np.asarray(direction, float) / np.linalg.norm(direction)
    x = np.cross(d, (0.3, 1.0, 0.2))
    stone = export.Stone('round', (1.4,), (10.0, -20.0, 1.0), tuple(d), 'bezel', tuple(x / np.linalg.norm(x)))
    box = final_check._gem_box(export.gem_brep(stone))
    assert np.abs(box - export.gem_mesh(stone, 256).bounds).max() < 0.01
