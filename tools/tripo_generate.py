"""Phase 0: image-to-3D for the blind holdout photos via Tripo V3.

usage: uv run python tools/tripo_generate.py [--only H1] [--model v3.1-20260211]
API: https://developers.tripo3d.ai (V3; V2→V3 migration guide checked 2026-10-20)
Reads TRIPO_API_KEY from the environment or .env (never printed). Writes phase0/tripo/<H>.glb + <H>.task.json.
Skips designs whose GLB already exists, so reruns don't spend credits.
"""
import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
PHOTOS = ROOT / 'data' / 'holdout' / 'photos'  # from release blind-holdout-v1/holdout_photos.zip
OUT = ROOT / 'phase0' / 'tripo'
# A key works in exactly one region: international first, then China mainland (guide §1, B.1).
BASES = ['https://openapi.tripo3d.ai/v3', 'https://openapi.tripo3d.com/v3']
RETRY_CODES = {1007, 2000}  # rate limit, concurrency cap; never retry 1004/2008/2010 (guide §8)
HOLDOUT = {  # from analysis/BLIND_HOLDOUT.md
    'H1': 'Ring083.png', 'H2': '1-165-@R-viwe4.png', 'H3': '1-240-@R-viwe2.png',
    'H4': 'GLBR-0023-01@R-viwe4.png', 'H5': '12-10013P-01@R-viwe1.png',
    'H6': 'Inked{1501644D-B268-44D0-9566-F180D0EFC501}.png_LI.jpg', 'H7': '001-3.jpg',
}


class TripoError(Exception):
    pass


def api_key():
    if os.environ.get('TRIPO_API_KEY'):  # GitHub Actions secret
        return os.environ['TRIPO_API_KEY']
    env = ROOT / '.env'
    for line in (env.read_text(encoding='utf-8').splitlines() if env.exists() else []):
        k, _, v = line.partition('=')
        if k.strip() == 'TRIPO_API_KEY':
            return v.strip().strip('"\'')
    sys.exit('TRIPO_API_KEY not set (env var or .env)')


def call(method, url, hdr, tries=5, **kw):
    """One API call; backoff on 1007/2000/429/5xx, fail fast on everything else."""
    timeout = kw.pop('timeout', 120)
    for attempt in range(tries):
        try:
            r = requests.request(method, url, headers=hdr, timeout=timeout, **kw)
        except requests.RequestException as e:  # network blip: retry like a 5xx
            if attempt == tries - 1:
                raise TripoError(f'network error at {url}: {e!r}')
            time.sleep(2 ** attempt * 3)
            continue
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code == 200 and body.get('code') == 0:
            return body['data']
        if r.status_code == 401:  # auth failure is detected by HTTP status, not body code (§1)
            raise TripoError(f'401 unauthorized at {url} (wrong key or wrong region)')
        retry = r.status_code == 429 or r.status_code >= 500 or body.get('code') in RETRY_CODES
        if not retry or attempt == tries - 1:
            raise TripoError(f'HTTP {r.status_code} code {body.get("code")}: {body.get("message")} '
                             f'| suggestion: {body.get("suggestion")} | request_id: {body.get("request_id")}')
        time.sleep(2 ** attempt * 3)


def pick_base(hdr):
    """Checklist step 1: balance probe decides the region."""
    for base in BASES:
        try:
            bal = call('GET', f'{base}/account/balance', hdr, tries=2)
        except TripoError as e:
            print(f'{base}: {e}')
            continue
        print(f'region {base}: balance {float(bal["balance"])}, frozen {float(bal.get("frozen", 0))}')
        return base
    sys.exit('key rejected by both regions')


def generate(base, hid, photo, model, hdr):
    meta = OUT / f'{hid}.task.json'
    if meta.exists():  # paid task from an earlier run: resume polling, don't pay again
        tid = json.loads(meta.read_text())['task_id']
        print(f'{hid}: resuming task {tid}')
    else:
        # bytes, not a file handle, so a retried upload isn't empty
        up = call('POST', f'{base}/files', hdr, files={'file': (photo.name, photo.read_bytes())})
        task = call('POST', f'{base}/generation/image-to-model', hdr, timeout=60,
                    # geometry only (no texture/pbr), Ultra geometry for fine jewelry detail.
                    # 'model' is the V3 native name of model_version (migration guide §3.1)
                    json={'input': up['file_token'], 'model': model, 'texture': False,
                          'pbr': False, 'geometry_quality': 'detailed'})
        tid = task['task_id']
        meta.write_text(json.dumps({'task_id': tid, 'photo': photo.name, 'model': model}))
    t0 = time.time()
    while True:
        d = call('GET', f'{base}/tasks/{tid}', hdr, timeout=60)
        if d['status'] == 'success':
            break
        if d['status'] not in ('queued', 'running') or time.time() - t0 > 1800:  # unknown status = failed (§5.1)
            # 2008 = moderation, 2018 = queue timeout
            raise TripoError(f'{hid}: task {tid} {d["status"]} error {d.get("error_code")}: {d.get("error_message")}')
        time.sleep(5)
    # single merged key in V3 (§5.2); signed URL valid ~24 h, downloaded right away anyway
    r = requests.get(d['output']['model_url'], timeout=300)
    r.raise_for_status()
    if r.content[:4] != b'glTF':
        raise TripoError(f'{hid}: download is not a GLB ({r.content[:40]!r})')
    (OUT / f'{hid}.glb').write_bytes(r.content)
    meta.write_text(json.dumps({'photo': photo.name, 'model': model,
                                'seconds': round(time.time() - t0), **d}, indent=1))
    print(f'{hid}: ok in {time.time() - t0:.0f}s, credits {d.get("credits_consumed")}')


if __name__ == '__main__':
    args = sys.argv[1:]
    model = args[args.index('--model') + 1] if '--model' in args else 'v3.1-20260211'
    only = args[args.index('--only') + 1] if '--only' in args else None
    OUT.mkdir(parents=True, exist_ok=True)
    hdr = {'Authorization': f'Bearer {api_key()}'}
    base = pick_base(hdr)
    for hid, name in HOLDOUT.items():
        if only and hid != only:
            continue
        if (OUT / f'{hid}.glb').exists():
            print(f'{hid}: exists, skipped'); continue
        generate(base, hid, PHOTOS / name, model, hdr)
