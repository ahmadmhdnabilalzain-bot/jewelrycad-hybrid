"""Would each audit finding's test fail on the code from before its fix?

For every finding of all.json (frozen: its fix commits and the tests that keep it): the tests at the last fix commit (or `tip`, the first commit holding them all), then
the same tests with the source files as they were before the fix commits. Run from a full clone with every claude/ branch
fetched, the engine environment (`uv sync --locked`) and Blender (`bash render/setup.sh`). The tests run with no network:
`unshare -rn` (Linux, root or user namespaces), because old code run here must not reach a paid service.

    uv run python analysis/audit_2026-12-23/verify/run.py --shard 2/3        # writes results-2-of-3.jsonl beside itself
    uv run python analysis/audit_2026-12-23/verify/run.py --merge            # done.jsonl + results-*.jsonl -> results.jsonl

Shards split what done.jsonl does not already hold, in all.json's order (P0 and P1 first). A shard run again skips what
any result file holds. Result lines carry exception names only; the full messages stay in the machine's errors-*.log (not in git).
"""
import ast, concurrent.futures as cf, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DRIVER = '''import importlib.util,sys
f,*fns=sys.argv[1:]
s=importlib.util.spec_from_file_location(f[:-3],f); m=importlib.util.module_from_spec(s); sys.modules[s.name]=m; s.loader.exec_module(m)
for n in fns: getattr(m,n)(); print("ok",n)
'''


def git(*a, cwd=REPO, **k):
    return subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, text=True, errors='replace', **k)


def files(h):
    return [f for f in git('-c', 'core.quotepath=false', 'show', '--no-renames', '--name-only', '--format=', h).stdout.split('\n') if f]


def is_fix(f):
    """What "the code before the fix" takes back: pages and data too (the agent reads them), never tests or the audit."""
    return not (f.startswith('analysis/') or re.search(r'(^|/)test_\w+\.py$|\.spec\.ts$', f))


def run(wt, tests, seconds, say):
    env = {k: v for k, v in os.environ.items() if not re.search('KEY|TOKEN|SECRET|proxy|^GIT_CONFIG', k, re.I)}
    env.update(PYTHONPATH=f'{wt}/engine', REQUIRE_BLENDER='1')
    env.setdefault('JEWELRY_BPY_PYTHON', str(REPO / 'render/.venv/bin/python'))
    out = []
    for f, fns in tests.items():
        path = wt / f       # as tools/ci_shards.py command(): from the file's folder, -P in engine/cad and engine/bench
        flags = ['-P'] if any(path.is_relative_to(wt / 'engine' / d) for d in ('cad', 'bench')) else []
        cmd = ['unshare', '-rn', 'python3', str(HERE / 'lo.py'), sys.executable, *flags,
               *(['-c', DRIVER, path.name, *fns] if fns else [path.name])]
        try:
            p = subprocess.run(cmd, cwd=path.parent, env=env, capture_output=True, text=True, errors='replace', timeout=seconds)
            missing = re.search(r"No module named '(\w+)'", p.stderr)
            if p.returncode and flags and missing and (path.parent / f'{missing[1]}.py').exists():
                p = subprocess.run([a for a in cmd if a != '-P'],    # an older commit's test imports its neighbour
                                   cwd=path.parent, env=env, capture_output=True, text=True, errors='replace', timeout=seconds)
        except subprocess.TimeoutExpired:
            out.append((f, 'timeout', ''))
            continue
        error = ''
        if p.returncode:
            lines = p.stderr.strip().split('\n')
            line = next((l for l in reversed(lines) if re.match(r'[\w.]*(Error|Exception|Exit)\b', l)), '')
            error = re.match(r'[\w.]*', line).group(0) or f'exit {p.returncode}'
            say(f'== {f}\n' + p.stderr[-4000:])
        out.append((f, 'fail' if p.returncode else 'pass', error))
    return out


def judge(i, v, say):
    out = {'id': i, 'sev': v['sev'], 'tests': v['tests']}
    fixes = [(h, src) for h in v['commits'] if (src := [f for f in files(h) if is_fix(f)])]
    if not fixes:
        return {**out, 'verdict': 'no code change'}
    if not v['tests']:
        return {**out, 'verdict': 'no python test'}
    wt = Path(tempfile.mkdtemp(prefix=f'verify-{i}-'))
    added = git('worktree', 'add', '-q', '-f', '--detach', str(wt), v.get('tip') or v['commits'][-1])
    if added.returncode:
        raise RuntimeError(f'{i}: no worktree (are all claude/ branches fetched, unshallowed?): {added.stderr}')
    try:
        tests = dict(v['tests'])
        out['new'] = run(wt, tests, 900, say)
        alone = [f for f, s, _ in out['new'] if s != 'pass' and tests[f]]
        if alone:           # some pass only in CI's order (an earlier test imports first): the whole file, as CI runs it
            tests.update(dict.fromkeys(alone, []))
            again = {f: row for row in run(wt, {f: [] for f in alone}, 900, say) for f in row[:1]}
            out['new'] = [again.get(row[0], row) for row in out['new']]
            out['whole_test_files'] = alone
        good = {f: tests[f] for f, s, _ in out['new'] if s == 'pass'}
        if not good:
            return {**out, 'verdict': 'cannot tell: does not pass at the fix commit'}
        for h, src in reversed(fixes):
            patch = git('show', '--no-renames', '--binary', '--format=', h, '--', *src).stdout
            if git('apply', '-R', '--3way', '--whitespace=nowarn', '-', cwd=wt, input=patch).returncode:
                for f in src:                   # later work sits on the same lines: take the files as they were
                    if git('checkout', f'{fixes[0][0]}^', '--', f, cwd=wt).returncode:
                        (wt / f).unlink(missing_ok=True)
                out['whole_files'] = True
        out['old'] = run(wt, good, 900, say)
        fails = [e for _, s, e in out['old'] if s != 'pass']
        if not fails:
            verdict = 'NO: passes on the old code'
        elif 'AssertionError' in fails:
            verdict = 'yes'
        elif any(re.match(r'[\w.]*(Import|ModuleNotFound|Attribute|Type|Name|Key)Error', e) for e in fails):
            verdict = 'yes, by a missing name'
        else:
            verdict = f'fails on old code: {fails[0] or "timeout"}'
        if len(good) < len(v['tests']):
            verdict += ' (some test files did not pass at the fix commit)'
        return {**out, 'verdict': verdict}
    finally:
        git('worktree', 'remove', '--force', str(wt))
        shutil.rmtree(wt, ignore_errors=True)


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []


def merge():
    order = json.loads((HERE / 'all.json').read_text())
    rows, seen, double = [], {}, []
    for path in [HERE / 'done.jsonl', *sorted(HERE.glob('results-*-of-*.jsonl'))]:
        for row in read(path):
            if row['id'] in seen:
                double.append(f'{row["id"]} ({seen[row["id"]]}, {path.name})')
            seen[row['id']] = path.name
            rows.append(row)
    missing, unknown = [i for i in order if i not in seen], [i for i in seen if i not in order]
    if double or missing or unknown:
        raise SystemExit(f'refused. double: {double}\nmissing ({len(missing)}): {missing}\nunknown: {unknown}')
    at = list(order)
    (HERE / 'results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in sorted(rows, key=lambda r: at.index(r['id']))))
    print(len(rows), 'findings in results.jsonl')


def main(argv):
    if argv == ['--merge']:
        return merge()
    if len(argv) != 2 or argv[0] != '--shard' or not re.fullmatch(r'[1-9]\d*/[1-9]\d*', argv[1]):
        raise SystemExit(__doc__)
    i, n = map(int, argv[1].split('/'))
    if i > n:
        raise SystemExit(f'shard {i} of {n}')
    frozen = json.loads((HERE / 'all.json').read_text())
    done = {r['id'] for r in read(HERE / 'done.jsonl')}
    mine = [k for k in frozen if k not in done][i - 1::n]
    out, errors = HERE / f'results-{i}-of-{n}.jsonl', HERE / f'errors-{i}-of-{n}.log'
    held = {r['id'] for path in HERE.glob('results-*-of-*.jsonl') for r in read(path)}
    todo = [k for k in mine if k not in held]           # a row taken out of any file is run again by --shard 1/1
    print(f'shard {i}/{n}: {len(mine)} findings, {len(todo)} to run', flush=True)

    def say(text):
        with errors.open('a') as f:
            f.write(text + '\n')
    with cf.ThreadPoolExecutor(3) as pool, out.open('a') as log:
        for future in cf.as_completed([pool.submit(judge, k, frozen[k], say) for k in todo]):
            row = future.result()
            log.write(json.dumps(row) + '\n')
            log.flush()
            print(row['id'], row['sev'], row['verdict'], flush=True)
    print('done', len(todo), '->', out.name)


if __name__ == '__main__':
    main(sys.argv[1:])
