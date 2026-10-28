"""Run our full CAD job on a training photo with a cache-only Tripo hook (a miss raises: 0 credits)."""
import json, os, subprocess, sys
from pathlib import Path
ROOT = Path('/home/user/jewelrycad-hybrid')
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools')]
HERE = Path(__file__).resolve().parent
ASSETS = {v: k for k, v in ((l.split(' ', 1)[1], l.split(' ', 1)[0]) for l in (HERE / 'cache_assets.txt').read_text().split('\n') if l)}

def cache_only(image_path, out_dir, budget=0):
    import tripo_generate as T
    key = T.cache_key_for(Path(image_path), 'v3.1-20260211', False)
    out_dir.mkdir(parents=True, exist_ok=True)
    if f'{key}.glb' not in ASSETS:
        raise RuntimeError(f'tripo cache miss {key[:12]}: not generating (0-credit rule)')
    glb = out_dir / 'tripo.glb'
    with open(glb, 'wb') as f:
        subprocess.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                        f'repos/ahmadmhdnabilalzain-bot/jewelrycad-hybrid/releases/assets/{ASSETS[key + ".glb"]}'],
                       stdout=f, check=True)
    return glb, {'cache_hit': key, 'credits': 0}

if __name__ == '__main__':
    import job
    photo, size, key, out = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], sys.argv[4]
    intent = sys.argv[5] if len(sys.argv) > 5 else None
    d = job.run_job(photo, size, 18, job_dir=out, spec_key=key, generate=cache_only, tripo_budget=0,
                    cad=True, intent=intent, render=False, design=key,
                    judge=None if os.environ.get('NO_JUDGE') else 'session')
    r = json.loads((Path(d) / 'job_report.json').read_text())
    print(json.dumps({k: r.get(k) for k in ('status', 'construction', 'cad_escalation', 'error', 'output')}, indent=1, default=str)[:4000])
    for s in r['steps']:
        print(s['step'], s['status'], str(s.get('report'))[:200])
