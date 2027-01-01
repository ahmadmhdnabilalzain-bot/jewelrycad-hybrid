"""The whole test suite on a final tip, one shard per machine of 4 cores and 15 GB.

    uv sync --locked && bash render/setup.sh                     # once per machine
    uv run python analysis/ci/final_run.py check                 # every test file of this tip is in exactly one shard
    uv run python analysis/ci/final_run.py list                  # what each shard runs, and about how long
    uv run python analysis/ci/final_run.py run 3                 # shard 3, numbered as in list; writes final_run_3.json
    uv run python analysis/ci/final_run.py sum final_run_*.json  # one table; exit 1 unless all ran green at this tip

The files of OWN and HEAVY have a shard each; a heavy one runs beside nothing (two need more than 15 GB). The others
are dealt over as few shards as keep every one under 75 minutes, two files at a time. Exit 1 when any file failed.
The shards are planned from the files of the checkout, so a new test is in one of them without an entry here.
"""
from __future__ import annotations

import json
import re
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
OWN = ('tools/test_launch_gate_c.py', 'engine/bench/test_sign_off_complete.py', 'engine/test_handed_over.py',
       'engine/test_handed_over_folder.py', 'engine/test_handed_over_folder_2.py', 'engine/test_seat_detect.py')     # long: a shard each, so none of them holds up a shared one
JOBS, SHARD_MINUTES = 2, 75
LIMIT_SECONDS = 3 * 60 * 60                # only to name a hung file; CI's own 25 minutes cut off files that pass
ENV = c.ENV | {'CI': 'true', 'REQUIRE_BLENDER': '1'}
# a test's own words for a part it did not run; a name that says what the code skips is not one
SKIP = re.compile(r'^\s*(SKIP\b|skipped:|\(no .*skipped\))|\b(not available|not installed|missing|not in this checkout|'
                  r'no Blender)\b.*(skipped|not checked)')


def git(*args: str) -> list[str]:
    return subprocess.run(['git', *args], cwd=c.ROOT, capture_output=True, text=True, check=True).stdout.splitlines()


def tracked_tests() -> list[str]:
    """Every test file git holds, wherever it lies: one in a folder ci_shards does not read is then named."""
    return git('ls-files', ':(top,glob)**/test_*.py')


def skips(log: str) -> list[str]:
    return [line.strip() for line in log.splitlines() if SKIP.search(line)]


def seconds(files: list[str]) -> dict[str, float]:
    """Measured on a 4-core cloud session; a file not measured there takes about 2.8 times its CI time."""
    measured = json.loads((HERE / 'measured_seconds.json').read_text())
    ci = json.loads(c.TIMINGS.read_text())['seconds']
    return {f: measured.get(f) or 2.8 * ci.get(f, c.DEFAULT_SECONDS) for f in files}


def minutes(tests: list[str]) -> float:
    took = seconds(tests).values()
    return max(sum(took) / jobs(tests), max(took)) / 60


def limit(test: str) -> float:
    """What a file may take before it is named as hung: three times what it took, and never under LIMIT_SECONDS."""
    return max(LIMIT_SECONDS, 3 * seconds([test])[test])


def shards() -> list[list[str]]:
    shared = [f for f in c.all_tests() if f not in HEAVY and f not in OWN]
    took = seconds(shared)
    for n in range(1, len(shared) + 1):
        plan = c.plan(shared, took, n)
        if all(minutes(s) <= SHARD_MINUTES for s in plan):
            return [*plan, *([f] for f in (*OWN, *HEAVY))]
    raise SystemExit(f'a shared file is over {SHARD_MINUTES} minutes by itself: give it a shard of its own in OWN')


def jobs(tests: list[str]) -> int:
    return 1 if any(f in HEAVY for f in tests) else JOBS


def plan_problems(files: list[str], plan: list[list[str]]) -> list[str]:
    placed = [f for shard in plan for f in shard]
    return ([f'in no shard: {f}' for f in sorted(set(files) - set(placed))]
            + [f'in {placed.count(f)} shards: {f}' for f in sorted(set(placed)) if placed.count(f) > 1]
            + [f'in a shard but not in the tip: {f}' for f in sorted(set(placed) - set(files))])


def one(test: str, logs: Path) -> dict:
    cmd, cwd = c.command(test)
    log = logs / (test.replace('/', '__') + '.log')
    start = time.monotonic()
    with open(log, 'w') as out:
        try:
            code = str(subprocess.run(cmd, cwd=cwd, env=ENV, stdout=out, stderr=subprocess.STDOUT, timeout=limit(test)).returncode)
        except subprocess.TimeoutExpired:
            code = 'timeout'
    took, skipped = round(time.monotonic() - start), skips(log.read_text(errors='replace'))
    print(f'{test} exit={code} {took}s' + (f' SKIPPED {len(skipped)}: {"; ".join(skipped)}' if skipped else ''), flush=True)
    return {'file': test, 'exit': code, 'seconds': took, 'skips': skipped}


def run(number: int, of: int, tests: list[str], beside: int) -> int:
    logs = Path(tempfile.mkdtemp(prefix='final_run_'))
    record = {'shard': number, 'of': of, 'tip': git('rev-parse', 'HEAD')[0],
              'dirty': bool(git('status', '--porcelain', '--untracked-files=no')), 'start': now()}
    print(f"tip {record['tip']} dirty={record['dirty']} start {record['start']} logs: {logs}", flush=True)
    with ThreadPoolExecutor(beside) as pool:
        record['files'] = list(pool.map(lambda t: one(t, logs), tests))
    record['end'] = now()
    out = Path(f'final_run_{number}.json').resolve()
    out.write_text(json.dumps(record) + '\n')
    red = [r['file'] for r in record['files'] if r['exit'] != '0']
    print(f"end {record['end']}: {len(tests)} files, {len(red)} red: {' '.join(red)}\nwrote {out}")
    return 1 if red else 0


def total(records: list[dict], files: list[str], tip: str) -> tuple[str, list[str]]:
    """The shards' records as one table, and everything that keeps it from being a green run of `tip`."""
    of = max(r['of'] for r in records)
    problems = [f'no output of shard {i}' for i in range(1, of + 1) if i not in [r['shard'] for r in records]]
    rows = {}
    for r in records:
        if r['tip'] != tip:
            problems.append(f"shard {r['shard']} ran at {r['tip']}, not {tip}")
        if r['dirty']:
            problems.append(f"shard {r['shard']} ran with changes not committed")
        rows |= {f['file']: f for f in r['files']}
    problems += [f'not run: {f}' for f in files if f not in rows]
    lines = [f'tip {tip}', '| file | result | seconds | skipped |', '|---|---|---|---|']
    for name, f in sorted(rows.items()):
        result = f"FAIL {f['exit']}" if f['exit'] != '0' else f"{len(f['skips'])} SKIPPED" if f['skips'] else 'ok'
        lines.append(f"| {name} | {result} | {f['seconds']} | {'; '.join(f['skips'])} |")
        if f['exit'] != '0':
            problems.append(f'red: {name}')
    lines += [f"shard {r['shard']}: {r['start']} to {r['end']}" for r in sorted(records, key=lambda r: r['shard'])]
    return '\n'.join(lines), problems


def now() -> str:
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def main(argv: list[str]) -> int:
    plan = shards()
    if argv == ['check']:
        problems = plan_problems(tracked_tests(), plan)
        print('\n'.join(problems) or f"{sum(map(len, plan))} test files, each in exactly one of {len(plan)} shards")
        return 1 if problems else 0
    if argv[:1] == ['sum'] and argv[1:]:
        table, problems = total([json.loads(Path(p).read_text()) for p in argv[1:]], tracked_tests(), git('rev-parse', 'HEAD')[0])
        print(table + '\n' + ('\n'.join(['NOT GREEN:', *problems]) if problems else 'GREEN'))
        return 1 if problems else 0
    if argv == ['list']:
        for i, tests in enumerate(plan, 1):
            print(f'{i:2d}  about {minutes(tests):.0f} min, allow {3 * minutes(tests):.0f}  {len(tests)} files: {" ".join(tests)}')
        return 0
    if len(argv) == 2 and argv[0] == 'run' and argv[1].isdigit() and 1 <= int(argv[1]) <= len(plan):
        tests = plan[int(argv[1]) - 1]
        if problems := plan_problems(tracked_tests(), plan):
            raise SystemExit('\n'.join(problems))
        return run(int(argv[1]), len(plan), tests, jobs(tests))
    raise SystemExit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
