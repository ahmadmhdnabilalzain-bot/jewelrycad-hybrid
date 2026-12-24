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


def piece(leaves=((0, 3.2), (25, 2.6), (70, 2.0)), major=9.3, tall=0.55) -> trimesh.Trimesh:
    """A band with flat leaves at uneven angles, each leaning to one side: it has no mirror image of itself."""
    band = trimesh.creation.torus(major_radius=major, minor_radius=0.8, major_sections=96, minor_sections=24)
    band.apply_transform(rotation_matrix(np.pi / 2, (1, 0, 0)))
    parts = [band]
    for deg, long in leaves:
        leaf = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        leaf.apply_scale((long / 2, 1.3, tall)).apply_transform(rotation_matrix(0.6, (0, 0, 1)))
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

# the same numbers in plain words, the seen and the hidden side kept apart
said = '\n'.join(R.words(missing))
for part in ('whole piece', 'side the picture shows', 'side the picture hides', 'median', '95 %', 'mm', 'weight', 'wall', 'seats', 'crisp'):
    assert part in said, (part, said)

# line 6, an original with open edges is closed on a copy only, to be weighed; ours never is
def line6(record):
    return {w: ok for w, ok, _ in R.judge(record | {'outline_overlap': 1.0})}['weight']


whole = piece()
pinched = trimesh.Trimesh(whole.vertices, np.vstack([whole.faces, whole.faces[0][[0, 0, 1]]]), process=False)
got = R.compare_solids(save(whole, 'ours_whole'), save(pinched, 'pinched'), towards=(0, 0, 1))
assert got['original_weight'] == 'original repaired for weighing (0 holes filled)', got.get('original_weight')
assert abs(got['original']['grams_18k'] - same['original']['grams_18k']) < 0.02 and line6(got), got['original']

faces = whole.faces
sides = np.linalg.norm(np.diff(whole.triangles[:, [0, 1, 2, 0]], axis=1), axis=2)
tiny = int(np.argmin(np.where(sides.min(1) > 0.02, sides.sum(1), np.inf)))     # no corner within the weld
holed = trimesh.Trimesh(whole.vertices, np.delete(faces, tiny, axis=0), process=False)
got = R.compare_solids(save(whole, 'ours_whole'), save(holed, 'holed'), towards=(0, 0, 1))
assert got['original_weight'] == 'original repaired for weighing (1 holes filled)', got.get('original_weight')

near = np.linalg.norm(whole.triangles_center - whole.triangles_center[0], axis=1) < 1.5
broken = trimesh.Trimesh(whole.vertices, faces[~near], process=False)
got = R.compare_solids(save(whole, 'ours_whole'), save(broken, 'broken'), towards=(0, 0, 1))
assert got['original_weight'] == 'original not measurable' and got['original']['grams_18k'] is None, got
assert line6(got) is None, line6(got)                                   # neither passes nor fails
assert 'original not measurable' in R.words(got | {'outline_overlap': 1.0})[0]

got = R.compare_solids(save(holed, 'ours_holed'), original, towards=(0, 0, 1))
assert line6(got) is False and got['ours']['grams_18k'] is None, got['ours']
got = R.compare_solids(save(holed, 'ours_holed'), save(broken, 'broken'), towards=(0, 0, 1))
assert line6(got) is False, 'our open build gets no mercy from an unmeasurable original'

# lines 1-7 and the local lines are reported apart, every patch with its place and which way it is off; minutes exact
said = R.words(missing | {'minutes': {'picture': 2.4, 'builder': 37.5}})
one, two = next(i for i, w in enumerate(said) if w.startswith('lines 1 to 7')), next(i for i, w in enumerate(said) if w.startswith('lines 8 and 9'))
assert any('seen side' in w for w in said[one:two]) and not any('local miss' in w for w in said[one:two]), said
listed = [w for w in said[two:] if w.startswith('  patch ')]
assert listed and all('mm2' in w and 'mm off' in w and ('across the picture' in w or 'along the line of sight' in w) for w in listed), said
assert 'picture 2.4 minutes, builder 37.5 minutes' in said[-1], said[-1]
assert not any(word in ' '.join(said) for word in ('almost', 'narrowly', 'target'))

# nothing of the designer's file name may reach the builder, not even through the folder name
try:
    R.picture(original, tmp / 'original-shot', tmp / 'keys2', size=100, samples=1)
except ValueError:
    pass
else:
    raise AssertionError('the folder name gave the design away')

try:
    R.outside(ROOT / 'x')
except ValueError:
    pass
else:
    raise AssertionError('wrote inside the repository')

# a build counts only if its run record shows that it ran with the reserved designer files shut
job = tmp / 'job'
(job / 'handover').mkdir(parents=True)
built = job / 'handover' / 'piece.stl'
built.write_bytes(b'')
for record, what in ((None, 'no run record'), ({'status': 'delivered'}, 'no --hide'), ({'hide': []}, 'an empty --hide')):
    if record is not None:
        (job / 'result.json').write_text(json.dumps(record))
    try:
        R.hidden_run(built, job)
    except ValueError:
        pass
    else:
        raise AssertionError(what)
(job / 'result.json').write_text(json.dumps({'hide': ['rg230']}))
R.hidden_run(built, job)
try:
    R.hidden_run(original, job)
except ValueError:
    pass
else:
    raise AssertionError('a build from somewhere else passed on this record')

if find_blender():
    R.picture(original, tmp / 'shot', tmp / 'keys', size=600, samples=4)
    shot = Image.open(tmp / 'shot' / 'picture.png')
    assert shot.size == (600, 600) and shot.mode == 'RGBA' and 0.05 < np.asarray(shot)[..., 3].mean() / 255 < 0.8
    assert sorted(p.name for p in (tmp / 'shot').iterdir()) == ['picture.png']       # nothing else for the builder
    assert set(shot.info) <= {'dpi', 'gamma', 'srgb', 'icc_profile'}, shot.info        # no words inside the picture
    assert json.loads((tmp / 'keys' / 'original.picture.json').read_text())['tell_the_builder'] == 'finger size: inner diameter 17.0 mm'
    R.compare(save(piece(leaves=((0, 3.2),)), 'ours'), tmp / 'keys', tmp / 'sheets', size=300, samples=4, seed=0)
    record = json.loads((tmp / 'keys' / 'original.compare.json').read_text())
    assert record['original_to_ours']['max'] > 0.8 and 0 < record['outline_overlap'] <= 1
    assert 'outline' in (tmp / 'keys' / 'original.compare.txt').read_text()
    text = (tmp / 'sheets' / 'reader.txt').read_text().lower()
    assert 'ours' not in text and 'original' not in text and (tmp / 'sheets' / 'sheet.jpg').exists(), text
    for thing in ('moved', 'claw', 'shallower', 'engraved line', 'softer'):                    # what no line of the mark catches
        assert thing in text, thing
else:
    print('no Blender: the pictures are not checked')

print('ok')
