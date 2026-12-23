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

from render import find_blender

tmp = Path(tempfile.mkdtemp())


def piece(leaves=((0, 3.2), (25, 2.6), (70, 2.0))) -> trimesh.Trimesh:
    """A band with flat leaves at uneven angles, each leaning to one side: it has no mirror image of itself."""
    band = trimesh.creation.torus(major_radius=9.3, minor_radius=0.8, major_sections=96, minor_sections=24)
    band.apply_transform(rotation_matrix(np.pi / 2, (1, 0, 0)))
    parts = [band]
    for deg, long in leaves:
        leaf = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        leaf.apply_scale((long / 2, 1.3, 0.55)).apply_transform(rotation_matrix(0.6, (0, 0, 1)))
        leaf.apply_translation((0, 0.9, 10.1)).apply_transform(rotation_matrix(np.radians(deg), (0, 1, 0)))
        parts.append(leaf)
    return trimesh.boolean.union(parts, engine='manifold')


def save(mesh, name) -> Path:
    mesh.export(tmp / f'{name}.stl')
    return tmp / f'{name}.stl'


original = save(piece(), 'original')


def against(mesh, name) -> dict:
    return R.compare_solids(save(mesh, name), original, towards=(0, 0, 1))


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
# seen and hidden are reported apart, on the original's surface
assert missing['seen']['max'] > 0.8 and 0 < missing['seen']['share_of_surface'] < 1 and 'max' in missing['hidden']

try:
    R.outside(ROOT / 'x')
except ValueError:
    pass
else:
    raise AssertionError('wrote inside the repository')

if find_blender():
    R.picture(original, tmp / 'shot', tmp / 'keys', size=600, samples=4)
    shot = Image.open(tmp / 'shot' / 'picture.png')
    assert shot.size == (600, 600) and shot.mode == 'RGBA' and 0.05 < np.asarray(shot)[..., 3].mean() / 255 < 0.8
    assert sorted(p.name for p in (tmp / 'shot').iterdir()) == ['picture.png']       # nothing else for the builder
    R.compare(save(piece(leaves=((0, 3.2),)), 'ours'), tmp / 'keys', tmp / 'sheets', size=300, samples=4, seed=0)
    record = json.loads((tmp / 'keys' / 'original.compare.json').read_text())
    assert record['original_to_ours']['max'] > 0.8
    text = (tmp / 'sheets' / 'reader.txt').read_text().lower()
    assert 'ours' not in text and 'original' not in text and (tmp / 'sheets' / 'sheet.jpg').exists(), text
else:
    print('no Blender: the pictures are not checked')

print('ok')
