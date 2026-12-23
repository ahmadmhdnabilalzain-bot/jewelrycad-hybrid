"""The non-ring customer job with its gate, reader and Blender replaced: shared by engine/test_nonring_job_*.py."""
import json
import sys
import tempfile
import types
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
from PIL import Image


def fake(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    return mod


def preprocess(path):
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im)[..., :3].min(2) < 200
    return NS(image=im, mask=a, info={'method': 'fake'})


def check_many(photos, views=None):
    res = [NS(ok=True, reasons=[], pre=preprocess(p)) for p in photos]
    return NS(ok=True, primary=0, extra_views=[], results=res, requests=[], to_json=lambda: {'ok': True})



READINGS = {
    'P1': {'piece': {'category': 'necklace', 'type': 'pendant.drop'}, 'symmetry': 'mirror',
           'stones': [{'role': 'melee', 'shape': 'round', 'count': 12, 'arrangement': 'pave_field', 'setting': 'pave',
                       'size_ref': 'piece_width', 'size_mm_est': 1.2}],
           'findings': [{'type': 'chain.cable'}]},
    'E1': {'piece': {'category': 'earring', 'type': 'earring.drop'}, 'symmetry': 'mirror', 'stones': [],
           'findings': [{'type': 'finding.french_hook'}]},
    'B1': {'piece': {'category': 'bracelet', 'type': 'bracelet.cuff'}, 'symmetry': 'mirror', 'stones': []},
    'T1': {'piece': {'category': 'bracelet', 'type': 'bracelet.tennis'}, 'symmetry': 'polar',
           'stones': [{'role': 'station', 'shape': 'princess', 'count': 28, 'arrangement': 'line', 'setting': 'prong',
                       'size_ref': 'link_width', 'size_mm_est': 5.0, 'prongs': 4}],
           'findings': [{'type': 'clasp.box'}]},
}
import understand as U  # noqa: E402
import job  # noqa: E402

sys.modules.update({'preprocess': fake('preprocess', preprocess=preprocess, release_models=lambda: None),
                    'photo_gate': fake('photo_gate', check_many=check_many), 'render': None,
                    'lighten': None})  # weight versions are engine/test_lighten.py's (a 65 mm cuff takes ~15 min)
reader = U.RecordedProvider({k: {'spec': v} for k, v in READINGS.items()})


def photo(path):
    im = Image.new('RGB', (256, 256), 'white')
    im.paste((200, 160, 60), (70, 60, 186, 200))
    im.save(path)
    return path


def run(key, scene, size):
    """One non-ring customer job end to end, and what it must hold."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ph = photo(tmp / 'p.png')
        glb = tmp / f'{key}.glb'
        s = scene.copy()
        s.apply_scale(1.0 / s.extents.max())  # unitless, ~1 across, like a Tripo GLB
        s.export(glb)
        d = job.run_job(ph, size, 18, 'recommended', 'cz', tmp / key, glb=glb, spec_key=key,
                        understand_provider=reader, design=key)
        r = json.loads((d / 'job_report.json').read_text())
        steps = {x['step']: x for x in r['steps']}
        names = [x['step'] for x in r['steps']]
        assert 'canonicalise' not in names and 'shank' not in names and 'gallery' not in names, names
        assert r['order']['target_id_mm'] is None and r['order']['category'] == READINGS[key]['piece']['category']
        assert steps['findings']['status'] == 'ok', steps['findings']
        assert steps['export']['status'] == 'ok', steps['export']
        assert steps['castability']['status'] == 'ok'
        assert steps['castfix']['status'] == 'ok', steps['castfix']  # NOTESA-04: repaired like a ring, without its shank
        assert r['output']['solid'], r['output']
        if key != 'T1':
            assert names[names.index('image_to_3d') + 1:names.index('findings') + 1] == \
                ['cast_part', 'repair', 'trim', 'symmetry', 'findings'], names
        if key == 'E1':
            assert steps['findings']['report']['pair'] in ('mirror', 'copy')
        if key == 'T1':
            assert steps['findings']['report']['links'] == 28
        print(key, r['status'], [(x['step'], x['status'], x['verdict']) for x in r['steps']][5:])
