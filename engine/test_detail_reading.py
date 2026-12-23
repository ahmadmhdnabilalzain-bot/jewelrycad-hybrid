"""Self-check for engine/detail_reading.py (audit SURFACE-12): the customer job makes the fine-detail reading the
launch gate measures with and runs `fine_detail` on it, for rings and for lettered pendants. Offline: run_job is
real; the geometry, the readers and the rebuild are stubs.

usage: cd engine && uv run python test_detail_reading.py
"""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'tools'))
import contract  # noqa: E402
import detail_reading as DR  # noqa: E402
import fine_detail as FD  # noqa: E402
import job  # noqa: E402
import launch_gate as G  # noqa: E402

SIGNET = {'piece': {'category': 'ring', 'type': 'ring.signet'}, 'techniques': ['engraving.relief_cast'], 'shank': {'width_class': 'medium'}}
NAME = {'piece': {'category': 'pendant', 'type': 'pendant.charm'}, 'motifs': ['custom:lettering']}
PLAIN = {'piece': {'category': 'ring', 'type': 'ring.band'}, 'shank': {'width_class': 'medium'}}


class Reached(Exception):
    """The job got past fine_detail: the rest of it is not this test's subject."""


class Reader:
    """A live reader that can read fine detail."""
    name = 'stub'

    def __init__(self, reading):
        self.reading, self.asked = reading, 0

    def read_detail(self, image, key=None):
        assert image.mode == 'RGB'
        self.asked += 1
        return self.reading


def run(tmp, name, spec, **kw):
    """run_job up to castability → (steps by name, what FD.rebuild was given)."""
    given = []
    ph, pre = tmp / 'photo.png', tmp / 'pre.png'
    Image.new('RGB', (64, 64), 'white').save(ph)
    Image.new('RGBA', (64, 64), (200, 160, 60, 255)).save(pre)
    mesh = trimesh.creation.box()

    def rebuild(m, rgb, alpha, rd, kind='ring', finger_id=None):
        given.append({'reading': rd, 'kind': kind, 'finger_id': finger_id})
        return m, {'applied': True}

    def stop(*a):
        raise Reached

    fakes = {
        'step_photo_gate': lambda *a: (None, {}),
        'step_preprocess': lambda *a: ((pre, np.ones((64, 64), bool)), {}),
        'step_reading_check': lambda s, *a: (s, {}),
        'step_photo_detail': lambda *a: (None, {}),
        'step_image_to_3d': lambda *a: (mesh, {}),
        'ring_geometry': lambda *a: (mesh, [], [], [], []),
        'non_ring_geometry': lambda *a: (mesh, [], [], [], []),
        'step_texture': lambda *a: (mesh, {}),
        'step_lighten': lambda *a: (None, {}),
        'step_castfix': lambda *a: (None, {}),
        'step_castability': stop,
    }
    saved = {k: getattr(job, k) for k in fakes}, FD.rebuild
    job.__dict__.update(fakes)
    FD.rebuild = rebuild
    kw.setdefault('understand_provider', contract.OrderReader(spec))
    try:
        job.run_job(ph, 7, 18, 'recommended', 'cz', tmp / name, judge=None, **kw)
        raise AssertionError((tmp / name / 'job_report.json').read_text()[-1500:])
    except Reached:
        pass
    finally:
        job.__dict__.update(saved[0])
        FD.rebuild = saved[1]
    report = json.loads((tmp / name / 'job_report.json').read_text())
    return {s['step']: s for s in report['steps']}, given


def test_stub_reader_gets_the_gates_reading(tmp):
    gate = G.detail_reading_for('CB13')
    live = Reader(gate)
    steps, given = run(tmp, 'live', SIGNET, spec_key='order', understand_provider=contract.OrderReader(SIGNET, live))
    assert live.asked == 1 and steps['detail_reading']['report']['source'] == 'reader', steps['detail_reading']
    ran = list(steps)   # SF-10: cut after the mesh is smoothed (test_job.py pins finish before texture), so never polished away
    assert ran.index('texture') < ran.index('fine_detail'), ran
    assert steps['fine_detail']['status'] == 'ok' and given == [{'reading': gate, 'kind': 'ring',
                                                                 'finger_id': job.target_id_mm(7)}], given


def test_recorded_key_matches_the_gate(tmp):
    steps, given = run(tmp, 'dev', SIGNET, spec_key='CB13')
    assert given[0]['reading'] == G.detail_reading_for('CB13'), steps['detail_reading']
    assert steps['detail_reading']['report']['source'] == 'recorded'


def test_lettered_pendant_is_rebuilt_as_plate(tmp):
    live = Reader(G.detail_reading_for('CB13'))
    steps, given = run(tmp, 'name', NAME, understand_provider=contract.OrderReader(NAME, live))
    assert given and given[0]['kind'] == 'plate' and given[0]['finger_id'] is None, (given, steps)


def test_no_lettering_asks_nothing(tmp):
    live = Reader(G.detail_reading_for('CB13'))
    steps, given = run(tmp, 'plain', PLAIN, understand_provider=contract.OrderReader(PLAIN, live))
    assert not live.asked and not given and 'detail_reading' not in steps and 'fine_detail' not in steps, steps


def test_no_reader_is_reported(tmp):
    steps, given = run(tmp, 'none', SIGNET)
    rep = steps['detail_reading']
    assert rep['verdict'] == 'warn' and 'no fine-detail reading' in rep['report']['note'] and not given, rep


def test_cache_and_bad_reading(tmp):
    ph = tmp / 'p.png'
    Image.new('RGB', (8, 8)).save(ph)
    live = Reader({'layers': [{'kind': 'lettering'}]})
    for source in ('reader', 'cache'):
        rd, rep = DR.step(ph, tmp, None, live)
        assert rd == live.reading and rep['source'] == source and live.asked == 1, rep
    Image.new('RGB', (8, 8), 'red').save(ph)  # another photo in the same folder: the cache is not its reading
    DR.step(ph, tmp, None, live)
    assert live.asked == 2
    Image.new('RGB', (8, 8), 'blue').save(ph)
    try:
        DR.step(ph, tmp, None, Reader('SARA'))
        raise AssertionError('not a reading')
    except ValueError as e:
        assert 'layers' in str(e)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as d:
                test(Path(d))
            print('ok', name)
