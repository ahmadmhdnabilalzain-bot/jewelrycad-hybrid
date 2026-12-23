"""The whole test suite on a final tip, one shard per machine of 4 cores and 15 GB.

    uv sync --locked && bash render/setup.sh                     # once per machine
    uv run python analysis/ci/final_run.py list                  # what each shard runs, and about how long
    uv run python analysis/ci/final_run.py run 3                 # shard 3 (1-10): one "file exit=code seconds" line each

The last two shards hold one heavy file each: together they need more than 15 GB. Exit 1 when any file failed.
The shards are planned from the files of the checkout, so a new test is in one of them without an entry here.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tools'))
import ci_shards as c  # noqa: E402

HEAVY = ('engine/test_fine_detail.py', 'engine/test_texture_geometry.py')
LIGHT_SHARDS, JOBS = 8, 2
LIMIT_SECONDS = 60 * 60                 # only to name a hung file; CI's own 25 minutes cut off files that pass
ENV = c.ENV | {'CI': 'true', 'REQUIRE_BLENDER': '1'}


def seconds(files: list[str]) -> dict[str, float]:
    """Measured on a 4-core cloud session; a file not measured there takes about 2.8 times its CI time."""
    measured = json.loads((HERE / 'measured_seconds.json').read_text())
    ci = json.loads(c.TIMINGS.read_text())['seconds']
    return {f: measured.get(f) or 2.8 * ci.get(f, c.DEFAULT_SECONDS) for f in files}


def shards() -> list[list[str]]:
    light = [f for f in c.all_tests() if f not in HEAVY]
    return [*c.plan(light, seconds(light), LIGHT_SHARDS), *([f] for f in HEAVY)]


def one(test: str, logs: Path) -> tuple[str, str]:
    cmd, cwd = c.command(test)
    log = logs / (test.replace('/', '__') + '.log')
    start = time.monotonic()
    with open(log, 'w') as out:
        try:
            code = str(subprocess.run(cmd, cwd=cwd, env=ENV, stdout=out, stderr=subprocess.STDOUT, timeout=LIMIT_SECONDS).returncode)
        except subprocess.TimeoutExpired:
            code = 'timeout'
    print(f'{test} exit={code} {time.monotonic() - start:.0f}s', flush=True)
    return test, code


def run(tests: list[str], jobs: int) -> int:
    logs = Path(tempfile.mkdtemp(prefix='final_run_'))
    print(f'logs: {logs}', flush=True)
    with ThreadPoolExecutor(jobs) as pool:
        red = [t for t, code in pool.map(lambda t: one(t, logs), tests) if code != '0']
    print(f'{len(tests)} files, {len(red)} red: {" ".join(red)}')
    return 1 if red else 0


def main(argv: list[str]) -> int:
    plan = shards()
    if argv == ['list']:
        for i, tests in enumerate(plan, 1):
            jobs = 1 if set(tests) & set(HEAVY) else JOBS
            print(f'{i:2d}  about {sum(seconds(tests).values()) / jobs / 60:.0f} min  {len(tests)} files: {" ".join(tests)}')
        return 0
    if len(argv) == 2 and argv[0] == 'run' and argv[1].isdigit() and 1 <= int(argv[1]) <= len(plan):
        tests = plan[int(argv[1]) - 1]
        return run(tests, 1 if set(tests) & set(HEAVY) else JOBS)
    raise SystemExit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
