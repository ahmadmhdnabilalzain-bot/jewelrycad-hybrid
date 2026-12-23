"""Run: uv run python tools/test_tripo_retry.py (offline: which Tripo V3 calls are sent again; a paid generation never is
after an unclear answer; a paid mesh survives a broken cache; the helpers raise instead of ending the process)."""
import json
import os
import sys
import tempfile
from pathlib import Path

import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tripo_generate as tg  # noqa: E402

import tripo_cache  # noqa: E402  (engine/, on the path via tripo_generate)

PAID = 'https://x/v3/generation/image-to-model'
GLB = b'glTF-mesh'


class Resp:
    def __init__(self, status, body=None, content=b''):
        self.status_code, self._body, self.content = status, body, content

    def json(self):
        if self._body is None:
            raise ValueError('not JSON')
        return self._body

    def raise_for_status(self):
        if self.status_code != 200:
            raise requests.HTTPError(str(self.status_code))


def ok(data):
    return Resp(200, {'code': 0, 'data': data})


def script(answers):
    """The next requests get these answers (an exception is raised) → the list of requests made."""
    calls = []

    def fake(method, url, **kw):
        calls.append((method, url))
        a = answers[len(calls) - 1] if isinstance(answers, list) else answers(method, url, **kw)
        if isinstance(a, Exception):
            raise a
        return a
    tg.requests.request, tg.time.sleep = fake, lambda s: None
    return calls


def run(answers, method='GET', url='u'):
    calls = script(answers)
    try:
        return tg.call(method, url, {}), len(calls)
    except tg.TripoError as e:
        return e, len(calls)


never_connected = requests.ConnectionError(MaxRetryError(None, 'u', NewConnectionError(None, 'refused')))
UNCLEAR = [requests.ReadTimeout('slow'), requests.ConnectionError('reset by peer'), Resp(500, {}), Resp(503, {'code': 1008}),
           Resp(504), Resp(200)]


def test_free_calls_are_retried():
    good = ok({'x': 1})
    assert run([Resp(429, {'code': 1007}), Resp(500, {}), requests.ReadTimeout(), good]) == ({'x': 1}, 4)
    assert run([Resp(200, {'code': 2000}), good]) == ({'x': 1}, 2)               # concurrency cap
    for code, status in ((1004, 400), (2008, 400), (2010, 403)):                 # never retried
        err, n = run([Resp(status, {'code': code}), good])
        assert isinstance(err, tg.TripoAnswer) and err.code == code and n == 1, (code, n)
        assert not isinstance(err, tg.TripoRefused), 'a free call that is refused says nothing about a paid one'
    err, n = run([Resp(401, {'code': 2}), good])                                 # auth by HTTP status
    assert '401' in str(err) and n == 1 and not isinstance(err, tg.TripoRefused)


def test_a_paid_call_is_sent_once():
    for answer in UNCLEAR:
        got, n = run([answer, ok({'task_id': 'second charge'})], 'POST', PAID)
        assert isinstance(got, tg.TripoUnknownCharge) and n == 1, (answer, got, n)
    for refused in (Resp(429, {'code': 1007}), Resp(200, {'code': 2000}), requests.ConnectTimeout(), never_connected):
        assert run([refused, ok({'task_id': 't'})], 'POST', PAID) == ({'task_id': 't'}, 2), refused
    got, n = run([Resp(400, {'code': 1004})], 'POST', PAID)
    assert isinstance(got, tg.TripoRefused) and n == 1


def test_the_task_not_the_status_call_failed(tmp):
    (tmp / 'd.task.json').write_text(json.dumps({'task_id': 'paid'}))
    for answer, kind in ((Resp(403, {'code': 2010}), tg.TripoAnswer), (ok({'status': 'failed'}), tg.TripoTaskFailed)):
        script(lambda *a, **kw: answer)
        try:
            raise AssertionError(tg.generate('https://x/v3', 'd', tmp / 'p.png', 'm', {}, tmp, cache=None))
        except tg.TripoError as e:
            assert type(e) is kind, repr(e)


def server(started, history=()):
    """A Tripo stand-in: `started` answers the paid POST; everything else works."""
    def answer(method, url, **kw):
        if url.endswith('/files'):
            return ok({'file_token': 'f'})
        if '/generation/' in url:
            return started
        if url.endswith('/account/usage/history'):
            assert kw['params']['start_time'] < kw['params']['end_time'] and '+00:00' in kw['params']['start_time']
            return history if isinstance(history, Resp) else ok({'items': list(history)})
        return ok({'status': 'success', 'output': {'model_url': 'https://cdn/m.glb'}, 'credits_consumed': 40})
    return answer


def paid(calls):
    return [u for m, u in calls if m == 'POST' and '/generation/' in u]


def generate(out, started, cache=None, history=()):
    photo = out / 'p.png'
    photo.write_bytes(b'PNG')
    calls = script(server(started, history))
    tg.requests.get = lambda url, timeout=None: Resp(200, content=GLB)
    try:
        return tg.generate('https://x/v3', 'd', photo, 'm', {}, out, cache=cache), calls
    except tg.TripoError as e:
        return e, calls


def test_a_lost_answer_is_looked_for_before_paying_again(tmp):
    err, calls = generate(tmp, requests.ReadTimeout('slow'))
    assert isinstance(err, tg.TripoUnknownCharge) and len(paid(calls)) == 1
    record = json.loads((tmp / 'd.started.json').read_text())
    assert record['route'] == 'image-to-model' and record['started_at'] and not (tmp / 'd.task.json').exists()
    task = {'task_id': 'lost-1', 'type': 'image_to_model', 'created_at': 'then', 'credits_consumed': 40}
    err, calls = generate(tmp, ok({'task_id': 'second charge'}), history=[task])
    assert isinstance(err, tg.TripoUnknownCharge) and 'lost-1' in str(err) and paid(calls) == [], (err, calls)
    err, calls = generate(tmp, ok({'task_id': 'second charge'}), history=Resp(403, {'code': 2010}))
    assert isinstance(err, tg.TripoUnknownCharge) and paid(calls) == [], 'a refused look-up is no refused purchase'
    # the person puts the found id in place: the mesh comes without paying
    (tmp / 'd.task.json').write_text(json.dumps({'task_id': 'lost-1'}))
    (tmp / 'd.started.json').unlink()
    got, calls = generate(tmp, ok({'task_id': 'second charge'}))
    assert got['status'] == 'success' and paid(calls) == [] and (tmp / 'd.glb').read_bytes() == GLB


def test_a_refusal_or_a_success_leaves_no_record(tmp):
    err, _ = generate(tmp, Resp(400, {'code': 2008}))
    assert isinstance(err, tg.TripoRefused) and not (tmp / 'd.started.json').exists()
    got, calls = generate(tmp, ok({'task_id': 't'}))
    assert got['status'] == 'success' and len(paid(calls)) == 1 and not (tmp / 'd.started.json').exists()


class BrokenStore:
    name = 'broken'

    def get(self, key, dest):
        raise tripo_cache.CacheError('HTTP 502')

    def put(self, key, glb, task, meta=None):
        raise requests.ConnectionError('upload lost')


def test_a_broken_cache_never_loses_a_paid_mesh(tmp):
    got, calls = generate(tmp, ok({'task_id': 't'}), cache=BrokenStore())
    assert got['status'] == 'success' and len(paid(calls)) == 1 and (tmp / 'd.glb').read_bytes() == GLB
    mesh = tmp / 'made.glb'
    mesh.write_bytes(GLB)
    task, hit = tripo_cache.generate_cached(b'x', 'm', {}, tmp / 'o.glb', lambda: (mesh, {'task_id': 't'}), BrokenStore())
    assert not hit and task['task_id'] == 't' and 'upload lost' in task['cache_error'] and mesh.exists()


def test_helpers_raise(tmp):
    keep = tg.ROOT, os.environ.pop('TRIPO_API_KEY', None)
    tg.ROOT = tmp
    script(lambda *a, **k: Resp(401, {'code': 2}))
    try:
        for helper in (tg.api_key, lambda: tg.pick_base({})):
            try:
                helper()
                raise AssertionError('must raise')
            except tg.TripoError as e:
                assert 'TRIPO_API_KEY not set' in str(e) or 'no region' in str(e) and '401' in str(e), e
    finally:
        tg.ROOT = keep[0]
        if keep[1]:
            os.environ['TRIPO_API_KEY'] = keep[1]


if __name__ == '__main__':
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith('test_')]:
        if fn.__code__.co_argcount:
            with tempfile.TemporaryDirectory() as t:
                fn(Path(t))
        else:
            fn()
    print('test_tripo_retry: OK')
