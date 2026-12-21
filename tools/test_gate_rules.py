"""Run: uv run python tools/test_gate_rules.py (offline: when a launch-gate run may say PASS, FAIL or INCOMPLETE; which
results count; the one-hour limit; the child process of the in-session runner)."""
import argparse
import json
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
        '48 of 49 benchmark': (pl | {'incomplete': ['part A: 48 of 49 benchmark designs']}, {}),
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
    assert GR.LIMIT_SECONDS == 3600 and GR.NEW_ATTEMPT_SECONDS < GR.LIMIT_SECONDS < GR.KILL_SECONDS
    ok, t = GR.timed_outcome(Outcome.PASS, 3300, 250)
    assert ok == Outcome.PASS and t['total_seconds'] == 3550
    assert GR.timed_outcome(Outcome.PASS, 3300, None)[0] == Outcome.PASS  # 3300 + the 300 s allowance = 3600
    assert GR.timed_outcome(Outcome.PASS, 3301, None)[0] == Outcome.OVER_TIME
    for impossible in (0, -600):
        try:
            GR.timed_outcome(Outcome.PASS, 3700, impossible)
            raise AssertionError('a free generation must be refused')
        except ValueError:
            pass
    assert GR.timed_outcome(Outcome.ESCALATED, 9999, None)[0] == Outcome.ESCALATED
    print('limit: 60 minutes, the generation of the mesh included')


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


def test_final_reads_the_runs_themselves():
    """The launch decision comes from artifacts of first-attempt runs on main of one engine that never failed."""
    here = GR.identity()
    good = {'id': 1, 'path': W.WORKFLOW, 'head_branch': 'main', 'run_attempt': 1, 'conclusion': 'success',
            'status': 'completed', 'head_sha': here.engine_sha}
    ok = {'verdict': 'PASS', 'run': {'engine_tree': here.engine_tree}}

    def final(ab=ok, c=ok, info=None, history=(), other=None):
        reports = {('1', 'ab'): ab, ('1', 'c'): c} | (other or {})
        return W.final('1', '1', info=lambda rid: good | (info or {}), read=lambda rid, p: reports.get((str(rid), p)),
                       runs=lambda: [good, *history])
    assert final() == {'verdict': 'PASS', 'reasons': []}, final()
    assert final(ab=ok | {'verdict': 'FAIL'})['verdict'] == 'FAIL'
    assert final(c=ok | {'verdict': 'INCOMPLETE'})['verdict'] == 'INCOMPLETE' and final(c=None)['verdict'] == 'INCOMPLETE'
    assert final(c={'verdict': 'PASS', 'run': {'engine_tree': 'other'}})['verdict'] == 'INCOMPLETE'
    for change, why in (({'path': '.github/workflows/other.yml'}, 'other.yml'), ({'head_branch': 'fix/x'}, 'not on main'),
                        ({'run_attempt': 2}, 're-run'), ({'conclusion': 'failure'}, 'ended failure'),
                        ({'head_sha': '0' * 40}, 'another engine')):
        res = final(info=change)
        assert res['verdict'] == 'INCOMPLETE' and why in ' '.join(res['reasons']), (change, res)
    # an earlier failure of the same engine is not undone by starting again
    before = good | {'id': 2, 'conclusion': 'failure'}
    failed = final(history=[before], other={('2', 'ab'): {'verdict': 'FAIL'}})
    assert failed['verdict'] == 'INCOMPLETE' and 'run 2 of the same engine says FAIL' in failed['reasons']
    assert 'without a report' in ' '.join(final(history=[before])['reasons'])
    partial = final(history=[before], other={('2', 'ab'): {'verdict': 'INCOMPLETE'}})
    assert partial['verdict'] == 'PASS', partial
    assert final(history=[before | {'head_sha': '0' * 40}])['verdict'] == 'PASS'  # another engine
    print('launch decision: read from GitHub, one engine, first attempts on main, no earlier failure')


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
    import os
    assert GR.overrides() == 'none', GR.overrides()
    os.environ['JOB_RENDER_PRESET'] = 'preview'
    try:
        assert GR.job_conditions('anthropic', 'anthropic', GR.CAD_JOB)[1]['overrides'] == 'JOB_RENDER_PRESET'
    finally:
        del os.environ['JOB_RENDER_PRESET']


if __name__ == '__main__':
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith('test_')]:
        if fn.__code__.co_argcount:
            with tempfile.TemporaryDirectory() as t:
                fn(Path(t))
        else:
            fn()
    print('test_gate_rules: OK')
