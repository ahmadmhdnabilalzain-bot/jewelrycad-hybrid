"""Run: uv run python engine/test_remote.py (offline, no Blender, no network, 0 credits).

render/remote.py (render_job on a Replicate GPU, $JEWELRYCAD_RENDER=replicate): the bundle zip round trip, the
result zip round trip, the HTTP calls against a fake Replicate (one prediction, never retried; a timeout cancels it),
and render/replicate/render_bundle.py (the Cog model's renderer) on a bundle writing the same paths as a local render_job, with Blender's render()
stubbed as engine/test_render_step.py stubs it."""
import io
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'render'), str(HERE.parent / 'render' / 'replicate')]
import render_bundle as P  # noqa: E402
import remote as RM  # noqa: E402
import render as R  # noqa: E402
import seat_stones as SS  # noqa: E402
from export import Stone  # noqa: E402
from PIL import Image  # noqa: E402


class TS:
    """Blender's render() and the seat detector stubbed, as engine/test_render_step.py stubs them."""

    @staticmethod
    def fake_render(job, out_dir, keep_work=False, judge=True, vision=None):
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        views = []
        for v in job.views or ['hero', 'front', 'top']:
            Image.new('RGB', (96, 96), (214, 170, 80) if job.show_stones else (200, 160, 70)).save(out_dir / f'{v}.png')
            views.append({'view': v, 'png': f'{v}.png', 'verdict': 'catalogue', 'seconds': 1.5, 'failures': []})
        rep = {'name': job.name, 'kind': 'ring', 'metal': job.metal, 'preset': job.preset, 'studio': 'matrix',
               'device': {'device': 'CPU'}, 'views': views, 'render_s': round(1.5 * len(views), 1)}
        (out_dir / 'render_report.json').write_text(json.dumps(rep))
        return rep

    @staticmethod
    def stubbed(fn):
        saved = (R.render, R.find_blender, SS.fill)
        R.render, R.find_blender = TS.fake_render, (lambda: ['blender'])
        SS.fill = lambda mesh, stones=None, material='diamond', detect=True, seats=None, invent=True: (
            list(stones or []), {'seats_found': 0, 'stones_placed': 0, 'empty_seats': 0})
        try:
            return fn()
        finally:
            R.render, R.find_blender, SS.fill = saved

    @staticmethod
    def band():
        b = trimesh.creation.annulus(r_min=8.66, r_max=10.4, height=2.6, sections=96)
        b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        return b


tmp = Path(tempfile.mkdtemp(prefix='test_remote_'))
mesh = TS.band()
gems = [Stone('round', (1.5,), (x, 0.0, 10.4), (0, 0, 1), 'bead') for x in (-1.9, 0.0, 1.9)]
gems.append(Stone('oval', np.array([3.0, 2.0]), (0, 0, 11.0), (0, 0, 1), 'prong', (1, 0, 0), 'ruby', {'row': 1}))

# --- the bundle round trip: the mesh bit for bit, the stones as export.Stone ---------------------------------
kw = RM.render_job_kwargs(metal='yellow', karat=22, preset='preview', name='t', views=['hero', 'top'], seats=[],
                          invent_stones=False, conventional=True)
os.environ['JOB_RENDER_STUDIO'] = 'matrix'
b = RM.make_bundle(tmp / 'b.zip', mesh, gems, render_job=kw)
os.environ.pop('JOB_RENDER_STUDIO')
assert sorted(zipfile.ZipFile(b).namelist()) == ['job.json', 'metal.npz', 'stones.json']
m2, g2, spec = RM.read_bundle(b, tmp / 'in')
assert np.array_equal(m2.vertices, mesh.vertices) and np.array_equal(m2.faces, mesh.faces)
assert spec['render_job'] == kw and spec['env'] == {'JOB_RENDER_STUDIO': 'matrix'}, spec
assert [(g.shape, g.dims, tuple(g.position), g.material) for g in g2] == \
       [(g.shape, g.dims, tuple(float(v) for v in g.position), g.material) for g in gems]
assert g2[-1].x_axis == (1, 0, 0) and g2[-1].extra == {'row': 1} and isinstance(g2[-1].size_mm, tuple)
try:
    RM.render_job_kwargs(seats=[object()])
    raise AssertionError('detected seats must not travel')
except ValueError:
    pass
try:
    RM.vision_file('anthropic')
    raise AssertionError('a live vision provider cannot run remotely')
except ValueError:
    pass
assert RM.vision_file('') is None
bad = tmp / 'bad.zip'
with zipfile.ZipFile(bad, 'w') as z:
    z.writestr('../escape.txt', 'x')
try:
    RM.safe_extract(bad, tmp / 'bad')
    raise AssertionError('a member outside the target must be refused')
except ValueError:
    pass
print('bundle round trip: OK')


# --- render_bundle.run on the bundle = render_job here: same paths, same report shape ---------------------------------
def local_and_remote():
    local = R.render_job(mesh, gems, tmp / 'local', metal='yellow', karat=22, preset='preview', name='t',
                         views=['hero', 'top'], seats=[], invent_stones=False, conventional=True)
    z, tj = P.run(b, tmp / 'work')
    return local, z, tj


local, z, tj = TS.stubbed(local_and_remote)
remote_out = tmp / 'unpacked'
result, timing = RM.unpack_results(z, remote_out)
rel = lambda root: sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())  # noqa: E731
assert rel(remote_out) == rel(tmp / 'local'), (rel(remote_out), rel(tmp / 'local'))
assert result['render_job']['files'] == [f.relative_to(tmp / 'local').as_posix() for f in local]
assert 'result.json' not in rel(remote_out) and 'timing.json' not in rel(remote_out)
assert json.loads((remote_out / 'render_report.json').read_text())['options'].keys() == {'with_stones', 'metal_only'}
want = {f'render_job/{o}/{v["view"]}': 1.5 for o in ('metal_only', 'with_stones')  # with the alternate re-shoot
        for v in json.loads((tmp / 'local' / o / 'render_report.json').read_text())['views']}
assert timing['seconds_per_view'] == want and 'render_job/with_stones/top' in want, timing['seconds_per_view']
assert timing['passes'][0]['cycles']['samples'] == R.PRESETS['preview']['samples'] and timing['device'] == 'CPU'
assert json.loads(tj.read_text()) == timing
print('render_bundle.run == render_job paths:', rel(remote_out)[:3], '…')

# the proof set (the benchmark's input): preview views × both options, then the final hero with stones
pb = RM.make_bundle(tmp / 'p.zip', mesh, gems, proof={'metal': 'gold_18k_yellow', 'final_hero': True,
                                                      'preview': {'views': ['hero', 'front', 'top']}})
pz, ptj = TS.stubbed(lambda: P.run(pb, tmp / 'pwork'))
_, pt = RM.unpack_results(pz, tmp / 'punpacked')
assert set(pt['seconds_per_view']) == {f'preview/{o}/{v}' for o in ('with_stones', 'metal_only')
                                       for v in ('hero', 'front', 'top')} | {'final_hero/with_stones/hero'}
assert [p['cycles']['size'] for p in pt['passes']] == [1024, 4000], pt['passes']
assert (tmp / 'punpacked' / 'proof_final' / 'with_stones' / 'hero.png').exists()
print('proof set:', len(pt['seconds_per_view']), 'views')


# --- the HTTP client against a fake Replicate --------------------------------------------------------------------
class Resp:
    def __init__(self, status=200, body=None, content=b''):
        self.status_code, self._body, self.content = status, body, content
        self.text = json.dumps(body) if body is not None else ''

    def json(self):
        return self._body

    def iter_content(self, n):
        yield from (self.content[i:i + n] for i in range(0, len(self.content), n))


class FakeReplicate:
    """api.replicate.com as far as render/remote.py uses it; records every call."""

    def __init__(self, zip_bytes, polls=2, final='succeeded'):
        self.calls, self.zip, self.polls, self.final = [], zip_bytes, polls, final
        self.pred = {'id': 'p1', 'status': 'starting', 'urls': {'get': f'{RM.API}/predictions/p1',
                                                                'cancel': f'{RM.API}/predictions/p1/cancel'}}

    def get(self, url, headers=None, timeout=None, stream=False):
        self.calls.append(('GET', url, (headers or {}).get('Authorization')))
        if url == f'{RM.API}/account':
            return Resp(body={'username': 'founder'})
        if url == f'{RM.API}/models/founder/{RM.MODEL_NAME}':
            return Resp(body={'latest_version': {'id': 'v123'}})
        if url == self.pred['urls']['get']:
            self.polls -= 1
            st = 'processing' if self.polls > 0 else self.final
            out = ['https://replicate.delivery/x/timing.json', 'https://replicate.delivery/x/renders.zip']
            return Resp(body={**self.pred, 'status': st, 'output': out if st == 'succeeded' else None,
                              'error': None if st == 'succeeded' else 'boom', 'metrics': {'predict_time': 42.5}})
        if url == 'https://replicate.delivery/x/renders.zip':
            return Resp(content=self.zip)
        return Resp(404, {'detail': 'not found'})

    def post(self, url, headers=None, files=None, json=None, timeout=None):
        self.calls.append(('POST', url, json))
        if url == f'{RM.API}/files':
            name, fh, ctype = files['content']
            self.uploaded = fh.read()
            return Resp(201, {'urls': {'get': f'{RM.API}/files/f1'}})
        if url == f'{RM.API}/predictions':
            return Resp(201, {**self.pred, 'input': json['input'], 'version': json['version']})
        if url.endswith('/cancel'):
            return Resp(200, {**self.pred, 'status': 'canceled'})
        return Resp(404, {'detail': 'not found'})


zb = z.read_bytes()
fake = FakeReplicate(zb)
client = RM.Replicate('r8_test', session=fake)
sleeps = []
orig_wait = RM.Replicate.wait
RM.Replicate.wait = lambda self, pred, timeout=RM.TIMEOUT_S, poll=RM.POLL_S, sleep=None: \
    orig_wait(self, pred, timeout, poll, sleep=sleeps.append)
try:
    out = tmp / 'via_api'
    files = RM.render_job_remote(mesh, gems, out, metal='yellow', karat=22, preset='preview', name='t',
                                 views=['hero', 'top'], seats=[], invent_stones=False, conventional=True, client=client)
    assert [f.relative_to(out).as_posix() for f in files] == result['render_job']['files']
    assert all(f.exists() for f in files) and rel(out) == sorted(rel(tmp / 'local') + [RM.LOCAL_RECORD])
    rec = json.loads((out / RM.LOCAL_RECORD).read_text())
    assert rec['metrics'] == {'predict_time': 42.5} and rec['version'] == 'v123' and rec['timing']['render_s'] == timing['render_s']
    creates = [c for c in fake.calls if c[:2] == ('POST', f'{RM.API}/predictions')]
    assert len(creates) == 1 and creates[0][2] == {'version': 'v123', 'input': {'bundle': f'{RM.API}/files/f1'}}
    with zipfile.ZipFile(io.BytesIO(fake.uploaded)) as zz:  # what went up is the bundle of this call
        assert json.loads(zz.read('job.json'))['render_job']['views'] == ['hero', 'top']
    tokens = {c[1].split('/')[2]: c[2] for c in fake.calls if c[0] == 'GET'}
    assert tokens['replicate.delivery'] is None and tokens['api.replicate.com'] == 'Bearer r8_test', tokens
    assert len(sleeps) == 2, sleeps

    # a failed prediction raises, once, and records its error; nothing is retried
    fake2 = FakeReplicate(zb, final='failed')
    try:
        RM.render_job_remote(mesh, gems, tmp / 'failed', client=RM.Replicate('r8_test', session=fake2))
        raise AssertionError('a failed prediction must raise')
    except RM.ReplicateError as e:
        assert 'failed' in str(e)
    assert sum(c[:2] == ('POST', f'{RM.API}/predictions') for c in fake2.calls) == 1
    assert json.loads((tmp / 'failed' / RM.LOCAL_RECORD).read_text())['error'] == 'boom'
finally:
    RM.Replicate.wait = orig_wait

# past the timeout the prediction is cancelled
fake3 = FakeReplicate(zb, polls=10 ** 6)
try:
    RM.Replicate('r8_test', session=fake3).wait(fake3.pred, timeout=0.0, sleep=lambda s: None)
    raise AssertionError('timeout')
except RM.ReplicateError as e:
    assert 'cancelled' in str(e)
assert fake3.calls[-1] == ('POST', f'{RM.API}/predictions/p1/cancel', None)
try:
    os.environ.pop('REPLICATE_API_TOKEN', None)
    RM.Replicate(session=fake3)
    raise AssertionError('no token')
except RM.ReplicateError:
    pass
print('HTTP client (fake Replicate): OK')

# --- the flag: render_job goes remote only with JEWELRYCAD_RENDER=replicate --------------------------------------
seen = []
saved = RM.render_job_remote
RM.render_job_remote = lambda *a, **k: seen.append(k) or []
try:
    assert not R.remote_render()
    os.environ['JEWELRYCAD_RENDER'] = 'replicate'
    assert R.remote_render()
    assert R.render_job(mesh, gems, tmp / 'flag', metal='rose', views=['hero']) == [] and seen[0]['metal'] == 'rose'
finally:
    os.environ.pop('JEWELRYCAD_RENDER', None)
    RM.render_job_remote = saved
assert not R.remote_render()
print('test_remote: OK')

# --- bench.py: the paid path proves the pushed image is the verified one before any prediction -------------------
import subprocess  # noqa: E402

import bench as BE  # noqa: E402

est = BE.estimate()
assert est['predict_usd'] == round(BE.MEASURED['predict_s'] * BE.L40S_USD_PER_S, 3) and est['total_usd_upper'] > \
    est['predict_usd'], est
verified = {'id': 'sha256:cfg', 'layers': ['sha256:l1', 'sha256:l2']}


def inspect(layers, digest='abc123'):
    doc = [{'Id': 'sha256:cfg2', 'RootFS': {'Layers': layers},
            'RepoDigests': [f'r8.im/founder/{RM.MODEL_NAME}@sha256:{digest}']}]
    return lambda *a, **k: type('P', (), {'stdout': json.dumps(doc), 'returncode': 0})()


saved_run = subprocess.run
try:
    for layers, latest, ok in ((verified['layers'], 'abc123', True), (['sha256:l1', 'sha256:XX'], 'abc123', False),
                               (verified['layers'], 'older', False)):
        subprocess.run = inspect(layers)
        fk = FakeReplicate(b'')
        fk.get = (lambda latest: lambda url, headers=None, timeout=None, stream=False: Resp(
            body={'latest_version': {'id': latest}}))(latest)
        try:
            v = BE.push_check(RM.Replicate('r8_test', session=fk), 'founder', verified, f'r8.im/founder/{RM.MODEL_NAME}')
            assert ok and v == 'abc123', (layers, latest)
        except RM.ReplicateError as e:
            assert not ok, e
        assert not [c for c in fk.calls if c[0] == 'POST'], 'push-check never creates anything'
finally:
    subprocess.run = saved_run
print('bench push-check (same layers + newest version = the push) and estimate: OK')

# --- real Cycles on the CPU, only with Blender: render_bundle.run's images are render_job's ------------------------------
if R.find_blender() is None:
    print('Blender not available: real render skipped (run render/setup.sh to enable)')
else:
    smoke = {**R.PRESETS['preview'], 'size': 128, 'samples': 4}
    R.PRESETS['smoke'] = smoke
    args = dict(metal='yellow', karat=18, preset='smoke', name='smoke', views=['hero'], seats=[], invent_stones=False,
                conventional=True)
    local = R.render_job(mesh, gems, tmp / 'cpu_local', **args)
    sb = RM.make_bundle(tmp / 'smoke.zip', mesh, gems, render_job=RM.render_job_kwargs(**args),
                        presets={'smoke': smoke})
    del R.PRESETS['smoke']  # the bundle carries it
    z, tj = P.run(sb, tmp / 'cpu_work')
    result, timing = RM.unpack_results(z, tmp / 'cpu_remote')
    assert rel(tmp / 'cpu_remote') == rel(tmp / 'cpu_local'), (rel(tmp / 'cpu_remote'), rel(tmp / 'cpu_local'))
    assert result['render_job']['files'] == [f.relative_to(tmp / 'cpu_local').as_posix() for f in local]
    worst = 0.0
    for f in rel(tmp / 'cpu_local'):
        if f.endswith('.png'):
            a = np.asarray(Image.open(tmp / 'cpu_local' / f), np.int16)
            b2 = np.asarray(Image.open(tmp / 'cpu_remote' / f), np.int16)
            assert a.shape == b2.shape, (f, a.shape, b2.shape)
            worst = max(worst, float(np.abs(a - b2).mean()))
    assert worst < 1.0, f'mean |diff| {worst:.3f} / 255'
    assert timing['device'] == 'CPU' and timing['passes'][0]['cycles']['samples'] == 4, timing
    print(f'CPU render: render_bundle.run == render_job, {len(rel(tmp / "cpu_local"))} files, worst mean |diff| '
          f'{worst:.4f}/255, {timing["render_s"]} s of views, bpy {timing["bpy"]}')
