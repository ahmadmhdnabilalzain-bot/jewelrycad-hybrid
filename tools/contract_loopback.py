"""A stand-in for the web app's engine API (web/ENGINE_CONTRACT.md) and its private storage, on this machine: gives out
one run's order, takes the files and records every report. engine/test_contract.py uses `LoopbackApp`; the command
runs one real stage of engine/contract.py against it.

usage: uv run python tools/contract_loopback.py --photo ring.png --params params.json --stage analyze --out DIR
       (params.json: `params` as in the contract; ENGINE_DEV_PARAMS as in engine/contract.py)
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class LoopbackApp:
    """One run at a time: `offer` it, let the engine work, read `reports` and `files`."""

    def __init__(self, secret='loopback-secret'):
        self.secret = secret
        self.public, self.files, self.reports, self.seen = {}, {}, [], []
        self.order, self.current, self.answers = None, True, {}
        self.booked = []  # the records of paid requests, as often as the engine sent them
        self.parts, self.multipart = {}, False
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), self._handler())
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def offer(self, stage, photo: bytes, params: dict, attempt=1, **more) -> str:
        """The app has a new run for the engine -> its run id."""
        run_id = str(uuid.uuid4())
        self.public['photo'] = photo
        self.files, self.reports, self.seen, self.current, self.answers, self.booked = {}, [], [], True, {}, []
        self.order = {'run_id': run_id, 'stage': stage, 'attempt': attempt, 'photo_url': f'{self.url}/photo?sig=secret',
                      'params': {'stage': stage, 'attempt': attempt, 'changes': [], **params}, **more}
        return run_id

    def answer(self, what: str, *statuses: int):
        """Answer the next requests of a kind ('order', 'files', 'report', 'records', 'final',
        'put') with these statuses."""
        self.answers[what] = list(statuses)

    def _handler(app):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, status, body=b''):
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

            def handle_one(self):
                path = urllib.parse.urlsplit(self.path).path
                raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                if path.startswith('/api/engine/'):
                    return self.engine_api(path, raw)
                if path.startswith('/mpu/'):
                    return self.multipart(path.removeprefix('/mpu/'), raw)
                if self.command == 'PUT':
                    if planned := app.answers.get('put'):
                        return self.reply(planned.pop(0))
                    app.files[path.removeprefix('/put/')] = raw
                    return self.reply(200, {})
                data = app.public.get(path.lstrip('/'))
                return self.reply(200, data) if data is not None else self.reply(404)

            do_GET = do_POST = do_PUT = handle_one

            def engine_api(self, path, raw):
                if self.headers.get('Authorization') != f'Bearer {app.secret}':
                    return self.reply(401)
                run, _, what = path.removeprefix('/api/engine/runs/').partition('/')
                if not app.order or run != app.order['run_id']:
                    return self.reply(404)
                body = json.loads(raw) if raw else {}
                kind = 'final' if what == 'report' and body.get('status') != 'running' else what or 'order'
                app.seen.append(kind)
                if planned := app.answers.get(kind):
                    return self.reply(planned.pop(0))
                if what == 'report':
                    return self.report(body)
                if not app.current:
                    return self.reply(409)
                if what == 'records':
                    app.booked.append(body['records'])
                    return self.reply(200, {'ok': True})
                if what == 'files':
                    return self.reply(200, {'uploads': [
                        {'name': f['name'], 'url': f"{app.url}/put/{f['name']}", 'headers': {},
                         **({'multipart_url': f"{app.url}/mpu/{f['name']}"} if app.multipart else {})}
                        for f in body['files']]})
                return self.reply(200, app.order)

            def report(self, body):
                if not app.current:
                    return self.reply(200, {'ignored': 'not the current run'})
                if any(len(app.files.get(f['name'], b'')) != f['size'] for f in body.get('files') or []):
                    return self.reply(422)
                app.reports.append(body)
                return self.reply(200, {'status': 'ok'})

            def multipart(self, name, raw):
                action = self.headers['x-mpu-action']
                if action == 'create':
                    app.parts = {}
                    return self.reply(200, {'key': f'jobs/{name}', 'uploadId': 'u1'})
                if (self.headers['x-mpu-key'], self.headers['x-mpu-upload-id']) != (f'jobs%2F{name}', 'u1'):
                    return self.reply(400)
                if action == 'upload':
                    n = int(self.headers['x-mpu-part-number'])
                    app.parts[n] = raw
                    return self.reply(200, {'etag': f'e{n}'})
                listed = json.loads(raw)
                assert all(p['etag'] == f"e{p['partNumber']}" for p in listed), listed
                app.files[name] = b''.join(app.parts[p['partNumber']] for p in listed)
                return self.reply(200, {})
        return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--photo', type=Path, required=True)
    ap.add_argument('--params', type=Path, required=True)
    ap.add_argument('--stage', required=True, choices=('analyze', 'variations', 'build'))
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    app = LoopbackApp()
    run_id = app.offer(a.stage, a.photo.read_bytes(), json.loads(a.params.read_text()))
    env = {**os.environ, 'ENGINE_APP_URL': app.url, 'ENGINE_CALLBACK_SECRET': app.secret, 'RUN_ID': run_id}
    contract = [sys.executable, str(ROOT / 'engine' / 'contract.py')]
    code = 0
    for command in ('start', 'run', 'close'):  # the steps of .github/workflows/engine.yml
        code = code or subprocess.run([*contract, command, '--work', str(a.out / 'stage')], env=env, check=False).returncode
    (a.out / 'files').mkdir(parents=True, exist_ok=True)
    for name, data in app.files.items():
        (a.out / 'files' / name).write_bytes(data)
    (a.out / 'reports.json').write_text(json.dumps(app.reports, indent=1))
    for r in app.reports:
        print(r['status'], r.get('progress') or '', r.get('step') or '', *(f['name'] for f in r.get('files') or []))
    return code


if __name__ == '__main__':
    sys.exit(main())
