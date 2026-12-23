"""The CI test plan: every test file of the repository, once, split into shards of about equal time.

    uv run python tools/ci_shards.py plan --shards 24            # what each shard runs
    uv run python tools/ci_shards.py run --shard 3/24            # run shard 3 (1-24); exit 1 when any file failed
    uv run python tools/ci_shards.py needs-blender --shard 3/24  # prints yes when it holds a test that renders

A new test file needs no entry anywhere: it is found by its place and name, and counts as DEFAULT_SECONDS until
analysis/ci/timings.json has its time.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ('tools', 'engine', 'engine/cad', 'engine/bench', 'engine/bench/part_library', 'agent/pieces/*')
TIMINGS = ROOT / 'analysis' / 'ci' / 'timings.json'
DEFAULT_SECONDS = 120
FILE_LIMIT_SECONDS = 25 * 60       # under the job's 30 minutes, so a hanging file is named in the table
# engine/bench and agent/pieces tests import the engine's flat modules, so every test finds `engine` on its path
ENV = os.environ | {'PYTHONPATH': os.pathsep.join(filter(None, [str(ROOT / 'engine'), os.environ.get('PYTHONPATH')]))}
# these need Blender (test_render skips its render without)
BLENDER_TESTS = ('engine/test_render.py', 'engine/bench/test_blender.py', 'engine/bench/test_lens.py',
                 'engine/bench/test_judge_cases.py', 'engine/test_jeweller_handover.py', 'tools/test_head_to_head.py',
                 'engine/bench/test_live.py', 'engine/test_handed_over.py', 'engine/test_render_library.py',
                 'engine/test_render_inlays.py', 'tools/test_round_trip.py')


def all_tests() -> list[str]:
    return sorted(str(p.relative_to(ROOT)) for d in FOLDERS for p in ROOT.glob(f'{d}/test_*.py'))


def plan(files: list[str], seconds: dict[str, float], shards: int) -> list[list[str]]:
    """Longest first, each to the shard with the least work so far."""
    def cost(f: str) -> float:
        return seconds.get(f, DEFAULT_SECONDS)
    out: list[list[str]] = [[] for _ in range(shards)]
    for f in sorted(files, key=lambda f: (-cost(f), f)):
        min(out, key=lambda s: sum(map(cost, s))).append(f)
    return out


def command(test: str) -> tuple[list[str], Path]:
    """Each file runs from its own folder. -P in engine/cad and engine/bench: that folder must not hide a module of the
    same name (cad/types.py the standard library's, bench/finish.py engine/finish.py)."""
    path = ROOT / test
    flags = ['-P'] if any(path.is_relative_to(ROOT / 'engine' / d) for d in ('cad', 'bench')) else []
    return [sys.executable, *flags, path.name], path.parent


def run(tests: list[str]) -> list[tuple[str, str, float]]:
    """Every file, also after a failure → (file, 'ok' | 'FAIL' | 'TIMEOUT', seconds)."""
    rows = []
    for test in tests:
        cmd, cwd = command(test)
        print(f'::group::{test}', flush=True)
        t0 = time.monotonic()
        try:
            code = subprocess.run(cmd, cwd=cwd, env=ENV, timeout=FILE_LIMIT_SECONDS).returncode
            state = 'ok' if code == 0 else 'FAIL'
        except subprocess.TimeoutExpired:
            state = 'TIMEOUT'
        rows.append((test, state, time.monotonic() - t0))
        print('::endgroup::', flush=True)
        if state != 'ok':
            print(f'::error::{state} {test}', flush=True)
    return rows


def table(rows) -> str:
    return '\n'.join(['| test | result | seconds |', '|---|---|---|', *(f'| {t} | {s} | {n:.0f} |' for t, s, n in rows)])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=('plan', 'run', 'needs-blender'))
    ap.add_argument('--shard', help='i/n, i from 1')
    ap.add_argument('--shards', type=int, default=24)
    a = ap.parse_args(argv)
    seconds = json.loads(TIMINGS.read_text())['seconds']
    if a.cmd == 'plan':
        for i, tests in enumerate(plan(all_tests(), seconds, a.shards), 1):
            print(f'{i:2d}  {sum(seconds.get(t, DEFAULT_SECONDS) for t in tests):5.0f} s  {" ".join(tests)}')
        return 0
    i, n = map(int, a.shard.split('/'))
    if not 1 <= i <= n:
        raise SystemExit(f'--shard {a.shard}: the first number must be 1 to {n}')
    tests = plan(all_tests(), seconds, n)[i - 1]
    if a.cmd == 'needs-blender':
        print('yes' if set(tests) & set(BLENDER_TESTS) else 'no')
        return 0
    rows = run(tests)
    print(table(rows))
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a') as f:
            f.write(table(rows) + '\n')
    return 0 if all(state == 'ok' for _, state, _ in rows) else 1


if __name__ == '__main__':
    sys.exit(main())
