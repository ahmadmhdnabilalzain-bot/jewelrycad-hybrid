"""One complex-benchmark design through job.run_job with finish, on its cached mesh (0 credits), #312.

    JOB_KEEP_WORK=1 uv run python analysis/finish_job/run_cb.py <design_id> <src_dir> <job_dir>

The gate's own order (tools/launch_gate.py: US 7, 18k, recommended weight, the policy's first stone), its recorded
reading and fine-detail reading, with the single job only (no retry ladder), so `before_after.py` can measure the
finish on the work meshes. <src_dir> holds the design's cached GLB and photo (launch_gate/sources.yaml).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import job  # noqa: E402
import launch_gate as G  # noqa: E402
import understand as U  # noqa: E402


def main(design_id, src_dir, job_dir):
    s = G._yaml(G.SOURCES)['sources'][design_id]
    src = Path(src_dir)
    reader = U.RecordedProvider(G.readings_for(design_id, s['reading']))
    stone = G.pick_stone(reader.read(None, key=design_id))
    try:
        job.run_job(src / s['photo'], G.RING_SIZE, G.KARAT, G.WEIGHT, stone, job_dir, glb=src / s['glb'],
                    understand_provider=reader, spec_key=design_id, tripo_budget=0, design=design_id,
                    detail_reading=G.detail_reading_for(design_id))
    finally:
        rp = Path(job_dir) / 'job_report.json'
        if rp.exists():
            r = json.loads(rp.read_text())
            print(json.dumps({'status': r.get('status'), 'error': r.get('error'), 'stone': stone,
                              'steps': [(x['step'], x['status'], x['verdict'], x['seconds']) for x in r['steps']]},
                             indent=1, default=str))


if __name__ == '__main__':
    main(*sys.argv[1:])
