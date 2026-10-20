"""Offline check of the Tripo V3 multiview route (no network, no credits).
Run: uv run python tools/test_tripo_multiview.py"""
import json
import tempfile
from pathlib import Path

import tripo_generate as tg

BASE, MV, M = 'https://x/v3', 'mv-uuid-1', 'model-uuid-2'


class Resp:
    def __init__(self, status, body=None, content=b''):
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body

    def raise_for_status(self):
        assert self.status_code == 200


def ok(data):
    return Resp(200, {'code': 0, 'data': data})


class Fake:
    """Scripted API: records every request; reject_autofix makes multiview-to-model answer 1004 to autofix."""

    def __init__(self, reject_autofix=False, nested=False):
        self.calls, self.reject_autofix, self.nested, self.polls = [], reject_autofix, nested, {}

    def request(self, method, url, headers=None, timeout=None, **kw):
        path = url[len(BASE):]
        self.calls.append((method, path, kw.get('json')))
        if path == '/files':
            assert kw['files']['file'][1] == b'PNG', 'upload sends bytes'
            return ok({'file_token': 'file_tok'})
        if path == '/generation/image-to-model':
            return ok({'task_id': M})
        if path == '/generation/image-to-multiview':
            return ok({'task_id': MV})
        if path == '/generation/multiview-to-model':
            if self.reject_autofix and kw['json'].get('enable_image_autofix'):
                return Resp(400, {'code': 1004, 'message': 'invalid parameter'})
            return ok({'task_id': M})
        if path.startswith('/tasks/'):
            tid = path.split('/')[-1]
            self.polls[tid] = self.polls.get(tid, 0) + 1
            if self.polls[tid] == 1:
                return ok({'task_id': tid, 'status': 'running'})
            if tid == MV:
                views = {f'{v}_view_url': f'https://cdn/{v}.png' for v in tg.VIEWS}
                out = {'generate_multiview_image': views} if self.nested else views
                return ok({'task_id': tid, 'status': 'success', 'output': out, 'credits_consumed': 10.0})
            return ok({'task_id': tid, 'status': 'success', 'output': {'model_url': 'https://cdn/m.glb'},
                       'credits_consumed': 40.0})
        raise AssertionError(f'unexpected {method} {url}')

    def get(self, url, timeout=None):
        self.calls.append(('GET', url, None))
        return Resp(200, content=b'glTF....' if url.endswith('.glb') else b'\x89PNG')


def install(fake):
    tg.requests.request, tg.requests.get, tg.time.sleep = fake.request, fake.get, lambda s: None


def posts(fake):
    return [(p, j) for m, p, j in fake.calls if m == 'POST']


# 1. request bodies match the docs
assert tg.multiview_body('file_tok') == {'input': 'file_tok'}
b = tg.multiview_model_body(MV, 'v3.1-20260211', True)
assert b == {'inputs': [{'task_id': MV}], 'model': 'v3.1-20260211', 'texture': False, 'pbr': False,
             'geometry_quality': 'detailed', 'enable_image_autofix': True}, b
assert 'enable_image_autofix' not in tg.multiview_model_body(MV, 'v3.1-20260211', False)
# the single-image body is unchanged
assert tg.request_body('t', 'v3.1-20260211', True) == {'input': 't', 'model': 'v3.1-20260211', 'texture': False,
                                                       'pbr': False, 'geometry_quality': 'detailed',
                                                       'enable_image_autofix': True}
# output parsing: V3 flat keys and the V2 nesting
flat = {f'{v}_view_url': v for v in tg.VIEWS}
assert tg.view_urls(flat) == tg.view_urls({'generate_multiview_image': flat}) == {v: v for v in tg.VIEWS}
try:
    tg.view_urls({'model_url': 'x'})
    raise AssertionError('missing front view must fail')
except tg.TripoError:
    pass

with tempfile.TemporaryDirectory() as d:
    out = Path(d)
    photo = out / 'p.png'
    photo.write_bytes(b'PNG')

    # 2. full run: upload, 2 paid POSTs in order, task.json files written, views + GLB saved
    fake, paid = Fake(), []
    install(fake)
    tg.generate_multiview(BASE, 'x', photo, 'v3.1-20260211', {}, out, autofix=True, before_paid=paid.append)
    assert paid == ['image-to-multiview', 'multiview-to-model'], paid
    p = posts(fake)
    assert [x[0] for x in p] == ['/files', '/generation/image-to-multiview', '/generation/multiview-to-model'], p
    assert p[1][1] == {'input': 'file_tok'} and p[2][1]['inputs'] == [{'task_id': MV}]
    assert (out / 'x.glb').read_bytes().startswith(b'glTF')
    assert all((out / f'x.view_{v}.png').exists() for v in tg.VIEWS)
    meta = json.loads((out / 'x.task.json').read_text())
    assert meta['task_id'] == M and meta['multiview_task_id'] == MV and meta['credits_consumed'] == 40.0
    assert json.loads((out / 'x.mv.task.json').read_text())['credits_consumed'] == 10.0

    # 3. rerun after a crash during polling: both task files exist → no POST at all (nothing paid twice)
    (out / 'x.glb').unlink()
    fake, paid = Fake(), []
    install(fake)
    tg.generate_multiview(BASE, 'x', photo, 'v3.1-20260211', {}, out, autofix=True, before_paid=paid.append)
    assert posts(fake) == [] and paid == [] and (out / 'x.glb').exists()

    # 4. crash after step 1 only: step 1 resumed, only step 2 is paid
    (out / 'x.task.json').unlink()
    (out / 'x.mv.task.json').write_text(json.dumps({'task_id': MV, 'photo': 'p.png'}))
    fake, paid = Fake(nested=True), []
    install(fake)
    tg.generate_multiview(BASE, 'x', photo, 'v3.1-20260211', {}, out, before_paid=paid.append)
    assert paid == ['multiview-to-model'] and [x[0] for x in posts(fake)] == ['/generation/multiview-to-model']

    # 5. autofix rejected with 1004 (not charged) → one retry without it, recorded in task.json
    for f in out.glob('x.*'):
        f.unlink()
    fake = Fake(reject_autofix=True)
    install(fake)
    tg.generate_multiview(BASE, 'x', photo, 'v3.1-20260211', {}, out, autofix=True)
    m2m = [j for p_, j in posts(fake) if p_ == '/generation/multiview-to-model']
    assert len(m2m) == 2 and m2m[0]['enable_image_autofix'] and 'enable_image_autofix' not in m2m[1]
    assert json.loads((out / 'x.task.json').read_text())['autofix'] is False

    # 6. a budget hook that raises stops before anything is paid
    for f in out.glob('x.*'):
        f.unlink()
    fake = Fake()
    install(fake)

    def stop(step):
        raise SystemExit(f'stop before {step}')
    try:
        tg.generate_multiview(BASE, 'x', photo, 'v3.1-20260211', {}, out, before_paid=stop)
        raise AssertionError('should stop')
    except SystemExit:
        pass
    assert [x[0] for x in posts(fake)] == ['/files'] and not (out / 'x.mv.task.json').exists()

    # 7. the single-image route still works through the shared helpers, and resumes without paying
    fake, paid = Fake(), []
    install(fake)
    tg.generate(BASE, 's', photo, 'v3.1-20260211', {}, out, autofix=True, before_paid=paid.append, cache=None)
    assert paid == ['image-to-model'] and (out / 's.glb').exists()
    fake = Fake()
    install(fake)
    tg.generate(BASE, 's', photo, 'v3.1-20260211', {}, out, autofix=True, cache=None)
    assert posts(fake) == []

# 8. the experiment's budget guard (tools/complex_multiview.py): task cap, credit cap, balance, ledger
import complex_multiview as cm  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    cm.OUT = Path(d)
    req = {'plan': cm.PLAN, 'max_tasks': 8, 'budget': 320.0}
    assert cm.remaining(cm.PLAN)[:3] == [('mermaid-multiview', 'image-to-multiview'),
                                         ('mermaid-multiview', 'multiview-to-model'),
                                         ('mermaid-single', 'image-to-model')]
    assert len(cm.remaining(cm.PLAN)) == 7  # 3 single + 2 multiview × 2 steps ≤ 8
    bal = {'v': 500.0}
    tg.balance = lambda base, hdr: bal['v']
    lg = {'events': []}
    cm.check(req, BASE, {}, lg, 'mermaid-multiview', 'image-to-multiview')  # fits
    assert lg['balance_start'] == 500.0
    (cm.OUT / 'mermaid-multiview.mv.task.json').write_text(json.dumps({'task_id': 'a', 'credits_consumed': 30}))
    assert cm.cost('image-to-multiview') == 30.0 and cm.cost('multiview-to-model') == 60.0
    assert cm.remaining(cm.PLAN)[0] == ('mermaid-multiview', 'multiview-to-model')
    bal['v'] = 50.0  # balance below this step's estimate stops
    try:
        cm.check(req, BASE, {}, lg, 'mermaid-multiview', 'multiview-to-model')
        raise AssertionError('balance check must stop')
    except SystemExit:
        pass
    bal['v'] = 470.0
    cm.check(req, BASE, {}, lg, 'mermaid-multiview', 'multiview-to-model')  # 30 + 60 ≤ 320: fits
    for i in range(6):  # 6 × 40 + 30 = 270 spent (+ 1 unfinished at its estimate 40 = 310): 310 + 40 > 320
        (cm.OUT / f'x{i}-single.task.json').write_text(json.dumps({'task_id': str(i), 'credits_consumed': 40}))
    (cm.OUT / 'x6-single.task.json').write_text(json.dumps({'task_id': '6'}))
    assert cm.spent_so_far() == 310.0
    try:
        cm.check(req, BASE, {}, lg, 'dragon-single', 'image-to-model')
        raise AssertionError('credit cap must stop')
    except SystemExit:
        pass
    req['budget'] = 1000.0  # 8 task files → a 9th paid task is refused even with credits to spare
    try:
        cm.check(req, BASE, {}, lg, 'dragon-single', 'image-to-model')
        raise AssertionError('task cap must stop')
    except SystemExit:
        pass
    assert lg['events'][-1].get('stopped') and (cm.OUT / 'ledger.json').exists()
print('ok')
