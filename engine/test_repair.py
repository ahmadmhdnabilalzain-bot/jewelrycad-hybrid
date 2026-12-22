"""Run: uv run python engine/test_repair.py  (synthetic only, no downloads, < 30 s)"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import trimesh

from repair import (_ok, decimate_clean, drop_debris, drop_floor_sheets, find_floor_sheets, is_closed_2manifold,
                    repair, to_manifold, voxel_or_manifold_remesh, weld)

t0 = time.time()

# 1. The spec case: two overlapping boxes + a debris triangle + a floor plane → one watertight solid.
a = trimesh.creation.box((10, 4, 4))                                   # 160 mm³
b = trimesh.creation.box((4, 4, 10))                                   # 160 mm³, overlaps a by 64 mm³
debris = trimesh.Trimesh([[30, 30, 30], [30.2, 30, 30], [30, 30.2, 30]], [[0, 1, 2]])
floor = trimesh.Trimesh([[-20, -20, -6], [20, -20, -6], [20, 20, -6], [-20, 20, -6]], [[0, 1, 2], [0, 2, 3]])
bead = trimesh.creation.icosphere(subdivisions=2, radius=0.3).apply_translation([0, 0, 5.2])  # 0.11 mm³, touches b
lonely = trimesh.creation.icosphere(subdivisions=2, radius=0.3).apply_translation([0, 15, 0])  # 0.11 mm³, isolated
raw = trimesh.util.concatenate([a, b, debris, floor, bead, lonely])

fixed, rep = repair(raw)
print(rep)
assert rep['watertight'] and fixed.is_watertight, rep
assert rep['shells_out'] == 1, rep
assert rep['path'] == 'manifold-union', rep
assert rep['floor_removed'] and rep['floor_sheets'][0]['dropped_components'] == 1, rep
assert rep['debris']['dropped_open_scraps'] == 1 and rep['debris']['dropped_small_closed'] == 1, rep
assert rep['debris']['kept_small_touching'] == 1, rep
assert abs(rep['volume_mm3'] - 256) < 0.5, rep          # union, not the 320 sum; + the bead under 0.15
assert fixed.bounds[0][2] > -5.1 and fixed.bounds[1][1] < 3, fixed.bounds  # plane, debris and lonely bead gone

# 2. A floor sheet FUSED to the piece (two-sided plate overlapping the bottom) is cut off, capped.
ring = trimesh.creation.annulus(r_min=8.5, r_max=10, height=2, sections=96)  # axis z, ring stands on y
ring.apply_translation([0, 10, 0])                                           # bottom at y = 0
plate = trimesh.creation.box((30, 0.3, 30)).apply_translation([0, 0.05, 0])  # floor, y -0.1..0.2
assert find_floor_sheets(trimesh.util.concatenate([ring, plate]))
fixed, rep = repair(trimesh.util.concatenate([ring, plate]))
print(rep)
assert rep['watertight'] and rep['shells_out'] == 1 and rep['floor_removed'], rep
assert rep['floor_trim'][0]['trimmed'], rep
assert fixed.extents[0] < 21 and fixed.bounds[0][1] > 0.2, fixed.bounds  # plate gone, ring kept
assert abs(rep['volume_mm3'] - to_manifold(ring).volume()) < 2.5, rep   # only the sliver under the cut (y < 0.29) is lost

# 3. No false floor: a lone ring has none, and a flat-lying piece is never cut.
assert not find_floor_sheets(ring)
assert not find_floor_sheets(trimesh.creation.box((20, 0.4, 20)))

# 4. Remesh path: an open, non-manifold box (a small hole too big for trimesh to fill, and a fin: a face on an
#    edge shared by three faces) is rebuilt on a voxel grid.
box = trimesh.creation.box((6, 6, 6))
v, f = trimesh.remesh.subdivide_to_size(box.vertices, box.faces, max_edge=0.08)
hole = np.linalg.norm(v[f].mean(axis=1) - [3, 0, 0], axis=1) < 0.06
fin = [[f[0][0], f[0][1], len(v)]]
broken = trimesh.Trimesh(np.vstack([v, [[-3, -4, -4]]]), np.vstack([f[~hole], fin]), process=False)
man, r = voxel_or_manifold_remesh(broken, pitch=0.05)
print(r, man.volume())
assert not _ok(to_manifold(broken))  # never handed to manifold3d (#93)
assert man.status().name == 'NoError' and abs(man.volume() - 216) / 216 < 0.02, man.volume()
fixed, rep = repair(broken)
# its hole is small, so repair() caps it and keeps the exact faces instead of rebuilding them in voxels (GEOM-02)
assert rep['union']['capped_components'] == 1 and abs(rep['volume_mm3'] - 216) < 0.1 and rep['watertight'], rep

# 5. Weld drops degenerate and duplicate faces; debris keeps a big open shell (a half-shank to stitch).
dirty = trimesh.Trimesh(np.vstack([a.vertices, [(a.vertices[0] + a.vertices[1]) / 2]]),  # zero-area sliver
                        np.vstack([a.faces, a.faces[:1], [[0, 0, 1]], [[0, 1, 8]]]), process=False)
w, s = weld(dirty)
assert s['degenerate_faces'] == 1 and s['zero_area_faces'] == 1 and s['duplicate_faces'] == 1, s
assert s['nonmanifold_edges'] == 1 and len(w.faces) == 13, s  # the sliver makes edge 0-1 non-manifold
half = trimesh.Trimesh(a.vertices, a.faces[:6], process=False)  # open, 40+ mm²
kept, d = drop_debris(half)
assert len(kept.faces) == 6, d
assert drop_floor_sheets(a)[1] == []

# 6. Only closed 2-manifolds reach manifold3d (it can segfault rejecting open shells: 03.stl, #93)
assert is_closed_2manifold(a.faces) and is_closed_2manifold(a.faces[:, ::-1])  # inside-out is still closed
assert not is_closed_2manifold(a.faces[:-1]) and not is_closed_2manifold(np.vstack([a.faces, a.faces[:1]]))
assert is_closed_2manifold(np.vstack([a.faces, a.faces + len(a.vertices)]))  # two closed shells
shared = np.vstack([a.faces, a.faces[:, ::-1]])  # every edge used twice each way: manifold3d accepts it (empty)
assert is_closed_2manifold(shared)
assert to_manifold(trimesh.Trimesh(a.vertices, shared, process=False)).status().name == 'NoError'
assert not is_closed_2manifold(np.vstack([a.faces[:-1], [[0, 0, 1]]]))
assert _ok(to_manifold(a)) and not _ok(to_manifold(half))

# 7. A closed surface with an edge shared by 4 faces (two parts touching along an edge, as in designer bangle EE1
#    and the dragon) goes to manifold3d as it is, never to the voxel remesh, which split EE1 into 3 bodies and
#    left sealed resin pockets in the dragon (issue #105).
c1 = trimesh.creation.box((1, 1, 1)).apply_translation([0.5, 0.5, 0.5])
c2 = trimesh.creation.box((1, 1, 1)).apply_translation([1.5, 1.5, 0.5])   # shares the edge x = y = 1
touch, _ = weld(trimesh.util.concatenate([c1, c2]))
assert is_closed_2manifold(touch.faces)
fixed, rep = repair(trimesh.util.concatenate([c1, c2]), floor=False)
assert rep['path'] == 'manifold-union' and rep['union']['rejected_components'] == 0, rep
assert abs(rep['volume_mm3'] - 2.0) < 1e-6, rep  # exact: no voxel rounding

# 8. Decimation keeps shells, genus and volume, or is skipped. An unguarded quadric pass closed 150 of EE1's 2182
#    handles while keeping 1 shell and the volume within 0.4 % (issue #105); a stand-in quadric pass that seals a
#    Ø0.04 tunnel the same way must be rejected, and manifold3d's simplify, which keeps the tunnel, used instead.
import fast_simplification
import manifold3d as m3
import repair as R
bored = (m3.Manifold.cube([5, 5, 5], True) - m3.Manifold.cylinder(6, 0.02, 0.02, 8, True)).refine(8)
sealed = R.from_manifold(m3.Manifold.cube([5, 5, 5], True))
real_simplify = fast_simplification.simplify
fast_simplification.simplify = lambda v, f, **kw: (np.asarray(sealed.vertices, np.float32), sealed.faces)
try:
    dec, r = decimate_clean(bored, max_faces=500)
finally:
    fast_simplification.simplify = real_simplify
assert bored.genus() == 1 and dec.genus() == 1 and len(dec.decompose()) == 1, (r, dec.genus())
assert r['decimated'] == 'manifold-simplify' and dec.num_tri() <= 500, r
assert abs(dec.volume() - bored.volume()) <= 0.005 * bored.volume(), r

# 9. GEOM-05: a thin flat plate on a ring's head (a coin, a name-plate) is no photo floor: the ring reaches past it.
lying = trimesh.creation.annulus(r_min=8.5, r_max=10, height=3, sections=96)
neck = trimesh.creation.box((3, 3, 3)).apply_translation([0, 11, 0])
for w, d, t in ((14, 14, 0.5), (10, 8, 0.6)):
    head = trimesh.creation.box((w, t, d)).apply_translation([0, 12.5, 0])
    fixed, rep = repair(trimesh.util.concatenate([lying, neck, head]))
    assert not rep['floor_sheets'] and fixed.bounds[1][1] > 12.5 + t / 2 - 1e-3, (rep, fixed.bounds)

# 10. GEOM-02: one open hole in a closed ring. The ring comes back whole; an opening too wide to close raises, and
#     never comes back as the dust its skin leaves ("watertight", 0.4 of 620 mm3).
whole = lying.subdivide_to_size(0.4)
for r in (0.45, 1.2, 1.4):
    hole = np.linalg.norm(whole.triangles_center - [10, 0, 0], axis=1) < r
    assert hole.any()
    fixed, rep = repair(trimesh.Trimesh(whole.vertices, whole.faces[~hole], process=False), floor=False)
    assert rep['watertight'] and rep['shells_out'] == 1 and abs(rep['volume_mm3'] / whole.volume - 1) < 0.01, (r, rep)
# a cut body and its lid as a separate sheet: two open shells that close each other, so neither is capped alone
box2 = trimesh.creation.box((6, 6, 6)).subdivide_to_size(0.5)
top = box2.triangles_center[:, 2] > 2.99
lid = trimesh.Trimesh(box2.vertices, box2.faces[top], process=True).apply_translation([0, 0, 0.01])
fixed, rep = repair(trimesh.util.concatenate([trimesh.Trimesh(box2.vertices, box2.faces[~top], process=True), lid]),
                    floor=False)
assert rep['path'].startswith('voxel-remesh') and abs(rep['volume_mm3'] / 216 - 1) < 0.03, rep
gone = (np.linalg.norm(whole.triangles_center[:, :2], axis=1) > 9.9) & (whole.triangles_center[:, 1] > 0)  # half the outside
try:
    _, rep = repair(trimesh.Trimesh(whole.vertices, whole.faces[~gone], process=False), floor=False)
    raise AssertionError(rep)
except RuntimeError as e:
    assert 'lost the piece' in str(e), e

dt = time.time() - t0
print(f'ok in {dt:.1f} s')
assert dt < 30, dt
