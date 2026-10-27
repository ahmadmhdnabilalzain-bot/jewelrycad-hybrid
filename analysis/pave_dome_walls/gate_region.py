"""The pavedome gate design on its delivering rung only (#311): one guarded attempt with regions=['pave_dome'],
recorded vision, 0 Tripo credits, as tools/launch_gate.py runs it otherwise.

The full ladder re-runs the freeform seats on the Tripo form at every attempt (2.5 h and up to 14 GB on 4 cores; a
local run was OOM-killed at attempt 02). The pavé dome rebuilds the whole ring and drops those seats
(job.ring_geometry), so this run skips step_seat_detect (recorded as `skipped`) and goes straight to the rung #260
delivered at, with the ladder's `rerender` rung after it.

usage: [WALL_FIELD=lattice] [ATTEMPTS=1] JOB_RENDER_PRESET=preview uv run python analysis/pave_dome_walls/gate_region.py <in dir> <out dir>
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import job  # noqa: E402
import launch_gate as G  # noqa: E402
import retry  # noqa: E402


def skip_detect(*a, **k):
    raise job.Skip('pavé dome rebuilds the whole ring: the Tripo form\'s pavé is dropped (#311 region-only run)')


job.step_seat_detect = skip_detect
if os.environ.get('WALL_FIELD'):  # the comparison run: "lattice" = the side walls as before #311
    import pave_dome
    pave_dome.WALL_FIELD = os.environ['WALL_FIELD']
ATTEMPTS = int(os.environ.get('ATTEMPTS', '2'))


RERENDER = tuple(s for s in retry.LADDER if s.name == 'rerender')  # the ladder's answer to a render_quality fail


def one_rung(*a, **k):
    return retry.guarded_job(*a, **(k | {'max_attempts': ATTEMPTS, 'ladder': RERENDER, 'escalate': False,
                                         'regions': ['pave_dome']}))


res = G.run('pavedome', Path(sys.argv[1]), Path(sys.argv[2]), 'recorded', guarded=one_rung)
print(json.dumps(res, indent=1, default=str)[:3000])
