"""The lean reads a lip of known reach, nothing for a wall standing outside, and no petal high above.
Run: PYTHONPATH=.. python -P bench/test_lean.py (from engine/)"""
import warnings

import manifold3d as m3d

import export
import seats
from bench.lean import lean, refusal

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

# the limit: 2 % of the stone's smaller width inside its widest outline, all round a wall
CAB = export.Stone("cabochon", (7.16, 7.16), (0, 0, 0), (0, 0, 1), "bezel", (1, 0, 0), "agate")
cab = seats.trimesh_to_manifold(export.gem_mesh(CAB))
walled = lambda by: seats.manifold_to_trimesh(plate + ring(3.58 - by, 1.6) - cab)
said, = refusal(walled(0.045), [CAB])
assert "stone 0" in said and "NOT retained" in said and "0.045 mm" in said and "0.143" in said, said
assert refusal(walled(0.15), [CAB]) == [], refusal(walled(0.15), [CAB])
# all round: one side left at 0.045 is enough
half = seats.manifold_to_trimesh(plate + (ring(3.43, 1.6) ^ m3d.Manifold.cube((9, 9, 9), True).translate((-4.5, 0, 0)))
                                 + (ring(3.535, 1.6) ^ m3d.Manifold.cube((9, 9, 9), True).translate((4.5, 0, 0))) - cab)
assert "0.045 mm" in refusal(half, [CAB])[0], refusal(half, [CAB])

# claws and beads: at each place that holds, not on the average
RND = export.Stone("round", (3.0,), (0, 0, 0), (0, 0, 1), "prong", x_axis=(1, 0, 0), material="diamond")
rnd = seats.trimesh_to_manifold(export.gem_mesh(RND))
def claws_(reaches):
    tips = [m3d.Manifold.cube((0.6, 0.5, 0.5)).translate((1.5 - by, -0.25, 0.0)).rotate((0, 0, 90 * i)) for i, by in enumerate(reaches)]
    return seats.manifold_to_trimesh(plate.translate((0, 0, -1.6)) + m3d.Manifold.batch_boolean(tips, m3d.OpType.Add) - rnd)
assert refusal(claws_([0.15] * 4), [RND]) == [], refusal(claws_([0.15] * 4), [RND])
said, = refusal(claws_([0.15, 0.15, 0.03, 0.15]), [RND])
assert "stone 0" in said and "0.030 mm" in said and "0.066" in said, said      # faceted: 10 % of the crown run asks more

# a stone put in from behind: its cast edge in front as any wall, and the lip turned in over its flat back
BACK = export.Stone("cabochon", (8.0, 8.0), (0, 0, 0), (0, 0, 1), "bezel", (1, 0, 0), "agate", extra={"from_behind": True})
FRONT = export.Stone("cabochon", (8.0, 8.0), (0, 0, 0), (0, 0, 1), "bezel", (1, 0, 0), "agate")
gem8 = seats.trimesh_to_manifold(export.gem_mesh(BACK))
def framed(front, behind):
    tube = lambda r, z0, z1: (m3d.Manifold.cylinder(z1 - z0, 5.0, 5.0, 360) - m3d.Manifold.cylinder(z1 - z0, r, r, 360)).translate((0, 0, z0))
    return seats.manifold_to_trimesh(tube(4.0 - front, 0.0, 1.6) + tube(4.02, -0.1, 0.1) + tube(4.0 - behind, -0.5, -0.03) - gem8)     # .03 clear of the back
assert refusal(framed(0.25, 0.22), [BACK]) == [], refusal(framed(0.25, 0.22), [BACK])
said, = refusal(framed(0.25, 0.02), [BACK])
assert "over its back" in said and "0.160 asked" in said, said            # under the hold's grain: read as none
said, = refusal(framed(0.25, 0.10), [BACK])
by = float(said.split("its back reaches ")[1].split()[0])
assert abs(by - 0.10) < 0.021, said
assert refusal(framed(0.25, 0.02), [FRONT]) == []                         # set from the front: nothing is asked behind it
said, = refusal(framed(0.05, 0.22), [BACK])
assert "over its back" not in said and "0.050 mm" in said, said            # a good lip behind does not excuse the edge in front
print("test_lean: OK")
