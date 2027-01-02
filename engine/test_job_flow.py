"""Run: python engine/test_job_flow.py (offline). The guarded job around what goes wrong on the way: a step that hangs,
the hour that ends, a judge that does not answer, a run that is taken up again. Attempts run in real child processes;
run_job, Tripo's answers and the gate are fakes that leave their traces on disk."""
import contextlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import deadline as D  # noqa: E402
import job as J  # noqa: E402
import retry as R  # noqa: E402
import test_retry as T  # noqa: E402
import tripo_cache  # noqa: E402
import verify as V  # noqa: E402

TMP = Path(tempfile.mkdtemp())


@contextlib.contextmanager
def limits(build=60, stl=90, pictures=30, **steps):
    """Seconds instead of the hour."""
    kept = D.NEW_ATTEMPT_SECONDS, D.LIMIT_SECONDS, D.PICTURES_SECONDS, dict(D.STEP_SECONDS)
    D.NEW_ATTEMPT_SECONDS, D.LIMIT_SECONDS, D.PICTURES_SECONDS = build, stl, pictures
    D.STEP_SECONDS.update(steps)
    try:
        yield
    finally:
        D.NEW_ATTEMPT_SECONDS, D.LIMIT_SECONDS, D.PICTURES_SECONDS = kept[:3]
        D.STEP_SECONDS.clear()
        D.STEP_SECONDS.update(kept[3])


class Job:
    """One order: its folder, cache and a counter of what ran, readable from every process."""

    def __init__(self, name):
        self.dir = TMP / name
        self.dir.mkdir()
        self.photo, _ = T.setup(TMP)
        self.cache = R.TripoCache(tripo_cache.LocalStore(self.dir / 'cache'))
        self.trace = self.dir / 'trace.txt'

    def note(self, word):
        with open(self.trace, 'a') as f:
            f.write(word + '\n')

    def count(self, word):
        return self.trace.read_text().splitlines().count(word) if self.trace.exists() else 0

    def runner(self, **steps):
        """A run_job whose named steps are the given functions(kw), run by the engine's own Steps."""
        def run_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *, glb=None,
                    generate=None, regions=None, recipe=None, parts=False, clock=None):
            self.note('run')
            report = {'status': 'running'}
            s = J.Steps(on_change=lambda: write(), clock=clock)
            report['steps'] = s.records
            write = lambda: (Path(job_dir) / 'job_report.json').write_text(json.dumps(report, default=str))  # noqa: E731
            Path(job_dir).mkdir(parents=True, exist_ok=True)

            def mesh():
                g, rep = (Path(glb), {}) if glb else generate(photo, Path(job_dir) / 'tripo', 40)
                return None, {'chosen': str(g), **rep}
            s.run('image_to_3d', mesh)
            report['kw'] = {'regions': regions or [], 'recipe': recipe or '', 'parts': parts, 'photo': str(photo),
                            'glb': str(glb or '')}
            for name, fn in steps.items():
                s.run(name, lambda fn=fn: (None, fn(report['kw']) or {}), required=False)
            report['status'] = 'ok'
            write()
        return run_job

    def go(self, runner, rule=lambda r: ([], {}), **kw):
        kw = {'cache': self.cache, 'verifier': T.gate(rule), 'isolate': True, 'record_regression': False, **kw}
        return R.guarded_job(self.photo, 7, job_dir=self.dir / 'job', runner=runner, **kw)


def hang(_kw):
    time.sleep(300)


def test_hanging_step_costs_one_attempt():
    """A step stuck in native code is killed at its own limit, and the next attempt still delivers."""
    job = Job('hang')
    runner = job.runner(castability=lambda kw: None if kw['regions'] else hang(kw))
    t = time.time()
    with limits(castability=2):
        rep = job.go(runner, lambda r: ([] if r['status'] == 'ok' else ['job', 'castability', 'ring_id'], {}))
    first = rep['attempts'][0]
    assert first['run'] == 'castability ran past its 2 s limit' and first['status'] == 'failed', first
    assert rep['status'] == 'delivered' and rep['attempts'][-1]['strategy'] == 'rebuild_region', rep['attempts']
    assert time.time() - t < 45
    cast = rep['time']['steps']['castability']  # where the hour went, the killed step included
    assert cast['runs'] == 2 and cast['seconds'] >= 2 and R.time_report(job.dir / 'job', D.Deadline.start())['steps'][
        'castability']['limit_s'] == D.STEP_SECONDS['castability'] == 900, cast


def test_time_over_keeps_the_work_and_resume_goes_on():
    """The hour ends inside attempt 1: no delivery, the closest attempt named, everything kept. Taken up again, the job
    goes on with that attempt, on the mesh that is paid already."""
    job = Job('over')
    slow = [True]
    runner = job.runner(export=lambda kw: hang(kw) if kw['regions'] and slow[0] else None)
    rule = lambda r: ([] if r['kw']['regions'] else ['ring_id'], {})  # noqa: E731
    with limits(build=6, stl=8):
        t = time.time()
        rep = job.go(runner, rule)
        took = time.time() - t
    assert took < 14, took
    assert rep['status'] == 'escalated' and rep['customer_status'] == 'finalizing' and not rep['deliver'], rep
    assert rep['attempts'][1]['status'] == 'out_of_time' and 'export was stopped' in rep['stopped'], rep['attempts']
    assert rep['best_attempt'] == 0 and rep['failing'] == ['ring_id'] and not (job.dir / 'job/delivery').exists()
    slow[0] = False
    rep = job.go(runner, rule, resume=True)
    assert rep['status'] == 'delivered' and [a['strategy'] for a in rep['attempts']] == \
        ['initial', 'rebuild_region', 'rebuild_region'], rep['attempts']
    assert job.count('run') == 3 and rep['tripo']['calls'] == 1 and rep['resumed'][0]['same_engine'], rep['tripo']


def test_no_attempt_that_cannot_end_in_time():
    """An attempt that takes as long as the last one would pass the hour: it is not started."""
    job = Job('late')
    with limits(build=50, stl=5):
        rep = job.go(job.runner(export=lambda kw: time.sleep(3)), lambda r: (['ring_id'], {}))
    assert job.count('run') == 1 and 'the time is nearly over' in rep['stopped'], rep


def test_no_step_begins_after_its_time():
    job = Job('nostep')
    with limits(build=2, stl=60):
        rep = job.go(job.runner(finish=lambda kw: time.sleep(3), export=lambda kw: job.note('export')))
    assert rep['status'] == 'escalated' and 'export was not started' in rep['stopped'] and not job.count('export'), rep


def test_crash_in_native_code():
    job = Job('segv')
    rep = job.go(job.runner(cad_build=lambda kw: None if kw['regions'] else os.abort()),
                 lambda r: ([] if r['status'] == 'ok' else ['job', 'ring_id'], {}))
    assert rep['attempts'][0]['run'] == 'cad_build crashed (SIGABRT)' and rep['status'] == 'delivered', rep['attempts']


class Outage:
    """A live judge (no recorded `data`)."""
    name = 'live'


def test_judge_outage_builds_nothing():
    """ORCH-08: a judge that does not answer is asked again, then the job waits: no rebuild, no credits. Taken up
    again, the same attempt is judged and nothing is built."""
    job = Job('outage')
    down = [True]

    def verifier(adir, **kw):
        job.note('asked')
        return V.Verdict([V.Check(c, V.FAIL, 'could not verify: 529 overloaded', {'unverifiable': True})
                          if c == 'design_match' and down[0] else V.Check(c, V.PASS, '') for c in V.CHECKS])
    kept, R.JUDGE_WAITS = R.JUDGE_WAITS, (0, 0, 0)
    try:
        rep = job.go(job.runner(), verifier=verifier, vision=Outage())
        assert job.count('asked') == 4 and job.count('run') == 1 and rep['tripo']['calls'] == 1, rep
        assert rep['status'] == 'escalated' and 'overloaded' in rep['stopped'], rep
        assert rep['resume'] == {'do': 'judge', 'attempt': 0}
        down[0] = False
        rep = job.go(job.runner(), verifier=verifier, vision=Outage(), resume=True)
    finally:
        R.JUDGE_WAITS = kept
    assert rep['status'] == 'delivered' and job.count('run') == 1 and len(rep['attempts']) == 1, rep
    assert (job.dir / 'job/delivery/job_report.json').exists()


def test_no_credits_for_a_check_that_could_not_run():
    """A real failure beside an unanswered look: the metal is rebuilt, but no new mesh is bought for the look."""
    ctx = R.Context(base={}, photo=None, job_dir=TMP, cache=None, budget=R.Budget(3), run_params=set())
    look = V.Check('design_match', V.FAIL, 'could not verify', {'unverifiable': True})
    ctx.best = R.Best(0, V.Verdict([look, V.Check('ring_id', V.FAIL, '')]), None, {})
    assert [s.name for s in R.LADDER if s.wanted(ctx)] == ['rebuild_region']


def test_metal_counts_before_the_look():
    """ORCH-07: the attempt whose metal is right and whose renders are not beats one that never got to its renders."""
    job = Job('rank')
    glb = job.dir / 'm.glb'
    glb.write_bytes(b'glTF{}')
    rule = lambda r: (['design_match', 'render_quality'] if 'surface_pave' in r['kw']['regions']  # noqa: E731
                      else ['castability'], {})
    rep = job.go(job.runner(), rule, isolate=False, glb=glb, max_tripo_calls=0, max_escalation_attempts=20)
    n = next(a['attempt'] for a in rep['attempts'] if 'surface_pave' in str(a.get('knobs')))
    assert rep['best_attempt'] == n and rep['failing'] == ['design_match', 'render_quality'], rep
    later = [a for a in rep['attempts'] if a['attempt'] > n and 'verify' in a]
    assert later and all('castability' not in a['verify']['failing'] for a in later), later


def test_own_copy_of_the_photo_is_never_declined():
    """ORCH-09: the customer's photo was accepted; the gate's no to our own reworked copy is a failed attempt."""
    job = Job('copy')

    def runner(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *, glb=None,
               generate=None):
        if 'reprocessed' in str(photo):
            Path(job_dir).mkdir(parents=True, exist_ok=True)
            (Path(job_dir) / 'job_report.json').write_text(json.dumps({'status': 'declined', 'requests': ['sharper']}))
        else:
            T.write_job(job_dir, photo, glb, generate)
    rep = job.go(runner, lambda r: (['design_match'] if r['tripo_options'].get('autofix') else [], {}), isolate=False)
    assert rep['attempts'][1]['strategy'] == 'reprocess_photo' and rep['attempts'][1]['status'] == 'failed', rep
    assert rep['status'] == 'delivered' and 'requests' not in rep, rep


def test_later_attempts_build_on_the_best_mesh():
    """ORCH-22: a new sample of the mesh that is worse does not become the base of what follows."""
    job, used = Job('mesh'), []

    def runner(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *, glb=None,
               generate=None, regions=None):
        T.write_job(job_dir, photo, glb, generate, regions=regions or [])
        used.append((glb, regions))

    def rule(r):  # another sample of the generator is worse than the first
        return ['design_match', 'ring_id'] + ([] if r['tripo_options'] == R.FIRST_OPTIONS else ['watertight']), {}
    rep = job.go(runner, rule, isolate=False)
    first = R._attempt_glb(job.dir / 'job/attempts/00')
    regions = [g for g, reg in used if reg]
    assert rep['best_attempt'] == 0 and regions and set(regions) == {first}, (first, used)


def test_paid_request_is_sent_once():
    """TOOLS-08 across attempts and runs: an attempt killed while a paid request was out leaves it on record; no later
    attempt sends the same request again, and the ledger counts it."""
    G = R.module('tripo_generate')
    job = Job('paid')
    real = {k: getattr(G, k) for k in ('call', 'pick_base', 'balance', 'upload', 'api_key', 'find_started')}
    kept, R.tripo_call = R.tripo_call, REAL_TRIPO_CALL
    G.api_key, G.pick_base, G.balance = lambda: 'k', lambda hdr: 'https://t', lambda b, h: 1000.0
    G.upload, G.find_started = lambda *a: 'token', lambda *a: []

    def call(method, url, hdr, **kw):
        assert method == 'POST' and '/generation/' in url, url
        job.note('paid')
        time.sleep(300)  # the answer never comes
    G.call = call
    try:
        with limits(image_to_3d=2):
            same = R.Strategy('same_again', ('ring_id',), 0, 'the same request', lambda ctx, adir: {'glb': None})
            rep = job.go(job.runner(), lambda r: (['job', 'ring_id'], {}), ladder=(same,), escalate=False)
            assert rep['attempts'][0]['run'] == 'image_to_3d ran past its 2 s limit', rep['attempts']
            assert rep['tripo']['calls'] == 1 and rep['stopped'] == R.LOST_REQUEST, rep
            later = job.go(job.runner(), lambda r: (['job'], {}), ladder=(), escalate=False)
    finally:
        R.tripo_call = kept
        for k, v in real.items():
            setattr(G, k, v)
    assert job.count('paid') == 1 and later['tripo']['calls'] == 1, later['tripo']
    assert 'may have been charged' in later['attempts'][0]['run'], later['attempts']


class Answer:
    def __init__(self, status, body=None, content=b''):
        self.status_code, self.body, self.content = status, body, content

    def json(self):
        return self.body

    def raise_for_status(self):
        assert self.status_code == 200


@contextlib.contextmanager
def tripo_server(job, buy=None, ask=None):
    """The real client against a Tripo that answers `buy(n)` to the n-th paid request and `ask(n)` to the n-th question
    about a task (None: all is well). Every paid request leaves the note `paid`."""
    G = R.module('tripo_generate')
    good = lambda data: Answer(200, {'code': 0, 'data': data})  # noqa: E731

    def request(method, url, **kw):
        if '/generation/' in url:
            job.note('paid')
            answer = buy(job.count('paid')) if buy else None
            if isinstance(answer, Exception):
                raise answer
            return answer or good({'task_id': f"t{job.count('paid')}"})
        if '/tasks/' in url:
            job.note('ask')
            views = {f'{v}_view_url': 'u' for v in G.VIEWS}
            return (ask(job.count('ask')) if ask else None) or \
                good({'status': 'success', 'output': {'model_url': 'u', **views}, 'credits_consumed': 40})
        return good({'balance': 1000, 'file_token': 'f', 'items': []})
    kept = G.requests.request, G.requests.get, R.tripo_call, os.environ.get('TRIPO_API_KEY')
    G.requests.request, R.tripo_call = request, REAL_TRIPO_CALL
    G.requests.get = lambda url, timeout=None: Answer(200, content=b'glTF{}')
    os.environ['TRIPO_API_KEY'] = 'k'
    try:
        yield
    finally:
        G.requests.request, G.requests.get, R.tripo_call = kept[:3]
        os.environ.pop('TRIPO_API_KEY')
        if kept[3] is not None:
            os.environ['TRIPO_API_KEY'] = kept[3]


def needs_a_mesh(r):
    """The gate: without a mesh nothing holds."""
    made = any(s['step'] == 'image_to_3d' and s['status'] == 'ok' for s in r['steps'])
    return ([] if made else ['job', 'design_match', 'watertight', 'castability']), {}


def lost(_n=0):
    return R.module('tripo_generate').requests.ReadTimeout('no answer')


def test_lost_paid_request_stops_every_other_purchase():
    """ORCH-02: not the next strategy, not the escalation and not the resumed job pays beside a request that may have
    been charged. When a person has found its task, the job goes on with that mesh."""
    job = Job('lost')
    with tripo_server(job, buy=lost):
        rep = job.go(job.runner(), needs_a_mesh)
    assert job.count('paid') == 1 and rep['tripo']['calls'] == 1, rep['tripo']
    assert rep['status'] == 'escalated' and rep['stopped'] == R.LOST_REQUEST, rep.get('stopped')
    with tripo_server(job):
        rep = job.go(job.runner(), needs_a_mesh, resume=True)
        assert job.count('paid') == 1 and rep['status'] == 'escalated' and rep['tripo']['calls'] == 1, rep['tripo']
        marker = next((job.dir / 'job/tripo').glob('*/tripo.started.json'))
        marker.with_name('tripo.task.json').write_text('{"task_id": "found"}')
        marker.unlink()
        rep = job.go(job.runner(), needs_a_mesh, resume=True)
    assert rep['status'] == 'delivered' and job.count('paid') == 1 and rep['tripo']['calls'] == 1, rep['tripo']


def test_lost_paid_request_beside_a_good_mesh():
    """The free strategies go on with the mesh there is; no other sample and no multiview is bought."""
    job = Job('lost_later')
    with tripo_server(job, buy=lambda n: lost() if n == 2 else None):
        rep = job.go(job.runner(), lambda r: (['design_match', 'watertight'], {}))
    assert job.count('paid') == 2 and rep['tripo']['calls'] == 2, rep['tripo']
    refused = [a['strategy'] for a in rep['attempts'] if a.get('reason') == R.LOST_REQUEST]
    assert 'tripo_seed' in refused and 'tripo_multiview' in refused, rep['attempts']


def test_paid_mesh_is_fetched_before_another_is_bought():
    """A question about the task is refused, twice: the task is paid for, so the next attempt asks again."""
    job = Job('fetch')
    with tripo_server(job, ask=lambda n: Answer(403, {'code': 2010}) if n <= 2 else None):
        rep = job.go(job.runner(), needs_a_mesh)
    assert rep['status'] == 'delivered' and len([a for a in rep['attempts'] if 'run' in a]) == 3, rep['attempts']
    assert job.count('paid') == 1 and rep['tripo']['calls'] == 1, rep['tripo']


def test_failed_task_or_refused_purchase_leads_to_another():
    failed = Answer(200, {'code': 0, 'data': {'status': 'failed'}})
    for name, how, calls in (('failed', {'ask': lambda n: failed if n == 1 else None}, 2),
                             ('refused', {'buy': lambda n: Answer(400, {'code': 2008}) if n == 1 else None}, 1)):
        job = Job(name)
        with tripo_server(job, **how):
            rep = job.go(job.runner(), needs_a_mesh)
        assert rep['status'] == 'delivered' and job.count('paid') == 2, rep['attempts']
        assert rep['tripo']['calls'] == calls, rep['tripo']  # a refusal costs nothing


def test_cache_key_names_the_whole_request():
    """ORCH-20: one key for the ladder and tools/tripo_generate.py, with the model and the route in it."""
    G, photo = R.module('tripo_generate'), T.setup(TMP)[0]
    key = lambda **o: R.TripoCache.key(photo, {'autofix': True, **o})  # noqa: E731
    assert key() == key(model=R.TRIPO_MODEL) == G.cache_key_for(photo, R.TRIPO_MODEL, True)
    assert key(seed=7) == G.cache_key_for(photo, R.TRIPO_MODEL, True, {'model_seed': 7})
    assert len({key(), key(model='v2'), key(multiview=True), key(seed=7), key(autofix=False)}) == 5


def test_newer_engine_builds_again_from_the_best_mesh():
    job = Job('newer')
    rep = job.go(job.runner(), lambda r: (['castability'], {}), escalate=False, isolate=False)
    assert rep['status'] == 'escalated'
    f = job.dir / 'job/job_report.json'
    f.write_text(json.dumps(json.loads(f.read_text()) | {'engine': 'an older one'}))
    rep = job.go(job.runner(), escalate=False, isolate=False, resume=True)
    assert rep['status'] == 'delivered' and rep['attempts'][-1]['strategy'] == 'initial', rep['attempts']
    assert rep['tripo']['calls'] == 1 and not rep['resumed'][0]['same_engine']


REAL_TRIPO_CALL = R.tripo_call

if __name__ == '__main__':
    for name, f in [x for x in globals().items() if x[0].startswith('test_') and callable(x[1])]:
        f()
        print('ok', name)
