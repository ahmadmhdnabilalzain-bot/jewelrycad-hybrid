"""Checks for engine/detail_metrics.py (ledger #57, issue #280). Plain asserts; run: uv run python engine/test_detail_metrics.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import numpy as np
import trimesh

import detail_metrics as D

# 1. chord estimate on a faceted cylinder: exact (sag = R (1 - cos(pi/n)) for n sides), up to the estimator's 1.5x on
# the triangulated sides; finer facets always read smaller
prev = None
for n in (16, 64, 256):
    m = D.measure(trimesh.creation.cylinder(radius=1.0, height=2.0, sections=n))
    true_um = (1 - np.cos(np.pi / n)) * 1e3
    assert true_um * 0.9 <= m['chord_um']['p95'] <= true_um * 1.6 + 0.05, (n, true_um, m['chord_um'])
    # a long side along the straight ruling is not a detail edge: the facet size across the curvature is
    assert abs(m['detail_edge_mm']['p95'] - 2 * np.sin(np.pi / n)) < 1e-3, (n, m['detail_edge_mm'])
    assert prev is None or m['chord_um']['p95'] < prev
    prev = m['chord_um']['p95']

# 2. on a sphere the estimate stays within 2x of the exact distance to the surface (chord_error_vs)
for s in (3, 4, 5):
    sp = trimesh.creation.icosphere(subdivisions=s, radius=1.0)
    exact = D.chord_error_vs(sp, lambda p: np.linalg.norm(p, axis=1) - 1.0, n=50_000)
    est = D.measure(sp)['chord_um']['p95']
    assert exact['p95'] / 2 <= est <= exact['p95'] * 2, (s, est, exact)

# 3. designed creases are not curvature: a box has no chord error and no fine detail
box = D.measure(trimesh.creation.box((2, 3, 4)))
assert box['chord_um']['p95'] == 0 and box['detail_edge_mm']['n'] == 0 and box['faces'] == 12
assert abs(box['stl_mb'] - (84 + 50 * 12) / 2**20) < 0.01

# 4. a bead (Ø0.45 mm, CONVENTIONS §3) is fine detail; a coarse one fails the printer bar, a fine one passes
coarse = D.measure(trimesh.creation.icosphere(subdivisions=1, radius=0.225))
fine = D.measure(trimesh.creation.icosphere(subdivisions=4, radius=0.225))
assert coarse['detail_edge_mm']['n'] > 0 and fine['detail_edge_mm']['p95'] < coarse['detail_edge_mm']['p95']
assert not D.printer_ready(coarse)['pass'] and D.printer_ready(fine)['pass'], (coarse, fine)
assert fine['resolvable_mm'] == round(D.FEATURE_EDGES * fine['detail_edge_mm']['p95'], 3)

# 5. part C axis 'detail': a decimated copy of the designer's file is worse; the same file is not
ref_mesh = trimesh.creation.icosphere(subdivisions=6, radius=8.0)
ref = D.measure(ref_mesh)
dec = D.measure(ref_mesh.simplify_quadric_decimation(face_count=len(ref_mesh.faces) // 10))
assert D.not_worse(ref, ref)['pass']
nw = D.not_worse(dec, ref)
assert not nw['pass'] and 'faces_per_mm2' in nw['worse'] and 'chord_um' in nw['worse'], nw

# 6. the designer floor (median designer file) and the deliverable face budget
assert D.floor_check({'faces_per_mm2': 689.4, 'chord_um': {'p95': 0.72}, 'detail_edge_mm': {'p95': 0.03},
                      'resolvable_mm': 0.09})['pass']                                   # H1's main STL (phase3-jobs-v3)
light = {'faces_per_mm2': 82.987, 'chord_um': {'p95': 10.22}, 'detail_edge_mm': {'p95': 0.1296}, 'resolvable_mm': 0.389,
         'turn_deg': 19.64}                                     # H1's 5 MB light STL, the founder's "not detailed"
fc = D.floor_check(light)
assert not fc['pass'] and set(fc['worse']) == {'faces_per_mm2'}, fc
assert not D.printer_ready(light)['pass']
assert D.DELIVER_FACES >= 2_276_534  # the largest designer file in training-data-v1 (011.stl)

# 7. the CAD tessellation standard (issue #280 item 1): segments() keeps every facet within CAD_CHORD_MM of the circle
# and within CAD_ANG_DEG of turn, or at most CAD_MIN_EDGE_MM wide on small radii; manifold3d's implicit circles follow
import manifold3d as m3d

for r in (0.175, 0.4, 0.6, 1.0, 3.0, 8.6, 12.0):
    n = D.segments(r, multiple=4)
    step = 2 * np.pi / n
    assert r * (1 - np.cos(step / 2)) <= D.CAD_CHORD_MM + 1e-12, (r, n)
    assert np.degrees(step) <= D.CAD_ANG_DEG + 1e-9 or r * step <= D.CAD_MIN_EDGE_MM + 1e-9, (r, n)
    assert n % 4 == 0
assert D.segments(10.0, np.pi) == -(-D.segments(10.0) // 2)   # half the sweep, half the facets
assert m3d.get_circular_segments(0.2) >= 24                      # manifold3d's default gave a Ø0.4 bead 4 facets
ball = m3d.Manifold.sphere(0.2)                                  # an implicit sphere at the CAD standard
mb = D.measure(trimesh.Trimesh(np.asarray(ball.to_mesh().vert_properties)[:, :3], np.asarray(ball.to_mesh().tri_verts)))
assert D.printer_ready(mb)['pass'], mb   # facets narrower than the printer resolves: the bar reads turn_wide_deg
assert mb['turn_deg'] > D.CAD_ANG_DEG >= mb['turn_wide_deg'], mb
assert not D.printer_ready(mb | {'turn_surface_deg': 9.0})['pass']     # wide facets turning 9 deg fail the bar
old = {k: v for k, v in mb.items() if k != 'turn_surface_deg'}           # stored before turn_surface_deg ...
assert not D.printer_ready(old | {'turn_wide_deg': 9.0})['pass']
assert not D.printer_ready({k: v for k, v in old.items() if k != 'turn_wide_deg'})['pass']  # ... the stricter number

# 8. a bead pin at cad_tess (the small-radius relaxation, #280): 7x lighter than at 5 deg, still under the printer bar
import seats as S

for bd in (0.35, 0.4, 0.6):
    tess = S.bead_tess(bd)
    assert tess[0] == D.CAD_CHORD_MM and np.isclose(tess[1], max(np.radians(D.CAD_ANG_DEG), D.CAD_MIN_EDGE_MM / (bd / 2)))
    bead = S._cached("bead", bd, S.RULES["bead_height"], S.RULES["bead_embed"], tess=tess)
    five = S._cached("bead", bd, S.RULES["bead_height"], S.RULES["bead_embed"], tess=S.MELEE_TESS)
    mb = D.measure(S.manifold_to_trimesh(bead))
    assert bead.num_tri() * 3 < five.num_tri(), (bd, bead.num_tri(), five.num_tri())
    assert mb['chord_um']['p95'] <= D.CAD_CHORD_MM * 1e3 and mb['detail_edge_mm']['max'] <= D.CAD_MIN_EDGE_MM, (bd, mb)
    assert mb['turn_wide_deg'] < mb['turn_deg'], (bd, mb)   # the turn over its narrow facets is not graded

# 9. the finest detail is found (issue #280 item 4, the job sheet's 100 % crops): on a band carrying two clusters of
# Ø0.4 beads on top and one at the side, the spots are the bead clusters, in different cells, beads before the band
band = trimesh.creation.annulus(r_min=8.6, r_max=10.0, height=2.0, sections=720)
top = [trimesh.creation.icosphere(subdivisions=3, radius=0.2).apply_translation((dx, dy, 10.05))
       for dx in (-0.6, 0, 0.6) for dy in (-0.4, 0.4)]
side = [trimesh.creation.icosphere(subdivisions=3, radius=0.2).apply_translation((10.05, dy, dz))
        for dz in (-0.6, 0.6) for dy in (-0.4, 0.4)]
band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))   # finger axis Y
piece = trimesh.util.concatenate([band] + top + side)
fm = D.measure(piece, spots=3)
assert 'finest' not in D.measure(piece) and len(fm['finest']) >= 2, fm.get('finest')
c0, c1 = (np.array(s['centre']) for s in fm['finest'][:2])
hits = sorted(['top' if abs(c[2] - 10.05) < 0.6 and abs(c[0]) < 1.2 else 'side' if abs(c[0] - 10.05) < 0.6 else '?'
               for c in (c0, c1)])
assert hits == ['side', 'top'], (hits, fm['finest'])
for s_ in fm['finest'][:2]:
    assert abs(s_['radius_mm'] - 0.2) < 0.05 and np.isclose(np.linalg.norm(s_['normal']), 1, atol=1e-3), s_
top_spot = next(s_ for s_ in fm['finest'] if abs(s_['centre'][0]) < 1.2 and s_['centre'][2] > 9)
assert top_spot['normal'][2] > 0.8, top_spot          # seen from outside the band, along its normal
assert D.measure(trimesh.creation.box((2, 3, 4)), spots=3)['finest'] == []

# 10. a coarse sculpt can't hide behind dense CAD beads (#280): ~145 Ø0.4 beads unioned onto a coarse Ø12 sphere read
# a whole-mesh chord p95 under the printer bar; graded on its own (kept_mask), the sculpt fails it, and printer_ready
# names the region
sculpt = trimesh.creation.icosphere(subdivisions=3, radius=6.0)
dirs = np.random.default_rng(0).normal(size=(400, 3))
dirs = dirs[dirs[:, 2] / np.linalg.norm(dirs, axis=1) > 0.3]
dirs /= np.linalg.norm(dirs, axis=1)[:, None]
paved = S.trimesh_to_manifold(sculpt)
for d in dirs:
    paved = paved + m3d.Manifold.sphere(0.2, D.segments(0.2)).translate(tuple(6.05 * d))
paved = S.manifold_to_trimesh(paved)
kept = D.kept_mask(paved, sculpt)
assert 0.7 * len(sculpt.faces) < kept.sum() < len(sculpt.faces), kept.sum()   # the beads' footprints split a few
pm = D.measure(paved, regions={'sculpt': kept, 'cad': ~kept})
sm, whole = pm['regions']['sculpt'], D.measure(paved)
assert {k: v for k, v in pm.items() if k != 'regions'} == whole            # regions add, never change, the whole
assert whole['chord_um']['p95'] <= D.PRINTER['chord_um'] < sm['chord_um']['p95'], (whole['chord_um'], sm)
assert sm['faces'] == kept.sum() and sm['faces_per_mm2'] < whole['faces_per_mm2'] / 10, sm
assert any(f.startswith('sculpt: chord') for f in D.printer_ready(pm)['fails']), D.printer_ready(pm)
plain = trimesh.util.concatenate([sculpt, trimesh.creation.icosphere(radius=0.2).apply_translation((0, 0, 9))])
assert D.kept_mask(plain, sculpt).sum() == len(sculpt.faces)                # unchanged faces only, every one of them
eb = D.measure(trimesh.creation.box((2, 3, 4)), regions={'none': np.zeros(12, bool)})['regions']['none']
assert eb['faces'] == 0 and eb['chord_um']['p95'] == 0 and D.printer_ready(eb)['pass']

# 11. turn_surface_deg leaves out designed edges and boolean seams, never a skin's noise (#312, DETAIL_RESULTS §9)
# (a) the seam of two unioned Ø10 spheres is one feature line, as long as the true intersection circle
R = 5.0
ball = m3d.Manifold.sphere(R, D.segments(R))
two = D.measure(S.manifold_to_trimesh(ball + ball.translate((2.0, 0, 0))))
assert two['features']['lines'] == 1, two['features']
assert abs(two['features']['length_mm'] - 2 * np.pi * np.sqrt(R * R - 1.0)) < 0.01 * 2 * np.pi * R, two['features']
assert two['turn_surface_deg'] <= D.CAD_ANG_DEG, two
# (b) noise keeps its turn: a jittered sphere and a marching-cubes skin (a Tripo skin's terracing) lose at most 0.5 deg
sp = S.manifold_to_trimesh(ball)
for amp in (0.01, 0.02, 0.04):
    j = sp.copy()
    j.vertices = j.vertices + np.random.default_rng(0).normal(scale=amp, size=j.vertices.shape)
    mj = D.measure(j)
    assert mj['turn_wide_deg'] - mj['turn_surface_deg'] <= 0.5 and mj['features']['share'] < 0.1, (amp, mj)
from skimage.measure import marching_cubes

g = np.arange(-6, 6.1, 0.1)
X, Y, Z = np.meshgrid(g, g, g, indexing='ij')
v, f, _, _ = marching_cubes(np.sqrt(X**2 + Y**2 + Z**2) - R - 0.3 * np.sin(3 * X) * np.sin(3 * Y), 0, spacing=(0.1,) * 3)
mc = D.measure(trimesh.Trimesh(v, f))
assert mc['turn_wide_deg'] > 10 and mc['turn_wide_deg'] - mc['turn_surface_deg'] <= 0.5, mc
# (c) the designer pave dome at the CAD standard: its seat rims (~40 deg, the pavilion angle, under wide dome facets)
# read a wide turn of ~40 deg; off the feature lines the surface is at the CAD standard
import pave_dome as P

pp = P.params_for(16.56)
dome, drep = P.build(pp, "18k")
dome = S.manifold_to_trimesh(P.pave(dome, pp, drep)[0])
md = D.measure(dome)
assert md['turn_wide_deg'] > 30 and md['turn_surface_deg'] <= 1.1 * D.CAD_ANG_DEG, md
assert md['features']['used'] and md['features']['share'] < D.SEAM_MAX_SHARE, md['features']
# (d) lines over most of the surface are a tessellation's rows, not features: the bar falls back to turn_wide_deg
cap, D.SEAM_MAX_SHARE = D.SEAM_MAX_SHARE, 0.01
mf = D.measure(dome)
D.SEAM_MAX_SHARE = cap
assert not mf['features']['used'] and mf['turn_surface_deg'] == mf['turn_wide_deg'], mf['features']

# 12. a few stretched facets are not a wide surface (#312: H2's finished skin, 3 wide pairs in 997 k, read 20.5 deg)
n = 100_000
for k, graded in ((3, False), (int(0.01 * n), True)):
    t = np.full(n, np.radians(1.0))
    h = np.full(n, 0.05)
    t[:k], h[:k] = np.radians(20.0), 0.2
    st = D._stats(t, np.full(n, 0.5), h, np.ones(n, bool))
    assert (st['turn_surface_deg'] == st['turn_wide_deg'] == 20.0) == graded, (k, st)
    assert graded or st['turn_wide_deg'] == 0.0, (k, st)

# PC-10: a ball of flat facets about 3 mm wide, cut into triangles under 0.1 mm, is as faceted as before
ball = trimesh.creation.icosphere(subdivisions=1, radius=5.0)
for _ in range(6):
    ball = ball.subdivide()                     # midpoints stay on the flat facets
got = D.measure(ball)
assert got['turn_surface_deg'] > D.PRINTER['turn_deg'], got
assert any(f.startswith('turn p95') for f in D.printer_ready(got)['fails']), got
assert len(D.graded_pairs(ball)['turn'][1])

# ... and counting more flat pairs never makes a verdict better: triangles too narrow for the printer, on flat facets wide
# enough to count since PC-10, turning 0.2 deg, leave the same coarse surface refused (a ring passed on 4.95 that was
# refused on 5.03)
def _stats_of(easy):
    t = np.radians(np.r_[np.full(1000, 1.0), np.full(100, 10.0), np.full(easy, 0.2)])
    h, wide = np.r_[np.full(1100, 0.3), np.full(easy, 0.05)], np.full(1100 + easy, 0.3)
    return D._stats(t, t / h, h, np.ones(len(t), bool), wide)


assert _stats_of(0)['turn_surface_deg'] == _stats_of(5000)['turn_surface_deg'] == 10.0, (_stats_of(0), _stats_of(5000))

# PC-10: creases of 40 deg or more that run on like a curve cut coarsely are not proven, by name; real edges are
def _split(m, n):
    for _ in range(n):
        m = m.subdivide()
    return m


for name, mesh in (('icosahedron', _split(trimesh.creation.icosphere(subdivisions=0, radius=5), 4)),
                   ('hex wire', trimesh.creation.cylinder(radius=1.0, height=10, sections=6))):
    got = D.printer_ready(D.measure(mesh))
    assert any(f.startswith('faceting not proven') and ' at (' in f for f in got['fails']), (name, got)
collet = trimesh.boolean.difference([trimesh.creation.box((4, 4, 2)), trimesh.creation.box((3, 3, 3))])
chamfered = trimesh.convex.convex_hull([(x * a, y * b, z * c) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)
                                        for a, b, c in ((3, 2.8, .8), (2.8, 3, .8), (2.8, 2.8, 1))])
stroke = trimesh.convex.convex_hull([(x, y, z) for x in (0, 8) for y, z in (
    (-.5, 0), (.5, 0), (.5, .3), (-.5, .3), (.3, .5), (-.3, .5))])          # a chamfered letter stroke (met451447)
for name, mesh in (('princess collet', collet), ('chamfered plate', chamfered), ('chamfered stroke', stroke)):
    assert D.measure(mesh)['faceting']['n'] == 0, (name, D.measure(mesh)['faceting'])
# ... and the quality gate's reject names the faceting's own place and count, not the coarsest chord cell
from cad import quality

ico = _split(trimesh.creation.icosphere(subdivisions=0, radius=5), 4)
[r] = [r for r in quality.detail_check(ico)['rejects'] if 'faceting not proven' in r['what']]
found = D.measure(ico)['faceting']
assert (r['value'], r['bar']) == (found['n'], 0) and np.allclose(r['where'], found['places'][0]['at'], atol=0.05), r
# A seat's creases are the stone's own cut (the notch a pointed stone presses into its claw: flat planes 0.15 mm
# wide turning 51, 55 and 51 deg), not a curve cut coarsely: told apart by the stone the builder declares
import export                                                                            # noqa: E402
import seats                                                                             # noqa: E402
from cad.bracelets import seat                                                           # noqa: E402

basket = seat.basket('pear', 6.4, 4.1)
# (the basket's own seat is cut with the library's smooth cutter and leaves no notch: the claw is pressed here)
claw = m3d.Manifold.cylinder(3, .5, .5, 64).translate((3.2, 0, -2)) - seat.gem_solid(basket.stone, seat.FIT)
notched = seats.manifold_to_trimesh(claw.refine_to_length(0.08))
seen = D.measure(notched)['faceting']
assert seen['n'] > 0, 'the notch is not there to judge'
assert D.measure(notched, stones=[basket.stone])['faceting'] == {'n': 0, 'places': []}
# ... and nothing else is excused. A stone elsewhere, the same stone 0.2 mm off its seat, or another stone: judged
for wrong in (export.Stone('pear', (6.4, 4.1), (30, 0, 0), (0, 0, 1), 'prong', (1, 0, 0)),
              export.Stone('pear', (6.4, 4.1), (0, 0, .2), (0, 0, 1), 'prong', (1, 0, 0)),
              export.Stone('round', (4.0,), (0, 0, 0), (0, 0, 1), 'prong', (1, 0, 0))):
    assert D.measure(notched, stones=[wrong])['faceting']['n'] == seen['n'], wrong
# the planted coarse curves stand, with stones declared, inside them as well as beside them
for name, mesh in (('icosahedron', _split(trimesh.creation.icosphere(subdivisions=0, radius=3), 4)),
                   ('hex wire', trimesh.creation.cylinder(radius=1.0, height=10, sections=6))):
    alone = D.measure(mesh)['faceting']
    for stone in (basket.stone, export.Stone('princess', (4.0, 4.0), (0, 0, 0), (0, 0, 1), 'prong', (1, 0, 0))):
        assert alone['n'] and D.measure(mesh, stones=[stone])['faceting'] == alone, (name, stone.shape)
# ... and the gate passes its stones on: the seat's creases are not refused there either
assert any(f.startswith('faceting') for f in quality.detail_check(notched)['failing'])
assert not any(f.startswith('faceting') for f in quality.detail_check(notched, stones=[basket.stone])['failing'])
print('detail_metrics ok')
