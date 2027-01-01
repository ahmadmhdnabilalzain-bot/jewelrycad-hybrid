"""Grains raised by a graver or rolled over from posts: gold moves and the cut it came from stays (bench.claws.raise_grains).
Run: PYTHONPATH=$PWD python -P test_stone_grains.py"""
import warnings

import manifold3d as m3d
import numpy as np

import export
import seats as S
from bench import claws, held

warnings.filterwarnings("ignore")
STONE = export.Stone("round", (1.3,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), "bead", x_axis=(1.0, 0.0, 0.0), material="diamond")
GEM = S.trimesh_to_manifold(export.gem_mesh(STONE))
ROUND = [np.array([np.cos(a), np.sin(a)]) for a in np.arange(4) * np.pi / 2 + np.pi / 4]
TOP = 0.06                                                              # the sheet's face, just over the girdle


def ball(at, z, d=0.42):
    return m3d.Manifold.sphere(d / 2, 48).translate((*at, z))


def union(solids):
    return m3d.Manifold.batch_boolean(solids, m3d.OpType.Add)


def grains(cast):
    drawn = [ball(0.70 * u, TOP + 0.05) for u in ROUND]
    mesh = S.manifold_to_trimesh(cast)
    return drawn, mesh, claws.raise_grains(mesh, [STONE], drawn)


def checked(cast, drawn, mesh, shut):
    man = S.trimesh_to_manifold(shut)
    assert held.gold_refusal(mesh, shut, [STONE]) == [] and man.volume() <= cast.volume() + held.GOLD_TOL_MM3
    assert len(man.decompose()) == 1 and (man ^ GEM).volume() < 1e-3, "one piece, standing on the stone"
    for g in drawn:                                                     # each grain is there, but for the stone's bite
        assert (man ^ g).volume() > 0.95 * (g - GEM).volume(), ((man ^ g).volume(), (g - GEM).volume())
    export.clean_for_stl(shut, bodies=1)
    return man


sheet = m3d.Manifold.cube((5.0, 5.0, 1.2), True).translate((0, 0, TOP - 0.6)) - GEM \
    - m3d.Manifold.cylinder(2.0, 0.65, 0.65, 180).translate((0, 0, -0.02))

# ---- from the sheet: what the grain is made of is cut from the face behind it
drawn, mesh, shut = grains(sheet)
man = checked(sheet, drawn, mesh, shut)
for u in ROUND:
    behind = ball(1.10 * u, TOP - 0.02, 0.2)
    assert (man ^ behind).volume() < 0.75 * (sheet ^ behind).volume(), "the graver's cut is left behind the grain"
aside = ball((1.6, 0.0), TOP - 0.02, 0.2)
assert abs((man ^ aside).volume() - (sheet ^ aside).volume()) < 1e-6, "and nowhere else"

# ---- from posts: the post is rolled over into the grain, and the face is left alone
posts = sheet + union([m3d.Manifold.cylinder(0.55, 0.21, 0.21, 64).translate((*(0.80 * u), TOP - 0.01)) for u in ROUND])
drawn, mesh, shut = grains(posts)
man = checked(posts, drawn, mesh, shut)
below = m3d.Manifold.cube((5.0, 5.0, 1.0), True).translate((0, 0, TOP - 0.52))
assert abs((man ^ below).volume() - (posts ^ below).volume()) < 2e-3, "no cut: the post holds the gold"

# ---- no gold to be had: refused by name, never drawn from nothing
bare = m3d.Manifold.cylinder(1.2, 0.72, 0.72, 180).translate((0, 0, TOP - 1.2)) - GEM
try:
    grains(bare)
    raise AssertionError("raised grains out of nothing")
except claws.ClawError as e:
    assert "no gold" in str(e), e

print("test_stone_grains: OK")
