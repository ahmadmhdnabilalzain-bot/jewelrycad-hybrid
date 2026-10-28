"""Self-check for engine/cad/fit.py (track F, #293): synthetic references, no network, no Tripo.

    cd engine/cad && uv run python test_fit.py
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE.parent), str(ENGINE)]

import cadquery as cq  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

import design_spec as D  # noqa: E402
import seats  # noqa: E402
from cad import fit as F  # noqa: E402
from cad.types import Ref  # noqa: E402

ID = 17.32
R_in, R_out, W = ID / 2, ID / 2 + 1.6, 2.4


def mesh_of(wp):
    return seats.manifold_to_trimesh(seats.cq_to_manifold(wp, 0.01, 0.2))


def band(r_out=R_out, w=W, y=0.0):
    return cq.Workplane("XZ").workplane(offset=-y).circle(r_out).circle(R_in).extrude(w / 2, both=True)


def spec(stones, symmetry="mirror"):
    return D.from_dict({"piece": {"category": "ring", "type": "ring.cluster"}, "stones": stones,
                        "shank": {"style": "shank.plain", "profile": "profile.d_shape"}, "symmetry": symmetry})


# 1. a plain band: the profile is flat all round, no head, symmetric both ways, no stones
plain = mesh_of(band())
f = F.fit(Ref(spec=None, mesh=plain, id_mm=ID))
t = np.asarray(f.profile.t)
assert np.nanmax(np.abs(t - 1.6)) < 0.08, t
assert np.nanmax(np.abs(np.asarray(f.profile.w) - W)) < 0.08
assert f.head.left_deg == 0 and f.head.right_deg == 0, f.head
assert f.symmetry["x"] > 0.95 and f.symmetry["y"] > 0.95, f.symmetry
assert all(len(a.theta) >= 3 for a in f.arms) and len(f.arms) == 2, [len(a.theta) for a in f.arms]  # one per side
assert f.silhouettes["front"]["holes"] == 1  # the finger hole
assert abs(F.estimate_id(F.samples(plain)[0]) - ID) < 0.1

# 2. a cluster head of three flat oval plates (stones Tripo melted into metal) on a block: the plates are found
#    as ovals at their centres with their sizes; the reading says 3 ovals of width 2.6
L_, W_ = 3.6, 2.6
head = cq.Workplane("XY").workplane(offset=R_out - 0.6).rect(11.0, 4.0).extrude(2.6)
ring = band().union(head)
xs = (-3.9, 0.0, 3.9)
for x in xs:
    ring = ring.union(cq.Workplane("XY").workplane(offset=R_out + 2.0).center(x, 0).ellipse(W_ / 2, L_ / 2)
                      .extrude(0.35))
m = mesh_of(ring)
sp = spec([{"role": "centre", "shape": "oval", "count": 3, "arrangement": "row", "setting": "prong",
            "size_rel": W_ / ID}])
f = F.fit(Ref(spec=sp, mesh=m, id_mm=ID))
assert 25 < f.head.left_deg < 60 and 25 < f.head.right_deg < 60, f.head
assert abs(f.head.top_mm - (1.6 + 2.0 + 0.35)) < 0.1, f.head.top_mm
found = sorted(f.stones, key=lambda s: s.position[0])
for s, x in zip(found, xs):
    assert abs(s.position[0] - x) < 0.25 and abs(s.position[1]) < 0.25, s.position
    assert abs(s.position[2] - (R_out + 2.35)) < 0.1, s.position
    assert s.shape == "oval" and abs(s.size_mm[0] - L_) < 0.5 and abs(s.size_mm[1] - W_) < 0.4, s.size_mm
    assert s.direction[2] > 0.99 and abs(abs(s.x_axis[1]) - 1) < 0.05, (s.direction, s.x_axis)  # long axis along Y
    assert s.source == "plate" and s.group == 0
assert F.Fit.to_dict(f)["stones"][0]["source"] == "plate"

# 3. the hidden side: only the +X plate exists (Tripo lost the others); a mirror-symmetric reading of 2 stones
#    completes the -X one by mirror, never invents a third
one = band().union(head).union(cq.Workplane("XY").workplane(offset=R_out + 2.0).center(3.9, 0)
                               .ellipse(W_ / 2, L_ / 2).extrude(0.35))
sp2 = spec([{"role": "side", "shape": "oval", "count": 2, "arrangement": "row", "setting": "prong",
             "size_rel": W_ / ID}])
f = F.fit(Ref(spec=sp2, mesh=mesh_of(one), id_mm=ID))
src = sorted((round(s.position[0], 1), s.source) for s in f.stones)
assert len(src) == 2 and src[0][1] == "mirror" and abs(src[0][0] + 3.9) < 0.3 and src[1][1] == "plate", src

# 4. a split shank: two wires on each side merge into one band at the bottom; arms() follows both
split = band(w=2.0)
for y in (-2.0, 2.0):
    wire = cq.Workplane("XZ").workplane(offset=-y).circle(R_in + 1.2).circle(R_in).extrude(0.5, both=True)
    split = split.union(wire.intersect(cq.Workplane("XY").box(30, 30, 30).translate((0, 0, 15 + 2))))
f = F.fit(Ref(spec=None, mesh=mesh_of(split), id_mm=ID))
assert f.arms_at(45) >= 3, [(a.side, min(a.theta), max(a.theta), np.mean(a.y)) for a in f.arms]  # 2 wires + band
assert f.arms_at(170) == 1
assert max(f.profile.strands) >= 2

# 5. exact CAD (track F bar, F1): a modelled brilliant on the band is read off its table, girdle centre and width
#    to 0.01 mm; the same piece turned 6 deg about the finger axis is measured back in its own mirror frame
d = 3.0
gem = seats.manifold_to_trimesh(seats.place(seats.round_brilliant(d), seats.frame_at([0, 0, R_out + 0.4], [0, 0, 1])))
ring = mesh_of(band().union(cq.Workplane("XY").workplane(offset=R_out - 0.5).circle(1.2).extrude(1.0)))
both = seats.manifold_to_trimesh(seats.trimesh_to_manifold(ring) + seats.trimesh_to_manifold(gem))
tb = F.table_stones(both)
girdle = R_out + 0.4 + seats.GEM["girdle"] * d / 2
assert len(tb) == 1 and abs(tb[0].size_mm[0] - d) < 0.01 and np.linalg.norm(np.subtract(tb[0].position, (0, 0, girdle))) < 0.01, tb
sp1 = spec([{"role": "centre", "shape": "round", "count": 1, "arrangement": "single", "setting": "prong",
             "size_rel": d / ID}])
f = F.fit(Ref(spec=sp1, mesh=both, id_mm=ID), use_photo=False)
assert len(f.stones) == 1 and f.stones[0].exact and abs(f.symmetry["frame_turn_deg"]) < 0.3, (f.stones, f.symmetry)
assert not f.missing_params(sp1) and not f.filled, f.missing_params(sp1)
turned = F._turn_y(both, 6.0)  # exact CAD stays in its own frame: the plane is reported, the stone read where it is
f = F.fit(Ref(spec=sp1, mesh=turned, id_mm=ID), use_photo=False)
assert abs(abs(f.symmetry["plane_deg"]) - 6.0) < 0.3 and f.symmetry["frame_turn_deg"] == 0, f.symmetry
want = F._turn_y(trimesh.Trimesh([[0, 0, girdle]], []), 6.0).vertices[0]
assert np.linalg.norm(np.subtract(f.stones[0].position, want)) < 0.01, (f.stones[0].position, want)

# 6. a stone melted into an exact flat plate (F3): its own outline, not a table's
plate = band().union(head).union(cq.Workplane("XY").workplane(offset=R_out + 2.0).ellipse(W_ / 2, L_ / 2).extrude(0.35))
pl = [s for s in F.table_stones(mesh_of(plate)) if s.source == "plate"]
assert len(pl) == 1 and abs(max(pl[0].size_mm) - L_) < 0.02 and abs(min(pl[0].size_mm) - W_) < 0.02, pl
assert np.linalg.norm(np.subtract(pl[0].table, (0, 0, R_out + 2.35))) < 0.01, pl[0].table

# 7. melted stones and sketch caps (F2a, F3): the cap grid's offsets cover each map axis on its own; a cap read at two
#    scales or grid phases has one place (all its readings averaged); a melee-sized cap read on a centre stone's table
#    is not a stone (sized by the reading's width when the apex read is a facet alone); a lump that does not stand
#    proud of the metal round it is not a measured stone, a dome that does is
for ax in (0, 1):
    assert sorted(p[ax] for p in F.CAP_PHASES) == sorted(F.CAP_PHASES[i][0] for i in range(len(F.CAP_PHASES)))
cen = F.StoneFit("round", (2.6, 2.6), (0.0, 0.0, 18.4), (0.0, 0.0, 1.0), None, "apex-plate", 0.9, 0)
mel = F.StoneFit("round", (1.6, 1.6), (2.5, 1.0, 18.1), (0.0, 0.0, 1.0), None, "plate", 0.9, 1)
halo = F.StoneFit("round", (1.6, 1.6), (4.9, 0.0, 17.6), (0.0, 0.0, 1.0), None, "cap", 0.9, 1)
assert len(F._dedupe([mel, cen, halo], {})) == 3  # the apex read alone (2.6 mm) is too small to hold the melee
kept = F._dedupe([mel, cen, halo], {0: 8.1})  # the reading's 8.1 mm centre: the melee on its table goes, the halo stays
assert mel not in kept and cen in kept and halo in kept, kept
mel0 = F.StoneFit("round", (1.6, 1.6), (2.5, 1.0, 18.1), (0.0, 0.0, 1.0), None, "cap", 0.9, 0)  # a cap, group 0
kept = F._dedupe([mel0, cen, halo], {0: 8.1})  # not sized as the centre itself: the apex read stays
assert cen in kept and mel0 not in kept, kept
blob = F.StoneFit("round", (19.9, 16.9), (0.0, 0.0, 15.7), (0.0, 0.0, 1.0), None, "cap", 0.9, None)
assert cen in F._dedupe([blob, cen], {0: 8.1})  # a whole head read as one cap never takes the apex read's place
patch = F.StoneFit("round", (8.0, 3.7), (-9.0, 0.0, 7.2), (-0.74, 0.0, 0.68), None, "cap", 0.9, None)
pave = F.StoneFit("round", (1.2, 1.2), (-8.9, -0.5, 7.0), (-0.74, 0.0, 0.68), None, "table", 1.0, None, exact=True)
assert pave in F._dedupe([patch, pave], {})  # a pavé patch read as one cap holds no stone; an exact table stays
raw = [(np.array([x, 0.0, 10.0]), np.array([x, 0.0, 9.5]), np.array([0.0, 0.0, 1.0])) for x in (-0.1, 0.0, 0.1, 0.05)]
raw.append((np.array([1.5, 0.0, 10.0]), np.array([1.5, 0.0, 9.5]), np.array([0.0, 0.0, 1.0])))  # the next stone
one = F._consensus(F.StoneFit("round", (1.2, 1.2), (0.1, 0.0, 9.5), (0.0, 0.0, 1.0), None, "cap", 0.9, 0,
                              table=(0.1, 0.0, 10.0)), 1.2, raw)
assert abs(one.table[0] - 0.0125) < 1e-3 and abs(one.position[0] - 0.0125) < 1e-3, one
g = np.linspace(-2, 2, 81)
P = np.array([(u, v, 0.0) for u in g for v in g])
lump = F.StoneFit("round", (2.0, 2.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), None, "cap", 0.9, 0, table=(0.0, 0.0, 0.1))
dome = F.StoneFit("round", (2.0, 2.0), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), None, "cap", 0.9, 0, table=(0.0, 0.0, 0.6))
assert F._proud(P, lump) < F.CAP_PROUD * 2.0 < F._proud(P, dome)

print("test_fit: all checks passed")
