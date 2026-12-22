"""Every test file of the repository is in the CI plan exactly once, and one failure never hides the others.
Run: uv run python test_ci_shards.py"""
import contextlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

import ci_shards as S
import yaml

SHARDS = 16
SECONDS = json.loads(S.TIMINGS.read_text())['seconds']


def test_every_test_file_is_planned_once():
    tracked = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=S.ROOT, check=True,
                             capture_output=True, text=True).stdout.split('\n')
    tests = sorted(f for f in tracked if re.search(r'(^|/)test_[^/]*\.py$', f) and (S.ROOT / f).exists())
    planned = [t for shard in S.plan(S.all_tests(), SECONDS, SHARDS) for t in shard]
    assert sorted(planned) == tests, f'not planned or planned twice: {set(planned) ^ set(tests)}'
    assert set(S.BLENDER_TESTS) <= set(tests)
    assert not set(SECONDS) - set(tests), f'times of files that are gone: {set(SECONDS) - set(tests)}'


def test_the_shards_are_balanced():
    got = S.plan(['a', 'b', 'c', 'new'], {'a': 300, 'b': 200, 'c': 90}, 2)
    assert got == [['a', 'c'], ['b', 'new']], got      # `new` counts as 120 s
    work = [sum(SECONDS.get(t, S.DEFAULT_SECONDS) for t in shard) for shard in S.plan(S.all_tests(), SECONDS, SHARDS)]
    assert max(work) <= 15 * 60, f'a shard needs {max(work)} s'


def test_a_shard_runs_on_after_a_failure():
    root, limit = S.ROOT, S.FILE_LIMIT_SECONDS
    with tempfile.TemporaryDirectory() as tmp:
        S.ROOT, S.FILE_LIMIT_SECONDS = Path(tmp), 1
        try:
            for name, code in (('tools/test_bad', 'raise SystemExit(3)'), ('tools/test_slow', 'import time; time.sleep(30)'),
                               ('engine/cad/test_good', 'import types; types.SimpleNamespace')):
                (S.ROOT / name).parent.mkdir(parents=True, exist_ok=True)
                (S.ROOT / f'{name}.py').write_text(code)
            (S.ROOT / 'engine/cad/types.py').write_text('')
            with contextlib.redirect_stdout(io.StringIO()):
                rows = S.run(['tools/test_bad.py', 'tools/test_slow.py', 'engine/cad/test_good.py'])
        finally:
            S.ROOT, S.FILE_LIMIT_SECONDS = root, limit
    assert [r[1] for r in rows] == ['FAIL', 'TIMEOUT', 'ok'], rows


def test_the_workflow_runs_every_shard():
    ci = yaml.safe_load((S.ROOT / '.github/workflows/ci.yml').read_text())['jobs']
    assert ci['test-shard']['strategy']['matrix']['shard'] == list(range(1, SHARDS + 1))
    assert ci['test-shard']['env']['SHARD'].endswith(f'/{SHARDS}')
    final = ci['self-checks']
    assert final.get('name', 'self-checks') == 'self-checks' and final['if'] == 'always()'
    assert set(final['needs']) == set(ci) - {'self-checks'}, 'the required check waits for every other job'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
    print('test_ci_shards: OK')
