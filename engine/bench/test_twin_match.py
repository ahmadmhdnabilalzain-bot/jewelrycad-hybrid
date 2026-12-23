"""bench.twin_match: the second pick of a pair is moved onto the very place of the first, or the pair is dropped by name.

    PYTHONPATH=. uv run --no-sync python bench/test_twin_match.py
"""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import twin_match  # noqa: E402

rng = np.random.default_rng(0)
left = ndi.gaussian_filter(rng.random((300, 300)), 3)
left = (left - left.min()) / np.ptp(left)
# right half: the left one mirrored, turned 8 deg and squeezed to 0.85 across, lit otherwise (brightness and contrast)
t = np.radians(8)
A = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]) @ np.diag([-0.85, 1.0])     # (x, y) left -> right
centre, to = np.array([150.0, 150.0]), np.array([150.0, 150.0])
y, x = np.mgrid[0:300, 0:300].astype(float)
back = (np.stack([x, y], -1) - to) @ np.linalg.inv(A).T + centre
right = ndi.map_coordinates(left, [back[..., 1], back[..., 0]], order=3, mode='reflect') * 0.6 + 0.3
image = np.concatenate([left, right], 1) * 255

places = np.array([[110, 120], [180, 100], [140, 190], [190, 180], [120, 160]], float)
truth = (places - centre) @ A.T + to + (300, 0)
picks = np.stack([places, truth + rng.uniform(-5, 5, truth.shape)], 1)
got = twin_match.refine(image, picks, mirror=True)
off = np.linalg.norm(got.marks[:, 1] - truth, axis=1)
print('off before', np.round(np.linalg.norm(picks[:, 1] - truth, axis=1), 1), 'after', np.round(off, 2), 'score', np.round(got.score, 2))
assert got.kept.all() and off.max() < 0.5 and np.allclose(got.marks[:, 0], places), off

# a pick on something else is dropped, not moved to the best wrong place
wrong = picks.copy()
wrong[2, 1] = (450, 60)
got = twin_match.refine(image, wrong, mirror=True)
assert not got.kept[2] and got.kept[[0, 1, 3, 4]].all() and np.allclose(got.marks[2], wrong[2]), (got.kept, got.score)
# a flat patch says nothing: dropped
flat = image.copy()
flat[90:150, 80:140] = 128
assert not twin_match.refine(flat, picks, mirror=True).kept[0]
print('ok')
