"""Run: uv run python tools/test_round_trip_record.py
The second half of test_round_trip.py, a file of its own for the CI shards: the words, the weighing of an open
original, the folder names and the run record. The picture and the sheet need Blender."""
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
from round_trip_cases import ROOT, R, against, original, piece, save, tmp

same = against(piece(), 'same')
missing = against(piece(leaves=((0, 3.2), (25, 2.6))), 'missing')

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
