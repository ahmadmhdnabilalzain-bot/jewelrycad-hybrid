"""A finished job's skin measured before and after `finish` from its work meshes (JOB_KEEP_WORK=1), #312.

    uv run python analysis/finish_job/before_after.py <job_dir> <out.json> [before-step] [rss.txt]

Before is <job_dir>/work/<before-step>.stl (default `inlays`, the last geometry step before finish), after is
work/finish.stl. Both get the house metrics (engine/finish_surface.py) and the detail metrics
(engine/detail_metrics.py). With rss.txt ("epoch rss_kb" lines sampled over the job), the peak per step is added.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import trimesh  # noqa: E402

import detail_metrics as D  # noqa: E402
import finish_surface as FM  # noqa: E402


def peaks(report, rss):
    S = [line.split() for line in Path(rss).read_text().splitlines()]
    t0 = float(S[0][0])
    pts = [(float(a) - t0, int(b) / 1e6) for a, b in S]
    c = pts[-1][0] - sum(s['seconds'] or 0 for s in report['steps'])  # uv start-up before the first step
    out = {}
    for s in report['steps']:
        a, c = c, c + (s['seconds'] or 0)
        v = [g for t, g in pts if a <= t <= c]
        if v:
            out[s['step']] = round(max(v), 2)
    return round(max(g for _, g in pts), 2), out


def main(job_dir, out, before='inlays', rss=None):
    job_dir = Path(job_dir)
    rep = json.loads((job_dir / 'job_report.json').read_text())
    fin = next(s for s in rep['steps'] if s['step'] == 'finish')
    res = {'job_seconds': rep['seconds'], 'status': rep['status'], 'finish': fin['report'],
           'finish_seconds': fin['seconds'], 'steps': [(s['step'], s['seconds'], s.get('faces')) for s in rep['steps']]}
    if rss:
        res['peak_rss_gb'], res['peak_rss_gb_by_step'] = peaks(rep, rss)
    for k, step in (('before', before), ('after', 'finish')):
        m = trimesh.load(job_dir / 'work' / f'{step}.stl', process=True)
        s = FM.score(m, True)
        d = D.measure(m)
        res[k] = {'house': FM.flat(s), 'grade': FM.grade(s), 'detail': {x: d[x] for x in (
            'faces', 'chord_um', 'turn_deg', 'turn_wide_deg', 'turn_surface_deg', 'detail_edge_mm', 'resolvable_mm')},
            'printer_ready': D.printer_ready(d)}
        print(k, json.dumps(res[k]['house']), json.dumps(res[k]['detail']['chord_um']), res[k]['detail']['turn_surface_deg'],
              flush=True)
    Path(out).write_text(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main(*sys.argv[1:])
