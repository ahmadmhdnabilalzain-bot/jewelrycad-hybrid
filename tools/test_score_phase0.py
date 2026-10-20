"""Scorer self-check on a synthetic ring (no holdout data). Run: uv run python tools/test_score_phase0.py"""
import trimesh

from score_phase0 import align, score

ring = trimesh.creation.annulus(r_min=9.0, r_max=10.5, height=3.0, sections=128)
ring = trimesh.util.concatenate([ring, trimesh.creation.icosphere(radius=2.5).apply_translation([0, 11.5, 0])])
b = trimesh.sample.sample_surface(ring, 50000, seed=0)[0]
R = trimesh.transformations.rotation_matrix(2.1, [0.3, 1, 0.5])[:3, :3]
a = trimesh.sample.sample_surface(ring, 50000, seed=1)[0] @ R.T + [5, -3, 2]
s = score(align(a, b)[0], b)
assert s['f@0.5'] > 0.99 and s['chamfer_mm'] < 0.15, s  # identical shape: only sampling noise remains
print('ok', s['chamfer_mm'], s['f@0.5'])

# floor-sheet metric: a clean ring has a small flat share; the same ring fused to a floor slab does not
from score_phase0 import planar_sheet  # noqa: E402
floor = trimesh.creation.box(extents=[50, 0.3, 50]).apply_translation([0, -10.7, 0])
clean, fused = planar_sheet(ring), planar_sheet(trimesh.util.concatenate([ring, floor]))
assert clean['sheet_area_frac'] < 0.2 and fused["sheet_area_frac"] > 0.35, (clean, fused)
print('ok floor sheet', clean, fused)
