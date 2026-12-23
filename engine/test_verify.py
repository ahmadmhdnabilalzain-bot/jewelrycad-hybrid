"""Run: uv run python engine/test_verify.py (offline: a synthetic US 7 solitaire or band written by export.deliver as the
delivered files, recorded vision judgments of those files, a castability report as job.py writes it; the final gate,
stone_policy and judge run for real)."""
import atexit
import copy
import functools
import json
import shutil
import sys
import tempfile
import types
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import export as E  # noqa: E402
import factory_notes as FN  # noqa: E402
import judge  # noqa: E402
import test_final_check as pieces  # noqa: E402
import verify as V  # noqa: E402
import weight as W  # noqa: E402

ID7 = 11.63 + 0.8128 * 7  # 17.32


GOOD_CAST = {'verdict': 'pass', 'checks': {k: {'verdict': 'pass'} for k in ('thickness', 'flow', 'print', 'clearance',
                                                                                'weight')}}
STONES = [{'role': 'centre', 'shape': 'round', 'count': 1, 'size_mm': [6.5, 6.5], 'setting': 'prong',
           'cast_in_place': True, 'seat': 'cut at the head apex'}]
MATCH = {'piece_type': 4, 'silhouette': 4, 'motif': 4, 'stone_layout': 4, 'proportions': 3, 'details': 3,
         'verdict': 'match', 'reason': 'same design'}
PARTIAL = {'piece_type': 4, 'silhouette': 3, 'motif': 2, 'stone_layout': 3, 'proportions': 3, 'details': 2,
           'verdict': 'partial', 'reason': 'motif differs'}


@functools.lru_cache(None)
def delivery(kind='solitaire', id_mm=ID7, cast_in_place=False) -> dict:
    """A piece written by export.deliver, as a job writes it: the folder and what the job reports about it."""
    d = Path(tempfile.mkdtemp(prefix='verify_piece_'))
    atexit.register(shutil.rmtree, d, ignore_errors=True)
    man, gems = pieces.solitaire() if kind == 'solitaire' else (pieces.band(r=id_mm / 2), [])
    gems = copy.deepcopy(gems)
    for g in gems:
        g.extra['cast_in_place'] = cast_in_place
    out = E.deliver(d, pieces.mesh_of(man), gems, {
        'design': 'design', 'metal': 'gold_18k_yellow', 'inner_diameter_mm': id_mm, 'min_wall_mm': 1.0,
        'casting': FN.casting_of_rows(STONES, 'cz', 18, 'yellow') if cast_in_place else None})
    return {'dir': d, 'files': {k: Path(out[k]).name for k in ('stl', '3dm', 'manifest', 'pdf')},
            'grams': round(W.weight_g(man.volume()), 2)}


def make_job(d: Path, piece=None, cast=GOOD_CAST, stones=STONES, grams=None, stone_type='cz', status='ok'):
    """A finished job: the solitaire and its one read stone, or (stones=[]) a plain band."""
    d.mkdir(parents=True, exist_ok=True)
    piece = piece or delivery('solitaire' if stones else 'band', cast_in_place=any(r['cast_in_place'] for r in stones))
    for name in piece['files'].values():
        shutil.copy(piece['dir'] / name, d / name)
    (d / 'input').mkdir(exist_ok=True)
    Image.new('RGB', (64, 64), 'white').save(d / 'input' / 'photo.png')
    (d / 'renders').mkdir(exist_ok=True)
    Image.new('RGB', (64, 64), 'white').save(d / 'renders' / 'front.png')
    read = [{'role': r['role'], 'shape': r['shape'], 'count': r['count'], 'size_rel': 0.29} for r in stones]
    grams = piece['grams'] if grams is None else grams
    rep = {'design': 't', 'photo': 'photo.png', 'status': status,
           'order': {'target_id_mm': ID7, 'karat': '18k', 'weight_version': 'recommended', 'stone_type': stone_type,
                     'gold_colour': 'yellow'},
           'steps': [{'step': 'understand', 'status': 'ok', 'report': {'spec': {'piece': {'category': 'ring'},
                                                                                'stones': read}}},
                     {'step': 'stone_options', 'status': 'ok', 'report': {'chosen': stone_type}},
                     {'step': 'seats', 'status': 'ok', 'verdict': 'pass', 'report': {'stones': stones}},
                     {'step': 'castability', 'status': 'ok', 'report': cast},
                     {'step': 'render', 'status': 'ok', 'report': {'renderer': 'blender'}}],
           'output': {'files': piece['files'], 'renders': ['renders/front.png'],
                      'grams': {'18k': {'recommended': grams, 'lightest': grams * 0.8}}}}
    (d / 'job_report.json').write_text(json.dumps(rep))
    return d


def edit_report(d: Path, change):
    rep = json.loads((d / 'job_report.json').read_text())
    change(rep)
    (d / 'job_report.json').write_text(json.dumps(rep, default=str))
    return d


class CatalogueJudge(types.ModuleType):
    """judge, with judge_render_quality accepting everything (renders are tested on their own below)."""

    def __getattr__(self, k):
        return getattr(judge, k)

    @staticmethod
    def judge_render_quality(img):
        return judge.RenderQuality('catalogue', [], {})


def with_catalogue_renders(fn):
    real = V.module

    def wrapped(*a, **kw):
        V.module = lambda n: CatalogueJudge('judge') if n == 'judge' else real(n)
        try:
            return fn(*a, **kw)
        finally:
            V.module = real
    return wrapped


RANGE = {'g': 4.8, 'lo': 4.0, 'hi': 6.0}


def judged(d, rec, key='K'):
    """`rec` recorded as a judgment of the files in d."""
    return {key: dict(rec, judged_sha256=V.judged_digest(V.JobView(d)))}


def vision(d, rec):
    return judge.RecordedVisionProvider(judged(d, rec))


def test_all_pass(tmp):
    d = make_job(tmp / 'ok')
    v = with_catalogue_renders(V.verify)(d, vision=vision(d, MATCH), vision_key='K', weight_range=RANGE)
    assert v.passed, V.summary(v)
    assert v.failing == [] and not v.offline_ok
    assert [c.name for c in v.checks] == list(V.CHECKS)
    assert v.get('ring_id').data['error_mm'] < 0.05
    saved = json.loads((d / 'verify.json').read_text())
    assert saved['passed'] and len(saved['checks']) == len(V.CHECKS)
    print('all checks pass on a good job:\n' + V.summary(v))


def test_each_check_fails(tmp):
    cases = {
        'design_match': dict(job={}, vis=PARTIAL),
        'castability': dict(job={'cast': {'verdict': 'fail', 'checks': {'print': {'verdict': 'fail'}}}}),
        'ring_id': dict(job={'piece': delivery('band', ID7 + 0.3), 'stones': []}),
        'weight': dict(job={'grams': 9.0}),
        'stone_seats': dict(job={'stones': [dict(STONES[0], setting='bezel')]}),
    }
    for name, c in cases.items():
        d = make_job(tmp / name, **c['job'])
        v = with_catalogue_renders(V.verify)(d, vision=vision(d, c.get('vis', MATCH)), vision_key='K',
                                             weight_range=RANGE)
        assert v.failing == [name], (name, V.summary(v))
        print(f'{name:13s} fails alone? {v.failing}: {v.get(name).reason}')
    d = make_job(tmp / 'watertight')
    m = trimesh.load(d / delivery(cast_in_place=True)['files']['stl'])
    trimesh.Trimesh(m.vertices, m.faces[:-40], process=False).export(d / delivery(cast_in_place=True)['files']['stl'])
    v = V.verify(d, checks=('watertight',))
    assert v.failing == ['watertight'] and 'open (boundary) edges' in v.get('watertight').reason, V.summary(v)
    # weight: the side is recorded (retry picks conservative walls only when under)
    d = make_job(tmp / 'under', grams=2.0)
    v = with_catalogue_renders(V.verify)(d, vision=vision(d, MATCH), vision_key='K', weight_range=RANGE)
    assert v.get('weight').data['side'] == 'under'


def test_castability_warn(tmp):
    with_reason = {'verdict': 'warn', 'checks': {
        'thickness': {'verdict': 'pass'},
        'flow': {'verdict': 'warn', 'n_porosity_risk': 2, 'n_suggested_sprues': 3},
        'print': {'verdict': 'warn', 'reasons': ['2 loose islands < 0.3 mm3']}}}
    v = V.verify(make_job(tmp / 'warn', cast=with_reason), checks=('castability',))
    c = v.get('castability')
    assert c.status == 'warn' and c.ok and 'feeder' in c.reason, c
    bare = {'verdict': 'warn', 'checks': {'flow': {'verdict': 'warn'}}}
    v = V.verify(make_job(tmp / 'bare', cast=bare), checks=('castability',))
    assert v.get('castability').status == 'fail' and 'without a reason' in v.get('castability').reason
    print('castability: WARN with reasons passes, WARN without a reason fails')


def test_never_silent(tmp):
    """No vision judge, no weight model, no renders: each of those checks FAILS (could not verify)."""
    d = make_job(tmp / 'nothing')
    (d / 'renders' / 'front.png').unlink()
    v = V.verify(d)  # no vision, no weight range, weight.py may be missing
    for name in ('design_match', 'render_quality'):
        assert name in v.failing and 'could not verify' in v.get(name).reason, V.summary(v)
    if V.module('weight') is None:
        assert 'weight' in v.failing
    # a failed job is never delivered, whatever else passes
    d = make_job(tmp / 'crashed', status='failed')
    v = with_catalogue_renders(V.verify)(d, vision=vision(d, MATCH), vision_key='K', weight_range=RANGE)
    assert not v.passed and v.failing == ['job']
    # a crashing check is a failure too
    d = make_job(tmp / 'nostl')
    (d / delivery(cast_in_place=True)['files']['stl']).unlink()
    v = V.verify(d, checks=('watertight', 'ring_id'))
    assert v.failing == ['watertight', 'ring_id'], V.summary(v)
    print('unverifiable checks fail with "could not verify"; failed jobs never pass')


def test_partial_job(tmp):
    """#285 (W2 demo): the reading failed, so the job built no seats and no stones and delivered raw Tripo metal as
    `partial`. Whatever the measured checks say, such a job is never delivered: a failed or skipped reading or
    recommendation, a stub step or a missing module fails 'job'. An honest n/a skip (a plain band: no stones) and a
    best-effort step that failed and kept its input (an escalation region with nothing to rebuild) still deliver."""
    def job(name, *steps, status='partial'):
        d = make_job(tmp / name, status=status)
        rep = json.loads((d / 'job_report.json').read_text())
        for s in steps:
            rep['steps'] = [x for x in rep['steps'] if x['step'] != s['step']] + [s]
        (d / 'job_report.json').write_text(json.dumps(rep))
        return with_catalogue_renders(V.verify)(d, vision=vision(d, MATCH), vision_key='K', weight_range=RANGE)

    w2 = {'step': 'understand', 'status': 'failed', 'verdict': 'fail',
          'report': "ValueError: invalid DesignSpec: stones[0].role: 'cluster' not in vocabulary"}
    v = job('w2', w2, {'step': 'seats', 'status': 'skipped', 'report': 'skipped: no stones chosen'})
    assert not v.passed and v.failing[0] == 'job' and 'understand failed' in v.get('job').reason, V.summary(v)
    for name, s in (('no-recommend', {'step': 'recommend', 'status': 'failed', 'report': 'KeyError: id_mm'}),
                    ('stub', {'step': 'render', 'status': 'stub', 'report': {'renderer': 'judge.render_mesh'}}),
                    ('missing', {'step': 'lighten', 'status': 'skipped',
                                 'report': 'skipped: module not merged (engine/lighten.py, #41)'})):
        v = job(name, s)
        assert v.failing == ['job'], (name, V.summary(v))
    # the CAD quality gate (engine/cad/quality.step_quality, #294) rejected the piece: never delivered (bar G5)
    q = {'step': 'quality', 'status': 'ok', 'verdict': 'fail', 'module': 'cad.quality',
         'report': {'verdict': 'fail', 'failing': ['stones'], 'summary': 'quality gate: escalate (stones: stone 0 '
                    '(round 5 pave) floating, nearest metal 8.0 mm vs bar 0.06 mm at (0, 0, 9) mm)'}}
    v = job('quality', q, status='ok')
    assert v.failing == ['job'] and 'quality gate rejected' in v.get('job').reason, V.summary(v)
    v = job('other-piece', {'step': 'photo_match', 'status': 'failed', 'verdict': 'fail',
                            'report': 'RuntimeError: the build still differs from the photo: petals (photo 5, CAD 6)'})
    assert v.failing == ['job'] and 'petals (photo 5' in v.get('job').reason, V.summary(v)
    v = job('quality-pass', {**q, 'verdict': 'pass', 'report': {'verdict': 'pass', 'failing': []}}, status='ok')
    assert v.passed, V.summary(v)
    v = job('band', {'step': 'gallery', 'status': 'skipped', 'report': 'skipped: no centre seat cut'},
            {'step': 'regions', 'status': 'failed', 'report': 'NoRegion: no pavé region could be packed'})
    assert v.passed, V.summary(v)
    print('partial jobs: a failed reading, a stub, a missing module or a quality reject never delivers; an n/a skip does')


def test_render_quality_real(tmp):
    """judge.judge_render_quality for real: a blank frame is rejected."""
    d = make_job(tmp / 'blank')
    v = V.verify(d, checks=('render_quality',))
    assert v.failing == ['render_quality'] and 'below catalogue' in v.get('render_quality').reason


def test_no_stones(tmp):
    d = make_job(tmp / 'plain', stones=[])
    v = V.verify(d, checks=('stone_seats',))
    assert v.passed and 'no stones' in v.get('stone_seats').reason


def test_fancy_seat_cut(tmp):
    """A seat cut for a fancy centre (#81: job.step_seats cuts the AI's metal stone body for every cut) passes when the
    holder and cast-in-place mode follow the policy, setter-set included; a mode that disagrees still fails.
    Gate run 5 escalated H6 (cz princess, every other check green) on the old "setter-only" rule."""
    row = {'role': 'centre', 'shape': 'princess', 'count': 1, 'size_mm': [5.5, 5.5], 'setting': 'prong',
           'seat': 'cut at the head centre'}
    for st, cip in (('cz', True), ('diamond_natural', False)):
        v = V.verify(make_job(tmp / f'princess-{st}', stones=[dict(row, cast_in_place=cip)], stone_type=st),
                     checks=('stone_seats',))
        assert v.passed, (st, V.summary(v))
        v = V.verify(make_job(tmp / f'princess-{st}-bad', stones=[dict(row, cast_in_place=not cip)], stone_type=st),
                     checks=('stone_seats',))
        assert v.failing == ['stone_seats'] and 'cast-in-place' in v.get('stone_seats').reason, (st, V.summary(v))
    print('fancy centre seats: a policy-consistent cut seat passes (cz cast in place, natural diamond setter-set)')


def test_region_judgment_key(tmp):
    """#146: an attempt that rebuilt a region replays the judgment recorded for that form ('<key>+<region>'); the
    base key stands for an attempt without the rebuild, or when no such judgment is recorded."""
    d = make_job(tmp / 'regions')
    rep = json.loads((d / 'job_report.json').read_text())
    rep['steps'].append({'step': 'regions', 'status': 'ok', 'report': {'rebuilt': [{'region': 'envelope'}]}})
    (d / 'job_report.json').write_text(json.dumps(rep))
    both = judge.RecordedVisionProvider(judged(d, PARTIAL) | judged(d, MATCH, 'K+envelope'))
    v = V.verify(d, checks=('design_match',), vision=both, vision_key='K')
    assert v.passed and v.get('design_match').data['judgment_key'] == 'K+envelope', V.summary(v)
    v = V.verify(d, checks=('design_match',), vision=vision(d, PARTIAL), vision_key='K')
    assert v.failing == ['design_match'] and v.get('design_match').data['judgment_key'] == 'K', V.summary(v)
    v = V.verify(make_job(tmp / 'plain-key'), checks=('design_match',), vision=both, vision_key='K')
    assert v.failing == ['design_match'], V.summary(v)
    print("region judgment key: 'K+envelope' replays only on the attempt that rebuilt the envelope")


def test_judgment_of_other_files(tmp):
    """JUDGE-02: a judgment recorded for another mesh or other renders is "not judged"; only the offline test mode
    replays it, and that mode's verdict never passes."""
    a, b = make_job(tmp / 'judged'), make_job(tmp / 'rebuilt')
    of_a = vision(a, MATCH)
    assert V.verify(a, checks=('design_match',), vision=of_a, vision_key='K').passed
    Image.new('RGB', (64, 64), 'black').save(b / 'renders' / 'front.png')
    for seen in (of_a, judge.RecordedVisionProvider({'K': MATCH})):   # another form; no digest recorded at all
        v = V.verify(b, checks=('design_match',), vision=seen, vision_key='K')
        assert v.failing == ['design_match'] and 'not judged' in v.get('design_match').reason, V.summary(v)
    v = V.verify(b, checks=('design_match',), vision=of_a, vision_key='K', offline=True)
    assert v.offline_ok and not v.passed and v.failing == ['offline_test'], V.summary(v)
    assert json.loads((b / 'verify.json').read_text())['passed'] is False


def test_missing_inlays_and_renders(tmp):
    """ORCH-05 and ORCH-06: a missing coloured stone, a failed render step or a listed render that is not there."""
    for name, step in (('failed', {'verdict': 'fail', 'report': {'verdict': 'fail', 'missing': []}}),
                       ('skip', {'verdict': 'warn', 'report': {'verdict': 'skip', 'missing': ['green eye']}})):
        d = edit_report(make_job(tmp / f'inlay-{name}'),
                        lambda r: r['steps'].append({'step': 'inlays', 'status': 'ok', **step}))
        v = V.verify(d, checks=('stone_seats',))
        assert v.failing == ['stone_seats'] and 'inlay' in v.get('stone_seats').reason, V.summary(v)

    def renders(name, change):
        d = edit_report(make_job(tmp / name), change)
        return with_catalogue_renders(V.verify)(d, checks=('render_quality',))
    v = renders('partial', lambda r: r['output'].update(renders=['renders/front.png', 'renders/back.png']))
    assert v.failing == ['render_quality'] and '1 of 2 renders are missing' in v.get('render_quality').reason

    def crash(r):
        r['output']['renders'] = []         # one leftover picture is on disk
        r['steps'][-1] = {'step': 'render', 'status': 'failed', 'verdict': 'fail', 'report': 'RuntimeError: killed'}
    v = renders('crashed-render', crash)
    assert v.failing == ['render_quality'], V.summary(v)


def test_final_gate_decides(tmp):
    """ORCH-01, ORCH-03, GEOM-01: whatever the steps claim, the files decide."""
    def verdict(name, man, gems, check):
        out = E.deliver(tmp / name / 'x', pieces.mesh_of(man), gems, {'design': 'design', 'metal': 'gold_18k_yellow',
                                                                      'inner_diameter_mm': ID7, 'min_wall_mm': 1.0})
        piece = {'dir': tmp / name / 'x', 'files': {k: Path(out[k]).name for k in ('stl', '3dm', 'manifest')},
                 'grams': round(W.weight_g(man.volume()), 2)}
        v = V.verify(make_job(tmp / name / 'job', piece), checks=(check,))
        assert v.failing == [check], V.summary(v)
        return v.get(check).reason
    man, gems = pieces.solitaire()
    assert '0 stones (limit 1' in verdict('no-stone', man, [], 'stone_seats')
    lump = pieces.m3d.Manifold.sphere(1.5, 32).translate([0, 0, 25])
    assert 'loose parts' in verdict('lump', man + lump, gems, 'watertight')
    assert '0.3 mm' in verdict('thin', pieces.thinned(0.30, -30, 30), [], 'castability')


def test_earring_pair_and_declared_parts(tmp):
    """ORCH-04: a pair is two bodies, a line bracelet the parts its builder declared; undeclared parts never pass."""
    ear = pieces.m3d.Manifold.sphere(4.0, 64)
    pair = ear + ear.translate([12, 0, 0])
    for name, category, declared, ok in (('pair', 'earring', None, True), ('declared', 'bracelet', 2, True),
                                         ('undeclared', 'bracelet', None, False), ('ring', 'pendant', None, False)):
        d = tmp / f'bodies-{name}'
        out = E.deliver(d / 'x', pieces.mesh_of(pair), [], {'design': 'design', 'metal': 'gold_18k_yellow',
                                                            'min_wall_mm': 1.0, 'cast_bodies': 2})
        assert json.loads(Path(out['manifest']).read_text())['stl_integrity']['clean']
        piece = {'dir': d / 'x', 'files': {k: Path(out[k]).name for k in ('stl', '3dm', 'manifest')}, 'grams': 1.0}

        def change(r):
            r['steps'][0]['report']['spec']['piece']['category'] = category
            r['steps'].append({'step': 'findings', 'status': 'ok', 'report': {'cast_bodies': declared}})
        v = V.verify(edit_report(make_job(d / 'job', piece, stones=[]), change), checks=('watertight',))
        assert v.passed is ok, (name, V.summary(v))


def test_cad_stone_seats(tmp):
    """A full-CAD ring has no mesh-path seats step: stone_seats reads the CAD quality gate's grading of every placed
    stone (engine/cad/quality.py stone_checks). A real CAD ring (H3's recorded intent, cad.plan.build) passes; the
    same ring with one stone lifted off its seat fails; a CAD job whose quality gate never graded the stones is
    unverifiable, never a pass (scoreboard v1: before this, every CAD ring with stones failed 'seats step did not
    run')."""
    import copy
    from cad import plan as P, quality as Q
    d = json.loads((Path(__file__).resolve().parents[1] / 'analysis' / 'design_intent' / 'H3.intent.json').read_text())
    asm, rep = P.build(d, karat=18)
    mesh = P.to_mesh(asm)
    gems = [st.to_export() for st in asm.stones()]

    def cad_job(name, stones, quality=True):
        _, rec = Q.step_quality(mesh, stones, 'ring', 18, None, None, None, None, len(d['stones']),
                                checks=('stones',))
        j = make_job(tmp / name)
        r = json.loads((j / 'job_report.json').read_text())
        r['construction'] = 'full_cad'
        r['steps'][0]['report']['spec']['stones'] = [{'role': 'accent', 'shape': 'round', 'count': len(d['stones'])}]
        out = E.deliver(j, mesh, stones, {'design': 'cad', 'metal': 'gold_18k_yellow', 'min_wall_mm': 1.0})
        r['output']['files'] = {k: Path(out[k]).name for k in ('stl', '3dm', 'manifest')}
        r['steps'] = [s for s in r['steps'] if s['step'] != 'seats'] + \
            [{'step': 'cad_build', 'status': 'ok', 'report': rep}] + \
            ([{'step': 'quality', 'status': 'ok', 'verdict': rec['verdict'], 'report': rec}] if quality else [])
        (j / 'job_report.json').write_text(json.dumps(r, default=str))
        return V.verify(j, checks=('stone_seats',))
    v = cad_job('cad-ok', gems)
    assert v.passed and 'seated' in v.get('stone_seats').reason, V.summary(v)
    assert v.get('stone_seats').data['placed'] == len(gems) == len(d['stones']), v.get('stone_seats').data
    lifted = copy.deepcopy(gems)
    lifted[0].position = tuple(float(x) for x in (np.asarray(lifted[0].position, float) + [0, 0, 3.0]))
    v = cad_job('cad-lifted', lifted)
    assert 'stone_seats' in v.failing and 'stone 0' in v.get('stone_seats').reason, V.summary(v)  # 'job' too: the gate rejects it
    # what is cast in place is the build's own rows, as yes or no: stone_options' word ("all", "none") is not an answer
    def says(*steps):
        return V.stones_cast_in_place(V.JobView(tmp, report={'steps': [
            {'step': 'stone_options', 'report': {'cast_in_place': 'all'}}, *steps]}))
    assert says({'step': 'cad_build', 'report': {'stone_rows': [{'cast_in_place': True}]}}) is True
    assert says({'step': 'cad_build', 'report': {'stone_rows': [{'cast_in_place': False}]}}) is False
    assert says() is None
    v = cad_job('cad-no-gate', gems, quality=False)
    assert v.failing == ['stone_seats'] and 'could not verify' in v.get('stone_seats').reason, V.summary(v)
    print(f'CAD stone seats: {len(gems)} placed and graded by the quality gate pass; a lifted stone fails; '
          'no quality gate is unverifiable')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for f in (test_all_pass, test_each_check_fails, test_castability_warn, test_never_silent,
                  test_partial_job, test_render_quality_real, test_no_stones, test_fancy_seat_cut, test_region_judgment_key,
                  test_judgment_of_other_files, test_missing_inlays_and_renders, test_final_gate_decides,
                  test_earring_pair_and_declared_parts, test_cad_stone_seats):
            f(t)
    print('test_verify: OK')
