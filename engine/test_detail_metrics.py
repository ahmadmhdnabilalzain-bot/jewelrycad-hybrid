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

print('detail_metrics ok')
