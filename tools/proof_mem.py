"""Peak memory per job step, for tools/proof_run.py.

    python tools/proof_mem.py <pid> <job_dir> <out.json>

A process of its own (stdlib only): it samples the resident memory of <pid> and everything below it, books each sample
on the step engine/deadline.StepClock says is running (<job_dir>/attempts/NN/step_now.json) and writes
{step: peak GB} to <out.json> whenever a peak rises. It ends with <pid>. Sampled every PERIOD s: a step shorter than
that can be missed, and a spike between two samples is not seen.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
from deadline import STEP_FILE, descendants  # noqa: E402

PERIOD = 0.5
BETWEEN = 'between steps'
GB = 1024 ** 3


def rss_bytes(pid: int) -> int:
    try:
        return int(Path(f'/proc/{pid}/statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')
    except (OSError, IndexError, ValueError):  # it ended while we looked
        return 0


def current_step(job_dir: Path) -> str:
    for f in sorted(job_dir.glob(f'attempts/*/{STEP_FILE}'), reverse=True):
        try:
            return json.loads(f.read_text())['step']
        except (OSError, ValueError, KeyError):
            continue
    return BETWEEN


def alive(pid: int) -> bool:
    """A zombie is over: its parent has not collected it yet, but it holds no memory and runs no step."""
    try:
        return Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()[0] != 'Z'
    except OSError:
        return False


def sample(pid: int, job_dir: Path, peaks: dict[str, float]) -> bool:
    """One sample booked on the running step → whether a peak rose."""
    me = os.getpid()
    total = sum(rss_bytes(p) for p in (pid, *descendants(pid)) if p != me) / GB
    step = current_step(job_dir)
    if round(total, 2) <= peaks.get(step, 0):
        return False
    peaks[step] = round(total, 2)
    return True


def main(pid: int, job_dir: Path, out: Path):
    peaks: dict[str, float] = {}
    while alive(pid):
        if sample(pid, job_dir, peaks):
            part = out.with_suffix('.part')
            part.write_text(json.dumps(peaks))
            part.replace(out)  # a kill never leaves half a file
        time.sleep(PERIOD)


if __name__ == '__main__':
    main(int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
