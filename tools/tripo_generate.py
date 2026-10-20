"""Phase 0: image-to-3D for the blind holdout photos via Tripo v3.

usage: uv run python tools/tripo_generate.py [--only H1] [--model v3.1-20260211]
API: https://developers.tripo3d.com/en/docs/generation-image-to-model (checked 2026-10-20)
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
BASE = 'https://openapi.tripo3d.com/v3'
HOLDOUT = {  # from analysis/BLIND_HOLDOUT.md
    'H1': 'Ring083.png', 'H2': '1-165-@R-viwe4.png', 'H3': '1-240-@R-viwe2.png',
    'H4': 'GLBR-0023-01@R-viwe4.png', 'H5': '12-10013P-01@R-viwe1.png',
    'H6': 'Inked{1501644D-B268-44D0-9566-F180D0EFC501}.png_LI.jpg', 'H7': '001-3.jpg',
}


def api_key():
    if os.environ.get('TRIPO_API_KEY'):  # GitHub Actions secret
        return os.environ['TRIPO_API_KEY']
    env = ROOT / '.env'
    for line in (env.read_text(encoding='utf-8').splitlines() if env.exists() else []):
        k, _, v = line.partition('=')
        if k.strip() == 'TRIPO_API_KEY':
            return v.strip().strip('"\'')
    sys.exit('TRIPO_API_KEY not set (env var or .env)')


def check(r):
    body = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
    if r.status_code != 200 or body.get('code') != 0:
        sys.exit(f'Tripo error HTTP {r.status_code}: {json.dumps(body)[:500] or r.text[:500]}')
    return body['data']


def generate(hid, photo, model, hdr):
    up = check(requests.post(f'{BASE}/files', headers=hdr, files={'file': photo.open('rb')}, timeout=120))
    task = check(requests.post(f'{BASE}/generation/image-to-model', headers=hdr, timeout=60,
                               # geometry only (no texture/pbr), Ultra geometry for fine jewelry detail
                               json={'input': up['file_token'], 'model': model, 'texture': False,
                                     'pbr': False, 'geometry_quality': 'detailed'}))
    tid = task['task_id']
    t0 = time.time()
    while True:
        d = check(requests.get(f'{BASE}/tasks/{tid}', headers=hdr, timeout=60))
        if d['status'] == 'success':
            break
        if d['status'] in ('failed', 'cancelled') or time.time() - t0 > 900:
            sys.exit(f'{hid}: task {tid} ended {d["status"]}: {json.dumps(d)[:500]}')
        time.sleep(5)
    out = d['output']
    url = out.get('model_url') or out.get('pbr_model_url') or (out.get('model_urls') or [None])[0]
    (OUT / f'{hid}.glb').write_bytes(requests.get(url, timeout=300).content)  # URLs expire in 5 min
    (OUT / f'{hid}.task.json').write_text(json.dumps({'photo': photo.name, 'model': model,
                                                      'seconds': round(time.time() - t0), **d}, indent=1))
    print(f'{hid}: ok in {time.time() - t0:.0f}s')


if __name__ == '__main__':
    args = sys.argv[1:]
    model = args[args.index('--model') + 1] if '--model' in args else 'v3.1-20260211'
    only = args[args.index('--only') + 1] if '--only' in args else None
    OUT.mkdir(parents=True, exist_ok=True)
    hdr = {'Authorization': f'Bearer {api_key()}'}
    for hid, name in HOLDOUT.items():
        if only and hid != only:
            continue
        if (OUT / f'{hid}.glb').exists():
            print(f'{hid}: exists, skipped'); continue
        generate(hid, PHOTOS / name, model, hdr)
