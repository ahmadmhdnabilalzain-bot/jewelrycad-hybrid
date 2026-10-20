"""Run: uv run python tools/test_measure_stl.py"""
import trimesh

from measure_stl import ring_analysis

band = trimesh.creation.annulus(r_min=9.0, r_max=10.5, height=4.0, sections=256)  # ID 18, t 1.5, w 4
r = ring_analysis(band)
assert abs(r['inner_diameter_mm'] - 18) < 0.05, r
assert abs(r['bottom_thickness_mm'] - 1.5) < 0.05, r
assert abs(r['bottom_band_width_mm'] - 4) < 0.05, r
print('ok', r['inner_diameter_mm'], r['bottom_thickness_mm'], r['bottom_band_width_mm'])
