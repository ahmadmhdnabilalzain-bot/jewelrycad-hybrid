"""What holds a claw-, bead- or pave-set stone: metal over its girdle, round enough of it (cad.quality.bare_arc_deg).
Run: PYTHONPATH=.. python -P cad/test_bare_arc.py (from engine/)"""
import warnings

import manifold3d as m3d
import numpy as np

import export
import seats as S
from cad import quality as Q

warnings.filterwarnings("ignore")
HALF = 0.5 * Q.GIRDLE * 0.9                                              # a 0.9 melee: its girdle's upper edge


def stone(tilt=0.0, pos=(0.0, 0.0, 0.0)):
    d = np.array([np.sin(tilt), 0.0, np.cos(tilt)])
    x = np.array([d[2], 0.0, -d[0]])
    return (export.Stone("round", (0.9,), pos, tuple(d), "pave", x_axis=tuple(x), material="diamond"),
            np.column_stack([x, np.cross(d, x), d, pos]))


GEM = S.trimesh_to_manifold(export.gem_mesh(stone()[0]))
FACE = m3d.Manifold.cube((4, 4, 1.0), True).translate((0, 0, HALF - 0.75))


def beads(angles, out=0.52):
    return m3d.Manifold.batch_boolean([m3d.Manifold.sphere(0.2, 64).translate((out * np.cos(a), out * np.sin(a), HALF + 0.02))
                                       for a in np.radians(angles)], m3d.OpType.Add)


def row(metal, placed=stone()):
    return Q.stone_checks(metal.transform(placed[1]), [placed[0]])["rows"][0]


# a row's end stone: with its outer beads every side is held, without them it slides out, however many places touch it
whole = row(FACE + beads([45, 135, 225, 315]) - GEM)
assert whole["retained"] and whole["hold_gap_deg"] < 100, whole
end = row(FACE + beads([45, 315]) - GEM)
assert not end["retained"] and end["hold_gap_deg"] >= 180, end
assert any(f"round {end['hold_gap_deg']:.0f}°" in w for w in end["problems"]), end["problems"]

# a bead cut flat at the girdle's upper edge stands over nothing: rounding must not make it hold
for tilt, pos in ((0.0, (0.0, 0.0, 0.0)), (0.1, (-0.96, 0.0, 9.72)), (0.59, (-5.44, 0.0, 8.11)), (0.31, (2.84, 0.0, 9.34))):
    flat = (FACE - GEM) + beads([45, 135, 225, 315], 0.45).trim_by_plane((0, 0, -1), -HALF)
    got = row(flat, stone(tilt, pos))
    assert not got["retained"] and got["hold_gap_deg"] == 360.0, (tilt, pos, got)

print("test_bare_arc: OK")
