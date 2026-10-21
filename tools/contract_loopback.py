"""A stand-in for the web app on a runner: serves a folder over HTTP (the signed photo URL) and records every
callback POST (web/ENGINE_CONTRACT.md §2) to a JSON-lines file, checking the bearer secret like the app does.
Used by .github/workflows/engine.yml's `dev` job to run the contract stages before the app points at them.

usage: python3 tools/contract_loopback.py --dir in --log callbacks.jsonl --port 8765   (stdlib only)
"""
import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True)
    ap.add_argument('--log', required=True)
    ap.add_argument('--port', type=int, default=8765)
    a = ap.parse_args()
    root, log = Path(a.dir).resolve(), Path(a.log)
    secret = os.environ.get('ENGINE_CALLBACK_SECRET', '')

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def do_GET(self):
            p = (root / self.path.lstrip('/')).resolve()
            if root not in p.parents or not p.is_file():
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(p.read_bytes())

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
            ok = self.headers.get('Authorization') == f'Bearer {secret}'
            try:
                body = json.loads(raw)
            except ValueError:
                body = {'unparsed': raw[:200].decode(errors='replace')}
            files = body.pop('files', None)
            rec = {'t': round(time.time(), 3), 'auth': ok, 'bytes': len(raw), **body,
                   'files': [{k: v for k, v in f.items() if k != 'data_base64'} for f in files or []] or None}
            with open(log, 'a') as f:
                f.write(json.dumps(rec) + '\n')
            self.send_response(200 if ok else 401)
            self.end_headers()
            self.wfile.write(b'{"ok": true}' if ok else b'{"ok": false}')

    ThreadingHTTPServer(('127.0.0.1', a.port), H).serve_forever()


if __name__ == '__main__':
    main()
