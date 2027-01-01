"""The lean reads a lip of known reach, nothing for a wall standing outside, and no petal high above.
Run: PYTHONPATH=.. python -P bench/test_lean.py (from engine/)"""
import warnings

import manifold3d as m3d

import export
import seats
from bench.lean import lean

warnings.filterwarnings("ignore")
STONE = export.Stone("cabochon", (7.0, 7.0), (0, 0, 0), (0, 0, 1), "bezel", (1, 0, 0), "agate")
GEM = seats.trimesh_to_manifold(export.gem_mesh(STONE))
ring = lambda r0, z1: (m3d.Manifold.cylinder(z1 + 0.01, 4.3, 4.3, 360) - m3d.Manifold.cylinder(z1 + 0.01, r0, r0, 360)).translate((0, 0, -0.01))
plate = m3d.Manifold.cube((12, 12, 1), True).translate((0, 0, -0.5))
read = lambda m: lean(seats.manifold_to_trimesh(m), [STONE])[0]

lip = read(plate + ring(3.42, 1.0) - GEM)
assert lip["round"] == 1.0 and abs(lip["least"] - 0.08) < 0.005 and abs(lip["median"] - 0.08) < 0.005, lip
petal = m3d.Manifold.cube((3, 3, 0.4), True).translate((3.0, 0, GEM.bounding_box()[5] + 0.5))        # 0.3 over the dome
for open_ in (plate + ring(3.55, 0.8), plate + ring(3.55, 0.8) + petal):
    got = read(open_)
    assert got["round"] == 0.0 and got["least"] == got["median"] == 0.0, got
print("test_lean: OK")
