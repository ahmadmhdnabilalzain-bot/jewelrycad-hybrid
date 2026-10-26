"""job.step_finish on a job's saved work meshes (JOB_KEEP_WORK=1), measured (#312).

    uv run python analysis/finish_job/run_step.py <job_dir> <spec_key> <out.json> [mesh-step] [base-step]

<spec_key> `bench:CB08` reads a CB design's recorded bench reading (tools/launch_gate.py), as run_cb.py does.
<job_dir>/work/<mesh-step>.stl (default: the last geometry step before finish, `gallery`) is finished with
<job_dir>/work/<base-step>.stl (default `shank`, the AI form as the shank step leaves it) as the skin. The stones'
guard zones are not in the work files, so here only the skin test protects the seats (the job also guards
SEAT_GUARD_MM round each stone). Records time, peak RSS, the step's report, the finger hole, castability and the
detail metrics (engine/detail_metrics.py) before and after.
"""
import json
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import trimesh  # noqa: E402

import detail_metrics as D  # noqa: E402
import job  # noqa: E402


def main(job_dir, spec_key, out, mesh_step='gallery', base_step='shank'):
    work = Path(job_dir) / 'work'
    mesh = trimesh.load(work / f'{mesh_step}.stl', process=True)
    base = trimesh.load(work / f'{base_step}.stl', process=True)
    rep_job = json.loads((Path(job_dir) / 'job_report.json').read_text())
    provider = None
    if spec_key.startswith('bench:'):
        sys.path.insert(0, str(ROOT / 'tools'))
        import launch_gate as G
        import understand as U
        spec_key = spec_key[len('bench:'):]
        provider = U.RecordedProvider(G.readings_for(spec_key, G._yaml(G.SOURCES)['sources'][spec_key]['reading']))
    spec, _ = job.step_understand(Path(job_dir) / 'input' / rep_job['photo'], spec_key, provider)
    target = rep_job['order']['target_id_mm']
    shank_rep = next(r['report'] for r in rep_job['steps'] if r['step'] == 'shank')
    S = job.module('shank')
    res = {'faces_in': len(mesh.faces), 'id_in': float(S.measure_id(mesh)), 'detail_before': D.measure(mesh)}
    res['printer_before'] = D.printer_ready(res['detail_before'])
    t = time.time()
    fin, rep = job.step_finish(mesh, base, spec, (), (), shank_rep, target)
    res['seconds'] = round(time.time() - t, 1)
    res['peak_rss_gb'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20, 2)
    res['report'] = rep
    res['id_out'] = float(S.measure_id(fin))
    res['detail_after'] = D.measure(fin)
    res['printer_after'] = D.printer_ready(res['detail_after'])
    fin.export(Path(out).with_suffix('.stl'))
    Path(out).write_text(json.dumps(res, indent=1, default=job._jsonable))
    print(json.dumps({k: res[k] for k in ('seconds', 'peak_rss_gb', 'id_in', 'id_out', 'faces_in')}),
          {k: rep.get(k) for k in ('applied', 'kept_up_to', 'skin_share', 'tries', 'faces_out', 'volume_change')})


if __name__ == '__main__':
    main(*sys.argv[1:])
