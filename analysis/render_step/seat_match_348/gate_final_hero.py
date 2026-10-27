"""#348 done-criterion in-session: pavedome on its delivering rung (analysis/pave_dome_walls/gate_region.py, ATTEMPTS=1,
recorded vision, 0 Tripo credits) with ONE extra render: the with-stones hero at the `final` preset (4000 px), from the
job's own cast mesh and stone placements, judged by the matrix bar and render_judge.seat_check exactly as render_job does.
The job's own 16 views render at a 256 px `smoke` preset (only to finish the job; they fail resolution by design).

usage: ATTEMPTS=1 JOB_RENDER_PRESET=smoke uv run python analysis/render_step/seat_match_348/gate_final_hero.py <in dir> <out dir>
"""
import json
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))
import render as R  # noqa: E402
import render_judge as RJ  # noqa: E402
import seat_stones as SS  # noqa: E402

R.PRESETS['smoke'] = {**R.PRESETS['preview'], 'size': 256, 'samples': 8}
OUT = Path(sys.argv[2]) / 'final_hero'
_render_job = R.render_job


def render_job(mesh, gems, out_dir, metal='yellow', karat=None, **kw):
    if not OUT.exists():  # the first attempt's piece only
        stones, seat_rep = SS.fill(mesh, list(gems or []), material=R.gem_key(gems[0].material if gems else 'diamond'),
                                   invent=kw.get('invent_stones', True))
        job = R.RenderJob(mesh, stones, R.metal_key(metal, karat), preset='final', views=['hero'], name='pavedome/final_hero',
                          show_stones=True)
        rep = R.render(job, OUT)
        sc = RJ.seat_check(seat_rep['seats_found'], seat_rep['stones_placed'], seat_rep['empty_seats'], with_stones=True)
        for v in rep['views']:
            if not sc.passed:
                v['verdict'] = 'reject'
                v['failures'] = v.get('failures', []) + sc.failures
        rep['seats'] = seat_rep | {'check': sc.values, 'passed': sc.passed}
        (OUT / 'final_hero.json').write_text(json.dumps(rep, indent=1, default=str))
        print('final hero:', [(v['view'], v['verdict'], v.get('failures'), v.get('piece_px')) for v in rep['views']],
              'seats', {k: seat_rep[k] for k in ('seats_found', 'stones_placed', 'seats_covered', 'empty_seats', 'openings')},
              flush=True)
    return _render_job(mesh, gems, out_dir, metal=metal, karat=karat, **kw)


R.render_job = render_job
sys.argv = [str(ROOT / 'analysis/pave_dome_walls/gate_region.py')] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
