"""Every test file of the repository is in the CI plan exactly once, and one failure never hides the others.
Run: uv run python test_ci_shards.py"""
import ast
import contextlib
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

import ci_shards as S
import yaml

SHARDS = 60
SECONDS = json.loads(S.TIMINGS.read_text())['seconds']


def test_every_test_file_is_planned_once():
    tracked = subprocess.run(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=S.ROOT, check=True,
                             capture_output=True, text=True).stdout.split('\n')
    tests = sorted(f for f in tracked if re.search(r'(^|/)test_[^/]*\.py$', f) and (S.ROOT / f).exists())
    planned = [t for shard in S.plan(S.all_tests(), SECONDS, SHARDS) for t in shard]
    assert sorted(planned) == tests, f'not planned or planned twice: {set(planned) ^ set(tests)}'
    assert set(S.BLENDER_TESTS) <= set(tests)
    assert not set(SECONDS) - set(tests), f'times of files that are gone: {set(SECONDS) - set(tests)}'


def test_every_test_that_looks_for_blender_gets_it():
    """A file that skips its renders without Blender must be in BLENDER_TESTS, or CI never runs them (RJ-10)."""
    asks = [f for f in S.all_tests() if re.search(r'\bfind_blender\(\)', (S.ROOT / f).read_text())]
    assert 'engine/test_render.py' in asks
    assert not set(asks) - set(S.BLENDER_TESTS), f'never run with Blender in CI: {set(asks) - set(S.BLENDER_TESTS)}'


def test_the_shards_are_balanced():
    got = S.plan(['a', 'b', 'c', 'new'], {'a': 300, 'b': 200, 'c': 90}, 2)
    assert got == [['a', 'c'], ['b', 'new']], got      # `new` counts as 120 s
    work = [sum(SECONDS.get(t, S.DEFAULT_SECONDS) for t in shard) for shard in S.plan(S.all_tests(), SECONDS, SHARDS)]
    assert max(work) <= 15 * 60, f'a shard needs {max(work)} s'


def unmeasured(tests: list[str], seconds: dict) -> list[str]:
    return sorted(set(tests) - set(seconds))


def test_every_test_file_has_a_measured_time():
    assert unmeasured(['a', 'new'], {'a': 1}) == ['new']      # a slow new file must not slip in as 120 s
    missing = unmeasured(S.all_tests(), SECONDS)
    assert not missing, f'run each once and put its seconds into analysis/ci/timings.json: {missing}'


def never_run(source: str) -> list[str]:
    """The test_ functions that a test file defines and does not call when it runs as a script, which is how CI runs it."""
    body = ast.parse(source).body
    used = {id(part): {n.id for n in ast.walk(part) if isinstance(n, ast.Name)} for part in body}
    elsewhere = set().union(*(used[id(p)] for p in body if not getattr(p, 'name', '').startswith('test_')))
    return [] if elsewhere & {'globals', 'vars', 'locals'} else [f.name for f in body if isinstance(f, ast.FunctionDef)
                                                                 and f.name.startswith('test_') and f.name not in elsewhere]


def test_every_test_file_runs_its_tests():
    assert never_run('def test_a(): pass') == ['test_a']      # passes in CI and checks nothing
    assert never_run('def test_a(): pass\ntest_a()') == []
    silent = {f: never_run((S.ROOT / f).read_text()) for f in S.all_tests() if f not in S.BLENDER_TESTS}
    assert not any(silent.values()), {f: names for f, names in silent.items() if names}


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


# A script run from engine/bench has that folder first on sys.path: a name there hides the same name elsewhere.
# ci_shards starts the tests with -P, which leaves the folder off; a script run by hand (python bench/x.py) still has it.
# The exceptions are open faults that no test or sign-off reaches today, not harmless names.
SAME_NAME_IN_BENCH = {
    'finish': 'engine/texture.py imports engine/finish.py; engine/cad imports texture only when a piece asks for one',
    'units': 'engine/castability.py and repair.py import engine/units.py only to guess a scale; the sign-off gives one',
}


def _modules(folder) -> set[str]:
    return {p.stem if p.suffix == '.py' else p.name for p in folder.iterdir()
            if p.suffix == '.py' or (p.is_dir() and not p.name.startswith(('.', '_')) and any(p.glob('*.py')))}


def test_nothing_in_bench_hides_a_module_that_is_imported():
    imported = set()
    for path in (f for d in ('engine', 'render', 'tools') for f in (S.ROOT / d).rglob('*.py') if '.venv' not in f.parts):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.Import):
                imported |= {a.name.split('.')[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                imported.add(node.module.split('.')[0])
    elsewhere = set().union(*(_modules(S.ROOT / d) for d in ('engine', 'render', 'tools')))
    hidden = _modules(S.ROOT / 'engine' / 'bench') & elsewhere & imported
    assert hidden == set(SAME_NAME_IN_BENCH), f'engine/bench hides (or no longer does): {hidden ^ set(SAME_NAME_IN_BENCH)}'


def test_the_script_folder_of_cad_and_bench_files_hides_nothing():
    files = [t for t in S.all_tests() if t.startswith(('engine/cad/', 'engine/bench/'))]
    assert any(t.startswith('engine/bench/part_library/') for t in files)
    assert not [t for t in files if '-P' not in S.command(t)[0]], 'started without -P'
    assert '-P' not in S.command('engine/test_units.py')[0]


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
