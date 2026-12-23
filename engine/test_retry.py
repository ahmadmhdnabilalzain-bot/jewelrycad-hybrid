"""Run: uv run python engine/test_retry.py (offline: run_job, Tripo, the photo preprocessor and the gate are mocks;
the ladder, budgets, cache, fallback, callback and regression suite run for real)."""
import inspect
import json
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import regression  # noqa: E402
import retry as R  # noqa: E402
import tripo_cache  # noqa: E402
import verify as V  # noqa: E402

TRIPO = []  # every PAID Tripo call (cache misses)


def fake_tripo(image, out_dir, options):
    TRIPO.append(options)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    g = out_dir / 'tripo.glb'
    g.write_bytes(b'glTF' + json.dumps(options, sort_keys=True).encode())
    return g, {'credits': 40}


def write_job(job_dir, photo, glb, generate, **kw):
    job_dir = Path(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    rep = {}
    if glb is None:
        glb, rep = generate(photo, job_dir / 'tripo', 40)
    opts = json.loads(Path(glb).read_bytes()[4:] or b'{}') if Path(glb).exists() else {}
    report = {'status': 'ok', 'kw': {k: v for k, v in kw.items() if isinstance(v, (str, int, float, bool, list))},
              'photo_used': str(photo), 'tripo_options': opts,
              'steps': [{'step': 'image_to_3d', 'status': 'ok', 'report': {'chosen': str(glb), **rep}}]}
    (job_dir / 'job_report.json').write_text(json.dumps(report, default=str))


def run_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *, glb=None,
            generate=None, cut_seats=True, floor=True, spec_key=None, design=None):
    """The current engine/job.py signature (PR #46)."""
    write_job(job_dir, photo, glb, generate, weight_version=weight_version, cut_seats=cut_seats)


def run_job_next(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                 glb=None, generate=None, cut_seats=True, regions=None, lighten_walls=None, holder=None,
                 render_kwargs=None, recipe=None, parts=False):
    """A run_job that also takes the knobs the ladders can use (regions, walls, holder, render, recipe, parts)."""
    write_job(job_dir, photo, glb, generate, weight_version=weight_version, cut_seats=cut_seats,
              regions=regions or [], lighten_walls=lighten_walls or '', holder=holder or '',
              render=json.dumps(render_kwargs or {}), recipe=recipe or '', parts=bool(parts))


def gate(rule):
    """A verifier whose failing checks are rule(job_report) (a list of names)."""
    def verifier(adir, photo=None, vision=None, vision_key=None):
        rep = json.loads((Path(adir) / 'job_report.json').read_text())
        failing, data = rule(rep)
        return V.Verdict([V.Check(n, 'fail' if n in failing else 'pass', f'{n} (mock)', data.get(n, {}))
                          for n in V.CHECKS])
    return verifier


def fake_preprocess(path, **kw):
    return NS(image=Image.new('RGB', (32, 32), (200, int(10 + kw.get('margin', 0) * 100), 10)), info=kw)


def setup(tmp):
    TRIPO.clear()
    photo = tmp / 'photo.png'
    if not photo.exists():
        Image.new('RGB', (32, 32), 'white').save(photo)
    real = R.module
    R.module = lambda n: NS(preprocess=fake_preprocess) if n == 'preprocess' else (None if n == 'regression'
                                                                                    else real(n))
    R.tripo_call = fake_tripo
    setup.n = getattr(setup, 'n', 0) + 1
    return photo, R.TripoCache(tripo_cache.LocalStore(tmp / f'cache{setup.n}'))  # a fresh cache per test


def test_first_pass(tmp):
    photo, cache = setup(tmp)
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j1', runner=run_job, cache=cache, verifier=gate(lambda r: ([], {})))
    assert rep['status'] == 'delivered' and len(rep['attempts']) == 1, rep
    assert len(TRIPO) == 1 and rep['tripo']['calls'] == 1
    assert (tmp / 'j1' / 'delivery' / 'job_report.json').exists()
    on_disk = json.loads((tmp / 'j1' / 'job_report.json').read_text())
    assert on_disk['status'] == 'delivered' and on_disk['attempts'][0]['verify']['passed']
    # the same order again: the Tripo mesh comes from the cache, nothing is paid
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j1b', runner=run_job, cache=cache,
                        verifier=gate(lambda r: ([], {})))
    assert len(TRIPO) == 1 and rep['tripo']['calls'] == 0 and rep['tripo']['log'][0]['cache'] == 'hit'
    print('first-pass job: delivered, 1 Tripo call; same job again: cache hit, 0 calls')


def test_design_retry(tmp):
    """design_match fails until Tripo runs without autofix: reprocess → autofix flip → pass."""
    photo, cache = setup(tmp)
    rule = lambda r: (['design_match'] if r['tripo_options'].get('autofix', True) else [], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j2', runner=run_job, cache=cache, verifier=gate(rule))
    names = [a['strategy'] for a in rep['attempts']]
    assert names == ['initial', 'reprocess_photo', 'tripo_autofix'], names
    assert rep['status'] == 'delivered' and rep['delivered_attempt'] == 2
    assert rep['tripo']['calls'] == 3 and len(TRIPO) == 3
    assert 'reprocessed_0.png' in json.loads((tmp / 'j2/attempts/01/job_report.json').read_text())['photo_used']
    print('design_match retry:', ' → '.join(f"{a['strategy']}({a['status']})" for a in rep['attempts']))


def test_budget_and_fallback(tmp):
    """Everything keeps failing with a Tripo budget of 1: Tripo strategies are skipped, the free ones run (or are
    logged unavailable), then the escalation, then `escalated`: no delivery, no charge, "being finalized"."""
    photo, cache = setup(tmp)
    rule = lambda r: (['design_match', 'castability'], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j3', runner=run_job, cache=cache, verifier=gate(rule),
                        max_tripo_calls=1)
    names = [(a['strategy'], a['status']) for a in rep['attempts']]
    base = [(n, st) for (n, st), a in zip(names, rep['attempts']) if a.get('phase') != 'escalation']
    assert not any(n.startswith(('reprocess', 'tripo_')) for n, _ in base), names
    assert rep['tripo']['calls'] == 2 and len(TRIPO) == 2 and TRIPO[-1].get('multiview'), rep['tripo']
    assert ('rebuild_region', 'unavailable') in names            # run_job has no `regions` yet
    assert ('switch_holder', 'unavailable') in names             # ORCH-02: a seat left out is no other holder
    un = next(a for a in rep['attempts'] if a['strategy'] == 'rebuild_region')
    assert 'regions' in un['reason'] and un['tripo_calls'] == 0
    assert rep['status'] == 'escalated' and rep['deliver'] is False and rep['charge'] is False
    assert not (tmp / 'j3' / 'delivery').exists()
    assert set(rep['failing']) == {'design_match', 'castability'} and rep['customer_status'] == 'finalizing'
    # the escalation ran: multiview was within its own budget (1 more call), every unavailable knob logged
    esc = [a for a in rep['attempts'] if a.get('phase') == 'escalation']
    assert esc and esc[0]['strategy'] == 'tripo_multiview' and rep['escalation']['ladder'][0] == 'tripo_multiview'
    assert all(a['status'] == 'unavailable' for a in esc[1:]), esc  # the current run_job: no regions/recipe/parts
    cb = R.callback_body(rep, 'job-1', attempt=3)
    assert cb['status'] == 'finalizing' and 'finalized' in cb['message'] and 'files' not in cb
    assert cb['result']['finalizing']['eta_minutes'] >= 60
    assert not any(w in cb['message'].lower() for w in ("couldn't", 'cannot', 'failed', 'sorry'))
    assert rep['follow_up']['labels'] == ['follow-up', 'escalation'] and 'building block' in rep['follow_up']['title']
    print('fallback:', names, '→', rep['status'])


def test_ladder_targets(tmp):
    """With a run_job that takes every knob: ring_id → rebuild_region(shank); weight under (lightest order) →
    conservative walls; stone_seats → rebuild pavé field, then holder switch."""
    photo, cache = setup(tmp)
    rule = lambda r: (['ring_id'] if 'shank' not in r['kw']['regions'] else [], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j4', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert [a['strategy'] for a in rep['attempts']] == ['initial', 'rebuild_region'] and rep['status'] == 'delivered'
    assert rep['tripo']['calls'] == 1, 'region rebuilds reuse the Tripo mesh'

    # design_match vetoed by the measured pavé seats (#78) → the base ladder's region rebuild lays the pavé field (mermaid, #142)
    veto = {'design_match': {'verdict': 'partial', 'pave_seats': {'verdict': 'different'}}}
    rule = lambda r: (['design_match'] if 'surface_pave' not in r['kw']['regions'] else [], veto)  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j4b', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert rep['attempts'][-1]['strategy'] == 'rebuild_region' and rep['status'] == 'delivered', rep['attempts']
    # a vision PARTIAL with the seats in range names no region: the base ladder goes on
    plain = {'design_match': {'verdict': 'partial', 'pave_seats': {'verdict': 'partial'}}}
    assert not R._pave_seats_veto(V.Verdict([V.Check('design_match', 'fail', 'x', plain['design_match'])]))

    rule = lambda r: ((['weight'], {'weight': {'side': 'under'}}) if not r['kw']['lighten_walls']  # noqa: E731
                      else ([], {}))
    rep = R.guarded_job(photo, 7, weight_version='lightest', job_dir=tmp / 'j5', runner=run_job_next, cache=cache,
                        verifier=gate(rule))
    assert [a['strategy'] for a in rep['attempts']] == ['initial', 'conservative_walls'], rep['attempts']
    assert rep['status'] == 'delivered'

    # weight OVER the range is not a walls problem: conservative walls is never tried
    rule = lambda r: (['weight'], {'weight': {'side': 'over'}})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j6', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert 'conservative_walls' not in [a['strategy'] for a in rep['attempts']]
    assert rep['status'] == 'escalated'

    # castability fails and the weight is over: walls are still tried, for castability (the H3/H6 demo case)
    rule = lambda r: ((['castability', 'weight'], {'weight': {'side': 'over'}})  # noqa: E731
                      if not r['kw']['lighten_walls'] else (['weight'], {'weight': {'side': 'over'}}))
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j6b', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert 'conservative_walls' in [a['strategy'] for a in rep['attempts']], rep['attempts']

    # current run_job: a `lightest` order rebuilt with the recommended walls
    rule = lambda r: ((['castability'], {}) if r['kw']['weight_version'] == 'lightest' else ([], {}))  # noqa: E731
    rep = R.guarded_job(photo, 7, weight_version='lightest', job_dir=tmp / 'j7', runner=run_job, cache=cache,
                        verifier=gate(rule))
    walls = next(a for a in rep['attempts'] if a['strategy'] == 'conservative_walls')
    assert walls['status'] == 'passed' and 'recommended walls' in walls['note'], rep['attempts']

    rule = lambda r: (['stone_seats'] if r['kw']['holder'] != 'next' else [], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j8', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert [a['strategy'] for a in rep['attempts']] == ['initial', 'rebuild_region', 'switch_holder']
    # render_quality: re-render with exposure fixed from the failed metric, same mesh, no Tripo call
    renders = {'front.png': {'failures': ['object_luma=0.357 outside [0.7067, 0.8246]']}}
    rule = lambda r: ((['render_quality'], {'render_quality': {'renders': renders}})  # noqa: E731
                      if 'exposure' not in r['kw']['render'] else ([], {}))
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j8b', runner=run_job_next, cache=cache, verifier=gate(rule))
    assert [a['strategy'] for a in rep['attempts']] == ['initial', 'rerender'] and rep['status'] == 'delivered'
    assert rep['tripo']['calls'] == 0, 'cache hit from the earlier jobs of this test'
    print('ladder targets: ring_id → shank region; weight under → walls; stone_seats → pavé field → holder; '
          'render_quality → rerender')


def test_rerender_direction(tmp):
    """#311: a render over its range is re-rendered darker, one under it brighter (a pavé dome's highlight share
    0.424 over 0.4235 was re-rendered at +0.5 exposure and read 0.512)."""
    from types import SimpleNamespace

    def plan(failures):
        last = SimpleNamespace(get=lambda k: SimpleNamespace(data={'renders': {'r.png': {'failures': failures}}}))
        ctx = SimpleNamespace(last=last, glb='m.glb', run_params={'render_kwargs'}, base={})
        return R.plan_rerender(ctx, tmp)['render_kwargs']
    assert plan(['highlight=0.424 outside [0.03, 0.4235]'])['exposure'] == -0.2  # just over: a nudge
    assert plan(['highlight=0.512 outside [0.03, 0.4235]'])['exposure'] == -0.5
    assert plan(['highlight=0.010 outside [0.03, 0.4235]'])['exposure'] > 0
    assert plan(['object_luma=0.357 outside [0.7067, 0.8246]'])['exposure'] > 0
    assert plan(['object_luma=0.900 outside [0.7067, 0.8246]'])['exposure'] < 0
    assert plan(['clipped highlights 0.052 > 0.02', 'clip_high'])['exposure'] < 0


def test_attempt_cap(tmp):
    photo, cache = setup(tmp)
    rule = lambda r: (list(V.CHECKS), {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j9', runner=run_job_next, cache=cache, verifier=gate(rule),
                        max_attempts=3, max_tripo_calls=10, max_escalation_attempts=2)
    ran = [a for a in rep['attempts'] if a['status'] != 'unavailable']
    assert len(ran) == 3 + 2 and rep['status'] == 'escalated', [(a['strategy'], a['phase']) for a in ran]
    print(f'attempt cap: {len(ran)} runs (3 base + 2 escalation), then escalated')


def test_crash_is_a_failed_attempt(tmp):
    photo, cache = setup(tmp)

    def boom(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *, glb=None,
             generate=None, cut_seats=True):
        raise RuntimeError('repair exploded')
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'j10', runner=boom, cache=cache, max_tripo_calls=0,
                        verifier=lambda d, **k: V.verify(d, write=False))
    assert rep['status'] == 'escalated' and 'repair exploded' in rep['attempts'][0]['run']
    print('a crashing run_job → escalated, never a delivery')


def test_signature_matches_job(tmp):
    """The knobs the ladder passes exist on engine/job.py's run_job (when it is in this checkout)."""
    J = R.module('job')
    if J is None:
        print('engine/job.py not in this checkout: signature check skipped')
        return
    params = set(inspect.signature(J.run_job).parameters)
    assert {'photo', 'ring_size', 'karat', 'weight_version', 'stone_type', 'job_dir', 'glb', 'generate',
            'cut_seats', 'regions', 'recipe', 'parts', 'render_kwargs'} <= params, params


def test_render_after_the_checks(tmp):
    """#361, RENDER-05: only an attempt whose other checks all passed is rendered, first the few check views
    (job.render_check) the full verdict is taken from, then, once the STL is verified, the catalogue views
    (job.render_deferred), which never change the verdict. A failing attempt is not rendered and its verdict lists only
    the checks that ran (the render checks pick no strategy)."""
    import pickle
    import trimesh
    J = R.module('job')
    assert 'render' in inspect.signature(J.run_job).parameters
    calls, rendered = [], []
    orig, orig_check = J.render_deferred, J.render_check
    J.render_deferred = lambda d: rendered.append('catalogue')
    J.render_check = lambda d, kw=None: rendered.append(kw or Path(d))
    try:
        for geometry_ok in (False, True):
            adir = tmp / f'defer_{geometry_ok}'
            adir.mkdir()
            (adir / J.RENDER_INPUT).write_bytes(b'x')

            def verifier(d, checks=V.CHECKS, **kw):
                calls.append(tuple(checks))
                return V.Verdict([V.Check(c, V.PASS if geometry_ok or c != 'watertight' else V.FAIL, '')
                                  for c in checks])
            calls.clear()
            verdict, what = R._verify_then_render(adir, verifier, None, None, None)
            assert not set(R.RENDER_CHECKS) & set(calls[0]), calls
            if geometry_ok:
                assert rendered == [adir] and calls[1] == V.CHECKS and verdict.passed, (rendered, calls)
                assert what.startswith('rendered')
            else:
                assert not rendered and len(calls) == 1 and verdict.failing == ['watertight'], (calls, verdict)
                assert what.startswith('not rendered') and not (adir / J.RENDER_INPUT).exists()
        # RENDER-14: a check render that is only too dark is made once more, lighter, on the same geometry
        dark = {'renders': {'hero.png': {'failures': ['dark_share 0.81 outside [0.0, 0.7] for yellow gold']}}}

        def dark_once(d, checks=V.CHECKS, **kw):
            bad = 'render_quality' in checks and rendered == [adir]
            return V.Verdict([V.Check(c, V.FAIL if bad and c == 'render_quality' else V.PASS, '',
                                      dark if c == 'render_quality' else {}) for c in checks])
        rendered.clear()
        verdict, what = R._verify_then_render(adir, dark_once, None, None, None)
        assert verdict.passed and rendered == [adir, {'exposure': 0.5}] and 'again' in what, (rendered, what)
    finally:
        J.render_deferred, J.render_check = orig, orig_check
    # render_deferred on a real deferred record: step_render's record replaces it, the status is summarised again
    jd = tmp / 'defer_job'
    jd.mkdir()
    (jd / 'renders').mkdir()
    (jd / J.RENDER_INPUT).write_bytes(pickle.dumps({'mesh': trimesh.creation.box(), 'gems': [], 'gold_colour': 'yellow',
                                                    'karat': '18k', 'render_kwargs': None}))
    (jd / 'job_report.json').write_text(json.dumps({'status': 'partial', 'output': {}, 'steps': [
        {'step': 'castability', 'status': 'ok', 'verdict': 'warn'},
        {'step': 'render', 'status': 'skipped', 'verdict': 'n/a', 'report': J.DEFERRED}]}))
    orig = J.step_render
    J.step_render = lambda mesh, gems, job_dir, *a: ([job_dir / 'renders' / 'hero.png'],
                                                     {'renderer': 'blender', 'verdict': 'pass'})
    try:
        rec = J.render_deferred(jd)
    finally:
        J.step_render = orig
    rep = json.loads((jd / 'job_report.json').read_text())
    assert rec['status'] == 'ok' and [s['status'] for s in rep['steps']] == ['ok', 'ok'], rep
    assert rep['status'] == 'ok' and rep['output']['renders'] == ['renders/hero.png'] and \
        not (jd / J.RENDER_INPUT).exists(), rep
    # the deferred pictures are drawn from the STL as it lies on disk, not from the mesh kept in memory
    trimesh.creation.box((2, 2, 2)).export(jd / 'a.stl')
    (jd / J.RENDER_INPUT).write_bytes(pickle.dumps({'mesh': trimesh.creation.box(), 'gems': [], 'gold_colour': 'yellow',
                                                    'karat': '18k', 'render_kwargs': None}))
    (jd / 'job_report.json').write_text(json.dumps(rep | {'output': {'files': {'stl': 'a.stl'}}}))
    drawn, orig = [], J.step_render
    J.step_render = lambda mesh, *a: (drawn.append(mesh.extents.tolist()), ([], {'renderer': 'blender', 'verdict': 'pass'}))[1]
    try:
        J.render_deferred(jd)
    finally:
        J.step_render = orig
    assert drawn == [[2.0, 2.0, 2.0]], drawn
    # a locket's STL is the cast state, lid laid 3 mm in front of the case: the pictures show it shut
    lid = trimesh.creation.box((2, 2, 1))
    lid.apply_translation((0, 0, 4))
    trimesh.util.concatenate([trimesh.creation.box((2, 2, 1)), lid]).export(jd / 'a.stl')
    (jd / J.RENDER_INPUT).write_bytes(pickle.dumps({'mesh': trimesh.creation.box(), 'gems': [], 'gold_colour': 'yellow',
                                                    'karat': '18k', 'render_kwargs': None}))
    built = [{'step': 'cad_build', 'status': 'ok', 'verdict': 'pass', 'seconds': 0, 'report': {'shut_mm': 3.0}}]
    (jd / 'job_report.json').write_text(json.dumps(rep | {'steps': built + rep['steps'],
                                                          'output': {'files': {'stl': 'a.stl'}}}))
    drawn = []
    J.step_render = lambda mesh, *a: (drawn.append(mesh.extents.tolist()), ([], {'renderer': 'blender', 'verdict': 'pass'}))[1]
    try:
        J.render_deferred(jd)
    finally:
        J.step_render = orig
    assert drawn == [[2.0, 2.0, 2.0]], drawn
    (jd / 'job_report.json').write_text(json.dumps(rep))
    # catalogue renders that crash or miss a picture leave the check renders in place and keep the inputs for a resume
    (jd / J.RENDER_INPUT).write_bytes(pickle.dumps({'mesh': trimesh.creation.box(), 'gems': [], 'gold_colour': 'yellow',
                                                    'karat': '18k', 'render_kwargs': None}))

    def crash(*a):
        raise RuntimeError('Blender stopped with code 137')
    try:
        J.step_render = crash
        J.render_deferred(jd)
        after = json.loads((jd / 'job_report.json').read_text())
        assert after['steps'] == rep['steps'] and after['output'] == rep['output'] and (jd / J.RENDER_INPUT).exists()
        assert '137' in after['catalogue_render_error'], after
        J.step_render = lambda mesh, gems, job_dir, *a: (
            [job_dir / 'renders' / 'with_stones' / f for f in ('render_01.png', 'render_02.png')],
            {'renderer': 'blender', 'verdict': 'fail', 'missing': [{'view': 'side'}], 'rejected': ['with_stones/render_02.png']})
        J.render_deferred(jd)
        after = json.loads((jd / 'job_report.json').read_text())
        assert after['output']['renders'] == ['renders/with_stones/render_01.png'], 'a picture below the bar is not output'
        assert (jd / J.RENDER_INPUT).exists(), 'a missing picture can still be rendered'
    finally:
        J.step_render = orig
    # guarded_job with the default job and verifier: every attempt runs render=False, the render checks wait
    photo, cache = setup(tmp)
    seen = []

    def job_with_render(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                        glb=None, generate=None, render=True):
        seen.append(render)
        write_job(job_dir, photo, glb, generate, weight_version=weight_version)
        if keep_inputs:
            (Path(job_dir) / J.RENDER_INPUT).write_bytes(b'x')

    keep_inputs = True
    real_runner, real_verify = R.default_runner, V.verify
    R.default_runner = lambda: job_with_render
    V.verify = lambda adir, checks=V.CHECKS, **kw: V.Verdict([V.Check(c, V.PASS, 'mock') for c in checks])
    lost = [{'option': 'with_stones', 'view': 'side', 'why': 'Blender stopped with code 137'}]
    J.render_check = lambda d, kw=None: None
    J.render_deferred = lambda d: {'status': 'ok', 'verdict': 'fail', 'report': {'missing': lost, 'render_s': 9.0}}
    try:
        rep = R.guarded_job(photo, 7, job_dir=tmp / 'jdefer', cache=cache, isolate=False)
        keep_inputs = False
        # final_render=False (the scoreboard before GPU renders): never rendered, never delivered; the render checks
        # are pending, not passed
        seen.clear()
        nr = R.guarded_job(photo, 7, job_dir=tmp / 'jnorender', cache=cache, final_render=False, isolate=False)
    finally:
        R.default_runner, V.verify = real_runner, real_verify
        J.render_deferred, J.render_check = orig, orig_check
    # a lost catalogue picture is reported; the verified STL is delivered all the same
    assert rep['deliver'] and rep['catalogue_renders'] == {'status': 'incomplete', 'missing': lost, 'gate': None,
                                                           'render_s': 9.0}, rep['catalogue_renders']
    assert not list((tmp / 'jdefer' / 'delivery').rglob(J.RENDER_INPUT)), 'the inputs are not a deliverable'
    assert rep['status'] == 'delivered' and rep['attempts'][0]['render'].startswith('rendered'), rep['attempts'][0]
    assert nr['status'] == 'render_pending' and not nr['deliver'] and not nr['charge'] and seen == [False], nr
    assert nr['pending'] == list(R.RENDER_CHECKS) and nr['attempts'][0]['render'] == R.RENDER_PENDING
    assert not (tmp / 'jnorender' / 'delivery').exists() and (tmp / 'jdefer' / 'delivery').exists()
    assert 'regression_item' not in nr
    try:
        R.guarded_job(photo, 7, job_dir=tmp / 'jbad', cache=cache, runner=job_with_render, final_render=False)
        raise AssertionError('final_render=False without the deferred render')
    except ValueError:
        pass
    print('render after the checks: a failing attempt is not rendered; a passing one is, then verified in full')


def test_regression_loop(tmp):
    """record → pack → unpack → re-run (cached mesh, 0 Tripo) → outcomes → follow-up issues."""
    photo, cache = setup(tmp)
    rule = lambda r: (['design_match'], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'r1', runner=run_job, cache=cache, verifier=gate(rule),
                        max_tripo_calls=2)
    suite = tmp / 'suite'
    iid = regression.record(tmp / 'r1', rep, photo, glbs=R._all_glbs(tmp / 'r1', None),
                            judgment={'piece_type': 4}, suite=suite)
    item = json.loads((suite / iid / 'item.json').read_text())
    assert item['status'] == 'escalated' and item['failing_first'] == ['design_match']
    assert item['meshes'] and all((suite / iid / m).exists() for m in item['meshes'])
    assert item['photo_sha256'] == R.sha256_file(photo) and item['judged_from_recording']
    # the same photo + order again overwrites, never duplicates
    assert regression.record(tmp / 'r1', rep, photo, suite=suite) == iid and len(list(suite.iterdir())) == 1

    rel = tmp / 'release'
    index = json.loads(regression.pack(suite, rel).read_text())
    assert [i['id'] for i in index['items']] == [iid] and (rel / f'{iid}.zip').exists()
    suite2 = tmp / 'suite2'
    assert regression.unpack(rel, suite2) == 1 and (suite2 / iid / 'item.json').exists()

    calls = []

    def fixed_engine(photo, *a, **kw):
        calls.append(kw)
        assert kw['max_tripo_calls'] == 0 and kw['glb'] is not None and kw['record_regression'] is False
        return {'status': 'delivered', 'attempts': [{}]}
    res = regression.run_suite(suite2, tmp / 'res', vision_mode='none', guarded=fixed_engine)
    assert res['summary']['fixed'] == 1 and regression.follow_up_issues(res) == []

    def still_broken(photo, *a, **kw):
        return {'status': 'escalated', 'failing': ['design_match'], 'attempts': [{}, {}]}
    res = regression.run_suite(suite2, tmp / 'res2', vision_mode='none', guarded=still_broken)
    issues = json.loads((tmp / 'res2' / 'issues.json').read_text())
    assert res['summary']['still_failing'] == 1 and len(issues) == 1
    assert 'follow-up' in issues[0]['labels'] and iid in issues[0]['title']
    assert '| item |' in regression.suite_table(index)
    print(f'regression loop: item {iid} recorded, packed, re-run (fixed / still failing → 1 follow-up issue)')


def test_guarded_records_regression(tmp):
    """guarded_job itself saves every retried job into the suite."""
    photo, cache = setup(tmp)
    R.module = lambda n, real=R.module: regression if n == 'regression' else real(n)
    regression.SUITE = tmp / 'auto_suite'
    rule = lambda r: (['design_match'] if r['tripo_options'].get('autofix', True) else [], {})  # noqa: E731
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'r2', runner=run_job, cache=cache, verifier=gate(rule))
    assert rep['status'] == 'delivered' and isinstance(rep['regression_item'], str), rep.get('regression_item')
    assert (tmp / 'auto_suite' / rep['regression_item'] / 'item.json').exists()
    first = R.guarded_job(photo, 8, job_dir=tmp / 'r3', runner=run_job, cache=cache,
                          verifier=gate(lambda r: ([], {})))
    assert 'regression_item' not in first, 'a first-pass job is not a regression item'


def test_photo_declined(tmp):
    """A photo the gate declines (ledger #50): no verify, no retry, no Tripo, no regression item; the customer is
    asked for a better photo, and the callback is the no-charge state with that request as its message."""
    photo, cache = setup(tmp)
    ask = ['Please upload a sharper photo: this one is blurred, so the details of the piece can\'t be read.']

    def declining(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                  glb=None, generate=None):
        Path(job_dir).mkdir(parents=True, exist_ok=True)
        (Path(job_dir) / 'job_report.json').write_text(json.dumps({'status': 'declined', 'requests': ask,
                                                                  'steps': []}))

    def never(*a, **k):
        raise AssertionError('a declined photo must not be verified')
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'jd', runner=declining, cache=cache, verifier=never)
    assert rep['status'] == 'declined' and rep['requests'] == ask and len(rep['attempts']) == 1, rep
    assert not rep['charge'] and not rep['deliver'] and rep['tripo']['calls'] == 0 and 'regression_item' not in rep
    cb = R.callback_body(rep, 'job-1')
    assert cb['status'] == 'needs_attention' and cb['message'] == ask[0] and cb['result']['needs_attention']['photo']
    print('declined photo: stopped at attempt 0, no retry, no charge, the request is the message')


def test_reading_failed(tmp):
    """run_job escalated because the photo could not be read (#285): attempt 0 is verified (it fails 'job'), then
    the job escalates at once; no Tripo retry, seed or multiview spends a credit on a piece with no DesignSpec."""
    photo, cache = setup(tmp)
    esc = {'reason': 'reading', 'step': 'understand', 'step_status': 'failed',
           'detail': "ValueError: invalid DesignSpec: stones[0].role: 'cluster' not in vocabulary"}

    def unread(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
               glb=None, generate=None):
        Path(job_dir).mkdir(parents=True, exist_ok=True)
        (Path(job_dir) / 'job_report.json').write_text(json.dumps(
            {'status': 'escalated', 'escalation': esc, 'error': f"understanding failed: {esc['detail']}",
             'steps': [{'step': 'understand', 'status': 'failed', 'verdict': 'fail', 'report': esc['detail']}]}))
    everything = gate(lambda r: (list(V.CHECKS), {}))  # what verify says of a folder with no files
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'jr', runner=unread, cache=cache, verifier=everything,
                        max_tripo_calls=3)
    assert rep['status'] == 'escalated' and len(rep['attempts']) == 1 and rep['reading'] == esc, rep
    assert rep['attempts'][0]['reading'] == esc and rep['failing']
    assert not rep['deliver'] and not rep['charge'] and rep['tripo']['calls'] == 0 and not TRIPO, rep['tripo']
    assert rep['customer_status'] == 'finalizing'
    print('unread photo: escalated after attempt 0, no retry, 0 Tripo calls')


def test_escalation_ladder(tmp):
    """With a run_job that takes the escalation knobs: base ladder spent → multiview → regions one at a time (a
    region that helped stays in) → recipes → split into parts; the first passing attempt is delivered."""
    photo, cache = setup(tmp)
    # design_match passes only when the pavé AND lattice regions are both rebuilt (cumulative, sticky)
    def rule(r):
        regs = r['kw']['regions']
        failing = [c for c, ok in (('design_match', 'surface_pave' in regs and 'lattice' in regs),
                                   ('stone_seats', 'surface_pave' in regs)) if not ok]
        return failing, {}
    glb = tmp / 'cached.glb'  # a cached mesh, like the regression and launch-gate runs
    glb.write_bytes(b'glTF{}')
    rep = R.guarded_job(photo, 7, job_dir=tmp / 'e1', runner=run_job_next, cache=cache, verifier=gate(rule),
                        max_tripo_calls=0, glb=glb)
    names = [a['strategy'] for a in rep['attempts'] if a['status'] != 'unavailable']
    assert rep['status'] == 'delivered', names
    assert 'region_surface_pave' in names and names[-1] == 'region_lattice', names
    last = rep['attempts'][-1]
    assert last['phase'] == 'escalation' and 'surface_pave' in last['note'] and 'lattice' in last['note']
    assert rep['tripo']['calls'] == 0, 'max_tripo_calls=0 keeps the escalation free (multiview skipped)'
    assert 'tripo_multiview' not in names

    # nothing helps: every escalation strategy runs once, then escalated; recipes come from recipes.yaml
    E = R.module('escalate')
    spec = NS(piece=NS(category='ring', type='ring.halo'), stones=[])
    alts = E.alternative_recipes(spec)
    assert alts and 'halo' not in alts and all(E.recipes()[a]['piece'] == 'ring' for a in alts), alts
    ladder = [s.name for s in R.escalation_ladder(spec)]
    assert ladder[0] == 'tripo_multiview' and ladder[-1] == 'split_parts' and f'recipe_{alts[0]}' in ladder
    rep = R.guarded_job(photo, 8, job_dir=tmp / 'e2', runner=run_job_next, cache=cache,
                        verifier=gate(lambda r: (['castability'], {})), max_tripo_calls=0, max_escalation_attempts=20,
                        glb=glb)
    ran = [a['strategy'] for a in rep['attempts'] if a.get('phase') == 'escalation']
    assert {'region_shank', 'split_parts'} <= set(ran) and rep['status'] == 'escalated', ran

    # a later attempt that breaks more never hides the closest one: failing = the best attempt's
    def worse_late(r):
        return (['castability', 'ring_id', 'watertight'] if r['kw']['parts'] else ['castability']), {}
    rep = R.guarded_job(photo, 9, job_dir=tmp / 'e3', runner=run_job_next, cache=cache, verifier=gate(worse_late),
                        max_tripo_calls=0, max_escalation_attempts=20, glb=glb)
    assert rep['attempts'][-1]['strategy'] == 'split_parts' and len(rep['failing_last']) == 3
    assert rep['failing'] == ['castability'] and rep['best_attempt'] == 0, rep['failing']
    assert rep['follow_up']['block'] and rep['eta_minutes'] > 0
    print('escalation:', ' → '.join(names), '| nothing helps →', rep['status'])


def test_escalate_helpers(tmp):
    """recipes.yaml → alternative recipes and the settings they change; the follow-up block; mesh split in parts."""
    import trimesh
    E = R.module('escalate')
    spec = NS(piece=NS(category='ring', type='ring.solitaire'), notes='',
              stones=[NS(role='centre', setting='prong', count=1), NS(role='melee', setting='prong', count=20)])
    out = E.apply_recipe(spec, 'pave_band')
    assert [g.setting for g in out.stones] == ['pave', 'pave'] and spec.stones[0].setting == 'prong'
    assert 'solitaire' not in E.alternative_recipes(spec)
    rep = {'failing': ['stone_seats'], 'attempts': [{}], 'design': 'CB09'}
    assert E.follow_up_issue(rep, ['piece.ring', 'pave.freeform'])['block'] == 'pave.freeform'
    assert E.failing_block(['ring_id'], []) .startswith('shank.')
    two = trimesh.util.concatenate([trimesh.creation.box((2, 2, 2)),
                                    trimesh.creation.box((2, 2, 2)).apply_translation((5, 0, 0))])
    assert len(E.split_parts(two)) == 2
    one = trimesh.creation.cylinder(1.0, 10.0)
    assert len(E.split_parts(one)) == 2
    fixed, frep = E.repair_by_parts(two, floor=False, repair_fn=lambda m, floor: (m, {'watertight': True}))
    assert frep['watertight'] and abs(fixed.volume - 16.0) < 1e-6, frep
    # ORCH-24: a part that cannot be repaired is a claw or a petal gone: the step fails, it never passes without it
    for second in (lambda m: (m, {'watertight': False}), lambda m: 1 / 0):
        fn = lambda m, floor: second(m) if m.bounds[0][0] > 1 else (m, {'watertight': True})
        try:
            E.repair_by_parts(two, floor=False, repair_fn=fn)
            raise AssertionError('a piece without one of its parts was passed on')
        except ValueError as e:
            assert 'part 2 of 2' in str(e) or 'part 1 of 2' in str(e), e
    assert E.region_targets(NS(stones=[NS(setting='pave')], motifs=['motif.lattice'], techniques=[], styles=[],
                                openwork=False, piece=NS(category='ring'), findings=[])) == \
        ['surface_pave', 'lattice', 'shank']
    print('escalate helpers: recipes, follow-up block, split in parts')


def test_identical_cad_inputs_skipped(tmp):
    """#66: on the full-CAD path a rung that changes only mesh-path knobs (regions, holder, walls, cut_seats) would
    build the identical ring again: it is recorded 'skipped: identical CAD inputs', never re-run. A rung that changes
    a CAD input (an alternative recipe) still runs; the mesh path skips nothing."""
    photo, cache = setup(tmp)
    glb = tmp / 'sketch.glb'
    glb.write_bytes(b'glTF{}')
    runs = []

    def cad_job(photo, ring_size, karat=18, weight_version='recommended', stone_type='cz', job_dir=None, *,
                glb=None, generate=None, cut_seats=True, regions=None, lighten_walls=None, holder=None,
                render_kwargs=None, recipe=None, parts=False, cad=False):
        runs.append({'recipe': recipe, 'regions': regions, 'holder': holder, 'cut_seats': cut_seats})
        write_job(job_dir, photo, glb, generate, weight_version=weight_version, recipe=recipe or '')
    always = gate(lambda rep: (['stone_seats'], {}))
    for cad in (True, False):
        runs.clear()
        rep = R.guarded_job(photo, 7, job_dir=tmp / f'cad_{cad}', runner=cad_job, cache=cache, verifier=always,
                            glb=glb, max_tripo_calls=0, record_regression=False, cad=cad)
        skipped = [a for a in rep['attempts'] if a.get('status') == 'skipped']
        if cad:
            n_skipped = len(skipped)
            assert skipped and all(a['reason'].startswith('identical CAD inputs') for a in skipped), rep['attempts']
            keys = [json.dumps({k: r[k] for k in ('recipe',)}) for r in runs]
            assert len(keys) == len(set(keys)), runs  # every CAD build that ran had different CAD inputs
        else:
            assert not skipped, rep['attempts']
    # designed without a sketch, and none can be bought any more: the same reading gives the same ring
    a, b = ({'cad': True, 'glb': None, 'regions': r} for r in (None, ['shank']))
    assert R.cad_inputs_key(a, {'seed': None}) == R.cad_inputs_key(b, {'seed': None}) != R.cad_inputs_key(a, {'seed': 1})
    assert R.cad_inputs_key({'cad': True, 'glb': None}) is None and R.cad_inputs_key({'glb': glb}) is None
    print(f'identical CAD inputs: {n_skipped} rungs skipped on the CAD path; '
          'the mesh path skips none')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in (test_first_pass, test_design_retry, test_budget_and_fallback, test_ladder_targets,
                  test_rerender_direction, test_attempt_cap, test_crash_is_a_failed_attempt, test_signature_matches_job,
                  test_regression_loop, test_guarded_records_regression, test_photo_declined, test_reading_failed,
                  test_escalation_ladder, test_escalate_helpers, test_render_after_the_checks,
                  test_identical_cad_inputs_skipped):
            f(t)
    print('test_retry: OK')
