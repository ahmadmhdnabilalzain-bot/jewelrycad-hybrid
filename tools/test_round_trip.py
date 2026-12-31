"""Run: uv run python tools/test_round_trip.py
Tests the round-trip comparison on synthetic solids: a file against itself is 0; a shifted, scaled, mirrored and
one-leaf-missing copy are each caught. The picture and the sheet need Blender."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from trimesh.transformations import rotation_matrix

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

import round_trip as R

from round_trip_cases import ROOT, R, against, original, piece, save, tmp

same = against(piece(), 'same')
assert same['faults'] == [], same['faults']
for way in ('original_to_ours', 'ours_to_original'):
    assert same[way]['max'] < 0.01 and same[way]['within_0.1'] == 1.0, same[way]
assert all(abs(x) < 0.1 for x in same['size_error_pct']), same['size_error_pct']
assert same['ours']['openings'] == same['original']['openings'] == 1, same['ours']

# drawn elsewhere and turned: brought back, and said
moved = against(piece().apply_transform(rotation_matrix(np.radians(37), (1, 2, 3))).apply_translation((4, -2, 1)), 'moved')
assert moved['original_to_ours']['max'] < 0.02 and moved['moved_mm'] > 3 and moved['turned_deg'] > 30, moved

scaled = against(piece().apply_scale(1.05), 'scaled')
assert all(abs(x - 5) < 0.5 for x in scaled['size_error_pct']) and scaled['original_to_ours']['max'] > 0.3, scaled

mirrored = against(piece().apply_transform(np.diag((-1.0, 1, 1, 1))), 'mirrored')
assert 'mirrored' in mirrored['faults'] and mirrored['original_to_ours']['max'] > 0.3, mirrored

missing = against(piece(leaves=((0, 3.2), (25, 2.6))), 'missing')
assert missing['original_to_ours']['max'] > 0.8 > missing['ours_to_original']['max'], missing
assert missing['volume_mm3']['ours'] < missing['volume_mm3']['original'], missing['volume_mm3']


def repeats() -> trimesh.Trimesh:
    """A wide band with three equal repeats of beads: only the small beads say how far round it is turned."""
    parts = [trimesh.creation.annulus(r_min=9.4, r_max=10.4, height=9, sections=360)]
    for k in range(3):
        for deg, r, up in ((0, 0.7, 0), (14, 0.45, 2), (-14, 0.45, -2), (60, 0.35, 0)):
            bead = trimesh.creation.icosphere(subdivisions=3, radius=r).apply_translation((10.5, 0, up))
            parts.append(bead.apply_transform(rotation_matrix(np.radians(120 * k + deg), (0, 0, 1))))
    return trimesh.boolean.union(parts, engine='manifold')


# a ring made too big still has to be turned the right way round: size is reported, not allowed to hide the pattern
ring = save(repeats(), 'repeats')
big = repeats().apply_scale(1.07).apply_transform(rotation_matrix(np.radians(37), (0, 0, 1)))
got = R.compare_solids(save(big, 'big'), ring, towards=(0, 0, 1))
back = big.apply_transform(np.array(got['align'])).apply_scale(1 / 1.07)
assert R.distances(R._points(repeats(), 3000, 7)[0], back).max() < 0.1, got['turned_deg']

# seen and hidden are reported apart, on the original's surface
assert missing['seen']['max'] > 0.8 and 0 < missing['seen']['share_of_surface'] < 1 and 'max' in missing['hidden']

# the one number an order may tell the builder: the finger size of a ring
assert abs(R.finger_mm(piece()) - 17.0) < 0.1, R.finger_mm(piece())

# the agreed pass mark: a missing motif must not drown in the average, and a ring 0.3 mm off fails
lines = {what: ok for what, ok, _ in R.judge(same | {'outline_overlap': 1.0})}
assert lines['told number'] and lines['seen side'] and lines['not mirrored'], lines
assert same['worst_patch_mm'] < 0.01 and abs(same['number']['ours'] - same['number']['told']) < 0.02, same
tall = save(piece(tall=1.4), 'tall')
gone = R.compare_solids(save(piece(leaves=((0, 3.2), (25, 2.6)), tall=1.4), 'gone'), tall, towards=(0, 0, 1))
assert gone['seen']['median'] < 0.2 and gone['worst_patch_mm'] > 0.6, (gone['seen'], gone['worst_patch_mm'])
assert not {w: ok for w, ok, _ in R.judge(gone | {'outline_overlap': 1.0})}['seen side']
off = against(piece(major=9.45), 'off')                                  # the bore 0.3 mm wider
assert not {w: ok for w, ok, _ in R.judge(off | {'outline_overlap': 1.0})}['told number'], off['number']
unmeasured = same | {'outline_overlap': 1.0, 'ours': same['ours'] | {'castable': None}}
assert not {w: ok for w, ok, _ in R.judge(unmeasured)}['castable']

# line 3 at 0.25 mm: a leaf of ordinary height gone must fail it
low = against(piece(leaves=((0, 3.2), (25, 2.6))), 'gone-low')
assert low['worst_patch_mm'] > 0.25, low['worst_patch_mm']
assert not {w: ok for w, ok, _ in R.judge(low | {'outline_overlap': 1.0})}['seen side']

# the one number told, for every kind of piece
oval = trimesh.creation.annulus(r_min=25.0, r_max=29.0, height=10, sections=360).apply_scale((1.2, 1.0, 1.0))
assert abs(R.number_mm(oval, 'bangle') - 60.0) < 0.2, R.number_mm(oval, 'bangle')
turned = oval.copy().apply_transform(rotation_matrix(np.radians(37), (1, 2, 3)))
assert abs(R.number_mm(turned, 'bangle') - 60.0) < 0.2
strip = trimesh.creation.box((190, 12, 4)).apply_transform(rotation_matrix(np.radians(33), (1, 1, 1)))
assert abs(R.number_mm(strip, 'bracelet') - np.linalg.norm((190, 12, 4))) < 0.3, R.number_mm(strip, 'bracelet')
stations = trimesh.util.concatenate([trimesh.creation.box((30, 8, 3)), trimesh.creation.box((12, 8, 3)).apply_translation((80, 0, 0))])
assert abs(R.number_mm(stations, 'station') - np.linalg.norm((30, 8, 3))) < 0.2, R.number_mm(stations, 'station')
assert abs(R.number_mm(piece(), 'ring') - 17.0) < 0.1
for kind, ours, ok in (('bangle', 60.5, True), ('bangle', 60.7, False), ('ring', 60.11, False), ('ring', 60.09, True)):
    said = R.judge(same | {'outline_overlap': 1.0, 'number': {'kind': kind, 'ours': ours, 'told': 60.0, 'by_hand': False}})
    assert {w: o for w, o, _ in said}['told number'] == ok, (kind, ours)

print('ok')
