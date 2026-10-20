"""Offline check of Tripo V3 error handling (migration checklist step 6). Run: uv run python tools/test_tripo_retry.py"""
import tripo_generate as tg


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def run(responses):
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return responses[len(calls) - 1]
    tg.requests.request, tg.time.sleep = fake, lambda s: None
    try:
        return tg.call('GET', 'u', {}), len(calls)
    except tg.TripoError as e:
        return e, len(calls)


ok = Resp(200, {'code': 0, 'data': {'x': 1}})
assert run([Resp(429, {'code': 1007}), Resp(500, {}), ok]) == ({'x': 1}, 3)  # 1007/5xx retried
assert run([Resp(200, {'code': 2000}), ok]) == ({'x': 1}, 2)                 # concurrency cap retried
for code, status in ((1004, 400), (2008, 400), (2010, 403)):                 # never retried
    err, n = run([Resp(status, {'code': code}), ok])
    assert isinstance(err, tg.TripoError) and n == 1, (code, n)
err, n = run([Resp(401, {'code': 2}), ok])                                    # auth by HTTP status
assert '401' in str(err) and n == 1
print('ok')
