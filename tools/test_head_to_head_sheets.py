"""Run: uv run python tools/test_head_to_head_sheets.py
The sheets of test_head_to_head.py, a file of its own for the CI shards. Needs Blender."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'engine')]

import head_to_head as H
from bench import camera as CAM
from bench import look

from render import find_blender
from head_to_head_cases import ROOT, alpha, cam, designer, photo, ring, save, tmp

big = designer.copy().apply_scale(1.2).apply_translation((3, 0, -2))

# ---- sheets (Blender)
if find_blender():
    case = {'id': 'synthetic', 'kind': 'sculpted', 'honest': True, 'photo': str(photo), 'camera': cam.to_dict(),
            'photo_stones': 0, 'ours': {'stl': str(save(ring(0), 'o')), 'minutes': 20},
            'designer': {'stl': str(save(big, 'd'))}}
    (tmp / 'case.json').write_text(json.dumps(case))
    H.run(tmp / 'case.json', tmp / 'out0', tmp / 'keys', seed=0, size=300, samples=4)
    out = tmp / 'out0'
    text = (out / 'reader.txt').read_text().lower()
    assert 'ours' not in text and 'designer' not in text, text
    assert not [p for p in out.iterdir() if 'ours' in p.name or 'designer' in p.name or p.suffix == '.stl']
    measured = json.loads((tmp / 'keys' / 'synthetic.measure.json').read_text())
    assert Image.open(out / 'sheet.jpg').size == (4 * 700, 5 * 700)     # with a close-up row
    assert sorted(measured['scale']) == ['designer', 'ours'], measured['scale']     # both, by the same rule
    assert abs(measured['scale']['designer'] - 1 / 1.2) < .03 and measured['warnings'], measured
    assert measured['axes']['area'] == 'worse' and measured['axes']['detail'] != 'unmeasured', measured['axes']
    assert {H.sides(seed)['A'] for seed in range(20)} == {'ours', 'designer'}
    pilot_case = {k: v for k, v in case.items() if k != 'ours'} | {
        'id': 'pilot', 'versions': ['old', 'new', 'designer'], 'old': {'stl': str(tmp / 'o.stl')},
        'new': {'stl': str(save(ring(4), 'n'))}}
    (tmp / 'pilot.json').write_text(json.dumps(pilot_case))
    record = H.run(tmp / 'pilot.json', tmp / 'out1', tmp / 'keys', seed=1, size=300, samples=4)
    text = (tmp / 'out1' / 'reader.txt').read_text()
    assert not {'old', 'new', 'designer', 'ours'} & set(text.lower().replace(':', ' ').split()), text
    assert 'A, B and C' in text and record['honest'] is False and sorted(record['scale']) == ['designer', 'new', 'old']
    assert sorted(record['axes']) == ['new against designer', 'new against old', 'old against designer'], record['axes']
    assert Image.open(tmp / 'out1' / 'sheet.jpg').size == (4 * 700, 6 * 700)
    assert sorted(json.loads((tmp / 'keys' / 'pilot.json').read_text()).values()) == ['designer', 'new', 'old']
else:
    print('no Blender: the sheet is not checked')

print('ok')
