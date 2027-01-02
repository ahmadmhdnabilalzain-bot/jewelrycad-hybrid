"""Run: uv run python tools/test_gate_rules.py (offline: when a launch-gate run may say PASS, FAIL or INCOMPLETE; which
results count; the one-hour limit; the child process of the in-session runner)."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'engine'))
import gate_rules as GR  # noqa: E402
import launch_gate as G  # noqa: E402
import launch_gate_local as L  # noqa: E402
import gate_workflow as W  # noqa: E402
from gate_rules import Outcome, Verdict  # noqa: E402

# what GitHub sets in the only place whose report may decide a launch
GATE_ENV = {'GITHUB_WORKFLOW_REF': f'{GR.REPO}/{GR.WORKFLOW}@refs/heads/main', 'GITHUB_RUN_ATTEMPT': '1'}
RUN = {'nonce': 'n1', 'engine_sha': 'abc', 'engine_tree': 't1', 'dirty': False}


def result(design, outcome, run=RUN, conditions=GR.LAUNCH_CONDITIONS, **extra):
    return {'id': design, 'part': 'A', 'piece': 'ring', 'blocks': ['piece.ring'], 'outcome': outcome, 'failing': [],
            'run': run, 'conditions': conditions} | extra


def ready_plan(n_fresh=15):
    """A plan whose sets are complete: every part A design plus n_fresh part B ones."""
    pl = G.plan() | {'run': RUN}
    assert pl['incomplete'] == []
    row = next(d for d in pl['designs'] if d['runnable'])
    pl['designs'] = [d | {'runnable': True} for d in pl['designs'] if d['part'] == 'A'] \
        + [row | {'id': f'F{i:02d}', 'part': 'B', 'group': 'fresh'} for i in range(n_fresh)]
    pl['fresh'] = {'min': 15, 'n': n_fresh, 'frozen_at': 'abc', 'problems': []}
    return pl


def report(tmp, pl, changed=()):
    """The report of a run in which every planned design passed, except the `changed` results (None = no result)."""
    rows = {d['id']: result(d['id'], 'pass') for d in pl['designs']} | dict(changed)
    folder = Path(tempfile.mkdtemp(dir=tmp))
    for i, r in rows.items():
        if r is not None:
            GR.write_json(folder / 'results' / i / 'result.json', r)
    return G.report(pl, folder / 'results', folder / 'report')


def test_only_a_full_clean_live_run_passes(tmp):
    pl = ready_plan()
    assert report(tmp, pl)['verdict'] == Verdict.PASS
    for k, elsewhere in (('GITHUB_WORKFLOW_REF', None), ('GITHUB_WORKFLOW_REF', GATE_ENV['GITHUB_WORKFLOW_REF'] + '2'),
                         ('GITHUB_RUN_ATTEMPT', '2')):  # a session, another branch, a re-run
        os.environ.pop(k) if elsewhere is None else os.environ.update({k: elsewhere})
        try:
            res = report(tmp, pl)
            assert res['verdict'] == Verdict.INCOMPLETE and 'evidence only' in res['incomplete'][0], (k, elsewhere, res['incomplete'])
        finally:
            os.environ.update(GATE_ENV)
    dirty = RUN | {'dirty': True}
    cases = {
        'uncommitted': (pl | {'run': dirty}, {}),
        'partial run': (pl | {'only': ['CB01']}, {}),
        'judge = recorded': (pl, {'CB01': result('CB01', 'pass',
                                                 conditions=GR.LAUNCH_CONDITIONS | {'judge': 'recorded'})}),
        'reading = recorded': (pl, {'CB01': result('CB01', 'pass',
                                                   conditions=GR.LAUNCH_CONDITIONS | {'reading': 'recorded'})}),
        'construction = mesh': (pl, {'CB01': result('CB01', 'pass',
                                                    conditions=GR.LAUNCH_CONDITIONS | {'construction': 'mesh'})}),
        'benchmark: missing CB01': (pl | {'incomplete': ['part A: benchmark: missing CB01']}, {}),
        'overrides = JOB_RENDER_PRESET': (pl, {'CB01': result('CB01', 'pass', conditions=GR.LAUNCH_CONDITIONS
                                                              | {'overrides': 'JOB_RENDER_PRESET'})}),
        'part B: 3 of 15': (pl | {'fresh': pl['fresh'] | {'problems': ['3 of 15 designs']}}, {}),
        'which run and engine': (pl | {'run': None}, {}),
    }
    for why, (plan, changed) in cases.items():
        res = report(tmp, plan, changed)
        assert res['verdict'] == Verdict.INCOMPLETE and any(why in x for x in res['incomplete']), (why, res['incomplete'])
        assert why in (G.markdown(res)), why
    print(f'verdict: a full clean live run passes; {len(cases)} kinds of incomplete run do not')


def test_what_counts_as_a_failure(tmp):
    pl = ready_plan()
    cases = {'missing result': None, 'unknown word': result('CB01', 'pending'), 'no word': result('CB01', None),
             'declined without a reviewer': result('CB01', 'declined_photo'),
             'another run': result('CB01', 'pass', run=RUN | {'nonce': 'n0'}),
             'another engine': result('CB01', 'pass', run=RUN | {'engine_tree': 't0'}),
             'no provenance': result('CB01', 'pass', run=None)}
    want = {'missing result': 'crashed', 'unknown word': 'crashed', 'no word': 'crashed',
            'declined without a reviewer': 'declined_photo', 'another run': 'stale', 'another engine': 'stale',
            'no provenance': 'stale'}
    for name, r in cases.items():
        res = report(tmp, pl, {'CB01': r})
        row = next(x for x in res['results'] if x['id'] == 'CB01')
        assert res['verdict'] == Verdict.FAIL and res['parts']['A']['failures'] == 1, (name, res['parts'])
        assert row['outcome'] == want[name], (name, row['outcome'])
    declined = {d['id']: result(d['id'], 'declined_photo') for d in pl['designs']}
    assert report(tmp, pl, declined)['parts']['A']['failures'] == 49, 'a gate that declines everything must fail'
    print(f'failures: {", ".join(cases)}')


def test_justified_declines(tmp):
    f = tmp / 'declines.yaml'
    f.write_text('declines:\n- {id: CB01, reason: out of focus, reviewer: A. Person}\n')
    assert set(G.justified_declines(f)) == {'CB01'}
    keep, G.JUSTIFIED_DECLINES = G.JUSTIFIED_DECLINES, f
    try:
        pl = ready_plan()
        res = report(tmp, pl, {'CB01': result('CB01', 'declined_photo')})
        assert res['verdict'] == Verdict.PASS and 'reviewer A. Person' in G.markdown(res)  # and the report shows it
        # part B needs 15 delivered designs: declining is never a way to reach the minimum
        f.write_text('declines:\n- {id: F00, reason: out of focus, reviewer: A. Person}\n')
        res = report(tmp, pl, {'F00': result('F00', 'declined_photo')})
        assert res['verdict'] == Verdict.INCOMPLETE and not res['parts']['B']['passed'], res['incomplete']
    finally:
        G.JUSTIFIED_DECLINES = keep
    f.write_text('declines:\n- {id: CB01, reason: out of focus}\n')
    try:
        G.justified_declines(f)
        raise AssertionError('a decline without a reviewer must be refused')
    except SystemExit as e:
        assert 'reviewer' in str(e)
    print('declines: only with a reason and a reviewer; part B counts deliveries')


def test_one_hour_limit():
    assert GR.LIMIT_SECONDS == 3 * 3600 and GR.NEW_ATTEMPT_SECONDS < GR.LIMIT_SECONDS < GR.KILL_SECONDS
    ok, t = GR.timed_outcome(Outcome.PASS, 3300, 250)
    assert ok == Outcome.PASS and t['total_seconds'] == 3550
    assert GR.timed_outcome(Outcome.PASS, 10440, None)[0] == Outcome.PASS  # 10440 + the 360 s allowance = 10800
    assert GR.timed_outcome(Outcome.PASS, 10441, None)[0] == Outcome.OVER_TIME
    nan, inf = float('nan'), float('inf')
    for unreal in (0, -600, -1e9, nan, inf, -inf):  # a time that proves nothing is no pass, on either side
        assert GR.timed_outcome(Outcome.PASS, 100, unreal)[0] == Outcome.OVER_TIME, unreal
        assert GR.timed_outcome(Outcome.PASS, unreal, 100)[0] == Outcome.OVER_TIME, unreal
        assert GR.timed_outcome(Outcome.PASS, unreal, None)[0] == Outcome.OVER_TIME, unreal
    assert GR.timed_outcome(Outcome.ESCALATED, 9999, None)[0] == Outcome.ESCALATED
    print('limit: 180 minutes, the generation of the mesh included')


def test_worst_result_wins():
    rs = [result('X', Outcome.PASS), result('X', Outcome.ESCALATED), result('X', Outcome.PASS)]
    got = GR.worst(rs)
    assert got['outcome'] == Outcome.ESCALATED and got['all_outcomes'] == ['pass', 'escalated', 'pass']
    assert GR.SEVERITY[Outcome.PASS] == max(GR.SEVERITY.values())
    assert set(GR.AB_OUTCOMES) | set(GR.C_OUTCOMES) == set(Outcome)


def options(**kw):
    return argparse.Namespace(**({'vision': 'recorded', 'mesh_path': False, 'no_render': False, 'cad_judge': 'session',
                                  'mem_cap_gb': 0, 'kill_gb': 14, 'resume': False, 'only': 'CB01', 'shard': None,
                                  'solo': False, 'bundle': None, 'run': 't'} | kw))


def run_child(tmp, exit_code=0, killed_for=None, write=None):
    """run_one with a stub child that writes `write` and ends with exit_code; a pass of an older run is in its way."""
    run_dir = Path(tempfile.mkdtemp(dir=tmp))
    out = run_dir / 'out' / 'CB01'
    GR.write_json(out / 'result.json', result('CB01', 'pass'))

    def watch(cmd, *a, **kw):
        if write is not None:
            GR.write_json(out / 'result.json', write)
        return {'exit': exit_code, 'seconds': 1, 'peak_rss_gb': 0, 'killed': killed_for and 'wall time > 1 s',
                'killed_for': killed_for}
    keep = L.fetch, L.watch
    L.fetch, L.watch = (lambda *a: None), watch
    try:
        return L.run_one('CB01', run_dir, options(), RUN)['result']
    finally:
        L.fetch, L.watch = keep


def test_child_process_is_not_trusted(tmp):
    r = run_child(tmp, exit_code=1)
    assert r['outcome'] == 'crashed' and 'exited 1' in r['reason'], r          # the old pass is not read
    r = run_child(tmp, exit_code=0)
    assert r['outcome'] == 'crashed', r                                        # exited 0 but wrote nothing
    r = run_child(tmp, exit_code=139, write=result('CB01', 'pass'))
    assert r['outcome'] == 'crashed' and r['reported'] == 'pass', r            # passed, then died
    assert run_child(tmp, write=result('CB01', 'pass', run=RUN | {'nonce': 'n0'}))['outcome'] == 'stale'
    assert run_child(tmp, exit_code=-9, killed_for='time', write=result('CB01', 'crashed'))['outcome'] == 'over_time'
    assert run_child(tmp, exit_code=-9, killed_for='memory', write=result('CB01', 'crashed'))['outcome'] == 'crashed'
    assert run_child(tmp, write=result('CB01', 'pass'))['outcome'] == 'pass'
    print('child: an old result, a non-zero exit and another run never become a pass')


def test_a_run_name_is_used_once(tmp):
    a = options(bundle=str(tmp / 'b.json'), run='t-once')
    GR.write_json(Path(a.bundle), {'identity': RUN, 'results': {}})
    try:
        L.run_shard(a)
        raise AssertionError('an existing bundle must not be overwritten')
    except SystemExit as e:
        assert '--resume' in str(e)
    a.resume = True
    try:
        L.run_shard(a)
        raise AssertionError('--resume on another engine')
    except SystemExit as e:
        assert 'another engine' in str(e)


def test_output_folder_is_cleared_or_refused(tmp):
    old = tmp / 'old'
    (old / 'job').mkdir(parents=True)
    assert list(GR.fresh_dir(old, G.JOB_FILES).iterdir()) == []
    mine = tmp / 'mine'
    mine.mkdir()
    (mine / 'notes.txt').write_text('keep')
    try:
        GR.fresh_dir(mine, G.JOB_FILES)
        raise AssertionError('a folder that is not ours must be refused')
    except SystemExit:
        assert (mine / 'notes.txt').exists()


def test_engine_identity():
    ident = GR.identity('n')
    assert ident.nonce == 'n' and len(ident.engine_sha) == 40 and len(ident.engine_tree) == 16
    assert GR.identity().nonce != GR.identity().nonce
    assert GR.engine_tree('no-such-commit') is None
    tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', *GR.ENGINE_PATHS], cwd=GR.ROOT, capture_output=True)
    assert tracked.returncode == 0, tracked.stderr.decode()
    assert not any('local' in Path(p).parts for p in GR.ENGINE_PATHS), 'a committed shard bundle must not change the engine'


def test_every_module_the_engine_uses_is_in_its_identity():
    """A script under tools/ that the engine or the gate imports changes what a run builds, so it changes the tree."""
    import ast
    todo = [p for d in ('engine', 'render') for p in (GR.ROOT / d).rglob('*.py') if not p.name.startswith('test_')] \
        + [GR.ROOT / p for p in GR.CODE_PATHS if p.startswith('tools/')]
    used = set()
    while todo:
        path = todo.pop()
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
            for tool in (GR.ROOT / 'tools' / f'{n}.py' for n in names):
                if tool.exists() and tool not in used:
                    used.add(tool)
                    todo.append(tool)
    missing = sorted({str(p.relative_to(GR.ROOT)) for p in used} - set(GR.CODE_PATHS))
    assert not missing, f'imported by the engine or the gate, missing in gate_rules.CODE_PATHS: {missing}'


def test_a_development_run_does_not_use_up_the_fresh_set(tmp):
    pl = ready_plan()
    dev = G.development(pl)
    assert G.uses_fresh_set(pl) and not G.uses_fresh_set(dev)
    assert [d['id'] for d in dev['designs']] == [d['id'] for d in pl['designs'] if d['part'] == 'A']
    res = report(tmp, dev)
    assert res['verdict'] == Verdict.INCOMPLETE and 'development run' in ' '.join(res['incomplete']), res['incomplete']


def test_the_gate_tests_every_piece_the_app_sells():
    sold = re.search(r'PIECE_TYPES = \[(.*?)\]', (GR.ROOT / 'web' / 'lib' / 'types.ts').read_text()).group(1)
    assert set(re.findall(r'"(\w+)"', sold)) - {'auto'} == set(GR.PIECES)


def test_live_conditions():
    for vision, kw, want in (('anthropic', GR.CAD_JOB, GR.LAUNCH_CONDITIONS),
                             ('anthropic', GR.CAD_JOB | {'judge': None}, GR.LAUNCH_CONDITIONS | {'judge': 'none'}),
                             ('anthropic', {'cad': True}, GR.LAUNCH_CONDITIONS
                              | {'construction': 'cad with a mesh fallback'}),
                             ('anthropic', {}, GR.LAUNCH_CONDITIONS | {'construction': 'mesh'}),
                             ('recorded', {}, GR.LAUNCH_CONDITIONS | {'judge': 'recorded', 'construction': 'mesh'})):
        used, got = GR.job_conditions(vision, 'anthropic', kw)
        assert got == want, (vision, kw, got)
    assert GR.job_conditions('anthropic', 'anthropic', GR.CAD_JOB)[0]['judge'] == 'anthropic'


def test_final_reads_the_run_itself():
    """PASS only when everything about the run, and about every other run of the workflow, is proven."""
    here = GR.identity()
    good = {'id': 1, 'display_title': 'launch-gate launch', 'path': GR.WORKFLOW, 'head_branch': 'main', 'run_attempt': 1, 'conclusion': 'success',
            'status': 'completed', 'head_sha': here.engine_sha}
    ok = {'verdict': 'PASS', 'run': {'engine_tree': here.engine_tree}}
    trees = {here.engine_sha: here.engine_tree, 'old': 'older engine'}

    def final(info=None, others=(), **reports):
        """reports: r<run>_<ab|c>=report; run 1 passes both parts unless changed."""
        got = {'r1_ab': ok, 'r1_c': ok} | reports
        return W.final('1', info=lambda rid: good | (info or {}), runs=lambda: [good, *others], tree=trees.get,
                       read=lambda rid, part: got.get(f"r{rid}_{'c' if part == 'C' else 'ab'}"))
    assert final() == {'verdict': 'PASS', 'reasons': []}, final()
    assert final(r1_ab=ok | {'verdict': 'FAIL'})['verdict'] == 'FAIL'
    other = good | {'id': 2, 'conclusion': 'failure'}
    unproven = {
        'parts C: INCOMPLETE': final(r1_c=ok | {'verdict': 'INCOMPLETE'}), 'parts C: no report': final(r1_c=None),
        'about another engine': final(r1_c={'verdict': 'PASS', 'run': {'engine_tree': 'other'}}),
        'other.yml': final({'path': '.github/workflows/other.yml'}), 'fix/x': final({'head_branch': 'fix/x'}),
        'run_attempt is 2': final({'run_attempt': 2}), 'conclusion is failure': final({'conclusion': 'failure'}),
        'not the engine of this checkout': final({'head_sha': 'old'}),
        # the other runs: a failure is not undone by starting again, and what cannot be read is a reason
        'run 2 of the same engine, parts A and B: FAIL': final(others=[other], r2_ab={'verdict': 'FAIL'}, r2_c=ok),
        'run 2 of the same engine, parts C: FAIL': final(others=[other], r2_ab=ok, r2_c={'verdict': 'FAIL'}),
        'run 2 of the same engine, parts C: no report': final(others=[other], r2_ab=ok),
        'run 2 of the same engine is still in_progress': final(others=[other | {'status': 'in_progress'}]),
        'was re-run (attempt 2)': final(others=[other | {'run_attempt': 2}], r2_ab={'verdict': 'INCOMPLETE'}, r2_c=ok),
        'may have tested this engine': final(others=[other | {'head_sha': '0' * 40}])}
    for why, res in unproven.items():
        assert res['verdict'] == 'INCOMPLETE' and why in ' '.join(res['reasons']), (why, res)
    assert final(others=[other], r2_ab={'verdict': 'INCOMPLETE'}, r2_c=ok)['verdict'] == 'PASS'
    # a development run: a recorded judge's no says nothing about a live one, but a crash is a crash
    dev = other | {'display_title': W.DEVELOPMENT_TITLE}
    judged_bad = {'verdict': 'FAIL', 'results': [{'id': 'CB01', 'outcome': 'escalated'}, {'id': 'H1', 'outcome': 'worse'}]}
    assert final(others=[dev], r2_ab=judged_bad, r2_c=judged_bad)['verdict'] == 'PASS'
    assert final(others=[dev])['verdict'] == 'PASS'  # cancelled before its report
    for word in ('crashed', 'over_time', 'bad_delivery', 'no_output'):
        res = final(others=[dev], r2_ab={'verdict': 'FAIL', 'results': [{'id': 'CB07', 'outcome': word}]})
        assert res['verdict'] == 'INCOMPLETE' and f'CB07 {word}' in ' '.join(res['reasons']), res
    assert final(others=[other | {'head_sha': 'old'}])['verdict'] == 'PASS'  # proven to be another engine
    print(f'launch decision: read from GitHub; {len(unproven)} unproven or failed facts each stop it')


def test_github_lists_are_read_to_the_end():
    rows = [{'id': i} for i in range(250)]

    def api(path, total=250):
        page = int(path.rsplit('=', 1)[1])
        return {'total_count': total, 'workflow_runs': rows[(page - 1) * 100:page * 100]}
    assert W.pages('runs', 'workflow_runs', api) == rows
    try:
        W.pages('runs', 'workflow_runs', lambda p: api(p, total=300))
        raise AssertionError('a list that GitHub cut short must stop the decision')
    except SystemExit as e:
        assert '250 of 300' in str(e)
    keep = W.pages, W.subprocess
    W.pages = lambda *a: [{'name': 'launch-gate-c-report', 'expired': False}]
    W.subprocess = type('S', (), {'run': staticmethod(lambda *a, **k: type('R', (), {'returncode': 1, 'stderr': 'net'}))})
    try:
        assert W.read_report('1', 'A and B') is None            # GitHub says that there is none
        W.read_report('1', 'C')
        raise AssertionError('a failed download is not "no report"')
    except SystemExit as e:
        assert 'could not be downloaded' in str(e)
    finally:
        W.pages, W.subprocess = keep


def test_a_used_fresh_set_is_known():
    import known_inputs as K
    a, b = 'sha256:' + 'a' * 64, 'sha256:' + 'b' * 64
    fresh = {'fresh-2': {'F01.glb': a, 'notes.md': None}, 'old': {'x.input.png': b, 'render.png': None}}
    assert K.collect(fresh, about_to_run='fresh-2') == {'b' * 64: 'old/x.input.png'}
    fresh['fresh-2'][K.used_marker('7')] = None                                     # a gate run has built it
    assert K.collect(fresh, about_to_run='fresh-2') == {'a' * 64: 'fresh-2/F01.glb', 'b' * 64: 'old/x.input.png'}
    assert 'a' * 64 in K.collect(fresh, about_to_run='fresh-3')
    try:
        K.collect({'r': {'y.glb': None}}, about_to_run='')
        raise AssertionError('an input without a digest must be an error')
    except SystemExit as e:
        assert 'no sha256' in str(e)


def test_sets_are_exact(tmp):
    import yaml
    import launch_gate_c as C
    assert C.plan()['incomplete'] == []
    keep, data = C.PAIRS, yaml.safe_load(C.PAIRS.read_text())
    C.PAIRS = tmp / 'pairs.yaml'
    try:
        for group, gone in (('pairs', 'rg154'), ('holdouts', 'H4')):
            swapped = {('X1' if i == gone else i): v for i, v in data[group].items()}  # the count stays the same
            C.PAIRS.write_text(yaml.safe_dump(data | {group: swapped}))
            why = ' '.join(C.plan()['incomplete'])
            assert f'missing {gone}' in why and 'not in the set X1' in why, why
    finally:
        C.PAIRS = keep


def test_inputs_are_the_planned_files(tmp):
    (tmp / 'a.glb').write_bytes(b'mesh')
    (tmp / 'a.png').write_bytes(b'photo')
    src = {'glb': 'a.glb', 'photo': 'a.png', 'glb_sha256': GR.file_sha256(tmp / 'a.glb'),
           'photo_sha256': GR.file_sha256(tmp / 'a.png')}
    assert GR.input_problem(src, tmp) is None
    for change, why in (({'photo_sha256': 'a' * 64}, 'another file'), ({'glb_sha256': None}, 'no glb_sha256'),
                        ({'glb_sha256': 'ABC'}, 'no glb_sha256'), ({'photo': 'b.png'}, 'missing')):
        assert why in GR.input_problem(src | change, tmp), change
    print('inputs: a job starts only on exactly the files the plan names')


def test_the_judged_files_are_part_of_the_engine():
    part_c = {p.name for p in (GR.ROOT / 'analysis/launch_gate/part_c').iterdir() if p.suffix in ('.json', '.yaml')}
    listed = {Path(p).name for p in GR.ENGINE_PATHS if 'part_c' in p}
    import launch_gate_c as C
    read = {p.name for p in (C.PAIRS, C.JUDGMENTS, C.RENDER_JUDGMENTS, C.AB_JUDGMENTS, C.HOUSE_REFERENCE)}
    assert read <= listed <= part_c, (read - listed, listed - part_c)


def test_settings_from_the_environment_are_reported():
    assert GR.overrides() == 'none', GR.overrides()
    os.environ['JOB_RENDER_PRESET'] = 'preview'
    try:
        assert GR.job_conditions('anthropic', 'anthropic', GR.CAD_JOB)[1]['overrides'] == 'JOB_RENDER_PRESET'
    finally:
        del os.environ['JOB_RENDER_PRESET']


if __name__ == '__main__':
    os.environ.update(GATE_ENV)
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith('test_')]:
        if fn.__code__.co_argcount:
            with tempfile.TemporaryDirectory() as t:
                fn(Path(t))
        else:
            fn()
    print('test_gate_rules: OK')
