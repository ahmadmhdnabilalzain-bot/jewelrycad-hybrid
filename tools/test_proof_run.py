"""Run: uv run python tools/test_proof_run.py (offline: the set checks, the hash shards, the offline guard, the failure
rules on real child processes, resume without overwriting, the merge and the report)."""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'engine'))
import proof_run as P  # noqa: E402
from gate_rules import Outcome, RunIdentity  # noqa: E402

SHA = 'a' * 64
OPTIONS = {'render': False, 'paid': False, 'time_limit': 60.0, 'mem_cap_gb': 0, 'kill_gb': 4.0}
ENGINE = RunIdentity('n1', 'e' * 40, 'tree1', False)


def row(i, kind='ring', **more):
    return {'id': i, 'kind': kind, 'photo': {'path': 'x.png', 'sha256': SHA}, 'glb': {'path': 'x.glb', 'sha256': SHA},
            'reading': {'file': P.UNDERSTANDING, 'key': 'rg154'}, 'judgment': 'none'} | more


def refused(fn, *args, word=''):
    try:
        fn(*args)
    except SystemExit as e:
        assert word in str(e), (word, str(e))
        return
    raise AssertionError(f'{fn.__name__} accepted {args}')


def test_set_checks(tmp):
    f = tmp / 's.yaml'
    for bad, word in (([row('a'), row('a')], 'twice'), ([row('a', kind='watch')], 'kind'), ([row('../a')], 'letters'),
                      ([row('a', photo={'path': 'x', 'sha256': '12'})], 'sha256'), ([], 'no designs'),
                      ([row('a', size={'length_mm': 180})], 'not a size'), ([row('a', size={})], 'not a size'),
                      ([row('a', kind='earrings', size={'us': 7})], 'not a size'),
                      ([row('a', size={'us': -1})], 'not a size')):
        f.write_text(json.dumps({'designs': bad}))
        refused(P.load_set, f, word=word)


def test_known_set_holds_every_design_and_reading():
    rows = P.known_set()
    ids = [r['id'] for r in rows]
    readings = json.loads((P.ROOT / P.UNDERSTANDING).read_text())['readings']
    assert len(ids) == len(set(ids))
    assert set(P.GR.BENCHMARK_IDS) <= set(ids) and set(readings) <= set(ids)
    assert not any('target' in json.dumps(r['photo']) + json.dumps(r['glb']) for r in rows)
    f = P.ROOT / 'analysis' / 'proof_plan' / 'sets' / 'known.yaml'
    assert P.load_set(f) == rows, 'analysis/proof_plan/sets/known.yaml is stale: run known-set again'


def test_shards_by_hash():
    ids = [f'd{i}' for i in range(200)]
    for n in (1, 3, 7):
        of = {i: P.shard_of(i, n) for i in ids}
        assert set(of.values()) == set(range(1, n + 1))
    assert P.shard_of('CB01', 5) == P.shard_of('CB01', 5) == int(__import__('hashlib').sha256(b'CB01').hexdigest(), 16) % 5 + 1


def test_offline_removes_keys_and_paid_needs_a_budget():
    env = {'ANTHROPIC_API_KEY': 'k', 'TRIPO_API_KEY': 'k', 'GH_TOKEN': 't', 'PATH': '/bin'}
    off = P.child_env(False, env)
    assert off['PATH'] == '/bin' and not {'ANTHROPIC_API_KEY', 'TRIPO_API_KEY', 'GH_TOKEN'} & set(off)
    assert P.child_env(True, env)['TRIPO_API_KEY'] == 'k'
    import argparse
    base = dict(attempts=None, render=False, time_limit=1, mem_cap_gb=1, kill_gb=1)
    for paid, budget in ((True, None), (False, 80)):
        refused(P.options_of, argparse.Namespace(paid=paid, budget_credits=budget, **base), [], word='--budget-credits')


def test_customer_path_offline_and_verdicts(tmp):
    seen = {}

    def guarded(status):
        def job(photo, size, karat, weight, stone, job_dir, **kw):
            seen.update(kw)
            return {'status': status, 'tripo': {'credits': 0}}
        return job

    inputs = {'photo': str(tmp / 'p.png'), 'glb': None}
    run = ENGINE.as_dict()
    good, bad = (lambda d: {'problems': []}), (lambda d: {'problems': ['castability: FAIL']})
    for n, (status, recheck, outcome) in enumerate((
            ('delivered', good, Outcome.PASS), ('delivered', bad, Outcome.BAD_DELIVERY),
            ('escalated', good, Outcome.ESCALATED), ('render_pending', good, Outcome.RENDER_PENDING),
            ('something_new', good, Outcome.ESCALATED), ('declined', good, Outcome.DECLINED_PHOTO))):
        res = P.run_design(row('a'), inputs, tmp / str(n), run, OPTIONS, guarded=guarded(status), recheck=recheck)
        assert res['outcome'] == outcome, (status, res)
    assert seen['max_tripo_calls'] == 0 and seen['escalation_tripo_calls'] == 0 and seen['cad_only'] and seen['cad']
    assert seen['understand_provider'].name == 'recorded' and seen['final_render'] is False
    res = P.run_design(row('a', reading=None), inputs, tmp / 'r', run, OPTIONS, guarded=guarded('delivered'))
    assert res['outcome'] == Outcome.NOT_RUNNABLE and 'reading' in res['reason']

    def boom(*a, **kw):
        raise ZeroDivisionError('x')

    res = P.run_design(row('a'), inputs, tmp / 'b', run, OPTIONS, guarded=boom)
    assert res['outcome'] == Outcome.CRASHED and 'ZeroDivisionError' in res['reason']


def test_every_kind_is_ordered_in_its_own_size(tmp):
    sizes = []

    def job(photo, size, *a, **kw):
        sizes.append(size)
        return {'status': 'escalated'}

    rows = [row(k, kind=k) for k in P.KINDS] + [row('own', kind='bracelet', size={'wrist_mm': 170})]
    for n, r in enumerate(rows):
        res = P.run_design(r, {'photo': 'p.png', 'glb': None}, tmp / str(n), ENGINE.as_dict(), OPTIONS, guarded=job)
        assert res['order_size'] == sizes[-1] == P.order_size(r), res
    assert sizes == [{'us': 7}, {'length_mm': 180}, {'length_mm': 180}, {'length_mm': 450}, {}, {}, {'wrist_mm': 170}]


def test_the_hour_is_the_jobs_clock_not_the_pictures(tmp):
    def job(verified_after_s):
        return lambda *a, **kw: {'status': 'delivered', 'verified_after_s': verified_after_s}

    def run(name, seconds):
        return P.run_design(row('a', tripo_seconds=600), {'photo': 'p.png', 'glb': None}, tmp / name, ENGINE.as_dict(),
                            OPTIONS, guarded=job(seconds), recheck=lambda d: {'problems': []})

    assert run('in', P.GR.LIMIT_SECONDS - 601.0)['outcome'] == Outcome.PASS
    assert run('late', P.GR.LIMIT_SECONDS - 599.0)['outcome'] == Outcome.OVER_TIME  # + 600 s of sketch generation
    ns = __import__('argparse').Namespace(attempts=None, paid=False, budget_credits=None, render=False, time_limit=None,
                                          mem_cap_gb=1, kill_gb=1)
    assert P.options_of(ns, [])['time_limit'] == P.GR.LIMIT_SECONDS + P.KILL_SPARE_SECONDS


def test_stopped_job_says_why(tmp):
    got = P.diagnose(row('a'), {'outcome': Outcome.ESCALATED, 'stopped': "check was stopped: the job's time is over"},
                     tmp, tmp / 'none.log')
    assert "job's time is over" in got['cause'], got


def test_peak_memory_is_booked_on_the_running_step(tmp):
    import proof_mem
    out = tmp / 'job'
    code = ('import json,time,sys;from pathlib import Path\n'
            f'd=Path({str(out)!r})/"attempts"/"00";d.mkdir(parents=True)\n'
            '(d/"step_now.json").write_text(json.dumps({"step":"cad_build"}));x=bytearray(300*2**20);time.sleep(2)\n')
    child = __import__('subprocess').Popen([sys.executable, '-c', code])
    proof_mem.main(child.pid, out, tmp / 'memory.json')  # ends with the process it watches
    child.wait()
    assert json.loads((tmp / 'memory.json').read_text())['cad_build'] > 0.29
    words = P.peak_words({'peak_rss_gb': 0.4, 'step_peak_gb': {'cad_build': 0.3, 'check': 0.1}})
    assert words == '0.4 (cad_build)'


def script(code):
    """A stand-in for the design process: `out` is its job folder."""
    return lambda spec: [sys.executable, '-c',
                         f'import json,sys,time;from pathlib import Path\nout=Path({str(spec.parent)!r})\n{code}']


def test_killed_crashed_and_unknown_children_are_failures(tmp):
    def go(name, code, **opts):
        return P.launch(row(name), {}, tmp / name, tmp / f'{name}.log', ENGINE.as_dict(), OPTIONS | opts,
                        command=script(code))

    slow = go('slow', "print('[job] cad_reference ...',flush=True);print('[job] cad_reference: ok',flush=True)\n"
                      "print('[job] cad_build ...',flush=True);time.sleep(30)", time_limit=2.0)
    assert (slow['outcome'], slow['failing_step']) == (Outcome.OVER_TIME, 'cad_build'), slow
    dead = go('dead', "print('[job] repair ...',flush=True);sys.exit(3)")
    assert (dead['outcome'], dead['failing_step']) == (Outcome.CRASHED, 'repair') and '3' in dead['cause'], dead
    shot = go('shot', 'import os;os.kill(os.getpid(), 9)')
    assert shot['outcome'] == Outcome.CRASHED and 'killed by the system' in shot['cause'], shot
    silent = go('silent', 'pass')
    assert silent['outcome'] == Outcome.CRASHED, silent
    big = go('big', 'x=bytearray(600*2**20);time.sleep(30)', kill_gb=0.3)
    assert big['outcome'] == Outcome.CRASHED and 'GB' in big['cause'] and big['peak_rss_gb'] > 0.3, big
    write = ("(out/'result.json').write_text(json.dumps({'id':'odd','outcome':'splendid',"
             f"'run':{ENGINE.as_dict()!r}}}))")
    odd = go('odd', write)
    assert odd['outcome'] == Outcome.CRASHED and 'splendid' in odd['cause'], odd


def test_first_failing_step(tmp):
    def job(report, guarded=None):
        d = tmp / str(len(list(tmp.iterdir())))
        (d / 'attempts' / '00').mkdir(parents=True)
        (d / 'attempts' / '00' / 'job_report.json').write_text(json.dumps(report))
        (d / 'job_report.json').write_text(json.dumps(guarded or {}))
        return d

    ok = {'step': 'preprocess', 'status': 'ok', 'verdict': 'n/a', 'seconds': 1.5}
    failed = {'step': 'cad_build', 'status': 'failed', 'report': 'PlanGap: claw: no stone', 'seconds': 2}
    d = job({'steps': [ok, failed]})
    assert P.first_failure(d) == ('cad_build', 'PlanGap: claw: no stone')
    assert P.step_seconds(d) == {'preprocess': 1.5, 'cad_build': 2.0}
    d = job({'steps': [ok], 'cad_escalation': {'step': 'cad_intent', 'why': 'no CAD path for a bracelet'}})
    assert P.first_failure(d) == ('cad_intent', 'no CAD path for a bracelet')
    d = job({'steps': [ok]}, {'attempts': [{'verify': {'failing': ['weight'],
                                                       'checks': {'weight': {'reason': '14 g'}}}}]})
    assert P.first_failure(d) == ('verify:weight', '14 g')
    no_sketch = job({'steps': [{'step': 'image_to_3d', 'status': 'failed', 'report': 'Tripo budget spent'}]})
    got = P.diagnose(row('a', glb=None), {'outcome': Outcome.ESCALATED}, no_sketch, tmp / 'none.log')
    assert got['failing_step'] == 'image_to_3d' and 'no cached 3D sketch' in got['cause']
    went_on = job({'sketch': 'none: designed from the reading alone', 'steps': [
        {'step': 'image_to_3d', 'status': 'failed', 'report': 'Tripo budget spent'},
        {'step': 'quality', 'status': 'ok', 'verdict': 'fail', 'report': 'detail'}]})
    assert P.first_failure(went_on)[0] == 'quality', 'a piece designed without a sketch fails for its own reason'


def test_a_pending_judge_does_not_hide_the_defect(tmp):
    stub = {'step': 'compare_0', 'status': 'stub', 'report': {'stub': 'PENDING: the judge has not answered'}}
    (tmp / 'attempts' / '00').mkdir(parents=True)
    (tmp / 'attempts' / '00' / 'job_report.json').write_text(json.dumps({'steps': [stub]}))

    def verdict(*failing):
        checks = {c: {'reason': f'{c} why'} for c in failing}
        (tmp / 'job_report.json').write_text(json.dumps({'attempts': [{'verify': {'failing': list(failing),
                                                                                 'checks': checks}}]}))
        return P.first_failure(tmp)

    assert verdict('job', 'stone_seats') == ('verify:stone_seats', 'stone_seats why')
    assert verdict('job') == ('compare', P.JUDGE_PENDING)
    assert not P.judge_pending({'steps': [stub, {'step': 'render', 'status': 'stub', 'report': 'STUB'}]})


def test_one_attempt_and_a_sketchless_ring(tmp):
    assert P.ladder_limits({'attempts': 1}) == {'max_attempts': 1, 'escalate': False} and P.ladder_limits({}) == {}
    (tmp / 'attempts' / '00').mkdir(parents=True)
    steps = [{'step': 'image_to_3d', 'status': 'failed', 'report': 'budget'},
             {'step': 'cad_build', 'status': 'failed', 'report': 'PlanGap: x'}]
    (tmp / 'attempts' / '00' / 'job_report.json').write_text(json.dumps(
        {'sketch': 'none: designed from the reading alone', 'steps': steps}))
    assert P.first_failure(tmp) == ('cad_build', 'PlanGap: x')


def test_refusal_photos():
    bad = row('a', expect='refusal')
    assert not P.is_failure(bad, {'outcome': Outcome.DECLINED_PHOTO})
    assert P.is_failure(bad, {'outcome': Outcome.PASS}) and P.is_failure(bad, None)
    assert P.is_failure(row('a'), {'outcome': Outcome.DECLINED_PHOTO})


def fake_launcher(calls, outcome=Outcome.ESCALATED):
    def launcher(r, inputs, out, log, run, options):
        calls.append(r['id'])
        return {'id': r['id'], 'kind': r['kind'], 'outcome': outcome, 'run': run, 'seconds': 1.0, 'peak_rss_gb': 0.1,
                'step_seconds': {'cad_build': 2.0}, 'failing_step': 'cad_build', 'cause': f"wall 0.{len(calls)} mm"}
    return launcher


def test_resume_merge_report(tmp):
    rows = [row(f'd{i}') for i in range(8)] + [row('e1', kind='earrings')]
    calls = []
    kw = dict(identity=ENGINE, fetch=lambda r: {}, launcher=fake_launcher(calls))
    a = P.run_shard(rows, (1, 2), tmp / 'm1', OPTIONS, **kw)
    b = P.run_shard(rows, (2, 2), tmp / 'm2', OPTIONS, **kw)
    assert sorted(calls) == sorted(r['id'] for r in rows) and not set(a) & set(b)
    before = {f: f.read_bytes() for f in tmp.glob('m*/results/*/*.json')}
    calls.clear()
    P.run_shard(rows, (1, 2), tmp / 'm1', OPTIONS, **kw)
    assert calls == [], 'a finished design ran again on the same engine'
    other = dict(kw, identity=RunIdentity('n2', 'f' * 40, 'tree2', False))
    P.run_shard(rows, (1, 2), tmp / 'm1', OPTIONS, **other)
    assert len(calls) == len(a) and all(f.read_bytes() == v for f, v in before.items()), 'a result was overwritten'
    refused(P.merge, [tmp / 'm1', tmp / 'm2'], word='different')
    m = P.merge([tmp / 'm1', tmp / 'm2'], engine='tree1')
    assert len(m['results']) == 9 and not m['dirty']
    lost = sorted(m['results'])[0]
    del m['results'][lost]
    md = P.report_md(m)
    assert '0 of 9 designs pass, 9 fail' in md and f'| {lost} | us 7 | no result |' in md
    assert '| 8 | cad_build | wall N mm |' in md, md  # one cause on eight designs is one line, counted
    assert '| earrings | 1 | 0 | 1 |' in md and '| cad_build | 8 | 2.0 | 2.0 |' in md

    def other_set():
        P.run_shard(rows[:-1], (1, 2), tmp / 'm1', OPTIONS, **kw)

    refused(other_set, word='another set')


def test_dirty_engine_is_never_resumed(tmp):
    calls = []
    for nonce in ('n1', 'n2'):
        P.run_shard([row('a')], (1, 1), tmp, OPTIONS, identity=RunIdentity(nonce, 'e' * 40, 'tree1', True),
                    fetch=lambda r: {}, launcher=fake_launcher(calls))
    assert calls == ['a', 'a'] and len(list(tmp.glob('results/*/a.*.json'))) == 2


def test_unfetchable_input_is_a_result(tmp):
    def fetch(r):
        raise P.InputProblem('no such asset')

    got = P.run_shard([row('a')], (1, 1), tmp, OPTIONS, identity=ENGINE, fetch=fetch, launcher=None)
    assert got['a']['outcome'] == Outcome.NOT_RUNNABLE and got['a']['failing_step'] == 'inputs'
    assert P.merge([tmp])['results']['a']['cause'] == 'no such asset'
    calls = []
    P.run_shard([row('a')], (1, 1), tmp, OPTIONS, identity=RunIdentity('n2', 'e' * 40, 'tree1', False),
                fetch=lambda r: {}, launcher=fake_launcher(calls))
    assert calls == ['a'], 'a failed fetch was treated as a finished design'
    assert P.merge([tmp])['results']['a']['outcome'] == Outcome.ESCALATED
    (tmp / 'f').write_bytes(b'other')
    try:
        P.fetch_file({'path': str(tmp / 'f'), 'sha256': SHA}, tmp)
        raise AssertionError('a wrong file was accepted')
    except P.InputProblem as e:
        assert 'another file' in str(e)


def test_merge_keeps_the_failing_result_of_a_refusal_photo(tmp):
    rows = [row('a', expect='refusal')]
    for nonce, outcome in (('n1', Outcome.PASS), ('n2', Outcome.DECLINED_PHOTO)):
        P.run_shard(rows, (1, 1), tmp / nonce, OPTIONS, identity=RunIdentity(nonce, 'e' * 40, 'tree1', False),
                    fetch=lambda r: {}, launcher=fake_launcher([], outcome))
    assert P.merge([tmp / 'n1', tmp / 'n2'])['results']['a']['outcome'] == Outcome.PASS  # the failing one


def test_merge_never_mixes_two_dirty_runs(tmp):
    for nonce in ('n1', 'n2'):
        P.run_shard([row('a')], (1, 1), tmp, OPTIONS, identity=RunIdentity(nonce, 'e' * 40, 'tree1', True),
                    fetch=lambda r: {}, launcher=fake_launcher([]))
    refused(P.merge, [tmp], word='different')


def test_paid_budget_is_reserved_for_the_whole_out_folder(tmp):
    paid = []

    def launcher(r, inputs, out, log, run, options):
        paid.append(options['paid'])
        return fake_launcher([])(r, inputs, out, log, run, options)

    rows = [row(i, glb=None) for i in 'abc']
    for tree in ('tree1', 'tree2'):
        P.run_shard(rows, (1, 1), tmp, OPTIONS | {'paid': True}, identity=RunIdentity(tree, 'e' * 40, tree, False),
                    budget_credits=80, fetch=lambda r: {}, launcher=launcher)
    assert paid == [True, True, False, False, False, False], paid


def test_archive_gives_photos_only(tmp):
    import hashlib
    import io
    import zipfile
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, 'w') as z:
        z.writestr('../../deep.JPG', b'deep')
    with zipfile.ZipFile(tmp / 'a.zip', 'w') as z:
        z.writestr('n.zip', inner.getvalue())
        z.writestr('p.png', b'flat')
        z.writestr('designer.stl', b'solid')
        z.writestr('x.rar', b'rar')
    got = P.extract_photos(tmp / 'a.zip', tmp / 'out')
    assert set(got) == {hashlib.sha256(b).hexdigest() for b in (b'deep', b'flat')}
    assert sorted(p.suffix for p in (tmp / 'out').iterdir()) == ['.jpg', '.png'] and not (tmp.parent / 'deep.JPG').exists()
    want = hashlib.sha256(b'deep').hexdigest()
    assert set(P.extract_photos(tmp / 'a.zip', tmp / 'one', want)) == {want}
    assert [p.name for p in (tmp / 'one').iterdir()] == [f'{want}.jpg'], 'one photo asked for: no other is written'


def test_a_declined_photo_says_why_and_render_pending_is_the_render(tmp):
    (tmp / 'attempts' / '00').mkdir(parents=True)
    (tmp / 'attempts' / '00' / 'job_report.json').write_text(json.dumps(
        {'status': 'declined', 'requests': ['Send a sharper photo'],
         'steps': [{'step': 'photo_gate', 'status': 'ok', 'verdict': 'fail', 'report': {'ok': False}}]}))
    assert P.first_failure(tmp) == ('photo_gate', 'Send a sharper photo')
    got = P.diagnose(row('a'), {'outcome': Outcome.RENDER_PENDING}, tmp, tmp / 'none.log')
    assert got['failing_step'] == 'render', got


def test_key_follows_the_reading_files(tmp):
    f = tmp / 'r.json'
    f.write_text('{}')
    first = P.files_digest([f])
    f.write_text('{"a": 1}')
    assert P.files_digest([f]) != first


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as t:
                test(*([Path(t)] if test.__code__.co_argcount else []))
            print(f'{name}: ok', flush=True)
