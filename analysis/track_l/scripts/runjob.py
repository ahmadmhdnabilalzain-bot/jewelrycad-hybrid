"""Run the job on a photo with a Tripo hook that refuses to generate (0 credits).
usage: runjob.py PHOTO SPEC_KEY OUT_DIR [session|none] [render]"""
import json, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[3] / 'engine')]
import job

def no_tripo(*a, **k):
    raise RuntimeError('0-credit rule: no Tripo generation')

photo, key, out = sys.argv[1], sys.argv[2], sys.argv[3]
judge = None if len(sys.argv) < 5 or sys.argv[4] == 'none' else sys.argv[4]
render = len(sys.argv) > 5 and sys.argv[5] == 'render'
d = job.run_job(photo, None, 18, job_dir=out, spec_key=key, generate=no_tripo, tripo_budget=0, cad=True,
                render=render, design=key, judge=judge)
r = json.loads((d / 'job_report.json').read_text())
print(json.dumps({k: r.get(k) for k in ('status', 'construction', 'cad_escalation', 'error', 'output')}, indent=1, default=str)[:3000])
for s in r['steps']:
    print(s['step'], s['status'], str(s.get('report'))[:300])
