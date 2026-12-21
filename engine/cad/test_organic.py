"""Run: cd engine/cad && uv run python -P test_organic.py  (offline, synthetic, about a minute)

engine/cad/organic.py (track I, ledger #65): the organic lattice is deterministic for a seed, fills any closed outline
with a net noded into its rails (no loose end), and builds ONE watertight solid whose wires keep their gauge and
whose nodes are fused smooth (no crease); the intent reads "vein filigree" into it and the plan builds it.
"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import math  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # engine/: `cad` as a package

from shapely.geometry import LineString, Point, Polygon  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from cad import organic as G  # noqa: E402

a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
OVAL = np.c_[5 * np.cos(a), 3.5 * np.sin(a)]

# 1. the web: deterministic, every net end in metal, cells at the asked size, openings castable
w1 = G.web(OVAL, cell=1.5, seed=3)
w2 = G.web(OVAL, cell=1.5, seed=3)
w3 = G.web(OVAL, cell=1.5, seed=4)
assert w1.meta == w2.meta and all(np.array_equal(x.P, y.P) for x, y in zip(w1.wires, w2.wires)), "seeded: repeatable"
assert any(not np.array_equal(x.P, y.P) for x, y in zip(w1.wires, w3.wires)), "another seed, another web"


def ends_and_openings(w, region):
    """Every open net stroke ends on other metal; the openings (region less the wires) as polygons."""
    rail = LineString(np.vstack([region, region[:1]]))
    lines = [(x, LineString(np.vstack([x.P, x.P[:1]]) if x.closed else x.P)) for x in w.wires]
    for x, _ in lines:
        if x.kind != "net" or x.closed:
            continue
        others = unary_union([g for y, g in lines if y is not x] + [rail])
        for end in (x.P[0], x.P[-1]):
            assert others.distance(Point(end)) < 0.02, f"a net end in the air at {end}"
    metal = unary_union([g.buffer(x.d / 2) for x, g in lines])
    op = Polygon(region).difference(metal)
    return [p for p in getattr(op, "geoms", [op]) if p.area > 1e-4]


net = [x for x in w1.wires if x.kind == "net"]
cells = ends_and_openings(w1, OVAL)
eq = [2 * math.sqrt(p.area / math.pi) for p in cells]
assert 0.9 < np.median(eq) < 2.0, f"openings near the asked 1.5 cell less the wire: median Ø {np.median(eq):.2f}"
inscribed = [p.buffer(-G.HOLE_MIN / 2).area > 0 for p in cells]
assert np.mean(inscribed) > 0.9, f"openings castable (a {G.HOLE_MIN} disc fits): {np.mean(inscribed):.2f}"
# KOCANLı's style: overlapping arcs, each end stopping on a wire (T) or crossing it (X); no sliver openings
wa = G.web(OVAL, cell=2.0, seed=3, style="arcs")
assert wa.meta == G.web(OVAL, cell=2.0, seed=3, style="arcs").meta, "arcs: seeded, repeatable"
ca = ends_and_openings(wa, OVAL)
ins = np.mean([p.buffer(-G.HOLE_MIN / 2).area > 0 for p in ca])
assert len(ca) >= 8 and ins > 0.6, f"arcs: {len(ca)} openings, {ins:.2f} castable"
pin = np.mean([p.buffer(-G.TINY / 2).area == 0 for p in ca])   # an acute corner's tip (the node fillet fills most)
assert pin <= 0.1, f"pinholes {pin:.2f}"
print(f"arcs web: {wa.meta['strokes']} arcs, {len(ca)} openings, {100 * ins:.0f} % take a {G.HOLE_MIN} disc")
try:
    G.web(OVAL, cell=0.7)
    raise AssertionError("a cell under wire + 0.5 must be refused")
except ValueError:
    pass
print(f"web: {w1.meta['seeds']} seeds, {w1.meta['net_edges']} edges in {w1.meta['strokes']} strokes, "
      f"{len(cells)} cells (median Ø {np.median(eq):.2f})")

# 2. the solid: one watertight body, its genus the cells, the gauge kept, the nodes smooth
b = G.build(w1, voxel=0.045)
m = b.mesh
assert m.is_watertight and b.meta["fragments_dropped"] == 0 and len(m.split(only_watertight=False)) == 1, "one body"
assert abs(b.meta["genus"] - len(cells)) <= max(2, 0.1 * len(cells)), f"genus {b.meta['genus']} vs {len(cells)} cells"
F = G.Tubes([G.Wire(np.c_[x.P, np.zeros(len(x.P))], x.d, x.kind, x.closed) for x in w1.wires])
segs = np.argsort(F.cid, kind="stable")
assert np.abs(F.field(m.vertices[::50], segs)).max() < 2e-3, "every vertex on the exact surface"
# the wire's gauge: a section across the middle of a long net wire is a 0.30 circle
best = (0.0, None, None)   # the net point farthest from every other wire: a plain stretch, away from any node
for x in net:
    rest = unary_union([LineString(np.vstack([y.P, y.P[:1]]) if y.closed else y.P) for y in w1.wires if y is not x])
    for i in range(2, len(x.P) - 2):
        dd = rest.distance(Point(x.P[i]))
        if dd > best[0]:
            best = (dd, x, i)
_, long, i = best
t = long.P[i + 1] - long.P[i - 1]
t = np.r_[t / np.linalg.norm(t), 0.0]
o = np.r_[long.P[i], 0.0]
s = m.section(plane_origin=o, plane_normal=t)
V = s.vertices[np.linalg.norm(s.vertices - o, axis=1) < 0.4]
dia = 2 * float(np.median(np.linalg.norm(V - o, axis=1)))
assert abs(dia - 0.30) < 0.02, f"net wire Ø {dia:.3f}"
# smooth nodes: the blend turns every node into a fillet. A wire's own turn between neighbouring faces is ~ voxel / r
# (17° at 0.045 on a 0.15 radius); a hard union of the same tubes creases at every node (p99.9 near 60°)
ang = np.degrees(m.face_adjacency_angles)
hard = G.build(w1, voxel=0.045, blend=1e-6).mesh
ang_h = np.degrees(hard.face_adjacency_angles)
p_ours, p_hard = np.percentile(ang, 99.9), np.percentile(ang_h, 99.9)
assert p_ours < 35 and p_ours < 0.6 * p_hard, f"creases at the nodes: p99.9 {p_ours:.1f}° (hard union {p_hard:.1f}°)"
assert np.degrees(m.face_angles.min(1)).min() > 1.0 and np.percentile(np.degrees(m.face_angles.min(1)), 1) > 15, \
    "no marching-cubes slivers left after the relaxation"
print(f"solid: {len(m.faces)} faces, genus {b.meta['genus']}, wire Ø {dia:.3f}, face turn p99.9 {p_ours:.1f}° "
      f"(hard union {p_hard:.1f}°)")

# 3. surfaces: the same generator on a dome and a shank panel
d = G.dome_lattice(r=2.5, cell=1.2, voxel=0.045, core=False)
assert d.mesh.is_watertight and abs(np.linalg.norm(d.mesh.vertices, axis=1).max() - 2.5 - 0.25) < 0.05
assert d.meta["genus"] > 10, "an open lattice dome"
# 011's centre: the net fused onto a ball (no opening through it: genus 0), the wires standing a wire proud
db = G.dome_lattice(r=2.76, cell=1.1, voxel=0.045)
rr = np.linalg.norm(db.mesh.vertices, axis=1)
assert db.mesh.is_watertight and db.meta["genus"] == 0 and db.manifold.volume() > 4 / 3 * math.pi * 2.6 ** 3
assert abs(np.percentile(rr[db.mesh.vertices[:, 2] > 0.5], 99) - (2.76 + 0.125)) < 0.03
p = G.panel_lattice(R=9.5, arc_deg=40, width=4.0, cell=1.3, voxel=0.045)
r = np.hypot(p.mesh.vertices[:, 0], p.mesh.vertices[:, 2])
assert p.mesh.is_watertight and abs(r.min() - (9.5 - 0.3)) < 0.05 and abs(r.max() - (9.5 + 0.3)) < 0.05
print(f"open dome r 2.5: genus {d.meta['genus']}; 011's ball dome: genus {db.meta['genus']}; shank panel: genus "
      f"{p.meta['genus']}")

# 4. the reading -> intent -> plan: "vein filigree" on a leaf drop builds one pendant body with its bail
import design_spec as D  # noqa: E402
from cad import intent as I, plan as PL  # noqa: E402
sp = D.from_dict({"piece": {"category": "pendant", "type": "pendant.drop"}, "motifs": ["custom:leaf"],
                  "techniques": ["openwork.organic_lattice"], "openwork": True, "symmetry": "none",
                  "notes": "a leaf drop of organic vein filigree"})
assert I.organic_lattice_reading(sp)
sp2 = D.from_dict({"piece": {"category": "pendant", "type": "pendant.drop"}, "symmetry": "none",
                   "notes": "a skeleton leaf, Voronoi-like web of fine wire"})
assert I.organic_lattice_reading(sp2), "said in words"
it = I.design_intent(sp, None)
e = it.element("lattice")
assert e.template == "ornament.organic_lattice" and e.params["kind"] == "leaf" and e.params["bail"]
e.params.update({"length": 14.0, "width": 7.0, "cell": 1.4})   # a small one: the test's minute
asm, rep = PL.build(it)
pm = PL.to_mesh(asm)
assert pm.is_watertight and len(pm.split(only_watertight=False)) == 1, "lattice, veins and bail: one body"
assert pm.extents[1] > 14.0 + 2.0, "the bail loop above the stem"
print(f"intent -> plan: {it.archetype}, {len(pm.faces)} faces, {pm.volume:.1f} mm³")
print("organic lattice: all checks passed")
