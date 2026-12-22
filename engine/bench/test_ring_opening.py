"""uv run python engine/bench/test_ring_opening.py: openings whose largest circle is known by geometry."""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats

from bench.ring_opening import check, measure

US8 = 11.63 + 0.8128 * 8
R = 10.0          # the shank's bore: larger than the finger, because the bezel hangs into it


def bar_y(r, half, x=0.0, z=0.0, seg=720):
    return m3d.Manifold.cylinder(2 * half, r, r, seg, True).rotate([90, 0, 0]).translate([x, 0, z])


def bezel(low: float, turn: float = 0.0, thick: float = 3.0):
    """A swivel bezel 14 wide and 12 long, its underside at z = low, turned about its pivot along X."""
    return m3d.Manifold.cube([14, 12, thick], True).rotate([turn, 0, 0]).translate([0, 0, low + thick / 2])


band = bar_y(R + 2, 2.5) - bar_y(R, 5)
plain = measure(band)
assert abs(plain.diameter_mm - 2 * R) < 0.01 and np.allclose(plain.centre, 0, atol=0.01)

# a flat underside at height h over the bore's centre leaves a circle of R + h: foot of the band to the underside
low = US8 - R
shank = band - m3d.Manifold.cube([14.3, 30, 20], True).translate([0, 0, low + 10])      # 0.15 mm beside the bezel
o = measure([shank, bezel(low)])
assert abs(o.diameter_mm - US8) < 0.01 and abs(o.us - 8) < 0.02, o
assert np.allclose(o.centre, (0, 0, (low - R) / 2), atol=0.02), o.centre
assert check(o, US8) is None
assert 'too large' in check(plain, US8)

# turned on its pivot the bezel hangs lower: 45 degrees brings an edge down by its half diagonal
half_height = (12 + 3) / 2 * np.sqrt(0.5)
o = measure([shank, bezel(low, 45)])
assert abs(o.diameter_mm - (R + low + 1.5 - half_height)) < 0.02, o
assert 'too small' in check(o, US8)

# only one end of the bezel in the way still counts: the finger goes through the full width
lip = m3d.Manifold.cube([14, 1, 3], True).translate([0, 6, low + 0.5])
assert abs(measure([shank, bezel(low), lip]).diameter_mm - (US8 - 1.0)) < 0.01

# meshes, another axis, somewhere else
place = np.array([[0, 1.0, 0, 5], [0, 0, 1, -3], [1, 0, 0, 2]])
meshes = [seats.manifold_to_trimesh(s.transform(place)) for s in (shank, bezel(low))]
o = measure(meshes, axis=(1, 0, 0))
assert abs(o.diameter_mm - US8) < 0.01, o
back = place[:, :3].T @ (np.asarray(o.centre) - place[:, 3])
assert abs(back[0]) < 0.02 and abs(back[2] - (low - R) / 2) < 0.02, back

# an open cuff holds no circle
try:
    measure(shank - m3d.Manifold.cube([40, 40, 40], True).translate([0, 0, 18]))
except ValueError as err:
    assert 'not closed' in str(err), err
else:
    raise AssertionError('an open band was given a size')
print('ok')
